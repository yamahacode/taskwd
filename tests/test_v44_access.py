"""Targeted v4.4 administrative access and CSRF regression tests."""
from test_forms import TestInternalForms

class TestV44Access(TestInternalForms):
    def test_member_cannot_manage_data_or_sharepoint(self):
        member=self.add_user(role="member")
        member.request(self.root+"/data-setup",error=403)
        member.request(self.root+"/data-setup","POST",{
            "name":"Private","slug":"private","fields":[{"key":"v","label":"V","type":"text"}]},error=403)
        member.request(self.root+"/sharepoint",error=403)
        member.request(self.root+"/workflow-jobs",error=403)
        member.request(self.root+"/governance-audit",error=403)
        member.request(self.root+"/data-settings","PATCH",{
            "retention_days":180,"approval_required":True},error=403)

    def test_missing_csrf_fails_data_setup_write(self):
        token=self.admin.csrf
        try:
            self.admin.csrf=""
            self.admin.request(self.root+"/data-setup","POST",{
                "name":"CSRF","slug":"csrf","fields":[{"key":"v","label":"V","type":"text"}]},error=403)
        finally:self.admin.csrf=token
        self.assertFalse(any(x["slug"]=="csrf" for x in
                             self.admin.request(self.root+"/data-setup")["collections"]))
