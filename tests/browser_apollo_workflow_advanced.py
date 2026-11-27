#!/usr/bin/env python3
"""Independent M5 Apollo Chromium acceptance against a disposable backend and real Vite frontend."""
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
    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-m5-") as directory:
        env = {**os.environ, "TASKAFDY_DB": str(Path(directory) / "workflow-advanced.sqlite3"),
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
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                try:
                    page = browser.new_page(viewport={"width": 1280, "height": 900})
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    origin = "http://127.0.0.1:5173"
                    page.goto(origin, wait_until="networkidle")
                    page.get_by_role("button", name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("M5 Workflow Acceptance")
                    page.get_by_label("Email").fill("apollo-m5@example.test")
                    page.get_by_label("Password").fill("SyntheticM5TestPassword123")
                    page.get_by_role("button", name="Create account").click()
                    expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
                    session = page.request.get(origin + "/api/me").json()
                    workspace_id = session["workspaces"][0]["id"]
                    headers = {"X-CSRF-Token": session["csrf"]}
                    workflows_url = f"{origin}/api/w/{workspace_id}/workflows"
                    child = page.request.post(workflows_url, headers=headers, data={
                        "name": "M5 child workflow", "description": "Created by isolated browser test",
                        "trigger": "task_created", "conditions": [],
                        "actions": [{"type": "create_task", "title": "Follow up", "priority": "medium"}],
                        "custom_controls": [{"key": "site", "label": "Site", "type": "text", "default": ""}],
                        "enabled": False, "child_only": True
                    })
                    assert child.ok, child.text()
                    child_id = child.json()["id"]
                    parent = page.request.post(workflows_url, headers=headers, data={
                        "name": "M5 parent workflow", "description": "Created by isolated browser test",
                        "trigger": "task_created", "conditions": [],
                        "actions": [{"type": "set_priority", "value": "high"}], "enabled": False
                    })
                    assert parent.ok, parent.text()
                    parent_id = parent.json()["id"]

                    page.get_by_role("button", name="Administration").click()
                    page.get_by_role("tab", name="Workflow configuration").click()
                    page.get_by_role("button", name="M5 parent workflow", exact=False).click()
                    expect(page.locator('[data-surface="workflow-custom-controls"]')).to_be_visible()
                    page.get_by_role("button", name="Add custom control").click()
                    page.get_by_label("Control key", exact=True).fill("review_count")
                    page.get_by_label("Control label", exact=True).fill("Review count")
                    page.get_by_label("Control type", exact=True).select_option("number")
                    page.get_by_label("Control default", exact=True).fill("0")
                    page.get_by_role("button", name="Save custom control").click()
                    expect(page.get_by_text("Review count", exact=True)).to_be_visible()
                    page.get_by_label("New workflow action type").select_option("run_workflow")
                    page.get_by_role("button", name="Add action").click()
                    expect(page.locator('[data-surface="workflow-child-mapping"]')).to_be_visible()
                    page.get_by_label("Child workflow", exact=True).select_option(str(child_id))
                    page.get_by_label("Map site from").select_option("title")
                    page.get_by_label("Child failure policy").select_option("continue")
                    page.get_by_label("Output destination").fill("follow_up_id")
                    page.get_by_label("Output source").select_option("created_task_id")
                    page.get_by_role("button", name="Add output mapping").click()
                    expect(page.get_by_text("follow_up_id", exact=True)).to_be_visible()
                    page.get_by_label("Workflow name").fill("M5 mapped parent")
                    page.get_by_role("button", name="Review impact").click()
                    expect(page.get_by_text("Workflow activation checks passed.")).to_be_visible(timeout=12000)
                    page.once("dialog", lambda dialog: dialog.accept())
                    page.get_by_role("button", name="Publish", exact=True).click()
                    expect(page.get_by_text("Workflow version published.")).to_be_visible(timeout=12000)
                    updated_response = page.request.get(f"{origin}/api/workflows/{parent_id}")
                    assert updated_response.ok, updated_response.text()
                    definition = updated_response.json()
                    assert definition["name"] == "M5 mapped parent"
                    assert definition["custom_controls"] == [
                        {"key": "review_count", "label": "Review count",
                         "type": "number", "default": "0"}]
                    linked = definition["actions"][1]
                    assert linked["type"] == "run_workflow"
                    assert linked["workflow_id"] == child_id
                    assert linked["input_mapping"] == {"site": "title"}
                    assert linked["output_mapping"] == {"follow_up_id": "created_task_id"}
                    assert linked["on_failure"] == "continue"
                    page.screenshot(path=str(OUT / "apollo_m5_child_workflows.png"), full_page=True)
                    assert not errors, errors
                    result = {"status": "PASS", "child_workflow_mapping": "PASS",
                              "custom_controls": "PASS", "advanced_publish": "PASS",
                              "database": "isolated synthetic SQLite only"}
                    (OUT / "result_m5.json").write_text(
                        json.dumps(result, indent=2), encoding="utf-8")
                    print(json.dumps(result, indent=2), flush=True)
                finally:
                    browser.close()
        finally:
            if vite is not None:
                stop(vite)
            stop(backend)


if __name__ == "__main__":
    run()
