"""Design system safeguards for locally bundled TaskAFDY UI."""
import unittest
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"

def contrast(a, b):
    def rgb(h):
        h=h.lstrip("#")
        channels=[int(h[i:i+2],16)/255 for i in (0,2,4)]
        return [v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in channels]
    def lum(h):
        r,g,b=rgb(h)
        return .2126*r+.7152*g+.0722*b
    hi,lo=sorted((lum(a),lum(b)),reverse=True)
    return (hi+.05)/(lo+.05)

class LocalDesignSystemTests(unittest.TestCase):
    def test_local_stylesheets_load_in_correct_order(self):
        html=(STATIC/"index.html").read_text()
        self.assertLess(html.index('href="/tokens.css"'),html.index('href="/styles.css"'))
        self.assertLess(html.index('href="/styles.css"'),html.index('href="/components.css"'))
        self.assertNotIn("https://",html)
        self.assertNotIn("http://",html)

    def test_tokens_have_single_canonical_light_dark_definition(self):
        tokens=(STATIC/"tokens.css").read_text()
        self.assertEqual(len(re.findall(r"(?m)^:root\s*\{",tokens)),1)
        self.assertEqual(len(re.findall(r'(?m)^:root\[data-theme="dark"\]\s*\{',tokens)),1)
        for token in ("--accent:", "--bg:", "--panel:", "--text:", "--radius-control:",
                      "--font-ui:", "--space-1:", "--space-3:", "--ds-focus:",
                      "--ds-danger-surface:"):
            self.assertIn(token,tokens)
        base=(STATIC/"styles.css").read_text()
        self.assertNotRegex(base,r"(?m)^:root\s*\{")
        self.assertNotRegex(base,r'(?m)^:root\[data-theme="dark"\]\s*\{')

    def test_keyboard_motion_and_visibility(self):
        css=(STATIC/"components.css").read_text()
        for pattern in ("focus-visible","prefers-reduced-motion", "forced-colors", "aria-invalid",
                        ".wf-step-panel", ".fb-field-shell", ".fb-property-body",
                        ".setting-row", ".modal", ".toast", ".btn", ".nav-link"):
            self.assertIn(pattern,css)
        self.assertNotIn("@import",css)
        self.assertNotIn("url(https:",css)

    def test_offline_assets_are_precached(self):
        sw=(STATIC/"service-worker.js").read_text()
        self.assertIn('"/tokens.css"',sw)
        self.assertIn('"/components.css"',sw)

    def test_minimum_contrast_for_critical_tokens(self):
        self.assertGreaterEqual(contrast("#006D9F", "#FFFFFF"),4.5)
        self.assertGreaterEqual(contrast("#096FA3", "#FFFFFF"),4.5)
        self.assertGreaterEqual(contrast("#8DE1FF", "#122536"),4.5)

    def test_license_gate_and_manual(self):
        doc=(ROOT/"LOCAL_DESIGN_SYSTEM.md").read_text()
        for phrase in ("Apollo", "not verified", "No Apollo", "offline", "Workflow Builder",
                       "Form Builder", "Data Setup"):
            self.assertIn(phrase,doc)
        self.assertTrue((ROOT/"DESIGN_SYSTEM_ACCEPTANCE.md").is_file())

if __name__=="__main__": unittest.main()
