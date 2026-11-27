"""Regression checks for the v5.1.2 embedded documentation page."""
from pathlib import Path
import unittest

BASE = Path(__file__).resolve().parents[1]

class DocumentationTests(unittest.TestCase):
    def test_integrated_help_is_navigable(self):
        js=(BASE/"static/app.js").read_text(encoding="utf-8")
        self.assertIn('documentation:["Help & Documentation"',js)
        self.assertIn('["settings","documentation"]',js)
        self.assertIn('case "documentation":return documentationPage();',js)
        self.assertIn('function documentationPage(){',js)

    def test_install_and_recovery_are_documented(self):
        js=(BASE/"static/app.js").read_text(encoding="utf-8")
        for text in ('manage.py backup','manage.py verify','manage.py restore',
                     '--server-stopped','acceptance_v51.py','TASKAFDY_DB'):
            # Docs and the extended guide are both shipped, allowing deeper instructions.
            corpus=js+(BASE/"DATABASE_INSTALL_BACKUP_GUIDE.md").read_text(encoding="utf-8")
            self.assertIn(text,corpus)

    def test_release_title_and_service_worker_cache(self):
        html=(BASE/"static/index.html").read_text(encoding="utf-8")
        worker=(BASE/"static/service-worker.js").read_text(encoding="utf-8")
        self.assertIn('v5.4',html)
        self.assertIn('taskafdy-studio-v5.4',worker)
        self.assertNotIn('Advanced Data Setup & Forms</title>',html)

    def test_app_manual_and_audit_reports_exist(self):
        for name in ("APP_USER_MANUAL.md", "FULL_APP_AUDIT_V5_1_2.md",
                     "HISTORICAL_DATABASE_ACCEPTANCE.md", "DATABASE_INSTALL_BACKUP_GUIDE.md"):
            self.assertTrue((BASE/name).is_file(),name)

if __name__=="__main__":
    unittest.main()
