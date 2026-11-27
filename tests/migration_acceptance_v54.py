"""Repeatable synthetic v5.3 -> v5.4 database migration and backup/restore acceptance.

Never uses a real user database. Invocation requires the archived v5.3 release.
"""
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, HTTPCookieProcessor, ProxyHandler, build_opener
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
BASELINE=Path(os.environ.get('TASKAFDY_V53_ZIP','/mnt/data/TaskAFDY-Studio-v5.3-Consolidated-Staging.zip'))


def columns(conn,table):
    return {r[1] for r in conn.execute(f'PRAGMA table_info({table})')}


def check(conn):
    assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert not conn.execute('PRAGMA foreign_key_check').fetchall()


def request_client(port):
    opener=build_opener(ProxyHandler({}),HTTPCookieProcessor(http.cookiejar.CookieJar()))
    csrf=''
    def req(path,method='GET',data=None):
        nonlocal csrf
        payload=None if method=='GET' else json.dumps(data or {}).encode()
        with opener.open(Request(f'http://127.0.0.1:{port}'+path,data=payload,method=method,
                                 headers={'Content-Type':'application/json','X-CSRF-Token':csrf}),timeout=10) as res:
            body=json.loads(res.read())
        if path=='/api/auth/register':csrf=body['csrf']
        return body
    return req


def run():
    if not BASELINE.is_file():raise RuntimeError('Historical v5.3 release archive unavailable')
    import form_lifecycle
    import manage
    with tempfile.TemporaryDirectory(prefix='taskafdy_54_acceptance_') as temp:
        work=Path(temp)
        with ZipFile(BASELINE) as zipfile:
            if zipfile.testzip():raise RuntimeError('v5.3 archive failed CRC validation')
            zipfile.extractall(work/'original')
        old=work/'original'/'TaskAFDY-Studio-v5.3'
        assert (old/'server.py').is_file()
        old_db=work/'original.sqlite3'
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        env={**os.environ,'TASKAFDY_DB':str(old_db),'PYTHONUNBUFFERED':'1'}
        proc=subprocess.Popen([sys.executable,'server.py','--port',str(port)],cwd=old,env=env,
                              stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        try:
            for _ in range(75):
                if proc.poll() is not None:
                    raise RuntimeError('v5.3 server exited before startup: '+proc.stderr.read().decode()[-1000:])
                try:
                    with build_opener(ProxyHandler({})).open(f'http://127.0.0.1:{port}/api/health',timeout=.5) as response:
                        if response.status==200:break
                except (URLError,OSError):time.sleep(.1)
            else:raise RuntimeError('v5.3 did not start on localhost')
            req=request_client(port)
            register=req('/api/auth/register','POST',{'name':'Simulated Owner','email':'synthetic@example.invalid','password':'not-a-production-secret-2026'})
            wid=register['workspaces'][0]['id']
            me=req('/api/me')['user'];uid=me['id']
            form=req(f'/api/w/{wid}/forms','POST',{'name':'Existing maintenance checklist','status':'published',
                        'fields':[{'id':'issue','type':'text','label':'Issue','required':True}]})
            fid=form['id']
            submission=req(f'/api/w/{wid}/forms/{fid}/submissions','POST',{'answers':{'issue':'legacy sensor alarm'}})
            flow=req(f'/api/w/{wid}/workflows','POST',{'name':'Task priority routing','trigger':'task_created','enabled':True,
                           'actions':[{'type':'set_priority','value':'urgent'}]})
            task=req(f'/api/w/{wid}/tasks','POST',{'title':'Legacy maintenance task','priority':'low'})
            assert form['id'] and submission['id'] and flow['id'] and task['id']
        finally:
            proc.terminate()
            try:proc.communicate(timeout=6)
            except subprocess.TimeoutExpired:proc.kill();proc.communicate()
        with sqlite3.connect(old_db) as c:
            check(c)
            before={t:c.execute(f'SELECT count(*) FROM {t}').fetchone()[0]
                    for t in ('users','workspaces','forms','form_submissions','workflows','tasks')}
            before_answer=c.execute('SELECT answers_json,fields_snapshot_json FROM form_submissions WHERE id=?',(submission['id'],)).fetchone()
            assert 'steps_json' not in columns(c,'forms')
            old_tables=c.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            before_snapshot=work/'before-upgrade.sqlite3'
            with sqlite3.connect(before_snapshot) as b:c.backup(b)
        old_hash=hashlib.sha256(before_snapshot.read_bytes()).hexdigest()
        upgraded=work/'upgraded.sqlite3'
        shutil.copy2(before_snapshot,upgraded)
        init=subprocess.run([sys.executable,'-c','import server; server.init_db()'],cwd=ROOT,
                            env={**os.environ,'TASKAFDY_DB':str(upgraded)},capture_output=True,text=True,timeout=25)
        assert init.returncode==0,init.stderr
        upgraded_conn=sqlite3.connect(upgraded)
        upgraded_conn.row_factory=sqlite3.Row
        upgraded_conn.execute('PRAGMA foreign_keys=ON')
        try:
            check(upgraded_conn)
            after={t:upgraded_conn.execute(f'SELECT count(*) FROM {t}').fetchone()[0]
                    for t in ('users','workspaces','forms','form_submissions','workflows','tasks')}
            assert after==before,(before,after)
            assert tuple(upgraded_conn.execute('SELECT answers_json,fields_snapshot_json FROM form_submissions WHERE id=?',(submission['id'],)).fetchone())==tuple(before_answer)
            assert {'steps_json'}.issubset(columns(upgraded_conn,'forms'))
            assert upgraded_conn.execute('SELECT count(*) FROM form_versions WHERE form_id=?',(fid,)).fetchone()[0]==1
            new_fields=[{'id':'issue','type':'text','label':'Issue','required':True,'step_id':'intake'},
                        {'id':'follow_up','type':'textarea','label':'Follow-up','required':True,'step_id':'actions'}]
            new_steps=[{'id':'intake','title':'Intake'},{'id':'actions','title':'Actions'}]
            draft=form_lifecycle.save_draft(upgraded_conn,wid,fid,{'fields':new_fields,'steps':new_steps},uid)
            assert draft['base_version']==1
            assert upgraded_conn.execute('SELECT version FROM forms WHERE id=?',(fid,)).fetchone()[0]==1
            assert form_lifecycle.publish(upgraded_conn,wid,fid,1,uid)==2
            assert form_lifecycle.rollback(upgraded_conn,wid,fid,1,uid)==3
            upgraded_conn.commit()
            check(upgraded_conn)
            assert tuple(upgraded_conn.execute('SELECT answers_json,fields_snapshot_json FROM form_submissions WHERE id=?',(submission['id'],)).fetchone())==tuple(before_answer)
            assert upgraded_conn.execute('SELECT count(*) FROM form_versions WHERE form_id=?',(fid,)).fetchone()[0]==3
            new_tables=upgraded_conn.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        finally:upgraded_conn.close()
        assert hashlib.sha256(before_snapshot.read_bytes()).hexdigest()==old_hash
        backup=work/'post-upgrade-backup.sqlite3'; manage.snapshot(upgraded,backup);manage.verify(backup)
        restore_path=work/'isolated-restore.sqlite3';manage.restore(backup,restore_path,True);manage.verify(restore_path)
        with sqlite3.connect(restore_path) as c:
            check(c)
            assert c.execute('SELECT count(*) FROM form_versions WHERE form_id=?',(fid,)).fetchone()[0]==3
            assert c.execute('SELECT answers_json FROM form_submissions WHERE id=?',(submission['id'],)).fetchone()[0]==before_answer[0]
            assert c.execute('SELECT count(*) FROM workflows').fetchone()[0]==before['workflows']
        outcome={'status':'PASS','scenario':'synthetic archived v5.3 to v5.4 upgrade',
                 'baseline_tables':old_tables,'upgraded_tables':new_tables,'record_counts_unchanged':before,
                 'form_history_versions':3,'original_form_submissions_preserved':True,
                 'workflow_records_preserved':True,'backup_verified':True,'isolated_restore_verified':True,
                 'baseline_backup_unchanged':True,'production_business_database_tested':False}
        qa=ROOT/'qa'/'v54_migration_acceptance.json'
        qa.write_text(json.dumps(outcome,indent=2))
        print(json.dumps(outcome,indent=2))

if __name__=='__main__':run()
