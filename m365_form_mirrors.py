"""Form submission two-way Microsoft 365 mirrors.

Revision-only updates to historical submissions: original answers_json and field
snapshots never change. Graph updates are opt-in, unique-keyed, non-destructive.
External imports never fire TaskAFDY's form-submitted automation.
"""
import json
import re
import time
import uuid
from decimal import Decimal, InvalidOperation
from datetime import datetime
import forms_engine as forms
import m365_mirrors as graph

SCHEMA = """
CREATE TABLE IF NOT EXISTS m365_form_mirrors(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 form_id INTEGER NOT NULL REFERENCES forms(id) ON DELETE RESTRICT,
 kind TEXT NOT NULL CHECK(kind IN ('list','excel')),
 site_id TEXT NOT NULL DEFAULT '',
 list_id TEXT NOT NULL DEFAULT '',
 drive_id TEXT NOT NULL DEFAULT '',
 item_id TEXT NOT NULL DEFAULT '',
 table_name TEXT NOT NULL DEFAULT '',
 key_column TEXT NOT NULL DEFAULT 'TaskAFDYKey',
 column_map_json TEXT NOT NULL,
 enabled INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(workspace_id,form_id,kind,site_id,list_id,drive_id,item_id,table_name)
);
CREATE TABLE IF NOT EXISTS form_submission_sync_revisions(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 submission_id INTEGER NOT NULL REFERENCES form_submissions(id) ON DELETE RESTRICT,
 answers_json TEXT NOT NULL,
 source TEXT NOT NULL CHECK(source IN ('sharepoint','excel','admin')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_form_sync_revisions ON form_submission_sync_revisions(submission_id,id DESC);
CREATE TRIGGER IF NOT EXISTS guard_form_sync_revision_update
 BEFORE UPDATE ON form_submission_sync_revisions BEGIN
 SELECT RAISE(ABORT,'Form submission revisions are append only'); END;
CREATE TRIGGER IF NOT EXISTS guard_form_sync_revision_delete
 BEFORE DELETE ON form_submission_sync_revisions BEGIN
 SELECT RAISE(ABORT,'Form submission revisions are append only'); END;
CREATE TABLE IF NOT EXISTS m365_form_mirror_links(
 mirror_id INTEGER NOT NULL REFERENCES m365_form_mirrors(id) ON DELETE RESTRICT,
 submission_id INTEGER NOT NULL REFERENCES form_submissions(id) ON DELETE RESTRICT,
 remote_key TEXT NOT NULL,
 local_hash TEXT,
 remote_hash TEXT,
 remote_id TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(mirror_id,submission_id),
 UNIQUE(mirror_id,remote_key)
);
CREATE TABLE IF NOT EXISTS m365_form_mirror_runs(
 id INTEGER PRIMARY KEY,
 mirror_id INTEGER NOT NULL REFERENCES m365_form_mirrors(id) ON DELETE RESTRICT,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 status TEXT NOT NULL CHECK(status IN ('done','failed','conflicts')),
 imported INTEGER NOT NULL DEFAULT 0,
 exported INTEGER NOT NULL DEFAULT 0,
 conflicts INTEGER NOT NULL DEFAULT 0,
 error TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS m365_form_mirror_conflicts(
 id INTEGER PRIMARY KEY,
 mirror_id INTEGER NOT NULL REFERENCES m365_form_mirrors(id) ON DELETE RESTRICT,
 submission_id INTEGER REFERENCES form_submissions(id) ON DELETE RESTRICT,
 remote_key TEXT NOT NULL,
 local_hash TEXT NOT NULL,
 remote_hash TEXT NOT NULL,
 detected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 resolved_at TEXT,
 UNIQUE(mirror_id,remote_key,local_hash,remote_hash)
);
CREATE TABLE IF NOT EXISTS m365_form_mirror_locks(
 mirror_id INTEGER PRIMARY KEY REFERENCES m365_form_mirrors(id) ON DELETE RESTRICT,
 owner TEXT NOT NULL,
 expires_at INTEGER NOT NULL
);
"""

def schema(c):
    c.executescript(SCHEMA)

def effective_answers(c, submission):
    sid = submission["id"]
    revision=c.execute(
        "SELECT answers_json FROM form_submission_sync_revisions WHERE submission_id=? ORDER BY id DESC LIMIT 1",
        (sid,)).fetchone()
    original=json.loads(submission["answers_json"])
    return json.loads(revision["answers_json"]) if revision else original

def revision_count(c, sid):
    return c.execute("SELECT COUNT(*) FROM form_submission_sync_revisions WHERE submission_id=?",(sid,)).fetchone()[0]

def _field_info(form):
    return {item["id"]:item for item in json.loads(form["fields_json"])}

def create(c, wid, raw):
    if not isinstance(raw,dict) or type(raw.get("form_id")) is not int:
        raise ValueError("Select a form")
    form=c.execute("SELECT * FROM forms WHERE workspace_id=? AND id=?",(wid,raw["form_id"])).fetchone()
    if not form:raise ValueError("Form not found")
    if form["status"]!="published":
        raise ValueError("Publish the form before enabling two-way synchronization")
    kind=raw.get("kind")
    if kind not in ("list","excel"):raise ValueError("Choose SharePoint List or Excel")
    ids={}
    for name in ("site_id","list_id","drive_id","item_id","table_name"):
        value=raw.get(name,"")
        if not isinstance(value,str) or len(value)>220 or (value and not graph._ident(value)):
            raise ValueError("Invalid Graph destination "+name)
        ids[name]=value
    if kind=="list" and not(ids["site_id"] and ids["list_id"]):
        raise ValueError("Site and list IDs required")
    if kind=="excel" and not(ids["drive_id"] and ids["item_id"] and ids["table_name"]):
        raise ValueError("Drive, workbook and table IDs required")
    key=raw.get("key_column","TaskAFDYKey")
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}",key):
        raise ValueError("Invalid remote key column")
    mapping=raw.get("column_map")
    if not isinstance(mapping,list) or not 1<=len(mapping)<=35:
        raise ValueError("Provide 1–35 field mappings")
    fields=_field_info(form)
    used_sources=set()
    used_targets={key}
    parsed=[]
    for mapping_item in mapping:
        if not isinstance(mapping_item,dict):raise ValueError("Invalid mapping")
        source,target=mapping_item.get("source"),mapping_item.get("target")
        if not isinstance(source,str) or source not in fields or fields[source]["type"]=="file":
            raise ValueError("Choose an existing non-file form field")
        if not isinstance(target,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}",target):
            raise ValueError("Invalid remote column")
        if source in used_sources or target in used_targets:
            raise ValueError("Duplicate or reserved mapping")
        used_sources.add(source)
        used_targets.add(target)
        parsed.append({"source":source,"target":target})
    cur=c.execute("""INSERT INTO m365_form_mirrors
        (workspace_id,form_id,kind,site_id,list_id,drive_id,item_id,table_name,key_column,column_map_json)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (wid,form["id"],kind,ids["site_id"],ids["list_id"],ids["drive_id"],ids["item_id"],
        ids["table_name"],key,json.dumps(parsed)))
    return cur.lastrowid

def list_mirrors(c,wid):
    return [{**dict(row),"column_map":json.loads(row["column_map_json"])}
        for row in c.execute("SELECT * FROM m365_form_mirrors WHERE workspace_id=? ORDER BY id DESC",(wid,))]

def recent_runs(c,wid):
    return [dict(row) for row in c.execute("""SELECT * FROM m365_form_mirror_runs
        WHERE workspace_id=? ORDER BY id DESC LIMIT 60""",(wid,))]

def conflicts(c,wid,mid):
    if not c.execute("SELECT 1 FROM m365_form_mirrors WHERE workspace_id=? AND id=?",(wid,mid)).fetchone():
        raise ValueError("Form mirror not found")
    return [dict(row) for row in c.execute("""SELECT * FROM m365_form_mirror_conflicts
        WHERE mirror_id=? AND resolved_at IS NULL ORDER BY id DESC LIMIT 100""",(mid,))]

def _normalized_value(value,field):
    kind=field["type"]
    if value is None or value=="":
        return False if kind=="checkbox" else ""
    if kind=="checkbox":
        if type(value) is bool:return value
        if isinstance(value,str) and value.lower() in ("true","false"):
            return value.lower()=="true"
        raise ValueError("Invalid yes/no answer from remote")
    if isinstance(value,bool) or not isinstance(value,(int,float,str)):
        raise ValueError("Invalid remote answer type")
    value=str(value).strip()
    if len(value)>(4000 if kind=="textarea" else 500):
        raise ValueError("Remote answer exceeds field length")
    if kind=="email" and value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",value):
        raise ValueError("Remote email is invalid")
    if kind=="number" and value:
        try:
            n=Decimal(value)
            if not n.is_finite() or abs(n)>10**12:raise ValueError("Invalid remote number")
            value=str(n)
        except InvalidOperation as exc:raise ValueError("Invalid remote number") from exc
    if kind=="date" and value:
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):raise ValueError()
            datetime.strptime(value,"%Y-%m-%d")
        except ValueError as exc:raise ValueError("Invalid remote date") from exc
    if kind in ("select","radio") and value and value not in field["options"]:
        raise ValueError("Remote value is not a valid choice")
    return value

def _canonical(values,mapping,fields):
    return {p["source"]:_normalized_value(values.get(p["source"]),fields[p["source"]])
            for p in mapping}

def _patch_answers(current, remote, mapping, field_info, snapshot):
    updated=dict(current)
    for pair in mapping:
        field=field_info.get(pair["source"])
        if not field:raise ValueError("A mapped historical field no longer exists")
        if field["type"]=="file":raise ValueError("Cannot overwrite attachments")
        updated[pair["source"]]=_normalized_value(remote.get(pair["target"]),field)
    for field in snapshot:
        key=field["id"]
        if forms.visible(field, updated):
            if field["required"] and updated.get(key) in ("",None,False):
                raise ValueError("Remote edit leaves required answer missing")
        elif key in updated and key in {item["source"] for item in mapping}:
            raise ValueError("Remote value targets a hidden conditional field")
    return updated

def append_revision(c,wid,sid,patch,source="admin"):
    if source not in ("admin","sharepoint","excel") or not isinstance(patch,dict):
        raise ValueError("Invalid revision")
    row=c.execute("SELECT * FROM form_submissions WHERE workspace_id=? AND id=?",(wid,sid)).fetchone()
    if not row:raise ValueError("Submission not found")
    snapshot=json.loads(row["fields_snapshot_json"])
    fields={field["id"]:field for field in snapshot}
    if any(k not in fields or fields[k]["type"]=="file" for k in patch):
        raise ValueError("Revision field is not a valid non-file answer")
    new=effective_answers(c,row)
    for k,v in patch.items():
        new[k]=_normalized_value(v,fields[k])
    for f in snapshot:
        if f["required"] and forms.visible(f,new) and new.get(f["id"]) in ("",None,False):
            raise ValueError("Revision makes a required answer empty")
    c.execute("""INSERT INTO form_submission_sync_revisions(workspace_id,submission_id,answers_json,source)
        VALUES(?,?,?,?)""",(wid,sid,json.dumps(new,ensure_ascii=False),source))
    return new

def _insert_remote_submission(c,form,raw,mapping):
    fields=json.loads(form["fields_json"])
    answers=_patch_answers({},raw,mapping,{f["id"]:f for f in fields},fields)
    # Validate complete new submissions using the ordinary employee form validator.
    answers,attachments=forms.validate_answers(c,form["workspace_id"],form["id"],None,fields,answers)
    if attachments:raise ValueError("Remote imports cannot attach files")
    cur=c.execute("""INSERT INTO form_submissions(workspace_id,form_id,form_version,form_name,
        fields_snapshot_json,answers_json,submitted_by) VALUES(?,?,?,?,?,?,NULL)""",
        (form["workspace_id"],form["id"],form["version"],form["name"],form["fields_json"],
         json.dumps(answers,ensure_ascii=False)))
    return cur.lastrowid,answers

def _mark_link(c,mid,sid,key,lh,rh,remote_id=""):
    c.execute("""INSERT INTO m365_form_mirror_links(mirror_id,submission_id,remote_key,local_hash,remote_hash,remote_id)
        VALUES(?,?,?,?,?,?) ON CONFLICT(mirror_id,submission_id)
        DO UPDATE SET local_hash=excluded.local_hash,remote_hash=excluded.remote_hash,remote_id=excluded.remote_id""",
        (mid,sid,key,lh,rh,remote_id))
    if lh==rh and lh is not None:
        c.execute("""UPDATE m365_form_mirror_conflicts SET resolved_at=CURRENT_TIMESTAMP
            WHERE mirror_id=? AND remote_key=? AND resolved_at IS NULL""",(mid,key))

def _conflict(c,mid,sid,key,lh,rh):
    c.execute("""INSERT OR IGNORE INTO m365_form_mirror_conflicts
        (mirror_id,submission_id,remote_key,local_hash,remote_hash) VALUES(?,?,?,?,?)""",
        (mid,sid,key,lh,rh))

def sync_mirror(c,wid,mid,token=None,transport=None):
    mrow=c.execute("SELECT * FROM m365_form_mirrors WHERE workspace_id=? AND id=? AND enabled=1",(wid,mid)).fetchone()
    if not mrow:raise ValueError("Form mirror not found or disabled")
    m=dict(mrow)
    owner=uuid.uuid4().hex
    now=int(time.time())
    c.execute("INSERT OR IGNORE INTO m365_form_mirror_locks(mirror_id,owner,expires_at) VALUES(?,?,?)",
              (mid,"",0))
    acquired=c.execute("""UPDATE m365_form_mirror_locks SET owner=?,expires_at=?
        WHERE mirror_id=? AND expires_at<?""",(owner,now+1800,mid,now)).rowcount
    if not acquired:raise ValueError("Form is already synchronizing")
    c.commit()
    result={"status":"done","imported":0,"exported":0,"conflicts":0,"error":""}
    mapping=json.loads(m["column_map_json"])
    form=c.execute("SELECT * FROM forms WHERE workspace_id=? AND id=?",(wid,m["form_id"])).fetchone()
    def call(method,path,payload):
        return graph.m365_connector.graph_call(method,path,payload,token,transport)
    try:
        remote,cols=graph._read_remote(m,call)
        base=graph._base(m)
        all_subs=c.execute("SELECT * FROM form_submissions WHERE workspace_id=? AND form_id=?",
            (wid,m["form_id"])).fetchall()
        local={row["id"]:row for row in all_subs}
        links={row["remote_key"]:dict(row) for row in c.execute(
            "SELECT * FROM m365_form_mirror_links WHERE mirror_id=?",(mid,))}
        # Preflight all incoming values before importing any row. A later
        # malformed remote row must not cause partial local imports.
        for key,remote_row in remote.items():
            linked=links.get(key)
            historical=local.get(linked["submission_id"]) if linked else None
            if historical is None:
                if linked:raise ValueError("Linked submission missing; manual recovery required")
                if form["status"]!="published":
                    raise ValueError("Form must be published before importing new submissions")
                fields=json.loads(form["fields_json"])
                candidate=_patch_answers({},remote_row["fields"],mapping,
                                         {f["id"]:f for f in fields},fields)
                forms.validate_answers(c,wid,form["id"],None,fields,candidate)
            else:
                snapshot=json.loads(historical["fields_snapshot_json"])
                columns={f["id"]:f for f in snapshot}
                if all(p["source"] in columns for p in mapping):
                    existing=effective_answers(c,historical)
                    _patch_answers(existing,remote_row["fields"],mapping,columns,snapshot)
        for key,remote_row in remote.items():
            link=links.get(key)
            target_sub=local.get(link["submission_id"]) if link else None
            target_fields=({f["id"]:f for f in json.loads(target_sub["fields_snapshot_json"])}
                           if target_sub is not None else _field_info(form))
            # Normalize Excel numerical/empty values before comparing hashes.
            remote_normalized=_canonical(graph._remote_values(remote_row["fields"],mapping),
                                         mapping,target_fields) if all(
                                         p["source"] in target_fields for p in mapping) else None
            rh=graph._hash(remote_normalized) if remote_normalized is not None else "invalid_historical_fields"
            if not link:
                if form["status"]!="published":
                    raise ValueError("Form must be published to import new submissions")
                sid,answers=_insert_remote_submission(c,form,remote_row["fields"],mapping)
                local[sid]=c.execute("SELECT * FROM form_submissions WHERE id=?",(sid,)).fetchone()
                digest=graph._hash(_canonical(answers,mapping,_field_info(form)))
                _mark_link(c,mid,sid,key,digest,rh,remote_row["remote_id"])
                result["imported"]+=1
                continue
            sid=link["submission_id"]
            row=local.get(sid)
            if row is None:raise ValueError("Linked submission missing; manual recovery required")
            snapshot=json.loads(row["fields_snapshot_json"])
            fields={f["id"]:f for f in snapshot}
            if any(pair["source"] not in fields for pair in mapping):
                _conflict(c,mid,sid,key,"historical_fields_missing",rh)
                result["conflicts"]+=1
                continue
            answers=effective_answers(c,row)
            lv=_canonical(answers,mapping,fields)
            lh=graph._hash(lv)
            remote_changed=rh!=link["remote_hash"]
            local_changed=lh!=link["local_hash"]
            if remote_changed and local_changed and lh!=rh:
                _conflict(c,mid,sid,key,lh,rh)
                result["conflicts"]+=1
                continue
            if remote_changed and not local_changed:
                updated=_patch_answers(answers,remote_row["fields"],mapping,fields,snapshot)
                if updated!=answers:
                    c.execute("""INSERT INTO form_submission_sync_revisions
                        (workspace_id,submission_id,answers_json,source) VALUES(?,?,?,?)""",
                        (wid,sid,json.dumps(updated,ensure_ascii=False),m["kind"]=="list" and "sharepoint" or "excel"))
                    result["imported"]+=1
                lh=graph._hash(_canonical(updated,mapping,fields))
            elif local_changed and not remote_changed:
                graph._write(c,m,call,base,key,lv,remote_row,cols)
                result["exported"]+=1
                rh=lh
            _mark_link(c,mid,sid,key,lh,rh,remote_row["remote_id"])
        for key,link in links.items():
            if key in remote:continue
            sid=link["submission_id"]
            row=local.get(sid)
            if not row:raise ValueError("Linked submission missing; manual recovery required")
            values=effective_answers(c,row)
            fields={f["id"]:f for f in json.loads(row["fields_snapshot_json"])}
            if any(p["source"] not in fields for p in mapping):
                _conflict(c,mid,sid,key,"historical_fields_missing","remote_missing")
                result["conflicts"]+=1
                continue
            lv=_canonical(values,mapping,fields)
            if link["local_hash"] is None and link["remote_hash"] is None:
                rid=graph._write(c,m,call,base,key,lv,None,cols)
                digest=graph._hash(lv)
                _mark_link(c,mid,sid,key,digest,digest,rid)
                result["exported"]+=1
            else:
                _conflict(c,mid,sid,key,graph._hash(lv),"remote_missing")
                result["conflicts"]+=1
        linked_ids={item["submission_id"] for item in links.values()}
        for sid,row in local.items():
            if sid in linked_ids:continue
            if c.execute("SELECT 1 FROM m365_form_mirror_links WHERE mirror_id=? AND submission_id=?",
                         (mid,sid)).fetchone():continue
            fields={f["id"] for f in json.loads(row["fields_snapshot_json"])}
            if any(pair["source"] not in fields for pair in mapping):
                _conflict(c,mid,sid,"no_key_"+str(sid),"historical_fields_missing","not_exported")
                result["conflicts"]+=1
                continue
            key="s_"+uuid.uuid4().hex
            c.execute("""INSERT INTO m365_form_mirror_links(mirror_id,submission_id,remote_key)
                 VALUES(?,?,?)""",(mid,sid,key))
            c.commit()  # Idempotency key must survive uncertain network writes.
            answers=effective_answers(c,row)
            fields={f["id"]:f for f in json.loads(row["fields_snapshot_json"])}
            lv=_canonical(answers,mapping,fields)
            rid=graph._write(c,m,call,base,key,lv,None,cols)
            digest=graph._hash(lv)
            _mark_link(c,mid,sid,key,digest,digest,rid)
            result["exported"]+=1
        result["status"]="conflicts" if result["conflicts"] else "done"
    except (ValueError,KeyError,TypeError,IndexError) as exc:
        result.update(status="failed",error=str(exc)[:250])
    except Exception as exc:
        result.update(status="failed",error="Remote service error ("+type(exc).__name__+")")
    c.execute("""INSERT INTO m365_form_mirror_runs
      (mirror_id,workspace_id,status,imported,exported,conflicts,error) VALUES(?,?,?,?,?,?,?)""",
      (mid,wid,result["status"],result["imported"],result["exported"],result["conflicts"],result["error"]))
    c.execute("DELETE FROM m365_form_mirror_locks WHERE mirror_id=? AND owner=?",(mid,owner))
    c.commit()
    return result
