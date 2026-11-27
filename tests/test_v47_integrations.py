"""v4.7 outbound webhooks, read-only external data import and autofill tests."""
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from test_workflows import TestWorkflows, server
import external_integrations as integrations

class TestV47Integrations(TestWorkflows):
    def setUp(self):
        super().setUp()
        self.allow=patch.dict(os.environ,{"TASKAFDY_INTEGRATION_ALLOWED_HOSTS":"webhook.example.org,api.example.org"})
        self.allow.start()
        self.addCleanup(self.allow.stop)

    def coll(self):
        return self.request(f"/api/w/{self.ws}/data-setup","POST",{
            "name":"External contacts","slug":"external_"+str(self.ws),
            "fields":[{"key":"contact_id","label":"ID","type":"text","required":True},
                      {"key":"full_name","label":"Name","type":"text","required":True},
                      {"key":"active","label":"Active","type":"boolean","required":False}]})["id"]

    def test_outgoing_from_workflow_queues_and_signs_and_logs(self):
        hook=self.request(f"/api/w/{self.ws}/outgoing-hooks","POST",{
            "name":"Status notification","url":"https://webhook.example.org/status",
            "fields":["title","priority"]})
        self.assertIn("secret",hook)
        self.assertNotIn("secret",str(self.request(f"/api/w/{self.ws}/outgoing-hooks")))
        flow=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(actions=[
            {"type":"send_webhook","hook_id":hook["id"]}]))["id"]
        task=self.task(title="New case")
        delivery=self.request(f"/api/w/{self.ws}/outgoing-deliveries")[0]
        self.assertEqual(delivery["status"],"pending")
        captures=[]
        def fake(method,url,body=None,headers=None):
            captures.append((method,url,json.loads(body),headers))
            return 200,"application/json",b"{}"
        with patch.object(integrations,"request_https",fake):
            self.assertTrue(integrations.process_next_outgoing(server.db))
        self.assertEqual(self.request(f"/api/w/{self.ws}/outgoing-deliveries")[0]["status"],"done")
        self.assertEqual(captures[0][2]["data"]["title"],"New case")
        self.assertTrue(captures[0][3]["X-TaskAFDY-Signature"].startswith("sha256="))
        self.assertIn("Delivery",str(captures[0][3]))
        self.assertEqual(captures[0][0],"POST")

    def test_outgoing_retries_and_rejects_unsafe_hosts_and_cross_workspace(self):
        self.assertEqual(self.request(f"/api/w/{self.ws}/outgoing-hooks","POST",{
            "name":"Unsafe","url":"http://127.0.0.1/internal"},fail=400)["code"],400)
        hook=self.request(f"/api/w/{self.ws}/outgoing-hooks","POST",{
            "name":"Safe","url":"https://webhook.example.org/notice","fields":[]})
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(actions=[
            {"type":"send_webhook","hook_id":hook["id"]}]))
        self.task()
        with patch.object(integrations,"request_https",return_value=(503,"application/json",b"")):
            integrations.process_next_outgoing(server.db)
        self.assertEqual(self.request(f"/api/w/{self.ws}/outgoing-deliveries")[0]["status"],"retry")
        self.request(f"/api/w/{self.ws}/outgoing-hooks/{hook['id']}","PATCH",{"enabled":False})
        self.assertEqual(self.request(f"/api/w/{self.ws}/outgoing-hooks")[0]["enabled"],0)
        other=self.signup()
        self.assertEqual(self.request(f"/api/w/{other}/outgoing-hooks/{hook['id']}","PATCH",
                         {"enabled":True},fail=404)["code"],404)

    def test_source_import_update_autofill_and_invalid_rows_roll_back(self):
        cid=self.coll()
        sid=self.request(f"/api/w/{self.ws}/integration-sources","POST",{
            "name":"Staff API","kind":"json","url":"https://api.example.org/staff",
            "json_path":"results","collection_id":cid,"source_key":"id","interval_minutes":0,
            "mapping":{"contact_id":"id","full_name":"name","active":"active"}})["id"]
        data={"results":[{"id":"A1","name":"Ada","active":True}]}
        with patch.object(integrations,"request_https",return_value=(200,"application/json",json.dumps(data).encode())):
            result=self.request(f"/api/w/{self.ws}/integration-sources/{sid}/sync","POST",{})
        self.assertEqual(result["status"],"success")
        records=self.request(f"/api/w/{self.ws}/data-setup/{cid}/records")
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]["values"]["full_name"],"Ada")
        match=self.request(f"/api/w/{self.ws}/integration-sources/{sid}/lookup?key=A1")
        self.assertEqual(match["values"]["full_name"],"Ada")
        data={"results":[{"id":"A1","name":"Grace","active":False}]}
        with patch.object(integrations,"request_https",return_value=(200,"application/json",json.dumps(data).encode())):
            result=self.request(f"/api/w/{self.ws}/integration-sources/{sid}/sync","POST",{})
        updated=self.request(f"/api/w/{self.ws}/data-setup/{cid}/records")
        self.assertEqual(len(updated),1)
        self.assertEqual(updated[0]["id"],records[0]["id"])
        self.assertEqual(updated[0]["values"]["full_name"],"Grace")
        data={"results":[{"id":"B2","name":"Valid"},{"id":"C3","name":{}}]}
        with patch.object(integrations,"request_https",return_value=(200,"application/json",json.dumps(data).encode())):
            result=self.request(f"/api/w/{self.ws}/integration-sources/{sid}/sync","POST",{})
        self.assertEqual(result["status"],"failed")
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/data-setup/{cid}/records")),1)

    def test_html_tables_and_readonly_sqlite(self):
        html=b'<html><table><tr><th>id</th><th>name</th></tr><tr><td>K1</td><td>Mina</td></tr></table></html>'
        cid=self.coll()
        source=self.request(f"/api/w/{self.ws}/integration-sources","POST",{
            "name":"Web table","kind":"html","url":"https://api.example.org/table",
            "collection_id":cid,"source_key":"id",
            "mapping":{"contact_id":"id","full_name":"name"}})["id"]
        with patch.object(integrations,"request_https",return_value=(200,"text/html",html)):
            self.assertEqual(self.request(f"/api/w/{self.ws}/integration-sources/{source}/sync","POST",{})["imported"],1)
        with tempfile.TemporaryDirectory() as root:
            path=os.path.join(root,"shared.sqlite3")
            with sqlite3.connect(path) as c:
                c.execute("CREATE TABLE contacts(id TEXT,name TEXT)")
                c.execute("INSERT INTO contacts VALUES('DB1','Nora')")
            with patch.dict(os.environ,{"TASKAFDY_EXTERNAL_DB_DIR":root}):
                source=self.request(f"/api/w/{self.ws}/integration-sources","POST",{
                    "name":"Local records","kind":"sqlite","filename":"shared.sqlite3","table_name":"contacts",
                    "collection_id":cid,"source_key":"id",
                    "mapping":{"contact_id":"id","full_name":"name"}})["id"]
                self.assertEqual(self.request(f"/api/w/{self.ws}/integration-sources/{source}/sync","POST",{})["imported"],1)
                with sqlite3.connect(path) as c:
                    self.assertEqual(c.execute("SELECT count(*) FROM contacts").fetchone()[0],1)

    def test_dns_resolution_private_addresses_are_rejected(self):
        sample=[(2,1,6,"",("127.0.0.1",443))]
        with patch.object(integrations.socket,"getaddrinfo",return_value=sample):
            with self.assertRaisesRegex(ValueError,"private"):
                integrations._ip_for("api.example.org")
        with patch.object(integrations.socket,"getaddrinfo",return_value=[
            (2,1,6,"",("8.8.8.8",443)),
            (2,1,6,"",("127.0.0.1",443))]):
            with self.assertRaises(ValueError):
                integrations._ip_for("api.example.org")

    def test_source_requires_mapping_of_required_fields(self):
        cid=self.coll()
        self.assertEqual(self.request(f"/api/w/{self.ws}/integration-sources","POST",{
            "name":"Incomplete","kind":"json","url":"https://api.example.org/data",
            "collection_id":cid,"source_key":"id","mapping":{"full_name":"name"}},
            fail=400)["code"],400)

    def test_approved_external_host_is_required(self):
        cid=self.coll()
        self.assertEqual(self.request(f"/api/w/{self.ws}/integration-sources","POST",{
            "name":"Private API","kind":"json","url":"https://unapproved.example.net/data",
            "collection_id":cid,"source_key":"id",
            "mapping":{"contact_id":"id","full_name":"name"}},fail=400)["code"],400)
        self.assertEqual(self.request(f"/api/w/{self.ws}/outgoing-hooks","POST",{
            "name":"Nope","url":"https://user:password@webhook.example.org/path","fields":[]},
            fail=400)["code"],400)

    def test_queued_delivery_pins_original_destination(self):
        hook=self.request(f"/api/w/{self.ws}/outgoing-hooks","POST",{
            "name":"Pinned","url":"https://webhook.example.org/original","fields":[]})
        self.request(f"/api/w/{self.ws}/workflows","POST",
                     self.flow(actions=[{"type":"send_webhook","hook_id":hook["id"]}]))
        self.task()
        self.request(f"/api/w/{self.ws}/outgoing-hooks/{hook['id']}","PATCH",
                     {"url":"https://api.example.org/changed"})
        urls=[]
        with patch.object(integrations,"request_https",
              side_effect=lambda method,url,body=None,headers=None:(urls.append(url) or (204,"",b""))):
            integrations.process_next_outgoing(server.db)
        self.assertEqual(urls,["https://webhook.example.org/original"])

    def test_disabled_outgoing_is_not_queued(self):
        hook=self.request(f"/api/w/{self.ws}/outgoing-hooks","POST",{
            "name":"When enabled","url":"https://webhook.example.org/notice","fields":[]})
        self.request(f"/api/w/{self.ws}/outgoing-hooks/{hook['id']}","PATCH",{"enabled":False})
        self.assertEqual(self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(actions=[
            {"type":"send_webhook","hook_id":hook["id"]}]),fail=400)["code"],400)

    def test_admin_only_and_source_validation(self):
        cid=self.coll()
        self.assertEqual(self.request(f"/api/w/{self.ws}/integration-sources","POST",{
            "name":"Blocked","kind":"json","url":"https://127.0.0.1/private",
            "collection_id":cid,"source_key":"id","mapping":{"full_name":"name"}},fail=400)["code"],400)
        with __import__("contextlib").closing(server.db()) as c:
            c.execute("UPDATE members SET role='member' WHERE workspace_id=?",(self.ws,))
            c.commit()
        self.assertEqual(self.request(f"/api/w/{self.ws}/integration-sources",fail=403)["code"],403)
        self.assertEqual(self.request(f"/api/w/{self.ws}/outgoing-hooks",fail=403)["code"],403)

if __name__=="__main__":
    unittest.main()
