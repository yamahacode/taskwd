"""Synthetic, non-destructive upgrade rehearsal from archived M1 to M2."""
import json, sqlite3, subprocess, sys, tempfile, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'TaskAFDY-Studio-v5.4-M1-Process-Foundation-Staging.zip'
EVIDENCE=ROOT/'qa'/'m2_migration_acceptance.json'


def count(c,tables):
    return {t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in tables}


def run():
    if not BASE.is_file():
        raise SystemExit('Usage: python tests/migration_m2_acceptance.py /path/to/TaskAFDY-Studio-v5.4-M1-Process-Foundation-Staging.zip')
    with tempfile.TemporaryDirectory(prefix='taskafdy-m2-migration-') as td:
        td=Path(td)
        with zipfile.ZipFile(BASE) as z: z.extractall(td)
        baseline=td/'TaskAFDY-Studio-v5.4-M1'
        db_path=td/'m1_test.sqlite3'
        script='''import sys, pathlib, sqlite3
sys.path.insert(0,sys.argv[1]);import server,process_foundation as p
server.DB_PATH=pathlib.Path(sys.argv[2]);server.init_db()
with server.db() as c:
 user=c.execute("INSERT INTO users(name,email,password_hash) VALUES('Legacy User','legacy@example.test','fixture-only')").lastrowid
 wid=c.execute("INSERT INTO workspaces(name) VALUES('Legacy workspace')").lastrowid
 c.execute('INSERT INTO members(workspace_id,user_id,role) VALUES(?,?,?)',(wid,user,'owner'))
 defn=p.create_definition(c,wid,user,{'name':'Legacy process','steps':[{'key':'request','title':'Old request','type':'task'},{'key':'verify','title':'Old verification','type':'task'}]})
 p.publish(c,wid,defn['id'],defn['draft_revision'],user)
 instance,_=p.start(c,wid,user,{'definition_id':defn['id'],'idempotency_key':'legacy-run'})
 c.commit()
'''
        completed=subprocess.run([sys.executable,'-c',script,str(baseline),str(db_path)],capture_output=True,text=True,timeout=30)
        if completed.returncode:raise RuntimeError(completed.stderr[-1800:])
        oldtables=['users','workspaces','members','tasks','process_definitions','process_versions','process_instances','process_step_instances','process_task_links','process_events']
        with sqlite3.connect(str(db_path)) as c:
            before=count(c,oldtables)
            pre_tables=c.execute('SELECT count(*) FROM sqlite_master WHERE type="table" AND name NOT LIKE "sqlite_%"').fetchone()[0]
            assert before['process_instances']==1
        # Use a byte-for-byte isolated copy of the synthetic M1 database.
        upgrade=td/'m2_upgraded.sqlite3';upgrade.write_bytes(db_path.read_bytes())
        sys.path.insert(0,str(ROOT))
        import server
        server.DB_PATH=upgrade
        server.init_db()
        server.init_db() # safe repeated migration / idempotence
        with server.db() as c:
            after=count(c,oldtables)
            post_tables=c.execute('SELECT count(*) FROM sqlite_master WHERE type="table" AND name NOT LIKE "sqlite_%"').fetchone()[0]
            assert after==before, (before,after)
            assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert not c.execute('PRAGMA foreign_key_check').fetchall()
            assert c.execute("SELECT count(*) FROM sqlite_master WHERE name='process_commands'").fetchone()[0]==1
            assert c.execute('SELECT count(*) FROM process_commands').fetchone()[0]==0
            dest=td/'recovered.sqlite3'
            with sqlite3.connect(dest) as backup:c.backup(backup)
        with sqlite3.connect(dest) as restored:
            assert count(restored,oldtables)==before
            assert restored.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert not restored.execute('PRAGMA foreign_key_check').fetchall()
        result={'result':'PASS','origin':'synthetic M1 v5.4 database (not real business records)',
                'baseline_tables':pre_tables,'upgraded_tables':post_tables,'preserved_row_counts':after,
                'backup_restore':'PASS','integrity':'ok','foreign_keys':'ok','migration_repeated':'PASS'}
        EVIDENCE.parent.mkdir(parents=True,exist_ok=True)
        EVIDENCE.write_text(json.dumps(result,indent=2)+'\n')
        return result

if __name__=='__main__':print(json.dumps(run(),indent=2))
