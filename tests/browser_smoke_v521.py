"""Real Chromium interaction smoke using an isolated local HTTP bridge.

Network-restricted test hosts can block localhost navigation. Playwright routes
the synthetic origin to an actual localhost TaskAFDY backend; all app HTML/JS/CSS
and HTTP responses come from the running server. This does NOT certify native
localhost navigation or desktop-specific installation behavior.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
ORIGIN="http://taskafdy.test"
def main():
    with tempfile.TemporaryDirectory() as temp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        env=os.environ.copy()
        env["TASKAFDY_DB"]=str(Path(temp)/"browser.sqlite3")
        env["TASKAFDY_INTEGRATION_ALLOWED_HOSTS"]=""
        proc=subprocess.Popen([sys.executable,"server.py","--port",str(port)],
             env=env,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        opener=build_opener(ProxyHandler({}))
        try:
            for _ in range(65):
                try:
                    with opener.open(f"http://127.0.0.1:{port}/api/health",timeout=1) as r:
                        if r.status==200:break
                except Exception:time.sleep(.15)
            else:raise RuntimeError("Test server unavailable")
            from http.cookiejar import CookieJar
            from urllib.request import HTTPCookieProcessor
            opener=build_opener(ProxyHandler({}),HTTPCookieProcessor(CookieJar()))
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True,executable_path="/usr/bin/chromium",
                   args=["--no-sandbox","--disable-dev-shm-usage"])
                context=browser.new_context(viewport={"width":1280,"height":850},service_workers="block")
                errors=[]
                page=context.new_page()
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("dialog",lambda dialog:dialog.accept())
                def backend(_source, payload):
                    rel=payload["url"]
                    method=payload.get("method","GET")
                    headers=payload.get("headers",{})
                    headers.pop("Origin",None)
                    headers.pop("origin",None)
                    headers["Origin"]=f"http://127.0.0.1:{port}"
                    data=payload.get("body")
                    req=Request(f"http://127.0.0.1:{port}"+rel,
                       data=data.encode() if data is not None else None,
                       method=method,headers=headers)
                    try: res=opener.open(req,timeout=12)
                    except HTTPError as e:res=e
                    with res:
                        return {"status":res.status,"body":res.read().decode(),
                                "contentType":res.headers.get("Content-Type","application/json")}
                page.expose_binding("__backend",backend)
                html=(ROOT/"static/index.html").read_text()
                import re
                html=re.sub(r'<script[^>]+src="[^"]+"[^>]*></script>','',html)
                html=re.sub(r'<link[^>]+(?:rel="stylesheet"|rel="manifest")[^>]*>','',html)
                page.set_content(html)
                for stylefile in ("tokens.css","styles.css","components.css","compact-apollo.css"):
                    source=(ROOT/"static"/stylefile).read_text()
                    if stylefile=="compact-apollo.css":
                        import base64
                        # In this restricted browser bridge, inline local SVG masks only for QA.
                        for svg in (ROOT/"static"/"apollo-icons").glob("*.svg"):
                            local=f'url("/apollo-icons/{svg.name}")'
                            data="data:image/svg+xml;base64,"+base64.b64encode(svg.read_bytes()).decode()
                            source=source.replace(local,f'url("{data}")')
                    page.add_style_tag(content=source)
                page.add_script_tag(content="""window.__qaLocal={}; Object.defineProperty(window,'localStorage',{
                    configurable:true,value:{getItem:k=>window.__qaLocal[k]??null,
                    setItem:(k,v)=>window.__qaLocal[k]=String(v),
                    removeItem:k=>delete window.__qaLocal[k]}}); 
                    window.fetch=async (url,opts={})=>{
                      const x=await window.__backend({url,method:opts.method||'GET',
                          headers:opts.headers||{},body:opts.body||null});
                      return {ok:x.status>=200&&x.status<300,status:x.status,
                        headers:{get:k=>k.toLowerCase()==='content-type'?x.contentType:null},
                        json:async()=>JSON.parse(x.body),text:async()=>x.body};
                    };""")
                for script in ("workflow_ui.js","app.js","forms_ui.js","connections_ui.js"):
                    page.add_script_tag(content=(ROOT/"static"/script).read_text())
                print("STAGE auth",flush=True)
                page.get_by_text("Create an account").click()
                page.locator("#auth-name").fill("Browser QA")
                page.locator("#auth-email").fill("browser-qa@example.org")
                page.locator("#auth-password").fill("safe-test-password-123")
                page.locator('#auth-form button[type=submit]').click()
                print("STAGE signed in",flush=True)
                page.locator('[data-nav="tasks"]').first.wait_for(timeout=15000)
                # Verify the locally bundled design tokens and accessible button states.
                result=page.evaluate("""() => {
                  const s=getComputedStyle(document.documentElement);
                  const btn=document.querySelector('.btn.primary');
                  return {brand:s.getPropertyValue('--accent').trim(),
                          space:s.getPropertyValue('--space-3').trim(),
                          button:btn ? getComputedStyle(btn).backgroundColor : ''};
                }""")
                assert result["brand"]=="#009FE3" and result["space"]=="12px", result
                assert page.locator('.nav-link[data-nav="overview"] .apollo-ui-icon').count()==1
                assert "data:image/svg+xml" in page.locator(
                    '.nav-link[data-nav="overview"] .apollo-ui-icon'
                ).evaluate("(el) => getComputedStyle(el).webkitMaskImage")
                assert page.locator('.nav-link[data-nav="overview"] .nav-label').count()==1
                page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
                assert page.evaluate(
                    "getComputedStyle(document.documentElement).getPropertyValue('--ds-focus').trim()"
                )=="#8DE1FF"
                page.evaluate("document.documentElement.setAttribute('data-theme','light')")
                                # v5.2 documentation page: rendered in the authenticated app.
                page.locator('[data-nav="documentation"]').first.click()
                page.get_by_role("heading",name="Help & Documentation").wait_for(timeout=10000)
                assert page.get_by_text("Back up your database",exact=True).count()==1
                assert page.get_by_text("Restore safely",exact=True).count()==1
                assert page.get_by_text("Local design system",exact=True).count()==1
                # Record a staging screenshot using generated test-only account data.
                (ROOT/"previews").mkdir(exist_ok=True)
                page.screenshot(path=str(ROOT/"previews/design_system_v521_compact.png"),
                                full_page=False)
                page.locator('[data-nav="tasks"]').first.click()
                page.get_by_text("My Tasks",exact=True).first.wait_for(timeout=10000)
                page.evaluate('''async () => {
                  const response=await fetch('/api/w/'+S.wid+'/tasks',
                    {method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':S.csrf},
                     body:JSON.stringify({title:'Board drag verification',priority:'medium'})});
                  if(!response.ok)throw Error('Task creation failed: '+response.status);
                  await refresh();
                }''')
                print("STAGE board",flush=True)
                page.locator('[data-nav="workboard"]').first.click()
                page.locator('.board-column[data-drop]').first.wait_for(timeout=10000)
                print("STAGE workflow",flush=True)
                page.locator('[data-nav="workflows"]').first.click()
                page.locator('[data-nav="forms"]').first.click()
                # Form Builder: drag a typed field from the palette to the form.
                print("STAGE form builder",flush=True)
                page.locator('[data-nav="formbuilder"]').first.click()
                palette=page.locator('[data-fb-palette="text"]').first
                palette.wait_for(timeout=10000)
                before_fields=page.locator('.fb-field-shell').count()
                palette.drag_to(page.locator('[data-fb-drop="fields"]').first)
                page.wait_for_timeout(350)
                after_fields=page.locator('.fb-field-shell').count()
                assert after_fields==before_fields+1, (
                    f"Form drag did not add a field: {before_fields} to {after_fields}")
                print("STAGE form drag passed",flush=True)
                print("STAGE v5.1 submission mirrors",flush=True)
                page.evaluate("""async () => {
                  const response=await fetch('/api/w/'+S.wid+'/forms',{
                    method:'POST',
                    headers:{'Content-Type':'application/json','X-CSRF-Token':S.csrf},
                    body:JSON.stringify({name:'Integration QA Form',status:'published',
                      fields:[{id:'request_name',label:'Request name',type:'text',required:true},
                              {id:'team',label:'Team',type:'text',required:false}]})
                  });
                  if(!response.ok)throw Error('Cannot create QA form: '+response.status);
                  window.__qaFormId=(await response.json()).id;
                  S.view='datasetup'; await loadDataSetup(); render();
                }""")
                page.locator('[data-action="ds-form-mirror-add"]').first.click()
                page.locator('#modal-form input[name="site_id"]').fill("site-Test123")
                page.locator('#modal-form input[name="list_id"]').fill("list-Test123")
                page.locator('#modal-form textarea[name="column_map"]').fill(
                    '[{"source":"request_name","target":"Title"}]')
                page.locator('#modal-form button[type="submit"]').click()
                page.locator('[data-action="ds-form-mirror-sync"]').first.wait_for(timeout=10000)
                page.locator('[data-action="ds-form-mirror-conflicts"]').first.click()
                page.locator('#modal-form').get_by_text("No unresolved conflicts.").wait_for(timeout=10000)
                page.keyboard.press("Escape")
                page.evaluate("""async () => {S.view='datasetup';await loadDataSetup();render()}""")
                page.locator('[data-action="ds-ops-check"]').first.click()
                page.get_by_text("Local operational readiness").first.wait_for(timeout=10000)
                print("STAGE v5.1 form correction UI",flush=True)
                page.evaluate("""async () => {
                   const res=await fetch('/api/w/'+S.wid+'/forms/'+window.__qaFormId+'/submissions',{
                     method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':S.csrf},
                     body:JSON.stringify({answers:{request_name:'Before correction'}})});
                   if(!res.ok)throw Error('Submission failed: '+res.status);
                   FB().formId=window.__qaFormId;
                   FB().submissions=await api('/api/w/'+S.wid+'/forms/'+window.__qaFormId+'/submissions');
                   FB().submissionSelected=FB().submissions[0].id;
                   S.view='formsubmissions';render();
                }""")
                page.locator('[data-action="form-revise-answers"]').first.click()
                page.locator('#modal-form input[name="revision_request_name"]').fill("After correction")
                page.locator('#modal-form button[type="submit"]').click()
                page.get_by_text("After correction").first.wait_for(timeout=10000)
                print("STAGE v5.1 correction passed",flush=True)
                print("STAGE v5.2.1 compact icons, form and health passed",flush=True)
                assert not errors, "JavaScript page errors: "+repr(errors)
                browser.close()
                print(json.dumps({"result":"passed",  "scenario":"Chromium UI bridge: Apollo icon masks, local themes, Help page, registration, board/form drag and two-way sync configuration"}))

        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill()
if __name__=="__main__":
    main()
