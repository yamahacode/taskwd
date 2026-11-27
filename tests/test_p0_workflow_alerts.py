"""P0 workflow alerts: API scope, delivery, validation and persistence."""
import unittest
import json
from urllib.request import Request
from urllib.error import HTTPError
from test_workflows import TestWorkflows


class TestWorkflowAlerts(TestWorkflows):
    def expect_http(self,path,method,data,status):
        req=Request(self.base+path, data=json.dumps(data).encode(),method=method,
                    headers={"Content-Type":"application/json","X-CSRF-Token":self.csrf})
        with self.assertRaises(HTTPError) as captured:
            self.opener.open(req,timeout=10)
        self.assertEqual(captured.exception.code,status)

    def test_workflow_emits_member_alert_and_acknowledgement_is_durable(self):
        definition=self.flow(trigger="task_created", actions=[{
            "type":"create_alert","severity":"critical","title":"New urgent work",
            "message":"Please review the new task.","recipient":"actor"
        }])
        self.request(f"/api/w/{self.ws}/workflows","POST",definition)
        task=self.task(priority="high")
        alerts=self.request(f"/api/w/{self.ws}/alerts")["items"]
        self.assertEqual(len(alerts),1)
        item=alerts[0]
        self.assertEqual(item["severity"],"critical")
        self.assertEqual(item["title"],"New urgent work")
        self.assertEqual(item["entity_type"],"tasks")
        self.assertEqual(item["entity_id"],task)
        self.assertIsNone(item["acknowledged_at"])
        self.request(f"/api/w/{self.ws}/alerts/{item['id']}","PATCH",{"state":"acknowledged"})
        self.assertIsNotNone(self.request(f"/api/w/{self.ws}/alerts")["items"][0]["acknowledged_at"])
        self.request(f"/api/w/{self.ws}/alerts/{item['id']}","PATCH",{"state":"resolved"})
        self.assertIsNotNone(self.request(f"/api/w/{self.ws}/alerts")["items"][0]["resolved_at"])

    def test_unvalidated_alert_actions_rejected(self):
        template={"type":"create_alert","severity":"warning","title":"Alert",
                  "message":"Review","recipient":"actor"}
        for changed in ({"severity":"emergency"}, {"recipient":"unknown"}, {"title":""},
                        {"message":"x"*701}, {"recipient":"member","user_id":999999}):
            with self.subTest(changed=changed):
                bad={**template,**changed}
                self.expect_http(f"/api/w/{self.ws}/workflows","POST",
                             self.flow(actions=[bad]),400)

    def test_alerts_are_workspace_scoped(self):
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(actions=[{
            "type":"create_alert","severity":"warning","title":"Work",
            "message":"Please review","recipient":"actor"
        }]))
        self.task()
        other=self.request("/api/workspaces","POST",{"name":"Isolated workspace"})["id"]
        self.assertEqual(self.request(f"/api/w/{other}/alerts")["items"],[])
        self.request(f"/api/w/{other}/alerts/1","PATCH",{"state":"acknowledged"},fail=404)

    def test_viewer_cannot_mutate_someone_elses_alert(self):
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(actions=[{
            "type":"create_alert","severity":"info","title":"FYI",
            "message":"Please review","recipient":"actor"
        }]))
        self.task()
        self.request(f"/api/w/{self.ws}/alerts/999999","PATCH",
                     {"state":"acknowledged"},fail=404)

    def test_viewer_can_acknowledge_only_their_own_alert(self):
        import http.cookiejar
        import secrets
        from urllib.request import HTTPCookieProcessor, build_opener
        owner_opener,owner_csrf=self.opener,self.csrf
        viewer_email="alert-viewer-"+secrets.token_hex(5)+"@example.test"
        self.opener=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        reg=self.request("/api/auth/register","POST",{
            "name":"Alert Viewer","email":viewer_email,"password":"SyntheticPassword123"})
        viewer_opener,viewer_csrf=self.opener,reg["csrf"]
        viewer_id=reg["user"]["id"]
        self.opener,self.csrf=owner_opener,owner_csrf
        self.request(f"/api/w/{self.ws}/members","POST",{"email":viewer_email,"role":"viewer"})
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(actions=[{
            "type":"create_alert","severity":"critical","title":"Viewer notification",
            "message":"Read your assigned notice","recipient":"member","user_id":viewer_id
        }]))
        self.task()
        self.assertEqual(self.request(f"/api/w/{self.ws}/alerts")["items"],[])
        self.opener,self.csrf=viewer_opener,viewer_csrf
        alerts=self.request(f"/api/w/{self.ws}/alerts")
        self.assertEqual(len(alerts["items"]),1)
        alert_id=alerts["items"][0]["id"]
        self.request(f"/api/w/{self.ws}/alerts/{alert_id}","PATCH",{"state":"acknowledged"})
        self.assertTrue(self.request(f"/api/w/{self.ws}/alerts")["items"][0]["acknowledged_at"])
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(),fail=403)
        self.opener,self.csrf=owner_opener,owner_csrf
        self.request(f"/api/w/{self.ws}/alerts/{alert_id}","PATCH",
            {"state":"resolved"},fail=404)

    def test_failed_workflow_writes_critical_owner_alert_independent_of_workflow_rule(self):
        import workflow_engine
        import test_workflows
        from contextlib import closing
        with closing(test_workflows.server.db()) as db:
            workflow_engine._persist_journal(db,self.ws,[{
                "workflow_id":None,"name":"Failed automation","trigger":"task_created",
                "entity_id":321,"result":"failed","details":"Internal confidential details",
                "version":None,"parent":None
            }])
            db.commit()
        rows=self.request(f"/api/w/{self.ws}/alerts")["items"]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["severity"],"critical")
        self.assertIn("Failed automation",rows[0]["title"])
        self.assertNotIn("confidential",rows[0]["message"])



if __name__=="__main__":
    unittest.main()
