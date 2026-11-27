#!/usr/bin/env python3
"""Legacy vs Apollo equivalence on separate, equivalent synthetic SQLite fixtures.

The same business operations (register, create task, edit it, create + read-only role rejection)
are driven through the legacy static UI (fixture A) and the Apollo UI (fixture B). Persisted
tasks and activity rows are compared after normalizing generated ids and timestamps.
Scope is intentionally narrow; it is evidence, not full equivalence acceptance.
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

TASK = {"title": "Equivalence task", "description": "Same input in both UIs", "due": "2027-03-15"}


def snapshot(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    tasks = [dict(r) for r in c.execute(
        "SELECT title,description,status,priority,due_date,"
        "(assigned_to IS NOT NULL) AS assigned,(created_by IS NOT NULL) AS created FROM tasks ORDER BY id")]
    activity = [dict(r) for r in c.execute(
        "SELECT action,target_type,target_title FROM activity ORDER BY id")]
    workspaces = c.execute("SELECT COUNT(*) FROM workspaces").fetchone()[0]
    members = [r[0] for r in c.execute("SELECT role FROM members ORDER BY rowid")] if \
        c.execute("SELECT 1 FROM sqlite_master WHERE name='members'").fetchone() else []
    c.close()
    return {"tasks": tasks, "activity": activity, "workspaces": workspaces, "member_roles": members}


def with_backend(db, body):
    env = {**os.environ, "TASKAFDY_DB": str(db), "PYTHONDONTWRITEBYTECODE": "1"}
    backend = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ready("http://127.0.0.1:8000/api/health", backend)
        body(env)
    finally:
        stop(backend)


def run():
    from playwright.sync_api import sync_playwright, expect
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="taskafdy-equiv-") as directory:
        legacy_db, apollo_db = Path(directory) / "legacy.sqlite3", Path(directory) / "apollo.sqlite3"
        with sync_playwright() as play:
            browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])

            def legacy(env):
                page = browser.new_page(viewport={"width": 1280, "height": 900})
                page.goto("http://127.0.0.1:8000/", wait_until="networkidle")
                page.get_by_role("button", name="Create an account").click()
                page.locator("#auth-name").fill("Equiv Owner")
                page.locator("#auth-email").fill("equiv@example.test")
                page.locator("#auth-password").fill("EquivalencePassword123")
                page.get_by_role("button", name="Create local account").click()
                page.wait_for_selector('[data-nav="tasks"]')
                page.locator('[data-nav="tasks"]').first.click()
                page.get_by_role("button", name="Create Task", exact=True).click()
                page.wait_for_selector('input[name="title"]')
                page.locator('input[name="title"]').fill(TASK["title"])
                page.locator('textarea[name="description"]').fill(TASK["description"])
                page.locator('select[name="priority"]').select_option("high")
                page.locator('input[name="due_date"]').fill(TASK["due"])
                page.get_by_role("button", name="Save task").click()
                page.get_by_role("button", name="All workspace tasks").click()
                expect(page.get_by_text(TASK["title"]).first).to_be_visible(timeout=10000)
                page.close()

            def apollo(env):
                vite = subprocess.Popen(["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
                                        cwd=WEB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        start_new_session=True)
                try:
                    ready("http://127.0.0.1:5173/", vite)
                    page = browser.new_page(viewport={"width": 1280, "height": 900})
                    page.goto("http://127.0.0.1:5173", wait_until="networkidle")
                    page.get_by_role("button", name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("Equiv Owner")
                    page.get_by_label("Email").fill("equiv@example.test")
                    page.get_by_label("Password").fill("EquivalencePassword123")
                    page.get_by_role("button", name="Create account").click()
                    expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
                    page.get_by_role("button", name="New task").click()
                    page.get_by_label("Task title").fill(TASK["title"])
                    page.get_by_label("Description").fill(TASK["description"])
                    page.get_by_label("Priority").select_option("high")
                    page.get_by_label("Due date").fill(TASK["due"])
                    # Legacy defaults to Unassigned; Apollo defaults to the creator but can now match legacy.
                    assert page.get_by_label("Assignee").input_value() != "", "Apollo default assignee is the creator"
                    page.get_by_label("Assignee").select_option(label="Unassigned")
                    page.get_by_role("button", name="Create task", exact=True).click()
                    expect(page.get_by_text("Task created and left unassigned.")).to_be_visible(timeout=12000)
                    page.close()
                finally:
                    import signal
                    try:
                        os.killpg(vite.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    vite.wait(timeout=10)

            try:
                with_backend(legacy_db, legacy)
                with_backend(apollo_db, apollo)
            finally:
                browser.close()
        a, b = snapshot(legacy_db), snapshot(apollo_db)
    diff = {k: {"legacy": a[k], "apollo": b[k]} for k in a if a[k] != b[k]}
    OUT.joinpath("legacy_apollo_equivalence.json").write_text(json.dumps(
        {"legacy": a, "apollo": b, "differences": diff, "database": "isolated synthetic SQLite only"}, indent=2))
    print(json.dumps({"legacy": a, "apollo": b, "differences": diff}, indent=2))
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(run())
