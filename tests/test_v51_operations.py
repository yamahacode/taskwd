"""Operations API is admin-only; backup/restore rehearsal never edits supplied source."""
import hashlib
from pathlib import Path
from test_forms import TestInternalForms
import tempfile
import shutil
import acceptance_v51

class TestV51Operations(TestInternalForms):
    def test_admin_health_and_privacy(self):
        result=self.admin.request(self.root+"/operations/readiness")
        self.assertTrue(result["database_integrity"],result)
        self.assertEqual(result["status"],"healthy")
        self.assertNotIn("TOKEN",str(result))
        self.assertNotIn("taskafdy.sqlite3",str(result))
        user=self.add_user()
        user.request(self.root+"/operations/readiness",error=403)
        other=self.add_user("viewer")
        other.request(self.root+"/operations/readiness",error=403)
        self.admin.request(self.root+"/operations/readiness","POST",{},error=405)

    def test_rehearse_v49_database_with_preupgrade_backup(self):
        fixture=Path(__file__).resolve().parent/"fixtures"/"legacy_v49_sample.sqlite3"
        with tempfile.TemporaryDirectory() as td:
            copy=Path(td)/"source.sqlite3"
            shutil.copy2(fixture,copy)
            checksum=hashlib.sha256(copy.read_bytes()).hexdigest()
            result=acceptance_v51.run(copy)
            self.assertTrue(result["database_acceptance_passed"],result)
            self.assertTrue(result["backup_restore"]["passed"])
            self.assertFalse(result["production_signoff"])
            self.assertEqual(checksum,hashlib.sha256(copy.read_bytes()).hexdigest())
