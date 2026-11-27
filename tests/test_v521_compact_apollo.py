import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"

class CompactApolloTests(unittest.TestCase):
    def test_local_licence_and_icon_assets(self):
        self.assertTrue((ROOT / "third_party" / "apollo-ui-MIT-LICENSE.txt").is_file())
        paths = sorted((STATIC / "apollo-icons").glob("*.svg"))
        self.assertGreaterEqual(len(paths), 15)
        for p in paths:
            s = p.read_text(encoding="utf-8")
            self.assertIn("<svg",s)
            self.assertNotRegex(s.replace("http://www.w3.org/2000/svg", ""), r"<script|<foreignObject|https?://|onload=")

    def test_icons_locally_served_and_precached(self):
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        sw = (STATIC / "service-worker.js").read_text(encoding="utf-8")
        css = (STATIC / "compact-apollo.css").read_text(encoding="utf-8")
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn("/compact-apollo.css", server)
        self.assertIn('/compact-apollo.css', sw)
        self.assertIn('/compact-apollo.css', html)
        self.assertIn('.apollo-ui-icon',css)
        for icon in (STATIC / "apollo-icons").glob("*.svg"):
            self.assertIn('/apollo-icons/'+icon.name, sw)
            self.assertIn('/apollo-icons/'+icon.name, server)
            self.assertIn('/apollo-icons/'+icon.name,css)

    def test_legible_navigation_and_accessible_icons(self):
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn('class="nav-label"',app)
        self.assertIn('aria-hidden="true"',app)
        self.assertIn('apollo-ui-icon-',app)
        self.assertIn('aria-label="Open navigation menu"',app)

    def test_compact_style_preserves_touch_targets_and_themes(self):
        css=(STATIC / "compact-apollo.css").read_text(encoding="utf-8")
        tokens=(STATIC / "tokens.css").read_text(encoding="utf-8")
        self.assertIn('min-height: 44px', css)
        self.assertIn('prefers-reduced-motion', css)
        self.assertIn('data-theme="dark"',tokens)
        self.assertIn('--accent:#009FE3',tokens)
        self.assertNotIn('@import url',css)

if __name__=="__main__":
    unittest.main()
