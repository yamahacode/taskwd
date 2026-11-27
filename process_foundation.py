"""M1 foundation: immutable process definitions and version-pinned instances.

M2 transitions, approval guards and routing live in process_execution.py.
"""
import hashlib
import json
import re
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS process_definitions (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
 name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
 draft_json TEXT NOT NULL, draft_revision INTEGER NOT NULL DEFAULT 1 CHECK(draft_revision>=1),
 published_version INTEGER NOT NULL DEFAULT 0 CHECK(published_version>=0),
 published_revision INTEGER NOT NULL DEFAULT 0 CHECK(published_revision>=0),
 created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_process_definitions_ws ON process_definitions(workspace_id,id DESC);
CREATE TABLE IF NOT EXISTS process_versions (
 definition_id INTEGER NOT NULL REFERENCES process_definitions(id) ON DELETE RESTRICT,
 version INTEGER NOT NULL CHECK(version>=1),
 definition_json TEXT NOT NULL,
 published_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 published_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(definition_id, version)
);
CREATE TABLE IF NOT EXISTS process_instances (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
 definition_id INTEGER NOT NULL,
 version INTEGER NOT NULL,
 status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','completed','cancelled','blocked')),
 current_step_key TEXT NOT NULL,
 started_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 idempotency_key TEXT,
 request_hash TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(definition_id,version) REFERENCES process_versions(definition_id,version) ON DELETE RESTRICT,
 UNIQUE(workspace_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_process_instances_ws ON process_instances(workspace_id,id DESC);
CREATE INDEX IF NOT EXISTS idx_process_instances_def ON process_instances(definition_id,version);
CREATE TABLE IF NOT EXISTS process_step_instances (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
 instance_id INTEGER NOT NULL REFERENCES process_instances(id) ON DELETE RESTRICT,
 step_key TEXT NOT NULL,
 position INTEGER NOT NULL CHECK(position>=0),
 step_type TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','completed','skipped','cancelled')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 completed_at TEXT,
 UNIQUE(instance_id,step_key)
);
CREATE TABLE IF NOT EXISTS process_task_links (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
 instance_id INTEGER NOT NULL REFERENCES process_instances(id) ON DELETE RESTRICT,
 step_instance_id INTEGER NOT NULL REFERENCES process_step_instances(id) ON DELETE RESTRICT,
 task_id INTEGER NOT NULL UNIQUE REFERENCES tasks(id) ON DELETE RESTRICT,
 linked_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 linked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(step_instance_id,task_id)
);
CREATE INDEX IF NOT EXISTS idx_process_tasks_instance ON process_task_links(instance_id);
CREATE TABLE IF NOT EXISTS process_events (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
 instance_id INTEGER NOT NULL REFERENCES process_instances(id) ON DELETE RESTRICT,
 event_type TEXT NOT NULL,
 actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 details_json TEXT NOT NULL DEFAULT '{}',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_process_events_instance ON process_events(instance_id,id);
CREATE TRIGGER IF NOT EXISTS process_versions_no_update BEFORE UPDATE ON process_versions
 BEGIN SELECT RAISE(ABORT,'Published process versions are immutable'); END;
CREATE TRIGGER IF NOT EXISTS process_versions_no_delete BEFORE DELETE ON process_versions
 BEGIN SELECT RAISE(ABORT,'Published process versions cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS process_events_no_update BEFORE UPDATE ON process_events
 BEGIN SELECT RAISE(ABORT,'Process history cannot be edited'); END;
CREATE TRIGGER IF NOT EXISTS process_events_no_delete BEFORE DELETE ON process_events
 BEGIN SELECT RAISE(ABORT,'Process history cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS process_instance_workspace_guard BEFORE INSERT ON process_instances
 WHEN NOT EXISTS(SELECT 1 FROM process_definitions d WHERE d.id=NEW.definition_id AND d.workspace_id=NEW.workspace_id)
 BEGIN SELECT RAISE(ABORT,'Process belongs to a different workspace'); END;
CREATE TRIGGER IF NOT EXISTS process_step_workspace_guard BEFORE INSERT ON process_step_instances
 WHEN NOT EXISTS(SELECT 1 FROM process_instances i WHERE i.id=NEW.instance_id AND i.workspace_id=NEW.workspace_id)
 BEGIN SELECT RAISE(ABORT,'Step belongs to a different workspace'); END;
CREATE TRIGGER IF NOT EXISTS process_task_workspace_guard BEFORE INSERT ON process_task_links
 WHEN NOT EXISTS(SELECT 1 FROM tasks t WHERE t.id=NEW.task_id AND t.workspace_id=NEW.workspace_id)
 OR NOT EXISTS(SELECT 1 FROM process_instances i WHERE i.id=NEW.instance_id AND i.workspace_id=NEW.workspace_id)
 OR NOT EXISTS(SELECT 1 FROM process_step_instances s
     WHERE s.id=NEW.step_instance_id AND s.instance_id=NEW.instance_id AND s.workspace_id=NEW.workspace_id)
 BEGIN SELECT RAISE(ABORT,'Task binding crosses process or workspace boundaries'); END;
CREATE TRIGGER IF NOT EXISTS process_event_workspace_guard BEFORE INSERT ON process_events
 WHEN NOT EXISTS(SELECT 1 FROM process_instances i WHERE i.id=NEW.instance_id AND i.workspace_id=NEW.workspace_id)
 BEGIN SELECT RAISE(ABORT,'Event belongs to a different workspace'); END;
"""


def schema(c):
    c.executescript(SCHEMA)


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _positive(value, name):
    if type(value) is not int or value <= 0:
        raise ValueError(f"Invalid {name}")
    return value


def _string(value, name, limit, required=True):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f"Invalid {name}")
    return value.strip()


def _validate_step_assignee(c, wid, assignee, kind):
    """Only users authorized to execute a step may be explicitly assigned."""
    member = c.execute("SELECT role FROM members WHERE workspace_id=? AND user_id=?",
                       (wid, assignee)).fetchone()
    if member is None:
        raise ValueError("Step assignee must be a workspace member")
    if member["role"] == "viewer":
        raise ValueError("Step assignee must have edit permission")
    if kind == "approval" and member["role"] not in ("owner", "admin"):
        raise ValueError("Approval assignee must be a workspace administrator")


def _validate_pinned_assignees(c, wid, snapshot):
    """Check current eligibility again when activating a published version."""
    for step in snapshot["steps"]:
        if step.get("assignee_id") is not None:
            _validate_step_assignee(c, wid, step["assignee_id"], step["type"])


def validate(c, wid, raw):
    if not isinstance(raw, dict):
        raise ValueError("Invalid process definition")
    name = _string(raw.get("name"), "process name", 120)
    description = _string(raw.get("description", ""), "description", 1000, False)
    steps = raw.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 24:
        raise ValueError("A process needs 1–24 steps")
    result = []
    keys = set()
    for index, raw_step in enumerate(steps):
        if not isinstance(raw_step, dict) or set(raw_step) - {"key", "title", "type", "assignee_id", "required_fields", "next", "routes", "on_reject", "form_id", "form_version", "field_map"}:
            raise ValueError("Invalid process step properties")
        key = _string(raw_step.get("key"), "step key", 40)
        if not re.fullmatch(r"[a-z][a-z0-9_]*", key) or key in keys:
            raise ValueError("Step keys must be distinct lowercase identifiers")
        keys.add(key)
        kind = raw_step.get("type", "task")
        if kind not in ("task", "approval", "form", "automation"):
            raise ValueError("Unsupported process step type")
        if index == 0 and kind not in ("task", "form"):
            raise ValueError("The first process step must be a task or form")
        step = {"key": key, "title": _string(raw_step.get("title"), "step title", 140), "type": kind}
        assignee = raw_step.get("assignee_id")
        if assignee is not None:
            assignee = _positive(assignee, "assignee")
            _validate_step_assignee(c, wid, assignee, kind)
            step["assignee_id"] = assignee
        fid=raw_step.get("form_id")
        if fid is not None:
            if kind == "automation":
                raise ValueError("Automated steps cannot require a human form")
            fid=_positive(fid,"form ID")
            row=c.execute("SELECT id,status,version FROM forms WHERE id=? AND workspace_id=?",(fid,wid)).fetchone()
            if not row or row["status"]!="published":
                raise ValueError("Bound form must be published in this workspace")
            version=raw_step.get("form_version",row["version"])
            version=_positive(version,"form version")
            saved=c.execute("SELECT definition_json FROM form_versions WHERE form_id=? AND version=?",(fid,version)).fetchone()
            if not saved:
                raise ValueError("Bound form version was not published")
            form=json.loads(saved["definition_json"])
            field_types={f["id"]:f["type"] for f in form["fields"]}
            mapping=raw_step.get("field_map",{})
            if not isinstance(mapping,dict) or len(mapping)>30:
                raise ValueError("Form mapping must be an object with at most 30 fields")
            for dest,source in mapping.items():
                if not isinstance(dest,str) or not dest.isidentifier() or len(dest)>64:
                    raise ValueError("Invalid process mapping destination")
                if not isinstance(source,str) or field_types.get(source) in (None,"file"):
                    raise ValueError("Form mapping references missing or non-scalar field")
            step.update(form_id=fid,form_version=version,field_map=mapping)
        elif "form_version" in raw_step or "field_map" in raw_step:
            raise ValueError("Form version and mappings require a bound form")
        result.append(step)
    # M2 routing is declarative and forward-only: no code execution or cycles.
    for index, raw_step in enumerate(steps):
        entry = result[index]
        existing = {s["key"] for s in result[index+1:]}
        for prop in ("next", "on_reject"):
            target = raw_step.get(prop)
            if target is not None:
                if not isinstance(target, str) or target not in existing:
                    raise ValueError(f"{prop} must target a later step")
                if prop == "on_reject" and entry["type"] != "approval":
                    raise ValueError("Only an approval step may have a rejection route")
                entry[prop] = target
        needed=raw_step.get("required_fields",[])
        if not isinstance(needed,list) or len(needed)>12 or len(set(str(x) for x in needed))!=len(needed):
            raise ValueError("Invalid required fields")
        for key in needed:
            if not isinstance(key,str) or len(key)>64 or not key.isidentifier():
                raise ValueError("Invalid required field")
        if needed:entry["required_fields"]=needed
        routes=raw_step.get("routes",[])
        if not isinstance(routes,list) or len(routes)>8:
            raise ValueError("Invalid conditional routes")
        checked=[]
        for item in routes:
            if not isinstance(item,dict) or set(item)!={"field","equals","to"}:
                raise ValueError("Invalid conditional route")
            if not isinstance(item["field"],str) or not item["field"].isidentifier() or len(item["field"])>64:
                raise ValueError("Invalid route field")
            if type(item["equals"]) not in (str,int,bool,float) or (isinstance(item["equals"],str) and len(item["equals"])>1000):
                raise ValueError("Invalid route comparison")
            if item["to"] not in existing:
                raise ValueError("Conditional route must target a later step")
            checked.append(item)
        if checked:entry["routes"]=checked
    return {"name": name, "description": description, "steps": result}


def _definition(c, wid, identifier):
    row = c.execute("SELECT * FROM process_definitions WHERE workspace_id=? AND id=?", (wid, identifier)).fetchone()
    if row is None:
        raise LookupError("Process definition not found")
    return row


def create_definition(c, wid, actor, payload):
    definition = validate(c, wid, payload)
    cur = c.execute("""INSERT INTO process_definitions
       (workspace_id,name,description,draft_json,created_by) VALUES(?,?,?,?,?)""",
       (wid, definition["name"], definition["description"], _json(definition), actor))
    return get_definition(c, wid, cur.lastrowid)


def get_definition(c, wid, identifier):
    row = _definition(c, wid, identifier)
    return {**dict(row), "draft": json.loads(row["draft_json"])}


def public_definition(c, wid, identifier):
    row = _definition(c, wid, identifier)
    if not row["published_version"]:
        raise LookupError("Published process not found")
    snapshot = c.execute("SELECT definition_json FROM process_versions WHERE definition_id=? AND version=?",
                         (identifier, row["published_version"])).fetchone()
    return {"id": identifier, "workspace_id": wid, "published_version": row["published_version"],
            "definition": json.loads(snapshot["definition_json"])}


def list_definitions(c, wid, admin=False):
    rows = c.execute("SELECT id,published_version FROM process_definitions WHERE workspace_id=? ORDER BY id DESC", (wid,))
    return [get_definition(c, wid, row["id"]) if admin else public_definition(c, wid, row["id"])
            for row in rows if admin or row["published_version"]]


def update_definition(c, wid, identifier, payload):
    row = _definition(c, wid, identifier)
    if set(payload) - {"name", "description", "steps", "expected_revision"}:
        raise ValueError("Unsupported process draft property")
    if payload.get("expected_revision") != row["draft_revision"]:
        raise FileExistsError("Process draft changed; reload before saving")
    base = json.loads(row["draft_json"])
    for k in ("name", "description", "steps"):
        if k in payload:
            base[k] = payload[k]
    validated = validate(c, wid, base)
    c.execute("""UPDATE process_definitions SET name=?,description=?,draft_json=?,
     draft_revision=draft_revision+1,updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=?""",
     (validated["name"], validated["description"], _json(validated), identifier, wid))
    return get_definition(c, wid, identifier)


def publish(c, wid, identifier, expected_revision, actor):
    row = _definition(c, wid, identifier)
    if row["draft_revision"] != expected_revision:
        raise FileExistsError("Process draft changed; reload before publishing")
    if row["published_revision"] == row["draft_revision"]:
        raise FileExistsError("This draft was already published; make a change before publishing again")
    validated = validate(c, wid, json.loads(row["draft_json"]))
    version = row["published_version"] + 1
    c.execute("INSERT INTO process_versions(definition_id,version,definition_json,published_by) VALUES(?,?,?,?)",
              (identifier, version, _json(validated), actor))
    c.execute("UPDATE process_definitions SET published_version=?,published_revision=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
              (version, row["draft_revision"], identifier))
    return {"id": identifier, "version": version, "draft_revision": row["draft_revision"]}


def impact(c,wid,identifier):
    row=_definition(c,wid,identifier)
    draft=json.loads(row["draft_json"])
    blockers=[];normalized=None
    try:normalized=validate(c,wid,draft)
    except (ValueError,LookupError) as exc:blockers.append(str(exc))
    active=c.execute("SELECT COUNT(*) FROM process_instances WHERE workspace_id=? AND definition_id=? AND status='active'",(wid,identifier)).fetchone()[0]
    return {"valid":not blockers,"blockers":blockers,"draft_revision":row["draft_revision"],
            "published_version":row["published_version"],"active_instances":active,
            "bound_forms":[{"step_key":step["key"],"form_id":step["form_id"],"form_version":step["form_version"]}
                           for step in (normalized or {}).get("steps",[]) if "form_id" in step],
            "running_instances_pinned":True}


def form_dependencies(c,wid,fid):
    """Do not delete forms referenced by any historic published process or draft."""
    for row in c.execute("SELECT draft_json FROM process_definitions WHERE workspace_id=?",(wid,)):
        if any(x.get('form_id')==fid for x in json.loads(row['draft_json']).get('steps',[])):
            return True
    for row in c.execute("SELECT v.definition_json FROM process_versions v JOIN process_definitions d ON d.id=v.definition_id WHERE d.workspace_id=?",(wid,)):
        if any(x.get('form_id')==fid for x in json.loads(row['definition_json']).get('steps',[])):
            return True
    return False


def versions(c, wid, identifier):
    _definition(c, wid, identifier)
    return [dict(row) | {"definition": json.loads(row["definition_json"])} for row in c.execute(
        "SELECT version,definition_json,published_by,published_at FROM process_versions WHERE definition_id=? ORDER BY version DESC",
        (identifier,))]


def _instance(c, wid, identifier):
    row = c.execute("""SELECT i.*,v.definition_json FROM process_instances i
       JOIN process_versions v ON v.definition_id=i.definition_id AND v.version=i.version
       WHERE i.workspace_id=? AND i.id=?""", (wid, identifier)).fetchone()
    if row is None:
        raise LookupError("Process instance not found")
    return row


def _event(c, wid, instance_id, event_type, actor, details):
    c.execute("""INSERT INTO process_events(workspace_id,instance_id,event_type,actor_id,details_json)
        VALUES(?,?,?,?,?)""", (wid, instance_id, event_type, actor, _json(details)))


def start(c, wid, actor, payload):
    if not isinstance(payload, dict) or set(payload) - {"definition_id", "task_id", "title", "idempotency_key"}:
        raise ValueError("Invalid process start parameters")
    # Acquire the writer lock before the idempotency lookup, not afterwards.
    # Concurrent retries then return the existing instance instead of racing on UNIQUE.
    if not c.in_transaction:
        c.execute("BEGIN IMMEDIATE")
    definition_id = _positive(payload.get("definition_id"), "process definition")
    task_id = payload.get("task_id")
    if task_id is not None:
        task_id = _positive(task_id, "task")
    title = _string(payload.get("title", ""), "task title", 180, False)
    if task_id is not None and title:
        raise ValueError("Cannot rename an existing task during process binding")
    key = payload.get("idempotency_key")
    if key is not None:
        key = _string(key, "idempotency key", 120)
    fingerprint = hashlib.sha256(_json({
        "definition_id": definition_id, "task_id": task_id, "title": title
    }).encode()).hexdigest()
    if key is not None:
        previous = c.execute("SELECT id,request_hash FROM process_instances WHERE workspace_id=? AND idempotency_key=?",
                             (wid, key)).fetchone()
        if previous:
            if previous["request_hash"] != fingerprint:
                raise FileExistsError("Idempotency key is already used for a different request")
            return list_summary(c, wid, previous["id"]), False
    definition = _definition(c, wid, definition_id)
    if not definition["published_version"]:
        raise ValueError("A process must be published before it can start")
    version = definition["published_version"]
    pinned = c.execute("SELECT definition_json FROM process_versions WHERE definition_id=? AND version=?",
                       (definition_id, version)).fetchone()
    snapshot = json.loads(pinned["definition_json"])
    _validate_pinned_assignees(c, wid, snapshot)
    first = snapshot["steps"][0]
    if task_id is not None:
        task = c.execute("SELECT id FROM tasks WHERE workspace_id=? AND id=?", (wid, task_id)).fetchone()
        if not task:
            raise ValueError("Task is not in this workspace")
        if c.execute("SELECT 1 FROM process_task_links WHERE task_id=?", (task_id,)).fetchone():
            raise FileExistsError("Task already belongs to a process")
    cur = c.execute("""INSERT INTO process_instances
       (workspace_id,definition_id,version,current_step_key,started_by,idempotency_key,request_hash)
       VALUES(?,?,?,?,?,?,?)""", (wid, definition_id, version, first["key"], actor, key, fingerprint))
    instance_id = cur.lastrowid
    step = c.execute("""INSERT INTO process_step_instances
        (workspace_id,instance_id,step_key,position,step_type) VALUES(?,?,?,?,?)""",
        (wid, instance_id, first["key"], 0, first["type"]))
    if task_id is None:
        assigned = first.get("assignee_id", actor)
        task = c.execute("""INSERT INTO tasks
             (workspace_id,title,description,status,priority,assigned_to,created_by)
             VALUES(?,?,?,'todo','medium',?,?)""",
             (wid, title or first["title"], f"Process: {snapshot['name']} (v{version})", assigned, actor))
        task_id = task.lastrowid
    c.execute("""INSERT INTO process_task_links
       (workspace_id,instance_id,step_instance_id,task_id,linked_by) VALUES(?,?,?,?,?)""",
       (wid, instance_id, step.lastrowid, task_id, actor))
    _event(c, wid, instance_id, "instance_started", actor, {"definition_id": definition_id,
            "version": version, "step_key": first["key"]})
    _event(c, wid, instance_id, "task_linked", actor, {"task_id": task_id, "step_key": first["key"]})
    return list_summary(c, wid, instance_id), True


def list_summary(c, wid, identifier):
    row = _instance(c, wid, identifier)
    links = c.execute("""SELECT l.task_id FROM process_task_links l JOIN process_step_instances s ON s.id=l.step_instance_id
        WHERE l.instance_id=? ORDER BY CASE WHEN s.step_key=? THEN 0 ELSE 1 END,l.id DESC""",
        (identifier,row["current_step_key"])).fetchall()
    return {"id": row["id"], "definition_id": row["definition_id"], "version": row["version"],
            "process_name": json.loads(row["definition_json"])["name"], "status": row["status"],
            "current_step_key": row["current_step_key"], "task_id": links[0]["task_id"] if links else None,
            "created_at": row["created_at"]}


def list_instances(c, wid):
    return [list_summary(c, wid, r["id"]) for r in c.execute(
        "SELECT id FROM process_instances WHERE workspace_id=? ORDER BY id DESC LIMIT 500", (wid,))]


def detail(c, wid, identifier):
    row = _instance(c, wid, identifier)
    result = dict(row)
    result.pop("request_hash", None)
    result.pop("idempotency_key", None)
    result["definition"] = json.loads(result.pop("definition_json"))
    result["step_instances"] = [dict(x) for x in c.execute(
        "SELECT * FROM process_step_instances WHERE instance_id=? ORDER BY position,id", (identifier,))]
    result["task_links"] = [dict(x) for x in c.execute(
        """SELECT l.*,t.title AS task_title,t.status AS task_status,t.assigned_to
           FROM process_task_links l JOIN tasks t ON t.id=l.task_id
           WHERE l.instance_id=? ORDER BY l.id""", (identifier,))]
    result["events"] = [dict(x) | {"details": json.loads(x["details_json"])} for x in c.execute(
        "SELECT * FROM process_events WHERE instance_id=? ORDER BY id", (identifier,))]
    import process_forms
    result["form_submissions"] = process_forms.summaries(c,wid,identifier)
    return result


def link_task(c, wid, identifier, task_id, actor):
    instance = _instance(c, wid, identifier)
    task_id = _positive(task_id, "task")
    if not c.execute("SELECT 1 FROM tasks WHERE workspace_id=? AND id=?", (wid, task_id)).fetchone():
        raise ValueError("Task is not in this workspace")
    if c.execute("SELECT 1 FROM process_task_links WHERE task_id=?", (task_id,)).fetchone():
        raise FileExistsError("Task already belongs to a process")
    step = c.execute("""SELECT id,step_key FROM process_step_instances
       WHERE instance_id=? AND status='active' ORDER BY id LIMIT 1""", (identifier,)).fetchone()
    if not step:
        raise ValueError("Process has no active step")
    c.execute("""INSERT INTO process_task_links
       (workspace_id,instance_id,step_instance_id,task_id,linked_by) VALUES(?,?,?,?,?)""",
       (wid, identifier, step["id"], task_id, actor))
    _event(c, wid, identifier, "task_linked", actor, {"task_id": task_id, "step_key": step["step_key"]})
    return {"ok": True, "task_id": task_id, "instance_id": identifier}


def task_context(c, wid, task_id):
    row = c.execute("""SELECT l.instance_id, i.version, i.status, s.step_key,
       v.definition_json FROM process_task_links l
       JOIN process_instances i ON i.id=l.instance_id AND i.workspace_id=l.workspace_id
       JOIN process_step_instances s ON s.id=l.step_instance_id
       JOIN process_versions v ON v.definition_id=i.definition_id AND v.version=i.version
       WHERE l.workspace_id=? AND l.task_id=?""", (wid, task_id)).fetchone()
    if not row:
        return None
    pinned = json.loads(row["definition_json"])
    step = next(s for s in pinned["steps"] if s["key"] == row["step_key"])
    return {"instance_id": row["instance_id"], "version": row["version"],
            "process_name": pinned["name"], "step_key": row["step_key"],
            "step_title": step["title"], "status": row["status"]}


def is_bound(c, wid, task_id):
    return c.execute("SELECT 1 FROM process_task_links WHERE workspace_id=? AND task_id=?", (wid, task_id)).fetchone() is not None
