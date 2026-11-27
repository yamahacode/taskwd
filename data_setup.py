"""Admin-managed typed JSON collections, safe data settings and audit records."""
import json
import re

SCHEMA = """
CREATE TABLE IF NOT EXISTS data_collections (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 name TEXT NOT NULL,
 slug TEXT NOT NULL,
 fields_json TEXT NOT NULL,
 archived_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(workspace_id,slug)
);
CREATE TABLE IF NOT EXISTS dynamic_pages (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 collection_id INTEGER NOT NULL UNIQUE REFERENCES data_collections(id) ON DELETE RESTRICT,
 name TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 read_roles_json TEXT NOT NULL DEFAULT '["owner","admin"]',
 write_roles_json TEXT NOT NULL DEFAULT '["owner","admin"]',
 created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_dynamic_pages_workspace ON dynamic_pages(workspace_id,id);
CREATE TABLE IF NOT EXISTS data_records (
 id INTEGER PRIMARY KEY,
 collection_id INTEGER NOT NULL REFERENCES data_collections(id) ON DELETE RESTRICT,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 values_json TEXT NOT NULL,
 created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_data_records_scope ON data_records(workspace_id,collection_id,id);
CREATE TABLE IF NOT EXISTS data_settings (
 workspace_id INTEGER PRIMARY KEY REFERENCES workspaces(id) ON DELETE CASCADE,
 retention_days INTEGER NOT NULL DEFAULT 365,
 approval_required INTEGER NOT NULL DEFAULT 0,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS workflow_approvals (
 workflow_id INTEGER NOT NULL REFERENCES workflows(id) ON DELETE CASCADE,
 base_version INTEGER NOT NULL,
 definition_hash TEXT NOT NULL,
 approved_by INTEGER NOT NULL REFERENCES users(id),
 approved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(workflow_id,base_version,definition_hash)
);
CREATE TABLE IF NOT EXISTS governance_audit (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 operation TEXT NOT NULL,
 resource_type TEXT NOT NULL,
 resource_id INTEGER,
 metadata_json TEXT NOT NULL DEFAULT '{}',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_governance_audit ON governance_audit(workspace_id,id DESC);
"""

def schema(c):
    c.executescript(SCHEMA)
    existing={row[1] for row in c.execute("PRAGMA table_info(dynamic_pages)")}
    for column in ("read_roles_json","write_roles_json"):
        if column not in existing:
            c.execute(f"""ALTER TABLE dynamic_pages ADD COLUMN {column}
                       TEXT NOT NULL DEFAULT '["owner","admin"]'""")


def audit(c,wid,uid,operation,kind,identifier=None,metadata=None):
    c.execute("""INSERT INTO governance_audit(workspace_id,actor_id,operation,resource_type,resource_id,metadata_json)
        VALUES(?,?,?,?,?,?)""",(wid,uid,operation,kind,identifier,json.dumps(metadata or {},sort_keys=True)))

def validate_fields(fields):
    if not isinstance(fields,list) or not 1<=len(fields)<=40:
        raise ValueError("Provide 1–40 collection fields")
    result=[]
    keys=set()
    for field in fields:
        if not isinstance(field,dict):raise ValueError("Field must be an object")
        key=field.get("key")
        if not isinstance(key,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",key) or key in keys:
            raise ValueError("Field keys must be unique lowercase names")
        label=field.get("label")
        if not isinstance(label,str) or not 1<=len(label.strip())<=100:
            raise ValueError("Field label must contain 1–100 characters")
        kind=field.get("type")
        if kind not in ("text","number","boolean","date","email","select","relation"):
            raise ValueError("Unsupported field type")
        required=field.get("required",False)
        if type(required) is not bool:raise ValueError("Invalid required setting")
        normalized={"key":key,"label":label.strip(),"type":kind,"required":required}
        if kind=="select":
            options=field.get("options")
            if (not isinstance(options,list) or not 2<=len(options)<=50
                or any(not isinstance(v,str) or not v.strip() or len(v)>100 for v in options)
                or len({v.strip() for v in options})!=len(options)):
                raise ValueError(f"{label}: provide 2–50 distinct choices")
            normalized["options"]=[v.strip() for v in options]
        if kind=="relation":
            target=field.get("target_collection_id")
            if type(target) is not int or target<1:
                raise ValueError(f"{label}: choose a linked collection")
            normalized["target_collection_id"]=target
        if "max_length" in field:
            length=field["max_length"]
            if kind not in ("text","email") or type(length) is not int or not 1<=length<=5000:
                raise ValueError(f"{label}: invalid maximum length")
            normalized["max_length"]=length
        for attr in ("min_value","max_value"):
            if attr in field:
                v=field[attr]
                if kind!="number" or type(v) not in (float,int) or not -1e15<float(v)<1e15:
                    raise ValueError(f"{label}: invalid numeric limit")
                normalized[attr]=v
        if "min_value" in normalized and "max_value" in normalized and normalized["min_value"]>normalized["max_value"]:
            raise ValueError(f"{label}: minimum exceeds maximum")
        keys.add(key)
        result.append(normalized)
    return result


def validate_field_targets(c,wid,fields):
    for field in fields:
        if field["type"]=="relation":
            row=c.execute("SELECT id FROM data_collections WHERE workspace_id=? AND id=? AND archived_at IS NULL",
                          (wid,field["target_collection_id"])).fetchone()
            if not row:raise ValueError(f"{field['label']}: linked collection must exist in this workspace")


def validate_page_roles(read_roles,write_roles):
    available={"owner","admin","member","viewer"}
    if not isinstance(read_roles,list) or len(read_roles)>4 or any(type(v) is not str or v not in available for v in read_roles):
        raise ValueError("Invalid page read roles")
    if not isinstance(write_roles,list) or len(write_roles)>3 or any(type(v) is not str or v not in available-{"viewer"} for v in write_roles):
        raise ValueError("Invalid page write roles")
    if len(set(read_roles))!=len(read_roles) or len(set(write_roles))!=len(write_roles):
        raise ValueError("Page roles must be unique")
    if any(v not in read_roles for v in write_roles):
        raise ValueError("Write roles must also have read access")
    return sorted(set(read_roles)|{"owner","admin"}),sorted(set(write_roles)|{"owner","admin"})


def permitted_page(row,role,write=False):
    if role in ("owner","admin"):return True
    try:return role in json.loads(row["write_roles_json"] if write else row["read_roles_json"])
    except (KeyError,ValueError,TypeError):return False


def get_page(c,wid,pid,role,write=False):
    row=c.execute("""SELECT p.*,d.archived_at FROM dynamic_pages p
        JOIN data_collections d ON d.id=p.collection_id AND d.workspace_id=p.workspace_id
        WHERE p.workspace_id=? AND p.id=?""",(wid,pid)).fetchone()
    if row is None or row["archived_at"] is not None or not permitted_page(row,role):
        raise LookupError("Page not found")
    if write and not permitted_page(row,role,True):
        raise PermissionError("You cannot edit this page")
    return row


def configure_page(c,wid,uid,pid,raw):
    if not isinstance(raw,dict) or set(raw)!={"read_roles","write_roles"}:
        raise ValueError("Configure read_roles and write_roles together")
    get_page(c,wid,pid,"admin")
    read,write=validate_page_roles(raw["read_roles"],raw["write_roles"])
    c.execute("""UPDATE dynamic_pages SET read_roles_json=?,write_roles_json=?
        WHERE workspace_id=? AND id=?""",(json.dumps(read),json.dumps(write),wid,pid))
    audit(c,wid,uid,"permissions","page",pid,{"read_roles":read,"write_roles":write})
    return {"id":pid,"read_roles":read,"write_roles":write}


def validate_collection(raw):
    if not isinstance(raw,dict):raise ValueError("Invalid collection")
    name=raw.get("name")
    slug=raw.get("slug")
    if not isinstance(name,str) or not 1<=len(name.strip())<=100:raise ValueError("Name must be 1–100 characters")
    if not isinstance(slug,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",slug):
        raise ValueError("Slug must be lowercase letters, digits or underscores")
    return name.strip(),slug,validate_fields(raw.get("fields"))

def validate_values(raw,fields,c=None,wid=None):
    if not isinstance(raw,dict):raise ValueError("Values must be an object")
    mapping={field["key"]:field for field in fields}
    if set(raw)-set(mapping):raise ValueError("Unknown record field")
    result={}
    from datetime import date
    import math
    for key,field in mapping.items():
        value=raw.get(key)
        if value is None or value=="":
            if field["required"]:raise ValueError("Required field: "+key)
            result[key]=None
            continue
        kind=field["type"]
        if kind=="boolean":
            if type(value) is not bool:raise ValueError(key+" must be boolean")
        elif kind=="relation":
            if type(value) is not int or value<1:raise ValueError(key+" must be a linked record ID")
            if c is None or wid is None:
                raise ValueError("Linked record validation requires a database")
            related=c.execute("""SELECT r.id FROM data_records r
                 JOIN data_collections d ON d.id=r.collection_id
                 WHERE r.id=? AND r.workspace_id=? AND d.workspace_id=? AND r.collection_id=?""",
                 (value,wid,wid,field["target_collection_id"])).fetchone()
            if not related:raise ValueError(key+" must reference a record in the selected collection")
        elif kind=="number":
            if type(value) not in (float,int) or not math.isfinite(value) or not -1e15<float(value)<1e15:
                raise ValueError(key+" must be a finite number")
            if "min_value" in field and value<field["min_value"]:
                raise ValueError(key+" is below the minimum")
            if "max_value" in field and value>field["max_value"]:
                raise ValueError(key+" exceeds the maximum")
        else:
            if not isinstance(value,str) or len(value)>5000:raise ValueError(key+" must be text up to 5000 characters")
            if kind=="select" and value not in field["options"]:
                raise ValueError(key+" must be one of the configured options")
            if "max_length" in field and len(value)>field["max_length"]:
                raise ValueError(key+" exceeds maximum length")
            if kind=="date":
                try:
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
                        raise ValueError()
                    date.fromisoformat(value)
                except ValueError:raise ValueError(key+" must use a valid YYYY-MM-DD date")
            if kind=="email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",value):
                raise ValueError(key+" must be an email address")
        result[key]=value
    return result


def get_collection(c,wid,identifier,active=True):
    row=c.execute("SELECT * FROM data_collections WHERE workspace_id=? AND id=?"+(
        " AND archived_at IS NULL" if active else ""),(wid,identifier)).fetchone()
    if row is None:raise ValueError("Collection not found")
    return row

def list_collections(c,wid):
    result=[]
    for row in c.execute("SELECT * FROM data_collections WHERE workspace_id=? ORDER BY id DESC",(wid,)):
        item=dict(row);item["fields"]=json.loads(item.pop("fields_json"))
        item["records"]=c.execute("SELECT COUNT(*) FROM data_records WHERE workspace_id=? AND collection_id=?",(wid,row["id"])).fetchone()[0]
        result.append(item)
    return result

def create_collection(c,wid,uid,raw):
    name,slug,fields=validate_collection(raw)
    validate_field_targets(c,wid,fields)
    cur=c.execute("INSERT INTO data_collections(workspace_id,name,slug,fields_json) VALUES(?,?,?,?)",
                  (wid,name,slug,json.dumps(fields)))
    audit(c,wid,uid,"create","collection",cur.lastrowid,{"slug":slug})
    return cur.lastrowid

def update_collection(c,wid,uid,identifier,raw):
    existing=get_collection(c,wid,identifier)
    name,slug,fields=validate_collection(raw)
    validate_field_targets(c,wid,fields)
    old=json.loads(existing["fields_json"])
    previous={f["key"]:(f["type"],f["required"]) for f in old}
    nextfields={f["key"]:(f["type"],f["required"]) for f in fields}
    # Existing records are never silently reinterpreted or discarded.
    count=c.execute("SELECT COUNT(*) FROM data_records WHERE collection_id=?",(identifier,)).fetchone()[0]
    if count and any(k not in nextfields or nextfields[k][0]!=v[0] for k,v in previous.items()):
        raise ValueError("Fields with stored records cannot be removed or retyped; archive and create a new collection")
    if count and any(k not in previous and v[1] for k,v in nextfields.items()):
        raise ValueError("New fields must be optional while stored records exist")
    if count:
        for row in c.execute("SELECT values_json FROM data_records WHERE workspace_id=? AND collection_id=?",(wid,identifier)):
            validate_values(json.loads(row["values_json"]),fields,c,wid)
    for mirror in c.execute("""SELECT column_map_json FROM m365_mirrors
         WHERE workspace_id=? AND collection_id=?""",(wid,identifier)):
        sources={m["source"] for m in json.loads(mirror["column_map_json"])}
        if not sources.issubset(set(nextfields)):
            raise ValueError("This schema change would break an existing SharePoint/Excel sync mapping")
    for form in c.execute("SELECT autofill_json FROM forms WHERE workspace_id=?",(wid,)):
        config=json.loads(form["autofill_json"] or "{}")
        if config and config.get("collection_id")==identifier:
            needed={config["lookup_record_field"],*config["field_map"].values()}
            if not needed.issubset(set(nextfields)):
                raise ValueError("This schema change would break an existing form autofill mapping")
    c.execute("UPDATE data_collections SET name=?,slug=?,fields_json=? WHERE id=? AND workspace_id=?",
              (name,slug,json.dumps(fields),identifier,wid))
    audit(c,wid,uid,"update","collection",identifier,{"slug":slug})

def archive_collection(c,wid,uid,identifier):
    get_collection(c,wid,identifier)
    c.execute("UPDATE data_collections SET archived_at=CURRENT_TIMESTAMP WHERE workspace_id=? AND id=?",(wid,identifier))
    audit(c,wid,uid,"archive","collection",identifier)

def list_records(c,wid,identifier):
    get_collection(c,wid,identifier,active=False)
    return [{"id":r["id"],"values":json.loads(r["values_json"]),"created_at":r["created_at"],
             "updated_at":r["updated_at"]} for r in c.execute(
            "SELECT * FROM data_records WHERE workspace_id=? AND collection_id=? ORDER BY id DESC LIMIT 500",
            (wid,identifier))]

def save_record(c,wid,uid,identifier,values,record_id=None):
    collection=get_collection(c,wid,identifier)
    payload=validate_values(values,json.loads(collection["fields_json"]),c,wid)
    if record_id is None:
        cur=c.execute("INSERT INTO data_records(workspace_id,collection_id,values_json,created_by) VALUES(?,?,?,?)",
                      (wid,identifier,json.dumps(payload),uid))
        record_id=cur.lastrowid
        operation="create"
    else:
        cur=c.execute("""UPDATE data_records SET values_json=?,updated_at=CURRENT_TIMESTAMP
          WHERE id=? AND collection_id=? AND workspace_id=?""",(json.dumps(payload),record_id,identifier,wid))
        if not cur.rowcount:raise ValueError("Record not found")
        operation="update"
    audit(c,wid,uid,operation,"collection_record",record_id,{"collection_id":identifier})
    return record_id


def hash_definition(definition):
    import hashlib
    return hashlib.sha256(json.dumps(definition,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def approval_status(c,wid,workflow_id):
    draft=c.execute("""SELECT d.* FROM workflow_drafts d
        JOIN workflows w ON w.id=d.workflow_id WHERE w.workspace_id=? AND d.workflow_id=?""",
        (wid,workflow_id)).fetchone()
    if draft is None:return {"has_draft":False,"approved":False}
    digest=hash_definition(json.loads(draft["definition_json"]))
    record=c.execute("""SELECT a.approved_by,a.approved_at FROM workflow_approvals a
        WHERE a.workflow_id=? AND a.base_version=? AND a.definition_hash=?""",
        (workflow_id,draft["base_version"],digest)).fetchone()
    return {"has_draft":True,"approved":record is not None,
            "edited_by":draft["edited_by"],"base_version":draft["base_version"],
            "approved_by":record["approved_by"] if record else None}

def approve_draft(c,wid,uid,workflow_id):
    row=c.execute("""SELECT d.* FROM workflow_drafts d
        JOIN workflows w ON w.id=d.workflow_id
        WHERE w.workspace_id=? AND w.archived_at IS NULL AND d.workflow_id=?""",
        (wid,workflow_id)).fetchone()
    if row is None:raise ValueError("There is no current draft")
    if uid==row["edited_by"]:raise ValueError("A draft requires approval from a different user")
    latest=c.execute("SELECT MAX(version) FROM workflow_versions WHERE workflow_id=?",(workflow_id,)).fetchone()[0]
    if latest!=row["base_version"]:raise ValueError("Draft version is stale")
    digest=hash_definition(json.loads(row["definition_json"]))
    c.execute("""INSERT OR IGNORE INTO workflow_approvals
        (workflow_id,base_version,definition_hash,approved_by) VALUES(?,?,?,?)""",
        (workflow_id,row["base_version"],digest,uid))
    audit(c,wid,uid,"approve","workflow",workflow_id,{"base_version":row["base_version"],"hash":digest})

def enforce_approval(c,wid,workflow_id,actor_id):
    pref=c.execute("SELECT approval_required FROM data_settings WHERE workspace_id=?",(wid,)).fetchone()
    if not pref or not pref["approval_required"]:return
    row=c.execute("SELECT definition_json,base_version,edited_by FROM workflow_drafts WHERE workflow_id=?",(workflow_id,)).fetchone()
    if not row:raise ValueError("No draft")
    digest=hash_definition(json.loads(row["definition_json"]))
    approved=c.execute("""SELECT approved_by FROM workflow_approvals
        WHERE workflow_id=? AND base_version=? AND definition_hash=?""",
        (workflow_id,row["base_version"],digest)).fetchone()
    if not approved or approved["approved_by"]==row["edited_by"]:
        raise ValueError("A different administrator must approve the exact current draft before publication")


def approval_enabled(c,wid):
    row=c.execute("SELECT approval_required FROM data_settings WHERE workspace_id=?",(wid,)).fetchone()
    return bool(row and row["approval_required"])

def create_dynamic_resource(c,wid,uid,raw):
    """Create a validated no-code form or page and its independently scoped data schema.

    Pages use managed collections (logical typed tables), not dynamically executed SQL.
    Forms use the existing versioned forms/submissions schema; their submissions are
    stored in form_submissions with an immutable field snapshot.
    """
    if not isinstance(raw,dict):raise ValueError("Invalid builder request")
    kind=raw.get("kind")
    if kind not in ("page","form"):raise ValueError("Choose New Page or New Form")
    name,slug,fields=validate_collection(raw)
    description=raw.get("description","")
    if not isinstance(description,str) or len(description)>800:
        raise ValueError("Description must be at most 800 characters")
    if kind=="page":
        collection_id=create_collection(c,wid,uid,{"name":name,"slug":slug,"fields":fields})
        roles_read,roles_write=validate_page_roles(raw.get("read_roles",["owner","admin"]),
                                                  raw.get("write_roles",["owner","admin"]))
        cursor=c.execute("""INSERT INTO dynamic_pages
            (workspace_id,collection_id,name,description,created_by,read_roles_json,write_roles_json)
            VALUES(?,?,?,?,?,?,?)""",(wid,collection_id,name,description,uid,
                                       json.dumps(roles_read),json.dumps(roles_write)))
        audit(c,wid,uid,"create","page",cursor.lastrowid,{"collection_id":collection_id})
        return {"kind":"page","id":cursor.lastrowid,"collection_id":collection_id}
    import forms_engine
    if any(len(field["key"])>32 for field in fields):
        raise ValueError("Form field identifiers must be at most 32 characters")
    mapped=[]
    for field in fields:
        mapped.append({"id":field["key"],"label":field["label"],"type":
                       "checkbox" if field["type"]=="boolean" else field["type"],
                       "required":field["required"]})
    definition=forms_engine.validate_definition({
        "name":name,"description":description,"status":"draft",
        "submit_roles":["owner","admin","member"],"fields":mapped
    })
    cur=c.execute("""INSERT INTO forms(workspace_id,created_by,name,description,status,
                       submit_roles_json,fields_json) VALUES(?,?,?,?,?,?,?)""",
                  (wid,uid,definition["name"],definition["description"],definition["status"],
                   json.dumps(definition["submit_roles"]),json.dumps(definition["fields"])))
    audit(c,wid,uid,"create","generated_form",cur.lastrowid,{"slug":slug})
    return {"kind":"form","id":cur.lastrowid}

def list_dynamic_pages(c,wid,role="admin"):
    rows=c.execute("""
        SELECT p.id,p.collection_id,p.name,p.description,p.read_roles_json,p.write_roles_json,dc.fields_json,dc.archived_at
        FROM dynamic_pages p JOIN data_collections dc ON dc.id=p.collection_id
        WHERE p.workspace_id=? ORDER BY p.id""",(wid,))
    result=[]
    for row in rows:
        if role not in ("owner","admin") and (row["archived_at"] or not permitted_page(row,role)):
            continue
        page=dict(row)
        page["read_roles"]=json.loads(page.pop("read_roles_json"))
        page["write_roles"]=json.loads(page.pop("write_roles_json"))
        page["fields"]=json.loads(page.pop("fields_json"))
        result.append(page)
    return result


def collection_accessible(c,wid,collection_id,role):
    if role in ("owner","admin"):return True
    row=c.execute("""SELECT p.* FROM dynamic_pages p JOIN data_collections d
        ON d.id=p.collection_id WHERE p.workspace_id=? AND p.collection_id=?
        AND d.workspace_id=? AND d.archived_at IS NULL""",
        (wid,collection_id,wid)).fetchone()
    return bool(row and permitted_page(row,role))
