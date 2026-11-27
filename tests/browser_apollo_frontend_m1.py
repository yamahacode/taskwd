#!/usr/bin/env python3
"""Apollo M1 end-to-end: native Chromium, disposable backend SQLite, real Vite UI."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from datetime import date
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend" / "wind"
OUT = ROOT / "qa" / "ci_apollo"

def ready(url, proc):
    opener = build_opener(ProxyHandler({}))
    for _ in range(250):
        if proc.poll() is not None:
            raise AssertionError(f"{url} process exited: {proc.returncode}")
        try:
            with opener.open(url, timeout=1) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.1)
    raise AssertionError(f"Server {url} did not start")

def _descendants(pid):
    """All descendant PIDs of `pid` (Linux /proc). `npm run dev` spawns shell -> node(vite) -> esbuild."""
    children = {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/stat") as handle:
                parent = int(handle.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        children.setdefault(parent, []).append(int(entry))
    found, stack = [], [pid]
    while stack:
        for child in children.get(stack.pop(), []):
            found.append(child)
            stack.append(child)
    return found

def stop(proc):
    """Terminate the process and its whole tree so no dev server is left holding a port between scenarios."""
    if proc.poll() is not None and not os.path.isdir("/proc"):
        return
    tree = _descendants(proc.pid) if os.path.isdir("/proc") else []
    if proc.poll() is None:
        proc.terminate()
    for child in tree:
        try:
            os.kill(child, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)
    for child in tree:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass

def run():
    from playwright.sync_api import sync_playwright, expect

    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-ci-") as td:
        env = {**os.environ, "TASKAFDY_DB": str(Path(td) / "apollo-test.sqlite3"),
               "PYTHONDONTWRITEBYTECODE": "1"}
        backend = subprocess.Popen([sys.executable, "server.py", "--port", "8000"],
                                   cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
        vite = None
        try:
            ready("http://127.0.0.1:8000/api/health", backend)
            vite = subprocess.Popen(["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
                                    cwd=WEB, env=env, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
            ready("http://127.0.0.1:5173/", vite)
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                try:
                    page = browser.new_page(viewport={"width": 1280, "height": 900})
                    errors = []
                    api_status = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.on("response", lambda response: api_status.append({"status": response.status,
                        "url": response.url.split("?")[0].split("/api/")[-1]})
                        if "/api/" in response.url else None)
                    page.goto("http://127.0.0.1:5173/", wait_until="networkidle")
                    page.get_by_role("button", name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("Apollo M1 Operator")
                    page.get_by_label("Email").fill("apollo-m1@example.test")
                    page.get_by_label("Password").fill("ChangeThisTestPassword123")
                    page.get_by_role("button", name="Create account").click()
                    try:
                        expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
                    except Exception:
                        page.screenshot(path=str(OUT / "apollo_register_failure.png"), full_page=True)
                        print(json.dumps({"stage": "registration", "page_text": page.locator("body").inner_text()[-1000:],
                                          "api_status": api_status[-12:], "js_errors": errors}, indent=2), flush=True)
                        raise
                    # Failed member roster must not make the visible assignee differ from the POST payload.
                    page.route("**/api/w/*/members", lambda route: route.abort())
                    page.get_by_role("button", name="New task").click()
                    current_id = page.evaluate("async () => (await (await fetch('/api/me')).json()).user.id")
                    assignee = page.get_by_label("Assignee")
                    expect(assignee).to_have_value(str(current_id))
                    expect(assignee.locator(f'option[value="{current_id}"]')).to_have_count(1)
                    page.unroute("**/api/w/*/members")
                    page.get_by_label("Task title").fill("Apollo visual migration acceptance")
                    page.get_by_role("button", name="Create task", exact=True).click()
                    expect(page.get_by_text("Task created and assigned to you.")).to_be_visible(timeout=15000)
                    page.get_by_role("button", name="My Work").click()
                    expect(page.get_by_text("Apollo visual migration acceptance")).to_be_visible()
                    # Reassign a My Work task to Unassigned; its Details opener disappears after refresh.
                    page.get_by_role("button", name="New task").click()
                    page.get_by_label("Task title").fill("Focus restoration after reassignment")
                    page.get_by_role("button", name="Create task", exact=True).click()
                    focus_row = page.locator(".wind-table tbody tr").filter(has_text="Focus restoration after reassignment")
                    focus_row.get_by_role("button", name="Details").click()
                    page.get_by_role("button", name="Edit task").click()
                    page.get_by_label("Assign to").select_option("")
                    page.get_by_role("button", name="Save task").click()
                    expect(page.get_by_text("Task details saved.")).to_be_visible()
                    expect(focus_row).to_have_count(0)
                    page.get_by_role("button", name="Close task details").click()
                    expect(page.locator('button[aria-current="page"]')).to_be_focused()
                    page.screenshot(path=str(OUT / "apollo_m1_desktop.png"), full_page=True)
                    page.get_by_role("button", name="Mark done").click()
                    expect(page.get_by_text("Task marked as done.")).to_be_visible(timeout=15000)
                    page.reload(wait_until="networkidle")
                    page.get_by_role("button", name="My Work").click()
                    expect(page.get_by_text("Apollo visual migration acceptance")).to_be_visible()
                    expect(page.get_by_role("table").get_by_text("Done", exact=True)).to_be_visible()
                    # Work Items are a general-user surface; creation/editing uses the existing Python API.
                    page.get_by_role("button", name="Work Items", exact=True).click()
                    expect(page.locator('[data-surface="operator-work-items"]')).to_be_visible()
                    page.get_by_role("button", name="New work item").click()
                    page.get_by_label("Name", exact=True).fill("Apollo work item acceptance")
                    page.get_by_label("Work item description").fill("Linked operations")
                    page.get_by_role("button", name="Create work item").click()
                    expect(page.get_by_text("Work item created.")).to_be_visible()
                    expect(page.locator('[data-surface="operator-work-items"] .wind-register-row').get_by_text("Apollo work item acceptance")).to_be_visible()
                    page.get_by_role("button", name="Open", exact=True).click()
                    expect(page.locator('[data-surface="work-item-details"]')).to_be_visible()
                    page.get_by_role("button", name="Edit details").click()
                    page.screenshot(path=str(OUT / "apollo_work_item_edit_debug.png"), full_page=True)
                    print(json.dumps({"stage": "work_item_edit", "form_count":
                        page.locator('[data-surface="work-item-editor"]').count(),
                        "details": page.locator('[data-surface="work-item-details"]').inner_text(),
                        "errors": errors[-5:]}, indent=2), flush=True)
                    expect(page.locator('[data-surface="work-item-editor"]')).to_be_visible(timeout=10000)
                    page.locator('[data-surface="work-item-editor"]').get_by_label("Work item description").fill("Linked operations revised")
                    page.get_by_role("button", name="Save changes").click()
                    expect(page.get_by_text("Work item updated.")).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_work_items.png"), full_page=True)
                    page.get_by_role("button", name="New linked task").click()
                    page.get_by_label("Task title").fill("Apollo linked item task")
                    page.get_by_role("button", name="Create task", exact=True).click()
                    expect(page.get_by_text("Task created and assigned to you.")).to_be_visible()
                    expect(page.get_by_text("Apollo linked item task")).to_be_visible()
                    # M3 operational task details, checklist, comments, board, My Day, calendar.
                    page.get_by_role("button", name="All Tasks").click()
                    page.get_by_role("button", name="New task").click()
                    page.get_by_label("Task title").fill("Apollo scheduled acceptance")
                    page.get_by_role("button", name="Create task", exact=True).click()
                    expect(page.get_by_text("Task created and assigned to you.")).to_be_visible()
                    row = page.locator(".wind-table tbody tr").filter(has_text="Apollo scheduled acceptance")
                    detail_opener = row.get_by_role("button", name="Details")
                    detail_opener.focus()
                    detail_opener.click()
                    task_dialog = page.locator('[data-surface="task-details"]')
                    expect(task_dialog).to_be_visible()
                    expect(task_dialog.get_by_role("button", name="Close task details")).to_be_focused()
                    # Verify focus restoration before edits refresh/rebuild the triggering table row.
                    task_dialog.get_by_role("button", name="Close task details").click()
                    expect(detail_opener).to_be_focused()
                    detail_opener.click()
                    expect(task_dialog.get_by_role("button", name="Close task details")).to_be_focused()
                    page.get_by_role("button", name="Edit task").click()
                    page.get_by_label("Task description").fill("Scheduled and verified")
                    page.get_by_label("Due date").fill(date.today().isoformat())
                    page.get_by_role("button", name="Save task").click()
                    expect(page.get_by_text("Task details saved.")).to_be_visible()
                    page.get_by_label("New checklist item").fill("Capture evidence")
                    page.locator('section[aria-label="Task checklist"]').get_by_role("button", name="Add").click()
                    expect(page.get_by_text("Capture evidence")).to_be_visible()
                    page.get_by_label("Add comment").fill("M3 test comment")
                    page.get_by_role("button", name="Post comment").click()
                    expect(page.get_by_text("M3 test comment")).to_be_visible()
                    page.get_by_role("button", name="Close task details").click()
                    page.get_by_role("button", name="Task Board").click()
                    expect(page.locator('[data-surface="operator-task-board"]')).to_be_visible()
                    page.get_by_label("Move Apollo scheduled acceptance").select_option("progress")
                    expect(page.get_by_text("Task moved to progress.")).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_m3_board.png"), full_page=True)
                    page.get_by_role("button", name="My Day").click()
                    expect(page.locator('[data-surface="operator-my-day"]')).to_be_visible()
                    expect(page.get_by_text("Apollo scheduled acceptance")).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_m3_my_day.png"), full_page=True)
                    page.get_by_role("button", name="Calendar", exact=True).click()
                    expect(page.locator('[data-surface="operator-calendar"]')).to_be_visible()
                    expect(page.get_by_text("Apollo scheduled acceptance")).to_be_visible()
                    page.get_by_role("button", name="New event").click()
                    page.get_by_label("Event title").fill("M3 calendar meeting")
                    page.get_by_role("button", name="Save event").click()
                    expect(page.get_by_text("Calendar event created.")).to_be_visible()
                    expect(page.get_by_text("M3 calendar meeting")).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_m3_calendar.png"), full_page=True)
                    # Native Apollo administrative canvas and public process execution smoke.
                    page.get_by_role("button", name="Administration").click()
                    expect(page.locator('[data-surface="admin-configure"]')).to_be_visible()
                    page.get_by_role("button", name="New process", exact=True).click()
                    expect(page.locator('[data-surface="admin-process-studio"] .react-flow')).to_be_visible(timeout=12000)
                    expect(page.locator('[data-surface="admin-process-studio"] .react-flow__node').first).to_be_visible()
                    page.get_by_role("button", name="Validate impact").click()
                    expect(page.get_by_text("Publication checks passed.", exact=False)).to_be_visible()
                    page.get_by_role("button", name="Publish", exact=True).click()
                    expect(page.get_by_text("New process version published.")).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_admin_canvas.png"), full_page=True)
                    page.get_by_role("button", name="Processes", exact=True).click()
                    expect(page.locator('[data-surface="operator-processes"]')).to_be_visible()
                    page.get_by_role("button", name="Start", exact=True).click()
                    expect(page.get_by_text("Process started.")).to_be_visible()
                    page.get_by_role("button", name="Complete step", exact=False).click()
                    expect(page.get_by_text("Step completed.")).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_operator_process.png"), full_page=True)

                    # Create a simple isolated rule using the existing authenticated API.
                    session = page.request.get("http://127.0.0.1:5173/api/me").json()
                    workspace_id = session["workspaces"][0]["id"]
                    # M4 data-backed autofill fixture using the existing admin collection API.
                    collection_resp = page.request.post(
                        f"http://127.0.0.1:5173/api/w/{workspace_id}/data-setup",
                        headers={"X-CSRF-Token": session["csrf"]},
                        data={"name": "M4 assets", "slug": "m4_assets",
                              "fields": [
                                  {"key": "sku", "label": "Asset code", "type": "text", "required": True},
                                  {"key": "location", "label": "Location", "type": "text", "required": False}]})
                    assert collection_resp.ok, collection_resp.text()
                    collection_id = collection_resp.json()["id"]
                    record_resp = page.request.post(
                        f"http://127.0.0.1:5173/api/w/{workspace_id}/data-setup/{collection_id}/records",
                        headers={"X-CSRF-Token": session["csrf"]},
                        data={"values": {"sku": "AX-123", "location": "Storage Room"}})
                    assert record_resp.ok, record_resp.text()
                    workflow_resp = page.request.post(
                        f"http://127.0.0.1:5173/api/w/{workspace_id}/workflows",
                        headers={"X-CSRF-Token": session["csrf"]},
                        data={"name": "Apollo rule canvas smoke", "description": "Read-only rule view",
                              "trigger": "task_created", "conditions": [],
                              "actions": [{"type": "set_priority", "value": "high"}], "enabled": False})
                    assert workflow_resp.ok, workflow_resp.text()
                    page.get_by_role("button", name="Administration").click()
                    page.get_by_role("tab", name="Workflow configuration").click()
                    expect(page.locator('[data-surface="admin-workflow-canvas"]')).to_be_visible()
                    page.get_by_role("button", name="Apollo rule canvas smoke", exact=False).click()
                    expect(page.locator('[data-surface="admin-workflow-canvas"] .react-flow__node').first).to_be_visible(timeout=12000)
                    page.get_by_label("Workflow name").fill("Apollo revised workflow")
                    page.get_by_role("button", name="Review impact").click()
                    expect(page.get_by_text("Workflow activation checks passed.")).to_be_visible(timeout=12000)
                    page.once("dialog", lambda dialog: dialog.accept())
                    page.get_by_role("button", name="Publish", exact=True).click()
                    expect(page.get_by_text("Workflow version published.")).to_be_visible(timeout=12000)
                    page.screenshot(path=str(OUT / "apollo_admin_workflow_canvas.png"), full_page=True)
                    # Versioned Form Builder: administrator authors, publishes, then operator submits.
                    page.get_by_role("button", name="Administration").click()
                    page.get_by_role("tab", name="Form governance").click()
                    expect(page.locator('[data-surface="admin-form-builder"]')).to_be_visible()
                    page.get_by_role("button", name="New form", exact=True).click()
                    page.get_by_role("button", name="Add field", exact=True).click()
                    page.get_by_label("Label", exact=True).fill("Asset required")
                    page.get_by_role("button", name="Review publish", exact=True).click()
                    expect(page.get_by_text("Publication checks passed.", exact=False)).to_be_visible()
                    page.once("dialog", lambda dialog: dialog.accept())
                    page.get_by_role("button", name="Publish", exact=True).click()
                    expect(page.get_by_text("Form published. Earlier submissions remain versioned.")).to_be_visible(timeout=15000)
                    page.get_by_role("button", name="Forms", exact=True).click()
                    expect(page.locator('[data-surface="operator-forms"]')).to_be_visible()
                    page.get_by_role("button", name="Open", exact=False).click()
                    page.get_by_label("Asset required", exact=False).fill("Replacement laptop")
                    page.get_by_role("button", name="Submit form", exact=True).click()
                    expect(page.get_by_text("Form submitted.")).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_form_builder_acceptance.png"), full_page=True)
                    # Multi-stage form and protected file upload using the actual Python API.
                    staged_resp = page.request.post(
                        f"http://127.0.0.1:5173/api/w/{workspace_id}/forms",
                        headers={"X-CSRF-Token": session["csrf"]},
                        data={"name": "Apollo staged attachment acceptance",
                              "description": "Two-stage internal request",
                              "status": "published", "submit_roles": ["owner", "admin", "member"],
                              "fields": [
                                  {"id": "request_description", "label": "Request description",
                                   "type": "text", "required": True, "step_id": "stage_1"},
                                  {"id": "evidence", "label": "Evidence", "type": "file",
                                   "required": True, "step_id": "stage_2"}],
                              "steps": [
                                  {"id": "stage_1", "title": "Request", "description": ""},
                                  {"id": "stage_2", "title": "Evidence", "description": ""}]})
                    assert staged_resp.ok, staged_resp.text()
                    page.reload(wait_until="networkidle")
                    page.get_by_role("button", name="Forms", exact=True).click()
                    staged_row = page.locator(".wind-register-row").filter(
                        has_text="Apollo staged attachment acceptance")
                    staged_row.get_by_role("button", name="Open", exact=False).click()
                    page.get_by_label("Request description").fill("Replace damaged workstation")
                    page.get_by_role("button", name="Next stage", exact=False).click()
                    expect(page.get_by_text("Stage 2 of 2: Evidence")).to_be_visible()
                    page.locator('input[type="file"]').set_input_files({
                        "name": "evidence.txt", "mimeType": "text/plain",
                        "buffer": b"Approved QA upload evidence"})
                    expect(page.get_by_text("File attached to this form.")).to_be_visible(timeout=15000)
                    page.get_by_role("button", name="Submit form", exact=True).click()
                    expect(page.get_by_text("Form submitted.")).to_be_visible(timeout=15000)
                    page.screenshot(path=str(OUT / "apollo_staged_upload.png"), full_page=True)
                    # M4 authoring: grouped field visibility, readonly preview, data-backed autofill.
                    page.get_by_role("button", name="Administration").click()
                    page.get_by_role("tab", name="Form governance").click()
                    page.get_by_role("button", name="New form", exact=True).click()
                    page.get_by_label("Form name").fill("M4 conditional form")
                    page.get_by_role("button", name="Add field", exact=True).click()
                    page.get_by_label("Label", exact=True).fill("Asset code")
                    page.get_by_label("New field type").select_option("select")
                    page.get_by_role("button", name="Add field", exact=True).click()
                    page.get_by_label("Label", exact=True).fill("Region")
                    page.get_by_label("New field type").select_option("text")
                    page.get_by_role("button", name="Add field", exact=True).click()
                    page.get_by_label("Label", exact=True).fill("Regional notes")
                    page.get_by_label("Field visibility mode").select_option("all")
                    expect(page.get_by_label("Visibility source 1")).to_have_value("field_2")
                    page.get_by_role("button", name="Preview", exact=True).click()
                    preview = page.locator('[data-surface="form-draft-preview"]')
                    expect(preview).to_be_visible()
                    expect(preview.get_by_label("Regional notes")).to_have_count(0)
                    preview.get_by_label("Region").select_option("Option 1")
                    expect(preview.get_by_label("Regional notes")).to_be_visible()
                    page.get_by_role("button", name="Close preview").click()
                    page.get_by_role("button", name="Autofill", exact=True).click()
                    expect(page.locator('[data-surface="admin-form-autofill"]')).to_be_visible()
                    page.get_by_label("Autofill source collection").select_option(str(collection_id))
                    page.get_by_label("Autofill Regional notes").select_option("location")
                    page.get_by_role("button", name="Review publish", exact=True).click()
                    expect(page.get_by_text("Publication checks passed.", exact=False)).to_be_visible()
                    page.once("dialog", lambda dialog: dialog.accept())
                    page.get_by_role("button", name="Publish", exact=True).click()
                    expect(page.get_by_text("Form published. Earlier submissions remain versioned.")).to_be_visible(timeout=15000)
                    form_list = page.request.get(
                        f"http://127.0.0.1:5173/api/w/{workspace_id}/forms").json()
                    conditional_form = next(f for f in form_list if f["name"] == "M4 conditional form")
                    assert conditional_form["autofill"]["collection_id"] == collection_id
                    assert conditional_form["fields"][2]["show_if"]["all"][0]["field"] == "field_2"
                    page.screenshot(path=str(OUT / "apollo_m4_form_builder.png"), full_page=True)
                    page.get_by_role("button", name="Forms", exact=True).click()
                    form_row = page.locator(".wind-register-row").filter(has_text="M4 conditional form")
                    form_row.get_by_role("button", name="Open").click()
                    page.get_by_label("Lookup record").fill("AX-123")
                    page.get_by_role("button", name="Apply autofill").click()
                    expect(page.get_by_text("Authorized autofill values applied.", exact=False)).to_be_visible()
                    print(json.dumps({"stage": "m4_autofill",
                        "operator_text": page.locator('[data-surface="operator-forms"]').inner_text()[-2500:],
                        "fields": page.locator('[data-surface="operator-forms"] .wind-fields').count(),
                        "selects": page.locator('[data-surface="operator-forms"] select').evaluate_all(
                            "(els) => els.map(e => ({outer: e.outerHTML.slice(0,450), label: e.labels?.[0]?.innerText}))"),
                        "page_errors": errors[-3:]}, indent=2), flush=True)
                    page.get_by_label("Region", exact=True).select_option("Option 1")
                    expect(page.get_by_label("Regional notes")).to_have_value("Storage Room")
                    page.get_by_role("button", name="Submit form", exact=True).click()
                    expect(page.get_by_text("Form submitted.")).to_be_visible()
                    # M4 responses: admins inspect effective answers and change review status.
                    page.get_by_role("button", name="Administration").click()
                    page.get_by_role("tab", name="Form governance").click()
                    page.locator('[data-surface="admin-form-builder"] .wind-studio-register').get_by_role(
                        "button", name="M4 conditional form", exact=False).click()
                    page.get_by_role("button", name="Responses", exact=True).click()
                    response_panel = page.locator('[data-surface="admin-form-responses"]')
                    expect(response_panel).to_be_visible()
                    expect(response_panel.get_by_text("Response #", exact=False).first).to_be_visible()
                    response_panel.get_by_role("button", name="Review", exact=True).first.click()
                    expect(page.locator('[data-surface="form-response-details"]')).to_be_visible()
                    expect(page.get_by_text("Storage Room")).to_be_visible()
                    page.get_by_label("Review status").select_option("completed")
                    page.get_by_role("button", name="Update review").click()
                    expect(page.get_by_text("Submission review status updated.")).to_be_visible()
                    assert response_panel.get_by_role("link", name="Export form responses to Excel").count() == 1
                    page.screenshot(path=str(OUT / "apollo_m4_form_responses.png"), full_page=True)
                    # Force out-of-order history responses using two distinct selections.
                    page.get_by_role("button", name="Forms", exact=True).click()
                    page.locator(".wind-register-row").filter(has_text="M4 conditional form").get_by_role("button", name="Open").click()
                    page.get_by_label("Lookup record").fill("AX-123")
                    page.get_by_role("button", name="Apply autofill").click()
                    expect(page.get_by_text("Authorized autofill values applied.", exact=False)).to_be_visible()
                    page.get_by_label("Region", exact=True).select_option("Option 1")
                    page.get_by_role("button", name="Submit form", exact=True).click()
                    expect(page.get_by_text("Form submitted.")).to_be_visible()
                    page.get_by_role("button", name="Administration").click()
                    page.get_by_role("tab", name="Form governance").click()
                    page.locator('[data-surface="admin-form-builder"] .wind-studio-register').get_by_role(
                        "button", name="M4 conditional form", exact=False).click()
                    page.get_by_role("button", name="Responses", exact=True).click()
                    response_panel = page.locator('[data-surface="admin-form-responses"]')
                    reviews = response_panel.get_by_role("button", name="Review", exact=True)
                    expect(reviews).to_have_count(2)
                    held = []
                    def history_route(route):
                        if not held:
                            held.append(route)
                        else:
                            route.fulfill(json=[{"id":902,"source":"current history","created_at":"2026-11-26"}])
                    pattern = "**/form-submissions/*/revisions"
                    page.route(pattern, history_route)
                    try:
                        with page.expect_request(pattern):
                            reviews.nth(0).click()
                        reviews.nth(1).click()
                        details = page.locator('[data-surface="form-response-details"]')
                        expect(details.get_by_text("Revision #902", exact=True)).to_be_visible()
                        with page.expect_response(lambda response: response.url == held[0].request.url):
                            held[0].fulfill(json=[{"id":901,"source":"stale history","created_at":"2026-11-26"}])
                        # Allow the delivered response and React render to settle.
                        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
                        expect(details.get_by_text("Revision #902", exact=True)).to_be_visible()
                        expect(details.get_by_text("Revision #901", exact=True)).to_have_count(0)
                    finally:
                        page.unroute(pattern, history_route)
                    # Form-to-workflow connections: validate and dry-run the existing mapping contract.
                    page.get_by_role("button", name="Connections", exact=True).click()
                    connection_panel = page.locator('[data-surface="admin-form-connections"]')
                    expect(connection_panel).to_be_visible()
                    connection_panel.get_by_label("Work Item title field").select_option("field_1")
                    connection_panel.get_by_label("Task title field").select_option("field_1")
                    connection_panel.get_by_role("button", name="Preview mapping").click()
                    expect(page.locator('[data-surface="form-connection-preview"]')).to_be_visible()
                    assert "dry_run" in page.locator('[data-surface="form-connection-preview"]').inner_text()
                    connection_panel.get_by_role("button", name="Save connections").click()
                    expect(page.get_by_text("Form connection saved in inactive state.")).to_be_visible()
                    managed = page.request.get(
                        f"http://127.0.0.1:5173/api/w/{workspace_id}/forms/{conditional_form['id']}/connections")
                    assert managed.ok, managed.text()
                    managed_json = managed.json()
                    assert managed_json["workflow_id"] and not managed_json["active"]
                    assert managed_json["config"]["task"]["title_field"] == "field_1"
                    page.screenshot(path=str(OUT / "apollo_m4_form_connections.png"), full_page=True)
                    # M4 Process Studio: edit a published process draft with pinned form maps and forward routes.
                    page.get_by_role("tab", name="Process Studio").click()
                    process_register = page.locator('[data-surface="admin-process-studio"] .wind-studio-register')
                    process_register.get_by_role("button", name="New process", exact=False).first.click()
                    page.get_by_role("button", name="Add step").click()
                    process_canvas = page.locator('[data-surface="admin-process-studio"] .react-flow')
                    expect(process_canvas.locator(".react-flow__node")).to_have_count(2)
                    process_canvas.locator(".react-flow__node").first.click()
                    page.get_by_label("Attached published form").select_option(str(conditional_form["id"]))
                    page.get_by_label("Map Asset code to process data").fill("asset_code")
                    page.get_by_label("Map Asset code to process data").press("Tab")
                    page.get_by_role("button", name="Add condition").click()
                    page.get_by_label("Route 1 field").fill("asset_code")
                    page.get_by_label("Route 1 equals").fill("AX-123")
                    page.get_by_role("button", name="Save draft", exact=True).click()
                    expect(page.get_by_text("Process draft saved.")).to_be_visible()
                    page.get_by_role("button", name="Validate impact").click()
                    expect(page.get_by_text("Publication checks passed.", exact=False)).to_be_visible()
                    page.get_by_role("button", name="Publish", exact=True).click()
                    expect(page.get_by_text("New process version published.")).to_be_visible()
                    process_list = page.request.get(
                        f"http://127.0.0.1:5173/api/w/{workspace_id}/process-definitions").json()
                    saved_process = next(x for x in process_list if x["draft"]["name"] == "New process")
                    assert saved_process["draft"]["steps"][0]["field_map"]["asset_code"] == "field_1"
                    assert saved_process["draft"]["steps"][0]["routes"][0] == {
                        "field": "asset_code", "equals": "AX-123", "to": "step_1"}
                    page.get_by_role("button", name="History", exact=True).click()
                    expect(page.get_by_text("Version 2:", exact=False)).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_m4_process_routes.png"), full_page=True)
                    # Separate member/viewer surfaces: no admin navigation or privileged API.
                    member_ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                    try:
                        member_page = member_ctx.new_page()
                        member_page.goto("http://127.0.0.1:5173/", wait_until="networkidle")
                        member_page.get_by_role("button", name="New here? Create an account").click()
                        member_page.get_by_label("Full name").fill("Apollo Team Member")
                        member_page.get_by_label("Email").fill("apollo-member@example.test")
                        member_page.get_by_label("Password").fill("MemberTestPassword123")
                        member_page.get_by_role("button", name="Create account").click()
                        expect(member_page.get_by_role("heading", name="Overview")).to_be_visible()
                        member_session = member_page.request.get(
                            "http://127.0.0.1:5173/api/me").json()
                        add_member = page.request.post(
                            f"http://127.0.0.1:5173/api/w/{workspace_id}/members",
                            headers={"X-CSRF-Token": session["csrf"]},
                            data={"email": "apollo-member@example.test", "role": "member"})
                        assert add_member.ok, add_member.text()
                        member_page.reload(wait_until="networkidle")
                        member_page.locator(".workspace-switch select").select_option(
                            label="Apollo M1 Operator's Workspace")
                        assert member_page.get_by_role("button", name="Administration").count() == 0
                        member_page.get_by_role("button", name="Forms", exact=True).click()
                        expect(member_page.get_by_text("Apollo staged attachment acceptance")).to_be_visible()
                        denied = member_page.request.get(
                            f"http://127.0.0.1:5173/api/w/{workspace_id}/workflows")
                        assert denied.status == 403, f"Member unexpectedly accessed admin API: {denied.status}"
                        page.get_by_role("button", name="Administration").click()
                        page.get_by_role("tab", name="Team and access").click()
                        expect(page.locator('[data-surface="admin-team"]')).to_be_visible()
                        member_row = page.locator('[data-surface="admin-team"] .wind-register-row').filter(
                            has_text="Apollo Team Member")
                        expect(member_row).to_be_visible()
                        member_row.locator("select").select_option("viewer")
                        expect(page.get_by_text("Member role updated.")).to_be_visible(timeout=12000)
                        member_page.reload(wait_until="networkidle")
                        member_page.locator(".workspace-switch select").select_option(
                            label="Apollo M1 Operator's Workspace")
                        assert member_page.get_by_role("button", name="Administration").count() == 0
                        assert member_page.get_by_role("button", name="New task").count() == 0
                        member_page.get_by_role("button", name="Forms", exact=True).click()
                        expect(member_page.get_by_text("No available forms")).to_be_visible()
                        assert member_page.get_by_role("button", name="Open", exact=False).count() == 0
                        # M3 viewer acceptance: navigation is available; mutations are not.
                        member_page.get_by_role("button", name="Task Board").click()
                        expect(member_page.locator('[data-surface="operator-task-board"]')).to_be_visible()
                        assert member_page.locator('[data-surface="operator-task-board"] select[aria-label^="Move "]').count() == 0
                        member_page.get_by_role("button", name="Calendar", exact=True).click()
                        expect(member_page.locator('[data-surface="operator-calendar"]')).to_be_visible()
                        assert member_page.get_by_role("button", name="New event").count() == 0
                        member_page.get_by_role("button", name="Work Items", exact=True).click()
                        expect(member_page.locator('[data-surface="operator-work-items"]')).to_be_visible()
                        assert member_page.get_by_role("button", name="New work item").count() == 0
                        member_page.locator('[data-surface="operator-work-items"]').get_by_role(
                            "button", name="Open", exact=True).first.click()
                        assert member_page.get_by_role("button", name="Edit details").count() == 0
                        assert member_page.get_by_role("button", name="New linked task").count() == 0
                        member_page.get_by_role("button", name="All Tasks").click()
                        member_page.locator(".wind-table tbody tr").first.get_by_role("button", name="Details").click()
                        expect(member_page.locator('[data-surface="task-details"]')).to_be_visible()
                        assert member_page.get_by_role("button", name="Edit task").count() == 0
                        assert member_page.get_by_label("New checklist item").count() == 0
                        assert member_page.get_by_label("Add comment").count() == 0
                        member_page.get_by_role("button", name="Close task details").click()
                    finally:
                        member_ctx.close()
                    page.set_viewport_size({"width": 390, "height": 844})
                    page.get_by_role("button", name="Open navigation").click()
                    expect(page.locator(".wind-sidebar.open")).to_be_visible()
                    page.screenshot(path=str(OUT / "apollo_m1_mobile.png"), full_page=True)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile sidebar overflow"
                    page.locator(".wind-sidebar.open").get_by_role("button", name="Task Board").click()
                    expect(page.locator('[data-surface="operator-task-board"]')).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Task board horizontal overflow"
                    page.get_by_role("button", name="Open navigation").click()
                    page.locator(".wind-sidebar.open").get_by_role("button", name="Calendar", exact=True).click()
                    expect(page.locator('[data-surface="operator-calendar"]')).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Calendar horizontal overflow"
                    page.screenshot(path=str(OUT / "apollo_m3_mobile_calendar.png"), full_page=True)
                    page.set_viewport_size({"width": 320, "height": 720})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "320px calendar horizontal overflow"
                    # SEC-01: failed revocation must NOT claim the session was signed out.
                    page.set_viewport_size({"width":1280,"height":900})
                    page.route("**/api/auth/logout",lambda route:route.abort())
                    page.get_by_role("button",name="Sign out").click()
                    expect(page.get_by_role("button",name="Sign out")).to_be_visible()
                    expect(page.get_by_role("alert")).to_contain_text("Sign-out was not confirmed")
                    assert page.request.get("http://127.0.0.1:8000/api/me").status==200
                    page.unroute("**/api/auth/logout")
                    page.get_by_role("button",name="Sign out").click()
                    expect(page.get_by_role("button",name="Sign in",exact=True)).to_be_visible()
                    assert page.request.get("http://127.0.0.1:8000/api/me").status==401
                    assert not errors, errors
                    result = {"status": "PASS", "register": "PASS", "task_create": "PASS",
                              "task_complete": "PASS", "persistent_after_reload": "PASS",
                              "mobile_navigation": "PASS", "admin_process_canvas": "PASS",
                              "operator_process_execution": "PASS", "admin_workflow_canvas": "PASS", "admin_workflow_publish": "PASS", "admin_form_publish": "PASS",
                              "operator_form_submission": "PASS", "operator_staged_file_upload": "PASS", "member_viewer_role_surface": "PASS", "page_errors": errors,
                              "database": "isolated synthetic SQLite only"}
                    (OUT / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
                    print(json.dumps(result, indent=2), flush=True)
                finally:
                    browser.close()
        finally:
            if vite is not None: stop(vite)
            stop(backend)

if __name__ == "__main__":
    run()
