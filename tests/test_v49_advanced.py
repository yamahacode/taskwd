"""v4.9 Data Setup, permissions, relationships, conditional forms and autofill."""
from test_forms import TestInternalForms

class TestV49AdvancedDataForms(TestInternalForms):
    def page(self,name="Inventory",slug="inventory",fields=None):
        return self.admin.request(self.root+"/data-builder","POST",{
            "kind":"page","name":name,"slug":slug,
            "fields":fields or [{"key":"label","label":"Label","type":"text","required":True}]
        })

    def test_custom_pages_default_private_then_published_role_scoped(self):
        page=self.page()
        pid=page["id"]
        member=self.add_user("member")
        viewer=self.add_user("viewer")
        self.assertEqual(member.request(self.root+"/pages"),[])
        member.request(self.root+f"/pages/{pid}/records",error=404)
        self.admin.request(self.root+f"/pages/{pid}","PATCH",{
            "read_roles":["member","viewer"],"write_roles":["member"]})
        self.assertEqual(member.request(self.root+"/pages")[0]["id"],pid)
        self.assertEqual(viewer.request(self.root+"/pages")[0]["id"],pid)
        record=member.request(self.root+f"/pages/{pid}/records","POST",
                              {"values":{"label":"Employee record"}})
        self.assertEqual(viewer.request(self.root+f"/pages/{pid}/records")[0]["id"],record["id"])
        viewer.request(self.root+f"/pages/{pid}/records","POST",
                       {"values":{"label":"No"}},error=403)
        member.request(self.root+f"/pages/{pid}","PATCH",{"read_roles":["member"]},error=403)
        self.admin.request(self.root+f"/data-setup/{page['collection_id']}","DELETE")
        member.request(self.root+f"/pages/{pid}/records",error=404)
        self.assertEqual(len(self.admin.request(self.root+f"/data-setup/{page['collection_id']}/records")),1)

    def test_relation_fields_scoped_and_reject_dangling_ids(self):
        target=self.page(name="Departments",slug="departments")
        target_record=self.admin.request(self.root+f"/data-setup/{target['collection_id']}/records",
            "POST",{"values":{"label":"Operations"}})["id"]
        parent=self.page(name="Employees",slug="employees",fields=[
            {"key":"employee","label":"Employee","type":"text","required":True,"max_length":80},
            {"key":"department","label":"Department","type":"relation","required":True,
             "target_collection_id":target["collection_id"]},
            {"key":"level","label":"Level","type":"select","required":False,"options":["Junior","Senior"]},
            {"key":"score","label":"Score","type":"number","required":False,"min_value":0,"max_value":10}
        ])
        url=self.root+f"/data-setup/{parent['collection_id']}/records"
        self.admin.request(url,"POST",{"values":{"employee":"Taylor","department":999,"level":"Junior"}},error=400)
        self.admin.request(url,"POST",{"values":{"employee":"Taylor","department":target_record,"level":"Invalid"}},error=400)
        self.admin.request(url,"POST",{"values":{"employee":"Taylor","department":target_record,"score":12}},error=400)
        self.assertEqual(self.admin.request(url,"POST",{"values":{"employee":"Taylor","department":target_record,"level":"Senior","score":8}})["ok"],True)
        self.assertEqual(self.admin.request(url)[0]["values"]["department"],target_record)
        other=self.add_user("member")
        other.request(self.root+f"/data-setup/{parent['collection_id']}/records",error=403)

    def test_chained_and_compound_conditions_preserve_hidden_answers(self):
        fields=[
            {"id":"department","label":"Department","type":"select","options":["IT","HR"]},
            {"id":"urgent","label":"Urgent","type":"checkbox","show_if":{"field":"department","equals":"IT"}},
            {"id":"details","label":"Details","type":"text","required":True,
             "show_if":{"all":[{"field":"department","equals":"IT"},{"field":"urgent","equals":True}]}},
            {"id":"notes","label":"Notes","type":"text","show_if":{"any":[
                {"field":"department","equals":"HR"},{"field":"urgent","equals":True}]}}
        ]
        fid=self.create(fields=fields)
        member=self.add_user()
        sid=self.submit(member,fid,{"department":"HR","urgent":True,"details":"hidden","notes":"shown"})["id"]
        self.assertEqual(member.request(self.root+f"/form-submissions/{sid}")["answers"],
                         {"department":"HR","notes":"shown"})
        member.request(self.root+f"/forms/{fid}/submissions","POST",
            {"answers":{"department":"IT","urgent":True}},error=400)
        self.assertTrue(self.submit(member,fid,{"department":"IT","urgent":True,"details":"abc"})["ok"])
        self.admin.request(self.root+"/forms","POST",{"name":"Bad dependencies","status":"draft","fields":[
            {"id":"one","label":"One","type":"text","show_if":{"field":"two","equals":"IT"}},
            {"id":"two","label":"Two","type":"select","options":["IT","HR"]}]},error=400)

    def test_form_autofill_public_page_only_and_preserve_submission_versions(self):
        page=self.page(name="Directory",slug="directory",fields=[
            {"key":"staff_id","label":"Staff ID","type":"text","required":True},
            {"key":"full_name","label":"Full Name","type":"text","required":True},
            {"key":"email","label":"Email","type":"email","required":False}])
        self.admin.request(self.root+f"/data-setup/{page['collection_id']}/records","POST",
            {"values":{"staff_id":"E-14","full_name":"Ada","email":"ada@example.org"}})
        fid=self.create(fields=[
            {"id":"staff_id","label":"Staff ID","type":"text","required":True},
            {"id":"name","label":"Name","type":"text","required":True},
            {"id":"email","label":"Email","type":"email"}])
        config={"collection_id":page["collection_id"],"lookup_form_field":"staff_id",
                "lookup_record_field":"staff_id","field_map":{"name":"full_name","email":"email"}}
        self.admin.request(f"/api/forms/{fid}/draft","POST",{"autofill":config})
        current=self.admin.request(self.root+f"/forms/{fid}")
        self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":current["version"]})
        member=self.add_user("member")
        member.request(self.root+f"/forms/{fid}/autofill","POST",{"lookup_value":"E-14"},error=403)
        self.admin.request(self.root+f"/pages/{page['id']}","PATCH",
            {"read_roles":["member"],"write_roles":[]})
        filled=member.request(self.root+f"/forms/{fid}/autofill","POST",{"lookup_value":"E-14"})
        self.assertEqual(filled["answers"],{"name":"Ada","email":"ada@example.org"})
        member.request(self.root+f"/forms/{fid}/autofill","POST",{"lookup_value":"unknown"},error=404)
        sid=self.submit(member,fid,{"staff_id":"E-14",**filled["answers"]})["id"]
        self.assertEqual(member.request(self.root+f"/form-submissions/{sid}")["form_version"],2)
        self.admin.request(f"/api/forms/{fid}/draft","POST",{"autofill":None})
        current=self.admin.request(self.root+f"/forms/{fid}")
        self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":current["version"]})
        self.assertEqual(member.request(self.root+f"/form-submissions/{sid}")["answers"]["name"],"Ada")


    def test_autofill_rejects_cross_workspace_and_schema_breakage(self):
        source=self.page(name="Shared",slug="shared",fields=[
            {"key":"employee_code","label":"Employee code","type":"text"},
            {"key":"employee_name","label":"Employee name","type":"text"}])
        fid=self.create(fields=[
            {"id":"code","label":"Code","type":"text"},
            {"id":"name","label":"Name","type":"text"}])
        config={"collection_id":source["collection_id"],"lookup_form_field":"code",
                "lookup_record_field":"employee_code","field_map":{"name":"employee_name"}}
        self.admin.request(f"/api/forms/{fid}/draft","POST",{"autofill":config})
        current=self.admin.request(self.root+f"/forms/{fid}")
        self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":current["version"]})
        base=self.root+f"/data-setup/{source['collection_id']}"
        self.admin.request(base,"PATCH",{"name":"Shared","slug":"shared","fields":[
            {"key":"employee_code","label":"Employee code","type":"text"}]},error=400)
        with __import__("contextlib").closing(__import__("test_forms").server.db()) as db:
            self.assertEqual(len(__import__("json").loads(
                db.execute("SELECT fields_json FROM data_collections WHERE id=?",(source["collection_id"],)).fetchone()[0])),2)
        self.admin.request(f"/api/forms/{fid}/draft","POST",{"autofill":{
            **config,"collection_id":999999}},error=409)
        self.admin.request(f"/api/forms/{fid}/draft","POST",{"autofill":{
            **config,"field_map":{"name":"nonexistent"}}},error=409)

    def test_strict_page_acl_and_source_validation(self):
        page=self.page()
        bad=[{"read_roles":["member"],"write_roles":["viewer"]},
             {"read_roles":[],"write_roles":["member"]},
             {"read_roles":[["member"]],"write_roles":[]}]
        for payload in bad:
            self.admin.request(self.root+f"/pages/{page['id']}","PATCH",payload,error=400)
        self.admin.request(self.root+f"/data-setup/{page['collection_id']}","PATCH",{
            "name":"Inventory","slug":"inventory","fields":[
                {"key":"label","label":"Label","type":"text","max_length":3}]})
        self.admin.request(self.root+f"/data-setup/{page['collection_id']}/records",
            "POST",{"values":{"label":"Too long"}},error=400)
