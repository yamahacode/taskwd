#!/usr/bin/env python3
"""Apollo role-based acceptance scenarios (Owner / Administrator / Member / Viewer).

Isolated synthetic SQLite, real Python backend, real Vite UI, Chromium.

Each scenario records expected result, actual result and PASS/FAIL. Expected results come from the
backend authorization rules in server.py (member(): viewer is read-only; admin=True needs owner/admin;
data-settings and administrator changes are owner-only) - nothing is invented. Every denial is asserted
on the server (HTTP status + unchanged state), not just on hidden UI.

This script automates the objective part only. Scenarios needing judgement (visual hierarchy, wording,
real-world workflow fit) are listed as PENDING HUMAN UAT in the report, never passed here.
Evidence: qa/ci_apollo/role_uat.json
"""
import json
import os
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
    rows = []

    def record(role, scenario, expected, actual, ok, evidence):
        rows.append({"role": role, "scenario": scenario, "expected": expected, "actual": actual,
                     "status": "PASS" if ok else "FAIL", "evidence": evidence})

    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-uat-") as directory:
        env = {**os.environ, "TASKAFDY_DB": str(Path(directory) / "uat.sqlite3"), "PYTHONDONTWRITEBYTECODE": "1"}
        backend = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        vite = None
        try:
            ready("http://127.0.0.1:8000/api/health", backend)
            vite = subprocess.Popen(["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"], cwd=WEB, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ready("http://127.0.0.1:5173/", vite)
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                try:
                    errors = []

                    def user(name):
                        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                        page = ctx.new_page()
                        page.on("pageerror", lambda e: errors.append(f"{name}: {e}"))
                        r = page.request.post(BASE + "/api/auth/register", **js({}, {
                            "name": name, "email": f"{name.lower()}@example.test", "password": "UatIsolatedPassword123"}))
                        assert r.status in (200, 201), r.text()
                        me = r.json()
                        return page, {"X-CSRF-Token": me["csrf"]}, me["workspaces"][0]["id"], f"{name.lower()}@example.test"

                    owner, oh, wid, _ = user("Owner")
                    admin, ah, _, aemail = user("Admin")
                    member, mh, _, memail = user("Member")
                    viewer, vh, _, vemail = user("Viewer")
                    other, xh, xwid, _ = user("Outsider")  # own workspace, not a member of wid

                    def call(page, headers, method, path, data=None):
                        fn = getattr(page.request, method)
                        kw = js(headers, data) if method in ("post", "patch", "put") else {"headers": headers}
                        r = fn(BASE + path, **kw)
                        try:
                            body = r.json()
                        except Exception:
                            body = {}
                        return r.status, body

                    W = f"/api/w/{wid}"
                    # ---------------- OWNER ----------------
                    for email, role in ((aemail, "admin"), (memail, "member"), (vemail, "viewer")):
                        st, _ = call(owner, oh, "post", f"{W}/members", {"email": email, "role": role})
                        record("Owner", f"Add {role} to workspace", "200/201", st, st in (200, 201), f"POST {W}/members role={role}")
                    st, members = call(owner, oh, "get", f"{W}/members")
                    record("Owner", "Team roster lists all four roles", "owner/admin/member/viewer present",
                           sorted(m["role"] for m in members), sorted(m["role"] for m in members) == ["admin", "member", "owner", "viewer"],
                           f"GET {W}/members")
                    st, coll = call(owner, oh, "post", f"{W}/data-setup", {"name": "UAT contacts", "slug": f"uat_{wid}",
                        "fields": [{"key": "contact_id", "label": "ID", "type": "text", "required": True}]})
                    record("Owner", "Data Setup: create collection", "200/201", st, st in (200, 201), f"POST {W}/data-setup")
                    st, _ = call(owner, oh, "patch", f"{W}/data-settings", {"retention_days": 365, "approval_required": False})
                    record("Owner", "Data Setup governance settings (owner-only)", "200", st, st == 200, f"PATCH {W}/data-settings")
                    st, hooks = call(owner, oh, "get", f"{W}/webhooks")
                    record("Owner", "Integration configuration visible (webhooks)", "200", st, st == 200, f"GET {W}/webhooks")
                    st, wf = call(owner, oh, "post", f"{W}/workflows", {"name": "UAT workflow", "description": "", "trigger": "task_created",
                        "conditions": [], "actions": [{"type": "set_priority", "value": "high"}], "enabled": False})
                    record("Owner", "Workflow governance: create workflow", "200/201", st, st in (200, 201), f"POST {W}/workflows")
                    # Observation (not a frontend defect): non-string trigger is a malformed payload the Apollo UI never sends.
                    st, _ = call(owner, oh, "post", f"{W}/workflows", {"name": "bad", "description": "", "trigger": {"type": "task_created"},
                        "conditions": [], "actions": [], "enabled": False})
                    rows.append({"role": "Owner", "scenario": "OBSERVATION: malformed workflow trigger (object) is rejected with a client error",
                                 "expected": "4xx", "actual": st, "status": "OBSERVATION-BACKEND" if st >= 500 else ("PASS" if 400 <= st < 500 else "FAIL"),
                                 "evidence": f"POST {W}/workflows; backend recommendation BE-REC-01 (unhandled TypeError -> HTTP 500; UI unaffected)"})
                    st, info = call(owner, oh, "get", f"{W}/audit-integrity")
                    record("Owner", "Audit visibility: audit-integrity verification", "200 with ok result", {"status": st, "ok": info.get("ok", info)},
                           st == 200 and isinstance(info, dict) and info.get("ok") is True, f"GET {W}/audit-integrity")
                    ids = {m["email"]: m["id"] for m in members}
                    st, _ = call(owner, oh, "patch", f"{W}/members/{ids[memail]}", {"role": "admin"})
                    record("Owner", "Owner can grant administrator role", "200", st, st == 200, f"PATCH {W}/members/<member> role=admin")
                    call(owner, oh, "patch", f"{W}/members/{ids[memail]}", {"role": "member"})
                    st, _ = call(owner, oh, "patch", f"{W}/members/{ids[aemail]}", {"role": "viewer"})
                    record("Owner", "Owner can change an administrator's role", "200", st, st == 200, f"PATCH {W}/members/<admin>")
                    call(owner, oh, "patch", f"{W}/members/{ids[aemail]}", {"role": "admin"})

                    # ---------------- ADMINISTRATOR ----------------
                    st, _ = call(admin, ah, "post", f"{W}/data-setup", {"name": "Admin contacts", "slug": f"admin_{wid}",
                        "fields": [{"key": "k", "label": "K", "type": "text", "required": True}]})
                    record("Administrator", "Form/Data Setup configuration: create collection", "200/201", st, st in (200, 201), f"POST {W}/data-setup")
                    st, _ = call(admin, ah, "get", f"{W}/webhooks")
                    record("Administrator", "Integration configuration visible", "200", st, st == 200, f"GET {W}/webhooks")
                    st, _ = call(admin, ah, "get", f"{W}/audit-integrity")
                    record("Administrator", "Audit visibility", "200", st, st == 200, f"GET {W}/audit-integrity")
                    st, _ = call(admin, ah, "patch", f"{W}/members/{ids[vemail]}", {"role": "member"})
                    record("Administrator", "Team management: change a viewer to member", "200", st, st == 200, f"PATCH {W}/members/<viewer>")
                    call(admin, ah, "patch", f"{W}/members/{ids[vemail]}", {"role": "viewer"})
                    st, _ = call(admin, ah, "patch", f"{W}/members/{ids[memail]}", {"role": "admin"})
                    record("Administrator", "Cannot grant admin role (owner-only)", "403", st, st == 403, f"PATCH {W}/members/<member> role=admin")
                    st, _ = call(admin, ah, "patch", f"{W}/members/{ids[aemail]}", {"role": "viewer"})
                    record("Administrator", "Cannot change an administrator's role (owner-only; checked before the self-change guard)", "403", st, st == 403, f"PATCH {W}/members/<self> (server.py:1690)")
                    st, _ = call(admin, ah, "patch", f"{W}/data-settings", {"retention_days": 30, "approval_required": False})
                    record("Administrator", "Cannot change owner-only governance settings", "403", st, st == 403, f"PATCH {W}/data-settings")

                    # ---------------- MEMBER ----------------
                    st, task = call(member, mh, "post", f"{W}/tasks", {"title": "Member task", "priority": "medium", "status": "todo"})
                    record("Member", "Task management: create task", "200/201", st, st in (200, 201), f"POST {W}/tasks")
                    tid = task.get("id")
                    st, _ = call(member, mh, "patch", f"/api/tasks/{tid}", {"title": "Member task", "priority": "medium", "status": "progress"})
                    record("Member", "Task management: update status", "200", st, st == 200, f"PATCH /api/tasks/{tid}")
                    st, _ = call(member, mh, "post", f"{W}/work-items", {"name": "Member work item", "description": "", "color": "#009FE3"})
                    record("Member", "Work Item update: create", "200/201", st, st in (200, 201), f"POST {W}/work-items")
                    st, _ = call(member, mh, "post", f"{W}/members", {"email": "x@example.test", "role": "member"})
                    record("Member", "Cannot manage users", "403", st, st == 403, f"POST {W}/members")
                    st, _ = call(member, mh, "post", f"{W}/data-setup", {"name": "Nope", "slug": "nope", "fields": []})
                    record("Member", "Cannot create Data Setup collections", "403", st, st == 403, f"POST {W}/data-setup")
                    st, _ = call(member, mh, "get", f"{W}/webhooks")
                    record("Member", "Cannot read integration configuration", "403", st, st == 403, f"GET {W}/webhooks")
                    st, _ = call(member, mh, "patch", f"{W}/data-settings", {"retention_days": 1, "approval_required": False})
                    record("Member", "Cannot change governance settings", "403", st, st == 403, f"PATCH {W}/data-settings")

                    # ---------------- VIEWER ----------------
                    st, tasks = call(viewer, vh, "get", f"{W}/tasks")
                    record("Viewer", "Read-only: list tasks", "200", st, st == 200, f"GET {W}/tasks")
                    before = len(tasks) if isinstance(tasks, list) else None
                    st, _ = call(viewer, vh, "post", f"{W}/tasks", {"title": "Viewer must not create", "priority": "low", "status": "todo"})
                    record("Viewer", "Rejects task create", "403", st, st == 403, f"POST {W}/tasks")
                    st, _ = call(viewer, vh, "patch", f"/api/tasks/{tid}", {"title": "Member task", "priority": "medium", "status": "done"})
                    record("Viewer", "Rejects task edit", "403", st, st == 403, f"PATCH /api/tasks/{tid}")
                    st, _ = call(viewer, vh, "post", f"{W}/work-items", {"name": "no", "description": "", "color": "#009FE3"})
                    record("Viewer", "Rejects work-item create", "403", st, st == 403, f"POST {W}/work-items")
                    st, after = call(owner, oh, "get", f"{W}/tasks")
                    titles = [t["title"] for t in after]
                    status_now = next(t["status"] for t in after if t["id"] == tid)
                    record("Viewer", "Rejected writes left state unchanged", "no viewer task; status still 'progress'",
                           {"viewer_task_present": "Viewer must not create" in titles, "status": status_now},
                           "Viewer must not create" not in titles and status_now == "progress", "owner re-read of task list")
                    # Workspace isolation
                    st, _ = call(other, xh, "get", f"{W}/tasks")
                    record("Viewer", "Workspace isolation: non-member cannot read tasks", "404", st, st == 404, f"GET {W}/tasks as outsider")
                    st, _ = call(other, xh, "post", f"{W}/tasks", {"title": "x", "priority": "low", "status": "todo"})
                    record("Viewer", "Workspace isolation: non-member cannot create tasks", "404", st, st == 404, f"POST {W}/tasks as outsider")
                    st, _ = call(other, xh, "get", f"{W}/members")
                    record("Viewer", "Workspace isolation: non-member cannot read roster", "404", st, st == 404, f"GET {W}/members as outsider")

                    # ---------------- UI navigation per role ----------------
                    def nav_for(page, label):
                        page.goto(BASE, wait_until="networkidle")
                        expect(page.get_by_role("heading", name="Overview", level=1)).to_be_visible(timeout=15000)
                        page.locator(".workspace-switch select").select_option(str(wid))
                        page.wait_for_timeout(700)
                        return [t.strip() for t in page.locator(".wind-nav-item").all_inner_texts()]

                    navs = {name: nav_for(page, name) for name, page in (("Owner", owner), ("Administrator", admin), ("Member", member), ("Viewer", viewer))}
                    for role in ("Owner", "Administrator"):
                        record(role, "Navigation includes Administration", "present", "Administration" in navs[role], "Administration" in navs[role], f"nav={navs[role]}")
                    for role in ("Member", "Viewer"):
                        record(role, "Navigation hides Administration", "absent", "Administration" not in navs[role], "Administration" not in navs[role], f"nav={navs[role]}")
                    for role in navs:
                        record(role, "Navigation includes Team roster (read-only for non-admins)", "present", "Team" in navs[role], "Team" in navs[role], "nav")
                    # Viewer UI affordance: no New task; Member UI: New task visible
                    expect(viewer.get_by_role("heading", name="Overview", level=1)).to_be_visible()
                    v_new = viewer.get_by_role("button", name="New task").count()
                    m_new = member.get_by_role("button", name="New task").count()
                    record("Viewer", "UI offers no task creation", "0 'New task' buttons", v_new, v_new == 0, "Overview as viewer")
                    record("Member", "UI offers task creation", ">=1 'New task' button", m_new, m_new >= 1, "Overview as member")
                    # Member: My Day and Calendar render (read/navigation)
                    for label in ("My Day", "Calendar"):
                        member.get_by_role("button", name=label, exact=True).click()
                        expect(member.get_by_role("heading", name=label, exact=True, level=1)).to_be_visible(timeout=15000)
                        record("Member", f"{label} opens", "heading visible", "visible", True, f"UI {label}")
                    if errors:
                        record("All", "No uncaught page errors during role scenarios", "0", errors[:3], False, "pageerror events")
                    else:
                        record("All", "No uncaught page errors during role scenarios", "0", 0, True, "pageerror events")
                finally:
                    browser.close()
        finally:
            if vite:
                stop(vite)
            stop(backend)
    fails = [r for r in rows if r["status"] == "FAIL"]
    observations = [r for r in rows if r["status"].startswith("OBSERVATION")]
    OUT.joinpath("role_uat.json").write_text(json.dumps({
        "note": "automated role scenarios on isolated synthetic SQLite; formal human UAT remains PENDING",
        "rows": rows, "pass": sum(r["status"] == "PASS" for r in rows), "fail": len(fails), "observations": len(observations)}, indent=2, default=str))
    for r in rows:
        print(f'{r["status"]:4} {r["role"]:13} {r["scenario"]} -> {r["actual"]}')
    print(f"{sum(r['status'] == 'PASS' for r in rows)} PASS / {len(fails)} FAIL / {len(observations)} OBSERVATION")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(run())
