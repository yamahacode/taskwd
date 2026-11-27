#!/usr/bin/env python3
"""Historical-fixture compatibility through the unchanged backend and the Apollo UI.

SCOPE LIMIT: the only historical databases in this repository are tiny synthetic fixtures
(tests/fixtures/legacy_v43.sqlite3, legacy_v49_sample.sqlite3). This check proves the *migration path and
Apollo readability* for those fixtures. It is NOT acceptance of any real business dataset; that stays an
open blocker until an authorized backup is supplied (see docs/M5_FORMAL_ACCEPTANCE_REPORT.md section E).

For each fixture: SHA-256 of the source file before/after (must be identical), a private temporary copy is
started under the real backend (which runs its additive migrations), a session is minted in the COPY only,
records are read through the existing HTTP API and compared with the source rows, and the Apollo UI is
opened against the same copy in Chromium to confirm the legacy task is listed without page errors.
Evidence: qa/ci_apollo/historical_fixture_compat.json
"""
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

FIXTURES = ["legacy_v43.sqlite3", "legacy_v49_sample.sqlite3"]
BASE = "http://127.0.0.1:5173"
API = "http://127.0.0.1:8000"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_counts(path):
    with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as c:
        names = {r[0] for r in c.execute("select name from sqlite_master where type='table'")}
        out = {}
        for t in ("tasks", "forms", "data_collections", "data_records", "workflows", "form_submissions", "projects", "clients", "invoices", "events", "members"):
            out[t] = c.execute(f'select count(*) from "{t}"').fetchone()[0] if t in names else None
        title = c.execute("select title from tasks limit 1").fetchone()
        out["first_task_title"] = title[0] if title else None
        out["user_id"] = c.execute("select id from users order by id limit 1").fetchone()[0]
        return out


def run():
    from playwright.sync_api import sync_playwright, expect
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"scope": "synthetic repository fixtures only; real historical data NOT available", "fixtures": {}}
    failures = []
    for name in FIXTURES:
        src = ROOT / "tests" / "fixtures" / name
        before = sha(src)
        counts = source_counts(src)
        entry = {"source_sha256": before, "source_counts": counts}
        with tempfile.TemporaryDirectory(prefix="taskafdy-hist-") as directory:
            work = Path(directory) / "copy.sqlite3"
            shutil.copy2(src, work)
            env = {**os.environ, "TASKAFDY_DB": str(work), "PYTHONDONTWRITEBYTECODE": "1"}
            backend = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            vite = None
            try:
                ready(API + "/api/health", backend)
                token, csrf = secrets.token_urlsafe(36), secrets.token_urlsafe(24)
                with closing(sqlite3.connect(work)) as c:   # the COPY only
                    c.execute("INSERT INTO sessions(token_hash,csrf,user_id,expires) VALUES(?,?,?,?)",
                              (hashlib.sha256(token.encode()).hexdigest(), csrf, counts["user_id"], int(time.time()) + 3600))
                    c.commit()
                vite = subprocess.Popen(["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"], cwd=WEB, env=env,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                ready(BASE + "/", vite)
                with sync_playwright() as play:
                    browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                    try:
                        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                        ctx.add_cookies([{"name": "taskafdy_session", "value": token, "url": BASE}])
                        page = ctx.new_page()
                        errors = []
                        page.on("pageerror", lambda e: errors.append(str(e)))
                        me = page.request.get(BASE + "/api/me").json()
                        wid = me["workspaces"][0]["id"]

                        def get(path):
                            r = page.request.get(BASE + path)
                            return r.status, (r.json() if r.ok else None)

                        api = {}
                        for label, path in (("tasks", f"/api/w/{wid}/tasks"), ("work_items", f"/api/w/{wid}/work-items"),
                                            ("forms", f"/api/w/{wid}/forms"), ("data_collections", f"/api/w/{wid}/data-setup"),
                                            ("workflows", f"/api/w/{wid}/workflows"), ("activity", f"/api/w/{wid}/activity"),
                                            ("audit_integrity", f"/api/w/{wid}/audit-integrity"), ("members", f"/api/w/{wid}/members")):
                            st, body = get(path)
                            if label == "data_collections" and isinstance(body, dict):
                                body = body.get("collections", [])
                            api[label] = {"status": st, "count": len(body) if isinstance(body, list) else None,
                                          "ok_flag": body.get("ok") if isinstance(body, dict) else None}
                        entry["api_after_migration"] = api
                        for label, key in (("tasks", "tasks"), ("forms", "forms"), ("data_collections", "data_collections")):
                            if counts[key] is not None and api[label]["count"] != counts[key]:
                                failures.append((name, f"{label} count differs after migration", api[label]["count"], counts[key]))
                        for label, v in api.items():
                            if v["status"] != 200:
                                failures.append((name, f"GET {label} returned {v['status']}"))
                        if api["audit_integrity"]["ok_flag"] is not True:
                            failures.append((name, "audit-integrity not ok", api["audit_integrity"]))
                        if counts["data_records"]:
                            st, cols = get(f"/api/w/{wid}/data-setup")
                            cid = cols["collections"][0]["id"]
                            st, recs = get(f"/api/w/{wid}/data-setup/{cid}/records")
                            entry["data_records_read"] = {"status": st, "count": len(recs) if isinstance(recs, list) else None}
                            if st != 200 or len(recs) != counts["data_records"]:
                                failures.append((name, "data records not readable", entry["data_records_read"]))
                        # Apollo UI renders the historical task
                        page.goto(BASE, wait_until="networkidle")
                        expect(page.get_by_role("heading", name="Overview", level=1)).to_be_visible(timeout=20000)
                        page.get_by_role("button", name="All Tasks", exact=True).click()
                        if counts["first_task_title"]:
                            expect(page.locator(".wind-table tbody tr").filter(has_text=counts["first_task_title"])).to_have_count(1, timeout=15000)
                        entry["apollo_ui_lists_historical_task"] = counts["first_task_title"]
                        if errors:
                            failures.append((name, "uncaught page errors", errors[:3]))
                    finally:
                        browser.close()
            finally:
                if vite:
                    stop(vite)
                stop(backend)
        after = sha(src)
        entry["source_sha256_after"] = after
        entry["source_unchanged"] = before == after
        if before != after:
            failures.append((name, "source fixture was mutated"))
        report["fixtures"][name] = entry
    report["failures"] = failures
    report["real_historical_dataset_available"] = False
    OUT.joinpath("historical_fixture_compat.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps(report, indent=2, default=str))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run())
