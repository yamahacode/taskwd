"""v4.5 dynamic page/form wizard API security and lifecycle tests."""
from test_forms import TestInternalForms

class TestV45Builder(TestInternalForms):
    def test_page_create_record_extend_schema_and_archive(self):
        base=self.root+"/data-builder"
        payload={"kind":"page","name":"Equipment","slug":"equipment",
            "fields":[{"key":"item","label":"Item","type":"text","required":True}]}
        created=self.admin.request(base,"POST",payload)
        self.assertEqual(created["kind"],"page")
        self.admin.request(base,"POST",payload,error=409)
        page=self.admin.request(base)["pages"][0]
        self.assertEqual(page["collection_id"],created["collection_id"])
        endpoint=self.root+"/data-setup/"+str(created["collection_id"])
        self.admin.request(endpoint+"/records","POST",{"values":{"item":"Laptop"}})
        self.admin.request(endpoint,"PATCH",{"name":"Equipment","slug":"equipment",
            "fields":[payload["fields"][0],
                      {"key":"serial","label":"Serial","type":"text","required":False}]})
        record=self.admin.request(endpoint+"/records")[0]
        self.assertEqual(record["values"]["item"],"Laptop")
        self.admin.request(endpoint,"DELETE")
        self.assertEqual(self.admin.request(endpoint+"/records")[0]["id"],record["id"])
        self.assertTrue(self.admin.request(base)["pages"][0]["archived_at"])

    def test_form_wizard_creates_editable_draft(self):
        created=self.admin.request(self.root+"/data-builder","POST",{
          "kind":"form","name":"Safety Check","slug":"safety_check",
          "fields":[{"key":"name","label":"Name","type":"text","required":True},
                    {"key":"date","label":"Date","type":"date","required":False}]})
        self.assertEqual(created["kind"],"form")
        form=self.admin.request(self.root+"/forms/"+str(created["id"]))
        self.assertEqual(form["status"],"draft")
        self.assertEqual([f["id"] for f in form["fields"]],["name","date"])

    def test_reject_bad_columns_and_member_access(self):
        payload={"kind":"page","name":"Invalid","slug":"invalid",
                 "fields":[{"key":"bad;drop","label":"Bad","type":"text"}]}
        self.admin.request(self.root+"/data-builder","POST",payload,error=400)
        self.admin.request(self.root+"/data-builder","POST",
            {"kind":"form","name":"Bad","slug":"bad","fields":[
                {"key":"x"*33,"label":"Bad","type":"text"}]},error=400)
        member=self.add_user(role="member")
        member.request(self.root+"/data-builder",error=403)
        member.request(self.root+"/data-builder","POST",{
            "kind":"page","name":"Private","slug":"private",
            "fields":[{"key":"secret","label":"Secret","type":"text"}]},error=403)
        self.assertEqual(self.admin.request(self.root+"/data-builder")["pages"],[])
