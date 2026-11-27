"""TaskAFDY outbound webhook outbox and allowlisted, read-only data-source imports.

Only HTTPS to server-allowlisted public DNS hosts is permitted. No arbitrary SQL,
remote redirects, Javascript execution, or raw credentials in admin configuration.
"""
import csv
import hashlib
import hmac
import http.client
import ipaddress
import io
import json
import os
import re
import secrets
import socket
import sqlite3
import ssl
import time
import uuid
from html.parser import HTMLParser
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

import data_setup

MAX_RESPONSE = 512 * 1024
MAX_ROWS = 100
IDENT = re.compile(r"[a-z][a-z0-9_]{0,39}\Z")
SCHEMA = """
CREATE TABLE IF NOT EXISTS outgoing_hooks(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 name TEXT NOT NULL, target_url TEXT NOT NULL,
 secret TEXT NOT NULL, fields_json TEXT NOT NULL DEFAULT '[]',
 enabled INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS outgoing_deliveries(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 hook_id INTEGER NOT NULL REFERENCES outgoing_hooks(id),
 event_key TEXT NOT NULL,
 payload_json TEXT NOT NULL,
 destination_url TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending'
 CHECK(status IN ('pending','running','retry','done','dead')),
 attempts INTEGER NOT NULL DEFAULT 0, due_at INTEGER NOT NULL,
 lease_token TEXT, lease_until INTEGER, last_error TEXT NOT NULL DEFAULT '',
 response_status INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 finished_at TEXT, UNIQUE(hook_id,event_key)
);
CREATE INDEX IF NOT EXISTS idx_outgoing_due ON outgoing_deliveries(status,due_at,lease_until);
CREATE TABLE IF NOT EXISTS integration_sources(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 name TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('json','html','sqlite')),
 url TEXT NOT NULL DEFAULT '', filename TEXT NOT NULL DEFAULT '',
 table_name TEXT NOT NULL DEFAULT '', json_path TEXT NOT NULL DEFAULT '',
 token_env TEXT NOT NULL DEFAULT '',
 collection_id INTEGER NOT NULL REFERENCES data_collections(id) ON DELETE RESTRICT,
 mapping_json TEXT NOT NULL,
 source_key TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1,
 interval_minutes INTEGER NOT NULL DEFAULT 0,
 next_run_at INTEGER NOT NULL DEFAULT 0,
 last_error TEXT NOT NULL DEFAULT '',
 last_run_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_sources_due ON integration_sources(enabled,interval_minutes,next_run_at);
CREATE TABLE IF NOT EXISTS integration_row_links(
 source_id INTEGER NOT NULL REFERENCES integration_sources(id),
 external_key TEXT NOT NULL,
 record_id INTEGER NOT NULL REFERENCES data_records(id) ON DELETE RESTRICT,
 raw_json TEXT NOT NULL,
 PRIMARY KEY(source_id,external_key)
);
CREATE TABLE IF NOT EXISTS integration_runs(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 source_id INTEGER NOT NULL REFERENCES integration_sources(id),
 status TEXT NOT NULL, imported INTEGER NOT NULL DEFAULT 0,
 error TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

def schema(c):
    c.executescript(SCHEMA)

def _str(raw,name,maximum=150):
    if not isinstance(raw,str) or not 1<=len(raw.strip())<=maximum:
        raise ValueError(f"{name} must have 1-{maximum} characters")
    return raw.strip()

def _allowed_host(url):
    if not isinstance(url,str) or len(url)>1000:
        raise ValueError("Enter an HTTPS URL (up to 1000 characters)")
    try:
        parsed=urlsplit(url)
        port=parsed.port
    except ValueError:
        raise ValueError("Invalid HTTPS URL")
    if (parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password
        or parsed.fragment or (port not in (None,443))):
        raise ValueError("HTTPS URLs without credentials, fragments, or custom ports are required")
    host=parsed.hostname.lower()
    allow={h.strip().lower() for h in os.getenv("TASKAFDY_INTEGRATION_ALLOWED_HOSTS","").split(",") if h.strip()}
    if host not in allow:
        raise ValueError("Host is not on the server integration allowlist")
    try:
        ipaddress.ip_address(host)
        raise ValueError("Host must be a DNS name, not an IP literal")
    except ValueError as exc:
        if str(exc)=="Host must be a DNS name, not an IP literal":raise
    return parsed

def _ip_for(host):
    # Resolve just before connecting and connect to the checked numeric address.
    # This closes the common DNS-rebinding gap between validation and connection.
    try:
        infos=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    except OSError:
        raise ValueError("Destination DNS lookup failed")
    if not infos:
        raise ValueError("Destination DNS lookup returned no addresses")
    addresses={info[4][0] for info in infos}
    if not all(ipaddress.ip_address(ip).is_global for ip in addresses):
        raise ValueError("Destination resolves to a private or non-public IP")
    return sorted(addresses)[0]

def request_https(method,url,body=None,headers=None):
    parsed=_allowed_host(url)
    host=parsed.hostname
    pinned_ip=_ip_for(host)
    path=parsed.path or "/"
    if parsed.query:path+="?"+parsed.query
    class PinnedHTTPS(http.client.HTTPSConnection):
        def connect(self):
            raw=socket.create_connection((pinned_ip,443),timeout=8)
            self.sock=self._context.wrap_socket(raw,server_hostname=host)
    conn=PinnedHTTPS(host,443,timeout=8,context=ssl.create_default_context())
    try:
        reqheaders={"User-Agent":"TaskAFDY-Integration/1.0","Accept-Encoding":"identity"}
        reqheaders.update(headers or {})
        conn.request(method,path,body=body,headers=reqheaders)
        r=conn.getresponse()
        if 300 <= r.status < 400:raise ValueError("External redirects are disabled")
        data=r.read(MAX_RESPONSE+1)
        if len(data)>MAX_RESPONSE:raise ValueError("External response exceeds 512 KB")
        return r.status, r.getheader("Content-Type",""), data
    finally:
        conn.close()

def _jsonish(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),default=str)

def create_hook(c,wid,raw):
    if not isinstance(raw,dict):raise ValueError("Invalid outgoing hook")
    name=_str(raw.get("name"),"Name",100)
    if c.execute("SELECT COUNT(*) FROM outgoing_hooks WHERE workspace_id=?",(wid,)).fetchone()[0]>=50:
        raise ValueError("Maximum 50 outgoing destinations per workspace")
    target=_str(raw.get("url"),"URL",1000)
    _allowed_host(target)
    fields=raw.get("fields",[])
    allowed={"id","title","name","description","status","priority","invoice_number",
             "currency","work_item_id","form_name","webhook_name","created_at"}
    if not isinstance(fields,list) or len(fields)>15 or any(f not in allowed for f in fields):
        raise ValueError("Select up to 15 supported fields")
    secret=secrets.token_urlsafe(36)
    cur=c.execute("""INSERT INTO outgoing_hooks(workspace_id,name,target_url,secret,fields_json)
          VALUES(?,?,?,?,?)""",(wid,name,target,secret,_jsonish(sorted(set(fields)))))
    return {"id":cur.lastrowid,"secret":secret}

def list_hooks(c,wid):
    return [dict(x) for x in c.execute("""SELECT id,name,target_url,fields_json,enabled,created_at
        FROM outgoing_hooks WHERE workspace_id=? ORDER BY id DESC""",(wid,))]

def change_hook(c,wid,hook_id,raw):
    if not isinstance(raw,dict) or not set(raw).issubset({"enabled","name","url"}) or not raw:
        raise ValueError("Unsupported outgoing hook setting")
    hook=c.execute("SELECT * FROM outgoing_hooks WHERE id=? AND workspace_id=?",(hook_id,wid)).fetchone()
    if not hook:raise LookupError("Outgoing hook not found")
    fields={}
    if "enabled" in raw:
        if type(raw["enabled"]) is not bool:raise ValueError("Enabled must be boolean")
        fields["enabled"]=int(raw["enabled"])
    if "name" in raw:fields["name"]=_str(raw["name"],"Name",100)
    if "url" in raw:
        _allowed_host(raw["url"])
        fields["target_url"]=raw["url"]
    for name,value in fields.items():
        c.execute(f"UPDATE outgoing_hooks SET {name}=? WHERE id=?",(value,hook_id))

def rotate_hook(c,wid,hook_id):
    secret=secrets.token_urlsafe(36)
    changed=c.execute("UPDATE outgoing_hooks SET secret=? WHERE id=? AND workspace_id=?",
                      (secret,hook_id)).rowcount
    if not changed:raise LookupError("Outgoing hook not found")
    return {"id":hook_id,"secret":secret}

def list_deliveries(c,wid,hook_id=None):
    sql="""SELECT d.id,d.hook_id,d.status,d.attempts,d.last_error,d.response_status,d.created_at,d.finished_at
       FROM outgoing_deliveries d WHERE d.workspace_id=?"""
    args=[wid]
    if hook_id is not None:
        if not c.execute("SELECT 1 FROM outgoing_hooks WHERE id=? AND workspace_id=?",(hook_id,wid)).fetchone():
            raise LookupError("Outgoing hook not found")
        sql+=" AND d.hook_id=?";args.append(hook_id)
    return [dict(x) for x in c.execute(sql+" ORDER BY d.id DESC LIMIT 100",args)]

def enqueue_hook(c,wid,hook_id,flow,entity):
    hook=c.execute("""SELECT * FROM outgoing_hooks WHERE id=? AND workspace_id=? AND enabled=1""",
                   (hook_id,wid)).fetchone()
    if not hook:raise ValueError("Outgoing webhook unavailable")
    fields=json.loads(hook["fields_json"])
    values={f:entity[f] for f in fields if f in entity and isinstance(entity[f],(str,int,float,bool,type(None)))}
    # Raw form answers and incoming webhook data are never sent automatically.
    payload={"event":flow["trigger_type"],"workflow_id":flow["id"],
             "entity_id":entity["id"],"data":values}
    key=uuid.uuid4().hex
    cur=c.execute("""INSERT INTO outgoing_deliveries(workspace_id,hook_id,event_key,payload_json,destination_url,due_at)
        VALUES(?,?,?,?,?,?)""",(wid,hook_id,key,_jsonish(payload),hook["target_url"],int(time.time())))
    return cur.lastrowid

def _delivery_result(c,job,token,status,error="",response_status=None):
    if status=="done":
        c.execute("""UPDATE outgoing_deliveries SET status='done',last_error='',response_status=?,
          lease_token=NULL,lease_until=NULL,finished_at=CURRENT_TIMESTAMP WHERE id=? AND lease_token=?""",
          (response_status,job["id"],token))
        return
    retry=(job["attempts"]<5 and status=="retry")
    changed=c.execute("""UPDATE outgoing_deliveries SET status=?,last_error=?,response_status=?,
       due_at=?,lease_token=NULL,lease_until=NULL,
       finished_at=CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE NULL END
       WHERE id=? AND lease_token=? AND status='running'""",
       ("retry" if retry else "dead",error[:180],response_status,
        int(time.time())+min(3600,10*2**min(job["attempts"],7)),
        not retry,job["id"],token)).rowcount
    # Only the lease owner may emit terminal-failure side effects.
    if changed==1 and not retry:
        # Critical failure notification survives disabled/misconfigured outgoing
        # workflows. No endpoint URL, credentials or raw transport error is shown.
        import alerts
        import durable_queue
        admins=alerts.target_members(c,job["workspace_id"],"admins",{},None)
        alerts.create(c,job["workspace_id"],admins,None,"critical",
            "Outgoing webhook delivery failed","A webhook delivery exhausted retries. Review integration diagnostics.",
            "outgoing_deliveries",job["id"])
        durable_queue.enqueue_event(c,job["workspace_id"],"integration_failed",job["id"])

def process_next_outgoing(db_factory):
    """At-least-once delivery: claim commits before HTTPS request, retryable after crash."""
    c=db_factory()
    try:
        c.execute("BEGIN IMMEDIATE")
        now=int(time.time())
        row=c.execute("""SELECT id FROM outgoing_deliveries WHERE
            (status IN ('pending','retry') AND due_at<=?)
             OR (status='running' AND lease_until<?)
            ORDER BY due_at,id LIMIT 1""",(now,now)).fetchone()
        if not row:
            c.commit()
            return False
        token=uuid.uuid4().hex
        c.execute("""UPDATE outgoing_deliveries SET status='running',attempts=attempts+1,
              lease_until=?,lease_token=? WHERE id=?""",(now+60,token,row["id"]))
        job=c.execute("""SELECT d.*,h.secret,h.enabled FROM outgoing_deliveries d
             JOIN outgoing_hooks h ON d.hook_id=h.id WHERE d.id=?""",(row["id"],)).fetchone()
        c.commit()
    finally:
        c.close()
    response_status=None
    error=""
    status="done"
    try:
        if not job["enabled"]:
            raise ValueError("Outgoing webhook disabled")
        payload=job["payload_json"].encode()
        signature=hmac.new(job["secret"].encode(),payload,hashlib.sha256).hexdigest()
        response_status,content_type,_=request_https("POST",job["destination_url"],payload,{
            "Content-Type":"application/json",
            "X-TaskAFDY-Signature":"sha256="+signature,
            "X-TaskAFDY-Delivery":job["event_key"]})
        if not 200<=response_status<300:
            status="retry" if response_status in (408,429) or response_status>=500 else "dead"
            error=f"Destination returned HTTP {response_status}"
    except (OSError,ValueError,TimeoutError,http.client.HTTPException) as exc:
        status="retry" if job["enabled"] else "dead"
        error=f"Delivery failed: {type(exc).__name__}"
    c=db_factory()
    try:
        _delivery_result(c,job,token,status,error,response_status)
        c.commit()
    finally:c.close()
    return True

class _Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[];self.current=None;self.cell=None;self.depth=0;self.captured=False
    def handle_starttag(self,tag,attrs):
        if tag=="table" and not self.captured:
            self.depth=1;self.captured=True
        elif tag=="table" and self.depth:self.depth+=1
        if self.depth==1 and tag=="tr":self.current=[]
        elif self.depth==1 and tag in ("th","td") and self.current is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:
            self.current.append(" ".join("".join(self.cell).split())[:5000]);self.cell=None
        elif tag=="tr" and self.current is not None:
            if self.current:self.rows.append(self.current)
            self.current=None
        elif tag=="table" and self.depth:self.depth-=1

def _fetch_rows(source):
    kind=source["kind"]
    if kind in ("json","html"):
        headers={"Accept":"application/json" if kind=="json" else "text/html"}
        token_env=source["token_env"]
        if token_env:
            secret=os.getenv(token_env)
            if not secret:raise ValueError("Configured external API token is missing")
            headers["Authorization"]="Bearer "+secret
        status,ctype,body=request_https("GET",source["url"],headers=headers)
        if status!=200:raise ValueError(f"Source returned HTTP {status}")
        if kind=="json":
            if "json" not in ctype.lower():raise ValueError("Source did not return JSON")
            content=json.loads(body.decode("utf-8"))
            path=source["json_path"]
            for key in path.split(".") if path else []:
                if not isinstance(content,dict) or key not in content:
                    raise ValueError("JSON path was not found")
                content=content[key]
            if not isinstance(content,list):raise ValueError("JSON path must resolve to a list")
            rows=content
        else:
            if "html" not in ctype.lower():raise ValueError("Source did not return HTML")
            parser=_Table()
            parser.feed(body.decode("utf-8",errors="replace"))
            table=parser.rows
            if len(table)<2:raise ValueError("HTML page has no usable table")
            header=table[0]
            if len(set(header))!=len(header) or not all(header):
                raise ValueError("HTML table headers must be unique and nonempty")
            rows=[dict(zip(header,row)) for row in table[1:] if len(row)==len(header)]
    elif kind=="sqlite":
        root=os.getenv("TASKAFDY_EXTERNAL_DB_DIR")
        if not root:raise ValueError("Read-only external SQLite directory is not configured")
        filename=source["filename"]
        path=Path(root).resolve()/filename
        if path.parent != Path(root).resolve() or not path.is_file() or path.is_symlink():
            raise ValueError("External SQLite file not available")
        table=source["table_name"]
        with closing(sqlite3.connect(f"file:{path}?mode=ro",uri=True,timeout=3)) as c:
            c.row_factory=sqlite3.Row
            c.execute("PRAGMA query_only=ON")
            result=c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone()
            if not result:raise ValueError("External table not found")
            rows=[dict(row) for row in c.execute(f'SELECT * FROM "{table}" LIMIT ?', (MAX_ROWS+1,))]
    else:raise ValueError("Unsupported source type")
    if len(rows)>MAX_ROWS:raise ValueError("Source returned too many rows (maximum 100)")
    if not all(isinstance(row,dict) for row in rows):raise ValueError("Source rows must be objects")
    return rows

def _source_fields(c,wid,collection_id):
    collection=data_setup.get_collection(c,wid,collection_id)
    return json.loads(collection["fields_json"])

def validate_source(c,wid,raw):
    if not isinstance(raw,dict):raise ValueError("Invalid source configuration")
    name=_str(raw.get("name"),"Name",100)
    kind=raw.get("kind")
    if kind not in ("json","html","sqlite"):raise ValueError("Choose JSON API, HTML table, or SQLite")
    collection_id=raw.get("collection_id")
    if type(collection_id) is not int:raise ValueError("Choose a destination collection")
    fields=_source_fields(c,wid,collection_id)
    mapping=raw.get("mapping")
    if not isinstance(mapping,dict) or not 1<=len(mapping)<=40:
        raise ValueError("Map at least one destination field")
    available={f["key"] for f in fields}
    if not set(mapping).issubset(available) or any(
        not isinstance(value,str) or len(value)>120 or not value for value in mapping.values()):
        raise ValueError("Mapping must use existing destination fields and source keys")
    if any(f["required"] and f["key"] not in mapping for f in fields):
        raise ValueError("All required destination fields must be mapped")
    source_key=_str(raw.get("source_key"),"Unique source key",120)
    interval=raw.get("interval_minutes",0)
    if type(interval) is not int or interval not in (0,) and not 5<=interval<=10080:
        raise ValueError("Interval must be 0 (manual) or 5–10080 minutes")
    url=raw.get("url","")
    filename=raw.get("filename","")
    table_name=raw.get("table_name","")
    path=raw.get("json_path","")
    token_env=raw.get("token_env","")
    if kind in ("json","html"):
        _allowed_host(url)
        if not isinstance(token_env,str) or (token_env and not re.fullmatch(r"TASKAFDY_CONNECTOR_TOKEN_[A-Z0-9_]{1,50}",token_env)):
            raise ValueError("Token variable must be TASKAFDY_CONNECTOR_TOKEN_<NAME>")
        if kind=="json" and (not isinstance(path,str) or
            (path and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){0,5}",path))):
            raise ValueError("JSON list path must be dot-separated object keys")
    else:
        if not isinstance(filename,str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,100}\.sqlite3?",filename) or ".." in filename:
            raise ValueError("Choose an allowed .sqlite or .sqlite3 filename")
        if not isinstance(table_name,str) or not IDENT.fullmatch(table_name):
            raise ValueError("Table name must be lowercase letters, digits, underscores")
        if not os.getenv("TASKAFDY_EXTERNAL_DB_DIR"):
            raise ValueError("Configure TASKAFDY_EXTERNAL_DB_DIR on the server")
    return {"name":name,"kind":kind,"collection_id":collection_id,"mapping":mapping,
        "source_key":source_key,"interval_minutes":interval,"url":url if kind!="sqlite" else "",
        "filename":filename if kind=="sqlite" else "",
        "table_name":table_name if kind=="sqlite" else "",
        "json_path":path if kind=="json" else "",
        "token_env":token_env if kind in ("json","html") else ""}

def add_source(c,wid,raw):
    if c.execute("SELECT COUNT(*) FROM integration_sources WHERE workspace_id=?",(wid,)).fetchone()[0]>=50:
        raise ValueError("Maximum 50 data sources per workspace")
    d=validate_source(c,wid,raw)
    cur=c.execute("""INSERT INTO integration_sources
       (workspace_id,name,kind,url,filename,table_name,json_path,token_env,
         collection_id,mapping_json,source_key,interval_minutes,next_run_at)
       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",(wid,d["name"],d["kind"],d["url"],d["filename"],
         d["table_name"],d["json_path"],d["token_env"],d["collection_id"],_jsonish(d["mapping"]),
         d["source_key"],d["interval_minutes"],int(time.time()) if d["interval_minutes"] else 0))
    return cur.lastrowid

def list_sources(c,wid):
    return [dict(x) for x in c.execute("""SELECT id,name,kind,url,filename,table_name,json_path,
        token_env,collection_id,mapping_json,source_key,enabled,interval_minutes,next_run_at,
        last_error,last_run_at FROM integration_sources WHERE workspace_id=? ORDER BY id DESC""",(wid,))]

def set_source(c,wid,identifier,enabled):
    if type(enabled) is not bool:raise ValueError("Enabled must be boolean")
    if not c.execute("UPDATE integration_sources SET enabled=? WHERE id=? AND workspace_id=?",
                     (int(enabled),identifier,wid)).rowcount:raise LookupError("Source not found")

def _to_value(value,field):
    if value is None or value=="":return None
    kind=field["type"]
    if kind=="boolean":
        if isinstance(value,bool):return value
        if isinstance(value,(int,str)) and str(value).lower() in ("true","1","yes"):return True
        if isinstance(value,(int,str)) and str(value).lower() in ("false","0","no"):return False
        raise ValueError(field["key"]+" must be boolean")
    if kind=="number":
        if type(value) in (int,float):return value
        try:return float(value)
        except (ValueError,TypeError):raise ValueError(field["key"]+" must be a number")
    if isinstance(value,(dict,list)):raise ValueError(field["key"]+" requires a scalar")
    return str(value)[:5000]

def run_source(c,wid,identifier):
    source=c.execute("SELECT * FROM integration_sources WHERE id=? AND workspace_id=?",(identifier,wid)).fetchone()
    if not source:raise LookupError("Source not found")
    if not source["enabled"]:raise ValueError("Source disabled")
    # No network calls inside a transaction. Caller must commit before invocation.
    mapping=json.loads(source["mapping_json"])
    try:
        rows=_fetch_rows(source)
        fields=_source_fields(c,wid,source["collection_id"])
        keys=set()
        prepared=[]
        for row in rows:
            key=row.get(source["source_key"])
            if key is None or not isinstance(key,(str,int,float)) or not 1<=len(str(key))<=150:
                raise ValueError("Source row has a missing/invalid unique key")
            key=str(key)
            if key in keys:raise ValueError("Duplicate source row key")
            keys.add(key)
            mapped={dest:_to_value(row.get(field),next(x for x in fields if x["key"]==dest))
                    for dest,field in mapping.items()}
            values=data_setup.validate_values(mapped,fields)
            prepared.append((key,values,row))
        # Atomic import; error on any row leaves all existing records unmodified.
        c.execute("SAVEPOINT source_import")
        try:
            for key,values,raw in prepared:
                linked=c.execute("""SELECT record_id FROM integration_row_links
                      WHERE source_id=? AND external_key=?""",(identifier,key)).fetchone()
                if linked:
                    c.execute("UPDATE data_records SET values_json=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=? AND collection_id=?",
                              (_jsonish(values),linked["record_id"],wid,source["collection_id"]))
                else:
                    record=c.execute("""INSERT INTO data_records(workspace_id,collection_id,values_json)
                          VALUES(?,?,?)""",(wid,source["collection_id"],_jsonish(values))).lastrowid
                    c.execute("""INSERT INTO integration_row_links(source_id,external_key,record_id,raw_json)
                        VALUES(?,?,?,?)""",(identifier,key,record,_jsonish(values)))
                c.execute("""UPDATE integration_row_links SET raw_json=?
                    WHERE source_id=? AND external_key=?""",(_jsonish(values),identifier,key))
            c.execute("RELEASE SAVEPOINT source_import")
        except Exception:
            c.execute("ROLLBACK TO SAVEPOINT source_import")
            c.execute("RELEASE SAVEPOINT source_import")
            raise
        c.execute("""UPDATE integration_sources SET last_run_at=CURRENT_TIMESTAMP,
           last_error='',next_run_at=? WHERE id=?""",
           (int(time.time())+source["interval_minutes"]*60 if source["interval_minutes"] else 0,identifier))
        c.execute("""INSERT INTO integration_runs(workspace_id,source_id,status,imported)
            VALUES(?,?,'success',?)""",(wid,identifier,len(prepared)))
        return {"imported":len(prepared),"status":"success"}
    except Exception as exc:
        error=(str(exc) if isinstance(exc,(ValueError,KeyError,sqlite3.Error)) else type(exc).__name__)[:180]
        c.execute("""UPDATE integration_sources SET last_run_at=CURRENT_TIMESTAMP,
            last_error=?,next_run_at=? WHERE id=?""",(error,
            int(time.time())+max(300,source["interval_minutes"]*60),identifier))
        c.execute("""INSERT INTO integration_runs(workspace_id,source_id,status,error)
           VALUES(?,?,'failed',?)""",(wid,identifier,error))
        import alerts
        admins=alerts.target_members(c,wid,"admins",{},None)
        alerts.create(c,wid,admins,None,"critical","Integration import failed",
            "A configured data-source import failed. Review integration diagnostics.",
            "integration_sources",identifier)
        return {"imported":0,"status":"failed","error":error}

def list_source_runs(c,wid,source_id=None):
    sql="SELECT * FROM integration_runs WHERE workspace_id=?"
    args=[wid]
    if source_id is not None:sql+=" AND source_id=?";args.append(source_id)
    return [dict(x) for x in c.execute(sql+" ORDER BY id DESC LIMIT 100",args)]

def lookup(c,wid,source_id,external_key):
    source=c.execute("SELECT * FROM integration_sources WHERE id=? AND workspace_id=?",(source_id,wid)).fetchone()
    if not source:raise LookupError("Source not found")
    if not isinstance(external_key,str) or len(external_key)>150:raise ValueError("Invalid lookup key")
    row=c.execute("""SELECT r.values_json,l.raw_json FROM integration_row_links l
           JOIN data_records r ON l.record_id=r.id
           WHERE l.source_id=? AND l.external_key=? AND r.workspace_id=? AND r.collection_id=?""",
           (source_id,external_key,wid,source["collection_id"])).fetchone()
    if not row:raise LookupError("Record not found in synchronized source")
    return {"values":json.loads(row["values_json"]),"source_id":source_id,"collection_id":source["collection_id"]}
