"""Extra safety checks for the historical acceptance runner."""
import importlib.util
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("local_acceptance",ROOT/"run_local_acceptance.py")
runner=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

class HardenedAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        base=Path(self.t.name)
        self.app=base/"staging-app"
        self.app.mkdir()
        for rel in ("server.py","acceptance_v51.py","manage.py","ops_monitor.py",
                    "tests/browser_native_acceptance_v481.py"):
            path=self.app/rel
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text("# fixture\\n")
        self.db=base/"independent-backup.sqlite3"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY, name TEXT)")
            conn.execute("INSERT INTO sample(name) VALUES ('example')")
        self.report=base/"result.json"

    def test_approval_is_required(self):
        with self.assertRaisesRegex(ValueError,"confirm-backup-copy"):
            runner.run(self.app,db=self.db)

    def test_configured_live_database_is_rejected(self):
        with patch.dict(os.environ,{"TASKAFDY_DB":str(self.db)}):
            with self.assertRaisesRegex(ValueError,"active database"):
                runner.run(self.app,db=self.db,confirmed_copy=True)

    def test_wal_sidecar_is_rejected(self):
        (Path(str(self.db)+"-wal")).write_bytes(b"uncheckpointed")
        with self.assertRaisesRegex(ValueError,"WAL sidecars"):
            runner.run(self.app,db=self.db,confirmed_copy=True)

    def test_symlink_is_rejected(self):
        alias=self.db.with_name("alias.sqlite3")
        try:
            alias.symlink_to(self.db)
        except OSError:
            self.skipTest("symlinks disabled")
        with self.assertRaisesRegex(ValueError,"Symlink"):
            runner.run(self.app,db=alias,confirmed_copy=True)

    def test_report_cannot_overwrite_existing_file(self):
        self.report.write_text("ORIGINAL")
        with self.assertRaises(FileExistsError):
            runner.safe_write_json(self.report,{"ok":True})
        self.assertEqual(self.report.read_text(),"ORIGINAL")

    def test_report_must_be_json(self):
        with self.assertRaises(ValueError):
            runner.safe_write_json(self.db,{"ok":True})
        self.assertTrue(self.db.is_file())

    def test_private_report_permissions(self):
        runner.safe_write_json(self.report,{"production_signoff":False})
        self.assertFalse(json.loads(self.report.read_text())["production_signoff"])
        if os.name!="nt":
            self.assertEqual(self.report.stat().st_mode & 0o777,0o600)

if __name__=="__main__":
    unittest.main()
