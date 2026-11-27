"""Verify a rehearsal protects the source and exercises a PRE-upgrade restore."""
import hashlib
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
import verify_upgrade


class MigrationRehearsalV481(unittest.TestCase):
    def test_legacy_backup_migration_and_real_preupgrade_restore(self):
        fixture=Path(__file__).parent/"fixtures"/"legacy_v43.sqlite3"
        with tempfile.TemporaryDirectory() as folder:
            original=Path(folder)/"historical.sqlite3"
            shutil.copy2(fixture,original)
            before=hashlib.sha256(original.read_bytes()).hexdigest()
            report=verify_upgrade.rehearse(original)
            after=hashlib.sha256(original.read_bytes()).hexdigest()
            self.assertTrue(report["ok"],report)
            self.assertTrue(report["pre_upgrade_snapshot_valid"])
            self.assertTrue(report["restored_from_pre_upgrade_backup"])
            self.assertEqual(report["restore_mismatches"],[])
            self.assertEqual(before,after)

    def test_refuses_non_sqlite_input_without_modifying_file(self):
        with tempfile.TemporaryDirectory() as folder:
            original=Path(folder)/"bad.sqlite3"
            original.write_bytes(b"not a real sqlite database")
            before=original.read_bytes()
            with self.assertRaisesRegex(ValueError,"readable SQLite"):
                verify_upgrade.rehearse(original)
            self.assertEqual(original.read_bytes(),before)
