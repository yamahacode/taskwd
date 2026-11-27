"""Optional Chromium smoke test (run as a standalone Python process)."""
import os,sys,subprocess,socket,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as temp:
    s=socket.socket();s.bind(("127.0.0.1",0));port=s.getsockname()[1];s.close()
    env=os.environ.copy()
    env["TASKAFDY_DB"]=str(Path(temp)/"browser.sqlite3")
    proc=subprocess.Popen([sys.executable,"server.py","--port",str(port)],cwd=ROOT,env=env,
         stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
    try:
        for i in range(60):
            with socket.socket() as sock:
                if sock.connect_ex(("127.0.0.1",port))==0:break
            time.sleep(.15)
        else:raise RuntimeError("Server did not start")
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path="/usr/bin/chromium",
              args=["--no-sandbox","--disable-dev-shm-usage"])
            page=browser.new_page(viewport={"width":1440,"height":900})
            errors=[]
            page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}/")
            page.wait_for_timeout(300)
            # Registration UI and first-run path.
            print("page title",page.title())
            print("page text",page.locator("body").inner_text()[:550])
            # Browser bootstrap auth via the real endpoints for stable test setup.
            response=page.request.post(f"http://127.0.0.1:{port}/api/auth/register",data={
                "name":"Browser Admin","email":"browser@example.com","password":"testingpassword123"},
                headers={"Content-Type":"application/json"})
            print("registration",response.status)
            page.reload()
            page.wait_for_timeout(700)
            print("logged in body",page.locator("body").inner_text()[:350])
            print("errors",errors[:5])
            browser.close()
    finally:
        proc.terminate()
        try:proc.wait(timeout=4)
        except subprocess.TimeoutExpired:proc.kill()
