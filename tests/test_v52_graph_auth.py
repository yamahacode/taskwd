"""v5.2 Microsoft Graph OAuth unit tests. No real Microsoft requests."""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import m365_auth
import m365_connector


TENANT = "12345678-1234-1234-1234-123456789abc"
CLIENT = "87654321-4321-4321-4321-abcdefabcdef"


class GraphAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache = Path(self.temp.name) / "refresh.json"
        self.env = patch.dict(os.environ, {
            "TASKAFDY_GRAPH_AUTH_MODE":"client_credentials",
            "TASKAFDY_GRAPH_TENANT_ID":TENANT,
            "TASKAFDY_GRAPH_CLIENT_ID":CLIENT,
            "TASKAFDY_GRAPH_CLIENT_SECRET":"local-placeholder-secret"}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        m365_auth._CACHE.clear()

    def test_client_credentials_auto_acquisition_and_cache(self):
        seen=[]
        def fake(url, body):
            seen.append((url,body))
            return {"access_token":"unit-app-token","expires_in":3600}
        with patch.object(m365_auth,"_post_form", side_effect=fake):
            self.assertEqual(m365_auth.get_access_token("/sites/a/lists/b"), "unit-app-token")
            self.assertEqual(m365_auth.get_access_token("/sites/a/lists/b"), "unit-app-token")
            self.assertEqual(len(seen),1)
            self.assertEqual(seen[0][1]["grant_type"],"client_credentials")
            self.assertEqual(seen[0][1]["scope"],"https://graph.microsoft.com/.default")
            # Expiry forces renewal (without retaining credentials in database).
            for key in list(m365_auth._CACHE):
                token,_=m365_auth._CACHE[key]
                m365_auth._CACHE[key]=(token,0)
            self.assertEqual(m365_auth.get_access_token("/sites/a"),"unit-app-token")
            self.assertEqual(len(seen),2)

    def test_tenant_change_does_not_reuse_old_token(self):
        calls=[]
        def fake(url, body):
            calls.append(url)
            return {"access_token":"token-" + str(len(calls)),"expires_in":3600}
        with patch.object(m365_auth,"_post_form",side_effect=fake):
            self.assertEqual(m365_auth.get_access_token("/sites/a"),"token-1")
            os.environ["TASKAFDY_GRAPH_TENANT_ID"]="aaaaaaaa-1234-1234-1234-123456789abc"
            self.assertEqual(m365_auth.get_access_token("/sites/a"),"token-2")
        self.assertNotEqual(calls[0],calls[1])

    def test_excel_requires_delegated(self):
        with patch.object(m365_auth,"_post_form") as post:
            with self.assertRaisesRegex(m365_auth.GraphAuthError,"delegated"):
                m365_auth.get_access_token("/drives/x/items/y/workbook/tables/t/rows")
            post.assert_not_called()

    def test_delegated_refresh_rotates_and_restricts_storage(self):
        os.environ.update({
            "TASKAFDY_GRAPH_AUTH_MODE":"delegated",
            "TASKAFDY_GRAPH_SCOPES":"offline_access User.Read Files.ReadWrite",
            "TASKAFDY_GRAPH_TOKEN_FILE":str(self.cache)})
        self.cache.write_text(json.dumps({"refresh_token":"test-refresh-token-old"}))
        self.cache.chmod(0o600)
        seen=[]
        def fake(url,body):
            seen.append(body)
            return {"access_token":"unit-delegated-token","expires_in":3600,
                    "refresh_token":"test-refresh-token-new"}
        with patch.object(m365_auth,"_post_form",side_effect=fake):
            token=m365_auth.get_access_token("/drives/x/items/y/workbook/tables/t/rows")
        self.assertEqual(token,"unit-delegated-token")
        self.assertEqual(seen[0]["grant_type"],"refresh_token")
        self.assertEqual(json.loads(self.cache.read_text())["refresh_token"],
                         "test-refresh-token-new")
        if os.name=="posix":
            self.assertEqual(self.cache.stat().st_mode & 0o777,0o600)
        self.assertEqual(m365_auth.public_status()["mode"],"delegated")
        self.assertNotIn("test-refresh",repr(m365_auth.public_status()))

    def test_cache_file_rejects_public_permissions(self):
        os.environ.update({"TASKAFDY_GRAPH_AUTH_MODE":"delegated",
                          "TASKAFDY_GRAPH_SCOPES":"offline_access Files.ReadWrite",
                          "TASKAFDY_GRAPH_TOKEN_FILE":str(self.cache)})
        self.cache.write_text(json.dumps({"refresh_token":"refresh-token-shhh"}))
        if os.name=="posix":
            self.cache.chmod(0o644)
            with self.assertRaisesRegex(m365_auth.GraphAuthError,"chmod 600"):
                m365_auth.get_access_token("/workbook/tables")
        else:
            self.assertTrue(True)

    def test_missing_delegated_login_fails_safe(self):
        os.environ.update({"TASKAFDY_GRAPH_AUTH_MODE":"delegated",
                          "TASKAFDY_GRAPH_SCOPES":"offline_access Files.ReadWrite",
                          "TASKAFDY_GRAPH_TOKEN_FILE":str(self.cache)})
        with patch.object(m365_auth,"_post_form") as post:
            with self.assertRaisesRegex(m365_auth.GraphAuthError,"login"):
                m365_auth.get_access_token("/workbook/tables")
            post.assert_not_called()

    def test_legacy_token_still_supported(self):
        os.environ.update({"TASKAFDY_GRAPH_AUTH_MODE":"legacy",
                          "TASKAFDY_GRAPH_ACCESS_TOKEN":"older-token"})
        self.assertEqual(m365_auth.get_access_token("/workbook/tables"),"older-token")
        self.assertNotIn("older-token",str(m365_auth.public_status()))

    def test_dynamic_graph_call_only_passes_token_to_transport(self):
        seen=[]
        def graph(method,path,payload,token):
            seen.append(token)
            return {"value":[]}
        with patch.object(m365_auth,"get_access_token",return_value="oauth-unit-token"):
            result=m365_connector.graph_call("GET","/sites/abc/lists",
                           transport=graph)
        self.assertEqual(result,{"value":[]})
        self.assertEqual(seen,["oauth-unit-token"])

    def test_device_enrollment_writes_private_refresh_file(self):
        os.environ.update({"TASKAFDY_GRAPH_AUTH_MODE":"delegated",
                          "TASKAFDY_GRAPH_SCOPES":"offline_access Files.ReadWrite",
                          "TASKAFDY_GRAPH_TOKEN_FILE":str(self.cache)})
        prints=[]
        def fake(url,body):
            if url.endswith("/devicecode"):
                return {"device_code":"device-secret","user_code":"ABCD-EFGH","interval":5}
            return {"access_token":"unit-delegated-token","expires_in":3600,
                    "refresh_token":"unit-device-refresh"}
        m365_auth.enroll_device(transport=fake,printer=prints.append,sleeper=lambda seconds:None)
        self.assertIn("ABCD-EFGH",prints[0])
        self.assertNotIn("device-secret","".join(prints))
        self.assertEqual(json.loads(self.cache.read_text())["refresh_token"],
                         "unit-device-refresh")

    def test_errors_do_not_echo_secrets(self):
        def fake(url,body):
            return {"error":"some sensitive token","error_description":"don't print token"}
        with patch.object(m365_auth,"_post_form",side_effect=fake):
            with self.assertRaises(m365_auth.GraphAuthError) as cm:
                m365_auth.get_access_token("/sites/example")
        self.assertNotIn("sensitive token",str(cm.exception))

    def test_invalid_scopes_rejected(self):
        os.environ.update({"TASKAFDY_GRAPH_AUTH_MODE":"delegated",
                          "TASKAFDY_GRAPH_SCOPES":"Files.ReadWrite",
                          "TASKAFDY_GRAPH_TOKEN_FILE":str(self.cache)})
        with self.assertRaisesRegex(m365_auth.GraphAuthError,"offline_access"):
            m365_auth.get_access_token("/sites/example")


if __name__=="__main__": unittest.main()
