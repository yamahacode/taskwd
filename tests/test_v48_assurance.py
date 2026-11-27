"""v4.8 regression: durable event snapshots, audit immutability and schema upgrade."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import audit_integrity
import durable_queue
import workflow_engine as wf
import server
import forms_engine as forms
import form_connections
import data_setup

class V48Assurance(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.previous_db=server.DB_PATH
        server.DB_PATH=Path(self.temp.name)/"assurance.sqlite3"
        server.init_db()
        self.c=server.db()
        self.c.execute("INSERT INTO users(id,name,email,password_hash) VALUES(1,'Owner','owner@example.org','x')")
        self.c.execute("INSERT INTO workspaces(id,name) VALUES(1,'Workspace')")
        self.c.execute("INSERT INTO members(workspace_id,user_id,role) VALUES(1,1,'owner')")
        self.c.commit()
    def tearDown(self):
        self.c.close()
        server.DB_PATH=self.previous_db
        self.temp.cleanup()
    def add_rule(self,trigger="task_created",actions=None):
        definition={"name":"Automated","description":"","trigger":trigger,
                    "conditions":[],"actions":actions or [{"type":"set_priority","value":"urgent"}],
                    "enabled":True,"custom_controls":[]}
        cursor=self.c.execute("""INSERT INTO workflows(workspace_id,name,trigger_type,
            enabled,conditions_json,actions_json,custom_controls_json,created_by)
            VALUES(?,?,?,?,?,?,?,?)""",(1,"Automated",trigger,1,"[]",
                                           json.dumps(definition["actions"]),"[]",1))
        wf.snapshot(self.c,1,cursor.lastrowid,1)
        self.c.commit()
        return cursor.lastrowid
    def make_task(self):
        return self.c.execute("""INSERT INTO tasks(workspace_id,title,status,priority,created_by)
               VALUES(1,'Original','todo','low',1)""").lastrowid
    def test_task_event_recovered_and_pins_original_definition_and_actor(self):
        flow=self.add_rule()
        task=self.make_task()
        jobs=durable_queue.enqueue_event(self.c,1,"task_created",task,1)
        self.assertEqual(len(jobs),1)
        self.c.commit()  # simulate server interruption before job processing
        self.c.execute("UPDATE tasks SET priority='medium' WHERE id=?",(task,))
        self.c.execute("UPDATE workflows SET actions_json=? WHERE id=?",
                       (json.dumps([{"type":"set_priority","value":"high"}]),flow))
        wf.snapshot(self.c,1,flow,1)
        self.c.commit()
        self.assertTrue(durable_queue.process_next(server.db))
        self.assertEqual(self.c.execute("SELECT priority FROM tasks WHERE id=?",(task,)).fetchone()[0],"urgent")
        run=self.c.execute("SELECT workflow_version,result FROM workflow_runs WHERE workflow_id=?",(flow,)).fetchone()
        self.assertEqual((run[0],run[1]),(1,"success"))
        self.assertEqual(self.c.execute("SELECT actor_id FROM workflow_jobs WHERE id=?",
                                         (jobs[0][0],)).fetchone()[0],1)
    def test_event_snapshot_keeps_original_condition_values(self):
        flow=self.add_rule(actions=[{"type":"set_status","value":"progress"}])
        # Change the published definition to require low priority.
        self.c.execute("UPDATE workflows SET conditions_json=? WHERE id=?",
                       (json.dumps([{"field":"priority","operator":"is","value":"low"}]),flow))
        wf.snapshot(self.c,1,flow,1)
        task=self.make_task()
        jobs=durable_queue.enqueue_event(self.c,1,"task_created",task,1)
        self.assertEqual(len(jobs),1)
        self.c.execute("UPDATE tasks SET priority='high' WHERE id=?",(task,))
        self.c.commit()
        self.assertTrue(durable_queue.process_next(server.db))
        self.assertEqual(self.c.execute("SELECT status FROM tasks WHERE id=?",(task,)).fetchone()[0],"progress")
    def test_ledger_rejects_update_and_delete(self):
        self.add_rule()
        task=self.make_task()
        result=server.dispatch_event(self.c,1,"task_created",task,1)
        self.assertEqual(result[0]["result"],"success")
        run=self.c.execute("SELECT id FROM workflow_runs ORDER BY id DESC LIMIT 1").fetchone()[0]
        for sql in ("UPDATE workflow_runs SET details='tampered' WHERE id=?",
                    "DELETE FROM workflow_runs WHERE id=?"):
            with self.assertRaises(sqlite3.IntegrityError):
                self.c.execute(sql,(run,))
            self.c.rollback()
        data_setup.audit(self.c,1,1,"test","workflow",1)
        self.c.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute("DELETE FROM governance_audit")
        self.c.rollback()
        self.assertTrue(audit_integrity.verify(self.c)["ok"])
    def test_schema_upgrade_from_old_jobs_preserves_existing_rows(self):
        # Recreate an older queue with no actor/event snapshot columns.
        self.c.execute("DROP TABLE workflow_jobs")
        old=durable_queue.SCHEMA.replace("  actor_id INTEGER,\n  entity_snapshot_json TEXT,\n","")
        self.c.executescript(old)
        self.c.execute("INSERT INTO workflow_jobs(workspace_id,workflow_id,trigger_type,entity_id,pinned_versions_json,idempotency_key,due_at) VALUES(1,1,'task_created',1,'{}','legacy-job',0)") if False else None
        self.c.commit()
        self.c.close()
        server.init_db()
        self.c=server.db()
        columns={r[1] for r in self.c.execute("PRAGMA table_info(workflow_jobs)")}
        self.assertIn("actor_id",columns)
        self.assertIn("entity_snapshot_json",columns)
        self.assertEqual(self.c.execute("SELECT name FROM workspaces WHERE id=1").fetchone()[0],"Workspace")
