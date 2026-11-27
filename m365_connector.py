"""Microsoft Graph SharePoint Lists / SharePoint Excel table export adapter.

Supports server-side OAuth renewal (see m365_auth.py) and legacy manual bearer tokens.
No secrets stored in SQLite. Each connection has a form, direction and column map.
The local outbox survives a server restart; no remote call occurs during submission.
"""
import json
import os
import re
import urllib.request
import urllib.error
import m365_auth
from urllib.parse import quote

SCHEMA = """
CREATE TABLE IF NOT EXISTS m365_connections (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 form_id INTEGER NOT NULL REFERENCES forms(id),
 kind TEXT NOT NULL CHECK(kind IN ('list','excel')),
 site_id TEXT NOT NULL DEFAULT '',
 list_id TEXT NOT NULL DEFAULT '',
 drive_id TEXT NOT NULL DEFAULT '',
 item_id TEXT NOT NULL DEFAULT '',
 table_name TEXT NOT NULL DEFAULT '',
 column_map_json TEXT NOT NULL,
 enabled INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_m365_form ON m365_connections(workspace_id,form_id,enabled);
CREATE TABLE IF NOT EXISTS m365_outbox (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 connection_id INTEGER NOT NULL REFERENCES m365_connections(id),
 submission_id INTEGER NOT NULL REFERENCES form_submissions(id),
 status TEXT NOT NULL DEFAULT 'pending'
   CHECK(status IN ('pending','done','failed')),
 attempts INTEGER NOT NULL DEFAULT 0,
 error TEXT NOT NULL DEFAULT '',
 remote_id TEXT,
 remote_url TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(connection_id,submission_id)
);
CREATE INDEX IF NOT EXISTS idx_m365_outbox ON m365_outbox(workspace_id,status,id);
"""

def schema(c): c.executescript(SCHEMA)

def validate(raw):
    if not isinstance(raw,dict):raise ValueError("Invalid connection")
    kind=raw.get("kind")
    if kind not in ("list","excel"):raise ValueError("Choose SharePoint List or Excel table")
    fields={}
    for key in ("site_id","list_id","drive_id","item_id","table_name"):
        value=raw.get(key,"")
        if not isinstance(value,str) or len(value)>220 or (value and not re.fullmatch(r"[A-Za-z0-9_.!{}:-]+",value)):
            raise ValueError("Invalid SharePoint identifier: "+key)
        fields[key]=value
    if kind=="list" and not all(fields[k] for k in ("site_id","list_id")):
        raise ValueError("SharePoint List requires site and list IDs")
    if kind=="excel" and not all(fields[k] for k in ("drive_id","item_id","table_name")):
        raise ValueError("Excel requires drive, workbook item and table identifiers")
    mapping=raw.get("column_map")
    if not isinstance(mapping,list) or not 1<=len(mapping)<=40:
        raise ValueError("Provide 1–40 column mappings")
    parsed=[]
    targets=set()
    for item in mapping:
        if not isinstance(item,dict):raise ValueError("Invalid column mapping")
        source=item.get("source")
        target=item.get("target")
        if not isinstance(source,str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}",source):
            raise ValueError("Invalid response field key")
        if not isinstance(target,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}",target) or target in targets:
            raise ValueError("Invalid or duplicate SharePoint column name")
        parsed.append({"source":source,"target":target})
        targets.add(target)
    return kind,fields,parsed

def connections(c,wid):
    return [{**dict(r),"column_map":json.loads(r["column_map_json"])} for r in c.execute(
        "SELECT * FROM m365_connections WHERE workspace_id=? ORDER BY id DESC",(wid,))]

def add_connection(c,wid,form_id,raw):
    if not c.execute("SELECT 1 FROM forms WHERE id=? AND workspace_id=?",(form_id,wid)).fetchone():
        raise ValueError("Form not found")
    kind,fields,mapping=validate(raw)
    cur=c.execute("""INSERT INTO m365_connections(workspace_id,form_id,kind,site_id,list_id,
        drive_id,item_id,table_name,column_map_json) VALUES(?,?,?,?,?,?,?,?,?)""",
        (wid,form_id,kind,fields["site_id"],fields["list_id"],fields["drive_id"],
         fields["item_id"],fields["table_name"],json.dumps(mapping)))
    return cur.lastrowid

def queue_submission(c,wid,form_id,submission_id):
    for connection in c.execute("""SELECT id FROM m365_connections WHERE workspace_id=?
       AND form_id=? AND enabled=1""",(wid,form_id)):
        c.execute("""INSERT OR IGNORE INTO m365_outbox(workspace_id,connection_id,submission_id)
             VALUES(?,?,?)""",(wid,connection["id"],submission_id))

def outbox(c,wid):
    return [dict(r) for r in c.execute("""SELECT o.*,con.kind,con.form_id
       FROM m365_outbox o JOIN m365_connections con ON con.id=o.connection_id
       WHERE o.workspace_id=? ORDER BY o.id DESC LIMIT 200""",(wid,))]

def graph_call(method,path,payload=None,token=None,transport=None):
    if not path.startswith("/") or "//" in path:raise ValueError("Invalid Graph path")
    # Token resolution is server-only; explicit tokens are allowed for isolated tests.
    token = token if token is not None else m365_auth.get_access_token(path)
    if not token:raise ValueError("Microsoft Graph credentials are not configured")
    if transport:
        return transport(method,path,payload,token)
    request=urllib.request.Request("https://graph.microsoft.com/v1.0"+path,
        data=json.dumps(payload).encode() if payload is not None else None,
        method=method,headers={"Authorization":"Bearer "+token,"Accept":"application/json",
               "Content-Type":"application/json"})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            # An Authorization header must never follow a redirect.
            return None
    opener=urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request,timeout=20) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        # Never include request authorization headers or submission values in logs.
        raise ValueError("Microsoft Graph HTTP "+str(error.code)) from error
    except (urllib.error.URLError,TimeoutError) as error:
        raise ValueError("Microsoft Graph connection failed: "+type(error).__name__) from error

def _safe_spreadsheet_value(value):
    if value is None:return ""
    if isinstance(value,(dict,list)):value=json.dumps(value,ensure_ascii=False)
    if not isinstance(value,(str,int,float,bool)):value=str(value)
    if isinstance(value,str) and value.startswith(("=","+","-","@","\t","\r","\n")):
        return "'"+value
    return value

def sync_one(c,wid,outbox_id,token=None,transport=None):
    row=c.execute("""SELECT o.*,con.kind,con.site_id,con.list_id,con.drive_id,con.item_id,
        con.table_name,con.column_map_json,s.answers_json
        FROM m365_outbox o JOIN m365_connections con ON con.id=o.connection_id
        JOIN form_submissions s ON s.id=o.submission_id AND s.workspace_id=o.workspace_id
        WHERE o.id=? AND o.workspace_id=?""",(outbox_id,wid)).fetchone()
    if row is None:raise ValueError("Outbox item not found")
    if row["status"]=="done":return {"status":"done","already_synced":True}
    answers=json.loads(row["answers_json"])
    fields={m["target"]:_safe_spreadsheet_value(answers.get(m["source"])) for m in
            json.loads(row["column_map_json"])}
    try:
        if row["kind"]=="list":
            path="/sites/"+quote(row["site_id"],safe="")+"/lists/"+quote(row["list_id"],safe="")+"/items"
            result=graph_call("POST",path,{"fields":fields},token,transport)
        else:
            path="/drives/"+quote(row["drive_id"],safe="")+"/items/"+quote(row["item_id"],safe="")+"/workbook/tables/"+quote(row["table_name"],safe="")+"/rows/add"
            result=graph_call("POST",path,{"values":[list(fields.values())]},token,transport)
        remote_id=str(result.get("id",""))
        remote_url=result.get("webUrl")
        if remote_url and (not isinstance(remote_url,str) or
                           not re.fullmatch(r"https://[A-Za-z0-9.-]+\\.sharepoint\\.com/[^\\s]*",remote_url)):
            remote_url=None
        c.execute("""UPDATE m365_outbox SET status='done',attempts=attempts+1,error='',
            remote_id=?,remote_url=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
            (remote_id,remote_url,outbox_id))
        return {"status":"done","remote_id":remote_id,"remote_url":remote_url}
    except ValueError as exc:
        c.execute("""UPDATE m365_outbox SET status='failed',attempts=attempts+1,
           error=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",(str(exc)[:200],outbox_id))
        return {"status":"failed","error":str(exc)}

def sync_workspace(c,wid,token=None,transport=None,max_items=10):
    items=c.execute("""SELECT id FROM m365_outbox WHERE workspace_id=? AND status IN ('pending','failed')
       AND attempts<5 ORDER BY id LIMIT ?""",(wid,max(1,min(max_items,50)))).fetchall()
    return [{"outbox_id":item["id"],**sync_one(c,wid,item["id"],token,transport)} for item in items]
