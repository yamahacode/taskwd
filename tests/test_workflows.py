"""Integration tests for the admin-only local workflow engine."""
import http.cookiejar
import importlib.util
import json
import secrets
import tempfile
import threading
import unittest
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("taskafdy_workflow_server",ROOT/"server.py")
server=importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)

class TestWorkflows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        server.DB_PATH=Path(cls.tmp.name)/"data.sqlite3"
        server.init_db()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
        cls.base=f"http://127.0.0.1:{cls.http.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join(timeout=10)
        if cls.thread.is_alive():
            raise RuntimeError('Test HTTP server did not terminate')
        cls.tmp.cleanup()

    def setUp(self):
        self.opener=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf=""
        self.ws=self.signup()

    def request(self,path,method="GET",data=None,fail=None):
        b=json.dumps(data if data is not None else {}).encode() if method!="GET" else None
        req=Request(self.base+path,data=b,method=method,headers={
            "Content-Type":"application/json",
            "X-CSRF-Token":self.csrf,
        })
        try:
            with self.opener.open(req,timeout=10) as r:
                if r.headers.get("Content-Type","").startswith("application/pdf"):return r.read()
                return json.loads(r.read())
        except HTTPError as e:
            if fail is None:raise
            self.assertEqual(e.code,fail,e.read().decode())
            return json.loads(e.read() or b'{}') if False else {"code":e.code}

    def signup(self):
        key=secrets.token_hex(6)
        data=self.request("/api/auth/register","POST",{
            "name":"Automation Tester","email":f"autotest-{key}@example.com","password":"password123"
        })
        self.csrf=data["csrf"]
        return data["workspaces"][0]["id"]

    def flow(self,trigger="task_created",conditions=None,actions=None,enabled=True):
        return {"name":"Routing rule","description":"Created in tests","trigger":trigger,
                "conditions":conditions if conditions is not None else [],
                "actions":actions if actions is not None else [{"type":"set_priority","value":"urgent"}],
                "enabled":enabled}

    def task(self,**kwargs):
        return self.request(f"/api/w/{self.ws}/tasks","POST",{"title":"Plan sprint","priority":"high",**kwargs})["id"]

    def test_invalid_trigger_types_return_http_400(self):
        for trigger in ({"unexpected": "value"}, ["task_created"], 42, None):
            with self.subTest(trigger=trigger):
                self.request(f"/api/w/{self.ws}/workflows", "POST",
                             self.flow(trigger=trigger), fail=400)
                self.request(f"/api/w/{self.ws}/workflows/preview", "POST",
                             {"workflow": self.flow(trigger=trigger), "entity_id": 1}, fail=400)
        self.assertEqual(self.request(f"/api/w/{self.ws}/workflows"), [])

    def test_execute_preview_and_logs(self):
        sample=self.task(priority="low")
        definition=self.flow(conditions=[{"field":"priority","operator":"is","value":"high"}],
                             actions=[{"type":"set_status","value":"progress"},
                                      {"type":"add_comment","body":"Moved by workflow"}])
        draft_preview=self.request(f"/api/w/{self.ws}/workflows/preview","POST",
                                   {"workflow":definition,"entity_id":sample})
        self.assertFalse(draft_preview["matched"])
        self.assertTrue(draft_preview["dry_run"])
        self.assertEqual(self.request(f"/api/tasks/{sample}")["status"],"todo")
        flow=self.request(f"/api/w/{self.ws}/workflows","POST",definition)["id"]
        self.assertEqual(self.request(f"/api/w/{self.ws}/workflows")[0]["id"],flow)
        task=self.task()
        item=self.request(f"/api/tasks/{task}")
        self.assertEqual(item["status"],"progress")
        comments=self.request(f"/api/tasks/{task}/comments")
        self.assertEqual(len(comments),1)
        self.assertIn("Moved by workflow",comments[0]["body"])
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/workflow-runs")),1)
        self.assertEqual(self.request(f"/api/w/{self.ws}/workflow-runs")[0]["result"],"success")
        # Dry run does not mutate records or increase run count.
        preview=self.request(f"/api/w/{self.ws}/workflows/preview","POST",
                             {"workflow":definition,"entity_id":task})
        self.assertTrue(preview["matched"])
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/workflow-runs")),1)
        self.assertEqual(len(self.request(f"/api/tasks/{task}/comments")),1)
        self.request(f"/api/workflows/{flow}","PATCH",{"enabled":False})
        self.assertEqual(self.request(f"/api/w/{self.ws}/workflows")[0]["enabled"],False)
        self.assertEqual(self.request(f"/api/tasks/{self.task()}")["status"],"todo")
        self.request(f"/api/workflows/{flow}","DELETE")
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/workflows")),0)
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/workflow-runs")),1)

    def test_board_conditional_update_rejects_intervening_changes(self):
        task_id=self.task()
        first=self.request(f"/api/tasks/{task_id}")
        # Another client changes the record after the board's GET.
        self.request(f"/api/tasks/{task_id}","PATCH",{
            "title":"Other user's latest title","status":first["status"],
            "priority":first["priority"]})
        expected={k:first[k] for k in (
            "project_id","title","description","status","priority","due_date","assigned_to")}
        self.request(f"/api/tasks/{task_id}","PATCH",{
            "title":first["title"],"description":first["description"],
            "status":"done","priority":first["priority"],
            "work_item_id":first["project_id"],"due_date":first["due_date"],
            "assigned_to":first["assigned_to"],"expected_task":expected},fail=409)
        latest=self.request(f"/api/tasks/{task_id}")
        self.assertEqual(latest["title"],"Other user's latest title")
        self.assertEqual(latest["status"],first["status"])

    def test_status_and_priority_change_execute_once(self):
        w1=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            trigger="task_status_changed",actions=[{"type":"set_priority","value":"urgent"}]))["id"]
        w2=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            trigger="task_priority_changed",actions=[{"type":"set_status","value":"backlog"}]))["id"]
        task=self.task(priority="low")
        self.assertEqual(self.request(f"/api/tasks/{task}")["status"],"todo")
        self.request(f"/api/tasks/{task}","PATCH",{"title":"Plan sprint","priority":"low","status":"progress"})
        # Only directly user-changed field triggers a workflow; no re-entrant chain.
        self.assertEqual(self.request(f"/api/tasks/{task}")["priority"],"urgent")
        self.assertEqual(self.request(f"/api/tasks/{task}")["status"],"progress")
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/workflow-runs")),1)
        self.request(f"/api/tasks/{task}","PATCH",{"title":"Plan sprint","priority":"medium","status":"progress"})
        self.assertEqual(self.request(f"/api/tasks/{task}")["status"],"backlog")
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/workflow-runs")),2)

    def test_work_item_and_invoice_triggers(self):
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            trigger="work_item_created",actions=[{"type":"create_task","title":"Initial checklist","priority":"medium"}]))
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            trigger="task_created",actions=[{"type":"add_comment","body":"New task created"}]))
        wid=self.request(f"/api/w/{self.ws}/work-items","POST",{"name":"Conference Prep","color":"#009FE3"})["id"]
        tasks=self.request(f"/api/w/{self.ws}/tasks")
        self.assertEqual(len(tasks),1)
        self.assertEqual(tasks[0]["work_item_id"],wid)
        self.assertEqual(self.request(f"/api/tasks/{tasks[0]['id']}/comments"),[])
        client=self.request(f"/api/w/{self.ws}/clients","POST",{"name":"Client"})["id"]
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            trigger="invoice_paid",actions=[{"type":"create_task","title":"Archive payment","priority":"low"}]))
        inv=self.request(f"/api/w/{self.ws}/invoices","POST",{
            "client_id":client,"issued_on":"2026-11-13","due_on":"2026-11-20",
            "items":[{"description":"Service","qty":1,"unit_price":"100"}]})["id"]
        self.request(f"/api/invoices/{inv}","PATCH",{"status":"paid"})
        self.request(f"/api/invoices/{inv}","PATCH",{"status":"paid"})
        titles=[x["title"] for x in self.request(f"/api/w/{self.ws}/tasks")]
        self.assertEqual(titles.count("Archive payment"),1)

    def test_due_today_once_with_conditions(self):
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            trigger="task_due_today",conditions=[{"field":"priority","operator":"is","value":"urgent"}],
            actions=[{"type":"add_comment","body":"Due today — check progress"}]))
        due=date.today().isoformat()
        task=self.task(priority="urgent",due_date=due)
        with server.db() as c:
            self.assertEqual(server.automation.run_due(c,due),1)
            c.commit()
        with server.db() as c:
            self.assertEqual(server.automation.run_due(c,due),0)
            c.commit()
        self.assertEqual(len(self.request(f"/api/tasks/{task}/comments")),1)
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/workflow-runs")),1)

    def test_due_today_upgrade_preserves_both_historical_keys(self):
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            trigger="task_due_today"))
        due=date.today().isoformat()
        with server.db() as c:
            workflow=c.execute("SELECT id FROM workflows WHERE workspace_id=? AND trigger_type='task_due_today'",(self.ws,)).fetchone()[0]
        for qualified in (False,True):
            for status in ("pending","done"):
                with self.subTest(qualified=qualified,status=status):
                    task=self.task(due_date=due)
                    phase=":task_due_today" if qualified else ""
                    key=f"due:{workflow}:{task}{phase}:{due}"
                    with server.db() as c:
                        job,_=server.durable_queue.enqueue(c,self.ws,workflow,"task_due_today",task,key)
                        c.execute("UPDATE workflow_jobs SET status=? WHERE id=?",(status,job))
                        c.commit()
                        server.durable_queue.enqueue_due(c,due)
                        rows=c.execute("SELECT id,idempotency_key,status FROM workflow_jobs WHERE workspace_id=? AND entity_id=? AND trigger_type='task_due_today'",(self.ws,task)).fetchall()
                        self.assertEqual([tuple(row) for row in rows],[(job,key,status)])
                        # This synthetic pending job must not leak into inherited queue tests.
                        c.execute("DELETE FROM workflow_jobs WHERE workspace_id=? AND entity_id=? AND trigger_type=?", (self.ws,task,"task_due_today"))
                        c.execute("UPDATE tasks SET due_date=NULL WHERE id=? AND workspace_id=?", (task,self.ws))
                        c.commit()

    def test_competing_task_updates_reject_stale_snapshot_without_data_loss(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        task=self.task(description="Original")
        path=f"/api/tasks/{task}"
        original=self.request(path)
        names=("project_id","title","description","status","priority","due_date","assigned_to")
        snapshot={name:original[name] for name in names}
        barrier=Barrier(2)
        def edit(changes):
            payload={**snapshot,**changes,"expected_task":snapshot}
            req=Request(self.base+path,data=json.dumps(payload).encode(),method="PATCH",
                        headers={"Content-Type":"application/json","X-CSRF-Token":self.csrf})
            barrier.wait(timeout=10)
            try:
                with self.opener.open(req,timeout=15) as response:
                    return response.status,changes
            except HTTPError as error:
                return error.code,changes
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes=list(pool.map(edit,[{"description":"Concurrent edit"},{"status":"progress"}]))
        self.assertEqual(sorted(code for code,_ in outcomes),[200,409],outcomes)
        winner=next(changes for code,changes in outcomes if code==200)
        final=self.request(path)
        self.assertEqual({name:final[name] for name in names},{**snapshot,**winner})

    def test_admin_only_isolation_and_payload_validation(self):
        item=self.task()
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow())
        admin_opener,admin_csrf,admin_ws=self.opener,self.csrf,self.ws
        # Separate account is not a member, then invited as a regular member.
        self.opener=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf=""
        self.signup()
        other_opener,other_csrf=self.opener,self.csrf
        self.request(f"/api/w/{admin_ws}/workflows",fail=404)
        email=self.request("/api/me")["user"]["email"]
        self.opener,self.csrf=admin_opener,admin_csrf
        self.request(f"/api/w/{admin_ws}/members","POST",{"email":email,"role":"member"})
        self.opener,self.csrf=other_opener,other_csrf
        self.request(f"/api/w/{admin_ws}/workflows",fail=403)
        self.request(f"/api/w/{admin_ws}/workflows","POST",self.flow(),fail=403)
        self.request(f"/api/w/{admin_ws}/workflow-runs",fail=403)
        self.request(f"/api/w/{admin_ws}/workflows/preview","POST",
                     {"workflow":self.flow(),"entity_id":item},fail=403)
        self.opener,self.csrf=admin_opener,admin_csrf
        # Prevent unbounded definitions, bad actions, and cross-workspace references.
        self.request(f"/api/w/{admin_ws}/workflows","POST",self.flow(
            actions=[{"type":"unsupported","url":"https://example.com"}]),fail=400)
        self.request(f"/api/w/{admin_ws}/workflows","POST",self.flow(
            conditions=[{"field":"work_item_id","value":999999999,"operator":"is"}]),fail=400)
        self.request(f"/api/w/{admin_ws}/workflows","POST",self.flow(
            trigger="invoice_paid",actions=[{"type":"set_status","value":"done"}]),fail=400)
