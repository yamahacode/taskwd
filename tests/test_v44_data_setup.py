"""v4.4 Data Setup, governance and output mapping integration regression tests."""
from test_workflows import TestWorkflows

class TestV44DataSetup(TestWorkflows):
    def test_collection_records_and_archive_retains_history(self):
        route=f"/api/w/{self.ws}/data-setup"
        collection=self.request(route,"POST",{"name":"Equipment","slug":"equipment",
            "fields":[{"key":"item","label":"Item","type":"text","required":True},
                      {"key":"quantity","label":"Quantity","type":"number","required":False}]})["id"]
        item=self.request(f"{route}/{collection}/records","POST",
             {"values":{"item":"Laptop","quantity":3}})["id"]
        self.assertEqual(self.request(f"{route}/{collection}/records")[0]["values"]["item"],"Laptop")
        self.request(f"{route}/{collection}","PATCH",{"name":"Equipment Inventory",
             "slug":"equipment","fields":[{"key":"item","label":"Item","type":"text","required":True},
             {"key":"quantity","label":"Quantity","type":"number","required":False},
             {"key":"notes","label":"Notes","type":"text","required":False}]})
        self.request(f"{route}/{collection}","PATCH",{"name":"Broken","slug":"equipment",
             "fields":[{"key":"quantity","label":"Quantity","type":"number","required":False}]},fail=400)
        self.request(f"{route}/{collection}","DELETE")
        self.assertTrue(self.request(route)["collections"][0]["archived_at"])
        self.assertEqual(self.request(f"{route}/{collection}/records")[0]["id"],item)
        self.request(f"{route}/{collection}/records","POST",{"values":{"item":"Keyboard"}},fail=400)
        self.assertTrue(any(row["resource_type"]=="collection" for row in
                            self.request(f"/api/w/{self.ws}/governance-audit")))

    def test_reject_invalid_fields_and_other_workspace(self):
        route=f"/api/w/{self.ws}/data-setup"
        self.request(route,"POST",{"name":"Bad","slug":"bad","fields":[
            {"key":"x","label":"X","type":"sql","required":False}]},fail=400)
        self.request("/api/w/999999/data-setup",fail=404)

    def test_approval_policy_requires_separate_owner(self):
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow())["id"]
        self.request(f"/api/w/{self.ws}/data-settings","PATCH",
            {"retention_days":365,"approval_required":True})
        self.request(f"/api/workflows/{wf}","PATCH",{"name":"Unauthorized bypass"},fail=409)
        self.request(f"/api/workflows/{wf}/draft","POST",{"name":"Needs approval"})
        self.request(f"/api/workflows/{wf}/publish","POST",{"expected_version":1},fail=409)
        self.request(f"/api/workflows/{wf}/approval","POST",{},fail=409)
        # Same person may not edit and approve a change.
        self.assertFalse(self.request(f"/api/workflows/{wf}/approval")["approved"])
        self.assertEqual(self.request(f"/api/workflows/{wf}")["name"],"Routing rule")

    def test_child_output_mapping_accepts_known_outputs(self):
        child=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            actions=[{"type":"create_task","title":"Child created","priority":"medium"}],
            enabled=True))["id"]
        self.request(f"/api/workflows/{child}","PATCH",{"child_only":True})
        root=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            actions=[{"type":"run_workflow","workflow_id":child,"input_mapping":{},
                      "output_mapping":{"created":"created_task_id"},"on_failure":"fail"},
                     {"type":"add_comment","body":"Created task {{output.created}}"}]))["id"]
        task=self.task()
        with __import__("contextlib").closing(__import__("test_workflows").server.db()) as c:
            rows=c.execute("SELECT body FROM task_comments WHERE task_id=?",(task,)).fetchall()
            self.assertTrue(any("Created task " in r[0] and "{{output" not in r[0] for r in rows))
        self.assertTrue(root)
