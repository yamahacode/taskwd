"""Crash-recoverable local SQLite job ledger for workflow execution.

Action changes and job completion commit in one SQLite transaction. Worker leases
are stored in the database so a restarted server can reclaim expired jobs.
"""
import json
import sqlite3
import time
import uuid
import workflow_engine as workflows

SCHEMA = """
CREATE TABLE IF NOT EXISTS workflow_jobs (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 workflow_id INTEGER NOT NULL REFERENCES workflows(id),
 trigger_type TEXT NOT NULL,
 entity_id INTEGER NOT NULL,
 pinned_versions_json TEXT NOT NULL,
 idempotency_key TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending'
   CHECK(status IN ('pending','running','retry','done','dead')),
 attempts INTEGER NOT NULL DEFAULT 0,
 max_attempts INTEGER NOT NULL DEFAULT 4,
 due_at INTEGER NOT NULL,
 lease_until INTEGER,
 lease_token TEXT,
 last_error TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 finished_at TEXT,
 UNIQUE(workspace_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_jobs_ready ON workflow_jobs(status,due_at,lease_until);
"""

def schema(c):
    c.executescript(SCHEMA)
    columns={r[1] for r in c.execute("PRAGMA table_info(workflow_jobs)")}
    if "actor_id" not in columns:
        c.execute("ALTER TABLE workflow_jobs ADD COLUMN actor_id INTEGER")
    if "entity_snapshot_json" not in columns:
        c.execute("ALTER TABLE workflow_jobs ADD COLUMN entity_snapshot_json TEXT")


def _pins(c,wid,root_id):
    pins={}
    todo=[root_id]
    while todo:
        identifier=todo.pop()
        if str(identifier) in pins: continue
        row=c.execute("SELECT * FROM workflows WHERE workspace_id=? AND id=?",(wid,identifier)).fetchone()
        if row is None:raise ValueError("Workflow not found")
        # Inactive children are *not* pinned; a linked action must handle them
        # through its configured on_failure setting. Previously a disabled child
        # was mistakenly treated as frozen and executed anyway.
        if identifier!=root_id and (not row["enabled"] or row["archived_at"] is not None):
            continue
        pinned=workflows._versioned(c,row)
        pins[str(identifier)]=pinned["_published_version"]
        todo.extend(a["workflow_id"] for a in json.loads(pinned["actions_json"]) if a["type"]=="run_workflow")
        if len(pins)>100:raise ValueError("Too many linked workflows")
    return pins

def enqueue(c,wid,workflow_id,trigger,entity_id,key,max_attempts=4):
    if trigger not in workflows.TRIGGERS:raise ValueError("Invalid trigger")
    if type(entity_id) is not int or entity_id<=0:raise ValueError("Invalid entity")
    if not isinstance(key,str) or not 1<=len(key)<=160:raise ValueError("Invalid idempotency key")
    if type(max_attempts) is not int or not 1<=max_attempts<=10:raise ValueError("Invalid retry limit")
    flow=c.execute("""SELECT * FROM workflows WHERE id=? AND workspace_id=? AND enabled=1
        AND archived_at IS NULL AND trigger_type=?""",(workflow_id,wid,trigger)).fetchone()
    if flow is None:raise ValueError("Active workflow not found")
    pins=_pins(c,wid,workflow_id)
    # Both released due-today key formats identify the same logical job.
    # Check aliases in the INSERT statement itself, under SQLite's write lock.
    aliases=[key]
    prefix=f"due:{workflow_id}:{entity_id}:"
    if trigger=="task_due_today" and key.startswith(prefix):
        suffix=key[len(prefix):]
        day=suffix.removeprefix("task_due_today:")
        from datetime import date
        try:
            valid=date.fromisoformat(day).isoformat()==day
        except ValueError:
            valid=False
        if valid:
            aliases=[prefix+day,prefix+"task_due_today:"+day]
    marks=",".join("?" for _ in aliases)
    cur=c.execute(f"""INSERT OR IGNORE INTO workflow_jobs
      (workspace_id,workflow_id,trigger_type,entity_id,pinned_versions_json,idempotency_key,
       due_at,max_attempts) SELECT ?,?,?,?,?,?,?,?
       WHERE NOT EXISTS (SELECT 1 FROM workflow_jobs
         WHERE workspace_id=? AND idempotency_key IN ({marks}))""",
       (wid,workflow_id,trigger,entity_id,json.dumps(pins,sort_keys=True),key,int(time.time()),max_attempts,wid,*aliases))
    row=c.execute(f"SELECT id FROM workflow_jobs WHERE workspace_id=? AND idempotency_key IN ({marks}) ORDER BY id LIMIT 1",(wid,*aliases)).fetchone()
    return row[0],bool(cur.rowcount)

def enqueue_event(c,wid,trigger,entity_id,actor_id=None):
    """Enqueue matching active workflow rules in the caller's business transaction.

    The event record and job ledger commit together; an interrupted worker can
    resume the saved event and version snapshot. No workflow actions run yet.
    """
    if trigger not in workflows.TRIGGERS:
        raise ValueError("Unknown workflow trigger")
    entity=workflows.get_entity(c,wid,trigger,entity_id)
    flows=c.execute("""SELECT * FROM workflows WHERE workspace_id=? AND
        enabled=1 AND archived_at IS NULL AND child_only=0 AND trigger_type=?
        ORDER BY id""",(wid,trigger)).fetchall()
    jobs=[]
    event_key=uuid.uuid4().hex
    for flow in flows:
        published=workflows._versioned(c,flow)
        if not workflows.matching(json.loads(published["conditions_json"]),entity):
            continue
        job_id,created=enqueue(c,wid,flow["id"],trigger,entity_id,
                               "event:"+event_key+":"+str(flow["id"]))
        c.execute("""UPDATE workflow_jobs SET actor_id=?,entity_snapshot_json=?
                     WHERE id=?""",(actor_id,json.dumps(entity,sort_keys=True),job_id))
        if created: jobs.append((job_id,flow["name"],flow["id"]))
    return jobs

def claim_specific(c,job_id,lease_seconds=120):
    """Atomically claim one event job without taking another user's queued job."""
    now=int(time.time())
    token=uuid.uuid4().hex
    c.execute("BEGIN IMMEDIATE")
    try:
        changed=c.execute("""UPDATE workflow_jobs SET status='running',
            lease_until=?,lease_token=?,attempts=attempts+1
            WHERE id=? AND ((status IN ('pending','retry') AND due_at<=?)
                  OR (status='running' AND lease_until<?))""",
            (now+lease_seconds,token,job_id,now,now)).rowcount
        c.commit()
        return (job_id,token) if changed else None
    except Exception:
        c.rollback()
        raise

def run_event_jobs(c,jobs):
    """Run jobs after the originating record and queue entries are committed.

    On an interruption, the scheduler still sees all unfinished jobs. Failures
    never roll back the original task/form record.
    """
    c.commit()
    outcomes=[]
    for job_id,name,flow_id in jobs:
        try:
            claimed=claim_specific(c,job_id)
            if claimed:
                process_claimed(c,*claimed)
            job=c.execute("SELECT status,last_error,workspace_id,entity_id FROM workflow_jobs WHERE id=?",
                          (job_id,)).fetchone()
            state=("success" if job["status"]=="done" else
                   "queued" if job["status"] in ("pending","running") else "failed")
            outcome={"workflow":name,"result":state}
            if state!="success":outcome["details"]=job["last_error"]
            outcomes.append(outcome)
        except Exception as exc:
            c.rollback()
            outcomes.append({"workflow":name,"result":"queued","details":"Worker unavailable: "+type(exc).__name__})
    return outcomes

def enqueue_due(c,day=None):
    """Schedule once per rule/task/due-date for each configured deadline phase.

    Soon means one to three days away, overdue means after the due date.
    Never repeatedly page recipients for the same overdue task.
    """
    from datetime import date, timedelta
    try:
        stamp=date.fromisoformat(day) if day else date.today()
    except (TypeError,ValueError):raise ValueError("Invalid day")
    today=stamp.isoformat()
    # Filter by phase in SQLite. Avoid loading unrelated future tasks on each tick.
    soon_start=(stamp+timedelta(days=1)).isoformat()
    soon_end=(stamp+timedelta(days=3)).isoformat()
    rows=c.execute("""SELECT w.id AS workflow_id,w.workspace_id,w.trigger_type,t.id AS task_id,
        t.due_date FROM workflows w JOIN tasks t ON t.workspace_id=w.workspace_id
        WHERE w.enabled=1 AND w.archived_at IS NULL AND t.status!='done'
          AND ((w.trigger_type='task_due_today' AND t.due_date=?)
            OR (w.trigger_type='task_due_soon' AND t.due_date BETWEEN ? AND ?)
            OR (w.trigger_type='task_overdue' AND t.due_date<?))
        ORDER BY w.id,t.id""",(today,soon_start,soon_end,today)).fetchall()
    total=0
    for row in rows:
        due=date.fromisoformat(row["due_date"])
        days=(due-stamp).days
        trigger=row["trigger_type"]
        if not ((trigger=="task_due_today" and days==0)
                or (trigger=="task_due_soon" and 1<=days<=3)
                or (trigger=="task_overdue" and days<0)):
            continue
        # Upgrade invariant: preserve the original due-today ledger key. Changing
        # it would replay tasks already enqueued by an earlier server version.
        # Other deadline phases get distinct keys; unchanged overdue dates do not repeat.
        if trigger=="task_due_today":
            key=f"due:{row['workflow_id']}:{row['task_id']}:{today}"
        else:
            key=f"due:{row['workflow_id']}:{row['task_id']}:{trigger}:{row['due_date']}"
        _,new=enqueue(c,row["workspace_id"],row["workflow_id"],
                      trigger,row["task_id"],key)
        total+=new
    return total



def claim(c,lease_seconds=120):
    now=int(time.time())
    token=uuid.uuid4().hex
    c.execute("BEGIN IMMEDIATE")
    try:
        row=c.execute("""SELECT id FROM workflow_jobs WHERE
            ((status IN ('pending','retry') AND due_at<=?)
             OR (status='running' AND lease_until<?))
            ORDER BY due_at,id LIMIT 1""",(now,now)).fetchone()
        if row is None:
            c.commit()
            return None
        c.execute("""UPDATE workflow_jobs SET status='running',lease_until=?,lease_token=?,
          attempts=attempts+1 WHERE id=?""",(now+lease_seconds,token,row["id"]))
        c.commit()
        return row["id"],token
    except Exception:
        c.rollback()
        raise

def process_claimed(c,job_id,token):
    """Execute actions + finish job atomically, preserving workflow-run audit records."""
    c.execute("BEGIN IMMEDIATE")
    try:
        job=c.execute("SELECT * FROM workflow_jobs WHERE id=? AND lease_token=? AND status='running'",
                      (job_id,token)).fetchone()
        if job is None:
            c.rollback()
            return False
        flow=c.execute("SELECT * FROM workflows WHERE id=? AND workspace_id=?",
                       (job["workflow_id"],job["workspace_id"])).fetchone()
        pins={int(k):v for k,v in json.loads(job["pinned_versions_json"]).items()}
        journal=[]
        error=None
        try:
            entity=(json.loads(job["entity_snapshot_json"])
                    if job["entity_snapshot_json"] is not None else
                    workflows.get_entity(c,job["workspace_id"],job["trigger_type"],job["entity_id"]))
            workflows._run_one(c,job["workspace_id"],flow,entity,job["entity_id"],
                               job["actor_id"],journal=journal,pinned_versions=pins)
        except (ValueError,KeyError,TypeError,sqlite3.Error) as exc:
            error=str(exc)[:500]
        workflows._persist_journal(c,job["workspace_id"],journal)
        if error:
            retry=job["attempts"]<job["max_attempts"]
            next_due=int(time.time())+min(3600,10*(2**min(job["attempts"],8)))
            c.execute("""UPDATE workflow_jobs SET status=?,due_at=?,last_error=?,
               lease_until=NULL,lease_token=NULL,finished_at=CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE NULL END
               WHERE id=?""",("retry" if retry else "dead",next_due,error,not retry,job_id))
        else:
            c.execute("""UPDATE workflow_jobs SET status='done',last_error='',lease_until=NULL,
                lease_token=NULL,finished_at=CURRENT_TIMESTAMP WHERE id=?""",(job_id,))
        c.commit()
        return True
    except Exception:
        c.rollback()
        raise

def process_next(db_connection):
    c=db_connection()
    try: job=claim(c)
    finally:c.close()
    if job is None:return False
    c=db_connection()
    try:return process_claimed(c,*job)
    finally:c.close()

def list_jobs(c,wid):
    return [dict(x) for x in c.execute("""SELECT id,workflow_id,trigger_type,entity_id,
      status,attempts,max_attempts,due_at,last_error,created_at,finished_at
      FROM workflow_jobs WHERE workspace_id=? ORDER BY id DESC LIMIT 200""",(wid,))]
