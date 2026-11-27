#!/usr/bin/env python3
"""Non-destructive M2 -> M3 migration rehearsal using only synthetic records.
Usage: python tests/migration_m3_acceptance.py /path/to/M2-staging.zip
Never pass a production database to this script.
"""
import json,os,sys,tempfile,zipfile,subprocess,sqlite3
from pathlib import Path


def verify(old_archive):
    root=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='taskafdy-m3-acceptance-') as work:
        work=Path(work); archive=Path(old_archive)
        if not archive.is_file():raise ValueError('M2 source archive not found')
        with zipfile.ZipFile(archive) as z:
            if z.testzip():raise RuntimeError('Corrupt M2 source archive')
            z.extractall(work/'old')
        old_root=next(p for p in (work/'old').iterdir() if (p/'server.py').is_file())
        dbpath=work/'synthetic_old.sqlite3'
        script='''
import json
import server,forms_engine as forms,form_lifecycle,process_foundation as processes
server.init_db()
with server.db() as c:
 u=c.execute("INSERT INTO users(name,email,password_hash) VALUES('Old Test','old@example.test','synthetic')").lastrowid
 w=c.execute("INSERT INTO workspaces(name) VALUES('M2 Test')").lastrowid
 c.execute("INSERT INTO members(workspace_id,user_id,role) VALUES(?,?,'owner')",(w,u))
 f=forms.validate_definition({'name':'Legacy intake','status':'published','fields':[{'id':'finding','type':'text','label':'Finding','required':True}]})
 fid=c.execute("INSERT INTO forms(workspace_id,created_by,name,status,fields_json,submit_roles_json,autofill_json,steps_json) VALUES(?,?,?,'published',?,?,?,?)",(w,u,f['name'],json.dumps(f['fields']),json.dumps(f['submit_roles']),'{}','[]')).lastrowid
 form_lifecycle.init(c)
 row=forms.one_form(c,w,fid)
 sid=forms.save_submission(c,w,row,u,{'finding':'historical finding'})
 d=processes.create_definition(c,w,u,{'name':'Old request','steps':[{'key':'request','title':'Start','type':'task'},{'key':'done','title':'Finish','type':'task'}]})
 processes.publish(c,w,d['id'],d['draft_revision'],u)
 run,_=processes.start(c,w,u,{'definition_id':d['id'],'idempotency_key':'m2-old-run'})
 c.commit()
'''
        environment=dict(os.environ,TASKAFDY_DB=str(dbpath),PYTHONDONTWRITEBYTECODE='1')
        subprocess.run([sys.executable,'-c',script],cwd=old_root,env=environment,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25)
        def snapshot(conn):
            return {x:conn.execute(f'SELECT COUNT(*) FROM {x}').fetchone()[0] for x in ('users','workspaces','tasks','forms','form_submissions','form_versions','process_versions','process_instances','process_events')}
        with sqlite3.connect(dbpath) as c:
            old=snapshot(c);initial_tables=c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]
        sys.path.insert(0,str(root))
        import server
        server.DB_PATH=dbpath
        server.init_db();server.init_db()
        with sqlite3.connect(dbpath) as c:
            current=snapshot(c)
            tables=c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]
            health=c.execute('PRAGMA integrity_check').fetchone()[0]
            foreign=c.execute('PRAGMA foreign_key_check').fetchall()
            schema_exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='process_form_submissions'").fetchone() is not None
            restored=work/'restored.sqlite3'
            with sqlite3.connect(restored) as dst:c.backup(dst)
        with sqlite3.connect(restored) as recovered:
            restored_counts=snapshot(recovered)
            restored_integrity=recovered.execute('PRAGMA integrity_check').fetchone()[0]
        result={'baseline':'M2 synthetic data only','initial_tables':initial_tables,'m3_tables':tables,
                'original_rows':old,'upgraded_rows':current,'restored_rows':restored_counts,
                'integrity_check':health,'foreign_key_errors':len(foreign),'restore_integrity':restored_integrity,
                'process_form_submissions_table':schema_exists,
                'passed':old==current==restored_counts and health=='ok' and restored_integrity=='ok' and not foreign and schema_exists and tables==initial_tables+1}
        (root/'qa').mkdir(exist_ok=True)
        (root/'qa/m3_migration_acceptance.json').write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))
        return 0 if result['passed'] else 1

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Pass an archived M2 ZIP')
    raise SystemExit(verify(sys.argv[1]))
