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
                print("STAGE html",flush=True)
                html=(ROOT/"static/index.html").read_text()
                import re
                html=re.sub(r'<script[^>]+src="[^"]+"[^>]*></script>','',html)
                html=re.sub(r'<link[^>]+(?:rel="stylesheet"|rel="manifest")[^>]*>','',html)
                print("STAGE setcontent",flush=True)
                page.set_content(html,wait_until="domcontentloaded",timeout=15000)
                print("STAGE content set",flush=True)
                print("STAGE styles",flush=True)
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
                print("STAGE scripts",flush=True)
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
                results=[]
                issues=[]
                views=["overview","workitems","tasks","workboard","myday","calendar","forms","clients","invoices","team","insights","activity","admin","workflows","formbuilder","datasetup","settings","documentation"]
                for width,height in [(1024,768),(768,1024),(320,740)]:
                    page.set_viewport_size({"width":width,"height":height})
                    page.wait_for_timeout(150)
                    for v in views:
                        try:
                            await_ok=page.evaluate("""async (v) => {
                              S.view=v;
                              if(v==='datasetup') await loadDataSetup();
                              render();
                              return !!document.querySelector('.content');
                            }""",v)
                            page.wait_for_timeout(10)
                            m=page.evaluate("""() => {
                              const vp=window.innerWidth;
                              const doc=document.documentElement;
                              const content=document.querySelector('.content');
                              const top=document.querySelector('.topbar');
                              const rect=el=>{if(!el)return null;const r=el.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.right),Math.round(r.bottom)]};
                              const bad=[...document.querySelectorAll('button,input,select,a,textarea')].filter(e=>{
                                const cs=getComputedStyle(e); if(cs.display==='none'||cs.visibility==='hidden'||!e.getClientRects().length)return false;
                                const r=e.getBoundingClientRect();
                                if(r.width===0||r.height===0)return false;
                                return r.left < -5 || r.right > vp+5;
                              }).slice(0,6).map(e=>[e.tagName,e.className?.toString().slice(0,50),rect(e)]);
                              return {view:S.view,docWidth:doc.scrollWidth,vp,content:rect(content),top:rect(top),buttonsOut:bad,headings:[...document.querySelectorAll('.content h1,.content h2')].slice(0,3).map(e=>e.textContent.trim().slice(0,50))};
                            }""")
                            results.append({"width":width,**m}); print("SCREEN",width,v,m["docWidth"],flush=True)
                            if m["docWidth"]>width+4:
                                issues.append({"type":"documentOverflow","width":width,"view":v,"docWidth":m["docWidth"]})
                            if m["buttonsOut"] and len(m["buttonsOut"])>3:
                                issues.append({"type":"controlsOutOfViewport","width":width,"view":v,"examples":m["buttonsOut"]})
                            if width == 320 and v in ("overview","datasetup","formbuilder","workflows"):
                                page.screenshot(path=f"/mnt/data/scan_{v}_{width}.png",full_page=False)
                        except Exception as e:
                            issues.append({"type":"renderFailure","view":v,"width":width,"error":str(e)[:180]})
                (ROOT/"qa"/"alignment_scan_v522.json").write_text(json.dumps({"results":results,"issues":issues,"pageerrors":errors},indent=2))
                browser.close()
                print(json.dumps({"screens":len(results),"failures":issues[:100],"errors":errors},indent=2))
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill()
if __name__=="__main__":main()
