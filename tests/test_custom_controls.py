"""Workflow custom control validation, persistence, safe substitution and migrations."""
import unittest
import sqlite3
import json
import workflow_engine as wf

class TestCustomControls(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.row_factory=sqlite3.Row
        self.c.executescript("""CREATE TABLE workspaces(id INTEGER PRIMARY KEY);
            CREATE TABLE users(id INTEGER PRIMARY KEY);
            CREATE TABLE members(workspace_id INTEGER,user_id INTEGER);
            CREATE TABLE projects(id INTEGER PRIMARY KEY, workspace_id INTEGER);
            CREATE TABLE tasks(id INTEGER PRIMARY KEY, workspace_id INTEGER,project_id INTEGER,title TEXT,
                status TEXT,priority TEXT,updated_at TEXT,created_by INTEGER,assigned_to INTEGER,description TEXT);
            CREATE TABLE task_comments(task_id INTEGER,user_id INTEGER,body TEXT);""")
        self.c.execute("INSERT INTO workspaces(id) VALUES(1)")
        self.c.execute("INSERT INTO users(id) VALUES(1)")
        self.c.execute("INSERT INTO members VALUES(1,1)")
        self.c.executescript(wf.SCHEMA)

    def flow(self):
        return {"name":"Review","trigger":"task_created","enabled":True,
                "custom_controls":[{"key":"owner","label":"Review owner","type":"text","default":"Alex"}],
                "conditions":[],"actions":[{"type":"add_comment","body":"Review with {{owner}}"}]}

    def test_validation_and_readable(self):
        d=wf.validate(self.c,1,self.flow())
        self.assertEqual(d["custom_controls"][0]["key"],"owner")
        self.c.execute("""INSERT INTO workflows(workspace_id,created_by,name,description,trigger_type,
            conditions_json,actions_json,enabled,custom_controls_json) VALUES(?,?,?,?,?,?,?,?,?)""",
            (1,1,d["name"],d["description"],d["trigger"],json.dumps(d["conditions"]),
             json.dumps(d["actions"]),1,json.dumps(d["custom_controls"])))
        rule=wf.readable(self.c.execute("SELECT * FROM workflows").fetchone())
        self.assertEqual(rule["custom_controls"],d["custom_controls"])

    def test_literal_substitution(self):
        self.assertEqual(wf._resolve_controls("Hello {{owner}}!",{"custom_controls_json":
            json.dumps(self.flow()["custom_controls"])}),"Hello Alex!")
        self.assertEqual(wf._resolve_controls("{{missing}}",{"custom_controls_json":"[]"}),"{{missing}}")

    def test_invalid_controls(self):
        p=self.flow()
        p["custom_controls"].append({"key":"owner","label":"Duplicate","default":"x"})
        with self.assertRaisesRegex(ValueError,"unique"):
            wf.validate(self.c,1,p)
        p["custom_controls"]=[{"key":"x;DROP TABLE","label":"unsafe","default":"test"}]
        with self.assertRaisesRegex(ValueError,"unique letters"):
            wf.validate(self.c,1,p)

    def test_execute_comment_uses_control(self):
        d=wf.validate(self.c,1,self.flow())
        self.c.execute("INSERT INTO tasks(id,workspace_id,title,status,priority) VALUES(3,1,'Review','todo','medium')")
        self.c.execute("""INSERT INTO workflows(workspace_id,created_by,name,description,trigger_type,
          conditions_json,actions_json,enabled,custom_controls_json) VALUES(?,?,?,?,?,?,?,?,?)""",
          (1,1,d["name"],d["description"],d["trigger"],"[]",json.dumps(d["actions"]),1,
           json.dumps(d["custom_controls"])))
        outcomes=wf.dispatch(self.c,1,"task_created",3,actor_id=1)
        self.assertEqual(outcomes[0]["result"],"success")
        self.assertIn("Alex",self.c.execute("SELECT body FROM task_comments").fetchone()[0])
if __name__=="__main__":unittest.main()
