"""Two-person workflow approval, stale draft and bypass prevention."""
from test_forms import TestInternalForms

class TestApprovalFlow(TestInternalForms):
    def test_different_owner_can_approve_and_author_can_publish(self):
        editor=self.add_user(role="admin")
        workflow=self.admin.request(self.root+"/workflows","POST",{
            "name":"Initial","description":"","trigger":"task_created","conditions":[],
            "actions":[{"type":"set_priority","value":"medium"}],"enabled":True})["id"]
        self.admin.request(self.root+"/data-settings","PATCH",{
            "retention_days":365,"approval_required":True})
        editor.request(f"/api/workflows/{workflow}/draft","POST",{"name":"Reviewed change"})
        editor.request(f"/api/workflows/{workflow}/publish","POST",
                       {"expected_version":1},error=409)
        owner_status=self.admin.request(f"/api/workflows/{workflow}/approval")
        self.assertFalse(owner_status["approved"])
        self.admin.request(f"/api/workflows/{workflow}/approval","POST",{})
        self.assertTrue(self.admin.request(f"/api/workflows/{workflow}/approval")["approved"])
        published=editor.request(f"/api/workflows/{workflow}/publish","POST",
                                 {"expected_version":1})
        self.assertEqual(published["version"],2)
        self.assertEqual(self.admin.request(f"/api/workflows/{workflow}")["name"],"Reviewed change")
        # Any later draft change is a different object requiring fresh approval.
        editor.request(f"/api/workflows/{workflow}/draft","POST",{"name":"Edited again"})
        editor.request(f"/api/workflows/{workflow}/publish","POST",
                       {"expected_version":2},error=409)
        self.assertFalse(self.admin.request(f"/api/workflows/{workflow}/approval")["approved"])
