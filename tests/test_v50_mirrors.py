"""Two-way Microsoft Graph mirror regression tests (mock transport; no tenant required)."""
from contextlib import closing
import json
from test_forms import TestInternalForms
import test_forms
import m365_mirrors as mirrors

class TestV50Mirrors(TestInternalForms):
    def make_collection(self):
        return self.admin.request(self.root + "/data-setup", "POST", {
            "name":"Inventory","slug":"inventory_sync",
            "fields":[{"key":"title","label":"Title","type":"text","required":True},
                      {"key":"quantity","label":"Quantity","type":"number","required":False}]
        })["id"]

    def setup_mirror(self, collection_id, kind="list"):
        body={"collection_id":collection_id,"kind":kind,
              "site_id":"site-123","list_id":"list-123",
              "drive_id":"drive-123","item_id":"item-123","table_name":"Table1",
              "key_column":"TaskAFDYKey",
              "column_map":[{"source":"title","target":"Title"},
                            {"source":"quantity","target":"Quantity"}]}
        return self.admin.request(self.root + "/sharepoint/mirrors", "POST", body)["id"]

    def test_admin_only_and_mapping_validation(self):
        cid=self.make_collection()
        mid=self.setup_mirror(cid)
        self.assertEqual(self.admin.request(self.root+"/sharepoint/mirrors")["mirrors"][0]["id"],mid)
        user=self.add_user("member")
        user.request(self.root + "/sharepoint/mirrors",error=403)
        self.admin.request(self.root + "/sharepoint/mirrors","POST",{
            "collection_id":cid,"kind":"list","site_id":"site-123","list_id":"list-123",
            "key_column":"Title","column_map":[{"source":"title","target":"Title"}]},error=400)

    def test_sharepoint_two_way_and_conflict(self):
        cid=self.make_collection()
        mid=self.setup_mirror(cid)
        record_id=self.admin.request(self.root+f"/data-setup/{cid}/records","POST",
                                     {"values":{"title":"Local","quantity":2}})["id"]
        remote=[]
        requests=[]
        def graph(method,path,payload,token):
            requests.append((method,path,payload))
            if method=="GET":return {"value":[{"id":str(i+1),"fields":dict(v)} for i,v in enumerate(remote)]}
            if method=="POST":
                remote.append(dict(payload["fields"]))
                return {"id":str(len(remote))}
            if method=="PATCH":
                remote[int(path.split("/items/")[-1].split("/")[0])-1].update(payload)
                return {}
            raise AssertionError((method,path))
        def run():
            with closing(test_forms.server.db()) as c:
                result=mirrors.sync_mirror(c,self.wid,mid,token="mock",transport=graph)
                c.commit()
            return result
        self.assertEqual(run()["status"],"done")
        self.assertEqual(len(remote),1)
        self.assertTrue(remote[0]["TaskAFDYKey"].startswith("t_"))
        self.assertEqual(run()["status"],"done")
        self.assertEqual(len(remote),1)
        remote[0]["Title"]="From SharePoint"
        self.assertEqual(run()["status"],"done")
        rows=self.admin.request(self.root+f"/data-setup/{cid}/records")
        self.assertEqual(rows[0]["values"]["title"],"From SharePoint")
        self.admin.request(self.root+f"/data-setup/{cid}/records/{record_id}","PATCH",
                           {"values":{"title":"Edited locally","quantity":2}})
        remote[0]["Title"]="Edited remotely"
        res=run()
        self.assertEqual(res["status"],"conflicts")
        self.assertEqual(len(self.admin.request(self.root+"/sharepoint/mirrors/"+str(mid)+"/conflicts")),1)
        self.assertEqual(self.admin.request(self.root+f"/data-setup/{cid}/records")[0]["values"]["title"],"Edited locally")

    def test_excel_requires_stable_key_and_writes_columns_by_name(self):
        cid=self.make_collection()
        mid=self.setup_mirror(cid,kind="excel")
        self.admin.request(self.root+f"/data-setup/{cid}/records","POST",
                           {"values":{"title":"New Laptop","quantity":3}})
        columns=["Quantity","TaskAFDYKey","Title"]
        rows=[]
        def graph(method,path,payload,token):
            if method=="GET" and path.endswith("/columns"):
                return {"value":[{"name":c} for c in columns]}
            if method=="GET" and path.endswith("/rows"):
                return {"value":[{"index":i,"values":[r]} for i,r in enumerate(rows)]}
            if method=="POST" and path.endswith("/rows/add"):
                rows.append(payload["values"][0])
                return {"index":len(rows)-1}
            if method=="PATCH":
                index=int(path.split("/rows/")[-1])
                rows[index]=payload["values"][0]
                return {}
            raise AssertionError((method,path))
        with closing(test_forms.server.db()) as c:
            res=mirrors.sync_mirror(c,self.wid,mid,token="mock",transport=graph)
            c.commit()
        self.assertEqual(res["status"],"done")
        self.assertEqual(rows[0][0],3)
        self.assertEqual(rows[0][2],"New Laptop")
        self.assertTrue(rows[0][1].startswith("t_"))

    def test_mirrored_schema_mapping_cannot_be_removed(self):
        cid=self.make_collection()
        self.setup_mirror(cid)
        self.admin.request(self.root+f"/data-setup/{cid}","PATCH",{
            "name":"Inventory","slug":"inventory_sync",
            "fields":[{"key":"name","label":"Name","type":"text","required":True},
                      {"key":"quantity","label":"Quantity","type":"number","required":False}]},error=400)

    def test_missing_excel_key_fails_safely(self):
        cid=self.make_collection()
        mid=self.setup_mirror(cid,kind="excel")
        def graph(method,path,payload,token):
            if path.endswith("/columns"):return {"value":[{"name":"Title"},{"name":"Quantity"}]}
            raise AssertionError("Should stop before modification")
        with closing(test_forms.server.db()) as c:
            result=mirrors.sync_mirror(c,self.wid,mid,token="mock",transport=graph)
            c.commit()
        self.assertEqual(result["status"],"failed")
        self.assertIn("TaskAFDYKey",result["error"])
