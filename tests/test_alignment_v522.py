"""Targeted regression checks for the compact alignment fixes."""
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
APP=(ROOT/"static/app.js").read_text(encoding="utf-8")
CSS=(ROOT/"static/compact-apollo.css").read_text(encoding="utf-8")
SW=(ROOT/"static/service-worker.js").read_text(encoding="utf-8")

class AlignmentTests(unittest.TestCase):
    def test_search_icon_kept_visible_at_narrow_breakpoints(self):
        self.assertIn(".quick-search > .apollo-ui-icon", CSS)
        self.assertIn("display: inline-block !important;", CSS)
        self.assertIn('aria-label="Search workspace (Ctrl or Command K)"', APP)
    def test_custom_page_navigation_has_active_state(self):
        self.assertIn('S.view==="dynamicpage"&&DS.activePage===p.id', APP)
        self.assertIn("""'aria-current="page"'""", APP)
    def test_all_apollo_icon_assets_available_locally(self):
        import re
        used=set(re.findall(r"\.apollo-ui-icon-([a-z-]+)\s*\{", CSS))
        available={p.stem for p in (ROOT/"static/apollo-icons").glob("*.svg")}
        self.assertEqual(used,available)
        self.assertIn('"/apollo-icons/search.svg"', SW)
    def test_closed_mobile_navigation_is_not_focusable(self):
        self.assertIn(".layout .sidebar { visibility: hidden; pointer-events: none; }", CSS)
        self.assertIn(".layout .sidebar.open { visibility: visible; pointer-events: auto; }", CSS)
        self.assertIn('aria-controls="sidebar" aria-expanded="false"', APP)
        self.assertIn('el.setAttribute("aria-expanded","true")', APP)
        self.assertIn('el.setAttribute("aria-expanded","false")', APP)
    def test_local_assets_not_stale_after_update(self):
        self.assertIn("taskafdy-studio-v5.4",SW)
        self.assertIn('"/compact-apollo.css"',SW)
if __name__=="__main__":unittest.main()
