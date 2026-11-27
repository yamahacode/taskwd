"""v4.2 workflow regression and safety tests."""
import unittest
from test_workflows import TestWorkflows

class TestV42(TestWorkflows):
    def test_history_rollback_and_validation(self):
        created=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(enabled=True))
        workflow_id=created["id"]
        versions=self.request(f"/api/workflows/{workflow_id}/versions")
        self.assertEqual([v["version"] for v in versions],[1])
        self.request(f"/api/workflows/{workflow_id}","PATCH",{"name":"Changed"})
        versions=self.request(f"/api/workflows/{workflow_id}/versions")
        self.assertEqual(len(versions),2)
        self.assertTrue(self.request(f"/api/workflows/{workflow_id}/validate","POST",{})["valid"])
        restored=self.request(f"/api/workflows/{workflow_id}/rollback","POST",{"version":1})
        self.assertEqual(restored["version"],3)
        self.assertEqual(self.request(f"/api/workflows/{workflow_id}")["name"],"Routing rule")

    def test_linked_execution_and_cycle_rejection(self):
        child=self.request(f"/api/w/{self.ws}/workflows","POST",{
            **self.flow(actions=[{"type":"set_priority","value":"urgent"}]),
            "name":"Child","custom_controls":[{"key":"source","label":"Source","type":"text","default":"none"}]
        })["id"]
        parent=self.request(f"/api/w/{self.ws}/workflows","POST",{
            **self.flow(actions=[{"type":"run_workflow","workflow_id":child,
                   "input_mapping":{"source":"title"},"on_failure":"fail"}]),
            "name":"Parent"
        })["id"]
        self.request(f"/api/workflows/{child}","PATCH",{
            "actions":[{"type":"run_workflow","workflow_id":parent}]},fail=400)
        task_id=self.task(priority="low")
        self.assertEqual(self.request(f"/api/tasks/{task_id}")["priority"],"urgent")
        links=self.request(f"/api/w/{self.ws}/workflow-run-links")
        self.assertTrue(any(l["parent_workflow"]=="Parent" and l["child_workflow"]=="Child" for l in links))

    def test_child_only_and_continue_on_failure(self):
        child=self.request(f"/api/w/{self.ws}/workflows","POST",{
            **self.flow(actions=[{"type":"set_priority","value":"urgent"}]),
            "name":"Reusable child", "child_only":True
        })["id"]
        first=self.task(priority="low")
        self.assertEqual(self.request(f"/api/tasks/{first}")["priority"],"low")
        self.request(f"/api/w/{self.ws}/workflows","POST",{
            **self.flow(actions=[{"type":"run_workflow","workflow_id":child,
                  "on_failure":"continue","input_mapping":{}}]),"name":"Root"})
        second=self.task(priority="low")
        self.assertEqual(self.request(f"/api/tasks/{second}")["priority"],"urgent")
        self.request(f"/api/workflows/{child}","PATCH",{"enabled":False})
        third=self.task(priority="low")
        self.assertEqual(self.request(f"/api/tasks/{third}")["priority"],"low")
        runs=self.request(f"/api/w/{self.ws}/workflow-runs")
        self.assertTrue(any(r["workflow_name"]=="Root" and r["result"]=="success"
                            and "continued" in r["details"] for r in runs))

    def test_export_responses_xlsx_admin(self):
        import zipfile
        from io import BytesIO
        from urllib.request import Request
        form=self.request(f"/api/w/{self.ws}/forms","POST",{
           "name":"Quick survey","description":"Internal", "status":"published",
           "submit_roles":["owner","admin","member"],
           "fields":[{"id":"q","label":"Feedback","type":"text","required":False}]
        })
        fid=form["id"]
        self.request(f"/api/w/{self.ws}/forms/{fid}/submissions","POST",
                     {"answers":{"q":"=HYPERLINK(1,2)"}})
        with self.opener.open(Request(self.base+f"/api/w/{self.ws}/forms/{fid}/responses.xlsx")) as resp:
            body=resp.read()
            self.assertIn("spreadsheetml",resp.headers["Content-Type"])
        with zipfile.ZipFile(BytesIO(body)) as archive:
            sheet=archive.read("xl/worksheets/sheet1.xml").decode()
            self.assertIn('t="inlineStr"',sheet)
            self.assertIn('=HYPERLINK(1,2)',sheet)

if __name__=="__main__":unittest.main()
