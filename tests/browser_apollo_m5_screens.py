#!/usr/bin/env python3
"""M5 correction cycle: audit of screens not previously exercised end to end.

Isolated synthetic SQLite, real Python backend, real Vite UI, Chromium. Covers
  UI-02 Work Items edit/delete, UI-03 task edit/checklist/comment, UI-04 board move,
  UI-09 Team roster by role, UI-10 Insights parity, UI-11 Activity filter,
  UI-16 historical Custom Page schema, UI-18 approval path (independent approver, reject),
  UI-14 import-mapping error handling, and permission-denied API operations.
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

BASE = "http://127.0.0.1:5173"


def js(headers, data=None):
    return {"headers": {**headers, "Content-Type": "application/json"}, "data": json.dumps(data if data is not None else {})}


def run():
    from playwright.sync_api import sync_playwright, expect
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-m5-") as directory:
        env = {**os.environ, "TASKAFDY_DB": str(Path(directory) / "m5.sqlite3"), "PYTHONDONTWRITEBYTECODE": "1"}
        backend = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        vite = None
        try:
            ready("http://127.0.0.1:8000/api/health", backend)
            vite = subprocess.Popen(["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"], cwd=WEB,
                                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            ready("http://127.0.0.1:5173/", vite)
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                try:
                    errors = []

                    def user(name, width=1280):
                        ctx = browser.new_context(viewport={"width": width, "height": 900})
                        page = ctx.new_page()
                        page.on("pageerror", lambda e: errors.append(f"{name}: {e}"))
                        email = f"{name.lower()}@example.test"
                        r = page.request.post(BASE + "/api/auth/register", **js({}, {
                            "name": name, "email": email, "password": "M5IsolatedPassword123"}))
                        assert r.status in (200, 201), r.text()
                        me = r.json()
                        return page, me["csrf"], me["workspaces"][0]["id"], email

                    owner, ocsrf, wid, _ = user("Owner")
                    oh = {"X-CSRF-Token": ocsrf}
                    member, mcsrf, _, memail = user("Member")
                    viewer, vcsrf, _, vemail = user("Viewer")
                    admin2, a2csrf, _, a2email = user("Second")
                    for email, role in ((memail, "member"), (vemail, "viewer"), (a2email, "admin")):
                        r = owner.request.post(BASE + f"/api/w/{wid}/members", **js(oh, {"email": email, "role": role}))
                        assert r.status in (200, 201), r.text()

                    def api(page, method, path, headers, data=None):
                        fn = getattr(page.request, method)
                        return fn(BASE + path, **(js(headers, data) if data is not None or method in ("post", "patch") else {"headers": headers}))

                    # ---- fixtures created through the existing API ----
                    item = api(owner, "post", f"/api/w/{wid}/work-items", oh, {"name": "Audit item", "description": "d", "color": "#009FE3"}).json()
                    task_a = api(owner, "post", f"/api/w/{wid}/tasks", oh, {"title": "Audit task A", "priority": "low", "status": "todo", "work_item_id": item["id"]}).json()["id"]
                    task_b = api(owner, "post", f"/api/w/{wid}/tasks", oh, {"title": "Audit task B", "priority": "medium", "status": "todo"}).json()["id"]

                    def sign_in_view(page, workspace_id):
                        page.goto(BASE, wait_until="networkidle")
                        expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
                        page.locator(".workspace-switch select").select_option(str(workspace_id))
                        page.wait_for_timeout(600)

                    # ================= OWNER =================
                    sign_in_view(owner, wid)
                    # UI-10 Insights parity
                    owner.get_by_role("button", name="Insights", exact=True).click()
                    ins = owner.locator('[data-surface="insights"]')
                    expect(ins.get_by_text("Team members", exact=True)).to_be_visible()
                    expect(ins.locator(".wind-metric").filter(has_text="Team members").locator("strong")).to_have_text("4")
                    health = owner.locator('[data-surface="work-item-health"]')
                    expect(health.get_by_text("Audit item")).to_be_visible()
                    expect(health.get_by_text("0 of 1 tasks")).to_be_visible()
                    results["UI-10_insights_parity"] = "PASS"

                    # UI-03 task edit, checklist, comment (persisted)
                    owner.get_by_role("button", name="All Tasks", exact=True).click()
                    owner.locator(".wind-table tbody tr").filter(has_text="Audit task A").get_by_role("button", name="Details").click()
                    dlg = owner.get_by_role("dialog")
                    dlg.get_by_role("button", name="Edit task").click()
                    dlg.get_by_label("Task title").fill("Audit task A (edited)")
                    dlg.get_by_label("Status").select_option("progress")
                    dlg.get_by_label("Priority").select_option("urgent")
                    dlg.get_by_label("Due date").fill("2027-02-01")
                    dlg.get_by_label("Assign to").select_option(label="Member")
                    dlg.get_by_role("button", name="Save task").click()
                    expect(owner.get_by_text("Task details saved.")).to_be_visible(timeout=12000)
                    dlg.get_by_label("New checklist item").fill("Check one")
                    dlg.get_by_role("button", name="Add", exact=True).click()
                    expect(dlg.get_by_text("Check one")).to_be_visible(timeout=8000)
                    dlg.get_by_label("Add comment").fill("Audit comment")
                    dlg.get_by_role("button", name="Post comment").click()
                    expect(dlg.get_by_text("Audit comment")).to_be_visible(timeout=8000)
                    saved = api(owner, "get", f"/api/tasks/{task_a}", oh).json()
                    assert saved["title"] == "Audit task A (edited)" and saved["status"] == "progress" \
                        and saved["priority"] == "urgent" and saved["due_date"] == "2027-02-01" \
                        and saved["assigned_to"] is not None and saved["work_item_id"] == item["id"], saved
                    assert [c["label"] for c in api(owner, "get", f"/api/tasks/{task_a}/checklist", oh).json()] == ["Check one"]
                    assert [c["body"] for c in api(owner, "get", f"/api/tasks/{task_a}/comments", oh).json()] == ["Audit comment"]
                    owner.keyboard.press("Escape")
                    results["UI-03_task_edit_checklist_comment"] = "PASS"

                    # UI-04 board move
                    owner.get_by_role("button", name="Task Board", exact=True).click()
                    owner.get_by_label("Move Audit task B").select_option("done")
                    expect(owner.get_by_text("Task moved", exact=False)).to_be_visible(timeout=12000)
                    assert api(owner, "get", f"/api/tasks/{task_b}", oh).json()["status"] == "done"
                    results["UI-04_board_move"] = "PASS"

                    # UI-02 work item edit then delete keeps tasks
                    owner.get_by_role("button", name="Work Items", exact=True).click()
                    wi = owner.locator('[data-surface="operator-work-items"]')
                    wi.get_by_role("button", name="Open").first.click()
                    owner.get_by_role("button", name="Edit details").click()
                    owner.get_by_label("Name").fill("Audit item renamed")
                    owner.get_by_role("button", name="Save changes").click()
                    expect(owner.get_by_text("Work item updated.")).to_be_visible(timeout=12000)
                    names = [w["name"] for w in api(owner, "get", f"/api/w/{wid}/work-items", oh).json()]
                    assert names == ["Audit item renamed"], names
                    owner.once("dialog", lambda d: d.accept())
                    owner.get_by_role("button", name="Delete work item").click()
                    expect(owner.get_by_text("Work item deleted", exact=False)).to_be_visible(timeout=12000)
                    assert api(owner, "get", f"/api/w/{wid}/work-items", oh).json() == []
                    kept = api(owner, "get", f"/api/tasks/{task_a}", oh).json()
                    assert kept["work_item_id"] is None and kept["title"] == "Audit task A (edited)", kept
                    results["UI-02_work_item_edit_delete_preserves_tasks"] = "PASS"

                    # UI-11 activity filter
                    owner.get_by_role("button", name="Activity", exact=True).click()
                    act = owner.locator('[data-surface="activity"]')
                    expect(act.locator(".wind-register-row").first).to_be_visible(timeout=8000)
                    total = act.locator(".wind-register-row").count()
                    act.get_by_label("Search activity").fill("Audit task B")
                    filtered = act.locator(".wind-register-row").count()
                    assert 0 < filtered < total, (filtered, total)
                    act.get_by_label("Search activity").fill("zzz-no-match")
                    expect(act.get_by_text("No matching activity events.")).to_be_visible()
                    results["UI-11_activity_filter"] = "PASS"

                    # UI-16 historical schema: record stored before an optional field was added
                    created = api(owner, "post", f"/api/w/{wid}/data-builder", oh, {
                        "kind": "page", "name": "Historic Page", "slug": "historic_page",
                        "fields": [{"key": "title", "label": "Title", "type": "text", "required": True}]}).json()
                    pages = api(owner, "get", f"/api/w/{wid}/data-builder", oh).json()["pages"]
                    page_row = next(p for p in pages if p["name"] == "Historic Page")
                    cid = page_row["collection_id"]
                    r = api(owner, "post", f"/api/w/{wid}/pages/{page_row['id']}/records", oh, {"values": {"title": "Old record"}})
                    assert r.status == 201, r.text()
                    new_fields = [
                        {"key": "title", "label": "Title", "type": "text", "required": True},
                        {"key": "notes", "label": "Notes", "type": "text", "required": False},
                        {"key": "flag", "label": "Flag", "type": "boolean", "required": False}]
                    coll = api(owner, "get", f"/api/w/{wid}/data-setup/{cid}", oh)
                    upd = api(owner, "patch", f"/api/w/{wid}/data-setup/{cid}", oh,
                              {"name": "Historic Page", "slug": "historic_page", "fields": new_fields})
                    assert upd.status == 200, upd.text()
                    # backend refuses to retype or drop a stored field (historical compatibility guard)
                    bad = api(owner, "patch", f"/api/w/{wid}/data-setup/{cid}", oh,
                              {"name": "Historic Page", "slug": "historic_page",
                               "fields": [{"key": "notes", "label": "Notes", "type": "text", "required": False}]})
                    assert bad.status == 400, bad.status
                    owner.get_by_role("button", name="Custom Pages", exact=True).click()
                    cp = owner.locator('[data-surface="custom-pages"]')
                    cp.get_by_role("button", name="Historic Page").click()
                    expect(cp.get_by_text("Notes: —", exact=False)).to_be_visible(timeout=8000)
                    rec = api(owner, "get", f"/api/w/{wid}/pages/{page_row['id']}/records", oh).json()[0]
                    cp.get_by_role("button", name=f"Edit record #{rec['id']}").click()
                    cp.get_by_label("Notes").fill("added later")
                    cp.get_by_role("button", name="Save record").click()
                    expect(owner.get_by_text("Page record saved.")).to_be_visible(timeout=12000)
                    values = api(owner, "get", f"/api/w/{wid}/pages/{page_row['id']}/records", oh).json()[0]["values"]
                    assert values["title"] == "Old record" and values["notes"] == "added later", values
                    results["UI-16_historical_schema_edit"] = "PASS"

                    # UI-18 approval path: starter cannot approve, independent admin can; reject path
                    steps = [{"key": "prepare", "title": "Prepare", "type": "task", "next": "approve"},
                             {"key": "approve", "title": "Approve", "type": "approval", "next": "execute"},
                             {"key": "execute", "title": "Execute", "type": "task"}]
                    dresp = api(owner, "post", f"/api/w/{wid}/process-definitions", oh, {"name": "Audit approval", "steps": steps})
                    assert dresp.status in (200, 201), (dresp.status, dresp.text())
                    dfn = dresp.json()
                    pub = api(owner, "post", f"/api/w/{wid}/process-definitions/{dfn['id']}/publish", oh, {"expected_revision": dfn["draft_revision"]})
                    assert pub.status in (200, 201), pub.text()
                    owner.get_by_title("Refresh data").click()
                    owner.wait_for_timeout(800)
                    owner.get_by_role("button", name="Processes", exact=True).click()
                    ops = owner.locator('[data-surface="operator-processes"]')
                    ops.get_by_role("button", name="Start", exact=True).click()
                    expect(owner.get_by_text("Process started.")).to_be_visible(timeout=12000)
                    exe = owner.locator('[data-surface="process-execution"]')
                    expect(exe.get_by_text("Current step: Prepare")).to_be_visible()
                    exe.get_by_role("button", name="Complete step").click()
                    expect(exe.get_by_text("Current step: Approve")).to_be_visible(timeout=12000)
                    expect(exe.get_by_role("button", name="Approve", exact=True)).to_be_disabled()
                    expect(exe.get_by_role("button", name="Reject", exact=True)).to_be_disabled()
                    expect(exe.get_by_text("Approval requires an independent administrator.")).to_be_visible()
                    instances = api(owner, "get", f"/api/w/{wid}/process-instances", oh).json()
                    inst1 = instances[0]["id"]
                    # direct API self-approval is also rejected by the backend, state unchanged
                    denied = api(owner, "post", f"/api/w/{wid}/process-instances/{inst1}/advance", oh,
                                 {"expected_step_key": "approve", "decision": "approve", "idempotency_key": "self-approve-1", "data": {}})
                    assert denied.status == 403, (denied.status, denied.text())
                    assert api(owner, "get", f"/api/w/{wid}/process-instances/{inst1}", oh).json()["current_step_key"] == "approve"

                    sign_in_view(admin2, wid)
                    admin2.get_by_role("button", name="Processes", exact=True).click()
                    admin2.locator('[data-surface="operator-processes"]').get_by_role("button", name="View").first.click()
                    ex2 = admin2.locator('[data-surface="process-execution"]')
                    expect(ex2.get_by_role("button", name="Approve", exact=True)).to_be_enabled(timeout=8000)
                    ex2.get_by_role("button", name="Approve", exact=True).click()
                    expect(ex2.get_by_text("Current step: Execute")).to_be_visible(timeout=12000)
                    # second instance: independent admin rejects
                    start2 = api(owner, "post", f"/api/w/{wid}/process-instances", oh, {"definition_id": dfn["id"], "idempotency_key": "audit-start-2"})
                    assert start2.status in (200, 201), start2.text()
                    inst2 = start2.json()["id"]
                    adv = api(owner, "post", f"/api/w/{wid}/process-instances/{inst2}/advance", oh,
                              {"expected_step_key": "prepare", "decision": "complete", "idempotency_key": "audit-prep-2", "data": {}})
                    assert adv.status in (200, 201), adv.text()
                    admin2.locator('[data-surface="operator-processes"]').get_by_role("button", name="Refresh").click()
                    admin2.locator('[data-surface="operator-processes"] .wind-register-row').filter(has_text="#%d ·" % inst2).get_by_role("button", name="View").click()
                    ex2 = admin2.locator('[data-surface="process-execution"]')
                    expect(ex2.get_by_text("Instance #%d" % inst2, exact=False)).to_be_visible(timeout=8000)
                    ex2.get_by_role("button", name="Reject", exact=True).click()
                    expect(admin2.get_by_text("Decision recorded.")).to_be_visible(timeout=12000)
                    run1 = api(owner, "get", f"/api/w/{wid}/process-instances/{inst1}", oh).json()
                    run2 = api(owner, "get", f"/api/w/{wid}/process-instances/{inst2}", oh).json()
                    kinds1 = [e["event_type"] for e in run1["events"]]
                    kinds2 = [e["event_type"] for e in run2["events"]]
                    assert "approval_approved" in kinds1 and run1["current_step_key"] == "execute", (kinds1, run1["current_step_key"])
                    assert "approval_rejected" in kinds2 and run2["status"] != "active", (kinds2, run2["status"])
                    results["UI-18_approval_independent_and_reject"] = "PASS"
                    results["UI-18_reject_final_status"] = run2["status"]

                    # UI-14 import-mapping: malformed JSON shows a readable message, nothing is created
                    owner.get_by_role("button", name="Administration", exact=True).click()
                    owner.get_by_role("tab", name="Integrations").click()
                    ic = owner.locator('[data-surface="integration-controls"]')
                    ic.get_by_label("Source name").fill("Bad mapping")
                    ic.get_by_label("Public HTTPS URL").fill("https://example.com/feed.json")
                    ic.get_by_label("Destination collection").select_option(index=1)
                    ic.get_by_label("Source unique key").fill("id")
                    ic.get_by_label("Field mapping JSON").fill("{title:")
                    ic.get_by_role("button", name="Create import source").click()
                    expect(owner.get_by_text("Field mapping must be valid JSON", exact=False)).to_be_visible(timeout=8000)
                    assert api(owner, "get", f"/api/w/{wid}/integration-sources", oh).json() == []
                    results["UI-14_import_mapping_error"] = "PASS"

                    # ================= MEMBER / VIEWER =================
                    for who, page, role in (("member", member, "member"), ("viewer", viewer, "viewer")):
                        sign_in_view(page, wid)
                        nav = page.locator('[aria-label="Main navigation"]')
                        expect(nav.get_by_role("button", name="Team", exact=True)).to_be_visible()
                        assert nav.get_by_role("button", name="Administration", exact=True).count() == 0
                        nav.get_by_role("button", name="Team", exact=True).click()
                        roster = page.locator('[data-surface="team-roster"]')
                        expect(roster).to_be_visible(timeout=8000)
                        expect(roster.locator(".wind-register-row")).to_have_count(4, timeout=8000)
                        for forbidden in ("Add member",):
                            assert roster.get_by_role("button", name=forbidden).count() == 0
                        assert roster.locator("select").count() == 0, "role selects must not be offered"
                        assert roster.locator('button[aria-label^="Remove"]').count() == 0
                        results[f"UI-09_team_roster_readonly_{who}"] = "PASS"
                    # viewer: no create control, backend rejects direct writes and state is unchanged
                    assert viewer.get_by_role("button", name="New task").count() == 0
                    before = api(owner, "get", f"/api/tasks/{task_a}", oh).json()
                    for method, path, data in (
                        ("patch", f"/api/tasks/{task_a}", {"title": "hijack"}),
                        ("post", f"/api/w/{wid}/tasks", {"title": "viewer task"}),
                        ("post", f"/api/w/{wid}/work-items", {"name": "viewer item"}),
                    ):
                        r = api(viewer, method, path, {"X-CSRF-Token": vcsrf}, data)
                        assert r.status == 403, (method, path, r.status, r.text())
                    after = api(owner, "get", f"/api/tasks/{task_a}", oh).json()
                    assert before["title"] == after["title"]
                    # member cannot manage the team
                    r = api(member, "post", f"/api/w/{wid}/members", {"X-CSRF-Token": mcsrf}, {"email": "x@example.test", "role": "member"})
                    assert r.status == 403, r.status
                    results["permission_denied_operations"] = "PASS"
                    assert not errors, errors
                finally:
                    browser.close()
        finally:
            if vite:
                try:
                    os.killpg(vite.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                vite.wait(timeout=10)
            stop(backend)
    OUT.joinpath("m5_screens.json").write_text(json.dumps({"results": results, "database": "isolated synthetic SQLite only"}, indent=2))
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(run())
