"""Internal Form Builder + Workflow Engine integration tests (stdlib only)."""
import base64
import http.cookiejar
import importlib.util
import json
import secrets
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import build_opener, HTTPCookieProcessor, Request
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("forms_test_server",ROOT/"server.py")
server=importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)

FIELDS=[
    {"id":"request_title","type":"text","label":"Request title","required":True},
    {"id":"department","type":"select","label":"Department","required":True,"options":["Operations","IT"]},
    {"id":"details","type":"textarea","label":"What do you need?","required":True,
     "show_if":{"field":"department","equals":"IT"}},
    {"id":"urgent","type":"checkbox","label":"Urgent?","required":False},
    {"id":"attachment","type":"file","label":"Attachment","required":False}
]

class Client:
    def __init__(self,port):
        self.base=f"http://127.0.0.1:{port}"
        self.opener=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf=""
    def request(self,path,method="GET",payload=None,error=None,binary=False):
        headers={"Content-Type":"application/json"}
        if method!="GET":headers["X-CSRF-Token"]=self.csrf
        req=Request(self.base+path,data=json.dumps(payload or {}).encode() if method!="GET" else None,
                    method=method,headers=headers)
        try:
            with self.opener.open(req,timeout=10) as resp:
                b=resp.read()
                if binary:return b
                return json.loads(b)
        except HTTPError as err:
            if error is None: raise
            assert err.code==error,(err.code,err.read())
            return json.loads(err.read())
    def signup(self,name):
        response=self.request("/api/auth/register","POST",
                              {"name":name,"email":name.lower()+secrets.token_hex(5)+"@example.org",
                               "password":"secure-passphrase-123"})
        self.csrf=response["csrf"]
        return response["workspaces"][0]["id"]


class TestInternalForms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        server.DB_PATH=Path(cls.tmp.name)/"app.sqlite3"
        server.init_db()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.port=cls.http.server_address[1]
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.tmp.cleanup()
    def setUp(self):
        self.admin=Client(self.port)
        self.wid=self.admin.signup("Owner")
        self.root=f"/api/w/{self.wid}"
    def add_user(self,role="member"):
        user=Client(self.port)
        user.signup("Staff")
        # User is already registered, so add them to the owner's workspace.
        email=user.request("/api/me")["user"]["email"]
        self.admin.request(self.root+"/members","POST",{"email":email,"role":role})
        return user
    def create(self,fields=None,status="published",roles=None):
        payload={"name":"Internal service request","description":"For team members",
                 "fields":FIELDS if fields is None else fields,"status":status,
                 "submit_roles":roles or ["owner","admin","member"]}
        return self.admin.request(self.root+"/forms","POST",payload)["id"]
    def submit(self,client,fid,answers):
        return client.request(self.root+f"/forms/{fid}/submissions","POST",{"answers":answers})

    def test_internal_access_and_workspaces(self):
        fid=self.create()
        other=self.add_user()
        self.assertEqual(other.request(self.root+"/forms")[0]["id"],fid)
        self.assertEqual(other.request(self.root+f"/forms/{fid}")["status"],"published")
        self.assertEqual(other.request(self.root+"/forms","POST",
                                       {"name":"Forged","fields":FIELDS},error=403)["error"],"Admin permissions required")
        self.assertEqual(other.request(self.root+f"/forms/{fid}","PATCH",
                                       {"status":"draft"},error=403)["error"],"Admin permissions required")
        self.assertEqual(other.request(self.root+f"/forms/{fid}/submissions","POST",
                                       {"answers":{"request_title":"Urgent","department":"Operations"}}
                                       )["ok"],True)
        viewer=self.add_user("viewer")
        self.assertEqual(viewer.request(self.root+"/forms"),[])
        self.assertEqual(viewer.request(self.root+f"/forms/{fid}",error=404)["error"],"Form not found")
        self.assertEqual(viewer.request(self.root+f"/forms/{fid}/submissions","POST",
                                        {"answers":{}},error=403)["error"],
                         "This form is not available for submission")
        stranger=Client(self.port)
        stranger.signup("Stranger")
        self.assertEqual(stranger.request(self.root+"/forms",error=404)["error"],"Workspace not found")
        self.assertEqual(Client(self.port).request(self.root+"/forms",error=401)["error"],"Please sign in")
        admin_records=self.admin.request(self.root+f"/forms/{fid}/submissions")
        self.assertEqual(len(admin_records),1)
        other_records=other.request(self.root+f"/forms/{fid}/submissions")
        self.assertEqual(len(other_records),1)
        someone_else=self.add_user()
        self.assertEqual(someone_else.request(self.root+f"/forms/{fid}/submissions"),[])
        self.assertEqual(someone_else.request(self.root+f"/form-submissions/{admin_records[0]['id']}",error=404)["error"],
                         "Submission not found")

    def test_validation_visibility_draft_publish_and_history(self):
        draft=self.create(fields=[],status="draft")
        member=self.add_user()
        self.assertEqual(member.request(self.root+"/forms"),[])
        self.assertEqual(member.request(self.root+f"/forms/{draft}",error=404)["error"],"Form not found")
        self.admin.request(self.root+f"/forms/{draft}","PATCH",{"status":"published"},error=400)
        self.admin.request(self.root+f"/forms/{draft}","PATCH",
                           {"fields":FIELDS,"status":"published"})
        error=member.request(self.root+f"/forms/{draft}/submissions","POST",
                             {"answers":{"request_title":"New VPN","department":"IT"}},error=400)
        self.assertIn("required",error["error"])
        error=member.request(self.root+f"/forms/{draft}/submissions","POST",
                             {"answers":{"request_title":"New VPN","department":"Operations","surprise":"bad"}},error=400)
        self.assertIn("unknown",error["error"])
        item=self.submit(member,draft,{"request_title":"New VPN","department":"Operations","urgent":False,"details":"hidden"})
        answer=self.admin.request(self.root+f"/form-submissions/{item['id']}")["answers"]
        self.assertNotIn("details",answer)
        self.assertEqual(answer["department"],"Operations")
        # Published definitions are immutable; archive is still available as an urgent stop.
        self.admin.request(self.root+f"/forms/{draft}","PATCH",{"name":"Renamed form","fields":[FIELDS[0]],"status":"archived"},error=409)
        self.admin.request(self.root+f"/forms/{draft}","PATCH",{"status":"archived"})
        past=self.admin.request(self.root+f"/form-submissions/{item['id']}")
        self.assertEqual(past["form_name"],"Internal service request")
        self.assertEqual(len(past["fields_snapshot"]),5)
        self.assertEqual(member.request(self.root+"/forms"),[])
        self.admin.request(self.root+f"/forms/{draft}","DELETE",error=409)
        self.admin.request(self.root+f"/form-submissions/{item['id']}","PATCH",{"status":"completed"})
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{item['id']}")["status"],"completed")

    def test_schema_rejects_unsafe_fields_and_invalid_answers(self):
        bad_fields=[FIELDS[0],dict(FIELDS[0])]
        self.admin.request(self.root+"/forms","POST",{"name":"Bad","fields":bad_fields},error=400)
        bad=[{"id":"x","type":"select","label":"Needs options","options":["Only one"]}]
        self.admin.request(self.root+"/forms","POST",{"name":"Bad","fields":bad},error=400)
        hidden=[{"id":"x","type":"text","label":"X","show_if":{"field":"x","equals":"yes"}}]
        self.admin.request(self.root+"/forms","POST",{"name":"Bad","fields":hidden},error=400)
        fid=self.create()
        for answers in (
            {"request_title":"Valid","department":"Bad"},
            {"request_title":"Valid","department":"IT","details":""},
            {"request_title":"Valid","department":"Operations","urgent":"false"},
        ):
            self.admin.request(self.root+f"/forms/{fid}/submissions","POST",{"answers":answers},error=400)

    def test_form_trigger_creates_work_item_and_task_with_answer_templates(self):
        fid=self.create()
        rule={"name":"Intake into work","trigger":"form_submitted","description":"Internal intake",
              "enabled":True,"custom_controls":[],
              "conditions":[{"field":"form_id","operator":"is","value":fid},
                            {"field":"answer:department","operator":"is","value":"IT"}],
              "actions":[{"type":"create_work_item","name":"{{answer.request_title}}",
                          "description":"From {{submitter}} / {{form_name}}"},
                         {"type":"create_task","title":"Review {{answer.request_title}}","priority":"high"},
                         {"type":"set_review_status","value":"in_review"}]}
        admin_rule=self.admin.request(self.root+"/workflows","POST",rule)
        self.assertTrue(admin_rule["ok"])
        member=self.add_user()
        no=self.submit(member,fid,{"request_title":"Lamp","department":"Operations"})
        self.assertEqual(self.admin.request(self.root+"/work-items"),[])
        yes=self.submit(member,fid,{"request_title":"Laptop support","department":"IT","details":"Laptop is slow"})
        projects=self.admin.request(self.root+"/work-items")
        self.assertEqual(len(projects),1)
        self.assertEqual(projects[0]["name"],"Laptop support")
        tasks=self.admin.request(self.root+"/tasks")
        self.assertEqual(len(tasks),1)
        self.assertEqual(tasks[0]["project_id"],projects[0]["id"])
        self.assertIn("Laptop support",tasks[0]["title"])
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{yes['id']}")["status"],"in_review")
        runs=self.admin.request(self.root+"/workflow-runs")
        self.assertEqual(len([x for x in runs if x["result"]=="success" and x["trigger_type"]=="form_submitted"]),1)
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{no['id']}")["status"],"submitted")
        preview=self.admin.request(self.root+"/workflows/preview","POST",
                                   {"workflow":rule,"entity_id":yes["id"]})
        self.assertTrue(preview["matched"])
        self.assertEqual(preview["actions"][0]["name"],"Laptop support")
        self.assertEqual(len(self.admin.request(self.root+"/work-items")),1)
        rule_bad={**rule,"conditions":[{"field":"form_id","operator":"is","value":fid},
                                            {"field":"answer:unknown","operator":"is","value":"X"}]}
        self.admin.request(self.root+"/workflows","POST",rule_bad,error=400)

    def test_upload_security_and_submission_association(self):
        fid=self.create()
        member=self.add_user()
        sample=b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"
        data={"field_id":"attachment","filename":"photo.pdf","content_type":"application/pdf",
              "data_base64":base64.b64encode(sample).decode()}
        member.request(self.root+f"/forms/{fid}/uploads","POST",
                       {**data,"data_base64":base64.b64encode(b"malware").decode()},error=400)
        uploaded=member.request(self.root+f"/forms/{fid}/uploads","POST",data)
        self.assertTrue(uploaded["ok"])
        second=self.add_user()
        second.request(self.root+f"/forms/{fid}/submissions","POST",{
            "answers":{"request_title":"Bad upload","department":"IT","details":"Hello",
                       "attachment":uploaded["id"]}},error=400)
        submission=self.submit(member,fid,{"request_title":"Good upload","department":"Operations",
                                           "attachment":uploaded["id"]})
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{submission['id']}")["answers"]["attachment"],
                         uploaded["id"])
        self.assertEqual(member.request(self.root+f"/form-files/{uploaded['id']}",binary=True),sample)
        self.assertEqual(second.request(self.root+f"/form-files/{uploaded['id']}",error=404)["error"],"File not found")
        self.assertEqual(self.admin.request(self.root+f"/form-files/{uploaded['id']}",binary=True),sample)
        self.admin.request(self.root+f"/forms/{fid}/submissions","POST",{
            "answers":{"request_title":"Reuse","department":"Operations","attachment":uploaded["id"]}},error=400)

    def test_restricted_roles_and_exports(self):
        fid=self.create(roles=["owner","admin"])
        member=self.add_user()
        self.assertEqual(member.request(self.root+"/forms"),[])
        self.assertEqual(member.request(self.root+f"/forms/{fid}",error=404)["error"],"Form not found")
        owned=self.submit(self.admin,fid,{"request_title":"Private","department":"Operations"})
        self.assertTrue(owned["ok"])
        # Exports are still JSON, and must not expose other employees' answers.
        export=member.request(self.root+"/export")
        self.assertEqual(export["form_submissions"],[])
        self.assertEqual(len(self.admin.request(self.root+"/export")["form_submissions"]),1)

if __name__=="__main__":
    unittest.main()
