"""M1 synthetic browser acceptance on a temporary SQLite database (not production)."""
import importlib
import json
import tempfile
import threading
import uuid
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))
import server


def run():
    evidence=[]
    with tempfile.TemporaryDirectory() as d:
        server.DB_PATH=Path(d)/'m1_browser.sqlite3'
        server.init_db()
        http=ThreadingHTTPServer(('127.0.0.1',0), server.Handler)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{http.server_address[1]}'
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True,executable_path='/usr/bin/chromium',args=['--no-sandbox'])
                ctx=browser.new_context(viewport={'width':1200,'height':850})
                page=ctx.new_page()
                errors=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                page.goto(base,wait_until='domcontentloaded')
                page.locator('[data-auth="register"]').click()
                page.locator('#auth-name').fill('M1 Browser Admin')
                page.locator('#auth-email').fill(f'm1-browser-{uuid.uuid4().hex}@example.com')
                page.locator('#auth-password').fill('long-test-password')
                page.locator('#auth-form button[type="submit"]').click()
                page.locator('.sidebar .nav-link[data-nav="processes"]').wait_for(timeout=15000)
                page.locator('.sidebar .nav-link[data-nav="processes"]').click()
                page.locator('button[data-action="process-new"]').click()
                page.locator('#f-name').fill('Equipment service request')
                page.locator('#process-step-rows').fill('request | Request service | task\nreview | Review request | approval\nexecute | Perform service | task')
                page.locator('#modal-form button[type="submit"]').click()
                page.locator('button[data-action="process-publish"]').wait_for(timeout=15000)
                evidence.append('Admin created process draft')
                page.once('dialog', lambda dialog: dialog.accept())
                page.locator('button[data-action="process-publish"]').click()
                page.locator('button[data-action="process-start"]').wait_for(timeout=15000)
                evidence.append('Admin published process v1')
                page.locator('button[data-action="process-start"]').click()
                page.locator('button[data-action="process-view"]').wait_for(timeout=15000)
                page.locator('button[data-action="process-view"]').first.click()
                page.get_by_text('Instance #1', exact=False).wait_for(timeout=10000)
                page.get_by_text('Linked work: Task #1', exact=False).wait_for(timeout=10000)
                evidence.append('Process instance task link/history visible in browser')
                page.locator('[data-action="close-modal"]').first.click()
                page.locator('.sidebar .nav-link[data-nav="tasks"]').click()
                page.get_by_text('Request service').first.wait_for(timeout=15000)
                page.get_by_text('Equipment service request v1',exact=False).first.wait_for(timeout=15000)
                evidence.append('Process context visible in task list')
                page.screenshot(path='/mnt/data/TaskAFDY-M1-Desktop-Acceptance.png',full_page=True)
                page.set_viewport_size({'width':390,'height':844})
                page.locator('.mobile-dock button[data-nav="tasks"]').wait_for()
                page.locator('button[data-action="menu"]').first.click()
                page.locator('.sidebar .nav-link[data-nav="processes"]').click()
                page.locator('button[data-action="process-view"]').first.click()
                page.get_by_text('Execution history',exact=False).wait_for(timeout=15000)
                evidence.append('Process history accessible at mobile width')
                page.locator('[data-action="close-modal"]').first.click()
                page.screenshot(path='/mnt/data/TaskAFDY-M1-Mobile-Acceptance.png',full_page=True)
                if errors:raise AssertionError('Browser JS errors: '+repr(errors))
                browser.close()
        finally:
            http.shutdown();http.server_close()
    return {'status':'passed','browser':'Chromium','scenario':'synthetic local admin','assertions':evidence}


if __name__=='__main__':
    result=run()
    print(json.dumps(result,indent=2))
    Path('/mnt/data/taskafdy_m1_work/m1_browser_result.json').write_text(json.dumps(result,indent=2))
