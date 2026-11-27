#!/usr/bin/env python3
"""Apollo production-build scale, navigation and backend-restart recovery measurements.

Isolated synthetic SQLite (never real data), real Python backend, `vite preview` of frontend/wind/dist.

Measures and records (it does not certify an SLA - no approved performance budget exists for task volume):
  * seeding of N synthetic tasks through the existing API (contract preserved, no direct SQL)
  * All Tasks / My Work / Board / Insights render time with N tasks, DOM row counts
  * search-filter responsiveness with N tasks (keystroke -> filtered table)
  * navigation between lazily loaded screens (median of repeated clicks)
  * long-task (main-thread block) totals during those interactions
  * frontend behaviour when the backend process is stopped and restarted on the SAME database:
    visible error, shell stays usable, recovery after restart without re-login, data unchanged
Evidence: qa/ci_apollo/scale_performance.json. Functional assertions gate; timings are recorded only.
"""
import json
import os
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

BASE = "http://127.0.0.1:5173"
N = int(os.environ.get("TASKAFDY_SCALE_TASKS", "2000"))


def start_backend(env):
    proc = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ready("http://127.0.0.1:8000/api/health", proc)
    return proc


def run():
    from playwright.sync_api import sync_playwright, expect
    if not (WEB / "dist" / "index.html").exists():
        raise SystemExit("Run `npm run build` in frontend/wind first")
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"tasks_seeded": N, "conditions": {
        "browser": "Chromium headless (Playwright)", "cpu_throttling": "none", "network": "loopback, no throttling",
        "build": "frontend/wind/dist via vite preview", "database": "temporary SQLite, synthetic rows only"}}
    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-scale-") as directory:
        db = Path(directory) / "scale.sqlite3"
        env = {**os.environ, "TASKAFDY_DB": str(db), "PYTHONDONTWRITEBYTECODE": "1"}
        backend = start_backend(env)
        preview = None
        try:
            preview = subprocess.Popen(["npx", "vite", "preview", "--host", "127.0.0.1", "--port", "5173", "--strictPort"],
                                       cwd=WEB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            ready(BASE + "/", preview)
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                try:
                    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                    page = ctx.new_page()
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.goto(BASE, wait_until="networkidle")
                    page.get_by_role("button", name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("Scale Owner")
                    page.get_by_label("Email").fill("scale-owner@example.test")
                    page.get_by_label("Password").fill("ScaleIsolatedPassword123")
                    page.get_by_role("button", name="Create account").click()
                    expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
                    me = page.request.get(BASE + "/api/me").json()
                    wid, h = me["workspaces"][0]["id"], {"X-CSRF-Token": me["csrf"], "Content-Type": "application/json"}

                    t0 = time.time()
                    for i in range(N):
                        r = page.request.post(BASE + f"/api/w/{wid}/tasks", headers=h, data=json.dumps({
                            "title": f"Synthetic task {i:05d}", "assigned_to": me["user"]["id"], "priority": ("low", "medium", "high", "urgent")[i % 4],
                            "status": ("todo", "progress", "done", "backlog")[i % 4]}))
                        assert r.status in (200, 201), r.text()
                    report["seed_seconds"] = round(time.time() - t0, 1)
                    count = len(page.request.get(BASE + f"/api/w/{wid}/tasks").json())
                    assert count == N, (count, N)

                    def reload_to(label, ready_locator):
                        page.goto(BASE, wait_until="networkidle")
                        expect(page.get_by_role("heading", name="Overview", level=1)).to_be_visible(timeout=20000)
                        s = time.perf_counter()
                        page.get_by_role("button", name=label, exact=True).click()
                        expect(ready_locator()).to_be_visible(timeout=60000)
                        return round((time.perf_counter() - s) * 1000)

                    timings = {}
                    timings["all_tasks_first_render_ms"] = reload_to("All Tasks", lambda: page.locator(".wind-table tbody tr").first)
                    rows = page.locator(".wind-table tbody tr").count()
                    timings["all_tasks_dom_rows"] = rows
                    # Search responsiveness
                    box = page.get_by_placeholder("Find task…").first
                    s = time.perf_counter()
                    box.fill("Synthetic task 01234")
                    expect(page.locator(".wind-table tbody tr")).to_have_count(1, timeout=30000)
                    timings["search_filter_to_single_row_ms"] = round((time.perf_counter() - s) * 1000)
                    timings["board_first_render_ms"] = reload_to("Task Board", lambda: page.locator(".wind-board-task").first)
                    timings["board_dom_cards"] = page.locator(".wind-board-task").count()
                    timings["my_work_first_render_ms"] = reload_to("My Work", lambda: page.locator(".wind-table tbody tr").first)
                    timings["my_work_dom_rows"] = page.locator(".wind-table tbody tr").count()
                    assert timings["my_work_dom_rows"] == N, timings["my_work_dom_rows"]
                    timings["insights_first_render_ms"] = reload_to("Insights", lambda: page.locator('[data-surface="insights"]'))
                    report["render_with_n_tasks"] = timings

                    # Navigation between already-loaded screens (median of 5 round trips)
                    page.goto(BASE, wait_until="networkidle")
                    expect(page.get_by_role("heading", name="Overview", level=1)).to_be_visible(timeout=20000)
                    page.evaluate("""() => { window.__long = 0; new PerformanceObserver(l => l.getEntries().forEach(e => window.__long += e.duration))
                        .observe({entryTypes: ['longtask']}); }""")

                    nav = {}
                    for label in ("Calendar", "Team", "Settings", "Insights", "Activity"):
                        samples = []
                        for _ in range(5):
                            s = time.perf_counter()
                            page.get_by_role("button", name=label, exact=True).click()
                            expect(page.get_by_role("heading", name=label, exact=True, level=1)).to_be_visible(timeout=30000)
                            samples.append(round((time.perf_counter() - s) * 1000))
                            page.get_by_role("button", name="Overview", exact=True).click()
                            expect(page.get_by_role("heading", name="Overview", level=1)).to_be_visible(timeout=30000)
                        nav[label] = {"median_ms": int(statistics.median(samples)), "max_ms": max(samples), "first_ms": samples[0]}
                    report["navigation_with_n_tasks"] = nav
                    report["main_thread_long_task_total_ms_during_navigation_loop"] = round(page.evaluate("window.__long"))

                    # ---- backend stop / restart on the same database ----
                    page.get_by_role("button", name="All Tasks", exact=True).click()
                    expect(page.locator(".wind-table tbody tr").first).to_be_visible(timeout=60000)
                    stop(backend)
                    backend = None
                    page.get_by_role("button", name="Activity", exact=True).click()
                    page.wait_for_timeout(1500)
                    shell_ok = page.locator(".wind-sidebar").is_visible()
                    banner = page.locator("[role=alert]").count() + page.locator(".wind-error").count()
                    report["backend_down"] = {"shell_stays_visible": shell_ok, "visible_error_or_alert": banner > 0}
                    assert shell_ok, "shell disappeared when backend stopped"
                    assert banner > 0, "no visible error while backend is down"
                    backend = start_backend(env)
                    page.get_by_role("button", name="All Tasks", exact=True).click()
                    with page.expect_response(lambda r: r.url.endswith(f"/api/w/{wid}/tasks") and r.status == 200, timeout=15000):
                        page.get_by_role("button", name="Refresh", exact=False).click()
                    expect(page.locator("[role=alert]")).to_have_count(0, timeout=15000)
                    expect(page.locator(".wind-table tbody tr")).to_have_count(N, timeout=30000)
                    still = len(page.request.get(BASE + f"/api/w/{wid}/tasks").json())
                    report["backend_restart"] = {"session_survived_without_relogin": True, "tasks_after_restart": still}
                    assert still == N, (still, N)
                    assert not [e for e in errors if "fetch" not in e.lower() and "Failed" not in e], errors[:5]
                    report["uncaught_page_errors"] = len(errors)
                finally:
                    browser.close()
        finally:
            if preview:
                try:
                    os.killpg(preview.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                preview.wait(timeout=10)
            if backend:
                stop(backend)
    OUT.joinpath("scale_performance.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(run())
