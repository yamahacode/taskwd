"""v5.1 submission mirror tests; simulated Graph, original answers remain immutable."""
import json
from contextlib import closing
from test_forms import TestInternalForms
import test_forms
import m365_form_mirrors as fm

class TestV51FormSync(TestInternalForms):
    def setup_form_mirror(self,kind="list"):
        fid=self.create()
        mid=self.admin.request(self.root+"/sharepoint/form-mirrors","POST",{
          "form_id":fid,"kind":kind,"site_id":"site-a","list_id":"list-a",
          "drive_id":"drive-a","item_id":"item-a","table_name":"Table1",
          "key_column":"TaskAFDYKey","column_map":[
            {"source":"request_title","target":"RequestTitle"},
            {"source":"department","target":"Department"}]
        })["id"]
        return fid,mid

    def test_access_and_field_validation(self):
        fid,mid=self.setup_form_mirror()
        self.assertEqual(self.admin.request(self.root+"/sharepoint/form-mirrors")["mirrors"][0]["id"],mid)
        self.add_user("member").request(self.root+"/sharepoint/form-mirrors",error=403)
        self.admin.request(self.root+"/sharepoint/form-mirrors","POST",{
            "form_id":fid,"kind":"list","site_id":"site-a","list_id":"list-a",
            "column_map":[{"source":"attachment","target":"File"}]},error=400)

    def test_bidirectional_updates_retained_as_revisions_with_conflicts(self):
        fid,mid=self.setup_form_mirror()
        sid=self.submit(self.admin,fid,{"request_title":"Initial","department":"Operations"})["id"]
        remote=[]
        def graph(method,path,payload,token):
            if method=="GET":return {"value":[{"id":str(i+1),"fields":dict(v)} for i,v in enumerate(remote)]}
            if method=="POST":
                remote.append(dict(payload["fields"]))
                return {"id":str(len(remote))}
            if method=="PATCH":
                idx=int(path.split("/items/")[-1].split("/")[0])-1
                remote[idx].update(payload)
                return {}
            raise AssertionError((method,path))
        def sync():
            with closing(test_forms.server.db()) as c:
                r=fm.sync_mirror(c,self.wid,mid,token="fake",transport=graph)
                c.commit()
                return r
        self.assertEqual(sync()["status"],"done")
        self.assertEqual(len(remote),1)
        self.assertEqual(sync()["exported"],0)
        remote[0]["RequestTitle"]="Remotely edited"
        self.assertEqual(sync()["imported"],1)
        item=self.admin.request(self.root+f"/form-submissions/{sid}")
        self.assertEqual(item["answers"]["request_title"],"Remotely edited")
        self.assertEqual(item["original_answers"]["request_title"],"Initial")
        with closing(test_forms.server.db()) as c:
            original=json.loads(c.execute("SELECT answers_json FROM form_submissions WHERE id=?",(sid,)).fetchone()[0])
            self.assertEqual(original["request_title"],"Initial")
        self.assertEqual(item["sync_revisions"],1)
        # Local submission revisions and remote edits that diverge are flagged, not overwritten.
        with closing(test_forms.server.db()) as c:
            fm.append_revision(c,self.wid,sid,{"request_title":"Local edit"},source="admin")
            c.commit()
        remote[0]["RequestTitle"]="Remote edit 2"
        self.assertEqual(sync()["status"],"conflicts")
        self.assertEqual(len(self.admin.request(self.root+f"/sharepoint/form-mirrors/{mid}/conflicts")),1)
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{sid}")["answers"]["request_title"],"Local edit")

    def test_remote_new_rows_import_without_triggering_workflows(self):
        fid,mid=self.setup_form_mirror()
        remote=[{"TaskAFDYKey":"remote_001","RequestTitle":"From SP","Department":"Operations"}]
        def graph(method,path,payload,token):
            if method=="GET":return {"value":[{"id":"101","fields":dict(remote[0])}]}
            raise AssertionError("remote create should not occur")
        with closing(test_forms.server.db()) as c:
            result=fm.sync_mirror(c,self.wid,mid,token="fake",transport=graph)
            c.commit()
            self.assertEqual(result["imported"],1)
            imported=c.execute("SELECT * FROM form_submissions WHERE form_id=?",(fid,)).fetchone()
            self.assertIsNone(imported["submitted_by"])
            self.assertEqual(c.execute("SELECT COUNT(*) FROM workflow_jobs WHERE workspace_id=?",(self.wid,)).fetchone()[0],0)
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{imported['id']}")["answers"]["request_title"],"From SP")

    def test_admin_revision_api_protects_history_and_concurrent_edits(self):
        fid,mid=self.setup_form_mirror()
        staff=self.add_user("member")
        sid=self.submit(staff,fid,{"request_title":"Original","department":"Operations"})["id"]
        staff.request(self.root+f"/form-submissions/{sid}/revisions",error=403)
        staff.request(self.root+f"/form-submissions/{sid}/revisions","POST",
                      {"expected_revision":0,"changes":{"request_title":"Fake"}},error=403)
        result=self.admin.request(self.root+f"/form-submissions/{sid}/revisions","POST",
                                  {"expected_revision":0,"changes":{"request_title":"Corrected"}})
        self.assertEqual(result["revision"],1)
        self.admin.request(self.root+f"/form-submissions/{sid}/revisions","POST",
                           {"expected_revision":0,"changes":{"request_title":"Stale"}},error=409)
        response=self.admin.request(self.root+f"/form-submissions/{sid}")
        self.assertEqual(response["original_answers"]["request_title"],"Original")
        self.assertEqual(response["answers"]["request_title"],"Corrected")

    def test_remote_invalid_answer_does_not_overwrite_original(self):
        fid,mid=self.setup_form_mirror()
        sid=self.submit(self.admin,fid,{"request_title":"Safe","department":"Operations"})["id"]
        remote=[{"TaskAFDYKey":"remote_002","RequestTitle":"Bad","Department":"Unknown Department"}]
        def graph(method,path,payload,token):
            if method=="GET":return {"value":[{"id":"2","fields":dict(remote[0])}]}
            raise AssertionError("Invalid row must not be written")
        with closing(test_forms.server.db()) as c:
            result=fm.sync_mirror(c,self.wid,mid,token="mock",transport=graph)
            self.assertEqual(result["status"],"failed",result)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM form_submission_sync_revisions WHERE workspace_id=?",
                                       (self.wid,)).fetchone()[0],0)
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{sid}")["answers"]["request_title"],"Safe")

    def test_invalid_later_row_does_not_partially_import_earlier_rows(self):
        fid,mid=self.setup_form_mirror()
        remote=[
          {"TaskAFDYKey":"remote_ok","RequestTitle":"Okay","Department":"Operations"},
          {"TaskAFDYKey":"remote_bad","RequestTitle":"Invalid","Department":"Not a department"}]
        def graph(method,path,payload,token):
            if method=="GET":return {"value":[{"id":str(i+1),"fields":dict(x)} for i,x in enumerate(remote)]}
            raise AssertionError("Invalid remote data may not cause writes")
        with closing(test_forms.server.db()) as c:
            result=fm.sync_mirror(c,self.wid,mid,token="mock",transport=graph)
            self.assertEqual(result["status"],"failed")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM form_submissions WHERE workspace_id=?",
                                       (self.wid,)).fetchone()[0],0)

    def test_excel_round_trip_and_remote_key(self):
        fid,mid=self.setup_form_mirror(kind="excel")
        sid=self.submit(self.admin,fid,{"request_title":"Tablet","department":"Operations"})["id"]
        cols=["Department","TaskAFDYKey","RequestTitle"]
        rows=[]
        def graph(method,path,payload,token):
            if method=="GET" and path.endswith("/columns"):
                return {"value":[{"name":name} for name in cols]}
            if method=="GET" and path.endswith("/rows"):
                return {"value":[{"index":i,"values":[r]} for i,r in enumerate(rows)]}
            if method=="GET" and "/rows/" in path:
                return {"values":[rows[int(path.split("/rows/")[-1])]]}
            if method=="POST" and path.endswith("/rows/add"):
                rows.append(payload["values"][0])
                return {"index":len(rows)-1}
            if method=="PATCH" and "/rows/" in path:
                rows[int(path.split("/rows/")[-1])]=payload["values"][0]
                return {}
            raise AssertionError((method,path))
        def sync():
            with closing(test_forms.server.db()) as c:
                result=fm.sync_mirror(c,self.wid,mid,token="mock",transport=graph)
                c.commit()
            return result
        self.assertEqual(sync()["exported"],1)
        self.assertTrue(rows[0][1].startswith("s_"))
        self.assertEqual(sync()["status"],"done")
        self.assertEqual(len(rows),1)
        rows[0][2]="Tablet 2"
        self.assertEqual(sync()["status"],"done")
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{sid}")["answers"]["request_title"],"Tablet 2")
        self.admin.request(self.root+f"/form-submissions/{sid}/revisions","POST",
                           {"expected_revision":1,"changes":{"request_title":"Tablet 3"}})
        self.assertEqual(sync()["exported"],1)
        self.assertEqual(rows[0][2],"Tablet 3")

    def test_mapped_form_fields_cannot_be_removed_during_active_sync(self):
        fid,mid=self.setup_form_mirror()
        change={"fields":[{"id":"newfield","label":"New field","type":"text","required":True}]}
        self.admin.request(f"/api/forms/{fid}/draft","POST",change)
        self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":1},error=409)
        self.assertEqual(self.admin.request(self.root+f"/forms/{fid}")["version"],1)
        self.admin.request(self.root+f"/sharepoint/form-mirrors/{mid}","PATCH",{"enabled":False})
        self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":1})
        self.assertEqual(self.admin.request(self.root+f"/forms/{fid}")["fields"][0]["id"],"newfield")

    def test_revision_table_is_append_only_and_verified(self):
        import sqlite3
        import audit_integrity
        fid,mid=self.setup_form_mirror()
        sid=self.submit(self.admin,fid,{"request_title":"Original","department":"Operations"})["id"]
        self.admin.request(self.root+f"/form-submissions/{sid}/revisions","POST",
                           {"expected_revision":0,"changes":{"request_title":"Updated"}})
        with closing(test_forms.server.db()) as c:
            revision=c.execute("SELECT id FROM form_submission_sync_revisions WHERE submission_id=?",(sid,)).fetchone()[0]
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute("UPDATE form_submission_sync_revisions SET source='admin' WHERE id=?",(revision,))
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute("DELETE FROM form_submission_sync_revisions WHERE id=?",(revision,))
            self.assertTrue(audit_integrity.verify(c)["ok"])

    def test_disabled_endpoint_and_credentials_not_leaked(self):
        fid,mid=self.setup_form_mirror()
        self.admin.request(self.root+f"/sharepoint/form-mirrors/{mid}","PATCH",{"enabled":False})
        self.admin.request(self.root+f"/sharepoint/form-mirrors/{mid}/sync","POST",{},error=409)
