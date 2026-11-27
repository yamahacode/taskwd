"""Regression checks for screenshot-inspired TaskAFDY visual theme."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "static/styles.css").read_text(encoding="utf-8")
JS = (ROOT / "static/app.js").read_text(encoding="utf-8")
HTML = (ROOT / "static/index.html").read_text(encoding="utf-8")

class TestReferenceStyle(unittest.TestCase):
    def test_reference_theme_has_navy_palette_and_neutral_surfaces(self):
        self.assertIn("/* TaskAFDY reference-inspired clean workspace", CSS)
        for token in ("--accent-strong:#142c90", "--bg:#f5f6f9", "--sidebar:#2b2a3d"):
            self.assertIn(token, CSS)

    def test_desktop_rail_can_expand_without_losing_navigation(self):
        self.assertIn('data-action="toggle-rail"', JS)
        self.assertIn('case "toggle-rail":', JS)
        self.assertIn('data-rail="expanded"', CSS)
        self.assertIn('title="${esc(views[key][0])}"', JS)
        self.assertIn('aria-label="${esc(views[key][0])}"', JS)

    def test_mobile_navigation_is_not_collapsed_by_desktop_rail(self):
        self.assertIn("@media(min-width:901px)", CSS)
        self.assertIn("@media(max-width:900px)", CSS)
        self.assertIn('.sidebar-rail-toggle{display:none}', CSS)

    def test_offline_assets_and_app_logic_still_present(self):
        self.assertIn('src="/app.js"', HTML)
        self.assertIn('href="/styles.css"', HTML)
        self.assertIn("serviceWorker.register", JS)

if __name__ == "__main__":
    unittest.main()
