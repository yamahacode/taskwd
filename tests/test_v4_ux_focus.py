"""Focused UI: guard against redundant surface text and inaccessible icon actions."""
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"static"
APP=(ROOT/"app.js").read_text()
WF=(ROOT/"workflow_ui.js").read_text()
FORMS=(ROOT/"forms_ui.js").read_text()
CSS=(ROOT/"styles.css").read_text()

class TestFocusedUx(unittest.TestCase):
    def test_single_dashboard_summary_instead_of_promotional_hero(self):
        self.assertNotIn("Keep work moving.",APP)
        self.assertNotIn("WORKSPACE PROGRESS",APP)
        self.assertIn('class="card overview-focus"',APP)

    def test_team_explanation_is_optional(self):
        self.assertIn('<details class="inline-help"',APP)
        self.assertNotIn('class="card team-guidance"',APP)

    def test_actions_keep_names_for_assistive_technology(self):
        for text in ('Download PDF for','Email invoice','Remove ${esc(m.name)} from workspace','Edit task ${esc(t.title)}'):
            self.assertIn(text, APP)
        self.assertIn("icon-action", APP)

    def test_work_items_have_one_create_cta(self):
        start=APP.index('function workItemsPage(){')
        end=APP.index('function workItemDetailPage(){')
        section=APP[start:end]
        self.assertEqual(section.count('primary("Create Work Item","new-work-item")'),1)
        self.assertNotIn('work-help-note',section)

    def test_form_builder_avoids_fake_interactive_control(self):
        self.assertNotIn("Submit form preview</button>",FORMS)
        self.assertIn('class="settings-advanced"',FORMS)
        self.assertNotIn("fb-privacy-note",FORMS)

    def test_admin_surface_has_no_duplicate_large_promo(self):
        self.assertNotIn("admin-hero",WF)
        self.assertNotIn("fb-admin-promo",APP)

    def test_mobile_create_is_contextual(self):
        self.assertIn('function mobileCreateAction(view)',APP)
        for action in ('workitems:"new-work-item"','tasks:"new-task"','invoices:"new-invoice"'):
            self.assertIn(action,APP)
        self.assertIn('data-action="${mobileCreateAction(S.view)}"',APP)

    def test_helpers_preserve_keyboard_and_touch_access(self):
        for phrase in (".icon-action",":focus-visible",".sr-only","min-height:44px"):
            self.assertIn(phrase,CSS)

if __name__=="__main__": unittest.main()
