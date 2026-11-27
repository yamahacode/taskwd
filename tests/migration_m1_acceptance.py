"""M1 synthetic upgrade: v5.4 -> M1, verify old records and isolated restore.

Run: python tests/migration_m1_acceptance.py --baseline-v54-zip /path/to/v5.4.zip
The baseline is extracted into a temporary directory. No production data is read.
"""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import manage
import server
import process_foundation as process


def tables(c):
    return c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]


def records(c):
    names=['users','workspaces','members','tasks','forms','form_submissions','workflows']
    return {k:c.execute(f'SELECT COUNT(*) FROM {k}').fetchone()[0] for k in names}


def run(baseline_zip):
    results={'scenario':'Synthetic v5.4 to M1 schema migration','real_business_data':False}
    with tempfile.TemporaryDirectory(prefix='taskafdy-m1-') as temp:
        folder=Path(temp)
        with ZipFile(baseline_zip) as z:
            z.extractall(folder/'baseline')
        base=next((folder/'baseline').iterdir())
        path=folder/'legacy.sqlite3'
        env=os.environ.copy(); env['TASKAFDY_DB']=str(path)
        create='''import server
server.init_db()
with server.db() as c:
 c.execute("INSERT INTO users(id,name,email,password_hash) VALUES(1,'Synthetic User','test@example.com','not-a-real-password')")
 c.execute("INSERT INTO workspaces(id,name) VALUES(1,'Synthetic Workspace')")
 c.execute("INSERT INTO members(workspace_id,user_id,role) VALUES(1,1,'owner')")
 c.execute("INSERT INTO tasks(id,workspace_id,title,created_by,assigned_to) VALUES(1,1,'Synthetic legacy work',1,1)")
 c.execute("INSERT INTO forms(id,workspace_id,created_by,name,status) VALUES(1,1,1,'Synthetic form','published')")
 c.execute("INSERT INTO form_submissions(id,workspace_id,form_id,form_version,form_name,fields_snapshot_json,answers_json,submitted_by) VALUES(1,1,1,1,'Synthetic form','[]','{}',1)")
 c.execute("INSERT INTO workflows(id,workspace_id,created_by,name,trigger_type) VALUES(1,1,1,'Synthetic workflow','task_created')")
 c.commit()
'''
        subprocess.run([sys.executable,'-c',create],cwd=base,env=env,check=True,capture_output=True,text=True,timeout=25)
        with sqlite3.connect(path) as c:
            baseline_tables=tables(c)
            before=records(c)
        pre=folder/'pre-migration-backup.sqlite3';manage.snapshot(path,pre)
        pre_hash=hashlib.sha256(pre.read_bytes()).hexdigest()
        server.DB_PATH=path
        server.init_db()
        with server.db() as c:
            after=records(c)
            upgraded_tables=tables(c)
            integrity=c.execute('PRAGMA integrity_check').fetchone()[0]
            foreign_keys=len(c.execute('PRAGMA foreign_key_check').fetchall())
            assert before==after,(before,after)
            assert integrity=='ok' and foreign_keys==0,(integrity,foreign_keys)
            assert all(c.execute('SELECT 1 FROM sqlite_master WHERE type="table" AND name=?',(name,)).fetchone()
                       for name in ['process_definitions','process_versions','process_instances','process_step_instances','process_task_links','process_events'])
            d=process.create_definition(c,1,1,{'name':'Synthetic process','steps':[
                {'key':'intake','title':'Intake','type':'task'},
                {'key':'review','title':'Review','type':'approval'}]})
            process.publish(c,1,d['id'],1,1)
            instance,created=process.start(c,1,1,{'definition_id':d['id'],'task_id':1,'idempotency_key':'migration-demo'})
            assert created and instance['task_id']==1
            c.commit()
        # Running init twice should be safe and retain process references.
        server.init_db()
        with server.db() as c:
            assert c.execute('SELECT COUNT(*) FROM process_instances').fetchone()[0]==1
            assert process.task_context(c,1,1)['instance_id']==instance['id']
        post=folder/'post-migration-backup.sqlite3'
        manage.snapshot(path,post)
        restored=folder/'isolated-restore.sqlite3'
        manage.restore(post,restored,True)
        manage.verify(restored)
        with sqlite3.connect(restored) as c:
            assert c.execute('SELECT COUNT(*) FROM process_instances').fetchone()[0]==1
            assert c.execute('SELECT COUNT(*) FROM form_submissions').fetchone()[0]==1
        assert hashlib.sha256(pre.read_bytes()).hexdigest()==pre_hash
        results.update({'status':'passed','baseline_tables':baseline_tables,'m1_tables':upgraded_tables,
                        'legacy_counts_unchanged':after,'created_process_instance':instance['id'],
                        'pre_upgrade_backup_unchanged':True,'restored_process_instance':True,
                        'sqlite_integrity_check':integrity,'foreign_key_errors':foreign_keys})
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--baseline-v54-zip',type=Path,required=True)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=run(args.baseline_v54_zip)
    print(json.dumps(result,indent=2))
    if args.output:args.output.write_text(json.dumps(result,indent=2))
