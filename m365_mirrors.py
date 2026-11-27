"""Microsoft 365 managed-collection two-way synchronization.

Conservative, no-delete reconciliation. TaskAFDYKey is required on remote Lists
and Excel tables. Remote and local edits to the same record generate conflicts;
the worker never silently chooses a side. All remote access uses the existing
fixed Microsoft Graph origin and server-supplied token.
"""
import hashlib
import json
import re
import uuid
import time
from urllib.parse import quote, urlsplit
import m365_connector
import data_setup

SCHEMA = """
CREATE TABLE IF NOT EXISTS m365_mirrors (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 collection_id INTEGER NOT NULL REFERENCES data_collections(id) ON DELETE RESTRICT,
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
 UNIQUE(workspace_id,collection_id)
);
CREATE TABLE IF NOT EXISTS m365_mirror_links (
 mirror_id INTEGER NOT NULL REFERENCES m365_mirrors(id) ON DELETE RESTRICT,
 record_id INTEGER NOT NULL REFERENCES data_records(id) ON DELETE RESTRICT,
 remote_key TEXT NOT NULL,
 local_hash TEXT,
 remote_hash TEXT,
 remote_id TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(mirror_id,record_id),
 UNIQUE(mirror_id,remote_key)
);
CREATE TABLE IF NOT EXISTS m365_mirror_runs (
 id INTEGER PRIMARY KEY,
 mirror_id INTEGER NOT NULL REFERENCES m365_mirrors(id) ON DELETE RESTRICT,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 status TEXT NOT NULL CHECK(status IN ('done','failed','conflicts')),
 imported INTEGER NOT NULL DEFAULT 0,
 exported INTEGER NOT NULL DEFAULT 0,
 conflicts INTEGER NOT NULL DEFAULT 0,
 error TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS m365_mirror_conflicts (
 id INTEGER PRIMARY KEY,
 mirror_id INTEGER NOT NULL REFERENCES m365_mirrors(id) ON DELETE RESTRICT,
 record_id INTEGER REFERENCES data_records(id) ON DELETE RESTRICT,
 remote_key TEXT NOT NULL,
 local_hash TEXT NOT NULL,
 remote_hash TEXT NOT NULL,
 detected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 resolved_at TEXT,
 UNIQUE(mirror_id,remote_key,local_hash,remote_hash)
);
CREATE INDEX IF NOT EXISTS idx_m365_mirror_runs ON m365_mirror_runs(workspace_id,mirror_id,id);
CREATE TABLE IF NOT EXISTS m365_mirror_locks (
 mirror_id INTEGER PRIMARY KEY REFERENCES m365_mirrors(id) ON DELETE RESTRICT,
 owner TEXT NOT NULL,
 expires_at INTEGER NOT NULL
);
"""

def schema(c):
    c.executescript(SCHEMA)

def _hash(values):
    return hashlib.sha256(json.dumps(values,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

def _ident(value):
    return isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9_.!{}:-]{1,220}",value) is not None

def create(c,wid,raw):
    if not isinstance(raw,dict):raise ValueError("Invalid two-way mirror")
    cid=raw.get("collection_id")
    if type(cid) is not int:raise ValueError("Select a Data Setup collection")
    collection=data_setup.get_collection(c,wid,cid)
    kind=raw.get("kind")
    if kind not in ("list","excel"):raise ValueError("Select SharePoint List or Excel table")
    fields={}
    for k in ("site_id","list_id","drive_id","item_id","table_name"):
        value=raw.get(k,"")
        if not isinstance(value,str) or len(value)>220 or (value and not _ident(value)):
            raise ValueError("Invalid Microsoft Graph identifier: "+k)
        fields[k]=value
    if kind=="list" and not(fields["site_id"] and fields["list_id"]):
        raise ValueError("List requires site and list IDs")
    if kind=="excel" and not(fields["drive_id"] and fields["item_id"] and fields["table_name"]):
        raise ValueError("Excel requires drive, workbook and table IDs")
    key=raw.get("key_column","TaskAFDYKey")
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}",key):
        raise ValueError("Invalid remote key column")
    mapping=raw.get("column_map")
    if not isinstance(mapping,list) or not 1<=len(mapping)<=40:
        raise ValueError("Provide 1–40 field mappings")
    allowed={f["key"]:f for f in json.loads(collection["fields_json"])}
    parsed=[]
    targets=set()
    for row in mapping:
        if not isinstance(row,dict):raise ValueError("Invalid field mapping")
        source,target=row.get("source"),row.get("target")
        if not isinstance(source,str) or source not in allowed:raise ValueError("Unknown collection field")
        if allowed[source]["type"]=="relation":raise ValueError("Relationship fields cannot be mirrored directly")
        if not isinstance(target,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}",target):
            raise ValueError("Invalid destination column")
        if target in targets or target==key or source in {r["source"] for r in parsed}:
            raise ValueError("Duplicate or reserved destination column")
        parsed.append({"source":source,"target":target})
        targets.add(target)
    cur=c.execute("""INSERT INTO m365_mirrors (workspace_id,collection_id,kind,site_id,list_id,
        drive_id,item_id,table_name,key_column,column_map_json) VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (wid,cid,kind,fields["site_id"],fields["list_id"],fields["drive_id"],fields["item_id"],
         fields["table_name"],key,json.dumps(parsed)))
    return cur.lastrowid

def list_mirrors(c,wid):
    return [{**dict(row),"column_map":json.loads(row["column_map_json"])} for row in c.execute(
        "SELECT * FROM m365_mirrors WHERE workspace_id=? ORDER BY id DESC",(wid,))]

def recent_runs(c,wid):
    return [dict(row) for row in c.execute("""SELECT * FROM m365_mirror_runs
       WHERE workspace_id=? ORDER BY id DESC LIMIT 60""",(wid,))]

def conflicts(c,wid,mid):
    mirror=c.execute("SELECT id FROM m365_mirrors WHERE id=? AND workspace_id=?",(mid,wid)).fetchone()
    if not mirror:raise ValueError("Mirror not found")
    return [dict(row) for row in c.execute("""SELECT * FROM m365_mirror_conflicts
       WHERE mirror_id=? AND resolved_at IS NULL ORDER BY id DESC LIMIT 100""",(mid,))]

def _base(m):
    q=lambda k:quote(m[k],safe="")
    if m["kind"]=="list":
        return "/sites/"+q("site_id")+"/lists/"+q("list_id")+"/items"
    return "/drives/"+q("drive_id")+"/items/"+q("item_id")+"/workbook/tables/"+q("table_name")

def _read_pages(base,call,limit=500):
    """Read Graph OData pages while preventing arbitrary nextLink URLs."""
    path=base
    seen=set()
    items=[]
    for _ in range(30):
        if path in seen:raise ValueError("Graph pagination loop")
        seen.add(path)
        result=call("GET",path,None)
        if not isinstance(result,dict) or not isinstance(result.get("value"),list):
            raise ValueError("Graph returned an invalid record list")
        items.extend(result["value"])
        if len(items)>limit:raise ValueError("Graph dataset exceeds 500 records; narrow the mirror")
        next_url=result.get("@odata.nextLink")
        if not next_url:break
        parsed=urlsplit(next_url)
        if parsed.scheme!="https" or parsed.netloc!="graph.microsoft.com" or not parsed.path.startswith("/v1.0"+base.split("?")[0]):
            raise ValueError("Graph pagination redirected outside the selected collection")
        path=parsed.path[len("/v1.0"):]+("?" + parsed.query if parsed.query else "")
    else:raise ValueError("Too many Graph pages")
    return items

def _read_remote(m,call):
    base=_base(m)
    mapping=json.loads(m["column_map_json"])
    needed={r["target"] for r in mapping}|{m["key_column"]}
    if m["kind"]=="list":
        rows=_read_pages(base+"?$expand=fields&$top=200",call)
        parsed=[]
        for row in rows:
            fields=row.get("fields")
            if not isinstance(fields,dict):raise ValueError("SharePoint row has no fields")
            parsed.append({"key":fields.get(m["key_column"]),"remote_id":str(row.get("id","")),
                           "fields":fields,"index":None,"etag":row.get("eTag") or row.get("@odata.etag")})
    else:
        cols=_read_pages(base+"/columns",call)
        names=[item.get("name") for item in cols]
        if len(names)!=len(set(names)) or not needed.issubset(set(names)):
            raise ValueError("Excel table must include columns: "+", ".join(sorted(needed-set(names))))
        rows=_read_pages(base+"/rows",call)
        parsed=[]
        for row in rows:
            matrix=row.get("values")
            if not isinstance(matrix,list) or len(matrix)!=1 or not isinstance(matrix[0],list) or len(matrix[0])!=len(names):
                raise ValueError("Invalid Excel row shape")
            fields=dict(zip(names,matrix[0]))
            index=row.get("index")
            if type(index) is not int or index<0:raise ValueError("Missing stable Excel row index")
            parsed.append({"key":fields.get(m["key_column"]),"remote_id":"","fields":fields,
                           "index":index,"etag":None})
    result={}
    for r in parsed:
        key=r["key"]
        if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,96}",key):
            raise ValueError("Remote rows require a unique, populated "+m["key_column"]+" column")
        if key in result:raise ValueError("Duplicate remote key; sync stopped to protect records")
        result[key]=r
    return result,names if m["kind"]=="excel" else None

def _local_values(values,mapping):
    return {r["source"]:values.get(r["source"]) for r in mapping}

def _remote_values(fields,mapping):
    def normalize(value):
        if value=="":return None
        if isinstance(value,str) and len(value)>1 and value[0]=="'" and value[1] in "=+-@\\t\\r\\n":
            return value[1:]
        return value
    return {r["source"]:normalize(fields.get(r["target"])) for r in mapping}

def _remote_payload(m,mapping,key,values,columns):
    data={r["target"]:values.get(r["source"]) for r in mapping}
    data[m["key_column"]]=key
    if m["kind"]=="list":return {"fields":data}
    return {"values":[[m365_connector._safe_spreadsheet_value(data.get(col)) for col in columns]]}

def _apply_remote(c,m,local_id,remote_values):
    row=c.execute("SELECT values_json FROM data_records WHERE workspace_id=? AND collection_id=? AND id=?",
                  (m["workspace_id"],m["collection_id"],local_id)).fetchone() if local_id else None
    values=json.loads(row["values_json"]) if row else {}
    values.update(remote_values)
    return data_setup.save_record(c,m["workspace_id"],None,m["collection_id"],values,local_id)

def _mark_link(c,mid,record,key,local_hash,remote_hash,remote_id=""):
    c.execute("""INSERT INTO m365_mirror_links(mirror_id,record_id,remote_key,local_hash,remote_hash,remote_id)
      VALUES(?,?,?,?,?,?) ON CONFLICT(mirror_id,record_id) DO UPDATE SET
      local_hash=excluded.local_hash,remote_hash=excluded.remote_hash,remote_id=excluded.remote_id""",
      (mid,record,key,local_hash,remote_hash,remote_id))
    if local_hash is not None and local_hash==remote_hash:
        c.execute("""UPDATE m365_mirror_conflicts SET resolved_at=CURRENT_TIMESTAMP
            WHERE mirror_id=? AND remote_key=? AND resolved_at IS NULL""",(mid,key))

def _record_conflict(c,mid,record,key,lh,rh):
    c.execute("""INSERT OR IGNORE INTO m365_mirror_conflicts
       (mirror_id,record_id,remote_key,local_hash,remote_hash) VALUES(?,?,?,?,?)""",
       (mid,record,key,lh,rh))

def _write(c,m,call,base,key,local_values,remote_row,columns):
    payload=_remote_payload(m,json.loads(m["column_map_json"]),key,local_values,columns)
    if not remote_row:
        path=base if m["kind"]=="list" else base+"/rows/add"
        result=call("POST",path,payload)
        if not isinstance(result,dict):raise ValueError("Invalid Graph response to insert")
        return str(result.get("id",""))
    if m["kind"]=="list":
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,96}",remote_row["remote_id"]):
            raise ValueError("Invalid remote SharePoint row ID")
        call("PATCH",base+"/"+quote(remote_row["remote_id"],safe="")+"/fields",payload["fields"])
    else:
        # Excel indices can shift. Immediately recheck the key at that index.
        target=base+"/rows/"+str(remote_row["index"])
        check=call("GET",target,None)
        if not isinstance(check,dict) or not isinstance(check.get("values"),list) or not check["values"]:
            raise ValueError("Excel row moved; retry sync")
        if check["values"][0][columns.index(m["key_column"])]!=key:
            raise ValueError("Excel row moved; retry sync")
        call("PATCH",target,payload)
    return remote_row["remote_id"]

def sync_mirror(c,wid,mid,token=None,transport=None):
    m=c.execute("SELECT * FROM m365_mirrors WHERE workspace_id=? AND id=? AND enabled=1",(wid,mid)).fetchone()
    if not m:raise ValueError("Mirror not found or disabled")
    lock_owner=uuid.uuid4().hex
    c.execute("INSERT OR IGNORE INTO m365_mirror_locks(mirror_id,owner,expires_at) VALUES(?,?,?)",
              (mid,"",0))
    acquired=c.execute("""UPDATE m365_mirror_locks SET owner=?,expires_at=?
       WHERE mirror_id=? AND expires_at<?""",(lock_owner,int(time.time())+1800,mid,int(time.time()))).rowcount
    if not acquired:raise ValueError("This collection is already synchronizing")
    c.commit()
    stats={"status":"done","imported":0,"exported":0,"conflicts":0,"error":""}
    def call(method,path,payload):
        return m365_connector.graph_call(method,path,payload,token,transport)
    try:
        remote,columns=_read_remote(m,call)
        base=_base(m)
        mapping=json.loads(m["column_map_json"])
        local={row["id"]:json.loads(row["values_json"]) for row in c.execute(
            "SELECT id,values_json FROM data_records WHERE workspace_id=? AND collection_id=?",
            (wid,m["collection_id"]))}
        linked={row["remote_key"]:dict(row) for row in c.execute(
            "SELECT * FROM m365_mirror_links WHERE mirror_id=?",(mid,))}
        # For remote records: import or compare baseline hashes.
        for key,row in remote.items():
            remote_values=_remote_values(row["fields"],mapping)
            rh=_hash(remote_values)
            link=linked.get(key)
            if not link:
                identifier=_apply_remote(c,m,None,remote_values)
                local[identifier]=remote_values
                _mark_link(c,mid,identifier,key,rh,rh,row["remote_id"])
                stats["imported"]+=1
                continue
            identifier=link["record_id"]
            if identifier not in local:
                raise ValueError("A linked local record is missing; manual recovery required")
            local_values=_local_values(local[identifier],mapping)
            lh=_hash(local_values)
            baseline_local=link["local_hash"]
            baseline_remote=link["remote_hash"]
            if baseline_local is None or baseline_remote is None:
                if lh!=rh:
                    _record_conflict(c,mid,identifier,key,lh,rh)
                    stats["conflicts"]+=1
                    continue
            else:
                remote_changed=(rh!=baseline_remote)
                local_changed=(lh!=baseline_local)
                if remote_changed and local_changed and lh!=rh:
                    _record_conflict(c,mid,identifier,key,lh,rh)
                    stats["conflicts"]+=1
                    continue
                if remote_changed and not local_changed:
                    _apply_remote(c,m,identifier,remote_values)
                    local[identifier].update(remote_values)
                    stats["imported"]+=1
                elif local_changed and not remote_changed:
                    _write(c,m,call,base,key,local_values,row,columns)
                    rh=lh
                    stats["exported"]+=1
            _mark_link(c,mid,identifier,key,lh if rh==lh else rh,rh,row["remote_id"])
        # Missing remote records never trigger deletion of local data.
        # If the link was provisional (a network write may have timed out),
        # retry with the *same persisted key* to avoid duplicate remote rows.
        for key,link in linked.items():
            if key in remote:continue
            identifier=link["record_id"]
            if identifier not in local:
                raise ValueError("Linked local record missing; manual recovery required")
            local_values=_local_values(local[identifier],mapping)
            if link["local_hash"] is None and link["remote_hash"] is None:
                remote_id=_write(c,m,call,base,key,local_values,None,columns)
                digest=_hash(local_values)
                _mark_link(c,mid,identifier,key,digest,digest,remote_id)
                stats["exported"]+=1
            else:
                _record_conflict(c,mid,identifier,key,_hash(local_values),"remote_missing")
                stats["conflicts"]+=1
        # Local records with no link are published with a persisted idempotency key.
        linked_ids={item["record_id"] for item in linked.values()}
        for identifier,values in local.items():
            if identifier in linked_ids:continue
            # The rows imported earlier already got a link.
            if c.execute("SELECT 1 FROM m365_mirror_links WHERE mirror_id=? AND record_id=?",
                         (mid,identifier)).fetchone():continue
            key="t_"+uuid.uuid4().hex
            c.execute("""INSERT INTO m365_mirror_links(mirror_id,record_id,remote_key)
                VALUES(?,?,?)""",(mid,identifier,key))
            c.commit()  # Persist the remote idempotency key before initiating a network write.
            local_values=_local_values(values,mapping)
            remote_id=_write(c,m,call,base,key,local_values,None,columns)
            digest=_hash(local_values)
            _mark_link(c,mid,identifier,key,digest,digest,remote_id)
            stats["exported"]+=1
        # Reconcile provisional links after network uncertainty, without creating duplicates.
        stats["status"]="conflicts" if stats["conflicts"] else "done"
    except (ValueError,KeyError,TypeError,IndexError) as exc:
        stats.update(status="failed",error=str(exc)[:250])
    except Exception as exc:
        # Never log bearer credentials or raw data from unexpected network/transport failures.
        stats.update(status="failed",error="Remote service failed ("+type(exc).__name__+")")
    c.execute("""INSERT INTO m365_mirror_runs(mirror_id,workspace_id,status,imported,exported,conflicts,error)
        VALUES(?,?,?,?,?,?,?)""",(mid,wid,stats["status"],stats["imported"],stats["exported"],
                                 stats["conflicts"],stats["error"]))
    c.execute("DELETE FROM m365_mirror_locks WHERE mirror_id=? AND owner=?",(mid,lock_owner))
    c.commit()
    return stats
