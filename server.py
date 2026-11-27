#!/usr/bin/env python3
"""TaskAFDY: local-first task, scheduling and invoicing server. Python stdlib only."""
import argparse
import base64
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import smtplib
import ssl
import sqlite3
import threading
import audit_integrity
import workflow_engine as automation
import alerts
import excel_export
import data_setup
import durable_queue
import incoming_webhooks
import external_integrations
import m365_auth
import m365_connector
import m365_mirrors
import m365_form_mirrors
import ops_health
import forms_engine as forms
import form_lifecycle
import process_foundation as processes
import process_execution as execution
import process_forms
import form_connections as connections
import time
from datetime import datetime, timezone
from contextlib import closing
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from email.message import EmailMessage
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("TASKAFDY_DB", str(BASE / "data" / "taskafdy.sqlite3")))
STATIC = BASE / "static"
SESSION_SECONDS = 7 * 24 * 60 * 60
ALLOWED_CURRENCIES = ("EUR", "USD", "GBP", "CAD", "AUD", "INR")
VALID_STATUSES = ("backlog", "todo", "progress", "done")
PRIORITIES = ("low", "medium", "high", "urgent")
EVENT_LIMIT = 1000
FAILED_LOGINS = {}
FAILED_LOGIN_LOCK = threading.Lock()
# Only explicitly configured LAN hostnames are accepted when browser requests arrive.
ALLOWED_HOSTS = tuple(x.strip().lower() for x in
    os.getenv("TASKAFDY_ALLOWED_HOSTS","localhost,127.0.0.1,::1").split(",") if x.strip())


SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sessions(
 token_hash TEXT PRIMARY KEY, csrf TEXT NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS workspaces(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, invoice_seq INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS members(
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(role IN ('owner','admin','member','viewer')),
 PRIMARY KEY(workspace_id,user_id));
CREATE TABLE IF NOT EXISTS projects(
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', color TEXT NOT NULL DEFAULT '#7065dc',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS tasks(
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL, title TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'todo',
 priority TEXT NOT NULL DEFAULT 'medium', due_date TEXT, assigned_to INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 title TEXT NOT NULL, start_at TEXT NOT NULL, end_at TEXT NOT NULL,
 notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS clients(
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 name TEXT NOT NULL, email TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS invoices(
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
 invoice_number TEXT NOT NULL, issued_on TEXT NOT NULL, due_on TEXT NOT NULL,
 currency TEXT NOT NULL DEFAULT 'EUR', notes TEXT NOT NULL DEFAULT '',
 items_json TEXT NOT NULL, total_cents INTEGER NOT NULL,
 status TEXT NOT NULL DEFAULT 'unpaid', sent_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(workspace_id,invoice_number));
CREATE TABLE IF NOT EXISTS checklist_items(
 id INTEGER PRIMARY KEY,
 task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
 label TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS task_comments(
 id INTEGER PRIMARY KEY,
 task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS activity(
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 action TEXT NOT NULL, target_type TEXT NOT NULL,
 target_id INTEGER NOT NULL, target_title TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_checklist_task ON checklist_items(task_id);
CREATE INDEX IF NOT EXISTS idx_comments_task ON task_comments(task_id);
CREATE INDEX IF NOT EXISTS idx_activity_ws ON activity(workspace_id,id DESC);
CREATE INDEX IF NOT EXISTS idx_tasks_ws ON tasks(workspace_id);
CREATE INDEX IF NOT EXISTS idx_events_ws ON events(workspace_id);
CREATE INDEX IF NOT EXISTS idx_invoices_ws ON invoices(workspace_id);
"""

class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message

def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB_PATH), timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA busy_timeout=15000")
    return c

def init_db():
    with closing(db()) as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        c.executescript(automation.SCHEMA)
        c.executescript(alerts.SCHEMA)
        c.executescript(forms.SCHEMA)
        if "autofill_json" not in {r[1] for r in c.execute("PRAGMA table_info(forms)")}:
            c.execute("ALTER TABLE forms ADD COLUMN autofill_json TEXT NOT NULL DEFAULT '{}'")
        if "steps_json" not in {r[1] for r in c.execute("PRAGMA table_info(forms)")}:
            c.execute("ALTER TABLE forms ADD COLUMN steps_json TEXT NOT NULL DEFAULT '[]'")
        form_lifecycle.init(c)
        processes.schema(c)
        execution.schema(c)
        process_forms.schema(c)
        c.executescript(connections.SCHEMA)
        data_setup.schema(c)
        durable_queue.schema(c)
        incoming_webhooks.schema(c)
        external_integrations.schema(c)
        m365_connector.schema(c)
        m365_mirrors.schema(c)
        m365_form_mirrors.schema(c)
        audit_integrity.schema(c)
        # Upgrade older local installations without dropping workflow records.
        cols={row[1] for row in c.execute("PRAGMA table_info(workflows)")}
        if "custom_controls_json" not in cols:
            c.execute("ALTER TABLE workflows ADD COLUMN custom_controls_json TEXT NOT NULL DEFAULT '[]'")
        if "child_only" not in cols:
            c.execute("ALTER TABLE workflows ADD COLUMN child_only INTEGER NOT NULL DEFAULT 0")
        if "archived_at" not in cols:
            c.execute("ALTER TABLE workflows ADD COLUMN archived_at TEXT")
        if "workflow_version" not in {row[1] for row in c.execute("PRAGMA table_info(workflow_runs)")}:
            c.execute("ALTER TABLE workflow_runs ADD COLUMN workflow_version INTEGER")

        for row in c.execute("""SELECT w.id,w.workspace_id,w.created_by FROM workflows w
           WHERE NOT EXISTS (SELECT 1 FROM workflow_versions v WHERE v.workflow_id=w.id)""").fetchall():
            automation.snapshot(c,row["workspace_id"],row["id"],row["created_by"])



def dispatch_event(c,wid,trigger,entity_id,actor_id=None):
    """Commit originating event + queued workflow jobs atomically, then drain.

    The scheduler can recover jobs after an interruption between these stages.
    """
    jobs=durable_queue.enqueue_event(c,wid,trigger,entity_id,actor_id)
    return durable_queue.run_event_jobs(c,jobs)


def password_hash(password):
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 260000)
    return "pbkdf2_sha256$260000$" + salt.hex() + "$" + derived.hex()

def check_password(password, stored):
    try:
        algo, rounds, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256": return False
        test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(test, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False

def required_str(payload, field, limit=160):
    v = payload.get(field)
    if not isinstance(v, str) or not v.strip():
        raise ApiError(400, f"{field.replace('_',' ').capitalize()} is required")
    v = v.strip()
    if len(v) > limit: raise ApiError(400, f"{field} must be {limit} characters or fewer")
    return v

def optional_str(payload, field, limit=5000):
    v = payload.get(field, "")
    if v is None: v = ""
    if not isinstance(v, str) or len(v) > limit: raise ApiError(400, f"Invalid {field}")
    return v.strip()

def date_field(payload, field, nullable=True):
    v = payload.get(field) or None
    if v is None:
        if nullable: return None
        raise ApiError(400, f"{field} is required")
    if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        raise ApiError(400, f"Invalid {field}")
    try: datetime.strptime(v, "%Y-%m-%d")
    except ValueError: raise ApiError(400, f"Invalid {field}")
    return v

def timestamp_field(payload, field):
    v = required_str(payload, field, 40)
    try: datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError: raise ApiError(400, f"Invalid {field}")
    return v

def nullable_int(value):
    if value in (None, "", "null"): return None
    try: return int(value)
    except (ValueError, TypeError): raise ApiError(400, "Invalid ID")

def as_dict(row):
    return dict(row) if row is not None else None

def one(c, sql, args=()):
    return c.execute(sql, args).fetchone()

def check_ref(c, table, workspace_id, ref_id):
    if ref_id is None: return
    if table not in ("projects","clients"): raise ValueError("Invalid table")
    if not one(c, f"SELECT id FROM {table} WHERE id=? AND workspace_id=?", (ref_id,workspace_id)):
        raise ApiError(400, "Record does not belong to this workspace")

def record_activity(c, wid, uid, action, target_type, target_id, title):
    c.execute('''INSERT INTO activity(workspace_id,user_id,action,target_type,target_id,target_title)
        VALUES(?,?,?,?,?,?)''',(wid,uid,action,target_type,target_id,str(title)[:180]))

def download_json(handler, content, filename):
    payload=json.dumps(content,ensure_ascii=False,indent=2).encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type","application/json; charset=utf-8")
    handler.send_header("Content-Disposition",f'attachment; filename="{filename}"')
    handler.send_header("Content-Length",str(len(payload)))
    handler.send_header("Cache-Control","no-store")
    handler.send_header("X-Content-Type-Options","nosniff")
    handler.end_headers()
    handler.wfile.write(payload)

def money_cents(value):
    try:
        amt = Decimal(str(value))
        if not amt.is_finite() or amt < 0 or amt > Decimal("100000000"):
            raise InvalidOperation()
        return int((amt * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, TypeError, ValueError):
        raise ApiError(400, "Invalid unit price")

def invoice_lines(payload):
    lines = payload.get("items")
    if not isinstance(lines, list) or not 1 <= len(lines) <= 100:
        raise ApiError(400, "Invoice needs 1–100 line items")
    normalized, total = [], 0
    for l in lines:
        if not isinstance(l, dict): raise ApiError(400, "Invalid line item")
        title = required_str(l, "description", 180)
        try: qty = Decimal(str(l.get("qty", 1)))
        except InvalidOperation: raise ApiError(400, "Invalid quantity")
        if not qty.is_finite() or qty <= 0 or qty > 100000: raise ApiError(400, "Invalid quantity")
        cents = money_cents(l.get("unit_price", 0))
        line_total = int((qty * cents).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        total += line_total
        if total > 10000000000: raise ApiError(400, "Invoice total too large")
        normalized.append({"description":title,"qty":str(qty.normalize()),"unit_price_cents":cents,"total_cents":line_total})
    return normalized, total

def pdf_text(text):
    b = str(text).encode("cp1252", errors="replace")
    # Literal string with safe escapes and octals for non-ASCII
    return "".join(("\\"+chr(ch) if ch in (40,41,92) else ("\\%03o" % ch if ch < 32 or ch > 126 else chr(ch))) for ch in b)

def make_pdf(ws, client, inv):
    """A dependency-free, multipage, printable PDF invoice."""
    items = json.loads(inv["items_json"])
    pages = []
    rows_per_page = 16
    for chunk_index in range(0, max(len(items), 1), rows_per_page):
        chunk = items[chunk_index:chunk_index+rows_per_page]
        parts = []
        def txt(x,y,size,s,bold=False):
            font = "F2" if bold else "F1"
            parts.append(f"BT /{font} {size} Tf 1 0 0 1 {x} {y} Tm ({pdf_text(s)}) Tj ET")
        def line(x1,y1,x2,y2):
            parts.append(f"0.82 0.85 0.88 RG {x1} {y1} m {x2} {y2} l S")
        parts.append("0.12 0.13 0.18 rg")
        txt(48,744,23, ws["name"][:38], True)
        txt(48,718,9,"TASKAFDY • Invoice",False)
        txt(425,740,16,"INVOICE",True)
        txt(425,721,10,inv["invoice_number"],False)
        line(48,698,564,698)
        txt(48,674,10,"BILL TO",True)
        txt(48,656,11,client["name"][:62],True)
        if client["email"]: txt(48,639,9,client["email"][:84])
        for i, addr in enumerate(client["address"].splitlines()[:3]):
            txt(48,621-i*14,9,addr[:85])
        txt(380,674,9,"Issued:  " + inv["issued_on"])
        txt(380,656,9,"Due:      " + inv["due_on"])
        txt(380,638,9,"Status:  " + inv["status"].upper())
        txt(48,544,10,"DESCRIPTION",True)
        txt(383,544,10,"QTY",True)
        txt(434,544,10,"PRICE",True)
        txt(506,544,10,"TOTAL",True)
        line(48,535,564,535)
        y=510
        for item in chunk:
            cur = inv["currency"]
            txt(48,y,9,item["description"][:62])
            txt(383,y,9,item["qty"])
            txt(434,y,9,f'{item["unit_price_cents"]/100:,.2f}')
            txt(506,y,9,f'{item["total_cents"]/100:,.2f}')
            line(48,y-12,564,y-12)
            y-=27
        is_last=chunk_index+rows_per_page>=len(items)
        if is_last:
            txt(386,65,12,"TOTAL",True)
            txt(470,65,12,f'{inv["currency"]} {inv["total_cents"]/100:,.2f}',True)
            if inv["notes"]:
                txt(48,86,9,"Notes: " + inv["notes"].replace("\n"," ")[:90])
        txt(48,36,8,"Generated by TaskAFDY • Local invoicing")
        txt(519,36,8,f"Page {len(pages)+1}")
        pages.append("\n".join(parts).encode("ascii"))
    objects = []
    def obj(content):
        objects.append(content)
        return len(objects)
    catalog_id=obj(b"")
    pages_id=obj(b"")
    font_id=obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    bold_id=obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    page_ids=[]
    for contents in pages:
        content_id = obj(b"<< /Length "+str(len(contents)).encode()+b" >>\nstream\n"+contents+b"\nendstream")
        page_id = obj(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents "+str(content_id).encode()+b" 0 R >>")
        page_ids.append(page_id)
    objects[catalog_id-1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[pages_id-1] = b"<< /Type /Pages /Kids ["+b" ".join(f"{p} 0 R".encode() for p in page_ids)+b"] /Count "+str(len(page_ids)).encode()+b" >>"
    content=b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
    offsets=[0]
    for i,o in enumerate(objects,1):
        offsets.append(len(content))
        content+=f"{i} 0 obj\n".encode()+o+b"\nendobj\n"
    xref_offset=len(content)
    content+=f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode()
    for off in offsets[1:]: content+=f"{off:010d} 00000 n \n".encode()
    content+=b"trailer\n<< /Size "+str(len(objects)+1).encode()+b" /Root 1 0 R >>\nstartxref\n"+str(xref_offset).encode()+b"\n%%EOF"
    return content

class Handler(BaseHTTPRequestHandler):
    server_version = "TaskAFDY/2.0"
    def log_message(self, fmt, *args):
        if not self.path.startswith("/api/health"):
            super().log_message(fmt, *args)
    def security_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","same-origin")
        self.send_header("Permissions-Policy","camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if os.getenv("TASKAFDY_TRUST_HTTPS_PROXY")=="1":
            self.send_header("Strict-Transport-Security","max-age=31536000")
    def session_cookie(self, value, clear=False):
        secure="; Secure" if os.getenv("TASKAFDY_TRUST_HTTPS_PROXY")=="1" else ""
        age=0 if clear else SESSION_SECONDS
        return f"taskafdy_session={value}; HttpOnly; SameSite=Lax; Path=/; Max-Age={age}{secure}"
    def send_json(self, data, status=200, cookie=None):
        # Commit before responding: another request must see the new records immediately.
        conn=getattr(self,"_conn",None)
        if conn is not None and status<400: conn.commit()
        out=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(out)))
        self.send_header("Cache-Control","no-store")
        self.security_headers()
        if cookie: self.send_header("Set-Cookie",cookie)
        self.end_headers()
        self.wfile.write(out)
    def do_GET(self): self.handle_any()
    def do_POST(self): self.handle_any()
    def do_PATCH(self): self.handle_any()
    def do_DELETE(self): self.handle_any()
    def request_data(self, max_bytes=300000):
        if self.headers.get("Content-Type","").split(";")[0].strip() != "application/json":
            raise ApiError(415,"Use application/json")
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size>max_bytes or size<0: raise ApiError(413,"Request too large")
            body=json.loads(self.rfile.read(size)) if size else {}
            if not isinstance(body,dict): raise ValueError()
            return body
        except (ValueError,UnicodeDecodeError):
            raise ApiError(400,"Invalid JSON")
    def get_session(self,c):
        cookie=SimpleCookie()
        try: cookie.load(self.headers.get("Cookie",""))
        except Exception: return None
        token=cookie.get("taskafdy_session")
        if not token: return None
        digest=hashlib.sha256(token.value.encode()).hexdigest()
        row=one(c,"SELECT s.csrf,s.expires,u.id,u.name,u.email FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?", (digest,))
        if row and row["expires"]>time.time(): return row
        return None
    def require_session(self,c):
        s=self.get_session(c)
        if not s: raise ApiError(401,"Please sign in")
        if self.command not in ("GET","HEAD"):
            if not hmac.compare_digest(self.headers.get("X-CSRF-Token",""),s["csrf"]):
                raise ApiError(403,"Session validation failed; refresh and try again")
        return s
    def create_session(self,c,user_id):
        token=secrets.token_urlsafe(36)
        csrf=secrets.token_urlsafe(24)
        c.execute("INSERT INTO sessions(token_hash,csrf,user_id,expires) VALUES(?,?,?,?)",
                  (hashlib.sha256(token.encode()).hexdigest(),csrf,user_id,int(time.time())+SESSION_SECONDS))
        return token,csrf
    def member(self,c,wid,user_id,write=False,admin=False):
        member=one(c,"SELECT role FROM members WHERE workspace_id=? AND user_id=?", (wid,user_id))
        if not member: raise ApiError(404,"Workspace not found")
        if admin and member["role"] not in ("owner","admin"): raise ApiError(403,"Admin permissions required")
        if write and member["role"] == "viewer": raise ApiError(403,"Read-only workspace")
        return member["role"]
    def list_data(self,c,wid,kind):
        if kind=="tasks":
            rows=c.execute("""SELECT t.*,p.name AS project_name,u.name AS assignee_name
                  FROM tasks t LEFT JOIN projects p ON p.id=t.project_id
                  LEFT JOIN users u ON u.id=t.assigned_to WHERE t.workspace_id=?
                  ORDER BY CASE t.status WHEN 'progress' THEN 0 WHEN 'todo' THEN 1 WHEN 'backlog' THEN 2 ELSE 3 END,
                  COALESCE(t.due_date,'9999-99-99'), t.id DESC""",(wid,)).fetchall()
        elif kind=="invoices":
            rows=c.execute("""SELECT i.*,c.name AS client_name,c.email AS client_email
                FROM invoices i JOIN clients c ON c.id=i.client_id WHERE i.workspace_id=?
                ORDER BY i.id DESC""",(wid,)).fetchall()
        elif kind=="members":
            rows=c.execute("""SELECT u.id,u.name,u.email,m.role FROM members m
                JOIN users u ON u.id=m.user_id WHERE m.workspace_id=? ORDER BY m.role,u.name""",(wid,)).fetchall()
        else:
            rows=c.execute(f"SELECT * FROM {kind} WHERE workspace_id=? ORDER BY id DESC",(wid,)).fetchall()
        records=[dict(row) for row in rows]
        if kind=="tasks":
            for record in records:
                record["work_item_id"]=record["project_id"]
                record["work_item_name"]=record["project_name"]
                record["process"]=processes.task_context(c,wid,record["id"])
        if kind in ("tasks","projects","events"):
            key={"tasks":"task","projects":"work_item","events":"event"}[kind]
            for record in records:
                source=connections.source_for(c,wid,key,record["id"])
                if source:
                    record["source_submission_id"]=source["submission_id"]
                    record["source_submitted_by"]=source["submitted_by"]
        return records
    def handle_any(self):
        parsed=urlparse(self.path)
        path=parsed.path.rstrip("/") or "/"
        self.query=parse_qs(parsed.query)
        try:
            # Prevent DNS rebinding and requests addressed to unexpected hostnames.
            hostname=(urlparse("//"+self.headers.get("Host","")).hostname or "").lower()
            if hostname not in ALLOWED_HOSTS:
                raise ApiError(403,"Host is not allowed. Configure TASKAFDY_ALLOWED_HOSTS for LAN access.")
            if path.startswith("/api/"):
                with closing(db()) as c:
                    self._conn=c
                    try: self.api(c,path)
                    finally: self._conn=None
            elif self.command=="GET":
                self.serve_static(path)
            else: raise ApiError(404,"Not found")
        except ApiError as exc:
            self.send_json({"error":exc.message},exc.status)
        except (sqlite3.IntegrityError,) as exc:
            self.send_json({"error":"Record is in use or conflicts with existing data"},409)
        except Exception as exc:
            print("Server error:",repr(exc),flush=True)
            self.send_json({"error":"Internal server error"},500)
    def serve_static(self,path):
        if path=="/": path="/index.html"
        allowed={"/index.html","/tokens.css","/styles.css","/components.css","/compact-apollo.css","/apollo-icons/overview.svg","/apollo-icons/workitems.svg","/apollo-icons/workitem.svg","/apollo-icons/tasks.svg","/apollo-icons/workboard.svg","/apollo-icons/myday.svg","/apollo-icons/clients.svg","/apollo-icons/invoices.svg","/apollo-icons/team.svg","/apollo-icons/insights.svg","/apollo-icons/activity.svg","/apollo-icons/settings.svg","/apollo-icons/admin.svg","/apollo-icons/workflows.svg","/apollo-icons/forms.svg","/apollo-icons/form.svg","/apollo-icons/formbuilder.svg","/apollo-icons/formfill.svg","/apollo-icons/formsubmissions.svg","/apollo-icons/documentation.svg","/apollo-icons/search.svg","/apollo-icons/plus.svg","/apollo-icons/chevron.svg","/apollo-icons/menu.svg","/apollo-icons/arrow.svg","/apollo-icons/lock.svg","/apollo-icons/download.svg","/apollo-icons/mail.svg","/apollo-icons/check.svg","/apollo-icons/undo.svg","/apollo-icons/edit.svg","/apollo-icons/trash.svg","/apollo-icons/info.svg","/apollo-icons/layout.svg","/app.js","/process_ui.js","/process_builder_ui.js","/workflow_ui.js","/forms_ui.js","/connections_ui.js","/manifest.webmanifest","/service-worker.js","/icon.svg","/icon-192.png","/icon-512.png"}
        if path not in allowed: raise ApiError(404,"Not found")
        target=STATIC/path.lstrip("/")
        data=target.read_bytes()
        mimetype=mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if path.endswith(".webmanifest"): mimetype="application/manifest+json"
        self.send_response(200)
        self.send_header("Content-Type",mimetype)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-cache" if path in ("/index.html","/service-worker.js") else "public, max-age=3600")
        self.security_headers()
        self.end_headers()
        self.wfile.write(data)
    def api(self,c,path):
        method=self.command
        # Cross-origin write defense; no outside-site requests accepted.
        if method not in ("GET","HEAD"):
            origin=self.headers.get("Origin")
            if origin:
                proto="https" if os.getenv("TASKAFDY_TRUST_HTTPS_PROXY")=="1" else "http"
                expected=f"{proto}://{self.headers.get('Host','')}"
                # Proxying behind TLS may set X-Forwarded-Proto; only local use is officially supported.
                if origin!=expected: raise ApiError(403,"Cross-origin requests are not allowed")
        if path=="/api/health" and method=="GET":
            return self.send_json({"ok":True,"mode":"local"})
        if path=="/api/auth/register" and method=="POST":
            d=self.request_data()
            name=required_str(d,"name",100)
            email=required_str(d,"email",254).lower()
            password=required_str(d,"password",256)
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email): raise ApiError(400,"Enter a valid email")
            if len(password)<8: raise ApiError(400,"Password must be at least 8 characters")
            if one(c,"SELECT id FROM users WHERE email=?",(email,)): raise ApiError(409,"Email is already registered")
            cur=c.execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",(name,email,password_hash(password)))
            uid=cur.lastrowid
            cur=c.execute("INSERT INTO workspaces(name) VALUES(?)",(f"{name}'s Workspace",))
            wid=cur.lastrowid
            c.execute("INSERT INTO members(workspace_id,user_id,role) VALUES(?,?,'owner')",(wid,uid))
            token,csrf=self.create_session(c,uid)
            return self.send_json({"user":{"id":uid,"name":name,"email":email},"csrf":csrf,"workspaces":[{"id":wid,"name":f"{name}'s Workspace","role":"owner"}]},201, self.session_cookie(token))
        if path=="/api/auth/login" and method=="POST":
            d=self.request_data()
            email=required_str(d,"email",254).lower()
            password=required_str(d,"password",256)
            user=one(c,"SELECT * FROM users WHERE email=?",(email,))
            # Throttle repeated failed logins without storing raw passwords.
            key=(self.client_address[0],email)
            now=time.monotonic()
            with FAILED_LOGIN_LOCK:
                attempts=[t for t in FAILED_LOGINS.get(key,[]) if now-t<300]
                FAILED_LOGINS[key]=attempts
                if len(attempts)>=8: raise ApiError(429,"Too many attempts. Try again in five minutes.")
            if not user or not check_password(password,user["password_hash"]):
                with FAILED_LOGIN_LOCK: FAILED_LOGINS.setdefault(key,[]).append(time.monotonic())
                raise ApiError(401,"Invalid email or password")
            with FAILED_LOGIN_LOCK: FAILED_LOGINS.pop(key,None)
            token,csrf=self.create_session(c,user["id"])
            w=self.workspaces(c,user["id"])
            return self.send_json({"user":{"id":user["id"],"name":user["name"],"email":email},"csrf":csrf,"workspaces":w},
                                  200,self.session_cookie(token))
        # Public ingestion is ONLY token-authenticated; browser sessions are not used.
        hook_match=re.fullmatch(r"/api/hooks/([a-f0-9]{32})",path)
        if hook_match:
            if method!="POST":raise ApiError(405,"Method not allowed")
            if self.headers.get("Origin"):raise ApiError(403,"Browser-origin webhook calls are not accepted")
            data=self.request_data(max_bytes=incoming_webhooks.MAX_BODY)
            try:
                outcome=incoming_webhooks.accept(c,hook_match.group(1),
                    self.headers.get("Authorization",""),
                    self.headers.get("X-Idempotency-Key"),data)
            except PermissionError:raise ApiError(401,"Invalid webhook credentials")
            except LookupError:raise ApiError(404,"Webhook unavailable")
            except FileExistsError as exc:raise ApiError(409,str(exc))
            except OverflowError as exc:raise ApiError(429,str(exc))
            except RuntimeError as exc:raise ApiError(409,str(exc))
            except ValueError as exc:raise ApiError(400,str(exc))
            return self.send_json({"accepted":True,**outcome},202)
        if path.startswith("/api/hooks/"):raise ApiError(404,"Not found")
        s=self.require_session(c)
        uid=s["id"]
        # M1 process foundation. Definitions are admin-governed; members may start
        # published processes, and all workspace members may inspect their state.
        process_def=re.fullmatch(r"/api/w/(\d+)/process-definitions(?:/(\d+)(?:/(publish|versions|impact))?)?",path)
        if process_def:
            wid=int(process_def.group(1));identifier=int(process_def.group(2)) if process_def.group(2) else None
            action=process_def.group(3)
            admin_needed=method!="GET"
            process_role=self.member(c,wid,uid,admin=admin_needed)
            is_process_admin=process_role in ("owner","admin")
            try:
                if not identifier:
                    if method=="GET":return self.send_json(processes.list_definitions(c,wid,admin=is_process_admin))
                    if method=="POST":return self.send_json(processes.create_definition(c,wid,uid,self.request_data()),201)
                elif action=="impact" and method=="GET":
                    if not is_process_admin:raise ApiError(403,"Admin permissions required")
                    return self.send_json(processes.impact(c,wid,identifier))
                elif action=="versions" and method=="GET":
                    if not is_process_admin:raise ApiError(403,"Admin permissions required")
                    return self.send_json(processes.versions(c,wid,identifier))
                elif action=="publish" and method=="POST":
                    body=self.request_data()
                    if set(body)!={"expected_revision"} or type(body["expected_revision"]) is not int:
                        raise ApiError(400,"Expected draft revision is required")
                    return self.send_json(processes.publish(c,wid,identifier,body["expected_revision"],uid))
                elif action is None:
                    if method=="GET":return self.send_json(processes.get_definition(c,wid,identifier) if is_process_admin else processes.public_definition(c,wid,identifier))
                    if method=="PATCH":return self.send_json(processes.update_definition(c,wid,identifier,self.request_data()))
                raise ApiError(405,"Method not allowed")
            except LookupError as exc:raise ApiError(404,str(exc))
            except FileExistsError as exc:raise ApiError(409,str(exc))
            except ValueError as exc:raise ApiError(400,str(exc))
        process_ins=re.fullmatch(r"/api/w/(\d+)/process-instances(?:/(\d+)(?:/(task-links|task-completions|advance|cancel|reassign|form|form-submissions|form-upload))?)?",path)
        if process_ins:
            wid=int(process_ins.group(1));identifier=int(process_ins.group(2)) if process_ins.group(2) else None
            action=process_ins.group(3)
            self.member(c,wid,uid,write=method!="GET")
            try:
                if identifier is None:
                    if method=="GET":return self.send_json(processes.list_instances(c,wid))
                    if method=="POST":
                        result,created=processes.start(c,wid,uid,self.request_data())
                        if created:
                            record_activity(c,wid,uid,"started process","process-instances",result["id"],result["process_name"])
                            # Do not run the M2 transition engine here; honor existing task-created automations.
                            dispatch_event(c,wid,"task_created",result["task_id"],uid)
                        return self.send_json(result,201 if created else 200)
                elif action=="form" and method=="GET":
                    return self.send_json(process_forms.active_form(c,wid,identifier))
                elif action=="form-upload" and method=="POST":
                    return self.send_json(process_forms.upload(c,wid,identifier,uid,self.request_data(max_bytes=850000)),201)
                elif action=="form-submissions" and method=="POST":
                    result,created=process_forms.submit(c,wid,identifier,uid,self.request_data())
                    current_form=c.execute("SELECT version,status FROM forms WHERE workspace_id=? AND id=?",
                        (wid,result["form_id"])).fetchone()
                    matches_live=bool(current_form and current_form["status"]=="published" and
                        current_form["version"]==result["form_version"])
                    if created:
                        record_activity(c,wid,uid,"submitted process form","process-instances",identifier,str(result["id"]))
                        if matches_live:
                            m365_connector.queue_submission(c,wid,result["form_id"],result["id"])
                            dispatch_event(c,wid,"form_submitted",result["id"],uid)
                        else:
                            # Existing connectors can reference a newer form schema.
                            # Never silently run that mapping against pinned historical answers.
                            processes._event(c,wid,identifier,"form_integration_deferred",uid,
                                {"submission_id":result["id"],"form_id":result["form_id"],
                                 "pinned_form_version":result["form_version"],"reason":"live_form_version_changed"})
                    result["integration"]="queued" if created and matches_live else (
                        "deferred_version_mismatch" if not matches_live else "not_retriggered")
                    return self.send_json(result,201 if created else 200)
                elif action=="advance" and method=="POST":
                    result,created=execution.advance(c,wid,identifier,uid,self.request_data())
                    if created:
                        if result.get("completed_task_id") is not None:
                            dispatch_event(c,wid,"task_status_changed",result["completed_task_id"],uid)
                        if result.get("new_task_id") is not None:
                            dispatch_event(c,wid,"task_created",result["new_task_id"],uid)
                    return self.send_json(result)
                elif action=="task-completions" and method=="POST":
                    result,changed=execution.complete_linked_task(c,wid,identifier,uid,self.request_data())
                    if changed:dispatch_event(c,wid,"task_status_changed",result["task_id"],uid)
                    return self.send_json(result)
                elif action=="cancel" and method=="POST":
                    return self.send_json(execution.cancel(c,wid,identifier,uid,self.request_data()))
                elif action=="reassign" and method=="POST":
                    return self.send_json(execution.reassign(c,wid,identifier,uid,self.request_data()))
                elif action=="task-links" and method=="POST":
                    self.member(c,wid,uid,admin=True)
                    data=self.request_data()
                    if set(data)!={"task_id"}:raise ApiError(400,"Task ID required")
                    return self.send_json(processes.link_task(c,wid,identifier,data["task_id"],uid),201)
                elif action is None and method=="GET":
                    return self.send_json(processes.detail(c,wid,identifier))
                raise ApiError(405,"Method not allowed")
            except LookupError as exc:raise ApiError(404,str(exc))
            except FileExistsError as exc:raise ApiError(409,str(exc))
            except PermissionError as exc:raise ApiError(403,str(exc))
            except ValueError as exc:raise ApiError(400,str(exc))
        audit_match=re.fullmatch(r"/api/w/(\d+)/audit-integrity",path)
        if audit_match:
            if method!="GET":raise ApiError(405,"Method not allowed")
            wid=int(audit_match.group(1))
            self.member(c,wid,uid,admin=True)
            return self.send_json(audit_integrity.verify(c))
        mt=re.fullmatch(r"/api/w/(\d+)/operations/readiness",path)
        if mt:
            if method!="GET":raise ApiError(405,"Method not allowed")
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            return self.send_json(ops_health.snapshot(c,wid))
        if path=="/api/auth/logout" and method=="POST":
            cookie=SimpleCookie()
            try: cookie.load(self.headers.get("Cookie",""))
            except Exception: pass
            old=cookie.get("taskafdy_session")
            if old: c.execute("DELETE FROM sessions WHERE token_hash=?",(hashlib.sha256(old.value.encode()).hexdigest(),))
            return self.send_json({"ok":True},200,self.session_cookie("",clear=True))
        if path=="/api/me" and method=="GET":
            return self.send_json({"user":{"id":uid,"name":s["name"],"email":s["email"]},"csrf":s["csrf"],"workspaces":self.workspaces(c,uid)})
        if path=="/api/workspaces":
            if method=="GET": return self.send_json(self.workspaces(c,uid))
            if method=="POST":
                d=self.request_data()
                name=required_str(d,"name",100)
                cur=c.execute("INSERT INTO workspaces(name) VALUES(?)",(name,))
                c.execute("INSERT INTO members(workspace_id,user_id,role) VALUES(?,?,'owner')",(cur.lastrowid,uid))
                return self.send_json({"id":cur.lastrowid,"name":name,"role":"owner"},201)
        mt=re.fullmatch(r"/api/w/(\d+)/my-form-submissions",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid)
            if method!="GET": raise ApiError(405,"Method not allowed")
            rows=c.execute("""SELECT s.id,s.form_id,s.form_name,s.form_version,s.status,s.created_at
                FROM form_submissions s WHERE s.workspace_id=? AND s.submitted_by=?
                ORDER BY s.id DESC LIMIT 100""",(wid,uid))
            return self.send_json([dict(row) for row in rows])
        # Admin-only mappings to the existing workflow engine. No public endpoints.
        mt=re.fullmatch(r"/api/w/(\d+)/forms/(\d+)/connections(?:/(preview))?",path)
        if mt:
            wid,fid=int(mt.group(1)),int(mt.group(2))
            self.member(c,wid,uid,admin=True)
            try: forms.one_form(c,wid,fid)
            except LookupError: raise ApiError(404,"Form not found")
            if mt.group(3)=="preview":
                if method!="POST": raise ApiError(405,"Method not allowed")
                payload=self.request_data()
                try:
                    return self.send_json(connections.preview(c,wid,fid,payload.get("config"),
                                                              payload.get("answers",{}),uid))
                except ValueError as exc: raise ApiError(400,str(exc))
            if method=="GET": return self.send_json(connections.readable(c,wid,fid))
            if method=="PATCH":
                if data_setup.approval_enabled(c,wid):
                    raise ApiError(409,"Form-managed automation updates are paused while workflow approval policy is enabled")
                payload=self.request_data()
                try: result=connections.save(c,wid,fid,payload,uid)
                except ValueError as exc: raise ApiError(400,str(exc))
                record_activity(c,wid,uid,"updated form connections","forms",fid,"Form connections")
                return self.send_json(result)
            raise ApiError(405,"Method not allowed")
        # Admin-only Excel download. Uses the existing session cookie and workspace checks.
        mt=re.fullmatch(r"/api/w/(\d+)/forms/(\d+)/responses\.xlsx",path)
        if mt:
            wid,fid=int(mt.group(1)),int(mt.group(2))
            self.member(c,wid,uid,admin=True)
            if method!="GET":raise ApiError(405,"Method not allowed")
            form=one(c,"SELECT * FROM forms WHERE workspace_id=? AND id=?",(wid,fid))
            if not form:raise ApiError(404,"Form not found")
            records=c.execute("""SELECT s.*,u.name AS submitted_name FROM form_submissions s
                LEFT JOIN users u ON u.id=s.submitted_by
                WHERE s.workspace_id=? AND s.form_id=? ORDER BY s.id""",(wid,fid)).fetchall()
            # Export effective answers, preserving source history in the revision table.
            effective_records=[]
            for record in records:
                r=dict(record)
                r["answers_json"]=json.dumps(m365_form_mirrors.effective_answers(c,record))
                effective_records.append(r)
            content=excel_export.responses_workbook(form,effective_records)
            self.send_response(200)
            self.send_header("Content-Type","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            self.send_header("Content-Disposition",f'attachment; filename="TaskAFDY-form-{fid}-responses.xlsx"')
            self.send_header("Content-Length",str(len(content)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.security_headers()
            self.end_headers()
            self.wfile.write(content)
            return
        # v4.9 authenticated, permission-scoped form autofill. Never reads private collections for members.
        mt=re.fullmatch(r"/api/w/(\d+)/forms/(\d+)/autofill",path)
        if mt:
            wid,fid=int(mt.group(1)),int(mt.group(2))
            role=self.member(c,wid,uid)
            if method!="POST":raise ApiError(405,"Method not allowed")
            try:form=forms.one_form(c,wid,fid)
            except LookupError:raise ApiError(404,"Form not found")
            if not forms.can_access_form(form,role,submit=True):
                raise ApiError(404,"Form not found")
            try:return self.send_json(forms.perform_autofill(c,wid,form,role,
                                             self.request_data().get("lookup_value")))
            except PermissionError as exc:raise ApiError(403,str(exc))
            except LookupError as exc:raise ApiError(404,str(exc))
            except ValueError as exc:raise ApiError(400,str(exc))
        # Governed form lifecycle. All routes require an authenticated workspace admin.
        lifecycle_match=re.fullmatch(r"/api/forms/(\d+)/(draft|publish|rollback|versions|impact)",path)
        if lifecycle_match:
            fid=int(lifecycle_match.group(1));kind=lifecycle_match.group(2)
            row=one(c,"SELECT * FROM forms WHERE id=?",(fid,))
            if not row:raise ApiError(404,"Form not found")
            wid=row["workspace_id"]
            role=self.member(c,wid,uid,admin=True)
            if kind=="draft":
                if method=="GET":return self.send_json(form_lifecycle.draft(c,wid,fid))
                if method=="DELETE":
                    c.execute("DELETE FROM form_drafts WHERE form_id=?",(fid,))
                    return self.send_json({"ok":True})
                if method=="POST":
                    try: result=form_lifecycle.save_draft(c,wid,fid,self.request_data(),uid)
                    except ValueError as exc:raise ApiError(409,str(exc))
                    return self.send_json({"ok":True,**result})
            if kind=="versions" and method=="GET":
                return self.send_json(form_lifecycle.history(c,wid,fid))
            if kind=="impact" and method=="POST":
                proposed=form_lifecycle.current(row)
                proposed.update(self.request_data())
                try: result=form_lifecycle.impact(c,wid,fid,proposed)
                except ValueError as exc:raise ApiError(400,str(exc))
                return self.send_json(result)
            if kind in ("publish","rollback") and method=="POST":
                if data_setup.approval_enabled(c,wid) and role!="owner":
                    raise ApiError(403,"Workspace owner required while approval policy is active")
                request=self.request_data()
                try:
                    if kind=="publish":
                        version=form_lifecycle.publish(c,wid,fid,request.get("expected_version"),uid)
                    else:
                        if data_setup.approval_enabled(c,wid):
                            raise ValueError("Restore a previous version through a new reviewed draft when approval is active")
                        version=form_lifecycle.rollback(c,wid,fid,request.get("version"),uid)
                except ValueError as exc:raise ApiError(409,str(exc))
                data_setup.audit(c,wid,uid,kind,"form",fid,{"version":version})
                record_activity(c,wid,uid,kind+" form","forms",fid,row["name"])
                return self.send_json({"ok":True,"id":fid,"version":version})
            raise ApiError(405,"Method not allowed")
        # Internal-only Form Builder, employee submissions and protected attachments.
        # All routes appear AFTER require_session; there is deliberately no public form URL.
        mt=re.fullmatch(r"/api/w/(\d+)/forms(?:/(\d+))?(?:/(submissions|uploads))?",path)
        if mt:
            wid=int(mt.group(1));fid=int(mt.group(2)) if mt.group(2) else None
            subresource=mt.group(3)
            role=self.member(c,wid,uid)
            is_admin=role in ("owner","admin")
            if fid is None:
                if method=="GET": return self.send_json(forms.list_forms(c,wid,role,uid))
                if method=="POST":
                    if not is_admin: raise ApiError(403,"Admin permissions required")
                    try: item=forms.validate_definition(self.request_data())
                    except ValueError as exc: raise ApiError(400,str(exc))
                    try:forms.validate_autofill_source(c,wid,item["autofill"],item["fields"])
                    except ValueError as exc:raise ApiError(400,str(exc))
                    cur=c.execute("""INSERT INTO forms(workspace_id,created_by,name,description,status,
                        submit_roles_json,fields_json,autofill_json,steps_json) VALUES(?,?,?,?,?,?,?,?,?)""",
                        (wid,uid,item["name"],item["description"],item["status"],
                        json.dumps(item["submit_roles"]),json.dumps(item["fields"]),
                        json.dumps(item["autofill"] or {}),json.dumps(item["steps"])))
                    form_lifecycle.init(c)
                    record_activity(c,wid,uid,"created form","forms",cur.lastrowid,item["name"])
                    return self.send_json({"ok":True,"id":cur.lastrowid},201)
                raise ApiError(405,"Method not allowed")
            try: row=forms.one_form(c,wid,fid)
            except LookupError: raise ApiError(404,"Form not found")
            if subresource=="submissions":
                if method=="GET":
                    if not forms.can_access_form(row,role) and not is_admin: raise ApiError(404,"Form not found")
                    rows=forms.list_submissions(c,wid,fid,uid,is_admin)
                    for record in rows:
                        record["linked_records"]=connections.linked_records(c,wid,record["id"])
                    return self.send_json(rows)
                if method=="POST":
                    if not forms.can_access_form(row,role,submit=True):
                        raise ApiError(403,"This form is not available for submission")
                    d=self.request_data()
                    try: sid=forms.save_submission(c,wid,row,uid,d.get("answers"))
                    except ValueError as exc: raise ApiError(400,str(exc))
                    record_activity(c,wid,uid,"submitted form","forms",fid,row["name"])
                    m365_connector.queue_submission(c,wid,fid,sid)
                    runs=dispatch_event(c,wid,"form_submitted",sid,uid)
                    links=connections.linked_records(c,wid,sid)
                    return self.send_json({"ok":True,"id":sid,"linked_records":links,
                        "automation":runs},201)
                raise ApiError(405,"Method not allowed")
            if subresource=="uploads":
                if method!="POST": raise ApiError(405,"Method not allowed")
                if not forms.can_access_form(row,role,submit=True):
                    raise ApiError(403,"This form is not available for submission")
                d=self.request_data(max_bytes=850000)
                field_id=d.get("field_id")
                fields=json.loads(row["fields_json"])
                field=next((f for f in fields if f["id"]==field_id and f["type"]=="file"),None)
                if not field: raise ApiError(400,"Select a file field on this form")
                try: binary=forms.validate_upload(field,d.get("filename"),d.get("content_type"),d.get("data_base64"))
                except ValueError as exc: raise ApiError(400,str(exc))
                c.execute("""DELETE FROM form_uploads WHERE submission_id IS NULL
                   AND created_at<datetime('now','-1 day')""")
                # Prevent a single member from filling the local DB with staged blobs.
                size=one(c,"SELECT COUNT(*) FROM form_uploads WHERE submitted_by=? AND submission_id IS NULL",(uid,))[0]
                if size>=12: raise ApiError(429,"Too many pending uploads; submit a form or try again tomorrow")
                cur=c.execute("""INSERT INTO form_uploads
                    (workspace_id,form_id,submitted_by,field_id,filename,content_type,file_size,blob)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (wid,fid,uid,field_id,d["filename"],d["content_type"],len(binary),binary))
                return self.send_json({"ok":True,"id":cur.lastrowid,"filename":d["filename"],"bytes":len(binary)},201)
            if method=="GET":
                if not forms.can_access_form(row,role): raise ApiError(404,"Form not found")
                return self.send_json(forms.readable_form(row))
            if not is_admin: raise ApiError(403,"Admin permissions required")
            if method=="PATCH":
                d=self.request_data()
                # Preserve emergency archive, but never edit a published definition in place.
                if row["status"]=="published" and d!={"status":"archived"}:
                    raise ApiError(409,"Published form structure must be changed using a draft")
                if data_setup.approval_enabled(c,wid) and one(c,
                    "SELECT 1 FROM form_connections WHERE workspace_id=? AND form_id=?",(wid,fid)):
                    raise ApiError(409,"Connected forms cannot be modified while workflow approval policy is enabled")
                merged=forms.readable_form(row)
                merged.update(d)
                try: item=forms.validate_definition(merged)
                except ValueError as exc: raise ApiError(400,str(exc))
                try:forms.validate_autofill_source(c,wid,item["autofill"],item["fields"])
                except ValueError as exc:raise ApiError(400,str(exc))
                # An active mirror pins mapped field IDs and types. A breaking
                # definition change must first disable the affected mirrors.
                new_fields={field["id"]:field for field in item["fields"]}
                previous_fields={field["id"]:field for field in json.loads(row["fields_json"])}
                for active_mirror in c.execute("""SELECT column_map_json FROM m365_form_mirrors
                    WHERE workspace_id=? AND form_id=? AND enabled=1""",(wid,fid)):
                    for pair in json.loads(active_mirror["column_map_json"]):
                        field_id=pair["source"]
                        if field_id not in new_fields or new_fields[field_id]["type"]!=previous_fields[field_id]["type"]:
                            raise ApiError(409,"Disable the two-way form mirror before removing or changing mapped fields")
                c.execute("""UPDATE forms SET name=?,description=?,status=?,submit_roles_json=?,
                    fields_json=?,autofill_json=?,steps_json=?,version=version+1,updated_at=CURRENT_TIMESTAMP
                    WHERE id=? AND workspace_id=?""",
                    (item["name"],item["description"],item["status"],json.dumps(item["submit_roles"]),
                     json.dumps(item["fields"]),json.dumps(item["autofill"] or {}),json.dumps(item["steps"]),fid,wid))
                revised=forms.one_form(c,wid,fid)
                c.execute("INSERT INTO form_versions(form_id,version,definition_json,published_by) VALUES(?,?,?,?)",
                          (fid,revised["version"],json.dumps(form_lifecycle.current(revised)),uid))
                existing_conn=one(c,"SELECT config_json FROM form_connections WHERE workspace_id=? AND form_id=?",(wid,fid))
                if existing_conn:
                    try: connections.validate(c,wid,fid,json.loads(existing_conn["config_json"]))
                    except ValueError as exc:
                        raise ApiError(409,"Form field changes would break Connections: "+str(exc))
                    connections.sync_form_status(c,wid,fid)
                record_activity(c,wid,uid,"updated form","forms",fid,item["name"])
                return self.send_json({"ok":True,"id":fid})
            if method=="DELETE":
                if processes.form_dependencies(c,wid,fid):
                    raise ApiError(409,"This form is used by a published or draft process. Archive it instead.")
                if one(c,"SELECT 1 FROM form_submissions WHERE form_id=? LIMIT 1",(fid,)):
                    # Never silently remove submitted employee records.
                    raise ApiError(409,"This form has submissions. Archive it instead.")
                connected=one(c,"SELECT workflow_id FROM form_connections WHERE workspace_id=? AND form_id=?",(wid,fid))
                if connected and connected["workflow_id"]:
                    c.execute("DELETE FROM workflows WHERE id=? AND workspace_id=?",(connected["workflow_id"],wid))
                c.execute("DELETE FROM forms WHERE id=? AND workspace_id=?",(fid,wid))
                return self.send_json({"ok":True})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/form-submissions",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            if method!="GET": raise ApiError(405,"Method not allowed")
            rows=c.execute("""SELECT s.id,s.form_id,s.form_name,s.status,s.submitted_by,
                u.name AS submitter_name,s.created_at FROM form_submissions s
                LEFT JOIN users u ON s.submitted_by=u.id
                WHERE s.workspace_id=? ORDER BY s.id DESC LIMIT 250""",(wid,))
            return self.send_json([dict(row) for row in rows])
        mt=re.fullmatch(r"/api/w/(\d+)/form-submissions/(\d+)/revisions",path)
        if mt:
            wid,sid=int(mt.group(1)),int(mt.group(2))
            self.member(c,wid,uid,admin=True)
            row=one(c,"SELECT * FROM form_submissions WHERE workspace_id=? AND id=?",(wid,sid))
            if not row:raise ApiError(404,"Submission not found")
            if method=="GET":
                return self.send_json([{"id":r["id"],"source":r["source"],
                    "created_at":r["created_at"]} for r in c.execute(
                    """SELECT id,source,created_at FROM form_submission_sync_revisions
                    WHERE workspace_id=? AND submission_id=? ORDER BY id DESC LIMIT 100""",(wid,sid))])
            if method=="POST":
                d=self.request_data()
                expected=d.get("expected_revision")
                current=m365_form_mirrors.revision_count(c,sid)
                if type(expected) is not int or expected!=current:
                    raise ApiError(409,"Submission changed; reload before editing")
                try:
                    changes=d.get("changes")
                    if not isinstance(changes,dict) or not changes or len(changes)>35:
                        raise ValueError("Provide 1–35 answer corrections")
                    m365_form_mirrors.append_revision(c,wid,sid,changes,source="admin")
                except ValueError as exc:raise ApiError(400,str(exc))
                data_setup.audit(c,wid,uid,"revise","form_submissions",sid,
                                 {"fields":sorted(changes)})
                return self.send_json({"ok":True,"revision":current+1},201)
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/form-submissions/(\d+)",path)
        if mt:
            wid,sid=int(mt.group(1)),int(mt.group(2))
            role=self.member(c,wid,uid)
            row=one(c,"""SELECT s.*,u.name AS submitted_name FROM form_submissions s
                LEFT JOIN users u ON u.id=s.submitted_by WHERE s.workspace_id=? AND s.id=?""",(wid,sid))
            if not row: raise ApiError(404,"Submission not found")
            if role not in ("owner","admin") and row["submitted_by"]!=uid:
                raise ApiError(404,"Submission not found")
            if method=="GET":
                result=forms.readable_submission(row,c)
                result["linked_records"]=connections.linked_records(c,wid,sid)
                return self.send_json(result)
            if method=="PATCH":
                if role not in ("owner","admin"): raise ApiError(403,"Admin permissions required")
                d=self.request_data()
                status=d.get("status")
                if status not in forms.REVIEW_STATUSES: raise ApiError(400,"Invalid review status")
                c.execute("UPDATE form_submissions SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND workspace_id=?",
                          (status,sid,wid))
                record_activity(c,wid,uid,"reviewed form submission","form_submissions",sid,row["form_name"])
                return self.send_json({"ok":True,"status":status})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/form-files/(\d+)",path)
        if mt:
            wid,aid=int(mt.group(1)),int(mt.group(2))
            role=self.member(c,wid,uid)
            if method!="GET": raise ApiError(405,"Method not allowed")
            row=one(c,"SELECT * FROM form_uploads WHERE workspace_id=? AND id=? AND submission_id IS NOT NULL",(wid,aid))
            if not row: raise ApiError(404,"File not found")
            if role not in ("owner","admin") and row["submitted_by"]!=uid: raise ApiError(404,"File not found")
            binary=row["blob"]
            safe_name=re.sub(r"[^A-Za-z0-9_. -]","_",row["filename"]).strip()[:120] or "attachment"
            self.send_response(200)
            self.send_header("Content-Type",row["content_type"])
            self.send_header("Content-Disposition",f'attachment; filename="{safe_name}"')
            self.send_header("Content-Length",str(len(binary)))
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Cache-Control","no-store")
            self.security_headers()
            self.end_headers()
            self.wfile.write(binary)
            return
        # Only the recipient sees and acknowledges an alert, including Viewer roles.
        alert_path=re.fullmatch(r"/api/w/(\d+)/alerts(?:/(\d+))?",path)
        if alert_path:
            wid=int(alert_path.group(1))
            self.member(c,wid,uid)
            identifier=int(alert_path.group(2)) if alert_path.group(2) else None
            if identifier is None and method=="GET":
                try:
                    offset=int(self.query.get("offset",["0"])[0])
                except (ValueError,TypeError): raise ApiError(400,"Invalid alert offset")
                try: feed=alerts.list_for_user(c,wid,uid,offset)
                except ValueError as exc:raise ApiError(400,str(exc))
                return self.send_json(feed)
            if identifier is not None and method=="PATCH":
                payload=self.request_data()
                if set(payload)!={"state"}: raise ApiError(400,"Only alert state can be changed")
                try: result=alerts.transition(c,wid,uid,identifier,payload["state"])
                except ValueError as exc: raise ApiError(400,str(exc))
                except LookupError: raise ApiError(404,"Alert unavailable")
                return self.send_json(result)
            raise ApiError(405,"Method not allowed")
        # Workflow administration is workspace-scoped and owner/admin only.
        mt=re.fullmatch(r"/api/w/(\d+)/(workflows|workflow-runs|workflows/preview)",path)
        if mt:
            wid,kind=int(mt.group(1)),mt.group(2)
            self.member(c,wid,uid,admin=True)
            if kind=="workflow-runs":
                if method!="GET": raise ApiError(405,"Method not allowed")
                return self.send_json(automation.list_runs(c,wid))
            if kind=="workflows/preview":
                if method!="POST": raise ApiError(405,"Method not allowed")
                payload=self.request_data()
                try:
                    result=automation.preview(c,wid,payload.get("workflow"),payload.get("entity_id"))
                except ValueError as exc: raise ApiError(400,str(exc))
                return self.send_json(result)
            if method=="GET": return self.send_json(automation.list_rules(c,wid))
            if method=="POST":
                try: definition=automation.validate(c,wid,self.request_data())
                except ValueError as exc:raise ApiError(400,str(exc))
                if definition["enabled"] and data_setup.approval_enabled(c,wid):
                    raise ApiError(409,"Approval policy requires creating workflows paused, then publishing an approved draft")
                cur=c.execute("""INSERT INTO workflows(workspace_id,created_by,name,description,trigger_type,
                    conditions_json,actions_json,enabled,custom_controls_json,child_only) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (wid,uid,definition["name"],definition["description"],definition["trigger"],
                     json.dumps(definition["conditions"]),json.dumps(definition["actions"]),int(definition["enabled"]),json.dumps(definition["custom_controls"]),int(definition["child_only"])))
                automation.snapshot(c,wid,cur.lastrowid,uid)
                record_activity(c,wid,uid,"created workflow","workflows",cur.lastrowid,definition["name"])
                return self.send_json({"ok":True,"id":cur.lastrowid},201)
            raise ApiError(405,"Method not allowed")
        # Admin-managed incoming webhook endpoints. Secret returned ONCE, never listed.
        mt=re.fullmatch(r"/api/w/(\d+)/webhooks(?:/(\d+))?(?:/(rotate|events))?",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            identifier=int(mt.group(2)) if mt.group(2) else None
            operation=mt.group(3)
            if identifier is None:
                if method=="GET":return self.send_json(incoming_webhooks.list_hooks(c,wid))
                if method=="POST":
                    payload=self.request_data()
                    try:result=incoming_webhooks.create(c,wid,payload.get("name"),payload.get("workflow_id"))
                    except ValueError as exc:raise ApiError(400,str(exc))
                    data_setup.audit(c,wid,uid,"create","incoming_webhook",result["id"],{"name":payload["name"]})
                    return self.send_json(result,201)
            elif operation=="events" and method=="GET":
                try:events=incoming_webhooks.list_events(c,wid,identifier)
                except LookupError as exc:raise ApiError(404,str(exc))
                return self.send_json(events)
            elif operation=="rotate" and method=="POST":
                try:result=incoming_webhooks.rotate(c,wid,identifier)
                except LookupError as exc:raise ApiError(404,str(exc))
                data_setup.audit(c,wid,uid,"rotate","incoming_webhook",identifier,{})
                return self.send_json(result)
            elif operation is None and method=="PATCH":
                payload=self.request_data()
                if not set(payload).issubset({"name","enabled","workflow_id"}):
                    raise ApiError(400,"Unsupported webhook setting")
                try:incoming_webhooks.modify(c,wid,identifier,**payload)
                except LookupError as exc:raise ApiError(404,str(exc))
                except (ValueError,TypeError) as exc:raise ApiError(400,str(exc))
                data_setup.audit(c,wid,uid,"update","incoming_webhook",identifier,
                                {"fields":list(payload)})
                return self.send_json({"ok":True})
            raise ApiError(405,"Method not allowed")
        # Outgoing webhook destinations and delivery ledger. No network on request threads.
        mt=re.fullmatch(r"/api/w/(\d+)/outgoing-hooks(?:/(\d+))?(?:/(rotate|deliveries))?",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            identifier=int(mt.group(2)) if mt.group(2) else None
            operation=mt.group(3)
            try:
                if identifier is None:
                    if method=="GET":return self.send_json(external_integrations.list_hooks(c,wid))
                    if method=="POST":
                        result=external_integrations.create_hook(c,wid,self.request_data())
                        data_setup.audit(c,wid,uid,"create","outgoing_hook",result["id"],{})
                        return self.send_json(result,201)
                elif operation=="deliveries" and method=="GET":
                    return self.send_json(external_integrations.list_deliveries(c,wid,identifier))
                elif operation=="rotate" and method=="POST":
                    result=external_integrations.rotate_hook(c,wid,identifier)
                    data_setup.audit(c,wid,uid,"rotate","outgoing_hook",identifier,{})
                    return self.send_json(result)
                elif operation is None and method=="PATCH":
                    external_integrations.change_hook(c,wid,identifier,self.request_data())
                    data_setup.audit(c,wid,uid,"update","outgoing_hook",identifier,{})
                    return self.send_json({"ok":True})
            except ValueError as exc:raise ApiError(400,str(exc))
            except LookupError as exc:raise ApiError(404,str(exc))
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/outgoing-deliveries",path)
        if mt:
            wid=int(mt.group(1));self.member(c,wid,uid,admin=True)
            if method!="GET":raise ApiError(405,"Method not allowed")
            return self.send_json(external_integrations.list_deliveries(c,wid))
        # Approved, read-only API/HTML/SQLite import sources.
        mt=re.fullmatch(r"/api/w/(\d+)/integration-sources(?:/(\d+))?(?:/(sync|lookup|runs))?",path)
        if mt:
            wid=int(mt.group(1));self.member(c,wid,uid,admin=True)
            identifier=int(mt.group(2)) if mt.group(2) else None
            operation=mt.group(3)
            try:
                if identifier is None:
                    if method=="GET":return self.send_json(external_integrations.list_sources(c,wid))
                    if method=="POST":
                        source_id=external_integrations.add_source(c,wid,self.request_data())
                        data_setup.audit(c,wid,uid,"create","integration_source",source_id,{})
                        return self.send_json({"id":source_id},201)
                elif operation=="lookup" and method=="GET":
                    key=self.query.get("key",[""])[0]
                    return self.send_json(external_integrations.lookup(c,wid,identifier,key))
                elif operation=="runs" and method=="GET":
                    if not c.execute("SELECT 1 FROM integration_sources WHERE workspace_id=? AND id=?",(wid,identifier)).fetchone():
                        raise LookupError("Source not found")
                    return self.send_json(external_integrations.list_source_runs(c,wid,identifier))
                elif operation=="sync" and method=="POST":
                    c.commit()
                    result=external_integrations.run_source(c,wid,identifier)
                    data_setup.audit(c,wid,uid,"sync","integration_source",identifier,
                         {"status":result["status"],"imported":result["imported"]})
                    return self.send_json(result)
                elif operation is None and method=="PATCH":
                    payload=self.request_data()
                    if set(payload)!={"enabled"}:raise ValueError("Only enabled setting can be changed")
                    external_integrations.set_source(c,wid,identifier,payload["enabled"])
                    data_setup.audit(c,wid,uid,"update","integration_source",identifier,{})
                    return self.send_json({"ok":True})
            except ValueError as exc:raise ApiError(400,str(exc))
            except LookupError as exc:raise ApiError(404,str(exc))
            raise ApiError(405,"Method not allowed")
        # v4.9 published custom pages: role-scoped employee read/write access.
        mt=re.fullmatch(r"/api/w/(\d+)/pages(?:/(\d+))?(?:/records(?:/(\d+))?)?",path)
        if mt:
            wid=int(mt.group(1))
            role=self.member(c,wid,uid)
            page_id=int(mt.group(2)) if mt.group(2) else None
            record_id=int(mt.group(3)) if mt.group(3) else None
            if page_id is None:
                if method!="GET":raise ApiError(405,"Method not allowed")
                return self.send_json(data_setup.list_dynamic_pages(c,wid,role))
            try:page=data_setup.get_page(c,wid,page_id,role)
            except LookupError:raise ApiError(404,"Page not found")
            if "/records" not in path:
                if method=="GET":
                    return self.send_json(next(p for p in data_setup.list_dynamic_pages(c,wid,role)
                                              if p["id"]==page_id))
                if method=="PATCH":
                    if role not in ("owner","admin"):raise ApiError(403,"Admin permissions required")
                    try:return self.send_json(data_setup.configure_page(c,wid,uid,page_id,self.request_data()))
                    except ValueError as exc:raise ApiError(400,str(exc))
                raise ApiError(405,"Method not allowed")
            if method=="GET" and record_id is None:
                return self.send_json(data_setup.list_records(c,wid,page["collection_id"]))
            if method in ("POST","PATCH"):
                if (method=="POST" and record_id is not None) or (method=="PATCH" and record_id is None):
                    raise ApiError(405,"Method not allowed")
                try:
                    data_setup.get_page(c,wid,page_id,role,write=True)
                    values=self.request_data().get("values")
                    for field in json.loads(data_setup.get_collection(c,wid,page["collection_id"])["fields_json"]):
                        if (field["type"]=="relation" and isinstance(values,dict)
                            and values.get(field["key"]) is not None
                            and not data_setup.collection_accessible(c,wid,field["target_collection_id"],role)):
                            raise PermissionError("Linked collection is not available to your role")
                    rec=data_setup.save_record(c,wid,uid,page["collection_id"],values,record_id)
                except PermissionError as exc:raise ApiError(403,str(exc))
                except ValueError as exc:raise ApiError(400,str(exc))
                return self.send_json({"ok":True,"id":rec},201 if method=="POST" else 200)
            raise ApiError(405,"Method not allowed")
        # Data Setup: authenticated workspace administrators only.
        mt=re.fullmatch(r"/api/w/(\d+)/data-builder",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            if method=="GET":return self.send_json({"pages":data_setup.list_dynamic_pages(c,wid)})
            if method=="POST":
                try:created=data_setup.create_dynamic_resource(c,wid,uid,self.request_data())
                except ValueError as exc:raise ApiError(400,str(exc))
                except sqlite3.IntegrityError:raise ApiError(409,"That identifier is already in use")
                return self.send_json(created,201)
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/data-setup(?:/(\d+))?(?:/records(?:/(\d+))?)?",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            collection_id=int(mt.group(2)) if mt.group(2) else None
            record_id=int(mt.group(3)) if mt.group(3) else None
            records="/records" in path
            if not collection_id:
                if method=="GET":
                    settings=one(c,"SELECT retention_days,approval_required FROM data_settings WHERE workspace_id=?",(wid,))
                    return self.send_json({"collections":data_setup.list_collections(c,wid),
                        "settings":dict(settings) if settings else {"retention_days":365,"approval_required":0}})
                if method=="POST":
                    try: identifier=data_setup.create_collection(c,wid,uid,self.request_data())
                    except ValueError as exc:raise ApiError(400,str(exc))
                    return self.send_json({"ok":True,"id":identifier},201)
            elif records:
                if method=="GET" and record_id is None:
                    try:items=data_setup.list_records(c,wid,collection_id)
                    except ValueError as exc:raise ApiError(404,str(exc))
                    return self.send_json(items)
                if method in ("POST","PATCH"):
                    if method=="POST" and record_id is not None:raise ApiError(405,"Method not allowed")
                    if method=="PATCH" and record_id is None:raise ApiError(405,"Method not allowed")
                    try:identifier=data_setup.save_record(c,wid,uid,collection_id,
                          self.request_data().get("values"),record_id)
                    except ValueError as exc:raise ApiError(400,str(exc))
                    return self.send_json({"ok":True,"id":identifier},201 if method=="POST" else 200)
            else:
                if method=="PATCH":
                    try:data_setup.update_collection(c,wid,uid,collection_id,self.request_data())
                    except ValueError as exc:raise ApiError(400,str(exc))
                    return self.send_json({"ok":True})
                if method=="DELETE":
                    try:data_setup.archive_collection(c,wid,uid,collection_id)
                    except ValueError as exc:raise ApiError(400,str(exc))
                    return self.send_json({"ok":True})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/data-settings",path)
        if mt:
            wid=int(mt.group(1))
            role=self.member(c,wid,uid,admin=True)
            if method!="PATCH":raise ApiError(405,"Method not allowed")
            if role!="owner":raise ApiError(403,"Only owners can change database settings")
            payload=self.request_data()
            days=payload.get("retention_days")
            approval=payload.get("approval_required")
            if type(days) is not int or not 30<=days<=36500 or type(approval) is not bool:
                raise ApiError(400,"Retention must be 30–36500 days; approval_required must be boolean")
            c.execute("""INSERT INTO data_settings(workspace_id,retention_days,approval_required)
                VALUES(?,?,?) ON CONFLICT(workspace_id) DO UPDATE SET
                retention_days=excluded.retention_days,approval_required=excluded.approval_required,
                updated_at=CURRENT_TIMESTAMP""",(wid,days,int(approval)))
            data_setup.audit(c,wid,uid,"update","data_settings",wid,
                             {"retention_days":days,"approval_required":approval})
            return self.send_json({"ok":True})
        # Two-way submission mirrors use immutable revision records rather than overwriting responses.
        mt=re.fullmatch(r"/api/w/(\d+)/sharepoint/form-mirrors(?:/(\d+)(?:/(sync|conflicts))?)?",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            mirror_id=int(mt.group(2)) if mt.group(2) else None
            action=mt.group(3)
            if method=="GET" and mirror_id is None:
                return self.send_json({"mirrors":m365_form_mirrors.list_mirrors(c,wid),
                                       "runs":m365_form_mirrors.recent_runs(c,wid)})
            if method=="POST" and mirror_id is None:
                try: identifier=m365_form_mirrors.create(c,wid,self.request_data())
                except (ValueError,sqlite3.IntegrityError) as exc:raise ApiError(400,str(exc))
                data_setup.audit(c,wid,uid,"create","m365_form_mirror",identifier)
                return self.send_json({"id":identifier},201)
            if method=="GET" and mirror_id and action=="conflicts":
                try: return self.send_json(m365_form_mirrors.conflicts(c,wid,mirror_id))
                except ValueError as exc:raise ApiError(404,str(exc))
            if method=="POST" and mirror_id and action=="sync":
                if not m365_auth.configured():
                    raise ApiError(409,"Configure Microsoft Graph authentication on the server")
                c.commit()
                try: result=m365_form_mirrors.sync_mirror(c,wid,mirror_id)
                except ValueError as exc:raise ApiError(409,str(exc))
                data_setup.audit(c,wid,uid,"sync","m365_form_mirror",mirror_id,
                                 {"status":result["status"],"conflicts":result["conflicts"]})
                return self.send_json(result)
            if method=="PATCH" and mirror_id and action is None:
                raw=self.request_data()
                if set(raw)!={"enabled"} or type(raw.get("enabled")) is not bool:
                    raise ApiError(400,"Provide enabled true/false")
                changed=c.execute("UPDATE m365_form_mirrors SET enabled=? WHERE workspace_id=? AND id=?",
                                  (int(raw["enabled"]),wid,mirror_id)).rowcount
                if not changed:raise ApiError(404,"Form mirror not found")
                data_setup.audit(c,wid,uid,"update","m365_form_mirror",mirror_id,
                                 {"enabled":raw["enabled"]})
                return self.send_json({"ok":True})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/sharepoint/mirrors(?:/(\d+)(?:/(sync|conflicts))?)?",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            mirror_id=int(mt.group(2)) if mt.group(2) else None
            action=mt.group(3)
            if method=="GET" and mirror_id is None:
                return self.send_json({"mirrors":m365_mirrors.list_mirrors(c,wid),
                                       "runs":m365_mirrors.recent_runs(c,wid)})
            if method=="POST" and mirror_id is None:
                try: ident=m365_mirrors.create(c,wid,self.request_data())
                except ValueError as exc:raise ApiError(400,str(exc))
                data_setup.audit(c,wid,uid,"create","m365_mirror",ident)
                return self.send_json({"id":ident},201)
            if method=="GET" and mirror_id and action=="conflicts":
                try: return self.send_json(m365_mirrors.conflicts(c,wid,mirror_id))
                except ValueError as exc:raise ApiError(404,str(exc))
            if method=="POST" and mirror_id and action=="sync":
                if not m365_auth.configured():
                    raise ApiError(409,"Configure Microsoft Graph authentication on the server")
                c.commit()
                try: result=m365_mirrors.sync_mirror(c,wid,mirror_id)
                except ValueError as exc:raise ApiError(404,str(exc))
                data_setup.audit(c,wid,uid,"sync","m365_mirror",mirror_id,
                                 {"status":result["status"],"conflicts":result["conflicts"]})
                return self.send_json(result)
            if method=="PATCH" and mirror_id and action is None:
                raw=self.request_data()
                if set(raw)!={"enabled"} or type(raw.get("enabled")) is not bool:
                    raise ApiError(400,"Provide enabled true/false")
                changed=c.execute("""UPDATE m365_mirrors SET enabled=? WHERE workspace_id=? AND id=?""",
                                  (int(raw["enabled"]),wid,mirror_id)).rowcount
                if not changed:raise ApiError(404,"Mirror not found")
                data_setup.audit(c,wid,uid,"update","m365_mirror",mirror_id,
                                 {"enabled":raw["enabled"]})
                return self.send_json({"ok":True})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/sharepoint(?:/(connections|outbox|sync))?",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            section=mt.group(2)
            if method=="GET" and section is None:
                return self.send_json({"connections":m365_connector.connections(c,wid),
                                      "outbox":m365_connector.outbox(c,wid),
                                      "configured":m365_auth.configured(),
                                      "auth":m365_auth.public_status()})
            if method=="GET" and section=="connections":
                return self.send_json(m365_connector.connections(c,wid))
            if method=="POST" and section=="connections":
                payload=self.request_data()
                form_id=payload.get("form_id")
                if type(form_id) is not int:raise ApiError(400,"Select an internal form")
                try:ident=m365_connector.add_connection(c,wid,form_id,payload)
                except ValueError as exc:raise ApiError(400,str(exc))
                data_setup.audit(c,wid,uid,"create","sharepoint_connection",ident,{"form_id":form_id})
                return self.send_json({"id":ident},201)
            if method=="GET" and section=="outbox":
                return self.send_json(m365_connector.outbox(c,wid))
            if method=="POST" and section=="sync":
                # Manual sync. No bearer tokens are stored in the database or returned to UI.
                if not m365_auth.configured():
                    raise ApiError(409,"Configure Microsoft Graph authentication on the server")
                c.commit()
                result=m365_connector.sync_workspace(c,wid)
                data_setup.audit(c,wid,uid,"sync","sharepoint",None,{"count":len(result)})
                return self.send_json({"results":result})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/workflow-jobs(?:/enqueue)?",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            if method=="GET" and path.endswith("/workflow-jobs"):
                return self.send_json(durable_queue.list_jobs(c,wid))
            if method=="POST" and path.endswith("/enqueue"):
                payload=self.request_data()
                flow=payload.get("workflow_id")
                entity=payload.get("entity_id")
                trigger=payload.get("trigger")
                key=payload.get("idempotency_key")
                if type(flow) is not int or type(entity) is not int or type(key) is not str:
                    raise ApiError(400,"Workflow, entity and idempotency key are required")
                try:job_id,created=durable_queue.enqueue(c,wid,flow,trigger,entity,key)
                except ValueError as exc:raise ApiError(400,str(exc))
                return self.send_json({"id":job_id,"created":created},201 if created else 200)
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/governance-audit",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            if method!="GET":raise ApiError(405,"Method not allowed")
            return self.send_json([dict(row) for row in c.execute(
                "SELECT * FROM governance_audit WHERE workspace_id=? ORDER BY id DESC LIMIT 200",(wid,))])
        mt=re.fullmatch(r"/api/workflows/(\d+)/approval",path)
        if mt:
            identifier=int(mt.group(1))
            row=one(c,"SELECT workspace_id FROM workflows WHERE id=? AND archived_at IS NULL",(identifier,))
            if not row:raise ApiError(404,"Workflow not found")
            wid=row["workspace_id"]
            role=self.member(c,wid,uid,admin=True)
            if method=="GET":return self.send_json(data_setup.approval_status(c,wid,identifier))
            if method=="POST":
                if role!="owner":raise ApiError(403,"Workspace owner approval is required")
                try:data_setup.approve_draft(c,wid,uid,identifier)
                except ValueError as exc:raise ApiError(409,str(exc))
                return self.send_json({"ok":True})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/workflows/(\d+)/(draft|publish)",path)
        if mt:
            identifier=int(mt.group(1))
            row=one(c,"SELECT * FROM workflows WHERE id=? AND archived_at IS NULL",(identifier,))
            if not row:raise ApiError(404,"Workflow not found")
            wid=row["workspace_id"]
            self.member(c,wid,uid,admin=True)
            kind=mt.group(2)
            if kind=="draft":
                if method=="GET":return self.send_json(automation.draft(c,wid,identifier))
                if method=="DELETE":
                    c.execute("DELETE FROM workflow_drafts WHERE workflow_id=?",(identifier,))
                    return self.send_json({"ok":True})
                if method in ("PUT","POST"):
                    if one(c,"SELECT 1 FROM form_connections WHERE workspace_id=? AND workflow_id=?",
                           (wid,identifier)):
                        raise ApiError(409,"This workflow is managed by Form Builder → Connections")
                    try: result=automation.save_draft(c,wid,identifier,self.request_data(),uid)
                    except ValueError as exc:raise ApiError(409,str(exc))
                    return self.send_json({"ok":True,**result})
            if kind=="publish" and method=="POST":
                if one(c,"SELECT 1 FROM form_connections WHERE workspace_id=? AND workflow_id=?",
                       (wid,identifier)):
                    raise ApiError(409,"This workflow is managed by Form Builder → Connections")
                expected=self.request_data().get("expected_version")
                if type(expected) is not int or expected<1:raise ApiError(400,"Expected version is required")
                try:
                    data_setup.enforce_approval(c,wid,identifier,uid)
                    version=automation.publish_draft(c,wid,identifier,uid,expected)
                    data_setup.audit(c,wid,uid,"publish","workflow",identifier,{"version":version})
                except ValueError as exc:raise ApiError(409,str(exc))
                record_activity(c,wid,uid,"published workflow","workflows",identifier,row["name"])
                return self.send_json({"ok":True,"version":version})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/workflows/(\d+)/(versions|rollback|validate|impact)",path)
        if mt:
            identifier=int(mt.group(1))
            row=one(c,"SELECT * FROM workflows WHERE id=?",(identifier,))
            if not row:raise ApiError(404,"Workflow not found")
            wid=row["workspace_id"]
            self.member(c,wid,uid,admin=True)
            kind=mt.group(2)
            if row["archived_at"] is not None and kind!="versions":
                raise ApiError(409,"Archived workflow cannot be modified")
            if kind=="versions" and method=="GET":
                return self.send_json(automation.history(c,wid,identifier))
            if kind=="impact" and method=="POST":
                proposed=automation.readable(row)
                proposed.update(self.request_data())
                try:result=automation.activation_impact(c,wid,proposed,identifier)
                except ValueError as exc:raise ApiError(400,str(exc))
                return self.send_json(result)
            if kind=="validate" and method=="POST":
                proposed=automation.readable(row)
                proposed.update(self.request_data())
                try:result=automation.validate_activation(c,wid,proposed,identifier)
                except ValueError as exc:raise ApiError(400,str(exc))
                return self.send_json(result)
            if kind=="rollback" and method=="POST":
                if data_setup.approval_enabled(c,wid):
                    raise ApiError(409,"Use an approved draft to restore a previous version while approval policy is enabled")
                if one(c,"SELECT 1 FROM form_connections WHERE workspace_id=? AND workflow_id=?",
                       (wid,identifier)):
                    raise ApiError(409,"This workflow is managed by Form Builder → Connections")
                version=self.request_data().get("version")
                if type(version) is not int or version<1:raise ApiError(400,"Invalid version")
                try:restored=automation.rollback(c,wid,identifier,version,uid)
                except ValueError as exc:raise ApiError(400,str(exc))
                record_activity(c,wid,uid,"rolled back workflow","workflows",identifier,row["name"])
                return self.send_json({"ok":True,"id":identifier,"version":restored})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/workflow-run-links",path)
        if mt:
            wid=int(mt.group(1))
            self.member(c,wid,uid,admin=True)
            if method!="GET":raise ApiError(405,"Method not allowed")
            return self.send_json(automation.linked_runs(c,wid))
        mt=re.fullmatch(r"/api/workflows/(\d+)",path)
        if mt:
            identifier=int(mt.group(1))
            row=one(c,"SELECT * FROM workflows WHERE id=?",(identifier,))
            if not row or row["archived_at"] is not None: raise ApiError(404,"Workflow not found")
            wid=row["workspace_id"]
            self.member(c,wid,uid,admin=True)
            if method=="GET": return self.send_json(automation.readable(row))
            if method in ("DELETE","PATCH") and one(c,
                "SELECT 1 FROM form_connections WHERE workspace_id=? AND workflow_id=?",(wid,identifier)):
                raise ApiError(409,"This workflow is managed by Form Builder → Connections")
            if method=="DELETE":
                if any(identifier==a.get("workflow_id") for r in c.execute(
                    "SELECT actions_json FROM workflows WHERE workspace_id=? AND id<>?",(wid,identifier))
                    for a in json.loads(r["actions_json"])):
                    raise ApiError(409,"This workflow is linked from another workflow")
                record_activity(c,wid,uid,"deleted workflow","workflows",identifier,row["name"])
                c.execute("UPDATE workflows SET archived_at=CURRENT_TIMESTAMP,enabled=0 WHERE id=? AND workspace_id=?",(identifier,wid))
                automation.snapshot(c,wid,identifier,uid)
                return self.send_json({"ok":True})
            if method=="PATCH":
                if data_setup.approval_enabled(c,wid):
                    raise ApiError(409,"Direct edits are disabled when workflow approval is required; use Save draft and Publish")
                definition=automation.readable(row)
                definition.update(self.request_data())
                try: definition=automation.validate_activation(c,wid,definition,identifier)["workflow"]
                except ValueError as exc: raise ApiError(400,str(exc))
                automation.save_definition(c,wid,identifier,definition)
                automation.snapshot(c,wid,identifier,uid)
                record_activity(c,wid,uid,"updated workflow","workflows",identifier,definition["name"])
                return self.send_json({"ok":True,"id":identifier})
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/w/(\d+)/(summary|tasks|projects|work-items|events|clients|invoices|members|activity|export|sample)",path)
        if mt:
            wid,requested_kind=int(mt.group(1)),mt.group(2)
            kind="projects" if requested_kind=="work-items" else requested_kind
            self.member(c,wid,uid,write=(method!="GET"),admin=(kind=="members" and method!="GET"))
            if kind=="activity" and method=="GET":
                return self.send_json([dict(r) for r in c.execute("""
                     SELECT a.*,u.name AS actor_name FROM activity a
                     LEFT JOIN users u ON u.id=a.user_id WHERE a.workspace_id=?
                     ORDER BY a.id DESC LIMIT 80""",(wid,)).fetchall()])
            if kind=="export" and method=="GET":
                # Export just this authorized workspace; never reveal other workspaces' data.
                info=one(c,"SELECT id,name,created_at FROM workspaces WHERE id=?",(wid,))
                result={"format":"taskafdy-workspace-v2","exported_at":datetime.now(timezone.utc).isoformat(),
                    "workspace":dict(info)}
                for key in ("projects","tasks","events","clients","invoices","members","activity"):
                    result[key]=self.list_data(c,wid,key) if key!="activity" else [dict(r) for r in c.execute("SELECT * FROM activity WHERE workspace_id=?",(wid,))]
                result["work_items"]=result["projects"] # Friendly alias; historical exports retain projects for compatibility.
                role=self.member(c,wid,uid)
                result["forms"]=forms.list_forms(c,wid,role,uid)
                result["form_submissions"]=[forms.readable_submission(row) for row in
                    c.execute("SELECT * FROM form_submissions WHERE workspace_id=? "+(
                        "ORDER BY id" if role in ("owner","admin") else "AND submitted_by=? ORDER BY id"),
                        (wid,) if role in ("owner","admin") else (wid,uid))]
                result["form_uploads"]=[dict(row) for row in c.execute(
                    "SELECT id,workspace_id,form_id,submitted_by,submission_id,field_id,filename,content_type,file_size,created_at FROM form_uploads WHERE workspace_id=? "+(
                        "ORDER BY id" if role in ("owner","admin") else "AND submitted_by=? ORDER BY id"),
                        (wid,) if role in ("owner","admin") else (wid,uid))]
                result["workflows"]=automation.list_rules(c,wid) if role in ("owner","admin") else []
                result["workflow_runs"]=automation.list_runs(c,wid,200) if role in ("owner","admin") else []
                # Include connector definitions and generated links in authorized JSON exports.
                result["form_connections"]=[dict(r) for r in c.execute(
                    "SELECT form_id,workspace_id,workflow_id,config_json,updated_at FROM form_connections WHERE workspace_id=? ORDER BY form_id",
                    (wid,))] if role in ("owner","admin") else []
                result["form_generated_links"]=[dict(r) for r in c.execute(
                    "SELECT l.* FROM form_generated_links l JOIN form_submissions s ON s.id=l.submission_id "
                    "WHERE l.workspace_id=? "+("ORDER BY l.id" if role in ("owner","admin")
                    else "AND s.submitted_by=? ORDER BY l.id"),
                    (wid,) if role in ("owner","admin") else (wid,uid))]
                result["checklists"]=[dict(r) for r in c.execute("""
                    SELECT ci.* FROM checklist_items ci JOIN tasks t ON ci.task_id=t.id WHERE t.workspace_id=?""",(wid,))]
                result["comments"]=[dict(r) for r in c.execute("""
                    SELECT tc.* FROM task_comments tc JOIN tasks t ON tc.task_id=t.id WHERE t.workspace_id=?""",(wid,))]
                return download_json(self,result,f"taskafdy-workspace-{wid}.json")
            if kind=="sample" and method=="POST":
                if one(c,"SELECT 1 FROM tasks WHERE workspace_id=? LIMIT 1",(wid,)):
                    raise ApiError(409,"Sample data can only be added to an empty workspace")
                from datetime import timedelta
                day=datetime.now().date()
                projects=[]
                for name,color,desc in (
                    ("Website refresh","#009FE3","Plan and deliver the next site iteration"),
                    ("Client onboarding","#0F766E","Keep client work on track"),
                    ("Operations","#F59E0B","Internal work and improvements"),
                ):
                    cur=c.execute("INSERT INTO projects(workspace_id,name,description,color) VALUES(?,?,?,?)",(wid,name,desc,color))
                    projects.append(cur.lastrowid)
                demo=(
                    ("Review landing page",0,"progress","high",0),
                    ("Write onboarding checklist",1,"todo","medium",2),
                    ("Plan the next sprint",0,"backlog","medium",6),
                    ("Send discovery notes",1,"done","low",-1),
                    ("Prepare work handoff",2,"todo","high",1),
                    ("Schedule design review",0,"progress","urgent",0),
                    ("Organize recurring work",2,"backlog","low",8),
                )
                for title,pi,status,priority,offset in demo:
                    cur=c.execute("""INSERT INTO tasks(workspace_id,project_id,title,description,status,priority,due_date,assigned_to,created_by)
                        VALUES(?,?,?,?,?,?,?,?,?)""",(wid,projects[pi],title,"Illustrative example — edit or delete this task",status,priority,
                        (day+timedelta(days=offset)).isoformat(),uid,uid))
                    if title=="Review landing page":
                        task_id=cur.lastrowid
                        for label,done in (("Collect feedback",1),("Check mobile layout",0),("Approve final copy",0)):
                            c.execute("INSERT INTO checklist_items(task_id,label,done) VALUES(?,?,?)",(task_id,label,done))
                record_activity(c,wid,uid,"loaded sample data","workspace",wid,"Demo workspace")
                return self.send_json({"ok":True},201)
            if kind=="summary" and method=="GET":
                def scalar(sql): return one(c,sql,(wid,))[0]
                return self.send_json({
                    "tasks":scalar("SELECT COUNT(*) FROM tasks WHERE workspace_id=?"),
                    "completed":scalar("SELECT COUNT(*) FROM tasks WHERE workspace_id=? AND status='done'"),
                    "in_progress":scalar("SELECT COUNT(*) FROM tasks WHERE workspace_id=? AND status='progress'"),
                    "overdue":scalar("SELECT COUNT(*) FROM tasks WHERE workspace_id=? AND status!='done' AND due_date<date('now','localtime')"),
                    "projects":scalar("SELECT COUNT(*) FROM projects WHERE workspace_id=?"),
                    "work_items":scalar("SELECT COUNT(*) FROM projects WHERE workspace_id=?"),
                    "clients":scalar("SELECT COUNT(*) FROM clients WHERE workspace_id=?"),
                    "invoices":scalar("SELECT COUNT(*) FROM invoices WHERE workspace_id=?"),
                    "unpaid_cents":scalar("SELECT COALESCE(SUM(total_cents),0) FROM invoices WHERE workspace_id=? AND status='unpaid'"),
                    "due_today":scalar("SELECT COUNT(*) FROM tasks WHERE workspace_id=? AND status!='done' AND due_date=date('now','localtime')"),
                    "due_this_week":scalar("SELECT COUNT(*) FROM tasks WHERE workspace_id=? AND status!='done' AND due_date BETWEEN date('now','localtime') AND date('now','localtime','+7 days')")
                })
            if kind in ("sample","activity","export"):
                raise ApiError(405,"Method not allowed")
            if method=="GET":
                records=self.list_data(c,wid,kind)
                if kind=="tasks":
                    scope=self.query.get("scope",["all"])[0]
                    if scope not in ("all","mine","unassigned"):
                        raise ApiError(400,"Invalid task scope")
                    if scope=="mine": records=[r for r in records if r["assigned_to"]==uid]
                    if scope=="unassigned": records=[r for r in records if r["assigned_to"] is None]
                return self.send_json(records)
            if method=="POST":
                d=self.request_data()
                if kind=="projects":
                    cur=c.execute("INSERT INTO projects(workspace_id,name,description,color) VALUES(?,?,?,?)",
                                  (wid,required_str(d,"name",120),optional_str(d,"description",1000),self.color(d.get("color","#009FE3"))))
                elif kind=="tasks":
                    vals=self.task_fields(c,wid,d)
                    cur=c.execute("""INSERT INTO tasks(workspace_id,project_id,title,description,status,priority,due_date,assigned_to,created_by)
                        VALUES(?,?,?,?,?,?,?,?,?)""",(wid,*vals,uid))
                elif kind=="events":
                    title=required_str(d,"title",180)
                    start=timestamp_field(d,"start_at")
                    end=timestamp_field(d,"end_at")
                    if end<start: raise ApiError(400,"End must be after start")
                    cur=c.execute("INSERT INTO events(workspace_id,title,start_at,end_at,notes) VALUES(?,?,?,?,?)",
                                  (wid,title,start,end,optional_str(d,"notes",1000)))
                elif kind=="clients":
                    cur=c.execute("INSERT INTO clients(workspace_id,name,email,address) VALUES(?,?,?,?)",
                                  (wid,required_str(d,"name",160),optional_str(d,"email",254),optional_str(d,"address",500)))
                elif kind=="invoices":
                    client_id=nullable_int(d.get("client_id"))
                    check_ref(c,"clients",wid,client_id)
                    if client_id is None: raise ApiError(400,"Select a client")
                    issued=date_field(d,"issued_on",False)
                    due=date_field(d,"due_on",False)
                    if due<issued: raise ApiError(400,"Due date cannot precede issue date")
                    currency=d.get("currency","EUR")
                    if currency not in ALLOWED_CURRENCIES: raise ApiError(400,"Unsupported currency")
                    lines,total=invoice_lines(d)
                    # SQLite single writer ensures unique numbering, even with concurrent requests.
                    c.execute("UPDATE workspaces SET invoice_seq=invoice_seq+1 WHERE id=?",(wid,))
                    seq=one(c,"SELECT invoice_seq FROM workspaces WHERE id=?",(wid,))[0]
                    cur=c.execute("""INSERT INTO invoices(workspace_id,client_id,invoice_number,issued_on,due_on,currency,notes,items_json,total_cents)
                       VALUES(?,?,?,?,?,?,?,?,?)""",(wid,client_id,f"INV-{seq:05d}",issued,due,currency,
                       optional_str(d,"notes",500),json.dumps(lines),total))
                elif kind=="members":
                    email=required_str(d,"email",254).lower()
                    role=d.get("role","member")
                    if role not in ("member","admin","viewer"): raise ApiError(400,"Invalid role")
                    user=one(c,"SELECT id FROM users WHERE email=?",(email,))
                    if not user: raise ApiError(404,"That user must register locally first")
                    cur=c.execute("INSERT INTO members(workspace_id,user_id,role) VALUES(?,?,?)",(wid,user["id"],role))
                else: raise ApiError(405,"Method not allowed")
                if kind=="tasks": dispatch_event(c,wid,"task_created",cur.lastrowid,uid)
                if kind=="projects": dispatch_event(c,wid,"work_item_created",cur.lastrowid,uid)
                if kind in ("tasks","projects","events","clients","invoices"):
                    action_name={"tasks":"created task","projects":"created work item" if requested_kind=="work-items" else "created project","events":"scheduled event","clients":"added client","invoices":"created invoice"}[kind]
                    label=d.get("title") or d.get("name") or (f"Invoice #{seq:05d}" if kind=="invoices" else "")
                    record_activity(c,wid,uid,action_name,kind,cur.lastrowid,label)
                return self.send_json({"ok":True,"id":cur.lastrowid},201)
            raise ApiError(405,"Method not allowed")
        # Membership lifecycle: modifications are workspace-admin only, and owner roles are protected.
        mt=re.fullmatch(r"/api/w/(\d+)/members/(\d+)",path)
        if mt:
            wid,target=int(mt.group(1)),int(mt.group(2))
            actor_role=self.member(c,wid,uid,admin=True)
            record=one(c,"SELECT role FROM members WHERE workspace_id=? AND user_id=?",(wid,target))
            if not record: raise ApiError(404,"Member not found")
            previous_role=record["role"]
            if method not in ("PATCH","DELETE"): raise ApiError(405,"Method not allowed")
            if previous_role in ("admin","owner") and actor_role!="owner":
                raise ApiError(403,"Only owners can change administrators")
            if target==uid: raise ApiError(409,"To protect your access, another owner must change your membership")
            if previous_role=="owner" and one(c,
                "SELECT COUNT(*) FROM members WHERE workspace_id=? AND role='owner'",(wid,))[0]<=1:
                raise ApiError(409,"A workspace must retain at least one owner")
            if method=="PATCH":
                payload=self.request_data()
                role=payload.get("role")
                if role not in ("owner","admin","member","viewer"):
                    raise ApiError(400,"Choose a valid workspace role")
                if role in ("owner","admin") and actor_role!="owner":
                    raise ApiError(403,"Only owners may grant admin or owner roles")
                c.execute("UPDATE members SET role=? WHERE workspace_id=? AND user_id=?",(role,wid,target))
                record_activity(c,wid,uid,"changed team role","members",target,role)
                return self.send_json({"ok":True,"id":target,"role":role})
            # Leave historical task ownership auditable through activity, but clear invalid assignments.
            for fc in c.execute("SELECT config_json FROM form_connections WHERE workspace_id=?",(wid,)):
                config=json.loads(fc["config_json"])
                task_map=config.get("task",{})
                if (task_map.get("assignee_mode")=="fixed" and task_map.get("assignee_id")==target or
                    target in task_map.get("assignee_map",{}).values()):
                    raise ApiError(409,"Reassign this member in Form Workflows before removing them")
            for wf in c.execute("SELECT actions_json FROM workflows WHERE workspace_id=?",(wid,)):
                for action in json.loads(wf["actions_json"]):
                    if action.get("type")=="assign_task" and action.get("user_id")==target:
                        raise ApiError(409,"Reassign this member in Workflow Builder before removing them")
            c.execute("UPDATE tasks SET assigned_to=NULL WHERE workspace_id=? AND assigned_to=?",(wid,target))
            c.execute("DELETE FROM members WHERE workspace_id=? AND user_id=?",(wid,target))
            record_activity(c,wid,uid,"removed team member","members",target,"Access revoked")
            return self.send_json({"ok":True,"id":target})
        mt=re.fullmatch(r"/api/tasks/(\d+)/(checklist|comments)(?:/(\d+))?",path)
        if mt:
            task_id,kind,item_id=int(mt.group(1)),mt.group(2),int(mt.group(3)) if mt.group(3) else None
            task=one(c,"SELECT id,workspace_id,title FROM tasks WHERE id=?",(task_id,))
            if not task: raise ApiError(404,"Task not found")
            ws=task["workspace_id"]
            role=self.member(c,ws,uid,write=method!="GET")
            table="checklist_items" if kind=="checklist" else "task_comments"
            if item_id is not None:
                item=one(c,f"SELECT * FROM {table} WHERE id=? AND task_id=?",(item_id,task_id))
                if not item: raise ApiError(404,"Item not found")
                if method=="DELETE":
                    if kind=="comments" and item["user_id"]!=uid and role not in ("owner","admin"):
                        raise ApiError(403,"Only the author or an admin can delete this comment")
                    c.execute(f"DELETE FROM {table} WHERE id=? AND task_id=?",(item_id,task_id))
                    return self.send_json({"ok":True})
                if method=="PATCH" and kind=="checklist":
                    d=self.request_data()
                    if type(d.get("done")) is not bool: raise ApiError(400,"Done must be true or false")
                    c.execute("UPDATE checklist_items SET done=? WHERE id=? AND task_id=?",(int(d["done"]),item_id,task_id))
                    return self.send_json({"ok":True})
                raise ApiError(405,"Method not allowed")
            if method=="GET":
                if kind=="checklist":
                    return self.send_json([dict(r) for r in c.execute(
                        "SELECT * FROM checklist_items WHERE task_id=? ORDER BY id",(task_id,))])
                return self.send_json([dict(r) for r in c.execute("""
                    SELECT tc.*,u.name AS author FROM task_comments tc
                    JOIN users u ON u.id=tc.user_id WHERE tc.task_id=? ORDER BY tc.id""",(task_id,))])
            if method=="POST":
                d=self.request_data()
                if kind=="checklist":
                    label=required_str(d,"label",200)
                    cur=c.execute("INSERT INTO checklist_items(task_id,label) VALUES(?,?)",(task_id,label))
                else:
                    body=required_str(d,"body",2000)
                    cur=c.execute("INSERT INTO task_comments(task_id,user_id,body) VALUES(?,?,?)",(task_id,uid,body))
                    record_activity(c,ws,uid,"commented on task","tasks",task_id,task["title"])
                return self.send_json({"ok":True,"id":cur.lastrowid},201)
            raise ApiError(405,"Method not allowed")
        mt=re.fullmatch(r"/api/(tasks|projects|work-items|events|clients|invoices)/(\d+)(/pdf|/send)?",path)
        if mt:
            requested_kind,identifier,suffix=mt.group(1),int(mt.group(2)),mt.group(3)
            kind="projects" if requested_kind=="work-items" else requested_kind
            row=one(c,f"SELECT * FROM {kind} WHERE id=?",(identifier,))
            if not row: raise ApiError(404,"Record not found")
            wid=row["workspace_id"]
            self.member(c,wid,uid,write=(method!="GET"))
            if suffix=="/pdf" and kind=="invoices" and method=="GET":
                client=one(c,"SELECT * FROM clients WHERE id=? AND workspace_id=?",(row["client_id"],wid))
                ws=one(c,"SELECT name FROM workspaces WHERE id=?",(wid,))
                contents=make_pdf(ws,client,row)
                self.send_response(200)
                self.send_header("Content-Type","application/pdf")
                self.send_header("Content-Disposition",f'attachment; filename="{row["invoice_number"]}.pdf"')
                self.send_header("Content-Length",str(len(contents)))
                self.send_header("Cache-Control","no-store")
                self.security_headers()
                self.end_headers()
                self.wfile.write(contents)
                return
            if suffix=="/send" and kind=="invoices" and method=="POST":
                return self.send_invoice(c,row)
            if suffix: raise ApiError(405,"Method not allowed")
            if method=="GET":
                result=as_dict(row)
                if kind=="tasks":
                    result["work_item_id"]=result["project_id"]
                    result["process"]=processes.task_context(c,wid,identifier)
                if kind in ("tasks","projects","events"):
                    key={"tasks":"task","projects":"work_item","events":"event"}[kind]
                    source=connections.source_for(c,wid,key,identifier)
                    if source:
                        result["source_submission_id"]=source["submission_id"]
                        result["source_submitted_by"]=source["submitted_by"]
                return self.send_json(result)
            if method=="DELETE":
                if kind=="tasks" and processes.is_bound(c,wid,identifier):
                    raise ApiError(409,"Task is linked to a process; preserve its history")
                record_activity(c,wid,uid,"deleted "+("work item" if requested_kind=="work-items" else kind[:-1]),kind,identifier,row["title"] if kind in ("tasks","events") else row["name"] if kind in ("projects","clients") else row["invoice_number"])
                c.execute(f"DELETE FROM {kind} WHERE id=? AND workspace_id=?",(identifier,wid))
                return self.send_json({"ok":True})
            if method=="PATCH":
                d=self.request_data()
                if kind=="tasks":
                    vals=self.task_fields(c,wid,d,row)
                    try:
                        execution.bound_task_guard(c,wid,identifier,row["status"],vals[3],row["assigned_to"],vals[6])
                    except FileExistsError as exc:
                        raise ApiError(409,str(exc))
                    expected=d.get("expected_task")
                    if expected is not None:
                        # Atomic optimistic precondition for board moves. This compares
                        # all mutable fields, not updated_at (which has second precision).
                        names=("project_id","title","description","status","priority","due_date","assigned_to")
                        if not isinstance(expected,dict) or not all(k in expected for k in names):
                            raise ApiError(400,"Complete expected task snapshot is required")
                        changed=c.execute("""UPDATE tasks SET project_id=?,title=?,description=?,
                          status=?,priority=?,due_date=?,assigned_to=?,updated_at=CURRENT_TIMESTAMP
                          WHERE id=? AND workspace_id=? AND project_id IS ? AND title IS ?
                          AND description IS ? AND status IS ? AND priority IS ?
                          AND due_date IS ? AND assigned_to IS ?""",
                          (*vals,identifier,wid,*(expected[k] for k in names))).rowcount
                        if changed!=1:
                            raise ApiError(409,"Task changed elsewhere; refresh and retry")
                    else:
                        # Preserve legacy unconditional PATCH for existing API consumers.
                        c.execute("""UPDATE tasks SET project_id=?,title=?,description=?,status=?,priority=?,due_date=?,assigned_to=?,updated_at=CURRENT_TIMESTAMP
                          WHERE id=? AND workspace_id=?""",(*vals,identifier,wid))
                    if vals[3]!=row["status"]:
                        dispatch_event(c,wid,"task_status_changed",identifier,uid)
                    if vals[4]!=row["priority"]:
                        dispatch_event(c,wid,"task_priority_changed",identifier,uid)
                elif kind=="projects":
                    c.execute("UPDATE projects SET name=?,description=?,color=? WHERE id=? AND workspace_id=?",
                              (required_str(d,"name",120),optional_str(d,"description",1000),self.color(d.get("color","#009FE3")),identifier,wid))
                elif kind=="clients":
                    c.execute("UPDATE clients SET name=?,email=?,address=? WHERE id=? AND workspace_id=?",
                              (required_str(d,"name",160),optional_str(d,"email",254),optional_str(d,"address",500),identifier,wid))
                elif kind=="events":
                    start=timestamp_field(d,"start_at");end=timestamp_field(d,"end_at")
                    if end<start: raise ApiError(400,"End must be after start")
                    c.execute("UPDATE events SET title=?,start_at=?,end_at=?,notes=? WHERE id=? AND workspace_id=?",
                              (required_str(d,"title",180),start,end,optional_str(d,"notes",1000),identifier,wid))
                elif kind=="invoices":
                    status=d.get("status")
                    if status not in ("paid","unpaid"): raise ApiError(400,"Status must be paid or unpaid")
                    c.execute("UPDATE invoices SET status=? WHERE id=? AND workspace_id=?",(status,identifier,wid))
                    if status=="paid" and row["status"]!="paid":
                        dispatch_event(c,wid,"invoice_paid",identifier,uid)
                record_activity(c,wid,uid,"updated "+("work item" if requested_kind=="work-items" else kind[:-1]),kind,identifier,
                    d.get("title") or d.get("name") or (row["invoice_number"] if kind=="invoices" else ""))
                return self.send_json({"ok":True})
            raise ApiError(405,"Method not allowed")
        raise ApiError(404,"Route not found")
    def workspaces(self,c,uid):
        return [dict(r) for r in c.execute("""SELECT w.id,w.name,m.role FROM workspaces w JOIN members m ON w.id=m.workspace_id
             WHERE m.user_id=? ORDER BY w.id""",(uid,))]
    def color(self,raw):
        if not isinstance(raw,str) or not re.fullmatch(r"#[A-Fa-f0-9]{6}",raw):
            raise ApiError(400,"Invalid work item color")
        return raw
    def task_fields(self,c,wid,d,existing=None):
        pid=nullable_int(d.get("work_item_id",d.get("project_id",existing["project_id"] if existing else None)))
        assignee=nullable_int(d.get("assigned_to",existing["assigned_to"] if existing else None))
        check_ref(c,"projects",wid,pid)
        if assignee and not one(c,"SELECT 1 FROM members WHERE workspace_id=? AND user_id=?",(wid,assignee)):
            raise ApiError(400,"Assignee must be a workspace member")
        title=required_str(d,"title",180)
        description=optional_str(d,"description",5000)
        status=d.get("status",existing["status"] if existing else "todo")
        if status not in VALID_STATUSES: raise ApiError(400,"Invalid task status")
        priority=d.get("priority","medium")
        if priority not in PRIORITIES: raise ApiError(400,"Invalid priority")
        due=date_field(d,"due_date",True)
        return (pid,title,description,status,priority,due,assignee)
    def send_invoice(self,c,inv):
        host=os.getenv("TASKAFDY_SMTP_HOST","").strip()
        username=os.getenv("TASKAFDY_SMTP_USER","").strip()
        password=os.getenv("TASKAFDY_SMTP_PASSWORD","")
        sender=os.getenv("TASKAFDY_SMTP_FROM","").strip()
        if not (host and sender): raise ApiError(400,"SMTP is not configured; see SMTP_SETUP.md")
        client=one(c,"SELECT * FROM clients WHERE id=? AND workspace_id=?",(inv["client_id"],inv["workspace_id"]))
        ws=one(c,"SELECT * FROM workspaces WHERE id=?",(inv["workspace_id"],))
        if not client["email"]: raise ApiError(400,"Add a client email address")
        if ("\\r" in sender or "\\n" in sender or "@" not in sender or
            "\\r" in client["email"] or "\\n" in client["email"] or "@" not in client["email"]):
            raise ApiError(400,"Email addresses are invalid")
        msg=EmailMessage()
        msg["Subject"]=f"{ws['name']} - Invoice {inv['invoice_number']}"
        msg["From"]=sender
        msg["To"]=client["email"]
        msg.set_content(f"Hello {client['name']},\\n\\nPlease find attached invoice {inv['invoice_number']} "
                        f"for {inv['currency']} {inv['total_cents']/100:,.2f}, due {inv['due_on']}.\\n\\n"
                        f"Thank you,\\n{ws['name']}")
        msg.add_attachment(make_pdf(ws,client,inv),maintype="application",subtype="pdf",
                           filename=f"{inv['invoice_number']}.pdf")
        security=os.getenv("TASKAFDY_SMTP_SECURITY","").strip().lower()
        try:
            port=int(os.getenv("TASKAFDY_SMTP_PORT","465" if security!="starttls" else "587"))
        except ValueError:
            raise ApiError(400,"SMTP port must be a number")
        if not 1<=port<=65535: raise ApiError(400,"SMTP port must be between 1 and 65535")
        if not security: security="starttls" if port==587 else "ssl"
        if security not in ("ssl","starttls","plain"):
            raise ApiError(400,"Invalid SMTP security mode")
        if security=="plain" and host not in ("localhost","127.0.0.1","::1"):
            raise ApiError(400,"Unencrypted SMTP is only permitted for a local test server")
        if security=="plain" and username:
            raise ApiError(400,"SMTP authentication requires TLS")
        try:
            if security=="ssl":
                with smtplib.SMTP_SSL(host,port,timeout=15,context=ssl.create_default_context()) as smtp:
                    if username: smtp.login(username,password)
                    smtp.send_message(msg)
            else:
                with smtplib.SMTP(host,port,timeout=15) as smtp:
                    if security=="starttls":
                        smtp.ehlo()
                        smtp.starttls(context=ssl.create_default_context())
                        smtp.ehlo()
                        if username: smtp.login(username,password)
                    smtp.send_message(msg)
        except (OSError,smtplib.SMTPException,TimeoutError) as exc:
            print("Invoice SMTP delivery failed:",type(exc).__name__,flush=True)
            raise ApiError(502,"Email could not be delivered. Check SMTP settings and try again.")
        c.execute("UPDATE invoices SET sent_at=CURRENT_TIMESTAMP WHERE id=?",(inv["id"],))
        record_activity(c,inv["workspace_id"],None,"sent invoice","invoices",inv["id"],inv["invoice_number"])
        return self.send_json({"ok":True,"sent_to":client["email"]})


def start_workflow_scheduler(interval_seconds=60):
    """Start the shared due-today worker for both standard and one-click launches.

    It checks immediately, then at the requested interval while the process is
    running. The database keeps the once-per-rule/task/day execution guarantee.
    Returns (stop_event, thread) so callers can cleanly stop the worker.
    """
    if interval_seconds <= 0:
        raise ValueError("Scheduler interval must be positive")
    stop_event=threading.Event()
    def scheduler_loop():
        while not stop_event.is_set():
            try:
                with closing(db()) as c:
                    durable_queue.enqueue_due(c)
                    alerts.escalate_due(c)
                    c.commit()
                for _ in range(100):
                    if not durable_queue.process_next(db):break
                for _ in range(10):
                    if not external_integrations.process_next_outgoing(db):break
                # Scheduled imports use validated source configs and read-only adapters.
                with closing(db()) as integration_db:
                    now=int(time.time())
                    sources=integration_db.execute("""SELECT id,workspace_id,interval_minutes
                      FROM integration_sources WHERE enabled=1 AND interval_minutes>0
                      AND next_run_at<=? ORDER BY next_run_at,id LIMIT 5""",(now,)).fetchall()
                    for source in sources:
                        integration_db.execute("""UPDATE integration_sources SET next_run_at=?
                           WHERE id=?""",(now+source["interval_minutes"]*60,source["id"]))
                    integration_db.commit()
                for source in sources:
                    with closing(db()) as integration_db:
                        external_integrations.run_source(integration_db,source["workspace_id"],source["id"])
                        integration_db.commit()
                # Optional outbound sync; credentials remain in the server environment.
                if os.getenv("TASKAFDY_GRAPH_SYNC_AUTO")=="1" and m365_auth.configured():
                    with closing(db()) as syncdb:
                        for row in syncdb.execute("SELECT DISTINCT workspace_id FROM m365_connections WHERE enabled=1").fetchall():
                            m365_connector.sync_workspace(syncdb,row["workspace_id"],max_items=10)
                            syncdb.commit()
                # Two-way synchronization is deliberately opt-in, and never runs offline.
                if os.getenv("TASKAFDY_GRAPH_MIRROR_AUTO")=="1" and m365_auth.configured():
                    with closing(db()) as syncdb:
                        mirrors=syncdb.execute("""SELECT id,workspace_id FROM m365_mirrors
                            WHERE enabled=1 ORDER BY id LIMIT 5""").fetchall()
                    for mirror in mirrors:
                        with closing(db()) as syncdb:
                            try:
                                m365_mirrors.sync_mirror(syncdb,mirror["workspace_id"],mirror["id"])
                            except ValueError as exc:
                                print("Microsoft 365 mirror skipped:",str(exc)[:160],flush=True)
                    if os.getenv("TASKAFDY_GRAPH_FORM_MIRROR_AUTO")=="1":
                        with closing(db()) as syncdb:
                            form_mirrors=syncdb.execute("""SELECT id,workspace_id FROM m365_form_mirrors
                                WHERE enabled=1 ORDER BY id LIMIT 5""").fetchall()
                        for mirror in form_mirrors:
                            with closing(db()) as syncdb:
                                try:
                                    m365_form_mirrors.sync_mirror(syncdb,mirror["workspace_id"],mirror["id"])
                                except ValueError as exc:
                                    print("Microsoft 365 form sync skipped:",str(exc)[:160],flush=True)
            except Exception as exc:
                print("Workflow scheduler error:",repr(exc),flush=True)
            stop_event.wait(interval_seconds)
    thread=threading.Thread(target=scheduler_loop,name="taskafdy-workflows",daemon=True)
    thread.start()
    return stop_event,thread

def main():
    parser=argparse.ArgumentParser(description="TaskAFDY local server")
    parser.add_argument("--host",default="127.0.0.1",help="Bind address (default: localhost only)")
    parser.add_argument("--port",type=int,default=8000)
    args=parser.parse_args()
    init_db()
    server=ThreadingHTTPServer((args.host,args.port),Handler)
    stop_scheduler,scheduler=start_workflow_scheduler()
    print(f"TaskAFDY running at http://{args.host}:{args.port} — database: {DB_PATH}",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nShutting down")
    finally:
        stop_scheduler.set()
        scheduler.join(timeout=2)
        scheduler.join(timeout=2)
        server.server_close()

if __name__=="__main__": main()
