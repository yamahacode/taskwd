"""Form Connections: mapping + managed workflow + submission links."""
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from test_forms import Client, server

FIELDS = [
 {"id":"subject","type":"text","label":"Request title","required":True},
 {"id":"importance","type":"select","label":"Priority","options":["Normal","Important","Critical"],"required":True},
 {"id":"team_choice","type":"select","label":"Send to","options":["Operations","Support"],"required":True},
 {"id":"needed_by","type":"date","label":"Complete by","required":True},
 {"id":"details","type":"textarea","label":"Details","required":False}
]


class TestFormConnections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        server.DB_PATH=Path(cls.tmp.name)/"connections.sqlite3"
        server.init_db()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.port=cls.http.server_address[1]
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown(); cls.http.server_close(); cls.tmp.cleanup()
    def setUp(self):
        self.admin=Client(self.port)
        self.ws=self.admin.signup("Admin")
        self.base=f"/api/w/{self.ws}"
        self.fid=self.admin.request(self.base+"/forms","POST",{
            "name":"Request form","status":"published","fields":FIELDS,
            "submit_roles":["owner","admin","member"]})["id"]
    def join(self,role="member"):
        user=Client(self.port)
        user.signup("Employee")
        email=user.request("/api/me")["user"]["email"]
        self.admin.request(self.base+"/members","POST",{"email":email,"role":role})
        return user,user.request("/api/me")["user"]["id"]
    def mapped(self,assignee_id=None):
        return {
            "enabled": True,
            "work_item":{"enabled":True,"title_field":"subject","description_field":"details","existing_id":None},
            "task":{"enabled":True,"title_field":"subject","priority_field":"importance",
                    "priority_default":"low","priority_map":{"Normal":"medium","Important":"high","Critical":"urgent"},
                    "assignee_mode":"field" if assignee_id else "submitter",
                    "assignee_field":"team_choice" if assignee_id else "",
                    "assignee_map":{"Support":assignee_id} if assignee_id else {},
                    "due_date_field":"needed_by"},
            "calendar":{"enabled":True,"title_field":"subject","date_field":"needed_by",
                        "start_time":"13:00","end_time":"13:30"}
        }
    def answers(self,choice="Support"):
        return {"subject":"Repair work station","importance":"Critical","team_choice":choice,
                "needed_by":"2026-12-21","details":"Device is not working"}

    def test_preview_save_execute_links_and_reverse_navigation(self):
        member,mid=self.join()
        cfg=self.mapped(mid)
        before=self.admin.request(self.base+"/tasks")
        prev=self.admin.request(f"{self.base}/forms/{self.fid}/connections/preview","POST",
            {"config":cfg,"answers":self.answers()})
        self.assertTrue(prev["dry_run"])
        self.assertEqual(prev["task"]["priority"],"urgent")
        self.assertEqual(prev["task"]["assigned_to"],mid)
        self.assertEqual(prev["task"]["due_date"],"2026-12-21")
        self.assertEqual(prev["calendar"]["start_at"],"2026-12-21T13:00:00")
        self.assertEqual(self.admin.request(self.base+"/tasks"),before)  # preview is read-only
        saved=self.admin.request(f"{self.base}/forms/{self.fid}/connections","PATCH",cfg)
        self.assertTrue(saved["active"])
        rule=self.admin.request(f"/api/workflows/{saved['workflow_id']}")
        self.assertEqual(rule["actions"],[{"type":"apply_form_connection","form_id":self.fid}])
        self.admin.request(f"/api/workflows/{saved['workflow_id']}","PATCH",{"enabled":False},error=409)
        self.admin.request(f"/api/workflows/{saved['workflow_id']}","DELETE",error=409)
        made=member.request(f"{self.base}/forms/{self.fid}/submissions","POST",{"answers":self.answers()})
        self.assertTrue(made["ok"])
        self.assertEqual([r["result"] for r in made["automation"]],["success"])
        self.assertEqual({r["type"] for r in made["linked_records"]},{"work_item","task","event"})
        task=self.admin.request(self.base+"/tasks")[0]
        work=self.admin.request(self.base+"/work-items")[0]
        event=self.admin.request(self.base+"/events")[0]
        self.assertEqual(task["project_id"],work["id"])
        self.assertEqual(task["priority"],"urgent")
        self.assertEqual(task["assigned_to"],mid)
        self.assertEqual(task["due_date"],"2026-12-21")
        self.assertEqual(task["source_submission_id"],made["id"])
        self.assertEqual(work["source_submission_id"],made["id"])
        self.assertEqual(event["source_submission_id"],made["id"])
        self.assertEqual(event["start_at"],"2026-12-21T13:00:00")
        self.assertEqual(self.admin.request(self.base+f"/form-submissions/{made['id']}")["linked_records"],made["linked_records"])
        self.assertEqual(member.request(self.base+f"/form-submissions/{made['id']}")["linked_records"],made["linked_records"])
        # Workspace isolation: a user who does not belong cannot see the link or record.
        outsider=Client(self.port); outsider.signup("Outsider")
        outsider.request(f"{self.base}/form-submissions/{made['id']}",error=404)

    def test_map_fallbacks_missing_assignee_and_disabled(self):
        self.join()
        cfg=self.mapped()
        cfg["calendar"]["enabled"]=False
        cfg["work_item"]["enabled"]=False
        item=self.admin.request(self.base+"/work-items","POST",{"name":"Existing requests"})["id"]
        cfg["work_item"]["existing_id"]=item
        cfg["task"]["assignee_mode"]="none"
        cfg["task"]["assignee_field"]=""
        cfg["task"]["assignee_map"]={}
        self.admin.request(f"{self.base}/forms/{self.fid}/connections","PATCH",cfg)
        member,_=self.join()
        result=member.request(f"{self.base}/forms/{self.fid}/submissions","POST",{"answers":self.answers("Operations")})
        self.assertEqual(len(result["linked_records"]),1)
        task=self.admin.request(self.base+"/tasks")[0]
        self.assertEqual(task["project_id"],item)
        self.assertIsNone(task["assigned_to"])
        cfg["enabled"]=False
        self.assertFalse(self.admin.request(f"{self.base}/forms/{self.fid}/connections","PATCH",cfg)["active"])
        member.request(f"{self.base}/forms/{self.fid}/submissions","POST",{"answers":self.answers()})
        self.assertEqual(len(self.admin.request(self.base+"/tasks")),1)

    def test_invalid_mapping_permissions_and_field_revision(self):
        member,mid=self.join()
        other=Client(self.port); other.signup("Outsider")
        outsider_id=other.request("/api/me")["user"]["id"]
        cfg=self.mapped(mid)
        member.request(f"{self.base}/forms/{self.fid}/connections",error=403)
        member.request(f"{self.base}/forms/{self.fid}/connections","PATCH",cfg,error=403)
        other.request(f"{self.base}/forms/{self.fid}/connections",error=404)
        cfg["task"]["assignee_map"]["Support"]=outsider_id
        self.admin.request(f"{self.base}/forms/{self.fid}/connections","PATCH",cfg,error=400)
        cfg["task"]["assignee_map"]["Support"]=mid
        cfg["task"]["due_date_field"]="details"
        self.admin.request(f"{self.base}/forms/{self.fid}/connections","PATCH",cfg,error=400)
        cfg["task"]["due_date_field"]="needed_by"
        self.admin.request(f"{self.base}/forms/{self.fid}/connections","PATCH",cfg)
        # Updating away a mapped field must reject before committing form change.
        self.admin.request(f"{self.base}/forms/{self.fid}","PATCH",
             {"fields":[x for x in FIELDS if x["id"]!="importance"]},error=409)
        self.assertEqual(len(self.admin.request(f"{self.base}/forms/{self.fid}")["fields"]),len(FIELDS))
        # Pausing the form temporarily pauses its generated rule, then resumes.
        self.admin.request(f"/api/forms/{self.fid}/draft","POST",{"status":"draft"})
        self.admin.request(f"/api/forms/{self.fid}/publish","POST",{"expected_version":1})
        self.assertFalse(self.admin.request(f"{self.base}/forms/{self.fid}/connections")["active"])
        self.admin.request(f"/api/forms/{self.fid}/draft","POST",{"status":"published"})
        self.admin.request(f"/api/forms/{self.fid}/publish","POST",{"expected_version":2})
        self.assertTrue(self.admin.request(f"{self.base}/forms/{self.fid}/connections")["active"])

    def test_legacy_form_trigger_still_links_records(self):
        rule={
            "name":"Legacy Work Intake","trigger":"form_submitted","enabled":True,"custom_controls":[],
            "conditions":[{"field":"form_id","operator":"is","value":self.fid}],
            "actions":[{"type":"create_work_item","name":"{{answer.subject}}","description":""},
                       {"type":"create_task","title":"{{answer.subject}}","priority":"medium"}]
        }
        self.admin.request(self.base+"/workflows","POST",rule)
        member,_=self.join()
        made=member.request(f"{self.base}/forms/{self.fid}/submissions","POST",{"answers":self.answers()})
        self.assertEqual({r["type"] for r in made["linked_records"]},{"work_item","task"})


if __name__=="__main__":
    unittest.main()
