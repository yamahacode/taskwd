"""Versioned, workspace-scoped form changes. Never apply draft edits to the live form."""
import json
import re
import forms_engine as forms

SCHEMA = """
CREATE TABLE IF NOT EXISTS form_versions (
 form_id INTEGER NOT NULL REFERENCES forms(id) ON DELETE CASCADE,
 version INTEGER NOT NULL,
 definition_json TEXT NOT NULL,
 published_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(form_id,version)
);
CREATE TABLE IF NOT EXISTS form_drafts (
 form_id INTEGER PRIMARY KEY REFERENCES forms(id) ON DELETE CASCADE,
 base_version INTEGER NOT NULL,
 definition_json TEXT NOT NULL,
 edited_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

KEYS=("name","description","status","submit_roles","fields","autofill","steps")

def init(c):
    c.executescript(SCHEMA)
    for row in c.execute("SELECT * FROM forms WHERE NOT EXISTS (SELECT 1 FROM form_versions v WHERE v.form_id=forms.id)").fetchall():
        version=max(1,row["version"])
        c.execute("INSERT INTO form_versions(form_id,version,definition_json,published_by) VALUES(?,?,?,?)",
                  (row["id"],version,json.dumps(current(row)),row["created_by"]))

def current(row):
    d=forms.readable_form(row)
    return {k:d[k] for k in KEYS}

def draft(c,wid,fid):
    row=c.execute("""SELECT d.* FROM form_drafts d JOIN forms f ON f.id=d.form_id
                      WHERE f.id=? AND f.workspace_id=?""",(fid,wid)).fetchone()
    if not row:return None
    d=dict(row)
    d["definition"]=json.loads(d.pop("definition_json"))
    return d

def history(c,wid,fid):
    return [dict(r) for r in c.execute("""SELECT v.version,v.definition_json,v.published_by,v.created_at
      FROM form_versions v JOIN forms f ON f.id=v.form_id
      WHERE f.workspace_id=? AND f.id=? ORDER BY v.version DESC""",(wid,fid))]

def save_draft(c,wid,fid,payload,actor):
    row=forms.one_form(c,wid,fid)
    if not isinstance(payload,dict) or set(payload)-set(KEYS):
        raise ValueError("Invalid form draft properties")
    existing=draft(c,wid,fid)
    if existing and existing["base_version"]!=row["version"]:
        raise ValueError("Form changed since this draft was saved")
    proposed=current(row)
    if existing:proposed.update(existing["definition"])
    proposed.update(payload)
    checked=forms.validate_definition(proposed,allow_empty_stages=True)
    forms.validate_autofill_source(c,wid,checked["autofill"],checked["fields"])
    c.execute("""INSERT INTO form_drafts(form_id,base_version,definition_json,edited_by)
        VALUES(?,?,?,?) ON CONFLICT(form_id) DO UPDATE SET base_version=excluded.base_version,
        definition_json=excluded.definition_json,edited_by=excluded.edited_by,
        updated_at=CURRENT_TIMESTAMP""",
        (fid,row["version"],json.dumps(checked),actor))
    return {"base_version":row["version"],"definition":checked}

def impact(c,wid,fid,definition):
    """Conservative compatibility check for every live integration referencing this form."""
    row=forms.one_form(c,wid,fid)
    normalized=forms.validate_definition(definition)
    forms.validate_autofill_source(c,wid,normalized["autofill"],normalized["fields"])
    old={f["id"]:f for f in json.loads(row["fields_json"])}
    new={f["id"]:f for f in normalized["fields"]}
    breaking={k for k in old if k not in new or old[k]["type"]!=new[k]["type"]}
    blocks=[]
    mapped=0
    for mirror in c.execute("""SELECT column_map_json FROM m365_form_mirrors
      WHERE workspace_id=? AND form_id=? AND enabled=1""",(wid,fid)).fetchall():
        for pair in json.loads(mirror["column_map_json"]):
            if pair["source"] in breaking:
                blocks.append("Active Microsoft 365 form mirror depends on field: "+pair["source"])
                mapped+=1
    # Existing form connection validator reads the saved live form. Preflight in a
    # savepoint so validation uses the candidate schema, never the public live one.
    conn=c.execute("SELECT config_json FROM form_connections WHERE workspace_id=? AND form_id=?",(wid,fid)).fetchone()
    if conn:
        import form_connections
        c.execute("SAVEPOINT form_validation")
        try:
            c.execute("UPDATE forms SET fields_json=? WHERE id=? AND workspace_id=?",
                      (json.dumps(normalized["fields"]),fid,wid))
            try:form_connections.validate(c,wid,fid,json.loads(conn["config_json"]))
            except ValueError as exc:blocks.append("Form connection mapping: "+str(exc))
        finally:
            c.execute("ROLLBACK TO SAVEPOINT form_validation")
            c.execute("RELEASE SAVEPOINT form_validation")
    # Only inspect consumers scoped to *this* form. Otherwise a similarly
    # named field in another form would cause a false-positive activation hold.
    # Form answer tokens in actions AND answer:field conditions are dependencies.
    if breaking:
        for flow in c.execute("""SELECT id,name,actions_json,conditions_json FROM workflows WHERE workspace_id=?
          AND trigger_type='form_submitted' AND enabled=1 AND archived_at IS NULL""",(wid,)).fetchall():
            conditions=json.loads(flow["conditions_json"])
            scoped=any(cond.get("field")=="form_id" and cond.get("operator")=="is"
                and str(cond.get("value"))==str(fid) for cond in conditions if isinstance(cond,dict))
            if not scoped:
                continue
            for key in breaking:
                in_actions="{{answer."+key+"}}" in flow["actions_json"]
                in_conditions=any(cond.get("field")=="answer:"+key
                    for cond in conditions if isinstance(cond,dict))
                if in_actions or in_conditions:
                    blocks.append(f"Active workflow {flow['name']} (#{flow['id']}) references field: {key}")
    in_flight=c.execute("""SELECT COUNT(*) FROM workflow_jobs WHERE workspace_id=? AND
      trigger_type='form_submitted' AND status IN ('pending','running','retry')""",(wid,)).fetchone()[0]
    return {"blocked":bool(blocks),"blockers":blocks,"breaking_fields":sorted(breaking),
            "pending_workflow_jobs":in_flight,"checks":["Microsoft 365 mappings","form connections",
            "workflow answer tokens and conditions","pending executions"]}

def apply(c,wid,fid,definition,actor):
    row=forms.one_form(c,wid,fid)
    checked=forms.validate_definition(definition)
    review=impact(c,wid,fid,checked)
    if review["blocked"]:raise ValueError("Form activation blocked: "+"; ".join(review["blockers"]))
    version=row["version"]+1
    c.execute("""UPDATE forms SET name=?,description=?,status=?,submit_roles_json=?,fields_json=?,
      autofill_json=?,steps_json=?,version=?,updated_at=CURRENT_TIMESTAMP
      WHERE id=? AND workspace_id=? AND version=?""",
      (checked["name"],checked["description"],checked["status"],json.dumps(checked["submit_roles"]),
       json.dumps(checked["fields"]),json.dumps(checked["autofill"] or {}),
       json.dumps(checked["steps"]),version,fid,wid,row["version"]))
    if c.execute("SELECT changes()").fetchone()[0]!=1:raise ValueError("Form changed while publishing")
    c.execute("INSERT INTO form_versions(form_id,version,definition_json,published_by) VALUES(?,?,?,?)",
              (fid,version,json.dumps(checked),actor))
    import form_connections
    form_connections.sync_form_status(c,wid,fid)
    c.execute("DELETE FROM form_drafts WHERE form_id=?",(fid,))
    return version

def publish(c,wid,fid,expected,actor):
    row=forms.one_form(c,wid,fid)
    pending=draft(c,wid,fid)
    if pending is None:raise ValueError("No form draft available to publish")
    if type(expected) is not int or expected!=row["version"] or pending["base_version"]!=expected:
        raise ValueError("Form version changed; review draft before publishing")
    return apply(c,wid,fid,pending["definition"],actor)

def rollback(c,wid,fid,version,actor):
    if type(version) is not int or version<1:raise ValueError("Invalid form version")
    row=c.execute("SELECT definition_json FROM form_versions WHERE form_id=? AND version=?",(fid,version)).fetchone()
    if not row:raise ValueError("Form version not found")
    return apply(c,wid,fid,json.loads(row["definition_json"]),actor)
