"""Audit check must reject a trigger with the correct name but no protection."""
import sqlite3
import unittest
import audit_integrity


class AuditGuardV481(unittest.TestCase):
    def test_forged_trigger_is_detected(self):
        c=sqlite3.connect(":memory:")
        for name in audit_integrity.GUARDED_TABLES:
            c.execute(f"CREATE TABLE {name} (id INTEGER PRIMARY KEY)")
        audit_integrity.schema(c)
        self.assertTrue(audit_integrity.verify(c)["ok"], audit_integrity.verify(c))
        c.execute("DROP TRIGGER protect_workflow_runs_update")
        c.execute("""CREATE TRIGGER protect_workflow_runs_update
                     BEFORE UPDATE ON workflow_runs BEGIN SELECT 1; END""")
        result=audit_integrity.verify(c)
        self.assertFalse(result["ok"])
        self.assertIn("Modified audit guard: protect_workflow_runs_update",
                      result["issues"])
        c.close()
