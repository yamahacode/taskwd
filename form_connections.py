"""Internal Form → existing TaskAFDY features connector.

A saved connection is a managed *form_submitted* workflow, not a second
event dispatcher. No scripts, arbitrary SQL or external network calls.
All lookups and generated records are scoped to the same workspace.
"""
import json
import re
from datetime import datetime, date

SCHEMA = """
CREATE TABLE IF NOT EXISTS form_connections(
 form_id INTEGER PRIMARY KEY REFERENCES forms(id) ON DELETE CASCADE,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 workflow_id INTEGER UNIQUE REFERENCES workflows(id) ON DELETE SET NULL,
 config_json TEXT NOT NULL DEFAULT '{}',
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_form_connections_workflow ON form_connections(workspace_id,workflow_id);
CREATE TABLE IF NOT EXISTS form_generated_links(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 submission_id INTEGER NOT NULL REFERENCES form_submissions(id) ON DELETE CASCADE,
 workflow_id INTEGER REFERENCES workflows(id) ON DELETE SET NULL,
 record_type TEXT NOT NULL CHECK(record_type IN ('work_item','task','event')),
 record_id INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(submission_id,workflow_id,record_type,record_id)
);
CREATE INDEX IF NOT EXISTS idx_form_links_submission ON form_generated_links(workspace_id,submission_id);
CREATE INDEX IF NOT EXISTS idx_form_links_record ON form_generated_links(workspace_id,record_type,record_id);
"""
PRIORITIES = ("low","medium","high","urgent")
TITLE_FIELDS = ("text","textarea","select","radio")
CHOICE_FIELDS = ("select","radio")


def defaults():
    return {
        "enabled": False,
        "work_item": {"enabled": True, "title_field": "", "description_field": "", "existing_id": None},
        "task": {"enabled": True, "title_field": "", "priority_field": "", "priority_map": {},
                 "priority_default": "medium", "assignee_mode": "none", "assignee_id": None,
                 "assignee_field": "", "assignee_map": {}, "due_date_field": ""},
        "calendar": {"enabled": False, "title_field": "", "date_field": "", "start_time": "09:00", "end_time": "09:30"}
    }


def form_fields(c, wid, fid):
    row=c.execute("SELECT * FROM forms WHERE id=? AND workspace_id=?",(fid,wid)).fetchone()
    if not row: raise ValueError("Form not found in this workspace")
    return row,{f["id"]: f for f in json.loads(row["fields_json"])}


def _bool(obj,key):
    val=obj.get(key,False)
    if type(val) is not bool: raise ValueError(f"{key.replace('_',' ').capitalize()} must be yes or no")
    return val


def _field(obj,key,fields,types=None):
    val=obj.get(key,"")
    if not isinstance(val,str): raise ValueError(f"Invalid mapping: {key}")
    if not val: return ""
    if val not in fields: raise ValueError(f"Field '{val}' is not available in this form")
    if types and fields[val]["type"] not in types:
        raise ValueError(f"{key.replace('_',' ').capitalize()} requires a {' or '.join(types)} field")
    return val


def _member(c,wid,value):
    if type(value) is not int or value<=0: raise ValueError("Choose a valid workspace member")
    if not c.execute("SELECT 1 FROM members WHERE workspace_id=? AND user_id=?",(wid,value)).fetchone():
        raise ValueError("Selected assignee is not in this workspace")
    return value


def _choices(c,wid,source,fields,mapping,allowed_values,kind):
    if not isinstance(mapping,dict) or len(mapping)>20: raise ValueError(f"Invalid {kind} option mapping")
    if not source and mapping: raise ValueError(f"Choose a {kind} field before mapping its options")
    opts=fields[source]["options"] if source else []
    result={}
    for key,val in mapping.items():
        if not isinstance(key,str) or key not in opts: raise ValueError(f"Unknown {kind} choice: {key}")
        if kind=="priority":
            if val not in allowed_values: raise ValueError(f"Invalid priority for {key}")
        elif val not in (None,""):
            val=_member(c,wid,val)
        else:
            val=None
        result[key]=val
    return result


def _time(value,field):
    if not isinstance(value,str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",value):
        raise ValueError(f"{field} must be HH:MM in 24-hour time")
    return value


def validate(c,wid,fid,raw):
    row,fields=form_fields(c,wid,fid)
    if not isinstance(raw,dict): raise ValueError("Invalid connection configuration")
    config=defaults()
    config["enabled"]=_bool(raw,"enabled")
    for target in ("work_item","task","calendar"):
        supplied=raw.get(target,{})
        if not isinstance(supplied,dict): raise ValueError(f"Invalid {target} mapping")
        config[target]["enabled"]=_bool(supplied,"enabled") if "enabled" in supplied else config[target]["enabled"]
    if config["enabled"] and not any(config[t]["enabled"] for t in ("work_item","task","calendar")):
        raise ValueError("Enable at least one destination before activating")
    wi=config["work_item"]; source=raw.get("work_item",{})
    wi["title_field"]=_field(source,"title_field",fields,TITLE_FIELDS)
    wi["description_field"]=_field(source,"description_field",fields,("text","textarea"))
    existing=source.get("existing_id")
    if existing in ("",None): existing=None
    if existing is not None:
        if type(existing) is not int or existing<=0: raise ValueError("Choose a valid Work Item")
        if not c.execute("SELECT 1 FROM projects WHERE workspace_id=? AND id=?",(wid,existing)).fetchone():
            raise ValueError("Work Item is not in this workspace")
    wi["existing_id"]=existing
    task=config["task"]; source=raw.get("task",{})
    task["title_field"]=_field(source,"title_field",fields,TITLE_FIELDS)
    task["priority_field"]=_field(source,"priority_field",fields,CHOICE_FIELDS)
    task["priority_default"]=source.get("priority_default","medium")
    if task["priority_default"] not in PRIORITIES: raise ValueError("Choose a valid default priority")
    task["priority_map"]=_choices(c,wid,task["priority_field"],fields,source.get("priority_map",{}),PRIORITIES,"priority")
    task["due_date_field"]=_field(source,"due_date_field",fields,("date",))
    mode=source.get("assignee_mode","none")
    if mode not in ("none","submitter","fixed","field"): raise ValueError("Invalid assignee mode")
    task["assignee_mode"]=mode
    task["assignee_id"]=_member(c,wid,source.get("assignee_id")) if mode=="fixed" else None
    task["assignee_field"]=_field(source,"assignee_field",fields,CHOICE_FIELDS) if mode=="field" else ""
    if mode=="field" and not task["assignee_field"]: raise ValueError("Select the team choice field")
    task["assignee_map"]=_choices(c,wid,task["assignee_field"],fields,source.get("assignee_map",{}) if mode=="field" else {},None,"assignee")
    cal=config["calendar"]; source=raw.get("calendar",{})
    cal["title_field"]=_field(source,"title_field",fields,TITLE_FIELDS)
    cal["date_field"]=_field(source,"date_field",fields,("date",))
    cal["start_time"]=_time(source.get("start_time","09:00"),"Calendar start time")
    cal["end_time"]=_time(source.get("end_time","09:30"),"Calendar end time")
    if cal["start_time"]>=cal["end_time"]: raise ValueError("Calendar end time must be after start time")
    if cal["enabled"] and not cal["date_field"]:
        raise ValueError("Select a date field for the calendar event")
    if wi["enabled"] and wi["existing_id"] is not None:
        raise ValueError("Choose either Create Work Item or an existing Work Item")
    if not wi["enabled"] and wi["existing_id"] is not None and not task["enabled"]:
        raise ValueError("An existing Work Item can only be used with a task")
    return config


def readable(c,wid,fid):
    row,_=form_fields(c,wid,fid)
    connection=c.execute("SELECT * FROM form_connections WHERE workspace_id=? AND form_id=?",(wid,fid)).fetchone()
    result=json.loads(connection["config_json"]) if connection else defaults()
    active=False
    if connection and connection["workflow_id"]:
        wf=c.execute("SELECT enabled FROM workflows WHERE id=? AND workspace_id=?",(connection["workflow_id"],wid)).fetchone()
        active=bool(wf and wf["enabled"])
    return {"form_id":fid,"form_status":row["status"],"workflow_id":connection["workflow_id"] if connection else None,
            "active":active,"config":result}


def save(c,wid,fid,raw,uid):
    import workflow_engine as automation
    config=validate(c,wid,fid,raw)
    form,_=form_fields(c,wid,fid)
    active=bool(config["enabled"] and form["status"]=="published")
    definition=automation.validate(c,wid,{
        "name":("Form connection: "+form["name"])[:100],
        "description":"Managed by Admin > Form Builder > Connections",
        "trigger":"form_submitted",
        "enabled":active,
        "conditions":[{"field":"form_id","operator":"is","value":fid}],
        "actions":[{"type":"apply_form_connection","form_id":fid}],
        "custom_controls":[]
    })
    previous=c.execute("SELECT workflow_id FROM form_connections WHERE form_id=? AND workspace_id=?",(fid,wid)).fetchone()
    flow_id=previous["workflow_id"] if previous else None
    if flow_id and c.execute("SELECT 1 FROM workflows WHERE id=? AND workspace_id=?",(flow_id,wid)).fetchone():
        c.execute("""UPDATE workflows SET name=?,description=?,enabled=?,trigger_type=?,
            conditions_json=?,actions_json=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=?""",
            (definition["name"],definition["description"],int(active),definition["trigger"],
             json.dumps(definition["conditions"]),json.dumps(definition["actions"]),flow_id,wid))
    else:
        cur=c.execute("""INSERT INTO workflows(workspace_id,created_by,name,description,trigger_type,
            conditions_json,actions_json,enabled,custom_controls_json) VALUES(?,?,?,?,?,?,?,?,?)""",
            (wid,uid,definition["name"],definition["description"],definition["trigger"],
             json.dumps(definition["conditions"]),json.dumps(definition["actions"]),int(active),"[]"))
        flow_id=cur.lastrowid
    automation.snapshot(c,wid,flow_id,uid)
    c.execute("""INSERT INTO form_connections(form_id,workspace_id,workflow_id,config_json) VALUES(?,?,?,?)
        ON CONFLICT(form_id) DO UPDATE SET workflow_id=excluded.workflow_id,config_json=excluded.config_json,
        updated_at=CURRENT_TIMESTAMP""",(fid,wid,flow_id,json.dumps(config)))
    return readable(c,wid,fid)


def sync_form_status(c,wid,fid):
    row=c.execute("""SELECT f.status,fc.config_json,fc.workflow_id FROM form_connections fc
      JOIN forms f ON f.id=fc.form_id WHERE fc.workspace_id=? AND fc.form_id=?""",(wid,fid)).fetchone()
    if row and row["workflow_id"]:
        enabled=bool(json.loads(row["config_json"]).get("enabled") and row["status"]=="published")
        c.execute("UPDATE workflows SET enabled=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=?",
                  (int(enabled),row["workflow_id"],wid))


def _title(fields,answers,field,form_name,subid):
    val=answers.get(field) if field else None
    if isinstance(val,(str,int,float)): val=str(val).strip()
    else: val=""
    return (val or f"{form_name} · #{subid}").strip()


def _due_date(answers,key):
    if not key: return None
    value=answers.get(key)
    if value in ("",None): return None
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
        raise ValueError("Mapped completion date is invalid")
    try: datetime.strptime(value,"%Y-%m-%d")
    except ValueError: raise ValueError("Mapped completion date is invalid")
    return value


def resolve(c,wid,fid,config,answers,uid=None,subid="preview"):
    form,fields=form_fields(c,wid,fid)
    if not isinstance(answers,dict) or any(k not in fields for k in answers):
        raise ValueError("Preview answers contain an unknown field")
    wi=config["work_item"]; t=config["task"]; cal=config["calendar"]
    out={"work_item":None,"task":None,"calendar":None,"warnings":[]}
    if wi["enabled"]:
        out["work_item"]={"name":_title(fields,answers,wi["title_field"],form["name"],subid),
                          "description":str(answers.get(wi["description_field"]) or "")[:500] if wi["description_field"] else "",
                          "mode":"create"}
    elif wi["existing_id"]:
        ref=c.execute("SELECT name FROM projects WHERE workspace_id=? AND id=?",(wid,wi["existing_id"])).fetchone()
        if not ref: raise ValueError("Linked Work Item no longer exists")
        out["work_item"]={"id":wi["existing_id"],"name":ref["name"],"mode":"existing"}
    if t["enabled"]:
        title=_title(fields,answers,t["title_field"],form["name"],subid)
        priority=t["priority_map"].get(answers.get(t["priority_field"])) if t["priority_field"] else None
        if not priority: priority=t["priority_default"]
        assignee=None
        preview_submitter=t["assignee_mode"]=="submitter" and subid=="preview"
        if t["assignee_mode"]=="submitter" and not preview_submitter: assignee=uid
        elif t["assignee_mode"]=="fixed": assignee=t["assignee_id"]
        elif t["assignee_mode"]=="field":
            ans=answers.get(t["assignee_field"])
            assignee=t["assignee_map"].get(ans)
            if ans and assignee is None: out["warnings"].append("No team member mapped for this answer; task will be unassigned.")
        if assignee is not None: _member(c,wid,assignee)
        member=c.execute("SELECT u.name FROM users u JOIN members m ON m.user_id=u.id WHERE u.id=? AND m.workspace_id=?",
                         (assignee,wid)).fetchone() if assignee else None
        due=_due_date(answers,t["due_date_field"])
        out["task"]={"title":title,"priority":priority,"assigned_to":assignee,
                     "assignee_name":"Employee submitting the form" if preview_submitter else
                     (member["name"] if member else "Unassigned"),"due_date":due}
        if t["due_date_field"] and not due: out["warnings"].append("No completion date supplied; task will have no calendar deadline.")
    if cal["enabled"]:
        due=_due_date(answers,cal["date_field"])
        if due:
            out["calendar"]={"title":_title(fields,answers,cal["title_field"],form["name"],subid),
                             "start_at":due+"T"+cal["start_time"]+":00",
                             "end_at":due+"T"+cal["end_time"]+":00"}
        else: out["warnings"].append("No calendar date supplied; no separate event will be created.")
    return out


def preview(c,wid,fid,raw,answers,uid):
    config=validate(c,wid,fid,raw)
    out=resolve(c,wid,fid,config,answers,uid)
    out["dry_run"]=True
    out["enabled"]=config["enabled"]
    out["note"]="This preview does not create or modify records."
    return out


def record_link(c,wid,subid,workflow_id,kind,record_id):
    if kind not in ("work_item","task","event"): raise ValueError("Unknown generated record type")
    c.execute("""INSERT OR IGNORE INTO form_generated_links(workspace_id,submission_id,workflow_id,record_type,record_id)
      VALUES(?,?,?,?,?)""",(wid,subid,workflow_id,kind,record_id))


def execute(c,wid,entity,flow,ctx):
    fid=entity["form_id"]
    row=c.execute("SELECT * FROM form_connections WHERE workspace_id=? AND form_id=? AND workflow_id=?",
                  (wid,fid,flow["id"])).fetchone()
    if not row: raise ValueError("Form connection was removed; disable and reconnect the workflow")
    config=json.loads(row["config_json"])
    if not config.get("enabled"): raise ValueError("Form connection is disabled")
    if c.execute("""SELECT 1 FROM form_generated_links WHERE workspace_id=? AND submission_id=?
       AND workflow_id=? LIMIT 1""",(wid,entity["id"],flow["id"])).fetchone():
        return "Submission already connected; skipped duplicate execution"
    answers=json.loads(entity["answers_json"])
    output=resolve(c,wid,fid,config,answers,entity.get("submitted_by"),entity["id"])
    result=[]
    work=output["work_item"]
    new_id=None
    if work and work["mode"]=="create":
        cur=c.execute("""INSERT INTO projects(workspace_id,name,description,color)
             VALUES(?,?,?,'#009FE3')""",(wid,work["name"][:120],work["description"]))
        new_id=cur.lastrowid
        ctx.setdefault("links",[]).append(("work_item",new_id))
        result.append("Work Item")
    elif work: new_id=work["id"]
    task=output["task"]
    if task:
        title=task["title"][:180]
        cur=c.execute("""INSERT INTO tasks(workspace_id,project_id,title,description,status,priority,due_date,assigned_to,created_by)
          VALUES(?,?,?,'Generated from internal form','todo',?,?,?,?)""",
          (wid,new_id,title,task["priority"],task["due_date"],task["assigned_to"],entity.get("submitted_by")))
        ctx.setdefault("links",[]).append(("task",cur.lastrowid))
        result.append("Task")
    event=output["calendar"]
    if event:
        cur=c.execute("""INSERT INTO events(workspace_id,title,start_at,end_at,notes)
             VALUES(?,?,?,?,?)""",(wid,event["title"][:180],event["start_at"],event["end_at"],
                          "Created from internal form submission #"+str(entity["id"])))
        ctx.setdefault("links",[]).append(("event",cur.lastrowid))
        result.append("Calendar event")
    return "Connected: "+(", ".join(result) or "no records")


def linked_records(c,wid,subid):
    result=[]
    tables={"work_item":("projects","name"),"task":("tasks","title"),"event":("events","title")}
    rows=c.execute("""SELECT * FROM form_generated_links WHERE workspace_id=? AND submission_id=?
                      ORDER BY id""",(wid,subid)).fetchall()
    for link in rows:
        table,label=tables[link["record_type"]]
        record=c.execute(f"SELECT {label} FROM {table} WHERE id=? AND workspace_id=?",
                         (link["record_id"],wid)).fetchone()
        result.append({"type":link["record_type"],"id":link["record_id"],
                       "name":record[label] if record else "Record no longer available",
                       "available":bool(record),"workflow_id":link["workflow_id"]})
    return result


def source_for(c,wid,kind,record_id):
    link=c.execute("""SELECT l.submission_id,s.form_id,s.submitted_by FROM form_generated_links l
        JOIN form_submissions s ON s.id=l.submission_id AND s.workspace_id=l.workspace_id
        WHERE l.workspace_id=? AND l.record_type=? AND l.record_id=? ORDER BY l.id DESC LIMIT 1""",
        (wid,kind,record_id)).fetchone()
    return dict(link) if link else None
