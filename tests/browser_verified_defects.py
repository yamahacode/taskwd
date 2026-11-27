"""Browser regressions for process history, accessible bound fields and modal focus.

Runs only on a disposable synthetic SQLite database; never touches operational data.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from playwright.sync_api import sync_playwright
from browser_v54_acceptance import ROOT, test_page, signup, launch_chromium


def request(page, path, method="GET", body=None):
    return page.evaluate(
        """async ({path,method,body}) => api(path,{method,...(body===null?{}:{body:JSON.stringify(body)})})""",
        {"path": path, "method": method, "body": body},
    )


def run():
    with tempfile.TemporaryDirectory(prefix="taskafdy_verified_ui_") as temp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        proc = subprocess.Popen(
            [sys.executable, "server.py", "--port", str(port)], cwd=ROOT,
            env={**os.environ, "TASKAFDY_DB": str(Path(temp) / "verified.sqlite3")},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            opener = build_opener(ProxyHandler({}))
            for _ in range(80):
                if proc.poll() is not None:
                    raise RuntimeError("Test server exited")
                try:
                    with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except Exception:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Test server not ready")

            with sync_playwright() as pw:
                browser = launch_chromium(pw)
                try:
                    page, context, errors = test_page(browser, port)
                    for script in ("process_ui.js", "process_builder_ui.js"):
                        page.add_script_tag(content=(ROOT / "static" / script).read_text())
                    signup(page, "VerifiedUI")
                    root = "/api/w/" + str(page.evaluate("S.wid"))
                    form = request(page, root + "/forms", "POST", {
                        "name": "Acceptance form", "status": "published",
                        "fields": [
                            {"id": "severity", "label": "Severity", "type": "select",
                             "options": ["low", "high"], "required": True},
                            {"id": "choice", "label": "Choose action", "type": "radio",
                             "options": ["repair", "replace"], "required": True},
                        ],
                    })
                    created = request(page, root + "/process-definitions", "POST", {
                        "name": "Regression process", "steps": [
                            {"key": "request", "title": "Request", "type": "form",
                             "form_id": form["id"], "form_version": 1},
                            {"key": "execute", "title": "Execute", "type": "task"},
                        ],
                    })
                    request(page, root + "/process-definitions/" + str(created["id"]) + "/publish",
                            "POST", {"expected_revision": created["draft_revision"]})
                    run = request(page, root + "/process-instances", "POST", {
                        "definition_id": created["id"],
                    })
                    page.evaluate("async () => { await refresh(); S.view='processes'; render(); }")
                    trigger = page.locator('[data-action="process-view"]').first
                    trigger.focus()
                    trigger.click()
                    assert page.locator(".modal-overlay").count() == 1
                    assert page.evaluate("document.activeElement.closest('.modal') !== null")

                    # Tab must wrap inside the active dialog.
                    page.locator('.modal button[data-action="close-modal"]').first.focus()
                    page.keyboard.press("Shift+Tab")
                    assert page.evaluate("document.activeElement.closest('.modal') !== null")
                    assert page.locator('.modal button[data-action="process-advance"]').count() == 1

                    # Simulate a rejected backend command; the History dialog must remain.
                    page.evaluate("""() => {
                        const original=api;
                        api=async (path,...args) => {
                            if(String(path).endsWith('/advance'))throw Error('Rejected test command');
                            return original(path,...args);
                        };
                    }""")
                    page.locator('.modal [data-action="process-advance"]').click()
                    page.wait_for_timeout(300)
                    assert page.locator(".modal-overlay").count() == 1, "Rejected command closed History"
                    assert page.locator(".modal").get_by_text("Execution history").count() == 1

                    # Linked published-form labels and radio group must be programmatic.
                    page.locator('.modal [data-action="process-fill-form"]').click()
                    page.locator("#m3-bound-form").wait_for()
                    assert page.locator('[data-fb-answer="severity"]').evaluate(
                        "(element) => element.labels.length > 0")
                    assert page.locator('#m3-bound-form [role="group"][aria-labelledby]').count() == 1

                    page.locator('.modal [data-action="close-modal"]').first.click()
                    assert page.locator(".modal-overlay").count() == 0
                    assert page.evaluate("document.activeElement?.dataset.action==='process-view'")
                    assert not errors, errors
                finally:
                    browser.close()
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=8)
            if proc.stderr:
                proc.stderr.close()


if __name__ == "__main__":
    run()
