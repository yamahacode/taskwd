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
                page.set_viewport_size({"width":320,"height":740})
                before=page.evaluate("""() => ({
                  sidebar:getComputedStyle(document.querySelector(".sidebar")).visibility,
                  search:getComputedStyle(document.querySelector(".quick-search > .apollo-ui-icon")).display
                })""")
                page.locator('.mobile-dock [data-action="menu"]').click()
                open_state=page.evaluate("""() => ({
                  sidebar:getComputedStyle(document.querySelector(".sidebar")).visibility,
                  expanded:document.querySelector('.mobile-dock [data-action="menu"]').getAttribute("aria-expanded")
                })""")
                page.locator('#menu-overlay').click(position={'x':300,'y':40})
                closed=page.evaluate("""() => ({
                  sidebar:getComputedStyle(document.querySelector(".sidebar")).visibility,
                  expanded:document.querySelector('.mobile-dock [data-action="menu"]').getAttribute("aria-expanded")
                })""")
                page.evaluate("S.view='tasks';render()")
                page.locator('.mobile-create-fab[data-action="new-task"]').click()
                modal=page.evaluate("""() => {
                  let r=document.querySelector('#modal-root .modal')?.getBoundingClientRect();
                  return {x:r?.left, right:r?.right, viewport:innerWidth};
                }""")
                assert before["sidebar"]=="hidden" and before["search"]!="none",before
                assert open_state=={"sidebar":"visible","expanded":"true"},open_state
                assert closed=={"sidebar":"hidden","expanded":"false"},closed
                assert modal["x"]>=-1 and modal["right"]<=modal["viewport"]+1,modal
                print(json.dumps({"result":"passed","closed":closed,"open":open_state,"modal":modal,"errors":errors}),flush=True)
                browser.close()
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill()
if __name__=="__main__":main()
