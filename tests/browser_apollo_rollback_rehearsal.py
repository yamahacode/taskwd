#!/usr/bin/env python3
"""Frontend-only rollback rehearsal on an isolated synthetic SQLite database.

  1. The production Apollo build (served from frontend/wind/dist) creates a task.
  2. Apollo is stopped (rollback = stop serving dist) and the Python backend is restarted.
  3. The retained legacy UI reads and edits the same database; then Apollo is served again and shows the legacy edit.
  4. The SQLite schema (sqlite_master) is byte-identical before and after, and PRAGMA integrity_check passes.
No migration, schema change or deletion is involved; this is evidence for the rollback gate, not an approval.
"""
import hashlib
import json
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

APOLLO = "http://127.0.0.1:5173"
LEGACY = "http://127.0.0.1:8000"


def schema_hash(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = c.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()
    ok = c.execute("PRAGMA integrity_check").fetchone()[0]
    fk = c.execute("PRAGMA foreign_key_check").fetchall()
    c.close()
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest(), ok, fk


def run():
    from playwright.sync_api import sync_playwright, expect
    if not (WEB / "dist" / "index.html").exists():
        raise SystemExit("Run `npm run build` in frontend/wind first")
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    with tempfile.TemporaryDirectory(prefix="taskafdy-rollback-") as directory:
        db = Path(directory) / "rollback.sqlite3"
        env = {**os.environ, "TASKAFDY_DB": str(db), "PYTHONDONTWRITEBYTECODE": "1"}

        def start_backend():
            proc = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ready(LEGACY + "/api/health", proc)
            return proc

        def start_apollo():
            proc = subprocess.Popen(["npx", "vite", "preview", "--host", "127.0.0.1", "--port", "5173", "--strictPort"],
                                    cwd=WEB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            ready(APOLLO + "/", proc)
            from urllib.request import ProxyHandler, build_opener
            html = build_opener(ProxyHandler({})).open(APOLLO + "/", timeout=5).read().decode()
            assert "/@vite/client" not in html and "/assets/index-" in html, "port 5173 is not serving the production build"
            return proc

        def stop_apollo(proc):
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            proc.wait(timeout=10)

        backend = start_backend()
        apollo = None
        try:
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                try:
                    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                    page = ctx.new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    # 1. Apollo production build writes data
                    apollo = start_apollo()
                    page.goto(APOLLO, wait_until="networkidle")
                    page.get_by_role("button", name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("Rollback Owner")
                    page.get_by_label("Email").fill("rollback@example.test")
                    page.get_by_label("Password").fill("RollbackPassword123")
                    page.get_by_role("button", name="Create account").click()
                    expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
                    page.get_by_role("button", name="New task").click()
                    page.get_by_label("Task title").fill("Created by Apollo")
                    page.get_by_role("button", name="Create task", exact=True).click()
                    expect(page.get_by_text("Task created and assigned to you.")).to_be_visible(timeout=12000)
                    before_schema = schema_hash(db)
                    # 2. rollback: stop serving Apollo, restart backend
                    stop_apollo(apollo)
                    apollo = None
                    stop(backend)
                    backend = start_backend()
                    # 3. legacy reads and edits the same data
                    page.goto(LEGACY + "/", wait_until="networkidle")
                    page.wait_for_selector('[data-nav="tasks"]')
                    page.locator('[data-nav="tasks"]').first.click()
                    expect(page.get_by_text("Created by Apollo").first).to_be_visible(timeout=10000)
                    page.locator('[data-action="edit-task"]').filter(has_text="Created by Apollo").first.click()
                    page.locator('input[name="title"]').fill("Edited by legacy after rollback")
                    page.locator('#modal-form button[type="submit"]').click()
                    page.wait_for_function("()=>S.data.tasks.some(t=>t.title==='Edited by legacy after rollback')")
                    report["legacy_reads_and_edits_apollo_data"] = True
                    # 4. roll forward again: Apollo sees the legacy edit
                    apollo = start_apollo()
                    page.goto(APOLLO, wait_until="networkidle")
                    page.get_by_role("button", name="All Tasks", exact=True).click()
                    expect(page.get_by_text("Edited by legacy after rollback").first).to_be_visible(timeout=10000)
                    report["apollo_sees_legacy_edit_after_roll_forward"] = True
                    assert not errors, errors[:3]
                finally:
                    browser.close()
        finally:
            if apollo:
                stop_apollo(apollo)
            stop(backend)
        after_schema = schema_hash(db)
    report["schema_sha256_unchanged"] = before_schema[0] == after_schema[0]
    report["integrity_check"] = after_schema[1]
    report["foreign_key_violations"] = len(after_schema[2])
    assert report["schema_sha256_unchanged"] and after_schema[1] == "ok" and not after_schema[2], report
    report["database"] = "isolated synthetic SQLite only"
    OUT.joinpath("rollback_rehearsal.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(run())
