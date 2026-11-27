"""Migration and backup/restore tests against the untouched v4.3 schema."""
import importlib.util
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from contextlib import closing
import subprocess,sys
import manage
import server

class TestMigrationRestore(unittest.TestCase):
    def test_v43_snapshot_upgrades_without_losing_rows_then_restores(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp=Path(tmp)
            fixture=Path(__file__).resolve().parent/"fixtures"/"legacy_v43.sqlite3"
            legacy=temp/"legacy.sqlite3"
            import shutil
            shutil.copyfile(fixture,legacy)
            before=temp/"before.sqlite3"
            manage.snapshot(legacy,before)
            original=server.DB_PATH
            try:
                server.DB_PATH=legacy
                server.init_db()
            finally:server.DB_PATH=original
            manage.verify(legacy)
            with closing(sqlite3.connect(legacy)) as c:
                self.assertEqual(c.execute("SELECT name FROM workspaces WHERE id=1").fetchone()[0],
                                 "Legacy Workspace")
                self.assertIn("data_collections",{r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")})
                self.assertIn("workflow_jobs",{r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")})
            restored=temp/"restored.sqlite3"
            manage.restore(before,restored,acknowledged=True)
            manage.verify(restored)
            with closing(sqlite3.connect(restored)) as c:
                self.assertEqual(c.execute("SELECT email FROM users WHERE id=1").fetchone()[0],
                                 "legacy@example.com")
