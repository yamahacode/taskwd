"""Workspace-scoped, bearer-authenticated incoming JSON webhooks.

Tokens are 256-bit random, only SHA-256 digests are stored. No tokens in URLs.
Payloads are kept in SQLite for pinned, crash-recoverable workflow jobs.
The public endpoint queues actions but never runs them in the request thread.
"""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
import durable_queue

SCHEMA = """
CREATE TABLE IF NOT EXISTS incoming_webhooks (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 key TEXT NOT NULL UNIQUE,
 name TEXT NOT NULL,
 workflow_id INTEGER NOT NULL REFERENCES workflows(id) ON DELETE RESTRICT,
 secret_hash TEXT NOT NULL,
 enabled INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_hook_ws ON incoming_webhooks(workspace_id, id);
CREATE TABLE IF NOT EXISTS incoming_webhook_events (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 webhook_id INTEGER NOT NULL REFERENCES incoming_webhooks(id) ON DELETE RESTRICT,
 webhook_name TEXT NOT NULL,
 event_key_hash TEXT NOT NULL,
 payload_hash TEXT NOT NULL,
 payload_json TEXT NOT NULL,
 job_id INTEGER REFERENCES workflow_jobs(id) ON DELETE SET NULL,
 received_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(webhook_id,event_key_hash)
);
CREATE INDEX IF NOT EXISTS idx_hook_events ON incoming_webhook_events(webhook_id,id DESC);
"""
MAX_BODY=65536
KEY_PATTERN=re.compile(r"[A-Za-z0-9._:-]{8,96}\Z")
PUBLIC_KEY_PATTERN=re.compile(r"[a-f0-9]{32}\Z")

def schema(c):
    c.executescript(SCHEMA)

def _token():
    return secrets.token_urlsafe(40)

def _digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def _flow(c,wid,workflow_id):
    if type(workflow_id) is not int or workflow_id<=0: raise ValueError("Choose a workflow")
    flow=c.execute("""SELECT id FROM workflows WHERE workspace_id=? AND id=?
           AND trigger_type='webhook_received' AND enabled=1 AND archived_at IS NULL""",
           (wid,workflow_id)).fetchone()
    if not flow: raise ValueError("Select an active workflow with the Incoming webhook trigger")
    return flow

def _name(name):
    if not isinstance(name,str) or not 1<=len(name.strip())<=100: raise ValueError("Name is required (up to 100 characters)")
    return name.strip()

def list_hooks(c,wid):
    return [dict(x) for x in c.execute("""SELECT id,key,name,workflow_id,enabled,
      created_at,updated_at FROM incoming_webhooks WHERE workspace_id=? ORDER BY id DESC""",(wid,))]

def create(c,wid,name,workflow_id):
    _flow(c,wid,workflow_id)
    name=_name(name)
    key=secrets.token_hex(16)
    secret=_token()
    cur=c.execute("""INSERT INTO incoming_webhooks(workspace_id,key,name,workflow_id,secret_hash)
         VALUES(?,?,?,?,?)""",(wid,key,name,workflow_id,_digest(secret)))
    return {"id":cur.lastrowid,"key":key,"secret":secret,"enabled":True}

def modify(c,wid,identifier,enabled=None,name=None,workflow_id=None):
    row=c.execute("SELECT id FROM incoming_webhooks WHERE id=? AND workspace_id=?",(identifier,wid)).fetchone()
    if not row:raise LookupError("Webhook not found")
    fields=[]
    args=[]
    if enabled is not None:
        if type(enabled) is not bool: raise ValueError("Enabled must be true or false")
        fields.append("enabled=?");args.append(int(enabled))
    if name is not None:fields.append("name=?");args.append(_name(name))
    if workflow_id is not None:
        _flow(c,wid,workflow_id)
        fields.append("workflow_id=?");args.append(workflow_id)
    if not fields:raise ValueError("No changes provided")
    c.execute("UPDATE incoming_webhooks SET "+",".join(fields)+",updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=?",
              (*args,identifier,wid))

def rotate(c,wid,identifier):
    row=c.execute("SELECT key FROM incoming_webhooks WHERE id=? AND workspace_id=?",(identifier,wid)).fetchone()
    if not row:raise LookupError("Webhook not found")
    secret=_token()
    c.execute("""UPDATE incoming_webhooks SET secret_hash=?,updated_at=CURRENT_TIMESTAMP
        WHERE id=? AND workspace_id=?""",(_digest(secret),identifier,wid))
    return {"key":row["key"],"secret":secret}

def list_events(c,wid,identifier):
    row=c.execute("SELECT id FROM incoming_webhooks WHERE workspace_id=? AND id=?",(wid,identifier)).fetchone()
    if not row: raise LookupError("Webhook not found")
    return [dict(x) for x in c.execute("""SELECT e.id,e.received_at,e.job_id,
           j.status AS job_status,j.attempts,j.last_error
        FROM incoming_webhook_events e LEFT JOIN workflow_jobs j ON j.id=e.job_id
        WHERE e.workspace_id=? AND e.webhook_id=? ORDER BY e.id DESC LIMIT 100""",(wid,identifier))]

def _check_payload(value):
    if not isinstance(value,dict):raise ValueError("JSON payload must be an object")
    if len(value)>80: raise ValueError("Too many payload fields")
    def visit(obj,depth=0):
        if depth>6:raise ValueError("Payload is too deeply nested")
        if isinstance(obj,dict):
            if len(obj)>80:raise ValueError("Too many object fields")
            for k,v in obj.items():
                if not isinstance(k,str) or len(k)>100:raise ValueError("Invalid payload field name")
                visit(v,depth+1)
        elif isinstance(obj,list):
            if len(obj)>250:raise ValueError("Too many array items")
            for v in obj:visit(v,depth+1)
        elif isinstance(obj,str) and len(obj)>6000:
            raise ValueError("Payload field is too long")
        elif obj is None or isinstance(obj,(bool,int,float,str)):
            pass
        else:
            raise ValueError("Unsupported payload field type")
    visit(value)

def accept(c,key,authorization,idempotency_key,payload):
    """Verify bearer and deduplicate before durable insertion; atomic with enqueue."""
    if not PUBLIC_KEY_PATTERN.fullmatch(key):raise PermissionError("Invalid webhook credentials")
    row=c.execute("SELECT * FROM incoming_webhooks WHERE key=?",(key,)).fetchone()
    if not row:raise PermissionError("Invalid webhook credentials")
    provided=authorization[7:].strip() if isinstance(authorization,str) and authorization.startswith("Bearer ") else ""
    valid= len(provided)>=32 and len(provided)<=160 and hmac.compare_digest(_digest(provided),row["secret_hash"])
    if not valid:raise PermissionError("Invalid webhook credentials")
    if not row["enabled"]:raise LookupError("Webhook is disabled")
    if not isinstance(idempotency_key,str) or not KEY_PATTERN.fullmatch(idempotency_key):
        raise ValueError("X-Idempotency-Key must be 8–96 letters, digits, periods, colons, underscores or hyphens")
    _check_payload(payload)
    raw=json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    if len(raw.encode("utf-8"))>MAX_BODY:raise ValueError("Payload is too large")
    keyhash=_digest(idempotency_key)
    payloadhash=_digest(raw)
    prior=c.execute("""SELECT id,job_id,payload_hash FROM incoming_webhook_events
        WHERE webhook_id=? AND event_key_hash=?""",(row["id"],keyhash)).fetchone()
    if prior:
        if not hmac.compare_digest(prior["payload_hash"],payloadhash):
            raise FileExistsError("Idempotency key was already used with different data")
        return {"event_id":prior["id"],"job_id":prior["job_id"],"created":False}
    # Prevent unbounded bursts through the same endpoint. This limit also applies on local installs.
    count=c.execute("""SELECT COUNT(*) FROM incoming_webhook_events WHERE webhook_id=?
        AND received_at>=datetime('now','-1 hour')""",(row["id"],)).fetchone()[0]
    if count>=500:raise OverflowError("Webhook receive limit reached (500/hour)")
    cur=c.execute("""INSERT INTO incoming_webhook_events
         (workspace_id,webhook_id,webhook_name,event_key_hash,payload_hash,payload_json)
         VALUES(?,?,?,?,?,?)""",
         (row["workspace_id"],row["id"],row["name"],keyhash,payloadhash,raw))
    event_id=cur.lastrowid
    # Any failure to enqueue leaves the event uncommitted as well.
    try:
        job_id,created=durable_queue.enqueue(c,row["workspace_id"],row["workflow_id"],
          "webhook_received",event_id,f"webhook:{row['id']}:{keyhash}",max_attempts=4)
    except ValueError as exc:
        raise RuntimeError("Linked workflow is not active or could not be queued") from exc
    c.execute("UPDATE incoming_webhook_events SET job_id=? WHERE id=?",(job_id,event_id))
    return {"event_id":event_id,"job_id":job_id,"created":created}
