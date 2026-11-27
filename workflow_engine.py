"""Bounded, local-only TaskAFDY workflow engine.

Rules are structured JSON, never executable expressions or arbitrary SQL.
Workflow actions do not re-enter the dispatcher, preventing automation loops.
"""
import json
import sqlite3
from datetime import date, timedelta

TRIGGERS = {
    "task_created": "Task created",
    "task_status_changed": "Task status changed",
    "task_priority_changed": "Task priority changed",
    "task_due_today": "Task due today",
    "task_due_soon": "Task due in 1–3 days",
    "task_overdue": "Task overdue",
    "approval_required": "Process approval required",
    "integration_failed": "Outgoing webhook delivery exhausted",
    "work_item_created": "Work Item created",
    "invoice_paid": "Invoice marked paid",
    "form_submitted": "Internal form submitted",
    "webhook_received": "Incoming webhook received",
}
TASK_EVENTS = {"task_created", "task_status_changed", "task_priority_changed",
               "task_due_today","task_due_soon","task_overdue","approval_required"}
ENTITY_TYPES = {**{name: "tasks" for name in TASK_EVENTS}, "work_item_created": "projects", "invoice_paid": "invoices", "form_submitted": "form_submissions", "webhook_received": "incoming_webhook_events", "integration_failed": "outgoing_deliveries"}
STATUSES = ("backlog", "todo", "progress", "done")
PRIORITIES = ("low", "medium", "high", "urgent")
CONDITION_FIELDS = {
    "tasks": ("status", "priority", "title", "work_item_id", "assigned_to"),
    "projects": ("name",),
    "invoices": ("status", "currency", "invoice_number"),
    "form_submissions": ("form_id", "submitted_by"),
    "incoming_webhook_events": ("webhook_name", "webhook_id"),
    "outgoing_deliveries": ("hook_id", "attempts", "status"),
}
ACTION_LABELS = {
    "set_status": "Move task to",
    "set_priority": "Set task priority",
    "add_comment": "Add task comment",
    "assign_task": "Assign task to",
    "create_task": "Create follow-up task",
    "create_work_item": "Create Work Item",
    "set_review_status": "Update form review status",
    "apply_form_connection": "Apply form field connections",
    "run_workflow": "Run linked child workflow",
    "send_webhook": "Queue outgoing webhook",
    "create_alert": "Create an in-app alert",
}
TASK_ACTIONS = ("set_status", "set_priority", "add_comment", "assign_task", "create_task", "run_workflow", "send_webhook","create_alert")
OTHER_ACTIONS = ("create_task", "run_workflow", "send_webhook","create_alert")
FORM_ACTIONS = ("create_work_item", "create_task", "set_review_status", "apply_form_connection", "run_workflow", "send_webhook","create_alert")
WEBHOOK_ACTIONS = ("create_work_item", "create_task", "run_workflow", "send_webhook","create_alert")
ALERT_ONLY_ACTIONS = ("create_alert","run_workflow")
MAX_CONDITIONS = 6
MAX_ACTIONS = 8

SCHEMA = """
CREATE TABLE IF NOT EXISTS workflows(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 name TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 trigger_type TEXT NOT NULL,
 conditions_json TEXT NOT NULL DEFAULT '[]',
 actions_json TEXT NOT NULL DEFAULT '[]',
 enabled INTEGER NOT NULL DEFAULT 0,
 custom_controls_json TEXT NOT NULL DEFAULT '[]',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 child_only INTEGER NOT NULL DEFAULT 0,
 archived_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_workflows_enabled ON workflows(workspace_id,enabled,trigger_type);
CREATE TABLE IF NOT EXISTS workflow_runs(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 workflow_id INTEGER REFERENCES workflows(id) ON DELETE SET NULL,
 workflow_name TEXT NOT NULL,
 trigger_type TEXT NOT NULL,
 entity_type TEXT NOT NULL,
 entity_id INTEGER NOT NULL,
 result TEXT NOT NULL,
 details TEXT NOT NULL DEFAULT '',
 workflow_version INTEGER,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_workflow_runs ON workflow_runs(workspace_id,id DESC);
CREATE TABLE IF NOT EXISTS workflow_versions(
 workflow_id INTEGER NOT NULL REFERENCES workflows(id) ON DELETE CASCADE,
 version INTEGER NOT NULL,
 definition_json TEXT NOT NULL,
 created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(workflow_id, version)
);
CREATE TABLE IF NOT EXISTS workflow_drafts(
 workflow_id INTEGER PRIMARY KEY REFERENCES workflows(id) ON DELETE CASCADE,
 base_version INTEGER NOT NULL,
 definition_json TEXT NOT NULL,
 edited_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS workflow_run_links(
 parent_run_id INTEGER NOT NULL REFERENCES workflow_runs(id) ON DELETE CASCADE,
 child_run_id INTEGER NOT NULL REFERENCES workflow_runs(id) ON DELETE CASCADE,
 PRIMARY KEY(parent_run_id,child_run_id)
);
CREATE TABLE IF NOT EXISTS workflow_scheduled_events(
 workflow_id INTEGER NOT NULL REFERENCES workflows(id) ON DELETE CASCADE,
 entity_id INTEGER NOT NULL,
 day TEXT NOT NULL,
 PRIMARY KEY(workflow_id,entity_id,day)
);
"""

def _text(raw, field, maximum=200, required=True):
    if not isinstance(raw, str) or (required and not raw.strip()) or len(raw) > maximum:
        raise ValueError(f"{field} must be {'nonempty and ' if required else ''}{maximum} characters or fewer")
    return raw.strip()

def _id(raw, field):
    # bool is not an integer identifier.
    if type(raw) is not int or raw <= 0:
        raise ValueError(f"Select a valid {field}")
    return raw

def _ref(c, wid, table, item_id):
    if not c.execute(f"SELECT 1 FROM {table} WHERE workspace_id=? AND id=?", (wid,item_id)).fetchone():
        raise ValueError("The selected reference is not in this workspace")

def _member(c, wid, user_id):
    if not c.execute("SELECT 1 FROM members WHERE workspace_id=? AND user_id=?", (wid,user_id)).fetchone():
        raise ValueError("Selected assignee is not in this workspace")

def validate(c, wid, raw, workflow_id=None):
    if not isinstance(raw, dict): raise ValueError("Invalid workflow definition")
    name=_text(raw.get("name"), "Name", 100)
    description=_text(raw.get("description",""), "Description", 400, required=False)
    trigger=raw.get("trigger")
    if not isinstance(trigger, str) or trigger not in TRIGGERS: raise ValueError("Choose a supported trigger")
    enabled=raw.get("enabled", False)
    child_only=raw.get("child_only",False)
    if type(child_only) is not bool:raise ValueError("Child-only flag must be true or false")
    if type(enabled) is not bool: raise ValueError("Enabled must be true or false")
    conds=raw.get("conditions", [])
    actions=raw.get("actions")
    if not isinstance(conds,list) or len(conds)>MAX_CONDITIONS:
        raise ValueError(f"Use at most {MAX_CONDITIONS} conditions")
    if not isinstance(actions,list) or not 1<=len(actions)<=MAX_ACTIONS:
        raise ValueError(f"Add between 1 and {MAX_ACTIONS} actions")
    controls=raw.get("custom_controls", [])
    if not isinstance(controls,list) or len(controls)>8:
        raise ValueError("Use at most 8 custom controls")
    valid_controls=[]
    keys=set()
    for control in controls:
        if not isinstance(control,dict): raise ValueError("Invalid custom control")
        key=_text(control.get("key"),"Control key",32).lower()
        if not __import__("re").fullmatch(r"[a-z][a-z0-9_]*",key) or key in keys:
            raise ValueError("Control keys must be unique letters, numbers or underscores")
        keys.add(key)
        label=_text(control.get("label"),"Control label",80)
        control_type=control.get("type","text")
        if control_type not in ("text","number","choice"):
            raise ValueError("Unsupported custom control type")
        default=_text(str(control.get("default","")),"Control default",180,required=False)
        if control_type=="number":
            try: float(default)
            except ValueError: raise ValueError("Number controls require a numeric default")
        valid_controls.append({"key":key,"label":label,"type":control_type,"default":default})
    entity=ENTITY_TYPES[trigger]
    valid_conditions=[]
    scoped_form_id=None
    if trigger=="form_submitted":
        for cond in conds:
            if isinstance(cond,dict) and cond.get("field")=="form_id" and cond.get("operator","is")=="is":
                scoped_form_id=_id(cond.get("value"),"form")
                _ref(c,wid,"forms",scoped_form_id)
                break
        if not scoped_form_id:
            raise ValueError("Form-submitted workflows need a Form is condition")
        form=c.execute("SELECT fields_json FROM forms WHERE workspace_id=? AND id=?",
                       (wid,scoped_form_id)).fetchone()
        form_fields={f["id"]:f for f in json.loads(form["fields_json"])}
    for cond in conds:
        if not isinstance(cond, dict): raise ValueError("Invalid condition")
        field=cond.get("field")
        answer_key=field[7:] if isinstance(field,str) and field.startswith("answer:") else None
        if answer_key:
            if trigger!="form_submitted" or answer_key not in form_fields or form_fields[answer_key]["type"]=="file":
                raise ValueError("Answer field is not available for this form")
        elif field not in CONDITION_FIELDS[entity]:
            raise ValueError("Condition field is not available for this trigger")
        op=cond.get("operator","is")
        if op not in ("is", "is_not", "contains"): raise ValueError("Unsupported comparison")
        if op=="contains" and field not in ("title","name","invoice_number","webhook_name") and not (
            answer_key and form_fields[answer_key]["type"] in ("text","textarea","email")):
            raise ValueError("Contains is only supported for text fields")
        value=cond.get("value")
        if field in ("work_item_id","assigned_to","form_id","submitted_by","webhook_id"):
            value=_id(value,"condition value")
            if field=="work_item_id": _ref(c,wid,"projects",value)
            elif field=="webhook_id":
                if not c.execute("SELECT 1 FROM incoming_webhooks WHERE workspace_id=? AND id=?",(wid,value)).fetchone():
                    raise ValueError("Webhook is not in this workspace")
            elif field=="form_id": _ref(c,wid,"forms",value)
            else: _member(c,wid,value)
        else:
            value=_text(value,"Condition value",150)
            if answer_key and form_fields[answer_key]["type"] in ("select","radio"):
                if value not in form_fields[answer_key]["options"]: raise ValueError("Invalid answer option")
            if answer_key and form_fields[answer_key]["type"]=="checkbox" and value not in ("true","false"):
                raise ValueError("Checkbox comparison must be true or false")
            if field=="status" and entity=="tasks" and value not in STATUSES: raise ValueError("Invalid task status")
            if field=="status" and entity=="invoices" and value not in ("paid","unpaid"): raise ValueError("Invalid invoice status")
            if field=="priority" and value not in PRIORITIES: raise ValueError("Invalid task priority")
            if field=="currency" and value not in ("EUR","USD","GBP","CAD","AUD","INR"): raise ValueError("Invalid currency")
        valid_conditions.append({"field":field,"operator":op,"value":value})
    allowed=(ALERT_ONLY_ACTIONS if trigger in ("approval_required","integration_failed") else
             TASK_ACTIONS if entity=="tasks" else FORM_ACTIONS if trigger=="form_submitted"
             else WEBHOOK_ACTIONS if trigger=="webhook_received" else OTHER_ACTIONS)
    valid_actions=[]
    for action in actions:
        if not isinstance(action,dict): raise ValueError("Invalid action")
        kind=action.get("type")
        if kind not in allowed: raise ValueError("Action not available for this trigger")
        if kind=="create_alert":
            severity=action.get("severity")
            if severity not in ("critical","warning","info"): raise ValueError("Invalid alert severity")
            recipient=action.get("recipient")
            if recipient not in ("actor","assignee","member","owners","admins"):
                raise ValueError("Invalid alert recipient")
            if recipient=="assignee" and entity!="tasks":
                raise ValueError("Assignee recipient is available only for task triggers")
            if recipient=="actor" and trigger in ("task_due_today","task_due_soon",
                    "task_overdue","webhook_received","integration_failed"):
                raise ValueError("This trigger has no signed-in actor; choose a workspace recipient")
            member_id=None
            if recipient=="member":
                member_id=_id(action.get("user_id"),"alert recipient")
                _member(c,wid,member_id)
            title=_text(action.get("title"),"Alert title",140)
            message=_text(action.get("message"),"Alert message",600)
            escalation=action.get("escalate_after_minutes",0)
            if type(escalation) is not int or not 0<=escalation<=10080:
                raise ValueError("Alert escalation must be 0–10080 minutes")
            valid_actions.append({"type":"create_alert","severity":severity,
                "recipient":recipient,"user_id":member_id,"title":title,"message":message,
                "escalate_after_minutes":escalation})
            continue
        if kind=="send_webhook":
            hook_id=_id(action.get("hook_id"),"outgoing webhook")
            hook=c.execute("""SELECT id FROM outgoing_hooks
                 WHERE id=? AND workspace_id=? AND enabled=1""",(hook_id,wid)).fetchone()
            if not hook:raise ValueError("Outgoing webhook is not enabled in this workspace")
            valid_actions.append({"type":"send_webhook","hook_id":hook_id})
            continue
        if kind=="run_workflow":
            target=_id(action.get("workflow_id"),"child workflow")
            child=c.execute("SELECT * FROM workflows WHERE id=? AND workspace_id=?",(target,wid)).fetchone()
            if not child or child["archived_at"] is not None: raise ValueError("Child workflow does not exist in this workspace")
            if child["trigger_type"]!=trigger: raise ValueError("Linked workflows must use the same trigger")
            mapping=action.get("input_mapping",{})
            if not isinstance(mapping,dict) or len(mapping)>12: raise ValueError("Invalid input mapping")
            controls={item["key"] for item in json.loads(child["custom_controls_json"])}
            mapped={}
            for key,source in mapping.items():
                if key not in controls: raise ValueError("Mapping target must be a child custom control")
                if not isinstance(source,str) or source not in CONDITION_FIELDS[entity]:
                    raise ValueError("Mapping source must be an available entity field")
                mapped[key]=source
            output_mapping=action.get("output_mapping",{})
            if not isinstance(output_mapping,dict) or len(output_mapping)>8:
                raise ValueError("Invalid output mapping")
            output_fields={"created_task_id","work_item_id"}
            outputs={}
            for destination,source in output_mapping.items():
                if not isinstance(destination,str) or not __import__("re").fullmatch(r"[a-z][a-z0-9_]{0,31}",destination):
                    raise ValueError("Output destination must be a short lowercase identifier")
                if source not in output_fields:raise ValueError("Unsupported child output source")
                outputs[destination]=source
            on_failure=action.get("on_failure","fail")
            if on_failure not in ("fail","continue"):raise ValueError("Invalid failure handling")
            valid_actions.append({"type":kind,"workflow_id":target,
                                  "input_mapping":mapped,"output_mapping":outputs,"on_failure":on_failure})
            continue
        if kind=="set_status":
            value=action.get("value")
            if value not in STATUSES: raise ValueError("Invalid task status")
            valid_actions.append({"type":kind,"value":value})
        elif kind=="set_priority":
            value=action.get("value")
            if value not in PRIORITIES: raise ValueError("Invalid task priority")
            valid_actions.append({"type":kind,"value":value})
        elif kind=="add_comment":
            valid_actions.append({"type":kind,"body":_text(action.get("body"),"Comment",600)})
        elif kind=="assign_task":
            user_id=_id(action.get("user_id"),"assignee")
            _member(c,wid,user_id)
            valid_actions.append({"type":kind,"user_id":user_id})
        elif kind=="create_task":
            title=_text(action.get("title"),"Follow-up title",140)
            priority=action.get("priority","medium")
            if priority not in PRIORITIES: raise ValueError("Invalid follow-up priority")
            new_action={"type":kind,"title":title,"priority":priority}
            if trigger=="form_submitted":
                project_id=action.get("work_item_id")
                if project_id not in (None,""):
                    project_id=_id(project_id,"work item")
                    _ref(c,wid,"projects",project_id)
                else: project_id=None
                new_action["work_item_id"]=project_id
            valid_actions.append(new_action)
        elif kind=="create_work_item":
            title=_text(action.get("name"),"Work Item name",120)
            desc=_text(action.get("description",""),"Work Item description",500,required=False)
            valid_actions.append({"type":kind,"name":title,"description":desc})
        elif kind=="apply_form_connection":
            form_id=_id(action.get("form_id"),"form")
            _ref(c,wid,"forms",form_id)
            if form_id!=scoped_form_id:
                raise ValueError("Mapped connection must use the same form as its trigger")
            valid_actions.append({"type":kind,"form_id":form_id})
        elif kind=="set_review_status":
            status=action.get("value")
            if status not in ("in_review","completed","rejected"):
                raise ValueError("Choose a review status")
            valid_actions.append({"type":kind,"value":status})
    validate_links(c,wid,valid_actions,workflow_id)
    return {"name":name,"description":description,"trigger":trigger,
            "conditions":valid_conditions,"actions":valid_actions,"enabled":enabled,"child_only":child_only,"custom_controls":valid_controls}

def readable(row):
    obj=dict(row)
    obj["trigger"]=obj.pop("trigger_type")
    obj["conditions"]=json.loads(obj.pop("conditions_json"))
    obj["actions"]=json.loads(obj.pop("actions_json"))
    obj["enabled"]=bool(obj["enabled"])
    obj["child_only"]=bool(obj.get("child_only",0))
    obj["custom_controls"]=json.loads(obj.pop("custom_controls_json","[]"))
    return obj

def list_rules(c, wid):
    return [readable(r) for r in c.execute(
        "SELECT * FROM workflows WHERE workspace_id=? AND archived_at IS NULL ORDER BY id DESC",(wid,))]

def list_runs(c, wid, limit=70):
    return [dict(r) for r in c.execute("""
        SELECT r.*,p.workflow_name AS parent_workflow FROM workflow_runs r
        LEFT JOIN workflow_run_links l ON l.child_run_id=r.id
        LEFT JOIN workflow_runs p ON p.id=l.parent_run_id
        WHERE r.workspace_id=? ORDER BY r.id DESC LIMIT ?""",(wid,min(limit,200)))]

def get_entity(c, wid, trigger, entity_id):
    table=ENTITY_TYPES[trigger]
    if table=="outgoing_deliveries":
        row=c.execute("""SELECT id,workspace_id,hook_id,attempts,status
            FROM outgoing_deliveries WHERE id=? AND workspace_id=?""",
            (entity_id,wid)).fetchone()
    elif table=="form_submissions":
        row=c.execute("""SELECT s.*,f.name AS live_form_name,u.name AS submitter_name
            FROM form_submissions s JOIN forms f ON s.form_id=f.id
            LEFT JOIN users u ON s.submitted_by=u.id
            WHERE s.id=? AND s.workspace_id=?""",(entity_id,wid)).fetchone()
    else:
        row=c.execute(f"SELECT * FROM {table} WHERE id=? AND workspace_id=?",(entity_id,wid)).fetchone()
    if row is None: raise ValueError("Record not found in this workspace")
    obj=dict(row)
    if table=="tasks":obj["work_item_id"]=obj["project_id"]
    if table=="form_submissions":
        obj["form_name"]=obj["form_name"]
        for k,v in json.loads(obj["answers_json"]).items():
            obj["answer:"+k]=str(v).lower() if isinstance(v,bool) else str(v if v is not None else "")
    return obj

def matching(conditions, entity):
    for cond in conditions:
        actual=entity.get(cond["field"])
        expected=cond["value"]
        if cond["operator"]=="contains":
            ok=str(expected).casefold() in str(actual or "").casefold()
        else:
            ok=str(actual if actual is not None else "")==str(expected)
            if cond["operator"]=="is_not":ok=not ok
        if not ok:return False
    return True

def preview(c, wid, raw, entity_id):
    definition=validate(c,wid,raw)
    entity=get_entity(c,wid,definition["trigger"],_id(entity_id,"sample record"))
    matched=matching(definition["conditions"],entity)
    rendered_actions=[]
    control_flow={"custom_controls_json":json.dumps(definition["custom_controls"])}
    for action in definition["actions"] if matched else []:
        rendered=dict(action)
        for field in ("title","body"):
            if field in rendered: rendered[field]=_resolve_controls(rendered[field],control_flow,entity)
        if "name" in rendered: rendered["name"]=_resolve_controls(rendered["name"],control_flow,entity)
        if "description" in rendered: rendered["description"]=_resolve_controls(rendered["description"],control_flow,entity)
        rendered_actions.append(rendered)
    return {
        "matched":matched,"will_run":matched and bool(definition["actions"]),
        "entity_type":ENTITY_TYPES[definition["trigger"]],
        "entity_id":entity["id"],
        "name":entity.get("title") or entity.get("name") or entity.get("invoice_number"),
        "actions":rendered_actions,
        "message": "All conditions match. These actions would run." if matched else "Conditions did not match. No actions would run.",
        "dry_run":True
    }

def _resolve_controls(template, flow, entity=None):
    """Literal placeholder replacement: static controls plus validated form answers.

    No SQL, script, or recursive template evaluation. Unknown placeholders stay
    visible so admins can detect a misconfigured rule during preview.
    """
    import re
    controls=json.loads(flow["custom_controls_json"]) if "custom_controls_json" in flow.keys() else []
    values={item["key"]:str(item["default"]) for item in controls}
    values.update({"output."+key:str(value) for key,value in flow.get("_outputs",{}).items()})
    if entity and "form_id" in entity and "answers_json" in entity:
        values["form_name"]=entity["form_name"]
        values["submitter"]=entity.get("submitter_name") or "Employee"
        for key,value in json.loads(entity["answers_json"]).items():
            if isinstance(value,(str,int,float,bool)) and value is not None:
                values["answer."+key]=str(value).lower() if isinstance(value,bool) else str(value)
    if entity and "payload_json" in entity:
        for key,value in json.loads(entity["payload_json"]).items():
            if re.fullmatch(r"[a-z][a-z0-9_]{0,40}",key) and isinstance(value,(str,int,float,bool)) and value is not None:
                values["payload."+key]=str(value).lower() if isinstance(value,bool) else str(value)
        values["webhook_name"]=str(entity.get("webhook_name",""))
    return re.sub(r"\{\{([a-z][a-z0-9_.]*)\}\}",
                  lambda m: values.get(m.group(1),m.group(0)),template)


def _action(c, wid, flow, entity, action, actor_id, ctx=None):
    if ctx is None: ctx={}
    kind=action["type"]
    trigger=flow["trigger_type"]
    task_id=entity["id"]
    if kind=="create_alert":
        import alerts
        alert_entity=entity
        if action["recipient"]=="assignee":
            live=c.execute("SELECT assigned_to FROM tasks WHERE id=? AND workspace_id=?",
                           (task_id,wid)).fetchone()
            if live is None:raise ValueError("Task no longer belongs to this workspace")
            alert_entity={**entity,"assigned_to":live["assigned_to"]}
        recipients=alerts.target_members(c,wid,action["recipient"],alert_entity,actor_id,action.get("user_id"))
        title=_resolve_controls(action["title"],flow,entity).strip()[:140]
        message=_resolve_controls(action["message"],flow,entity).strip()[:600]
        if not title or not message: raise ValueError("Alert text resolved to empty")
        count=alerts.create(c,wid,recipients,flow["id"],action["severity"],
                            title,message,ENTITY_TYPES[trigger],task_id,
                            action.get("escalate_after_minutes",0))
        return "Created "+str(count)+" alert(s)"
    if kind=="send_webhook":
        import external_integrations
        delivery=external_integrations.enqueue_hook(c,wid,action["hook_id"],flow,entity)
        return "Queued outgoing webhook delivery #"+str(delivery)
    if kind=="set_status":
        import process_execution
        current=c.execute("SELECT status,assigned_to FROM tasks WHERE id=? AND workspace_id=?",
                          (task_id,wid)).fetchone()
        if current is None:
            raise ValueError("Task no longer exists in workspace")
        process_execution.bound_task_guard(c,wid,task_id,current["status"],
                                           action["value"],current["assigned_to"],
                                           current["assigned_to"])
        c.execute("UPDATE tasks SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=?",
                  (action["value"],task_id,wid))
        return "Set status to "+action["value"]
    if kind=="set_priority":
        c.execute("UPDATE tasks SET priority=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=?",
                  (action["value"],task_id,wid))
        return "Set priority to "+action["value"]
    if kind=="assign_task":
        _member(c,wid,action["user_id"])
        import process_execution
        current=c.execute("SELECT status,assigned_to FROM tasks WHERE id=? AND workspace_id=?",
                          (task_id,wid)).fetchone()
        if current is None:
            raise ValueError("Task no longer exists in workspace")
        process_execution.bound_task_guard(c,wid,task_id,current["status"],
                                           current["status"],current["assigned_to"],
                                           action["user_id"])
        c.execute("UPDATE tasks SET assigned_to=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=?",
                  (action["user_id"],task_id,wid))
        return "Assigned task"
    if kind=="add_comment":
        author=(c.execute("SELECT user_id FROM members WHERE workspace_id=? AND user_id=?",
                          (wid, flow["created_by"])).fetchone()
                if flow["created_by"] else None)
        if author is None:
            author=c.execute("""SELECT user_id FROM members WHERE workspace_id=?
                ORDER BY CASE role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END LIMIT 1""",(wid,)).fetchone()
        if author is None: raise ValueError("Workspace has no user to attribute the comment to")
        c.execute("INSERT INTO task_comments(task_id,user_id,body) VALUES(?,?,?)",
                  (task_id,author[0],"[Automation] "+_resolve_controls(action["body"],flow,entity)[:600]))
        return "Added task comment"
    if kind=="create_work_item":
        name=_resolve_controls(action["name"],flow,entity).strip()[:120]
        description=_resolve_controls(action["description"],flow,entity).strip()[:500]
        if not name: raise ValueError("Work Item name resolved to empty text")
        cur=c.execute("""INSERT INTO projects(workspace_id,name,description,color)
            VALUES(?,?,?,'#009FE3')""",(wid,name,description))
        ctx["work_item_id"]=cur.lastrowid
        if trigger=="form_submitted":
            ctx.setdefault("links",[]).append(("work_item",cur.lastrowid))
        return "Created Work Item: "+name
    if kind=="create_task":
        if trigger=="work_item_created": project_id=entity["id"]
        elif trigger=="form_submitted": project_id=ctx.get("work_item_id") or action.get("work_item_id")
        else: project_id=entity.get("project_id")
        if project_id is not None: _ref(c,wid,"projects",project_id)
        title=_resolve_controls(action["title"],flow,entity).strip()[:140]
        if not title: raise ValueError("Task title resolved to empty text")
        assignee=actor_id if actor_id and c.execute(
            "SELECT 1 FROM members WHERE workspace_id=? AND user_id=?",(wid,actor_id)).fetchone() else None
        cur=c.execute("""INSERT INTO tasks(workspace_id,project_id,title,status,priority,created_by,assigned_to,description)
            VALUES(?,?,?,'todo',?,?,?,?)""",
            (wid,project_id,title,action["priority"],assignee,assignee,
             "Generated by workflow: "+flow["name"]))
        ctx["created_task_id"]=cur.lastrowid
        if trigger=="form_submitted":
            ctx.setdefault("links",[]).append(("task",cur.lastrowid))
        return "Created task: "+title
    if kind=="apply_form_connection":
        if trigger!="form_submitted" or action["form_id"]!=entity["form_id"]:
            raise ValueError("Connection must match the submitted form")
        import form_connections
        return form_connections.execute(c,wid,entity,flow,ctx)
    if kind=="set_review_status":
        if trigger!="form_submitted": raise ValueError("Review status applies only to form submissions")
        c.execute("""UPDATE form_submissions SET status=?,updated_at=CURRENT_TIMESTAMP
            WHERE workspace_id=? AND id=?""",(action["value"],wid,entity["id"]))
        return "Set form review status to "+action["value"]
    raise ValueError("Unsupported action")

def _versioned(c, flow, requested_version=None):
    """Load the immutable published definition for this invocation."""
    version=c.execute("SELECT MAX(version) FROM workflow_versions WHERE workflow_id=?",
                      (flow["id"],)).fetchone()[0]
    if requested_version is not None:
        version=requested_version
    if version is None:
        # Legacy or internally generated rules predate publication snapshots.
        # Capture the definition once before executing, then pin this invocation.
        version=snapshot(c,flow["workspace_id"],flow["id"],flow["created_by"])
    raw=c.execute("SELECT definition_json FROM workflow_versions WHERE workflow_id=? AND version=?",
                  (flow["id"],version)).fetchone()
    definition=json.loads(raw[0])
    selected=dict(flow)
    selected.update(name=definition["name"],description=definition["description"],
       trigger_type=definition["trigger"], conditions_json=json.dumps(definition["conditions"]),
       actions_json=json.dumps(definition["actions"]),enabled=int(definition["enabled"]),
       child_only=int(definition.get("child_only",False)),
       custom_controls_json=json.dumps(definition["custom_controls"]))
    selected["_published_version"]=version
    return selected


def _persist_journal(c,wid,journal):
    """Write audit records after all nested action savepoints have finished.

    Never log inside a business-action savepoint: its rollback would erase evidence.
    """
    ids={}
    for index,item in enumerate(journal):
        cur=c.execute("""INSERT INTO workflow_runs
           (workspace_id,workflow_id,workflow_name,trigger_type,entity_type,entity_id,
            result,details,workflow_version) VALUES(?,?,?,?,?,?,?,?,?)""",
            (wid,item["workflow_id"],item["name"],item["trigger"],
             ENTITY_TYPES[item["trigger"]],item["entity_id"],item["result"],
             item["details"][:700],item["version"]))
        ids[index]=cur.lastrowid
        if item["result"] in ("failed","rolled_back"):
            # Record critical failures outside the action savepoint. Do not depend
            # on a potentially broken user workflow or echo its exception text.
            import alerts
            recipients=alerts.target_members(c,wid,"admins",{},None)
            alerts.create(c,wid,recipients,item["workflow_id"],"critical",
                "Workflow failure: "+str(item["name"])[:100],
                "An automation failed. Open Workflow Builder diagnostics for details.",
                ENTITY_TYPES[item["trigger"]],item["entity_id"])
    for index,item in enumerate(journal):
        if item["parent"] is not None:
            c.execute("INSERT INTO workflow_run_links(parent_run_id,child_run_id) VALUES(?,?)",
                      (ids[item["parent"]],ids[index]))


def _run_one(c,wid,flow,entity,entity_id,actor_id,trail=(),parent_run_id=None,
             inputs=None,journal=None,output_sink=None,pinned_versions=None):
    if journal is None: journal=[]
    if flow["id"] in trail or len(trail)>=12:
        raise ValueError("Circular workflow execution blocked")
    flow=_versioned(c,flow,pinned_versions.get(flow["id"]) if pinned_versions is not None else None)
    current_index=len(journal)
    record={"workflow_id":flow["id"],"name":flow["name"],
            "trigger":flow["trigger_type"],"entity_id":entity_id,
            "version":flow["_published_version"],"result":"running",
            "details":"","parent":parent_run_id}
    journal.append(record)
    context={}
    messages=[]
    # Dynamic controls passed from the parent are invocation-scoped, never published.
    if inputs:
        controls=json.loads(flow["custom_controls_json"])
        controls=[{**item,"default":str(inputs[item["key"]])[:180]}
                  if item["key"] in inputs and inputs[item["key"]] is not None else item
                  for item in controls]
        flow["custom_controls_json"]=json.dumps(controls)
    sp="wf_nested_"+str(len(trail))
    c.execute(f"SAVEPOINT {sp}")
    try:
        if not matching(json.loads(flow["conditions_json"]),entity):
            record["result"]="skipped"
            record["details"]="Workflow conditions did not match"
            c.execute(f"RELEASE SAVEPOINT {sp}")
            if output_sink is not None:output_sink.clear()
            return record["details"],current_index
        for action in json.loads(flow["actions_json"]):
            if action["type"]=="run_workflow":
                child=c.execute("SELECT * FROM workflows WHERE id=? AND workspace_id=?",
                                (action["workflow_id"],wid)).fetchone()
                try:
                    frozen=pinned_versions is not None and child is not None and child["id"] in pinned_versions
                    if child is None or (not frozen and (child["archived_at"] is not None or not child["enabled"])) or child["trigger_type"]!=flow["trigger_type"]:
                        raise ValueError("Child workflow is missing, archived, disabled or uses a different trigger")
                    if child["id"] in (*trail,flow["id"]):
                        raise ValueError("Circular workflow execution blocked")
                    mapped={key:entity.get(source) for key,source in action["input_mapping"].items()}
                    child_outputs={}
                    child_result,_=_run_one(c,wid,child,entity,entity_id,actor_id,
                         (*trail,flow["id"]),current_index,mapped,journal,child_outputs,pinned_versions)
                    for destination,source in action.get("output_mapping",{}).items():
                        if source in child_outputs:
                            context.setdefault("outputs",{})[destination]=child_outputs[source]
                            flow.setdefault("_outputs",{})[destination]=child_outputs[source]
                    messages.append("Child "+child["name"]+": "+child_result)
                except Exception as exc:
                    if action["on_failure"]=="fail":raise
                    messages.append("Child "+(child["name"] if child else str(action["workflow_id"]))+
                                    " failed; parent continued: "+str(exc)[:100])
            else:
                messages.append(_action(c,wid,flow,entity,action,actor_id,context))
        if flow["trigger_type"]=="form_submitted":
            import form_connections
            for kind,created_id in context.get("links",[]):
                form_connections.record_link(c,wid,entity_id,flow["id"],kind,created_id)
        c.execute(f"RELEASE SAVEPOINT {sp}")
        if output_sink is not None:
            output_sink.update({key:context[key] for key in ("created_task_id","work_item_id") if key in context})
        record["result"]="success"
        record["details"]=" · ".join(messages)
        return record["details"],current_index
    except Exception as exc:
        c.execute(f"ROLLBACK TO SAVEPOINT {sp}")
        c.execute(f"RELEASE SAVEPOINT {sp}")
        for descendant in journal[current_index+1:]:
            if descendant["result"]=="success":
                descendant["result"]="rolled_back"
                descendant["details"]="Actions rolled back by failed ancestor: "+descendant["details"]
        record["result"]="failed"
        record["details"]=str(exc)
        raise ValueError(str(exc))


def dispatch(c, wid, trigger, entity_id, actor_id=None, only_flow_id=None):
    if trigger not in TRIGGERS:return []
    flows=c.execute("""SELECT * FROM workflows WHERE workspace_id=? AND archived_at IS NULL
        AND enabled=1 AND trigger_type=? ORDER BY id""",(wid,trigger)).fetchall()
    outcomes=[]
    for flow in flows:
        if flow["child_only"] and only_flow_id is None:continue
        if only_flow_id is not None and flow["id"]!=only_flow_id:continue
        journal=[]
        try:
            entity=get_entity(c,wid,trigger,entity_id)
            published=_versioned(c,flow)
            if not matching(json.loads(published["conditions_json"]),entity):continue
            _run_one(c,wid,flow,entity,entity_id,actor_id,journal=journal)
            outcomes.append({"workflow":flow["name"],"result":"success"})
        except (ValueError,KeyError,TypeError,sqlite3.Error) as exc:
            outcomes.append({"workflow":flow["name"],"result":"failed","details":str(exc)})
        finally:
            _persist_journal(c,wid,journal)
    return outcomes


def linked_runs(c,wid,limit=100):
    return [dict(r) for r in c.execute("""
       SELECT p.id AS parent_run_id,p.workflow_name AS parent_workflow,
              ch.id AS child_run_id,ch.workflow_name AS child_workflow,ch.result AS child_result
       FROM workflow_run_links l JOIN workflow_runs p ON p.id=l.parent_run_id
       JOIN workflow_runs ch ON ch.id=l.child_run_id
       WHERE p.workspace_id=? AND ch.workspace_id=?
       ORDER BY p.id DESC LIMIT ?""",(wid,wid,min(limit,200)))]

def run_due(c, day=None):
    """Run once per enabled workflow/task/due-date, while the local server is running."""
    day=day or date.today().isoformat()
    if not isinstance(day,str): raise ValueError("day must be YYYY-MM-DD")
    rows=c.execute("""SELECT w.id AS flow_id,w.workspace_id,t.id AS task_id
        FROM workflows w JOIN tasks t ON w.workspace_id=t.workspace_id
        WHERE w.enabled=1 AND w.archived_at IS NULL AND w.trigger_type='task_due_today' AND t.due_date=? AND t.status!='done'
        ORDER BY w.id,t.id""",(day,)).fetchall()
    executed=0
    for item in rows:
        cur=c.execute("""INSERT OR IGNORE INTO workflow_scheduled_events(workflow_id,entity_id,day)
            VALUES(?,?,?)""",(item["flow_id"],item["task_id"],day))
        if cur.rowcount:
            dispatch(c,item["workspace_id"],"task_due_today",item["task_id"],only_flow_id=item["flow_id"])
            executed+=1
    return executed


def validate_links(c,wid,actions,workflow_id=None):
    """Reject self-links and cross-workspace cycles before activation."""
    if workflow_id is None:return
    graph={}
    for row in c.execute("SELECT id,actions_json FROM workflows WHERE workspace_id=?",(wid,)):
        graph[row["id"]]=[a["workflow_id"] for a in json.loads(row["actions_json"])
                          if a["type"]=="run_workflow"]
    graph[workflow_id]=[a["workflow_id"] for a in actions if a["type"]=="run_workflow"]
    def visit(node, trail):
        if node in trail:raise ValueError("Circular workflow link detected")
        if len(trail)>12:raise ValueError("Workflow chain exceeds maximum depth")
        for next_id in graph.get(node,[]):visit(next_id,trail|{node})
    visit(workflow_id,set())


def snapshot(c,wid,workflow_id,actor_id=None):
    """Append an immutable version after a successful workflow save."""
    row=c.execute("SELECT * FROM workflows WHERE id=? AND workspace_id=?",(workflow_id,wid)).fetchone()
    if row is None:raise ValueError("Workflow does not exist")
    version=c.execute("SELECT COALESCE(MAX(version),0)+1 FROM workflow_versions WHERE workflow_id=?",
                      (workflow_id,)).fetchone()[0]
    obj=readable(row)
    c.execute("INSERT INTO workflow_versions(workflow_id,version,definition_json,created_by) VALUES(?,?,?,?)",
              (workflow_id,version,json.dumps({k:obj[k] for k in
               ("name","description","trigger","conditions","actions","enabled","child_only","custom_controls")}),actor_id))
    return version


def history(c,wid,workflow_id):
    if not c.execute("SELECT 1 FROM workflows WHERE workspace_id=? AND id=?",(wid,workflow_id)).fetchone():
        raise ValueError("Workflow does not exist")
    return [dict(r) for r in c.execute(
       "SELECT version,definition_json,created_by,created_at FROM workflow_versions WHERE workflow_id=? ORDER BY version DESC",
       (workflow_id,))]


def rollback(c,wid,workflow_id,version,actor_id=None):
    row=c.execute("SELECT definition_json FROM workflow_versions WHERE workflow_id=? AND version=?",
                  (workflow_id,version)).fetchone()
    if row is None:raise ValueError("Version not found")
    definition=validate_activation(c,wid,json.loads(row["definition_json"]),workflow_id)["workflow"]
    save_definition(c,wid,workflow_id,definition)
    return snapshot(c,wid,workflow_id,actor_id)


def save_definition(c,wid,identifier,definition):
    c.execute("""UPDATE workflows SET name=?,description=?,trigger_type=?,conditions_json=?,
       actions_json=?,enabled=?,child_only=?,custom_controls_json=?,updated_at=CURRENT_TIMESTAMP
       WHERE id=? AND workspace_id=?""",
       (definition["name"],definition["description"],definition["trigger"],
        json.dumps(definition["conditions"]),json.dumps(definition["actions"]),
        int(definition["enabled"]),int(definition["child_only"]),
        json.dumps(definition["custom_controls"]),identifier,wid))


def activation_impact(c,wid,definition,workflow_id=None):
    checked=validate(c,wid,definition,workflow_id)
    blockers=[]
    if workflow_id is not None:
        controls={ctrl["key"] for ctrl in checked["custom_controls"]}
        for row in c.execute("""SELECT id,name,trigger_type,actions_json FROM workflows
            WHERE workspace_id=? AND enabled=1 AND archived_at IS NULL AND id<>?""",
            (wid,workflow_id)).fetchall():
            for action in json.loads(row["actions_json"]):
                if action.get("type")!="run_workflow" or action.get("workflow_id")!=workflow_id:
                    continue
                if row["trigger_type"]!=checked["trigger"]:
                    blockers.append(f"Parent workflow {row['name']} (#{row['id']}) has a different trigger")
                missing=set(action.get("input_mapping",{}))-controls
                if missing:
                    blockers.append(f"Parent workflow {row['name']} (#{row['id']}) maps removed controls: "+", ".join(sorted(missing)))
    in_flight=c.execute("""SELECT COUNT(*) FROM workflow_jobs WHERE workspace_id=? AND
      status IN ('pending','retry','running') AND pinned_versions_json LIKE ?""",
      (wid,'%"'+str(workflow_id)+'"%')).fetchone()[0] if workflow_id else 0
    return {"blocked":bool(blockers),"blockers":blockers,"pending_workflow_jobs":in_flight,
            "checks":["schema","workspace references","input mappings","circular link prevention","parent-child mappings","pinned executions"],
            "workflow":checked}


def validate_activation(c,wid,definition,workflow_id=None):
    impact=activation_impact(c,wid,definition,workflow_id)
    if impact["blocked"]:raise ValueError("Workflow activation blocked: "+"; ".join(impact["blockers"]))
    return {"valid":True,**impact}


def draft(c,wid,workflow_id):
    item=c.execute("""SELECT d.* FROM workflow_drafts d
        JOIN workflows w ON w.id=d.workflow_id
        WHERE d.workflow_id=? AND w.workspace_id=? AND w.archived_at IS NULL""",
        (workflow_id,wid)).fetchone()
    if item is None:return None
    result=dict(item)
    result["definition"]=json.loads(result.pop("definition_json"))
    return result


def save_draft(c,wid,workflow_id,raw,actor_id):
    workflow=c.execute("SELECT * FROM workflows WHERE workspace_id=? AND id=? AND archived_at IS NULL",
                       (wid,workflow_id)).fetchone()
    if workflow is None:raise ValueError("Workflow not found")
    proposed=readable(workflow)
    proposed.update(raw)
    definition=validate(c,wid,proposed,workflow_id)
    existing=draft(c,wid,workflow_id)
    latest=c.execute("SELECT MAX(version) FROM workflow_versions WHERE workflow_id=?",
                     (workflow_id,)).fetchone()[0]
    if existing and existing["base_version"]!=latest:
        raise ValueError("Draft is based on an outdated published version; review changes before replacing it")
    c.execute("""INSERT INTO workflow_drafts(workflow_id,base_version,definition_json,edited_by)
        VALUES(?,?,?,?) ON CONFLICT(workflow_id) DO UPDATE SET
        definition_json=excluded.definition_json,edited_by=excluded.edited_by,
        updated_at=CURRENT_TIMESTAMP""",
        (workflow_id,latest,json.dumps(definition),actor_id))
    return {"base_version":latest,"definition":definition}


def publish_draft(c,wid,workflow_id,actor_id,expected_version):
    item=draft(c,wid,workflow_id)
    if item is None:raise ValueError("No draft is available to publish")
    latest=c.execute("SELECT MAX(version) FROM workflow_versions WHERE workflow_id=?",
                     (workflow_id,)).fetchone()[0]
    if latest!=item["base_version"] or latest!=expected_version:
        raise ValueError("Published version changed; review draft before publishing")
    validated=validate_activation(c,wid,item["definition"],workflow_id)["workflow"]
    save_definition(c,wid,workflow_id,validated)
    version=snapshot(c,wid,workflow_id,actor_id)
    c.execute("DELETE FROM workflow_drafts WHERE workflow_id=?",(workflow_id,))
    return version
