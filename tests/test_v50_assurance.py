"""Extended Microsoft 365 safety regressions: SSRF, permissions, retries, retention."""
from contextlib import closing
import time
from test_forms import TestInternalForms
import test_forms
import m365_mirrors as mirrors

class TestV50Assurance(TestInternalForms):
    def prepare(self):
        cid=self.admin.request(self.root+"/data-setup","POST",{
            "name":"Synced contacts","slug":"synced_contacts",
            "fields":[{"key":"name","label":"Name","type":"text","required":True}]})["id"]
        mid=self.admin.request(self.root+"/sharepoint/mirrors","POST",{
            "collection_id":cid,"kind":"list","site_id":"site-1","list_id":"list-1",
            "key_column":"TaskAFDYKey",
            "column_map":[{"source":"name","target":"Title"}]})["id"]
        return cid,mid

    def run_mirror(self,mid,graph):
        with closing(test_forms.server.db()) as c:
            result=mirrors.sync_mirror(c,self.wid,mid,token="secret-must-not-appear",transport=graph)
            c.commit()
        return result

    def test_wrong_workspace_and_member_cannot_create_or_sync(self):
        cid,mid=self.prepare()
        member=self.add_user("member")
        member.request(self.root+"/sharepoint/mirrors",error=403)
        member.request(self.root+f"/sharepoint/mirrors/{mid}/sync","POST",error=403)
        self.admin.request(self.root+"/sharepoint/mirrors","POST",{
            "collection_id":9999999,"kind":"list","site_id":"site","list_id":"list",
            "column_map":[{"source":"name","target":"Title"}]},error=400)
        self.admin.request(self.root+f"/sharepoint/mirrors/{mid}/sync","POST",error=409)

    def test_graph_next_link_rejected_without_external_request(self):
        cid,mid=self.prepare()
        attempted=[]
        def graph(method,path,payload,token):
            attempted.append(path)
            return {"value":[],"@odata.nextLink":"https://evil.invalid/exfiltrate"}
        result=self.run_mirror(mid,graph)
        self.assertEqual(result["status"],"failed")
        self.assertEqual(len(attempted),1)
        self.assertNotIn("secret-must-not-appear",result["error"])

    def test_duplicate_remote_keys_halt_without_touching_records(self):
        cid,mid=self.prepare()
        def graph(method,path,payload,token):
            return {"value":[{"id":"1","fields":{"TaskAFDYKey":"same","Title":"A"}},
                             {"id":"2","fields":{"TaskAFDYKey":"same","Title":"B"}}]}
        self.assertEqual(self.run_mirror(mid,graph)["status"],"failed")
        self.assertEqual(self.admin.request(self.root+f"/data-setup/{cid}/records"),[])

    def test_unreliable_post_reconciles_with_persisted_key(self):
        cid,mid=self.prepare()
        self.admin.request(self.root+f"/data-setup/{cid}/records","POST",{"values":{"name":"Amy"}})
        remote=[]
        count=[0]
        def graph(method,path,payload,token):
            if method=="GET":
                return {"value":[{"id":str(i+1),"fields":r} for i,r in enumerate(remote)]}
            if method=="POST":
                remote.append(dict(payload["fields"]))
                count[0]+=1
                raise ValueError("Network lost immediately after remote creation")
            raise AssertionError((method,path))
        self.assertEqual(self.run_mirror(mid,graph)["status"],"failed")
        self.assertEqual(len(remote),1)
        self.assertEqual(self.run_mirror(mid,graph)["status"],"done")
        self.assertEqual(len(remote),1)
        self.assertEqual(count[0],1)

    def test_remote_deletion_never_deletes_local_record(self):
        cid,mid=self.prepare()
        self.admin.request(self.root+f"/data-setup/{cid}/records","POST",{"values":{"name":"Keep me"}})
        remote=[]
        def graph(method,path,payload,token):
            if method=="GET":return {"value":[{"id":str(i+1),"fields":r} for i,r in enumerate(remote)]}
            if method=="POST":
                remote.append(dict(payload["fields"]))
                return {"id":str(len(remote))}
            raise AssertionError((method,path))
        self.assertEqual(self.run_mirror(mid,graph)["status"],"done")
        remote.clear()
        self.assertEqual(self.run_mirror(mid,graph)["status"],"conflicts")
        self.assertEqual(self.admin.request(self.root+f"/data-setup/{cid}/records")[0]["values"]["name"],"Keep me")

    def test_lease_blocks_overlapping_jobs(self):
        cid,mid=self.prepare()
        with closing(test_forms.server.db()) as c:
            c.execute("INSERT INTO m365_mirror_locks(mirror_id,owner,expires_at) VALUES(?,?,?)",
                      (mid,"someone_else",int(time.time())+500))
            c.commit()
            with self.assertRaisesRegex(ValueError,"already synchronizing"):
                mirrors.sync_mirror(c,self.wid,mid,token="fake",transport=lambda *a: {})
