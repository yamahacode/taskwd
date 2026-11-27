"""Browser regression: notifications never cover most of a small phone viewport.

Uses a disposable SQLite database and the same HTTP bridge as browser_v54_acceptance.
"""
import os, socket, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
from playwright.sync_api import sync_playwright
from browser_v54_acceptance import test_page, signup, launch_chromium

ROOT=Path(__file__).resolve().parents[1]

def run():
    with tempfile.TemporaryDirectory(prefix='taskafdy_qa_toasts_') as tmp:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        proc=subprocess.Popen([sys.executable,'server.py','--port',str(port)],cwd=ROOT,
          env={**os.environ,'TASKAFDY_DB':str(Path(tmp)/'isolated.sqlite3')},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            opener=build_opener(ProxyHandler({}))
            for _ in range(75):
                try:
                    if opener.open(f'http://127.0.0.1:{port}/api/health',timeout=1).status==200:break
                except Exception:time.sleep(.1)
            else:raise RuntimeError('local backend did not start')
            with sync_playwright() as p:
                browser=launch_chromium(p)
                try:
                    page,ctx,errors=test_page(browser,port,320,740)
                    signup(page,'ToastTester')
                    page.evaluate('''()=>{for(const message of ['Created','Assigned','Approved','Saved','Synced'])toast(message)}''')
                    result=page.evaluate('''()=>{
                      const root=document.getElementById('toast-root');const rect=root.getBoundingClientRect();
                      return {count:root.children.length,height:rect.height,vh:innerHeight,labels:[...root.children].map(n=>n.textContent),
                        docWidth:document.documentElement.scrollWidth};
                    }''')
                    assert result['count']<=2, f"Toast stack exceeds safe count: {result}"
                    assert result['height']<=result['vh']*0.30, f"Toast stack obstructs screen: {result}"
                    assert result['labels'][-1]=='Synced',f"Most recent toast lost: {result}"
                    assert not errors,errors
                    print('PASS: compact notifications on 320px mobile:',result)
                finally:browser.close()
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill()
if __name__=='__main__':run()
