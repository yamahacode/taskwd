#!/usr/bin/env python3
"""P0 browser acceptance: workflow rule -> persistent user alert -> acknowledge."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop


def run():
    from playwright.sync_api import sync_playwright, expect
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="taskafdy-alert-p0-") as td:
        env={**os.environ, "TASKAFDY_DB":str(Path(td)/"alerts.sqlite3"),
             "PYTHONDONTWRITEBYTECODE":"1"}
        backend=subprocess.Popen([sys.executable,"server.py","--port","8000"],
            cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        vite=None
        try:
            ready("http://127.0.0.1:8000/api/health",backend)
            vite=subprocess.Popen(["npm","run","dev","--","--host","127.0.0.1","--port","5173"],
                cwd=WEB,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            ready("http://127.0.0.1:5173/",vite)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
                try:
                    page=browser.new_page(viewport={"width":1280,"height":900})
                    errors=[]
                    page.on("pageerror",lambda err:errors.append(str(err)))
                    base="http://127.0.0.1:5173"
                    page.goto(base,wait_until="networkidle")
                    page.get_by_role("button",name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("Alert Operator")
                    page.get_by_label("Email").fill("alert-operator@example.test")
                    page.get_by_label("Password").fill("SyntheticAlertPassword123")
                    page.get_by_role("button",name="Create account").click()
                    expect(page.get_by_role("heading",name="Overview",level=1)).to_be_visible(timeout=15000)
                    # Author the alert action in the actual Workflow Studio, not via an API shortcut.
                    page.get_by_role("button",name="Administration",exact=True).click()
                    page.get_by_role("tab",name="Workflow configuration").click()
                    expect(page.get_by_role("heading",name="Workflow Builder")).to_be_visible(timeout=15000)
                    page.get_by_role("button",name="New workflow").click()
                    expect(page.get_by_label("Workflow name")).to_be_visible(timeout=15000)
                    page.get_by_label("Workflow name").fill("P0 alert verification")
                    page.get_by_label("New workflow action type").select_option("create_alert")
                    page.get_by_role("button",name="Add action").click()
                    config=page.locator('[data-surface="workflow-alert-config"]')
                    expect(config).to_be_visible()
                    config.get_by_label("Alert severity").select_option("critical")
                    config.get_by_label("Alert title").fill("Test alert")
                    config.get_by_label("Alert message").fill("Review this new task")
                    config.get_by_label("Alert recipient",exact=True).select_option("actor")
                    page.get_by_label("Enabled after publishing").check()
                    page.get_by_role("button",name="Review impact").click()
                    expect(page.locator(".wind-note").filter(has_text="Activation checks passed.").first).to_be_visible(timeout=15000)
                    page.once("dialog",lambda dialog:dialog.accept())
                    page.get_by_role("button",name="Publish",exact=True).click()
                    expect(page.get_by_text("Workflow version published.",exact=True).first).to_be_visible(timeout=15000)
                    page.get_by_role("button",name="Overview",exact=True).click()
                    expect(page.get_by_role("heading",name="Overview",level=1)).to_be_visible()
                    page.get_by_role("button",name="New task").first.click()
                    page.get_by_label("Title").fill("Alert source task")
                    page.get_by_role("dialog").get_by_role("button",name="Create task").click()
                    expect(page.get_by_role("button",name="Alerts (1)")).to_be_visible(timeout=15000)
                    page.get_by_role("button",name="Alerts (1)").click()
                    panel=page.locator('[data-surface="alert-center"]')
                    expect(panel).to_be_visible()
                    expect(panel.get_by_text("CRITICAL: Test alert")).to_be_visible()
                    expect(panel.get_by_text("Review this new task")).to_be_visible()
                    panel.get_by_role("button",name="Acknowledge").click()
                    expect(page.get_by_role("button",name="Alerts (0)")).to_be_visible(timeout=10000)
                    page.reload(wait_until="networkidle")
                    expect(page.get_by_role("button",name="Alerts (0)")).to_be_visible(timeout=15000)
                    page.get_by_role("button",name="Alerts (0)").click()
                    panel=page.locator('[data-surface="alert-center"]')
                    expect(panel.locator("small").filter(has_text="Acknowledged").first).to_be_visible()
                    panel.get_by_role("button",name="Resolve").click()
                    expect(panel.locator("small").filter(has_text="Resolved").first).to_be_visible(timeout=10000)
                    page.set_viewport_size({"width":320,"height":720})
                    expect(panel).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile alert center overflow"
                    assert not errors,errors
                    OUT.joinpath("workflow_alert_p0.json").write_text(json.dumps({
                        "result":"PASS","source":"isolated synthetic SQLite",
                        "workflow_action":"create_alert","persistent_acknowledgement":True,
                        "resolved":True,"page_errors":errors},indent=2))
                finally:
                    browser.close()
        finally:
            if vite:stop(vite)
            stop(backend)
    return 0


if __name__=="__main__":
    sys.exit(run())
