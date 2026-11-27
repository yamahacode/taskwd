"""Offline contract checks for the F05 read-only tenant probe."""
import unittest
from unittest.mock import patch
import m365_live_probe
import m365_auth

class LiveProbeContracts(unittest.TestCase):
    def test_list_and_excel_endpoints_read_only_and_redacted(self):
        paths=[]
        def fake(method,path):
            paths.append((method,path))
            return {"value":[{"id":"do-not-log-records","fields":{"private":"do-not-log"}}]}
        with patch.object(m365_auth,"auth_mode",return_value="delegated"), patch.object(m365_auth,"configured",return_value=True):
            report=m365_live_probe.check_connection("abc","listid","drive","item","table",graph_call=fake)
        self.assertEqual([m for m,p in paths],["GET","GET"])
        self.assertEqual(report["sharepoint_list"],"reachable_read_only")
        self.assertEqual(report["excel_table"],"reachable_read_only")
        self.assertNotIn("private",str(report))
        self.assertFalse(report["f05_live_sync_accepted"])
    def test_bad_identifiers_never_call_remote(self):
        def fake(*args): self.fail("Network should not be used")
        result=m365_live_probe.check_connection(site_id="//localhost",list_id="x",graph_call=fake)
        self.assertEqual(result["sharepoint_list"],"failed")
    def test_remote_unavailable_status_and_no_raw_exception(self):
        def fake(*args): raise ValueError("Bearer SECRET_STAY_HIDDEN")
        result=m365_live_probe.check_connection(site_id="site",list_id="list",graph_call=fake)
        self.assertEqual(result["sharepoint_list"],"failed")
        self.assertNotIn("SECRET_STAY_HIDDEN",str(result))

if __name__=="__main__":
    unittest.main()
