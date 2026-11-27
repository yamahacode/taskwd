"""Acceptance-kit guardrails (no network and no production data)."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/(name+".py"))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class ClosureKitTests(unittest.TestCase):
    def test_fourteen_unique_audit_findings(self):
        r=json.loads((ROOT/"FINDINGS_REGISTER.json").read_text())
        self.assertEqual([f["id"] for f in r["findings"]],[f"F{x:02d}" for x in range(1,15)])
        self.assertFalse(r["production_signoff"])

    def test_no_source_database_without_confirmation(self):
        r=load("run_local_acceptance")
        # The runner checks this before attempting to read an actual DB.
        with self.assertRaises(ValueError):
            r.run(ROOT,db=ROOT/"EVIDENCE_REVIEW_TEMPLATE.json",confirmed_copy=False)

    def test_no_approval_from_blank_evidence(self):
        r=load("review_evidence")
        with tempfile.TemporaryDirectory() as t:
            data=r.check(ROOT/"EVIDENCE_REVIEW_TEMPLATE.json",t)
        self.assertEqual(data["review_ready_count"],0)
        self.assertFalse(data["production_signoff"])
        self.assertEqual(len(data["findings"]),14)

    def test_fixture_reports_do_not_claim_certification(self):
        files=list((ROOT/"evidence"/"fixtures").glob("*.json"))
        self.assertEqual(len(files),2)
        for file in files:
            data=json.loads(file.read_text())
            self.assertFalse(data["production_signoff"])
            self.assertTrue(data["checks"]["historical_backup_rehearsal"]["input_unchanged"])
            self.assertEqual(data["checks"]["historical_backup_rehearsal"]["status"],"PASSED_SAMPLED_TEST")
if __name__=="__main__":
    unittest.main()
