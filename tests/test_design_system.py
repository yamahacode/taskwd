"""Lightweight design-system regression checks (Python standard library only)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "static"
# The canonical theme variables live in tokens.css, while styles.css keeps
# legacy component rules and responsive layout compatibility.
CSS = (ROOT / "styles.css").read_text(encoding="utf-8") + "\n" + (ROOT / "tokens.css").read_text(encoding="utf-8")

class TestDesignSystem(unittest.TestCase):
    def test_compact_radius_tokens_exist(self):
        for rule in (
            "--radius-micro:2px",
            "--radius-control:2px",
            "--radius-surface:4px",
            "--radius-overlay:4px",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, CSS)

    def test_components_use_shared_radius_system(self):
        for selector in (
            ".card,.stat,.overview-stats .stat",
            ".btn,.btn.sm,.top-create",
            ".modal,.palette-box",
            ".board-card,.board-card:hover,.work-row",
            ".nav-link,.workspace-box",
            ".badge,.count-chip,.nav-count",
        ):
            with self.subTest(selector=selector):
                self.assertIn(selector, CSS)

    def test_modern_phone_layout_support(self):
        js=(Path(__file__).resolve().parents[1] / "static" / "app.js").read_text(encoding="utf-8")
        for token in (
            ".mobile-focus-card", ".mobile-board-tabs", ".mobile-dock",
            ".mobile-quick-sheet", ".mobile-create-fab", "env(safe-area-inset-bottom",
            "input:not([type=checkbox]),textarea,select{font-size:16px;",
        ):
            with self.subTest(token=token):
                self.assertIn(token, CSS)
        for token in ("mobileBoardLane", 'case "board-lane"', 'case "quick-add"', 'aria-label="Mobile navigation"'):
            with self.subTest(token=token):
                self.assertIn(token, js)

    def test_corner_values_do_not_exceed_four_px(self):
        import re
        for radius in re.findall(r"border-radius\\s*:\\s*([^;}]*)",CSS):
            for n in re.findall(r"(\\d+)px",radius):
                self.assertLessEqual(int(n),4, f"Found an over-rounded surface: {radius}")

    def test_typography_stays_offline_and_modern(self):
        self.assertIn("--font-ui:", CSS)
        self.assertIn("Segoe UI Variable", CSS)
        self.assertNotIn("@import url(", CSS)
        self.assertNotIn("fonts.googleapis.com", CSS)

    def test_polished_mobile_creation_does_not_cover_content(self):
        js=(Path(__file__).resolve().parents[1] / "static" / "app.js").read_text(encoding="utf-8")
        # Header action precedes the dock, and retains the accessible bottom sheet.
        self.assertLess(js.index('class="mobile-create-fab"'), js.index('class="mobile-dock"'))
        self.assertIn('aria-controls="mobile-quick-sheet"', js)
        self.assertIn('id="mobile-quick-sheet"', js)
        self.assertIn("position:static;right:auto;bottom:auto", CSS)
        self.assertNotIn("scrollbar-gutter:stable", CSS)

    def test_work_progress_and_typography_are_accessible_offline(self):
        js=(Path(__file__).resolve().parents[1] / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('role="progressbar"', js)
        self.assertIn('aria-valuenow="${completion}"', js)
        self.assertIn("font-family:var(--font-ui", CSS)
        self.assertIn("--accent:#009FE3", CSS)

if __name__ == "__main__":
    unittest.main()
