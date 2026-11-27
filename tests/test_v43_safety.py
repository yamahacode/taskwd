"""Safety and historical retention regression tests for v4.3."""
from test_workflows import TestWorkflows

class TestV43Safety(TestWorkflows):
    def test_staged_draft_does_not_change_active_until_published(self):
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow())["id"]
        draft=self.request(f"/api/workflows/{wf}/draft","POST",{
            "name":"Draft updated", "actions":[{"type":"set_priority","value":"low"}]})
        self.assertEqual(draft["base_version"],1)
        self.assertEqual(self.request(f"/api/workflows/{wf}")["name"],"Routing rule")
        first=self.task(priority="medium")
        self.assertEqual(self.request(f"/api/tasks/{first}")["priority"],"urgent")
        publish=self.request(f"/api/workflows/{wf}/publish","POST",
                             {"expected_version":1})
        self.assertEqual(publish["version"],2)
        self.assertEqual(self.request(f"/api/workflows/{wf}")["name"],"Draft updated")
        second=self.task(priority="medium")
        self.assertEqual(self.request(f"/api/tasks/{second}")["priority"],"low")
        runs=self.request(f"/api/w/{self.ws}/workflow-runs")
        self.assertEqual([r["workflow_version"] for r in runs[:2]],[2,1])

    def test_draft_publish_rejects_stale_version(self):
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow())["id"]
        self.request(f"/api/workflows/{wf}/draft","POST",{"name":"Staged"})
        self.request(f"/api/workflows/{wf}","PATCH",{"name":"Concurrent edit"})
        self.request(f"/api/workflows/{wf}/publish","POST",
                     {"expected_version":1},fail=409)
        self.assertEqual(self.request(f"/api/workflows/{wf}")["name"],"Concurrent edit")

    def test_archive_preserves_versions_and_runs(self):
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow())["id"]
        task=self.task(priority="low")
        self.assertEqual(self.request(f"/api/tasks/{task}")["priority"],"urgent")
        self.request(f"/api/workflows/{wf}","DELETE")
        self.assertFalse(any(r["id"]==wf for r in self.request(f"/api/w/{self.ws}/workflows")))
        with __import__("contextlib").closing(__import__("test_workflows").server.db()) as c:
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM workflow_versions WHERE workflow_id=?",(wf,)).fetchone()[0],2)
            self.assertIsNotNone(c.execute(
                "SELECT archived_at FROM workflows WHERE id=?",(wf,)).fetchone()[0])
        runs=self.request(f"/api/w/{self.ws}/workflow-runs")
        self.assertEqual(runs[0]["workflow_version"],1)
        self.assertEqual(runs[0]["result"],"success")

    def test_child_condition_is_checked(self):
        child=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(
            conditions=[{"field":"priority","operator":"is","value":"high"}],
            actions=[{"type":"set_status","value":"progress"}]))["id"]
        self.request(f"/api/workflows/{child}","PATCH",{"child_only":True})
        self.request(f"/api/w/{self.ws}/workflows","POST",{
            **self.flow(actions=[{"type":"run_workflow","workflow_id":child,
                                   "input_mapping":{},"on_failure":"fail"}]),
            "name":"Root"})
        task=self.task(priority="low")
        self.assertEqual(self.request(f"/api/tasks/{task}")["status"],"todo")
        self.assertTrue(any(r["result"]=="skipped" for r in self.request(
            f"/api/w/{self.ws}/workflow-runs")))

    def test_parent_child_failure_keeps_audit_and_rolls_back_actions(self):
        # A valid published definition can fail if its assignee loses workspace
        # membership after publication. We never mutate immutable version rows.
        with __import__("contextlib").closing(__import__("test_workflows").server.db()) as c:
            import secrets
            cur=c.execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",
                          ("Former employee","former-"+secrets.token_hex(8)+"@example.org","not-used"))
            employee=cur.lastrowid
            c.execute("INSERT INTO members(workspace_id,user_id,role) VALUES(?,?,'member')",
                      (self.ws,employee))
            c.commit()
        child=self.request(f"/api/w/{self.ws}/workflows","POST",{
            **self.flow(actions=[{"type":"set_priority","value":"urgent"}]),
            "name":"Child", "child_only":True})["id"]
        parent=self.request(f"/api/w/{self.ws}/workflows","POST",{
            **self.flow(actions=[{"type":"run_workflow","workflow_id":child,
                                 "input_mapping":{},"on_failure":"fail"},
                                {"type":"assign_task","user_id":employee}]),
            "name":"Parent"})["id"]
        with __import__("contextlib").closing(__import__("test_workflows").server.db()) as c:
            c.execute("DELETE FROM members WHERE workspace_id=? AND user_id=?",(self.ws,employee))
            c.commit()
        task=self.task(priority="low")
        self.assertEqual(self.request(f"/api/tasks/{task}")["priority"],"low")
        runs=self.request(f"/api/w/{self.ws}/workflow-runs")
        records={r["workflow_name"]:r for r in runs if r["entity_id"]==task}
        self.assertEqual(records["Parent"]["result"],"failed")
        self.assertEqual(records["Child"]["result"],"rolled_back")
        links=self.request(f"/api/w/{self.ws}/workflow-run-links")
        self.assertTrue(any(l["parent_workflow"]=="Parent" for l in links))
