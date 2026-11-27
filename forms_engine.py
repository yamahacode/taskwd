"""Local, internal-only TaskAFDY form definitions and submissions.

No public/anonymous submission endpoints. All access is workspace-scoped, and
the HTTP handler enforces authenticated membership before using these helpers.
"""
import base64
import binascii
import json
import re
import sqlite3
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS forms(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 name TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published','archived')),
 submit_roles_json TEXT NOT NULL DEFAULT '["owner","admin","member"]',
 fields_json TEXT NOT NULL DEFAULT '[]',
 autofill_json TEXT NOT NULL DEFAULT '{}',
 version INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_forms_workspace ON forms(workspace_id,status);
CREATE TABLE IF NOT EXISTS form_submissions(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 form_id INTEGER NOT NULL REFERENCES forms(id) ON DELETE RESTRICT,
 form_version INTEGER NOT NULL,
 form_name TEXT NOT NULL,
 fields_snapshot_json TEXT NOT NULL,
 answers_json TEXT NOT NULL,
 submitted_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 status TEXT NOT NULL DEFAULT 'submitted' CHECK(status IN ('submitted','in_review','completed','rejected')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_submissions_form ON form_submissions(workspace_id,form_id,id DESC);
CREATE INDEX IF NOT EXISTS idx_submissions_user ON form_submissions(workspace_id,submitted_by,id DESC);
CREATE TABLE IF NOT EXISTS form_uploads(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 form_id INTEGER NOT NULL REFERENCES forms(id) ON DELETE CASCADE,
 submitted_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 submission_id INTEGER REFERENCES form_submissions(id) ON DELETE CASCADE,
 field_id TEXT NOT NULL,
 filename TEXT NOT NULL,
 content_type TEXT NOT NULL,
 file_size INTEGER NOT NULL,
 blob BLOB NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_form_uploads_sub ON form_uploads(submission_id);
"""
FIELD_TYPES = ("text","textarea","email","number","date","select","radio","checkbox","file")
CHOICE_TYPES = ("select","radio")
MAX_FIELDS = 35
MAX_STEPS = 8
MAX_UPLOAD_BYTES = 512 * 1024
MIME_ALLOWED = {
    "application/pdf": (".pdf",),
    "image/png": (".png",),
    "image/jpeg": (".jpg", ".jpeg"),
    "text/plain": (".txt",),
}
ROLES = ("owner","admin","member")
REVIEW_STATUSES = ("submitted","in_review","completed","rejected")


def field_text(obj, key, max_len=120, required=True):
    value = obj.get(key, "")
    if not isinstance(value,str) or len(value)>max_len or (required and not value.strip()):
        raise ValueError(f"{key.replace('_',' ').capitalize()} must be {'non-empty and ' if required else ''}at most {max_len} characters")
    return value.strip()


def validate_definition(raw, allow_empty_stages=False):
    if not isinstance(raw,dict): raise ValueError("Invalid form definition")
    name=field_text(raw,"name",120)
    description=field_text(raw,"description",800,required=False)
    status=raw.get("status","draft")
    if status not in ("draft","published","archived"): raise ValueError("Invalid publication status")
    roles=raw.get("submit_roles",list(ROLES))
    if not isinstance(roles,list) or not roles or len(roles)>3 or len(set(map(str,roles)))!=len(roles) or any(r not in ROLES for r in roles):
        raise ValueError("Choose valid employee roles that can submit")
    fields=raw.get("fields",[])
    if not isinstance(fields,list) or len(fields)>MAX_FIELDS or (status=="published" and not fields):
        raise ValueError(f"Published forms need 1–{MAX_FIELDS} fields")
    normalized=[]
    seen={}
    for field in fields:
        if not isinstance(field,dict): raise ValueError("Invalid form field")
        key=field_text(field,"id",32)
        if not re.fullmatch(r"[a-z][a-z0-9_]*",key) or key in seen:
            raise ValueError("Field IDs must be unique lowercase keys (letters, numbers, underscore)")
        kind=field.get("type","text")
        if kind not in FIELD_TYPES: raise ValueError(f"Unsupported field type: {kind}")
        label=field_text(field,"label",100)
        help_text=field_text(field,"help",220,required=False)
        placeholder=field_text(field,"placeholder",120,required=False)
        required=field.get("required",False)
        if type(required) is not bool: raise ValueError("Required must be true or false")
        options=[]
        if kind in CHOICE_TYPES:
            options=field.get("options",[])
            if not isinstance(options,list) or not 2<=len(options)<=20 or any(not isinstance(o,str) or not o.strip() or len(o)>70 for o in options):
                raise ValueError(f"{label}: add 2–20 options")
            options=[o.strip() for o in options]
            if len(options)!=len(set(options)): raise ValueError(f"{label}: choice options must be unique")
        condition=field.get("show_if")
        if condition is not None:
            def atom(raw):
                if not isinstance(raw,dict) or set(raw) not in ({"field","equals"},{"field","not_equals"}):
                    raise ValueError(f"{label}: invalid visibility comparison")
                source=raw.get("field")
                if source not in seen or seen[source]["type"] not in CHOICE_TYPES+("checkbox",):
                    raise ValueError(f"{label}: visibility must depend on an earlier choice or checkbox")
                parent=seen[source]
                operator="equals" if "equals" in raw else "not_equals"
                expected=raw[operator]
                if parent["type"]=="checkbox":
                    if type(expected) is not bool:
                        raise ValueError(f"{label}: checkbox condition must be true or false")
                elif expected not in parent["options"]:
                    raise ValueError(f"{label}: select a valid condition option")
                return {"field":source,operator:expected}
            if not isinstance(condition,dict):
                raise ValueError(f"{label}: invalid visibility condition")
            if "all" in condition or "any" in condition:
                if len(condition)!=1:raise ValueError(f"{label}: use all or any")
                group=next(iter(condition))
                rules=condition[group]
                if not isinstance(rules,list) or not 1<=len(rules)<=8:
                    raise ValueError(f"{label}: provide 1–8 visibility rules")
                condition={group:[atom(rule) for rule in rules]}
            else:
                condition=atom(condition)
        field_data={"id":key,"type":kind,"label":label,"help":help_text,"placeholder":placeholder,
                    "required":required,"options":options,"show_if":condition}
        if "step_id" in field: field_data["step_id"]=field["step_id"]
        normalized.append(field_data)
        seen[key]=field_data
    steps=validate_steps(raw.get("steps",[]),normalized,allow_empty_stages=allow_empty_stages)
    autofill=validate_autofill(raw.get("autofill"),normalized)
    return {"name":name,"description":description,"status":status,
            "submit_roles":roles,"fields":normalized,"autofill":autofill,"steps":steps}


def validate_steps(raw,fields,allow_empty_stages=False):
    if not isinstance(raw,list) or len(raw)>MAX_STEPS:
        raise ValueError(f"Forms support at most {MAX_STEPS} stages")
    if not raw:
        if any("step_id" in field for field in fields):
            raise ValueError("A field stage needs an existing form stage")
        return []  # legacy one-page form
    steps=[];keys=set()
    for step in raw:
        if not isinstance(step,dict):raise ValueError("Invalid form stage")
        key=field_text(step,"id",32)
        if not re.fullmatch(r"[a-z][a-z0-9_]*",key) or key in keys:
            raise ValueError("Form stage keys must be unique lowercase identifiers")
        keys.add(key)
        steps.append({"id":key,"title":field_text(step,"title",80),
                      "description":field_text(step,"description",240,required=False)})
    previous=-1;counts={k:0 for k in keys}
    order={step["id"]:i for i,step in enumerate(steps)}
    for field in fields:
        key=field.get("step_id")
        if key not in order:raise ValueError("Every field must be assigned to an existing form stage")
        if order[key]<previous:raise ValueError("Fields must follow form stage order")
        counts[key]+=1
        previous=order[key]
    if not allow_empty_stages and any(count==0 for count in counts.values()):
        raise ValueError("Each form stage needs at least one field")
    return steps


def validate_autofill(config,fields):
    if config in (None,{}):return None
    if not isinstance(config,dict) or set(config)!={"collection_id","lookup_form_field","lookup_record_field","field_map"}:
        raise ValueError("Autofill needs a collection, lookup fields and a field map")
    ident=config["collection_id"]
    formkey=config["lookup_form_field"]
    recordkey=config["lookup_record_field"]
    mapping=config["field_map"]
    byid={field["id"]:field for field in fields}
    if type(ident) is not int or ident<1 or formkey not in byid:
        raise ValueError("Autofill needs a valid collection and form lookup field")
    if byid[formkey]["type"] not in ("text","email","number","select"):
        raise ValueError("Autofill lookup must be a text, email, number or dropdown field")
    if not isinstance(recordkey,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",recordkey):
        raise ValueError("Invalid source lookup field")
    if not isinstance(mapping,dict) or not 1<=len(mapping)<=20:
        raise ValueError("Autofill must map 1–20 fields")
    for target,source in mapping.items():
        if target not in byid or target==formkey or byid[target]["type"]=="file":
            raise ValueError("Autofill target must be a non-file form field other than the lookup")
        if not isinstance(source,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",source):
            raise ValueError("Invalid autofill source field")
    return {"collection_id":ident,"lookup_form_field":formkey,
            "lookup_record_field":recordkey,"field_map":mapping}


def validate_autofill_source(c,wid,config,fields):
    """Reject broken or cross-workspace autofill mappings when a form is saved."""
    if not config:return
    import data_setup
    source=data_setup.get_collection(c,wid,config["collection_id"])
    columns={f["key"]:f for f in json.loads(source["fields_json"])}
    targets={f["id"]:f for f in fields}
    lookup=config["lookup_record_field"]
    if lookup not in columns or columns[lookup]["type"] not in ("text","email","number","select"):
        raise ValueError("Autofill lookup source column must exist and be text, email, number or choice")
    for target,key in config["field_map"].items():
        if key not in columns:raise ValueError(f"Autofill source column not found: {key}")
        source_type=columns[key]["type"]
        form_type=targets[target]["type"]
        if form_type=="checkbox" and source_type!="boolean":
            raise ValueError("Autofill yes/no target requires a yes/no source")
        if form_type in ("select","radio") and source_type not in ("text","select"):
            raise ValueError("Autofill choice target requires a text or dropdown source")
        if form_type not in ("checkbox","select","radio") and source_type in ("relation","boolean"):
            raise ValueError("Autofill source type cannot populate that form target")


def perform_autofill(c,wid,row,role,raw_value):
    import data_setup
    if not isinstance(raw_value,str) or not 1<=len(raw_value.strip())<=200:
        raise ValueError("Enter a lookup value of 1–200 characters")
    conf=json.loads(row["autofill_json"] or "{}")
    if not conf:raise ValueError("Autofill is not configured")
    if not data_setup.collection_accessible(c,wid,conf["collection_id"],role):
        raise PermissionError("You cannot access this data source")
    collection=data_setup.get_collection(c,wid,conf["collection_id"])
    source_fields={f["key"]:f for f in json.loads(collection["fields_json"])}
    fields={f["id"]:f for f in json.loads(row["fields_json"])}
    if conf["lookup_record_field"] not in source_fields or any(
        k not in source_fields for k in conf["field_map"].values()):
        raise ValueError("Autofill source fields are no longer available")
    lookup=raw_value.strip()
    matches=c.execute("""SELECT values_json FROM data_records
        WHERE workspace_id=? AND collection_id=?
          AND CAST(json_extract(values_json, ?) AS TEXT)=? LIMIT 2""",
        (wid,conf["collection_id"],f'$.{conf["lookup_record_field"]}',lookup)).fetchall()
    if not matches:raise LookupError("No matching record")
    if len(matches)>1:raise ValueError("Multiple records match; make the lookup field unique")
    source=json.loads(matches[0]["values_json"])
    answers={}
    for target,key in conf["field_map"].items():
        value=source.get(key)
        if value is None:continue
        target_field=fields[target]
        if target_field["type"]=="checkbox":
            if type(value) is not bool:raise ValueError("Source type incompatible with checkbox")
        elif target_field["type"] in ("select","radio"):
            if not isinstance(value,str) or value not in target_field["options"]:
                raise ValueError("Source value is not a valid form choice")
        else:
            if isinstance(value,bool) or not isinstance(value,(int,float,str)):
                raise ValueError("Autofill source value cannot be converted")
            value=str(value)
            if len(value)>4000:raise ValueError("Autofill source value is too long")
        answers[target]=value
    return {"answers":answers,"lookup_form_field":conf["lookup_form_field"]}


def readable_form(row):
    result=dict(row)
    result["fields"]=json.loads(result.pop("fields_json"))
    result["steps"]=json.loads(result.pop("steps_json","[]"))
    result["autofill"]=json.loads(result.pop("autofill_json") or "{}") or None
    result["submit_roles"]=json.loads(result.pop("submit_roles_json"))
    return result


def list_forms(c, wid, role, uid):
    if role in ("owner","admin"):
        rows=c.execute("""SELECT f.*,
            (SELECT COUNT(*) FROM form_submissions s WHERE s.form_id=f.id) AS submission_count
            FROM forms f WHERE f.workspace_id=? ORDER BY f.id DESC""",(wid,))
    else:
        rows=c.execute("""SELECT f.*,
            (SELECT COUNT(*) FROM form_submissions s WHERE s.form_id=f.id AND s.submitted_by=?) AS submission_count
            FROM forms f WHERE f.workspace_id=? AND f.status='published' ORDER BY f.id DESC""",(uid,wid))
    return [readable_form(row) for row in rows if role in ("owner","admin") or role in json.loads(row["submit_roles_json"])]


def one_form(c, wid, fid):
    row=c.execute("SELECT * FROM forms WHERE workspace_id=? AND id=?",(wid,fid)).fetchone()
    if not row: raise LookupError("Form not found")
    return row


def can_access_form(row, role, submit=False):
    if role in ("owner","admin"):
        return (row["status"]=="published" and role in json.loads(row["submit_roles_json"])) if submit else True
    return row["status"]=="published" and role in json.loads(row["submit_roles_json"]) and (not submit or role in ROLES)


def visible(field, answers):
    when=field["show_if"]
    if when is None:return True
    if "all" in when:return all(check_rule(r,answers) for r in when["all"])
    if "any" in when:return any(check_rule(r,answers) for r in when["any"])
    return check_rule(when,answers)


def check_rule(rule,answers):
    key=rule["field"]
    if key not in answers:return False  # A hidden parent cannot make a child visible.
    if "equals" in rule:return answers[key]==rule["equals"]
    return answers[key]!=rule["not_equals"]


def validate_answers(c, wid, fid, uid, fields, raw):
    if not isinstance(raw,dict):
        raise ValueError("Invalid form answers")
    names={f["id"] for f in fields}
    if set(raw)-names: raise ValueError("Answer includes unknown fields")
    normalized={}
    referenced=[]
    for f in fields:
        if not visible(f,normalized):
            continue
        key=f["id"]
        kind=f["type"]
        value=raw.get(key)
        if kind=="checkbox":
            if value is None: value=False
            if type(value) is not bool: raise ValueError(f"{f['label']}: choose yes or no")
            if f["required"] and not value: raise ValueError(f"{f['label']} is required")
        elif kind=="file":
            if value in ("",None): value=None
            if value is not None:
                if type(value) is not int: raise ValueError(f"{f['label']}: upload a file first")
                row=c.execute("""SELECT id FROM form_uploads WHERE id=? AND workspace_id=? AND form_id=?
                    AND submitted_by=? AND submission_id IS NULL AND field_id=?""",
                    (value,wid,fid,uid,key)).fetchone()
                if not row: raise ValueError(f"{f['label']}: uploaded file is not available")
                if value in referenced: raise ValueError("Uploaded files cannot be reused across fields")
                referenced.append(value)
            elif f["required"]: raise ValueError(f"{f['label']} is required")
        else:
            if value is None: value=""
            if not isinstance(value,str): raise ValueError(f"{f['label']}: invalid answer")
            value=value.strip()
            maxlen=4000 if kind=="textarea" else 500
            if len(value)>maxlen: raise ValueError(f"{f['label']}: maximum {maxlen} characters")
            if not value:
                if f["required"]: raise ValueError(f"{f['label']} is required")
            elif kind=="email":
                if len(value)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",value):
                    raise ValueError(f"{f['label']}: enter a valid email address")
            elif kind=="number":
                try:
                    from decimal import Decimal
                    n=Decimal(value)
                    if not n.is_finite() or abs(n)>10**12: raise ValueError()
                    value=str(n)
                except Exception:
                    raise ValueError(f"{f['label']}: enter a valid number")
            elif kind=="date":
                try:
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value): raise ValueError()
                    datetime.strptime(value,"%Y-%m-%d")
                except ValueError: raise ValueError(f"{f['label']}: enter a valid date")
            elif kind in CHOICE_TYPES and value not in f["options"]:
                raise ValueError(f"{f['label']}: choose one of the available options")
        normalized[key]=value
    return normalized,referenced


def save_submission(c, wid, row, uid, answers):
    fields=json.loads(row["fields_json"])
    normalized,file_ids=validate_answers(c,wid,row["id"],uid,fields,answers)
    cur=c.execute("""INSERT INTO form_submissions
        (workspace_id,form_id,form_version,form_name,fields_snapshot_json,answers_json,submitted_by)
        VALUES(?,?,?,?,?,?,?)""",
        (wid,row["id"],row["version"],row["name"],row["fields_json"],json.dumps(normalized),uid))
    if file_ids:
        c.executemany("UPDATE form_uploads SET submission_id=? WHERE id=? AND submission_id IS NULL",
                      [(cur.lastrowid,fid) for fid in file_ids])
    return cur.lastrowid


def readable_submission(row,c=None):
    d=dict(row)
    d["answers"]=json.loads(d.pop("answers_json"))
    d["fields_snapshot"]=json.loads(d.pop("fields_snapshot_json"))
    if c is not None:
        # Preserve the original submitted answers and field snapshot for audit/history.
        import m365_form_mirrors
        count=m365_form_mirrors.revision_count(c,row["id"])
        d["sync_revisions"]=count
        if count:
            d["original_answers"]=dict(d["answers"])
            d["answers"]=m365_form_mirrors.effective_answers(c,row)
    return d


def list_submissions(c,wid,fid,uid,admin):
    if admin:
        rows=c.execute("""SELECT s.*,u.name AS submitted_name FROM form_submissions s LEFT JOIN users u
            ON s.submitted_by=u.id WHERE s.workspace_id=? AND s.form_id=? ORDER BY s.id DESC LIMIT 250""",(wid,fid))
    else:
        rows=c.execute("""SELECT s.*,u.name AS submitted_name FROM form_submissions s LEFT JOIN users u
            ON s.submitted_by=u.id WHERE s.workspace_id=? AND s.form_id=? AND s.submitted_by=? ORDER BY s.id DESC LIMIT 250""",(wid,fid,uid))
    return [readable_submission(r,c) for r in rows]


def validate_upload(field, filename, mime, encoded):
    if field["type"]!="file": raise ValueError("Select a file upload field")
    if not isinstance(filename,str) or not 1<=len(filename)<=150 or any(x in filename for x in ("/","\\","\0","\r","\n")):
        raise ValueError("Invalid file name")
    if mime not in MIME_ALLOWED or not any(filename.lower().endswith(ext) for ext in MIME_ALLOWED[mime]):
        raise ValueError("Allowed files: PDF, PNG, JPEG or plain text")
    if not isinstance(encoded,str) or len(encoded)>((MAX_UPLOAD_BYTES+2)//3*4+16):
        raise ValueError("File exceeds 512 KiB")
    try:
        data=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error): raise ValueError("Invalid file content")
    if not data or len(data)>MAX_UPLOAD_BYTES: raise ValueError("File must be 1–512 KiB")
    if mime=="application/pdf" and not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF file")
    if mime=="image/png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid PNG file")
    if mime=="image/jpeg" and not data.startswith(b"\xff\xd8\xff"):
        raise ValueError("Invalid JPEG file")
    if mime=="text/plain" and (b"\0" in data or not _is_utf8(data)):
        raise ValueError("Plain text files must be UTF-8")
    return data


def _is_utf8(data):
    try: data.decode("utf-8");return True
    except UnicodeDecodeError:return False
