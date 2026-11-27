"""Fail-closed verification of the owner-provisioned historical snapshot gate."""
import hashlib
import io
import json
import os
import sys
import sqlite3
import tempfile
from contextlib import closing
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from release_snapshot_acceptance import execute, validate_source, main


class SnapshotGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        self.source = self.root / "approved.sqlite3"
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript("""CREATE TABLE users(id INTEGER); CREATE TABLE workspaces(id INTEGER);
                              CREATE TABLE tasks(id INTEGER); CREATE TABLE form_submissions(id INTEGER);
                              INSERT INTO users VALUES (1); INSERT INTO workspaces VALUES (1);
                              INSERT INTO tasks VALUES (1); INSERT INTO form_submissions VALUES (1);""")
        self.expected = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.rehearse = Mock(return_value={"migration": {"ok": True}, "backup_restore": {"passed": True}})

    def test_approved_snapshot_awaits_human_review_even_after_pass(self):
        receipt = execute(str(self.source), self.expected, str(self.checkout), self.rehearse)
        self.assertEqual(receipt["status"], "AWAITING_OWNER_REVIEW")
        self.assertTrue(receipt["source_unchanged"])
        self.assertNotIn("database_path", receipt)
        self.assertEqual(self.rehearse.call_count, 1)
        self.assertNotEqual(self.rehearse.call_args.args[0], self.source)

    def test_hash_mismatch_fails_closed_without_rehearsal(self):
        receipt = execute(str(self.source), "0" * 64, str(self.checkout), self.rehearse)
        self.assertEqual(receipt["status"], "BLOCKED")
        self.rehearse.assert_not_called()

    def test_reject_snapshot_inside_checkout(self):
        candidate = self.checkout / "committed.sqlite3"
        candidate.write_bytes(self.source.read_bytes())
        with self.assertRaises(ValueError):
            validate_source(candidate, self.checkout, hashlib.sha256(candidate.read_bytes()).hexdigest())

    def test_no_real_history_does_not_certify(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("DELETE FROM form_submissions")
            db.commit()
        expected = hashlib.sha256(self.source.read_bytes()).hexdigest()
        receipt = execute(str(self.source), expected, str(self.checkout), self.rehearse)
        self.assertEqual(receipt["status"], "BLOCKED_INCOMPLETE_EVIDENCE")

    def test_failed_restore_does_not_certify(self):
        self.rehearse.return_value = {"migration": {"ok": True}, "backup_restore": {"passed": False}}
        receipt = execute(str(self.source), self.expected, str(self.checkout), self.rehearse)
        self.assertEqual(receipt["status"], "BLOCKED_INCOMPLETE_EVIDENCE")

    def test_missing_snapshot_does_not_certify(self):
        receipt = execute(str(self.root / "missing.sqlite3"), self.expected, str(self.checkout), self.rehearse)
        self.assertEqual(receipt["status"], "BLOCKED")


    def test_reject_wal_sidecar_even_when_main_file_hash_matches(self):
        wal = Path(str(self.source) + "-wal")
        wal.write_bytes(b"unapproved WAL data")
        receipt = execute(str(self.source), self.expected, str(self.checkout), self.rehearse)
        self.assertEqual(receipt["status"], "BLOCKED")
        self.rehearse.assert_not_called()

    def test_reject_journal_and_shm_sidecars(self):
        for suffix in ("-shm", "-journal"):
            with self.subTest(suffix=suffix):
                marker = Path(str(self.source) + suffix)
                marker.write_bytes(b"unapproved sidecar")
                with self.assertRaises(ValueError):
                    validate_source(self.source, self.checkout, self.expected)
                marker.unlink()

    def test_report_collision_cannot_overwrite_approved_snapshot(self):
        original = self.source.read_bytes()
        args = ["gate", "--database", str(self.source), "--sha256", self.expected,
                "--workspace", str(self.checkout), "--report", str(self.source)]
        with patch.object(sys, "argv", args), patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(main(), 1)
        self.assertEqual(self.source.read_bytes(), original)

    def test_existing_report_hardlink_and_symlink_cannot_be_overwritten(self):
        original = self.source.read_bytes()
        for linked in (self.root / "hardlink.json", self.root / "symlink.json"):
            if "hardlink" in linked.name:
                os.link(self.source, linked)
            else:
                linked.symlink_to(self.source)
            args = ["gate", "--database", str(self.source), "--sha256", self.expected,
                    "--workspace", str(self.checkout), "--report", str(linked)]
            with patch.object(sys, "argv", args), patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(main(), 1)
            self.assertEqual(self.source.read_bytes(), original)

    def test_rehearsal_prints_never_reach_actions_log(self):
        def noisy_rehearsal(_stage):
            print("SENSITIVE ABSOLUTE PATH /private/business.sqlite3")
            print("SENSITIVE ERROR DETAILS", file=sys.stderr)
            return {"migration": {"ok": True}, "backup_restore": {"passed": True}}
        with patch("sys.stdout", new_callable=io.StringIO) as stdout, patch("sys.stderr", new_callable=io.StringIO) as stderr:
            receipt = execute(str(self.source), self.expected, str(self.checkout), noisy_rehearsal)
        self.assertEqual(receipt["status"], "AWAITING_OWNER_REVIEW")
        self.assertNotIn("SENSITIVE", stdout.getvalue() + stderr.getvalue())

    def test_missing_rehearsal_module_is_recorded_as_blocking_failure(self):
        # Simulate an unavailable root module; a valid snapshot must never
        # receive provisional approval when the actual migration cannot run.
        with patch.dict(sys.modules, {"acceptance_v51": None}):
            receipt = execute(str(self.source), self.expected, str(self.checkout))
        self.assertEqual(receipt["status"], "BLOCKED")
        self.assertEqual(receipt["failure_type"], "ModuleNotFoundError")
        self.assertFalse(receipt["migration_rehearsal_passed"])

    def test_direct_script_imports_real_acceptance_module_without_pythonpath(self):
        import subprocess
        command = [sys.executable, str(Path(__file__).resolve().parent / "release_snapshot_acceptance.py"),
                   "--database", str(self.source), "--sha256", self.expected,
                   "--workspace", str(self.checkout), "--report", str(self.root / "receipt.json")]
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
        self.assertNotIn("ModuleNotFoundError", result.stdout + result.stderr)
        with (self.root / "receipt.json").open(encoding="utf-8") as receipt_file:
            receipt = json.load(receipt_file)
        self.assertNotEqual(receipt.get("failure_type"), "ModuleNotFoundError")


if __name__ == "__main__":
    unittest.main()
