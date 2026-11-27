#!/usr/bin/env python3
"""Native localhost browser acceptance on a NEW throwaway database, never production.

Requires: pip install playwright; python -m playwright install chromium
Run: python tests/browser_native_acceptance_v481.py
Unlike browser_smoke_v481.py this uses browser navigation/cookies/real fetch,
so run it on the computer where TaskAFDY will be installed.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler

ROOT=Path(__file__).resolve().parents[1]

def main():
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory(prefix="taskafdy-browser-qa-") as temporary:
        with socket.socket() as socket_handle:
            socket_handle.bind(("127.0.0.1",0))
            port=socket_handle.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        env=os.environ.copy()
        env["TASKAFDY_DB"]=str(Path(temporary)/"browser-acceptance.sqlite3")
        env["TASKAFDY_INTEGRATION_ALLOWED_HOSTS"]=""
        process=subprocess.Popen([sys.executable,"server.py","--port",str(port)],
                                  cwd=ROOT,env=env,stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
        try:
            opener=build_opener(ProxyHandler({}))
            for _ in range(70):
                try:
                    with opener.open(origin+"/api/health",timeout=1) as response:
                        if response.status==200:break
                except Exception:
                    time.sleep(.2)
            else:raise RuntimeError("Local TaskAFDY test server failed to start")
            with sync_playwright() as playwright:
                system_chromium=Path("/usr/bin/chromium")
                args=["--no-sandbox","--disable-dev-shm-usage"] if system_chromium.exists() else []
                launch_opts={"headless":True,"args":args}
                if system_chromium.exists():
                    launch_opts["executable_path"]=str(system_chromium)
                browser=playwright.chromium.launch(**launch_opts)
                context=browser.new_context(viewport={"width":1280,"height":840},
                                            service_workers="block")
                page=context.new_page()
                page_errors=[]
                page.on("pageerror",lambda error: page_errors.append(str(error)))
                page.on("dialog",lambda dialog: dialog.accept())
                page.goto(origin+"/",wait_until="domcontentloaded",timeout=20000)
                page.get_by_text("Create an account").click()
                page.locator("#auth-name").fill("Native Browser QA")
                page.locator("#auth-email").fill("native-browser-qa@example.org")
                page.locator("#auth-password").fill("isolated-test-password-234")
                page.locator('#auth-form button[type=submit]').click()
                page.locator('[data-nav="tasks"]').first.wait_for(timeout=20000)
                page.evaluate("""async () => {
                   const response=await fetch('/api/w/'+S.wid+'/tasks',{
                     method:'POST',headers:{'Content-Type':'application/json',
                         'X-CSRF-Token':S.csrf},
                     body:JSON.stringify({title:'Native test task',priority:'medium'})});
                   if (!response.ok)throw Error('Failed to create task '+response.status);
                   await refresh();
                }""")
                page.locator('[data-nav="workboard"]').first.click()
                card=page.locator('.board-card[data-task]',has_text="Native test task").first
                card.wait_for(timeout=15000)
                card.drag_to(page.locator('.board-column[data-drop="progress"]'))
                page.locator('.board-column[data-drop="progress"] .board-card',
                             has_text="Native test task").first.wait_for(timeout=10000)
                page.locator('[data-nav="formbuilder"]').first.click()
                page.locator('[data-fb-palette="text"]').first.drag_to(
                    page.locator('[data-fb-drop="fields"]').first)
                page.locator('.fb-field-shell').first.wait_for(timeout=10000)
                # Data Setup is accessed through Admin, not the top-level sidebar.
                page.locator('.sidebar [data-nav="admin"]').click()
                page.locator('[data-nav="datasetup"]').first.click()
                page.locator('[data-action="ds-ops-check"]').first.click()
                page.get_by_text("Local operational readiness").first.wait_for(timeout=10000)
                page.locator('[data-nav="workflows"]').first.click()
                # Real HTTP/cookies/CSRF. These records exist only in the
                # throwaway staging database created by this script.
                page.evaluate("""async () => {
                   const root='/api/w/'+S.wid;
                   const headers={'Content-Type':'application/json','X-CSRF-Token':S.csrf};
                   const f=await fetch(root+'/forms',{method:'POST',headers,
                     body:JSON.stringify({name:'Native QA Form',status:'published',
                       fields:[{id:'request_name',label:'Request name',
                                type:'text',required:true}]})});
                   if(!f.ok)throw Error('QA form creation '+f.status);
                   window.__qaFormId=(await f.json()).id;
                   const s=await fetch(root+'/forms/'+window.__qaFormId+'/submissions',
                     {method:'POST',headers,
                      body:JSON.stringify({answers:{request_name:'Before correction'}})});
                   if(!s.ok)throw Error('QA submission '+s.status);
                   window.__qaSubmissionId=(await s.json()).id;
                   FB().formId=window.__qaFormId;
                   FB().submissions=await api(root+'/forms/'+window.__qaFormId+'/submissions');
                   FB().submissionSelected=window.__qaSubmissionId;
                   S.view='formsubmissions';render();
                }""")
                page.locator('[data-action="form-revise-answers"]').first.click()
                page.locator('#modal-form input[name="revision_request_name"]').fill("After correction")
                page.locator('#modal-form button[type="submit"]').click()
                page.get_by_text("After correction").first.wait_for(timeout=10000)
                page.evaluate("""async () => {
                    const detail=await api('/api/w/'+S.wid+
                      '/form-submissions/'+window.__qaSubmissionId);
                    if(detail.original_answers.request_name!=='Before correction'
                      ||detail.answers.request_name!=='After correction')
                      throw Error('Submission revision did not retain original answers');
                }""")
                page.reload(wait_until="domcontentloaded")
                page.locator('[data-nav="tasks"]').first.wait_for(timeout=20000)
                assert not page_errors,repr(page_errors)
                browser.close()
            print(json.dumps({"ok":True,"run":"native localhost browser",
                "database":"isolated temporary database",
                "checks":["signup","task creation","Work Board drag-and-drop",
                          "Form Builder drag-and-drop","Data Setup navigation",
                          "Workflow Builder navigation","operations readiness",
                          "form submission and append-only correction","reload"]}))
        finally:
            process.terminate()
            try:process.wait(timeout=6)
            except subprocess.TimeoutExpired:process.kill()

if __name__=="__main__":
    try:
        main()
    except Exception as error:
        print(json.dumps({"ok":False,"error":str(error),
                          "note":"This is not a pass. Run on target device if browser localhost is blocked here."}))
        sys.exit(1)
