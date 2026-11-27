"""Incoming webhook authentication, replay and durable workflow tests."""
import json
import secrets
from urllib.request import Request
from urllib.error import HTTPError
from test_workflows import TestWorkflows, server
import durable_queue

class TestIncomingWebhooks(TestWorkflows):
    def external(self, hook_key, token=None, payload=None, event_key=None, method="POST", content_type="application/json", origin=None):
        headers={"Content-Type":content_type}
        if token is not None:headers["Authorization"]="Bearer "+token
        if event_key is not None:headers["X-Idempotency-Key"]=event_key
        if origin is not None:headers["Origin"]=origin
        request=Request(self.base+"/api/hooks/"+hook_key,
                        data=json.dumps(payload if payload is not None else {}).encode() if method=="POST" else None,
                        method=method,headers=headers)
        try:
            with self.opener.open(request,timeout=5) as response:
                return response.status,json.loads(response.read())
        except HTTPError as exc:
            return exc.code,json.loads(exc.read())

    def hook(self, workflow_id):
        return self.request(f"/api/w/{self.ws}/webhooks","POST",
                            {"name":"Customer received","workflow_id":workflow_id})

    def test_authenticated_ingest_deduplicates_queues_and_renders_payload(self):
        rule=self.request(f"/api/w/{self.ws}/workflows","POST",
                          self.flow(trigger="webhook_received",
                                    actions=[{"type":"create_task","title":"Order {{payload.order_id}}","priority":"high"}]))["id"]
        h=self.hook(rule)
        self.assertIn("secret",h)
        self.assertNotIn("secret",str(self.request(f"/api/w/{self.ws}/webhooks")))
        self.assertEqual(self.external(h["key"],"invalid",{"order_id":"A-21"},"order-21")[0],401)
        self.assertEqual(self.external(h["key"],h["secret"],{"order_id":"A-21"},None)[0],400)
        status,created=self.external(h["key"],h["secret"],{"order_id":"A-21"},"order-21")
        self.assertEqual(status,202)
        self.assertTrue(created["created"])
        again=self.external(h["key"],h["secret"],{"order_id":"A-21"},"order-21")
        self.assertEqual(again[0],202)
        self.assertEqual(again[1]["job_id"],created["job_id"])
        self.assertFalse(again[1]["created"])
        with __import__("contextlib").closing(server.db()) as c:
            self.assertTrue(durable_queue.process_next(server.db))
        tasks=self.request(f"/api/w/{self.ws}/tasks")
        self.assertEqual(len([x for x in tasks if x["title"]=="Order A-21"]),1)
        events=self.request(f"/api/w/{self.ws}/webhooks/{h['id']}/events")
        self.assertEqual(len(events),1)
        self.assertNotIn("order_id",str(events))
        self.assertEqual(events[0]["job_status"],"done")

    def test_rotation_disable_auth_fail_closed_and_cross_workspaces(self):
        flow=self.request(f"/api/w/{self.ws}/workflows","POST",
                          self.flow(trigger="webhook_received",
                                    actions=[{"type":"create_task","title":"Received","priority":"medium"}]))["id"]
        h=self.hook(flow)
        rotated=self.request(f"/api/w/{self.ws}/webhooks/{h['id']}/rotate","POST",{})
        self.assertEqual(self.external(h["key"],h["secret"],{}, "event-one")[0],401)
        self.assertEqual(self.external(h["key"],rotated["secret"],{}, "event-two")[0],202)
        self.request(f"/api/w/{self.ws}/webhooks/{h['id']}","PATCH",{"enabled":False})
        self.assertEqual(self.external(h["key"],rotated["secret"],{}, "event-three")[0],404)
        self.assertEqual(self.external(h["key"],rotated["secret"],{}, "event-four",origin="https://evil.example")[0],403)

    def test_invalid_json_and_disabled_workflow(self):
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",
                        self.flow(trigger="webhook_received",
                                  actions=[{"type":"create_task","title":"Received","priority":"medium"}]))["id"]
        h=self.hook(wf)
        self.assertEqual(self.external(h["key"],h["secret"],["bad"],"bad-array")[0],400)
        self.assertEqual(self.external(h["key"],h["secret"],{"x":"y"},"invalid content",content_type="text/plain")[0],415)
        self.request(f"/api/workflows/{wf}","PATCH",{"enabled":False})
        self.assertEqual(self.external(h["key"],h["secret"],{"x":"y"},"disabled-event")[0],409)

    def test_management_requires_admin(self):
        flow=self.request(f"/api/w/{self.ws}/workflows","POST",
                        self.flow(trigger="webhook_received",
                                  actions=[{"type":"create_task","title":"Received","priority":"low"}]))["id"]
        h=self.hook(flow)
        self.assertEqual(self.request(f"/api/w/{self.ws}/webhooks")[0]["id"],h["id"])
        other=self.signup() # separate workspace owner, same client
        self.assertEqual(self.request(f"/api/w/{other}/webhooks/{h['id']}","PATCH",{"enabled":False},fail=404)["code"],404)

    def test_same_event_key_with_changed_payload_conflicts(self):
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",
                        self.flow(trigger="webhook_received",
                                  actions=[{"type":"create_task","title":"{{payload.order_id}}","priority":"low"}]))["id"]
        h=self.hook(wf)
        self.assertEqual(self.external(h["key"],h["secret"],{"order_id":"one"},"same-event")[0],202)
        status,response=self.external(h["key"],h["secret"],{"order_id":"two"},"same-event")
        self.assertEqual(status,409)
        self.assertIn("different",response["error"])
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/webhooks/{h['id']}/events")),1)

    def test_regular_member_cannot_manage_webhook(self):
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",
                        self.flow(trigger="webhook_received",
                                  actions=[{"type":"create_task","title":"Received","priority":"low"}]))["id"]
        h=self.hook(wf)
        with __import__("contextlib").closing(server.db()) as c:
            c.execute("UPDATE members SET role='member' WHERE workspace_id=?",(self.ws,))
            c.commit()
        self.assertEqual(self.request(f"/api/w/{self.ws}/webhooks",fail=403)["code"],403)
        self.assertEqual(self.request(f"/api/w/{self.ws}/webhooks","POST",
                             {"name":"Unauthorized","workflow_id":wf},fail=403)["code"],403)
        self.assertEqual(self.request(f"/api/w/{self.ws}/webhooks/{h['id']}/rotate","POST",{},fail=403)["code"],403)
