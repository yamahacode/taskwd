"""Regression coverage for audited TaskAFDY process/workflow isolation defects.

Uses the inherited M2 disposable SQLite and HTTP fixtures.
"""
from test_m2_process_execution import TestM2ProcessExecution


class TestVerifiedProcessDefects(TestM2ProcessExecution):
    def test_legacy_workflow_cannot_mutate_active_process_task(self):
        _, run, member = self.make_process([
            {"key": "request", "title": "Request", "type": "task"},
            {"key": "execute", "title": "Execute", "type": "task"},
        ])
        tid = run["task_id"]
        flow = self.admin.call(self.root + "/workflows", "POST", {
            "name": "Unsafe legacy workflow", "trigger": "task_priority_changed",
            "conditions": [], "actions": [
                {"type": "set_status", "value": "done"},
                {"type": "assign_task", "user_id": self.admin.call("/api/me")["user"]["id"]},
            ], "enabled": True,
        }, 201)
        before = self.admin.call(f"/api/tasks/{tid}")
        self.admin.call(f"/api/tasks/{tid}", "PATCH", {
            "title": before["title"], "priority": "urgent",
        })
        after = self.admin.call(f"/api/tasks/{tid}")
        self.assertEqual(after["status"], before["status"])
        self.assertEqual(after["assigned_to"], before["assigned_to"])
        self.assertEqual(self.admin.call(self.root + f"/process-instances/{run['id']}")["status"], "active")
        histories = self.admin.call(self.root + "/workflow-runs")
        self.assertTrue(any(x["result"] == "failed" for x in histories))

    def test_viewer_cannot_be_assigned_process_human_step(self):
        viewer = self.member_user("viewer")
        viewer_id = viewer.call("/api/me")["user"]["id"]
        self.admin.call(self.root + "/process-definitions", "POST", {
            "name": "Invalid viewer assignment", "steps": [
                {"key": "request", "title": "Request", "type": "task", "assignee_id": viewer_id},
                {"key": "approval", "title": "Approve", "type": "approval"},
            ],
        }, 400)

    def test_legacy_assignment_only_cannot_reassign_active_process_task(self):
        _, run, member = self.make_process([
            {"key": "request", "title": "Request", "type": "task"},
        ])
        owner_id = self.admin.call("/api/me")["user"]["id"]
        self.admin.call(self.root + "/workflows", "POST", {
            "name": "Attempt reassignment", "trigger": "task_priority_changed",
            "conditions": [], "actions": [{"type": "assign_task", "user_id": owner_id}],
            "enabled": True,
        }, 201)
        before = self.admin.call(f"/api/tasks/{run['task_id']}")
        self.admin.call(f"/api/tasks/{run['task_id']}", "PATCH", {"title": self.admin.call(f"/api/tasks/{run['task_id']}")["title"], "priority": "urgent"})
        after = self.admin.call(f"/api/tasks/{run['task_id']}")
        self.assertEqual(after["assigned_to"], before["assigned_to"])
        self.assertEqual(self.admin.call(self.root + "/workflow-runs")[0]["result"], "failed")

    def test_legacy_workflow_cannot_reopen_completed_process_task(self):
        _, run, member = self.make_process([
            {"key": "request", "title": "Request", "type": "task"},
        ])
        self.advance(member, run, "request")
        self.admin.call(self.root + "/workflows", "POST", {
            "name": "Attempt reopen", "trigger": "task_priority_changed",
            "conditions": [], "actions": [{"type": "set_status", "value": "todo"}],
            "enabled": True,
        }, 201)
        completed = self.admin.call(f"/api/tasks/{run['task_id']}")
        self.admin.call(f"/api/tasks/{run['task_id']}", "PATCH", {"title": completed["title"], "priority": "urgent"})
        self.assertEqual(self.admin.call(f"/api/tasks/{run['task_id']}")["status"], "done")
        self.assertEqual(self.admin.call(self.root + "/workflow-runs")[0]["result"], "failed")

    def test_ordinary_task_workflows_remain_operational(self):
        self.admin.call(self.root + "/workflows", "POST", {
            "name": "Ordinary task automation", "trigger": "task_created",
            "conditions": [], "actions": [{"type": "set_status", "value": "progress"}],
            "enabled": True,
        }, 201)
        task = self.admin.call(self.root + "/tasks", "POST",
                               {"title": "Normal task"}, 201)
        self.assertEqual(self.admin.call(f"/api/tasks/{task['id']}")["status"], "progress")
        self.assertEqual(self.admin.call(self.root + "/workflow-runs")[0]["result"], "success")

    def test_approval_assignee_requires_administrator(self):
        member = self.member_user()
        user_id = member.call("/api/me")["user"]["id"]
        self.admin.call(self.root + "/process-definitions", "POST", {
            "name": "Invalid approver", "steps": [
                {"key": "request", "title": "Request", "type": "task"},
                {"key": "approve", "title": "Approve", "type": "approval",
                 "assignee_id": user_id},
            ],
        }, 400)
