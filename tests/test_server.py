"""Integration tests for TaskAFDY local server (stdlib unittest)."""
import http.cookiejar
import importlib.util
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("taskafdy_server",ROOT/"server.py")
server=importlib.util.module_from_spec(spec);spec.loader.exec_module(server)

class TestTaskAFDY(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        server.DB_PATH=Path(cls.temp.name)/"taskafdy.sqlite3"
        server.init_db()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.port=cls.http.server_address[1]
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.temp.cleanup()

    def setUp(self):
        self.jar=http.cookiejar.CookieJar()
        self.opener=build_opener(HTTPCookieProcessor(self.jar))
        self.csrf=""
        self.base=f"http://127.0.0.1:{self.port}"

    def req(self,path,method="GET",data=None,fail=None):
        body=json.dumps(data or {}).encode() if method!="GET" else None
        headers={"Content-Type":"application/json"}
        if method!="GET": headers["X-CSRF-Token"]=self.csrf
        req=Request(self.base+path,data=body,method=method,headers=headers)
        try:
            with self.opener.open(req,timeout=5) as response:
                b=response.read()
                if response.headers.get("Content-Type","").startswith("application/pdf"):return b
                return json.loads(b)
        except HTTPError as e:
            if fail is not None:
                self.assertEqual(e.code,fail)
                return json.loads(e.read())
            raise

    def signup(self,email):
        obj=self.req("/api/auth/register","POST",{"name":"Local Tester","email":email,"password":"passphrase123"})
        self.csrf=obj["csrf"]
        return obj["workspaces"][0]["id"]

    def test_full_local_workflow_and_separation(self):
        import secrets
        email=f"tester{secrets.token_hex(5)}@example.com"
        ws=self.signup(email)
        self.assertEqual(self.req("/api/me")["user"]["email"],email)
        project=self.req(f"/api/w/{ws}/projects","POST",{"name":"Website","description":"A project","color":"#6655aa"})["id"]
        task=self.req(f"/api/w/{ws}/tasks","POST",{"title":"Prepare homepage","project_id":project,"status":"todo","priority":"high","due_date":"2026-11-20"})["id"]
        self.assertEqual(self.req(f"/api/w/{ws}/summary")["tasks"],1)
        self.req(f"/api/tasks/{task}","PATCH",{"title":"Prepare homepage","project_id":project,"description":"","status":"done","priority":"high","due_date":"2026-11-20","assigned_to":""})
        self.assertEqual(self.req(f"/api/w/{ws}/summary")["completed"],1)
        event=self.req(f"/api/w/{ws}/events","POST",{"title":"Planning","start_at":"2026-11-20T09:00","end_at":"2026-11-20T10:00","notes":"Office"})["id"]
        self.assertEqual(len(self.req(f"/api/w/{ws}/events")),1)
        client=self.req(f"/api/w/{ws}/clients","POST",{"name":"Acme Studio","email":"acme@example.com","address":"123 Example Road"})["id"]
        invoice=self.req(f"/api/w/{ws}/invoices","POST",{"client_id":client,"issued_on":"2026-11-20","due_on":"2026-12-04","currency":"EUR",
                  "items":[{"description":"Design work","qty":"2","unit_price":"125.50"},{"description":"Review","qty":1,"unit_price":"50.00"}]})["id"]
        invoices=self.req(f"/api/w/{ws}/invoices")
        inv=next(x for x in invoices if x["id"]==invoice)
        self.assertEqual(inv["total_cents"],30100)
        self.assertEqual(inv["invoice_number"],"INV-00001")
        pdf=self.req(f"/api/invoices/{invoice}/pdf")
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertTrue(pdf.endswith(b"%%EOF"))
        self.req(f"/api/invoices/{invoice}","PATCH",{"status":"paid"})
        self.assertEqual(self.req(f"/api/w/{ws}/invoices")[0]["status"],"paid")
        # Second user cannot read another user's resources, even knowing IDs.
        other=TestTaskAFDY()
        other.setUp()
        other.base=self.base
        other.signup("second"+secrets.token_hex(5)+"@example.com")
        self.assertIn("not found",other.req(f"/api/w/{ws}/tasks",fail=404)["error"].lower())
        self.assertEqual(other.req(f"/api/invoices/{invoice}/pdf",fail=404)["error"],"Workspace not found")
        # Members can be added after local signup.
        second_email=other.req("/api/me")["user"]["email"]
        self.req(f"/api/w/{ws}/members","POST",{"email":second_email,"role":"viewer"})
        self.assertEqual(len(other.req(f"/api/w/{ws}/tasks")),1)
        self.assertEqual(other.req(f"/api/w/{ws}/tasks","POST",{"title":"Not allowed"},fail=403)["error"],"Read-only workspace")
        self.assertEqual(self.req(f"/api/w/{ws}/summary")["projects"],1)
        self.req(f"/api/events/{event}","DELETE")
        self.assertEqual(len(self.req(f"/api/w/{ws}/events")),0)

    def test_studio_features_and_workspace_boundaries(self):
        import secrets
        email="studio"+secrets.token_hex(5)+"@example.com"
        ws=self.signup(email)
        # Optional example content is explicit and cannot duplicate an active workspace.
        self.assertEqual(self.req(f"/api/w/{ws}/sample","POST")["ok"],True)
        tasks=self.req(f"/api/w/{ws}/tasks")
        self.assertEqual(len(tasks),7)
        self.assertEqual(self.req(f"/api/w/{ws}/sample","POST",fail=409)["error"],
                         "Sample data can only be added to an empty workspace")
        tid=next(t["id"] for t in tasks if t["title"]=="Review landing page")
        checklist=self.req(f"/api/tasks/{tid}/checklist")
        self.assertEqual(len(checklist),3)
        checked=checklist[0]
        self.assertEqual(self.req(f"/api/tasks/{tid}/checklist/{checked['id']}","PATCH",{"done":False})["ok"],True)
        self.assertEqual(self.req(f"/api/tasks/{tid}/checklist")[0]["done"],0)
        self.assertEqual(self.req(f"/api/tasks/{tid}/checklist/{checked['id']}","PATCH",{"done":"true"},fail=400)["error"],
                         "Done must be true or false")
        comment=self.req(f"/api/tasks/{tid}/comments","POST",{"body":"Reviewed the design."})["id"]
        self.assertEqual(self.req(f"/api/tasks/{tid}/comments")[0]["body"],"Reviewed the design.")
        history=self.req(f"/api/w/{ws}/activity")
        self.assertGreaterEqual(len(history),2)
        archive=self.req(f"/api/w/{ws}/export")
        self.assertEqual(archive["format"],"taskafdy-workspace-v2")
        self.assertEqual(archive["workspace"]["id"],ws)
        self.assertEqual(len(archive["tasks"]),7)
        self.assertEqual(len(archive["comments"]),1)
        other=TestTaskAFDY()
        other.setUp()
        other.base=self.base
        other.signup("foreign"+secrets.token_hex(5)+"@example.com")
        self.assertEqual(other.req(f"/api/tasks/{tid}/comments",fail=404)["error"],"Workspace not found")
        self.assertEqual(other.req(f"/api/w/{ws}/export",fail=404)["error"],"Workspace not found")
        self.assertEqual(other.req(f"/api/tasks/{tid}/checklist","POST",{"label":"Intrusion"},fail=404)["error"],
                         "Workspace not found")
        self.assertEqual(self.req(f"/api/tasks/{tid}/comments/{comment}","DELETE")["ok"],True)
        self.assertEqual(len(self.req(f"/api/tasks/{tid}/comments")),0)

    def test_work_item_flow_and_legacy_compatibility(self):
        """Work items are first-class API resources without losing legacy project data."""
        import secrets
        ws=self.signup("work"+secrets.token_hex(5)+"@example.com")
        result=self.req(f"/api/w/{ws}/work-items","POST",{
            "name":"Client delivery","description":"Handle a client request","color":"#009FE3"})
        work_id=result["id"]
        items=self.req(f"/api/w/{ws}/work-items")
        self.assertEqual(items[0]["id"],work_id)
        self.assertEqual(items[0]["name"],"Client delivery")
        self.assertEqual(self.req(f"/api/w/{ws}/projects")[0]["id"],work_id)
        self.assertEqual(self.req(f"/api/w/{ws}/summary")["work_items"],1)
        new_task=self.req(f"/api/w/{ws}/tasks","POST",{
            "title":"Confirm requirements","work_item_id":work_id,
            "status":"todo","priority":"medium"})["id"]
        tasks=self.req(f"/api/w/{ws}/tasks")
        self.assertEqual(tasks[0]["work_item_id"],work_id)
        self.assertEqual(tasks[0]["work_item_name"],"Client delivery")
        self.assertEqual(tasks[0]["project_id"],work_id)
        self.req(f"/api/work-items/{work_id}","PATCH",{
            "name":"Client delivery updated","description":"New details","color":"#007BB8"})
        self.assertEqual(self.req(f"/api/w/{ws}/work-items")[0]["name"],"Client delivery updated")
        self.assertEqual(self.req(f"/api/w/{ws}/tasks")[0]["work_item_name"],"Client delivery updated")
        self.assertEqual(self.req(f"/api/w/{ws}/activity")[0]["action"],"updated work item")
        self.req(f"/api/tasks/{new_task}","PATCH",{
            "title":"Confirm requirements","work_item_id":work_id,"status":"done",
            "priority":"medium","description":"","due_date":"","assigned_to":""})
        self.assertEqual(self.req(f"/api/w/{ws}/summary")["completed"],1)
        other=TestTaskAFDY()
        other.setUp()
        other.base=self.base
        other.signup("otherwork"+secrets.token_hex(5)+"@example.com")
        self.assertEqual(other.req(f"/api/work-items/{work_id}",fail=404)["error"],"Workspace not found")
        self.assertEqual(other.req(f"/api/w/{ws}/work-items",fail=404)["error"],"Workspace not found")
        self.req(f"/api/work-items/{work_id}","DELETE")
        self.assertIsNone(self.req(f"/api/w/{ws}/tasks")[0]["work_item_id"])
        self.assertEqual(self.req(f"/api/w/{ws}/summary")["work_items"],0)

    def test_bad_inputs_and_csrf(self):
        import secrets
        ws=self.signup("verify"+secrets.token_hex(5)+"@example.com")
        self.assertEqual(self.req(f"/api/w/{ws}/tasks","POST",{"title":"","status":"todo"},fail=400)["error"],"Title is required")
        self.assertEqual(self.req(f"/api/w/{ws}/invoices","POST",{"client_id":42},fail=400)["error"],"Record does not belong to this workspace")
        saved_csrf=self.csrf
        self.csrf="wrong"
        self.assertEqual(self.req(f"/api/w/{ws}/projects","POST",{"name":"Forbidden"},fail=403)["error"],"Session validation failed; refresh and try again")
        self.csrf=saved_csrf

if __name__=="__main__": unittest.main()
