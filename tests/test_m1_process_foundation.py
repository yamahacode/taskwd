"""M1 contract tests: version-pinned process instances and traceable task links.
Run: python -m unittest discover -s tests -p test_m1_process_foundation.py -v
"""
import http.cookiejar
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import closing
import uuid
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server

STEPS = [
    {"key": "request", "title": "Submit request", "type": "task"},
    {"key": "review", "title": "Review request", "type": "approval"},
    {"key": "execute", "title": "Perform work", "type": "task"},
]


class Client:
    def __init__(self, host):
        self.host = host
        self.opener = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = ""

    def call(self, path, method="GET", body=None, expected=200):
        headers = {"Content-Type": "application/json"}
        if method != "GET":
            headers["X-CSRF-Token"] = self.csrf
        req = Request(self.host + path, data=json.dumps(body or {}).encode() if method != "GET" else None,
                      headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=8) as r:
                assert r.status in (expected if isinstance(expected,tuple) else (expected,)), (r.status, expected, path)
                return json.loads(r.read())
        except HTTPError as err:
            if err.code != expected:
                raise AssertionError(f"Expected {expected}; received {err.code} at {path}: {err.read()}")
            return json.loads(err.read())

    def register(self):
        email = f"m1-{uuid.uuid4().hex}@example.com"
        data = self.call("/api/auth/register", "POST", {
            "name": "Process Tester", "email": email, "password": "long-test-password"
        }, 201)
        self.csrf = data["csrf"]
        return data["workspaces"][0]["id"], email


class TestM1ProcessFoundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        server.DB_PATH = Path(cls.temp.name) / "process-m1.sqlite3"
        server.init_db()
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.host = f"http://127.0.0.1:{cls.http.server_address[1]}"
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join(timeout=10)
        if cls.thread.is_alive():
            raise RuntimeError('Test HTTP server did not terminate')
        cls.temp.cleanup()

    def setUp(self):
        self.admin = Client(self.host)
        self.wid, _ = self.admin.register()
        self.root = f"/api/w/{self.wid}"

    def publish(self):
        created = self.admin.call(self.root + "/process-definitions", "POST", {
            "name": "Equipment request", "description": "Maintenance intake", "steps": STEPS
        }, 201)
        pid = created["id"]
        activated = self.admin.call(self.root + f"/process-definitions/{pid}/publish", "POST", {
            "expected_revision": created["draft_revision"]
        })
        self.assertEqual(activated["version"], 1)
        return pid

    def test_publish_start_pins_version_and_links_task_history(self):
        pid = self.publish()
        obj = self.admin.call(self.root + "/process-instances", "POST", {
            "definition_id": pid, "idempotency_key": "equipment-req-001"
        }, 201)
        instance_id, task_id = obj["id"], obj["task_id"]
        self.assertEqual(obj["version"], 1)
        detail = self.admin.call(self.root + f"/process-instances/{instance_id}")
        self.assertEqual(detail["status"], "active")
        self.assertEqual(detail["current_step_key"], "request")
        self.assertEqual([x["key"] for x in detail["definition"]["steps"]], ["request", "review", "execute"])
        self.assertEqual(len(detail["step_instances"]), 1)
        self.assertEqual(detail["step_instances"][0]["step_key"], "request")
        self.assertEqual(detail["task_links"][0]["task_id"], task_id)
        self.assertEqual([x["event_type"] for x in detail["events"]], ["instance_started", "task_linked"])
        task = self.admin.call(f"/api/tasks/{task_id}")
        self.assertEqual(task["process"]["instance_id"], instance_id)
        self.assertEqual(task["process"]["version"], 1)
        tasks = self.admin.call(self.root + "/tasks")
        self.assertEqual(next(t for t in tasks if t["id"] == task_id)["process"]["step_key"], "request")

    def test_draft_changes_do_not_mutate_running_instances(self):
        pid = self.publish()
        initial = self.admin.call(self.root + "/process-instances", "POST", {"definition_id": pid}, 201)
        patch = self.admin.call(self.root + f"/process-definitions/{pid}", "PATCH", {
            "expected_revision": 1,
            "steps": [STEPS[0], {"key": "verify", "title": "New verification", "type": "task"}]
        })
        self.assertEqual(patch["draft_revision"], 2)
        self.admin.call(self.root + f"/process-definitions/{pid}/publish", "POST", {"expected_revision": 1}, 409)
        self.assertEqual(self.admin.call(self.root + f"/process-definitions/{pid}/publish", "POST",
                                         {"expected_revision": 2})["version"], 2)
        self.assertEqual(self.admin.call(self.root + f"/process-instances/{initial['id']}")["version"], 1)
        self.assertEqual(len(self.admin.call(self.root + f"/process-instances/{initial['id']}")["definition"]["steps"]), 3)
        newer = self.admin.call(self.root + "/process-instances", "POST", {"definition_id": pid}, 201)
        self.assertEqual(newer["version"], 2)
        self.assertEqual(len(self.admin.call(self.root + f"/process-instances/{newer['id']}")["definition"]["steps"]), 2)
        versions = self.admin.call(self.root + f"/process-definitions/{pid}/versions")
        self.assertEqual([x["version"] for x in versions], [2, 1])

    def test_existing_task_binding_and_uniqueness_are_atomic(self):
        pid = self.publish()
        existing = self.admin.call(self.root + "/tasks", "POST", {"title": "Existing task"}, 201)["id"]
        current = self.admin.call(self.root + "/process-instances", "POST", {
            "definition_id": pid, "task_id": existing, "idempotency_key": "bind-existing"
        }, 201)
        self.assertEqual(current["task_id"], existing)
        self.admin.call(self.root + "/process-instances", "POST", {"definition_id": pid, "task_id": existing}, 409)
        self.assertEqual(len(self.admin.call(self.root + "/process-instances")), 1)
        self.admin.call(f"/api/tasks/{existing}", "DELETE", expected=409)
        self.assertEqual(self.admin.call(f"/api/tasks/{existing}")["id"], existing)

    def test_retry_idempotency_and_conflicting_payload(self):
        pid = self.publish()
        path = self.root + "/process-instances"
        one = self.admin.call(path, "POST", {"definition_id": pid, "idempotency_key": "my-key"}, 201)
        twice = self.admin.call(path, "POST", {"definition_id": pid, "idempotency_key": "my-key"})
        self.assertEqual(one["id"], twice["id"])
        self.assertEqual(len(self.admin.call(path)), 1)
        self.admin.call(path, "POST", {"definition_id": pid, "idempotency_key": "my-key", "title": "Changed"}, 409)
        self.assertEqual(len(self.admin.call(self.root + f"/process-instances/{one['id']}")["events"]), 2)

    def test_permissions_and_workspace_isolation(self):
        pid = self.publish()
        colleague = Client(self.host)
        other_wid, colleague_email = colleague.register()
        self.admin.call(self.root + "/members", "POST", {"email": colleague_email, "role": "member"}, 201)
        colleague.call(self.root + "/process-definitions", "POST", {"name": "Bad", "steps": STEPS}, 403)
        colleague.call(self.root + "/process-definitions")
        colleague.call(self.root + "/process-instances", "POST", {"definition_id": pid}, 201)
        colleague.call(f"/api/w/{other_wid}/process-definitions/{pid}", expected=404)
        outsider = Client(self.host)
        outsider.register()
        outsider.call(self.root + "/process-definitions", expected=404)
        viewer = Client(self.host)
        _, viewer_email = viewer.register()
        self.admin.call(self.root + "/members", "POST", {"email": viewer_email, "role": "viewer"}, 201)
        viewer.call(self.root + "/process-instances", "POST", {"definition_id": pid}, 403)
        viewer.call(self.root + "/process-definitions")

    def test_private_draft_is_not_leaked_to_members(self):
        colleague=Client(self.host)
        _,email=colleague.register()
        self.admin.call(self.root+"/members","POST",{"email":email,"role":"member"},201)
        created=self.admin.call(self.root+"/process-definitions","POST",{"name":"Private planning","steps":STEPS},201)
        self.assertEqual(colleague.call(self.root+"/process-definitions"),[])
        colleague.call(self.root+f"/process-definitions/{created['id']}",expected=404)
        self.admin.call(self.root+f"/process-definitions/{created['id']}/publish","POST",{"expected_revision":1})
        visible=colleague.call(self.root+"/process-definitions")
        self.assertEqual(len(visible),1)
        self.assertNotIn("draft",visible[0])
        self.assertIn("definition",visible[0])
        colleague.call(self.root+f"/process-definitions/{created['id']}/versions",expected=403)

    def test_admin_links_another_task_to_current_step(self):
        pid=self.publish()
        instance=self.admin.call(self.root+"/process-instances","POST",{"definition_id":pid},201)
        task=self.admin.call(self.root+"/tasks","POST",{"title":"Follow up"},201)["id"]
        link=self.admin.call(self.root+f"/process-instances/{instance['id']}/task-links","POST",{"task_id":task},201)
        self.assertEqual(link["task_id"],task)
        self.assertEqual(self.admin.call(f"/api/tasks/{task}")["process"]["instance_id"],instance["id"])
        self.assertEqual(len(self.admin.call(self.root+f"/process-instances/{instance['id']}")["events"]),3)
        self.admin.call(self.root+f"/process-instances/{instance['id']}/task-links","POST",{"task_id":task},409)

    def test_republishing_unchanged_draft_is_blocked(self):
        pid=self.publish()
        self.admin.call(self.root+f"/process-definitions/{pid}/publish","POST",{"expected_revision":1},409)
        self.assertEqual(len(self.admin.call(self.root+f"/process-definitions/{pid}/versions")),1)

    def test_concurrent_duplicate_start_is_single_instance(self):
        from concurrent.futures import ThreadPoolExecutor
        pid=self.publish()
        email=self.admin.call('/api/me')['user']['email']
        clients=[]
        for _ in range(3):
            cl=Client(self.host)
            session=cl.call('/api/auth/login','POST',{'email':email,'password':'long-test-password'})
            cl.csrf=session['csrf']
            clients.append(cl)
        def call(cl):
            return cl.call(self.root+'/process-instances','POST',{
                'definition_id':pid,'idempotency_key':'parallel-start'},(200,201))
        with ThreadPoolExecutor(max_workers=3) as pool:
            results=list(pool.map(call,clients))
        self.assertEqual(len({x['id'] for x in results}),1)
        self.assertEqual(len(self.admin.call(self.root+'/process-instances')),1)

    def test_repeated_migration_integrity_and_immutable_journal(self):
        pid = self.publish()
        instance = self.admin.call(self.root + "/process-instances", "POST", {"definition_id": pid}, 201)
        server.init_db()
        self.assertEqual(self.admin.call(self.root + f"/process-instances/{instance['id']}")["version"], 1)
        with closing(server.db()) as c, c:
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("UPDATE process_versions SET definition_json='{}' WHERE definition_id=?", (pid,))
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("DELETE FROM process_events WHERE instance_id=?", (instance["id"],))


if __name__ == "__main__":
    unittest.main()
