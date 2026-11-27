"""Fresh v4.9 fixture migration and recovery with untouched source verification."""
import hashlib
import tempfile
import shutil
import unittest
from pathlib import Path
import verify_upgrade
class TestV50Upgrade(unittest.TestCase):
    def test_v49_to_v50_preserves_legacy_rows_and_preupgrade_restore(self):
        fixture=Path(__file__).resolve().parent/"fixtures"/"legacy_v49_sample.sqlite3"
        with tempfile.TemporaryDirectory() as td:
            original=Path(td)/"legacy.sqlite3"
            shutil.copy2(fixture,original)
            before=hashlib.sha256(original.read_bytes()).hexdigest()
            report=verify_upgrade.rehearse(original)
            self.assertTrue(report["ok"],report)
            self.assertEqual(report["mismatches"],[])
            self.assertEqual(report["restore_mismatches"],[])
            self.assertTrue(report["restored_from_pre_upgrade_backup"])
            self.assertEqual(before,hashlib.sha256(original.read_bytes()).hexdigest())
