"""Isolated Chromium simulation: one owner and one member, no live business DB.
Uses the same restricted-host Python HTTP bridge as browser_alignment_v522.py.
"""
import json, os, re, socket, subprocess, sys, tempfile, time
from pathlib import Path
from http.cookiejar import CookieJar
from urllib.request import Request, build_opener, HTTPCookieProcessor, ProxyHandler
from urllib.error import HTTPError
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]

def launch_chromium(playwright):
    """Use system Chromium locally, or Playwright-managed Chromium in GitHub Actions."""
    explicit=os.getenv('TASKAFDY_CHROMIUM_PATH')
    system=Path(explicit) if explicit else Path('/usr/bin/chromium')
    opts={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
    if system.exists():
        opts['executable_path']=str(system)
    return playwright.chromium.launch(**opts)

def test_page(browser,port,width=1280,height=850):
    opener=build_opener(ProxyHandler({}),HTTPCookieProcessor(CookieJar()))
    ctx=browser.new_context(viewport={'width':width,'height':height},service_workers='block')
    page=ctx.new_page();errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda dialog:dialog.accept())
    def backend(_source,payload):
        headers=dict(payload.get('headers',{}));headers.pop('Origin',None);headers.pop('origin',None)
        headers['Origin']=f'http://127.0.0.1:{port}'
        data=payload.get('body')
        req=Request(f'http://127.0.0.1:{port}'+payload['url'],
                    data=data.encode() if data is not None else None,
                    method=payload.get('method','GET'),headers=headers)
        try:res=opener.open(req,timeout=15)
        except HTTPError as error:res=error
        with res:
            return {'status':res.status,'body':res.read().decode(),
                    'contentType':res.headers.get('Content-Type','application/json')}
    page.expose_binding('__backend',backend)
    html=(ROOT/'static/index.html').read_text()
    html=re.sub(r'<script[^>]+src="[^"]+"[^>]*></script>','',html)
    html=re.sub(r'<link[^>]+(?:rel="stylesheet"|rel="manifest")[^>]*>','',html)
    page.set_content(html,wait_until='domcontentloaded')
    for css in ('tokens.css','styles.css','components.css','compact-apollo.css'):
        page.add_style_tag(content=(ROOT/'static'/css).read_text())
    page.add_script_tag(content="""
      window.__qaLocal={};Object.defineProperty(window,'localStorage',{configurable:true,value:{
        getItem:k=>window.__qaLocal[k]??null,setItem:(k,v)=>window.__qaLocal[k]=String(v),
        removeItem:k=>delete window.__qaLocal[k]}});
      window.fetch=async (url,opts={})=>{
        const x=await window.__backend({url,method:opts.method||'GET',headers:opts.headers||{},body:opts.body||null});
        return {ok:x.status>=200&&x.status<300,status:x.status,
          headers:{get:k=>k.toLowerCase()==='content-type'?x.contentType:null},
          json:async()=>JSON.parse(x.body),text:async()=>x.body};
      };""")
    for js in ('workflow_ui.js','app.js','forms_ui.js','connections_ui.js'):
        page.add_script_tag(content=(ROOT/'static'/js).read_text())
    return page,ctx,errors

def signup(page,name):
    page.get_by_text('Create an account').click()
    page.locator('#auth-name').fill(name)
    page.locator('#auth-email').fill(name.lower()+'-simulated@example.org')
    page.locator('#auth-password').fill('browser-acceptance-passphrase-123')
    page.locator('#auth-form button[type=submit]').click()
    page.locator('[data-nav="tasks"]').first.wait_for(state="attached",timeout=15000)

def run():
    with tempfile.TemporaryDirectory(prefix='taskafdy_browser_v54_') as temp:
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        env={**os.environ,'TASKAFDY_DB':str(Path(temp)/'staging.sqlite3')}
        proc=subprocess.Popen([sys.executable,'server.py','--port',str(port)],cwd=ROOT,env=env,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            opener=build_opener(ProxyHandler({}))
            for _ in range(60):
                try:
                    with opener.open(f'http://127.0.0.1:{port}/api/health',timeout=1) as r:
                        if r.status==200:break
                except Exception:time.sleep(.12)
            else:raise RuntimeError('Server unavailable')
            with sync_playwright() as pw:
                browser=launch_chromium(pw)
                page,admin,errors=test_page(browser,port)
                signup(page,'Owner')
                fid=page.evaluate('''async ()=>{
                  const created=await api(`${wid()}/forms`,{method:'POST',body:JSON.stringify({
                    name:'Safety request',status:'published',description:'Two stages',
                    fields:[{id:'issue',label:'Issue',type:'text',required:true}]
                  })});await refresh();return created.id;}''')
                page.locator('[data-nav="formbuilder"]').first.click()
                page.locator(f'[data-action="form-select"][data-id="{fid}"]').click()
                page.locator('[data-action="form-stage-add"]').click()
                assert page.locator('[data-action="form-stage-select"]').count()==2
                page.locator('[data-action="form-add"][data-type="text"]').click()
                page.locator('#fb-field-label').fill('Assessment notes')
                page.locator('[data-action="form-save"]').click()
                page.get_by_text('Draft saved — live form unchanged').wait_for(timeout=12000)
                live=page.evaluate('''async id=>await api(`${wid()}/forms/${id}`)''',fid)
                assert live['version']==1 and len(live['fields'])==1
                page.locator('[data-action="form-publish"]').click()
                page.get_by_text('Form version published').wait_for(timeout=12000)
                live=page.evaluate('''async id=>await api(`${wid()}/forms/${id}`)''',fid)
                assert live['version']==2 and len(live['steps'])==2 and len(live['fields'])==2,live
                ownerwid=page.evaluate('S.wid')
                assert not errors,errors
                print('ADMIN: stage add, field add, isolated draft, publish version 2: PASS',flush=True)
                memberpage,member,member_errors=test_page(browser,port,390,844)
                signup(memberpage,'Member')
                page.evaluate('''async ({email})=>api(`${wid()}/members`,{method:'POST',body:JSON.stringify({email,role:'member'})})''',{'email':'member-simulated@example.org'})
                memberpage.evaluate('''async target=>{const response=await api('/api/me');S.workspaces=response.workspaces;S.wid=target;await refresh()}''',ownerwid)
                memberpage.evaluate('''()=>{S.view='forms';render();}''')
                memberpage.locator(f'[data-action="form-open"][data-id="{fid}"]').click()
                assert memberpage.locator('.fb-fill-stage').count()==2
                memberpage.locator('[data-action="form-step-next"]').click()
                assert memberpage.locator('[data-action="form-step-next"]').is_visible()
                memberpage.locator('[data-fb-answer="issue"]').fill('Engine alarm')
                memberpage.locator('[data-action="form-step-next"]').click()
                assert memberpage.locator('[data-action="form-step-prev"]').is_visible()
                memberpage.locator('[data-fb-answer="text_1"]').fill('Inspected coolant line')
                memberpage.locator('[data-action="form-step-prev"]').click()
                assert memberpage.locator('[data-fb-answer="issue"]').input_value()=='Engine alarm'
                memberpage.locator('[data-action="form-step-next"]').click()
                assert memberpage.locator('[data-fb-answer="text_1"]').input_value()=='Inspected coolant line'
                memberpage.locator('#fb-submit-button').click()
                memberpage.get_by_text('Form submitted successfully').wait_for(timeout=12000)
                records=page.evaluate('''async id=>api(`${wid()}/forms/${id}/submissions`)''',fid)
                assert len(records)==1 and records[0]['answers']['issue']=='Engine alarm',records
                assert not member_errors,member_errors
                print('MEMBER MOBILE: required stage, preserved answers, submission: PASS',flush=True)
                # Existing form: remove its assessment stage in the admin UI.
                # The field is reassigned, not deleted; historical answers remain.
                page.locator('[data-nav="formbuilder"]').first.click()
                page.locator(f'[data-action="form-select"][data-id="{fid}"]').click()
                page.locator('[data-action="form-stage-select"][data-step="stage_2"]').click()
                page.locator('[data-action="form-stage-remove"]').click()
                page.locator('[data-action="form-save"]').click()
                page.get_by_text('Draft saved — live form unchanged').wait_for(timeout=12000)
                page.locator('[data-action="form-publish"]').click()
                page.get_by_text('Form version published').wait_for(timeout=12000)
                changed=page.evaluate('''async id=>await api(`${wid()}/forms/${id}`)''',fid)
                assert changed['version']==3 and len(changed['steps'])==1 and len(changed['fields'])==2,changed
                persisted=page.evaluate('''async id=>api(`${wid()}/forms/${id}/submissions`)''',fid)
                assert persisted[0]['answers']['issue']=='Engine alarm',persisted
                # Restore prior published definition as version 4 via UI history.
                page.locator('[data-action="form-history"]').click()
                page.locator('[data-action="form-rollback"][data-version="2"]').click()
                restored=page.evaluate('''async id=>await api(`${wid()}/forms/${id}`)''',fid)
                assert restored['version']==4 and len(restored['steps'])==2,restored
                selfcheck=page.evaluate('''async id=>api(`${wid()}/forms/${id}/submissions`)''',fid)
                assert selfcheck[0]['answers']['issue']=='Engine alarm',selfcheck
                assert not errors,errors
                print('ADMIN: stage removal, protected answers, version rollback: PASS',flush=True)
                print('PAGE ERRORS:',errors+member_errors,flush=True)
                browser.close()
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill()
if __name__=='__main__':run()
