#!/usr/bin/env python3
"""P1 board acceptance: real drag/drop, persistence, touch/keyboard fallback."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop


def run():
    from playwright.sync_api import sync_playwright, expect
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="taskafdy-board-p1-") as td:
        env={**os.environ,"TASKAFDY_DB":str(Path(td)/"board.sqlite3"),"PYTHONDONTWRITEBYTECODE":"1"}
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
                    page.on("pageerror",lambda error:errors.append(str(error)))
                    root="http://127.0.0.1:5173"
                    page.goto(root,wait_until="networkidle")
                    page.get_by_role("button",name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("P1 Board Tester")
                    page.get_by_label("Email").fill("board-p1@example.test")
                    page.get_by_label("Password").fill("SyntheticPassword123")
                    page.get_by_role("button",name="Create account").click()
                    expect(page.get_by_role("heading",name="Overview",level=1)).to_be_visible(timeout=15000)
                    me=page.request.get(root+"/api/me").json()
                    wid=me["workspaces"][0]["id"]
                    headers={"Content-Type":"application/json","X-CSRF-Token":me["csrf"]}
                    created=page.request.post(root+f"/api/w/{wid}/tasks",headers=headers,
                        data=json.dumps({"title":"P1 drag test","priority":"medium","status":"todo",
                            "assigned_to":me["user"]["id"]}))
                    assert created.status==201,(created.status,created.text())
                    task_id=created.json()["id"]
                    # The API fixture was written outside React; reload its workspace data.
                    page.reload(wait_until="networkidle")
                    expect(page.get_by_role("heading",name="Overview",level=1)).to_be_visible(timeout=15000)
                    page.get_by_role("button",name="Task Board",exact=True).click()
                    board=page.locator('[data-surface="operator-task-board"]')
                    expect(board).to_be_visible(timeout=15000)
                    source=board.locator('.wind-board-task[draggable="true"]').filter(has_text="P1 drag test")
                    target=board.locator('[aria-label="In progress tasks"]')
                    expect(source).to_be_visible()
                    source.drag_to(target)
                    expect(target.get_by_text("P1 drag test")).to_be_visible(timeout=15000)
                    detail=page.request.get(root+f"/api/tasks/{task_id}").json()
                    assert detail["status"]=="progress",detail
                    page.set_viewport_size({"width":320,"height":720})
                    expect(board).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Board causes mobile overflow"
                    board.get_by_label("Move P1 drag test").select_option("done")
                    expect(board.locator('[aria-label="Done tasks"]').get_by_text("P1 drag test")).to_be_visible(timeout=15000)
                    assert page.request.get(root+f"/api/tasks/{task_id}").json()["status"]=="done"
                    assert not errors,errors
                    OUT.joinpath("task_board_p1.json").write_text(json.dumps({
                        "result":"PASS","drag_drop":True,"mobile_select_fallback":True,
                        "persisted":True,"fixture":"synthetic SQLite"},indent=2))
                finally:browser.close()
        finally:
            if vite:stop(vite)
            stop(backend)
    return 0


if __name__=="__main__":
    sys.exit(run())
