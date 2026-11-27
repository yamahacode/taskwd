#!/usr/bin/env python3
"""Extended legacy-vs-Apollo equivalence on separate, identical synthetic SQLite fixtures.

The same business scenario is driven through the legacy static UI (fixture A) and the Apollo UI
(fixture B), each against its own isolated database built by the same API setup calls:

  work item create+edit, task create+edit (assignment, status, priority, work item), a
  task_created workflow executing, a form submission by a member, a process with an
  approval (member starts, independent administrator approves, member completes), and
  rejected operations (viewer writes, requester self-approval).

Persisted rows are compared after normalizing ids/timestamps. Differences fail the test.
Scope is evidence for M5, not full acceptance; live providers and real data are excluded.
"""
import json
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

PASSWORD = "EquivalencePassword123"


def snapshot(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    users = {r["id"]: r["name"] for r in c.execute("SELECT id,name FROM users")}
    items = {r["id"]: r["name"] for r in c.execute("SELECT id,name FROM projects")}

    def rows(sql):
        return [dict(r) for r in c.execute(sql)]

    out = {
        "work_items": rows("SELECT name,description FROM projects ORDER BY id"),
        "tasks": [
            {"title": r["title"], "description": r["description"], "status": r["status"], "priority": r["priority"],
             "due_date": r["due_date"], "assignee": users.get(r["assigned_to"]), "creator": users.get(r["created_by"]),
             "work_item": items.get(r["project_id"])}
            for r in c.execute("SELECT * FROM tasks ORDER BY id")],
        "task_comments": [{"author": users.get(r["user_id"]), "body": r["body"]}
                          for r in c.execute("SELECT * FROM task_comments ORDER BY id")],
        "form_submissions": [
            {"form": r["form_name"], "version": r["form_version"], "answers": json.loads(r["answers_json"]),
             "submitter": users.get(r["submitted_by"]), "status": r["status"]}
            for r in c.execute("SELECT * FROM form_submissions ORDER BY id")],
        "process_instances": [{"status": r["status"], "step": r["current_step_key"], "starter": users.get(r["started_by"])}
                              for r in c.execute("SELECT * FROM process_instances ORDER BY id")],
        "process_events": [{"type": r["event_type"], "actor": users.get(r["actor_id"])}
                           for r in c.execute("SELECT * FROM process_events ORDER BY id")],
        "process_steps": rows("SELECT step_key,step_type,status FROM process_step_instances ORDER BY instance_id,position"),
        "workflow_runs": rows("SELECT workflow_name,trigger_type,entity_type,result FROM workflow_runs ORDER BY id"),
        "activity": [{"actor": users.get(r["user_id"]), "action": r["action"], "type": r["target_type"], "title": r["target_title"]}
                     for r in c.execute("SELECT * FROM activity ORDER BY id")],
        "governance_audit": [{"actor": users.get(r["actor_id"]), "operation": r["operation"], "resource": r["resource_type"]}
                             for r in c.execute("SELECT * FROM governance_audit ORDER BY id")],
        "members": [{"user": users.get(r["user_id"]), "role": r["role"]} for r in c.execute("SELECT * FROM members ORDER BY user_id")],
        "events": rows("SELECT title,start_at,end_at,notes FROM events ORDER BY id"),
        "form_uploads": [{"field": r["field_id"], "filename": r["filename"], "type": r["content_type"], "size": r["file_size"],
                          "submitter": users.get(r["submitted_by"]), "attached": r["submission_id"] is not None}
                         for r in c.execute("SELECT * FROM form_uploads ORDER BY id")],
        "form_generated_links": rows("SELECT record_type FROM form_generated_links ORDER BY id"),
        "process_form_submissions": rows("SELECT form_version FROM process_form_submissions ORDER BY id"),
    }
    c.close()
    return out


def js(headers, data):
    return {"headers": {**headers, "Content-Type": "application/json"}, "data": json.dumps(data)}


def run_fixture(browser, frontend, base, db_path, env_extra):
    """Drive one frontend against one fresh database. Returns (api-observations, ui-affordances)."""
    from playwright.sync_api import expect
    observed, affordances, errors = {}, {}, []

    def user(name, width=1280):
        ctx = browser.new_context(viewport={"width": width, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"{name}: {e}"))
        r = page.request.post(base + "/api/auth/register", **js({}, {
            "name": name, "email": f"{name.lower()}@example.test", "password": PASSWORD}))
        assert r.status in (200, 201), r.text()
        me = r.json()
        return page, {"X-CSRF-Token": me["csrf"]}, me["workspaces"][0]["id"]

    def call(page, headers, method, path, data=None):
        fn = getattr(page.request, method)
        return fn(base + path, **(js(headers, data) if data is not None else {"headers": headers}))

    owner, oh, wid = user("Owner")
    manager, mh, _ = user("Manager")
    employee, eh, _ = user("Employee")
    viewer, vh, _ = user("Viewer")
    for name, role in (("Manager", "admin"), ("Employee", "member"), ("Viewer", "viewer")):
        assert call(owner, oh, "post", f"/api/w/{wid}/members", {"email": f"{name.lower()}@example.test", "role": role}).status in (200, 201)

    # ---- identical API-built setup: workflow, form, process ----
    wf = call(owner, oh, "post", f"/api/w/{wid}/workflows", {
        "name": "Route high priority", "description": "equivalence", "trigger": "task_created",
        "conditions": [{"field": "priority", "operator": "is", "value": "high"}],
        "actions": [{"type": "add_comment", "body": "Auto-routed by workflow"}], "enabled": True})
    assert wf.status in (200, 201), wf.text()
    form = call(owner, oh, "post", f"/api/w/{wid}/forms", {
        "name": "Equivalence request", "status": "published",
        "fields": [{"id": "request", "label": "Request", "type": "text", "required": True}]}).json()
    steps = [{"key": "prepare", "title": "Prepare", "type": "task", "next": "approve"},
             {"key": "approve", "title": "Approve", "type": "approval", "next": "execute"},
             {"key": "execute", "title": "Execute", "type": "task"}]
    dfn = call(owner, oh, "post", f"/api/w/{wid}/process-definitions", {"name": "Equivalence process", "steps": steps}).json()
    pub = call(owner, oh, "post", f"/api/w/{wid}/process-definitions/{dfn['id']}/publish", {"expected_revision": dfn["draft_revision"]})
    assert pub.status in (200, 201), pub.text()
    staged = call(owner, oh, "post", f"/api/w/{wid}/forms", {
        "name": "Equivalence staged", "status": "published", "submit_roles": ["owner", "admin", "member"],
        "fields": [
            {"id": "severity", "label": "Severity", "type": "select", "options": ["high", "low"], "required": True, "step_id": "stage_1"},
            {"id": "detail", "label": "Detail", "type": "text", "required": True, "step_id": "stage_1",
             "show_if": {"field": "severity", "equals": "high"}},
            {"id": "evidence", "label": "Evidence", "type": "file", "required": True, "step_id": "stage_2"}],
        "steps": [{"id": "stage_1", "title": "Request", "description": ""}, {"id": "stage_2", "title": "Evidence", "description": ""}]}).json()
    sev = call(owner, oh, "post", f"/api/w/{wid}/forms", {
        "name": "Equivalence severity", "status": "published",
        "fields": [{"id": "severity", "label": "Severity", "type": "select", "options": ["high", "low"], "required": True}]}).json()
    routed_steps = [
        {"key": "request", "title": "Submit request", "type": "form", "form_id": sev["id"], "form_version": 1,
         "field_map": {"severity": "severity"}, "required_fields": ["severity"],
         "routes": [{"field": "severity", "equals": "high", "to": "approve"}], "next": "execute"},
        {"key": "approve", "title": "Approve", "type": "approval", "next": "execute"},
        {"key": "execute", "title": "Execute", "type": "task"}]
    d2 = call(owner, oh, "post", f"/api/w/{wid}/process-definitions", {"name": "Equivalence routed", "steps": routed_steps}).json()
    p2 = call(owner, oh, "post", f"/api/w/{wid}/process-definitions/{d2['id']}/publish", {"expected_revision": d2["draft_revision"]})
    assert p2.status in (200, 201), p2.text()
    ticket = call(owner, oh, "post", f"/api/w/{wid}/forms", {
        "name": "Equivalence ticket", "status": "published", "submit_roles": ["owner", "admin", "member"],
        "fields": [
            {"id": "subject", "label": "Subject", "type": "text", "required": True},
            {"id": "importance", "label": "Importance", "type": "select", "options": ["Normal", "Important", "Critical"], "required": True},
            {"id": "needed_by", "label": "Needed by", "type": "date", "required": True}]}).json()
    conn = call(owner, oh, "patch", f"/api/w/{wid}/forms/{ticket['id']}/connections", {
        "enabled": True,
        "work_item": {"enabled": True, "title_field": "subject", "description_field": "", "existing_id": None},
        "task": {"enabled": True, "title_field": "subject", "priority_field": "importance", "priority_default": "low",
                 "priority_map": {"Normal": "medium", "Important": "high", "Critical": "urgent"},
                 "assignee_mode": "submitter", "assignee_field": "", "assignee_map": {}, "due_date_field": "needed_by"},
        "calendar": {"enabled": True, "title_field": "subject", "date_field": "needed_by", "start_time": "13:00", "end_time": "13:30"}})
    assert conn.status == 200, conn.text()

    legacy = frontend == "legacy"

    def open_page(page, nav_hint=None):
        if legacy:
            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_selector('[data-nav="tasks"]')
            page.evaluate("""async w=>{const me=await api('/api/me');S.workspaces=me.workspaces;S.wid=w;await refresh();render()}""", wid)
        else:
            page.goto(base, wait_until="networkidle")
            expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
            page.locator(".workspace-switch select").select_option(str(wid))
            page.wait_for_timeout(600)

    for page in (owner, manager, employee, viewer):
        open_page(page)

    # ================= work item create + edit (owner) =================
    if legacy:
        owner.locator('[data-nav="workitems"]').first.click()
        owner.get_by_role("button", name="Create Work Item").first.click()
        owner.locator('input[name="name"]').fill("Equiv item")
        owner.locator('textarea[name="description"]').fill("Matched work item")
        owner.locator('#modal-form button[type="submit"]').click()
        owner.get_by_role("button", name="Edit details").click()
        owner.locator('input[name="name"]').fill("Equiv item v2")
        owner.locator('#modal-form button[type="submit"]').click()
        owner.wait_for_function("()=>S.data.workItems.some(w=>w.name==='Equiv item v2')")
    else:
        owner.get_by_role("button", name="Work Items", exact=True).click()
        owner.get_by_role("button", name="New work item").click()
        owner.get_by_label("Name").fill("Equiv item")
        owner.get_by_label("Work item description").fill("Matched work item")
        owner.get_by_role("button", name="Create work item").click()
        expect(owner.get_by_text("Work item created.")).to_be_visible(timeout=12000)
        owner.get_by_role("button", name="Edit details").click()
        owner.get_by_label("Name").fill("Equiv item v2")
        owner.get_by_role("button", name="Save changes").click()
        expect(owner.get_by_text("Work item updated.")).to_be_visible(timeout=12000)

    # ================= task create (triggers workflow) + edit (owner) =================
    if legacy:
        owner.locator('[data-nav="tasks"]').first.click()
        owner.get_by_role("button", name="Create Task", exact=True).click()
        owner.locator('input[name="title"]').fill("Equiv task")
        owner.locator('textarea[name="description"]').fill("Matched task")
        owner.locator('select[name="assigned_to"]').select_option(label="Employee")
        owner.locator('select[name="priority"]').select_option("high")
        owner.locator('input[name="due_date"]').fill("2027-03-15")
        owner.locator('#modal-form button[type="submit"]').click()
        owner.get_by_role("button", name="All workspace tasks").click()
        owner.locator('[data-action="edit-task"]').filter(has_text="Equiv task").first.click()
        owner.locator('input[name="title"]').fill("Equiv task v2")
        owner.locator('select[name="status"]').select_option("progress")
        owner.locator('select[name="priority"]').select_option("urgent")
        owner.locator('select[name="work_item_id"]').select_option(label="Equiv item v2")
        owner.locator('#modal-form button[type="submit"]').click()
        owner.wait_for_function("()=>S.data.tasks.some(t=>t.title==='Equiv task v2')")
    else:
        owner.get_by_role("button", name="All Tasks", exact=True).click()
        owner.get_by_role("button", name="New task").click()
        owner.get_by_label("Task title").fill("Equiv task")
        owner.get_by_label("Description").fill("Matched task")
        owner.get_by_label("Assignee").select_option(label="Employee")
        owner.get_by_label("Priority").select_option("high")
        owner.get_by_label("Due date").fill("2027-03-15")
        owner.get_by_role("button", name="Create task", exact=True).click()
        expect(owner.get_by_text("Task created and assigned.")).to_be_visible(timeout=12000)
        owner.get_by_role("button", name="All Tasks", exact=True).click()
        owner.locator(".wind-table tbody tr").filter(has_text="Equiv task").get_by_role("button", name="Details").click()
        dlg = owner.get_by_role("dialog")
        dlg.get_by_role("button", name="Edit task").click()
        dlg.get_by_label("Task title").fill("Equiv task v2")
        dlg.get_by_label("Status").select_option("progress")
        dlg.get_by_label("Priority").select_option("urgent")
        dlg.get_by_label("Work item").select_option(label="Equiv item v2")
        dlg.get_by_role("button", name="Save task").click()
        expect(owner.get_by_text("Task details saved.")).to_be_visible(timeout=12000)
        owner.keyboard.press("Escape")
        expect(owner.get_by_role("dialog")).to_have_count(0)

    # ================= standalone form submission (employee) =================
    if legacy:
        employee.evaluate("""async()=>{await refresh();S.view='forms';render()}""")
        employee.wait_for_timeout(700)  # let the legacy view finish re-rendering
        employee.locator(f'[data-action="form-open"][data-id="{form["id"]}"]').click()
        employee.locator('[data-fb-answer="request"]').fill("Replace the filter")
        employee.locator("#fb-submit-button").click()
        employee.locator("#toast-root").get_by_text("Form submitted successfully").first.wait_for(timeout=15000)
    else:
        employee.get_by_role("button", name="Forms", exact=True).click()
        employee.locator('[data-surface="operator-forms"] .wind-register-row').filter(has_text="Equivalence request").get_by_role("button", name="Open").click()
        employee.get_by_label("Request").fill("Replace the filter")
        employee.get_by_role("button", name="Submit form").click()
        expect(employee.get_by_text("Form submitted.")).to_be_visible(timeout=12000)

    # ================= calendar event (owner) =================
    if legacy:
        owner.evaluate("""async()=>{S.view='calendar';render()}""")
        owner.wait_for_timeout(700)  # let the legacy view finish re-rendering
        owner.get_by_role("button", name="Schedule event").first.click()
        owner.locator('input[name="title"]').fill("Equiv event")
        owner.locator('input[name="start_at"]').fill("2027-03-16T09:00")
        owner.locator('input[name="end_at"]').fill("2027-03-16T10:00")
        owner.locator('textarea[name="notes"]').fill("Matched event")
        owner.locator('#modal-form button[type="submit"]').click()
        owner.wait_for_function("()=>S.data.events.some(e=>e.title==='Equiv event')")
    else:
        owner.get_by_role("button", name="Calendar", exact=True).click()
        owner.get_by_role("button", name="New event").click()
        owner.get_by_label("Event title").fill("Equiv event")
        owner.get_by_label("Starts").fill("2027-03-16T09:00")
        owner.get_by_label("Ends").fill("2027-03-16T10:00")
        owner.get_by_label("Event notes").fill("Matched event")
        owner.get_by_role("button", name="Save event").click()
        expect(owner.get_by_text("Calendar event created.")).to_be_visible(timeout=12000)

    # ================= staged + conditional form with file upload (employee) =================
    evidence = {"name": "evidence.txt", "mimeType": "text/plain", "buffer": b"Approved QA upload evidence"}

    def open_staged(page):
        if legacy:
            page.evaluate("""async()=>{await refresh();S.view='forms';render()}""")
            page.wait_for_timeout(700)  # let the legacy view finish re-rendering
            page.locator(f'[data-action="form-open"][data-id="{staged["id"]}"]').click()
        else:
            page.get_by_role("button", name="Forms", exact=True).click()
            page.locator('[data-surface="operator-forms"] .wind-register-row').filter(has_text="Equivalence staged").get_by_role("button", name="Open").click()

    for severity in ("high", "low"):
        open_staged(employee)
        if legacy:
            employee.locator('[data-fb-answer="severity"]').select_option(severity)
            detail_count = sum(1 for i in range(employee.locator('[data-fb-answer="detail"]').count())
                               if employee.locator('[data-fb-answer="detail"]').nth(i).is_visible())  # hidden-by-rule is not "present"
            if severity == "high":
                employee.locator('[data-fb-answer="detail"]').fill("Compressor failure")
            employee.locator('[data-action="form-step-next"]').click()
            employee.locator('input[type="file"][data-fb-answer="evidence"]').set_input_files(evidence)
            employee.wait_for_timeout(1500)
            employee.locator("#fb-submit-button").click()
            employee.locator("#toast-root").get_by_text("Form submitted successfully").first.wait_for(timeout=15000)
        else:
            employee.get_by_label("Severity").select_option(severity)
            detail_count = employee.get_by_label("Detail").count()
            if severity == "high":
                employee.get_by_label("Detail").fill("Compressor failure")
            employee.get_by_role("button", name="Next stage").click()
            employee.locator('input[type="file"]').set_input_files(evidence)
            expect(employee.get_by_text("File attached to this form.")).to_be_visible(timeout=15000)
            employee.get_by_role("button", name="Submit form", exact=True).click()
            expect(employee.get_by_text("Form submitted.")).to_be_visible(timeout=15000)
        affordances[f"detail_field_present_when_severity_{severity}"] = detail_count > 0

    # ================= form connection runtime (employee submits ticket form) =================
    if legacy:
        employee.evaluate("""async()=>{await refresh();S.view='forms';render()}""")
        employee.wait_for_timeout(700)  # let the legacy view finish re-rendering
        employee.locator(f'[data-action="form-open"][data-id="{ticket["id"]}"]').click()
        employee.locator('[data-fb-answer="subject"]').fill("Repair workstation")
        employee.locator('[data-fb-answer="importance"]').select_option("Critical")
        employee.locator('[data-fb-answer="needed_by"]').fill("2027-04-01")
        employee.locator("#fb-submit-button").click()
        employee.locator("#toast-root").get_by_text("Form submitted successfully").first.wait_for(timeout=15000)
    else:
        employee.get_by_role("button", name="Forms", exact=True).click()
        employee.locator('[data-surface="operator-forms"] .wind-register-row').filter(has_text="Equivalence ticket").get_by_role("button", name="Open").click()
        employee.get_by_label("Subject").fill("Repair workstation")
        employee.get_by_label("Importance").select_option("Critical")
        employee.get_by_label("Needed by").fill("2027-04-01")
        employee.get_by_role("button", name="Submit form", exact=True).click()
        expect(employee.get_by_text("Form submitted.")).to_be_visible(timeout=12000)

    def clear_legacy_modal(page):
        # Dismissing an informational legacy dialog is not behaviour under test; be tolerant of its re-render timing.
        for _ in range(6):
            page.wait_for_timeout(300)
            if not page.locator(".modal-overlay").count():
                return
            page.evaluate("()=>document.querySelector('[data-action=close-modal]')?.click()")
        page.evaluate("()=>{const r=document.querySelector('#modal-root');if(r)r.innerHTML=''}")

    # ================= process with approval =================
    def legacy_view(page):
        page.evaluate("""async()=>{await refresh()}""")

        page.locator('[data-nav="processes"]').first.click()

        page.wait_for_timeout(700)
        page.locator('[data-action="process-view"]').first.click()
        page.locator(".modal-overlay").wait_for()

    if legacy:
        employee.evaluate("""async()=>{await refresh()}""")

        employee.locator('[data-nav="processes"]').first.click()

        employee.wait_for_timeout(700)
        employee.locator(f'[data-action="process-start"][data-id="{dfn["id"]}"]').click()
        employee.locator('[data-action="process-view"]').first.wait_for(timeout=12000)
        employee.locator('[data-action="process-view"]').first.click()
        employee.locator('[data-action="process-advance"][data-decision="complete"]').click()
        employee.get_by_text("Current: approve", exact=False).wait_for(timeout=12000)
        affordances["requester_can_approve_ui"] = employee.locator('[data-action="process-advance"][data-decision="approve"]').count() > 0
        employee.locator('[data-action="close-modal"]').first.click()
    else:
        employee.get_by_role("button", name="Processes", exact=True).click()
        employee.locator('[data-surface="operator-processes"] .wind-register-row').filter(has_text="Equivalence process").get_by_role("button", name="Start", exact=True).click()
        expect(employee.get_by_text("Process started.")).to_be_visible(timeout=12000)
        exe = employee.locator('[data-surface="process-execution"]')
        exe.get_by_role("button", name="Complete step").click()
        expect(exe.get_by_text("Current step: Approve")).to_be_visible(timeout=12000)
        affordances["requester_can_approve_ui"] = exe.get_by_role("button", name="Approve", exact=True).is_enabled()
    instance_id = call(owner, oh, "get", f"/api/w/{wid}/process-instances").json()[0]["id"]
    denied = call(employee, eh, "post", f"/api/w/{wid}/process-instances/{instance_id}/advance", {
        "expected_step_key": "approve", "decision": "approve", "idempotency_key": "eq-self-approve", "data": {}})
    observed["requester_self_approval_status"] = denied.status

    if legacy:
        legacy_view(manager)
        manager.locator('[data-action="process-advance"][data-decision="approve"]').click()
        manager.get_by_text("Current: execute", exact=False).wait_for(timeout=12000)
        employee.evaluate("""async()=>{await refresh()}""")

        employee.locator('[data-nav="processes"]').first.click()

        employee.wait_for_timeout(700)
        employee.locator('[data-action="process-view"]').first.click()
        employee.get_by_text("Current: execute", exact=False).wait_for(timeout=10000)
        employee.locator('[data-action="process-advance"][data-decision="complete"]').click()
        employee.get_by_text("completed", exact=False).first.wait_for(timeout=12000)
        employee.locator('[data-action="close-modal"]').first.click()
    else:
        manager.get_by_role("button", name="Processes", exact=True).click()
        manager.locator('[data-surface="operator-processes"]').get_by_role("button", name="View").first.click()
        mex = manager.locator('[data-surface="process-execution"]')
        mex.get_by_role("button", name="Approve", exact=True).click()
        expect(mex.get_by_text("Current step: Execute")).to_be_visible(timeout=12000)
        employee.locator('[data-surface="operator-processes"]').get_by_role("button", name="Refresh").click()
        employee.locator('[data-surface="operator-processes"]').get_by_role("button", name="View").first.click()
        eex = employee.locator('[data-surface="process-execution"]')
        expect(eex.get_by_text("Current step: Execute")).to_be_visible(timeout=10000)
        eex.get_by_role("button", name="Complete step").click()
        expect(eex.get_by_text("completed", exact=False).first).to_be_visible(timeout=12000)

    # ================= conditional process routes: high -> approval, low -> straight to execution =================
    def start_routed(page, severity):
        known = {i["id"] for i in call(owner, oh, "get", f"/api/w/{wid}/process-instances").json()}
        if legacy:
            clear_legacy_modal(page)
            page.locator('[data-nav="processes"]').first.click()
            page.wait_for_timeout(700)
            page.locator(f'[data-action="process-start"][data-id="{d2["id"]}"]').click()
        else:
            page.get_by_role("button", name="Processes", exact=True).click()
            page.locator('[data-surface="operator-processes"] .wind-register-row').filter(has_text="Equivalence routed").get_by_role("button", name="Start", exact=True).click()
        page.wait_for_timeout(1200)
        new = [i["id"] for i in call(owner, oh, "get", f"/api/w/{wid}/process-instances").json() if i["id"] not in known]
        assert len(new) == 1, new
        iid = new[0]
        if legacy:
            clear_legacy_modal(page)
            page.locator('[data-nav="processes"]').first.click()

            page.wait_for_timeout(700)
            page.locator(f'[data-action="process-view"][data-id="{iid}"]').click()
            page.locator('[data-action="process-fill-form"]').click()
            page.locator('[data-fb-answer="severity"]').select_option(severity)
            page.locator('#modal-form button[type="submit"]').click()
            page.get_by_text("Form submitted #", exact=False).wait_for(timeout=12000)
            page.locator('[data-action="process-advance"][data-decision="complete"]').click()
            page.get_by_text("Current: " + ("approve" if severity == "high" else "execute"), exact=False).wait_for(timeout=12000)
            page.locator('[data-action="close-modal"]').first.click()
        else:
            exe = page.locator('[data-surface="process-execution"]')
            expect(exe.get_by_text("Instance #%d" % iid, exact=False)).to_be_visible(timeout=8000)
            exe.get_by_label("Severity").select_option(severity)
            exe.get_by_role("button", name="Submit step form").click()
            expect(exe.get_by_text("Required form submitted", exact=False)).to_be_visible(timeout=12000)
            exe.get_by_role("button", name="Complete step").click()
            expect(exe.get_by_text("Current step: " + ("Approve" if severity == "high" else "Execute"))).to_be_visible(timeout=12000)
        return iid

    def finish_execute(page, iid):
        if legacy:
            clear_legacy_modal(page)
            page.locator('[data-nav="processes"]').first.click()

            page.wait_for_timeout(700)
            page.locator(f'[data-action="process-view"][data-id="{iid}"]').click()
            page.get_by_text("Current: execute", exact=False).wait_for(timeout=10000)
            page.locator('[data-action="process-advance"][data-decision="complete"]').click()
            page.get_by_text("completed", exact=False).first.wait_for(timeout=12000)
            page.locator('[data-action="close-modal"]').first.click()
        else:
            page.get_by_role("button", name="Processes", exact=True).click()
            page.locator('[data-surface="operator-processes"]').get_by_role("button", name="Refresh").click()
            page.locator('[data-surface="operator-processes"] .wind-register-row').filter(has_text="#%d ·" % iid).get_by_role("button", name="View").click()
            exe = page.locator('[data-surface="process-execution"]')
            expect(exe.get_by_text("Current step: Execute")).to_be_visible(timeout=10000)
            exe.get_by_role("button", name="Complete step").click()
            expect(exe.get_by_text("completed", exact=False).first).to_be_visible(timeout=12000)

    high_id = start_routed(employee, "high")
    if legacy:
        legacy_view_instance = lambda pg: (clear_legacy_modal(pg), pg.evaluate("""async()=>{await refresh();S.view='processes';render()}"""),
                                           pg.locator(f'[data-action="process-view"][data-id="{high_id}"]').click(),
                                           pg.locator(".modal-overlay").wait_for())
        legacy_view_instance(manager)
        manager.locator('[data-action="process-advance"][data-decision="approve"]').click()
        manager.get_by_text("Current: execute", exact=False).wait_for(timeout=12000)
        manager.locator('[data-action="close-modal"]').first.click()
    else:
        manager.get_by_role("button", name="Processes", exact=True).click()
        manager.locator('[data-surface="operator-processes"]').get_by_role("button", name="Refresh").click()
        manager.locator('[data-surface="operator-processes"] .wind-register-row').filter(has_text="#%d ·" % high_id).get_by_role("button", name="View").click()
        mx = manager.locator('[data-surface="process-execution"]')
        mx.get_by_role("button", name="Approve", exact=True).click()
        expect(mx.get_by_text("Current step: Execute")).to_be_visible(timeout=12000)
    finish_execute(employee, high_id)
    low_id = start_routed(employee, "low")      # routed past the approval step
    finish_execute(employee, low_id)

    # ================= rejected operations (viewer) =================
    task_id = call(owner, oh, "get", f"/api/w/{wid}/tasks").json()[0]["id"]
    observed["viewer_patch_task_status"] = call(viewer, vh, "patch", f"/api/tasks/{task_id}", {"title": "hijack"}).status
    observed["viewer_create_task_status"] = call(viewer, vh, "post", f"/api/w/{wid}/tasks", {"title": "viewer task"}).status
    observed["viewer_create_work_item_status"] = call(viewer, vh, "post", f"/api/w/{wid}/work-items", {"name": "viewer item"}).status
    observed["member_add_member_status"] = call(employee, eh, "post", f"/api/w/{wid}/members",
                                                {"email": "x@example.test", "role": "member"}).status
    if legacy:
        viewer.evaluate("""async()=>{await refresh();S.view='tasks';render()}""")
        viewer.wait_for_timeout(700)  # let the legacy view finish re-rendering
        affordances["viewer_can_create_task_ui"] = viewer.locator('[data-action="new-task"]').count() > 0
    else:
        affordances["viewer_can_create_task_ui"] = viewer.get_by_role("button", name="New task").count() > 0
    # ================= governance setting change (owner) -> governance_audit =================
    if legacy:
        owner.evaluate("""async()=>{S.view='datasetup';await loadDataSetup();render()}""")
        owner.wait_for_timeout(700)  # let the legacy view finish re-rendering
        owner.locator("#ds-retention").fill("400")
        owner.locator('[data-action="ds-settings"]').click()
        owner.wait_for_function("()=>document.body.innerText.includes('saved')||document.querySelector('#toast-root')?.innerText.length>0")
    else:
        owner.get_by_role("button", name="Administration", exact=True).click()
        owner.get_by_role("tab", name="Data Setup").click()
        owner.get_by_label("Retention days").fill("400")
        owner.get_by_role("button", name="Save settings (owner only)").click()
        expect(owner.get_by_text("Data governance settings saved.")).to_be_visible(timeout=12000)
    observed["data_settings"] = call(owner, oh, "get", f"/api/w/{wid}/data-setup").json()["settings"]
    integrity = call(owner, oh, "get", f"/api/w/{wid}/audit-integrity").json()
    observed["audit_integrity_ok"] = integrity.get("ok")
    observed["js_errors"] = errors
    return observed, affordances


def run():
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="taskafdy-equiv-ext-") as directory:
        dbs = {"legacy": Path(directory) / "legacy.sqlite3", "apollo": Path(directory) / "apollo.sqlite3"}
        outcomes = {}
        with sync_playwright() as play:
            browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            try:
                for frontend in ("legacy", "apollo"):
                    env = {**os.environ, "TASKAFDY_DB": str(dbs[frontend]), "PYTHONDONTWRITEBYTECODE": "1"}
                    backend = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    vite = None
                    try:
                        ready("http://127.0.0.1:8000/api/health", backend)
                        base = "http://127.0.0.1:8000"
                        if frontend == "apollo":
                            vite = subprocess.Popen(["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"], cwd=WEB,
                                                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                            ready("http://127.0.0.1:5173/", vite)
                            base = "http://127.0.0.1:5173"
                        outcomes[frontend] = run_fixture(browser, frontend, base, dbs[frontend], env)
                    finally:
                        if vite:
                            try:
                                os.killpg(vite.pid, signal.SIGTERM)
                            except ProcessLookupError:
                                pass
                            vite.wait(timeout=10)
                        stop(backend)
            finally:
                browser.close()
        snaps = {k: snapshot(v) for k, v in dbs.items()}
    differences = {section: {"legacy": snaps["legacy"][section], "apollo": snaps["apollo"][section]}
                   for section in snaps["legacy"] if snaps["legacy"][section] != snaps["apollo"][section]}
    api_diff = outcomes["legacy"][0] != outcomes["apollo"][0]
    ui_diff = outcomes["legacy"][1] != outcomes["apollo"][1]
    counts = {k: {sec: len(v) for sec, v in snaps[k].items()} for k in snaps}
    assert all(n > 0 for n in counts["legacy"].values() if True), counts   # no vacuous equivalence
    report = {"row_counts": counts, "differences": differences, "api_observations": {k: outcomes[k][0] for k in outcomes},
              "ui_affordances": {k: outcomes[k][1] for k in outcomes},
              "api_observations_match": not api_diff, "ui_affordances_match": not ui_diff,
              "sections_compared": list(snaps["legacy"]), "database": "isolated synthetic SQLite only"}
    OUT.joinpath("equivalence_extended.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    errors = outcomes["legacy"][0]["js_errors"] + outcomes["apollo"][0]["js_errors"]
    return 1 if (differences or api_diff or ui_diff or errors) else 0


if __name__ == "__main__":
    sys.exit(run())
