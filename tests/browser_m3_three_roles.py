"""TaskAFDY M3 browser bridge: separate admin, employee, manager browsers, disposable SQLite."""
import json, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import build_opener,ProxyHandler
from playwright.sync_api import sync_playwright
from browser_v54_acceptance import test_page,signup,launch_chromium

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.getenv('TASKAFDY_QA_OUTPUT',str(ROOT/'qa'/'ci_browser')))
OUT.mkdir(parents=True,exist_ok=True)

def add_process_scripts(page):
    page.add_script_tag(content="if(!crypto.randomUUID){crypto.randomUUID=()=>{const b=crypto.getRandomValues(new Uint8Array(16));b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128;const h=Array.from(b,x=>x.toString(16).padStart(2,'0')).join('');return h.slice(0,8)+'-'+h.slice(8,12)+'-'+h.slice(12,16)+'-'+h.slice(16,20)+'-'+h.slice(20);};}")
    for js in ('process_ui.js','process_builder_ui.js'):
        page.add_script_tag(content=(ROOT/'static'/js).read_text())

def api(page,path,method='GET',body=None):
    return page.evaluate('''async ({path,method,body})=>api(path,{method, ...(body!==null?{body:JSON.stringify(body)}:{})})''',
                         {'path':path,'method':method,'body':body})

def view_process(page):
    page.evaluate('''async()=>{await refresh();S.view='processes';render()}''')
    page.locator('[data-action="process-view"]').first.click()
    page.locator('.modal-overlay').wait_for()

with tempfile.TemporaryDirectory(prefix='taskafdy_m3_3_role_') as d:
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    proc=subprocess.Popen([sys.executable,'server.py','--port',str(port)],cwd=ROOT,
          env={**os.environ,'TASKAFDY_DB':str(Path(d)/'three_role.sqlite3')},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        opener=build_opener(ProxyHandler({}))
        for _ in range(75):
            try:
                if opener.open(f'http://127.0.0.1:{port}/api/health',timeout=1).status==200:break
            except Exception:time.sleep(.1)
        else:raise RuntimeError('Backend unavailable')
        with sync_playwright() as p:
            browser=launch_chromium(p)
            try:
                admin,ac,ae=test_page(browser,port,1280,900);add_process_scripts(admin);signup(admin,'ProcessAdmin')
                employee,ec,ee=test_page(browser,port,390,844);add_process_scripts(employee);signup(employee,'ProcessEmployee')
                manager,mc,me=test_page(browser,port,1024,768);add_process_scripts(manager);signup(manager,'ProcessManager')
                workspace=admin.evaluate('S.wid')
                base=f'/api/w/{workspace}'
                assert api(admin,base+'/members','POST',{'email':'processemployee-simulated@example.org','role':'member'})
                assert api(admin,base+'/members','POST',{'email':'processmanager-simulated@example.org','role':'admin'})
                for page in (employee,manager):
                    page.evaluate('''async target=>{const me=await api('/api/me');S.workspaces=me.workspaces;S.wid=target;await refresh();}''',workspace)
                form=api(admin,base+'/forms','POST',{'name':'M3 Three-Role Request','status':'published',
                    'fields':[{'id':'severity','label':'Severity','type':'select','options':['high','low'],'required':True}]})
                steps=[
                    {'key':'request','title':'Submit request','type':'form','form_id':form['id'],'form_version':1,'field_map':{'severity':'severity'},'required_fields':['severity'],'routes':[{'field':'severity','equals':'high','to':'approve'}],'next':'execute'},
                    {'key':'approve','title':'Approve','type':'approval','next':'execute'},
                    {'key':'execute','title':'Execute','type':'task','next':'verify'},
                    {'key':'verify','title':'Verify','type':'task'}]
                dfn=api(admin,base+'/process-definitions','POST',{'name':'Three Role Maintenance','steps':steps})
                api(admin,f"{base}/process-definitions/{dfn['id']}/publish",'POST',{'expected_revision':dfn['draft_revision']})
                # Refresh the employee workspace after admin publishes the process.
                employee.evaluate('''async()=>{await refresh()}''')
                # Employee starts through the actual Processes page UI.
                employee.locator('.mobile-dock [data-action="menu"]').click()
                employee.locator('[data-nav="processes"]').first.click()
                employee.locator('[data-action="process-start"]').first.click()
                print('EMPLOYEE_AFTER_START',employee.evaluate('''()=>({toasts:document.querySelector('#toast-root')?.innerText,instances:S.data.processInstances})'''),flush=True)
                employee.locator('[data-action="process-view"]').first.wait_for(timeout=12000)
                employee.locator('[data-action="process-view"]').first.click()
                employee.locator('[data-action="process-fill-form"]').click()
                employee.locator('[data-fb-answer="severity"]').select_option('high')
                employee.locator('#modal-form button[type="submit"]').click()
                employee.get_by_text('Form submitted #',exact=False).wait_for(timeout=12000)
                employee.locator('[data-action="process-advance"][data-decision="complete"]').click()
                employee.get_by_text('Current: approve',exact=False).wait_for(timeout=12000)
                # Requester must not see an Approve button.
                assert employee.locator('[data-action="process-advance"][data-decision="approve"]').count()==0
                employee.screenshot(path=str(OUT/'m3_qa_employee_approval_mobile.png'),full_page=False)
                employee.locator('[data-action="close-modal"]').first.click()
                # Independent manager approves through the browser UI.
                view_process(manager)
                assert manager.locator('[data-action="process-advance"][data-decision="approve"]').count()==1
                manager.locator('[data-action="process-advance"][data-decision="approve"]').click()
                manager.get_by_text('Current: execute',exact=False).wait_for(timeout=12000)
                manager.screenshot(path=str(OUT/'m3_qa_manager_execution_desktop.png'),full_page=False)
                # Employee completes execution and verification through UI.
                employee.evaluate('''async()=>{await refresh();S.view='processes';render()}''')
                employee.locator('[data-action="process-view"]').first.click()
                employee.get_by_text('Current: execute',exact=False).wait_for(timeout=10000)
                employee.locator('[data-action="process-advance"][data-decision="complete"]').click()
                employee.get_by_text('Current: verify',exact=False).wait_for(timeout=12000)
                employee.locator('[data-action="process-advance"][data-decision="complete"]').click()
                employee.get_by_text('completed',exact=False).first.wait_for(timeout=10000)
                runs=api(admin,base+'/process-instances')
                run=api(admin,f"{base}/process-instances/{runs[0]['id']}")
                assert run['status']=='completed',run['status']
                assert len(run['step_instances'])==4,run['step_instances']
                assert len(run['form_submissions'])==1,run['form_submissions']
                assert len(run['task_links'])==4,run['task_links']
                assert all(x['task_status']=='done' for x in run['task_links']),run['task_links']
                widths={}
                for width in (320,390,768,1280):
                    employee.set_viewport_size({'width':width,'height':844})
                    employee.evaluate('''()=>{S.view='processes';render();}''')
                    widths[width]=employee.evaluate('''()=>({scroll:document.documentElement.scrollWidth,inner:innerWidth,toasts:document.querySelectorAll('#toast-root .toast').length})''')
                    assert widths[width]['scroll']<=width+4, widths
                assert not ae+ee+me,ae+ee+me
                result={'status':'PASS','scenario':'employee starts & submits pinned form -> independent manager approves -> employee executes & verifies',
                        'steps':len(run['step_instances']),'tasks':len(run['task_links']),'submissions':len(run['form_submissions']),
                        'events':len(run['events']),'viewports':widths,'js_errors':ae+ee+me}
                print(json.dumps(result,indent=2))
                (OUT/'m3_qa_three_roles.json').write_text(json.dumps(result,indent=2))
            finally:browser.close()
    finally:
        proc.terminate()
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:proc.kill()
