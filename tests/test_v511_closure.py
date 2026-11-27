"""Closure-assurance checks; must fail safely and never certify missing live evidence."""
import hashlib
import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

import manage
import closure_verify
import ops_monitor


class ClosureAssuranceTests(unittest.TestCase):
    def test_restore_keeps_damaged_bytes_even_without_existing_backup_dir(self):
        fixture=Path(__file__).parent/"fixtures"/"legacy_v49_sample.sqlite3"
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"production.sqlite3"
            original=b"broken database bytes from a disk incident"
            dest.write_bytes(original)
            self.assertFalse((Path(folder)/"backups").exists())
            manage.restore(fixture,dest,acknowledged=True)
            self.assertTrue(manage.verify(dest))
            copies=list((Path(folder)/"backups").glob("before-restore-*.sqlite3"))
            self.assertEqual(len(copies),1)
            self.assertEqual(copies[0].read_bytes(),original)

    def test_automatic_acceptance_cannot_certify_missing_real_evidence(self):
        result=closure_verify.run()
        self.assertFalse(result["production_signoff"])
        self.assertEqual(result["gates"]["actual_database"]["state"],"blocked")
        self.assertEqual(result["gates"]["independent_security"]["state"],"blocked")
        self.assertEqual(result["gates"]["live_microsoft_365"]["state"],"blocked")
        self.assertEqual(result["gates"]["installed_browser"]["state"],"blocked")

    def test_migration_rehearsal_records_evidence_but_not_owner_signoff(self):
        fixture=Path(__file__).parent/"fixtures"/"legacy_v49_sample.sqlite3"
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/"historical-copy.sqlite3"
            db.write_bytes(fixture.read_bytes())
            before=hashlib.sha256(db.read_bytes()).hexdigest()
            result=closure_verify.run(database=db)
            after=hashlib.sha256(db.read_bytes()).hexdigest()
            self.assertEqual(before,after)
            self.assertEqual(result["gates"]["actual_database"]["state"],"awaiting_owner_review")
            self.assertTrue(result["database_rehearsal"]["database_acceptance_passed"])
            self.assertFalse(result["production_signoff"])
            self.assertNotIn(str(db),json.dumps(result))

    def test_health_requires_recoverable_recent_external_backup(self):
        fixture=Path(__file__).parent/"fixtures"/"legacy_v49_sample.sqlite3"
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/"working.sqlite3"
            db.write_bytes(fixture.read_bytes())
            backup_dir=Path(folder)/"backups"
            backup_dir.mkdir()
            missing=ops_monitor.run(db,backup_dir=backup_dir)
            self.assertEqual(missing["status"],"attention")
            self.assertIn("No valid backup available",missing["warnings"])
            manage.snapshot(db,backup_dir/"backup-01.sqlite3")
            good=ops_monitor.run(db,backup_dir=backup_dir)
            self.assertEqual(good["backup"]["status"],"healthy")
            self.assertTrue(good["database_integrity"])

    def test_invalid_backup_never_counts_as_recoverable(self):
        fixture=Path(__file__).parent/"fixtures"/"legacy_v49_sample.sqlite3"
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/"working.sqlite3"
            db.write_bytes(fixture.read_bytes())
            backups=Path(folder)/"backups"
            backups.mkdir()
            (backups/"backup-new.sqlite3").write_bytes(b"corrupted")
            result=ops_monitor.run(db,backup_dir=backups)
            self.assertEqual(result["backup"]["status"],"invalid")
            self.assertEqual(result["status"],"attention")


    def test_monitor_on_initialized_current_database_is_offline_and_healthy(self):
        import server
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            previous=server.DB_PATH
            try:
                server.DB_PATH=root/"fresh-v51.sqlite3"
                server.init_db()
            finally:
                server.DB_PATH=previous
            bdir=root/"offsite-backup-simulation"
            bdir.mkdir()
            manage.snapshot(root/"fresh-v51.sqlite3",bdir/"recent.sqlite3")
            report=ops_monitor.run(root/"fresh-v51.sqlite3",backup_dir=bdir)
            self.assertEqual(report["local_operations"]["status"],"healthy",report)
            self.assertTrue(report["database_integrity"])
            self.assertEqual(report["backup"]["status"],"healthy")

    def test_browser_receipt_does_not_equal_signoff(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt=Path(folder)/"browser.json"
            receipt.write_text(json.dumps({"ok":True,"run":"native localhost browser",
              "checks":["signup","Work Board drag-and-drop","Form Builder drag-and-drop"]}))
            report=closure_verify.run(browser_report=receipt)
            self.assertEqual(report["gates"]["installed_browser"]["state"],"awaiting_device_review")
            self.assertFalse(report["production_signoff"])

    def test_corrupted_newer_backup_keeps_monitor_in_attention_state(self):
        fixture=Path(__file__).parent/"fixtures"/"legacy_v49_sample.sqlite3"
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/"working.sqlite3"
            db.write_bytes(fixture.read_bytes())
            backups=Path(folder)/"backups"
            backups.mkdir()
            manage.snapshot(db,backups/"backup-old.sqlite3")
            time.sleep(0.02)
            (backups/"backup-new.sqlite3").write_bytes(b"corrupted recent backup")
            result=ops_monitor.run(db,backup_dir=backups)
            self.assertEqual(result["backup"]["status"],"degraded")
            self.assertEqual(result["status"],"attention")
            self.assertIn("Some backup files are invalid",result["warnings"])

    def test_missing_graph_or_security_evidence_is_not_waived(self):
        result=closure_verify.run()
        self.assertEqual(result["remaining_gates"],6)
        self.assertFalse(result["production_signoff"])

if __name__=="__main__": unittest.main()
