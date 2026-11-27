"""SharePoint configuration, local outbox and mocked Microsoft Graph exports."""
from test_forms import TestInternalForms, FIELDS
import test_forms
import m365_connector
from contextlib import closing

class TestM365(TestInternalForms):
    def test_sharepoint_submission_queued_and_graph_export(self):
        form=self.create()
        c=self.admin.request(self.root+"/sharepoint/connections","POST",{
            "form_id":form,"kind":"list","site_id":"site-123","list_id":"list-123",
            "column_map":[{"source":"request_title","target":"Title"}]})["id"]
        sid=self.submit(self.admin,form,{"request_title":"=cmd","department":"Operations"})["id"]
        rows=self.admin.request(self.root+"/sharepoint/outbox")
        pending=next(row for row in rows if row["submission_id"]==sid and row["connection_id"]==c)
        self.assertEqual(pending["status"],"pending")
        sent=[]
        def mocked(method,path,payload,token):
            sent.append((method,path,payload))
            return {"id":"remote-1","webUrl":"https://tenant.sharepoint.com/item"}
        with closing(test_forms.server.db()) as conn:
            result=m365_connector.sync_one(conn,self.wid,pending["id"],token="fake-test",transport=mocked)
            conn.commit()
        self.assertEqual(result["status"],"done")
        self.assertEqual(sent[0][0],"POST")
        self.assertEqual(sent[0][2]["fields"]["Title"],"'=cmd")
        self.assertEqual(self.admin.request(self.root+"/sharepoint/outbox")[0]["status"],"done")

    def test_excel_export_sends_row_to_workbook_table(self):
        form=self.create()
        self.admin.request(self.root+"/sharepoint/connections","POST",{
            "form_id":form,"kind":"excel","drive_id":"driveABC","item_id":"workbookXYZ",
            "table_name":"Table1",
            "column_map":[{"source":"request_title","target":"Title"},
                          {"source":"department","target":"Department"}]})
        self.submit(self.admin,form,{"request_title":"New laptop","department":"Operations"})
        calls=[]
        def graph(method,path,payload,token):
            calls.append((method,path,payload))
            return {"index":3}
        with closing(test_forms.server.db()) as conn:
            result=m365_connector.sync_workspace(conn,self.wid,token="dummy",transport=graph)
            conn.commit()
        self.assertEqual(result[0]["status"],"done")
        self.assertIn("/drives/driveABC/items/workbookXYZ/workbook/tables/Table1/rows/add",calls[0][1])
        self.assertEqual(calls[0][2]["values"],[["New laptop","Operations"]])
        with closing(test_forms.server.db()) as conn:
            repeated=m365_connector.sync_workspace(conn,self.wid,token="dummy",transport=graph)
        self.assertEqual(repeated,[])
        self.assertEqual(len(calls),1)

    def test_excel_outbox_preserved_after_graph_error(self):
        form=self.create()
        self.admin.request(self.root+"/sharepoint/connections","POST",{
            "form_id":form,"kind":"excel","drive_id":"drive123","item_id":"workbook123",
            "table_name":"Table1",
            "column_map":[{"source":"request_title","target":"Title"}]})
        self.submit(self.admin,form,{"request_title":"Request","department":"IT","details":"Laptop"})
        def failing(*args):
            raise ValueError("Graph permission denied")
        with closing(test_forms.server.db()) as conn:
            result=m365_connector.sync_workspace(conn,self.wid,token="fake-test",transport=failing)
            conn.commit()
        self.assertEqual(result[0]["status"],"failed")
        self.assertEqual(self.admin.request(self.root+"/sharepoint/outbox")[0]["attempts"],1)
        self.assertEqual(self.admin.request(self.root+"/sharepoint/outbox")[0]["status"],"failed")
