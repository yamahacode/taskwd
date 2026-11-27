#!/usr/bin/env python3
"""Production-build verification: serves frontend/wind/dist (not the dev server) with a real backend.

Checks, on isolated synthetic SQLite:
  * the initial page does not download the Apollo canvas chunk; opening Process Studio does (route-level splitting)
  * canvas CSS arriving late does not change the shell styling (cascade-order regression guard)
  * the canvas actually renders (React Flow present) and there are no page/console errors
  * records synthetic load metrics (transfer bytes, DOMContentLoaded, load, with and without throttling)
Metrics are a synthetic baseline, not production performance certification.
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


def run():
    from playwright.sync_api import sync_playwright, expect
    if not (WEB / "dist" / "index.html").exists():
        raise SystemExit("Run `npm run build` in frontend/wind first")
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-prod-") as directory:
        env = {**os.environ, "TASKAFDY_DB": str(Path(directory) / "prod.sqlite3"), "PYTHONDONTWRITEBYTECODE": "1"}
        backend = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        preview = None
        try:
            ready("http://127.0.0.1:8000/api/health", backend)
            preview = subprocess.Popen(["npx", "vite", "preview", "--host", "127.0.0.1", "--port", "5173", "--strictPort"],
                                       cwd=WEB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       start_new_session=True)
            ready(BASE + "/", preview)
            from urllib.request import ProxyHandler, build_opener
            html = build_opener(ProxyHandler({})).open(BASE + "/", timeout=5).read().decode()
            assert "/@vite/client" not in html and "/assets/index-" in html, "port 5173 is not serving the production build"
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                try:
                    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                    page = ctx.new_page()
                    errors, requested = [], []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "401" not in m.text else None)
                    page.on("request", lambda r: requested.append(r.url))

                    # --- cold load, unauthenticated shell, with throttled network/CPU for a synthetic baseline ---
                    cdp = ctx.new_cdp_session(page)
                    cdp.send("Network.enable")
                    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150,
                             "downloadThroughput": 1.6 * 1024 * 1024 / 8, "uploadThroughput": 750 * 1024 / 8})
                    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
                    page.goto(BASE, wait_until="load", timeout=120000)
                    nav = page.evaluate("""() => { const n = performance.getEntriesByType('navigation')[0];
                        return {dom_content_loaded_ms: Math.round(n.domContentLoadedEventEnd), load_ms: Math.round(n.loadEventEnd),
                                transfer_bytes: performance.getEntriesByType('resource').reduce((s, r) => s + (r.transferSize || 0), 0)}; }""")
                    report["throttled_cold_load_slow_4g_4x_cpu"] = nav
                    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
                    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
                    assert not any("StageNode" in u for u in requested), "canvas chunk loaded on initial page"
                    report["canvas_chunk_on_initial_load"] = False

                    page.get_by_role("button", name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("Prod Owner")
                    page.get_by_label("Email").fill("prod-owner@example.test")
                    page.get_by_label("Password").fill("ProdIsolatedPassword123")
                    page.get_by_role("button", name="Create account").click()
                    expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
                    assert not any("StageNode" in u for u in requested), "canvas chunk loaded for Overview"
                    style_probe = """() => { const s = getComputedStyle(document.querySelector('.wind-sidebar'));
                        const m = getComputedStyle(document.querySelector('.wind-main'));
                        const b = getComputedStyle(document.querySelector('.wind-nav-item'));
                        return [s.backgroundColor, s.width, m.paddingTop, m.paddingLeft, b.fontSize, b.minHeight, b.borderRadius,
                                getComputedStyle(document.body).fontFamily]; }"""
                    before = page.evaluate(style_probe)

                    # --- a chunk that fails to download shows a retryable error, never a blank shell ---
                    page.route("**/assets/Insights-*.js", lambda route: route.abort())
                    page.get_by_role("button", name="Insights", exact=True).click()
                    expect(page.locator('[data-surface="view-load-error"]')).to_be_visible(timeout=8000)
                    assert page.locator(".wind-sidebar").is_visible(), "shell must stay usable"
                    page.unroute("**/assets/Insights-*.js")
                    force_reload = os.environ.get("TASKAFDY_TEST_FORCE_RELOAD") == "1"   # exercise the fallback path deterministically
                    if not force_reload:
                        page.get_by_role("button", name="Try again").click()
                    try:
                        if force_reload:
                            raise AssertionError("forced")
                        expect(page.locator('[data-surface="insights"]')).to_be_visible(timeout=8000)
                        report["chunk_failure_recovery"] = "in-place retry"
                    except AssertionError:
                        # Some engines cache a failed module fetch until reload; the documented fallback is Reload page.
                        expect(page.locator('[data-surface="view-load-error"]')).to_be_visible()
                        page.get_by_role("button", name="Reload page").click()
                        page.wait_for_load_state("networkidle")
                        page.get_by_role("button", name="Insights", exact=True).click()
                        expect(page.locator('[data-surface="insights"]')).to_be_visible(timeout=15000)
                        report["chunk_failure_recovery"] = "reload page"
                    report["chunk_failure_shows_retry_and_recovers"] = True
                    errors[:] = [e for e in errors if "Insights" not in e and "Failed to load resource" not in e
                                 and "dynamically imported module" not in e and "ERR_FAILED" not in e]

                    # --- opening a lazy non-canvas view fetches only its own small chunk ---
                    count = len(requested)
                    page.get_by_role("button", name="Calendar", exact=True).click()
                    expect(page.get_by_role("heading", name="Calendar").first).to_be_visible(timeout=8000)
                    new_js = [u for u in requested[count:] if u.endswith(".js")]
                    assert not any("StageNode" in u for u in new_js), new_js

                    # --- opening a canvas builder downloads the canvas chunk and renders it ---
                    me = page.request.get(BASE + "/api/me").json()
                    wf = page.request.post(BASE + f"/api/w/{me['workspaces'][0]['id']}/workflows",
                        headers={"X-CSRF-Token": me["csrf"], "Content-Type": "application/json"},
                        data=json.dumps({"name": "Prod canvas workflow", "description": "", "trigger": "task_created",
                                         "conditions": [], "actions": [{"type": "set_priority", "value": "high"}], "enabled": False}))
                    assert wf.ok, wf.text()
                    page.get_by_role("button", name="Administration", exact=True).click()
                    expect(page.get_by_role("tab", name="Process Studio")).to_be_visible(timeout=8000)
                    page.get_by_role("button", name="New process", exact=True).click()
                    expect(page.locator('[data-surface="admin-process-studio"] .react-flow__node').first).to_be_visible(timeout=20000)
                    assert any("StageNode" in u for u in requested), "canvas chunk never requested"
                    report["canvas_chunk_loaded_on_demand"] = True
                    page.get_by_role("tab", name="Workflow configuration").click()
                    page.get_by_role("button", name="Prod canvas workflow", exact=False).click()
                    expect(page.locator('[data-surface="admin-workflow-canvas"] .react-flow__node').first).to_be_visible(timeout=20000)
                    after = page.evaluate(style_probe)
                    assert before == after, ("late canvas CSS changed shell styling", before, after)
                    report["shell_style_unchanged_after_canvas_css"] = True
                    page.screenshot(path=str(OUT / "prod_build_workflow_canvas.png"))

                    # --- unthrottled warm numbers for the record ---
                    page2 = ctx.new_page()
                    page2.goto(BASE, wait_until="load")
                    report["warm_cached_load"] = page2.evaluate("""() => { const n = performance.getEntriesByType('navigation')[0];
                        return {dom_content_loaded_ms: Math.round(n.domContentLoadedEventEnd), load_ms: Math.round(n.loadEventEnd)}; }""")
                    assert not errors, errors[:5]
                    report["console_and_page_errors"] = 0
                finally:
                    browser.close()
        finally:
            if preview:
                try:
                    os.killpg(preview.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                preview.wait(timeout=10)
            stop(backend)
    budget = json.loads((WEB / "dist" / "bundle-budget.json").read_text())
    report["bundle_budget_summary_gzip_bytes"] = budget["summary"]
    report["note"] = "synthetic baseline on isolated test data; not production performance certification"
    OUT.joinpath("production_build.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(run())
