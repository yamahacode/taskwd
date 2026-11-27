#!/usr/bin/env python3
"""Non-destructive upgrade rehearsal on a COPY of a TaskAFDY SQLite database.

Usage: python verify_upgrade.py --database /absolute/path/to/taskafdy.sqlite3
The supplied database is only opened read-only. Nothing in that path is changed.
"""
import argparse
import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

def db_tables(c):
    return [r[0] for r in c.execute("""SELECT name FROM sqlite_master WHERE
      type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name""")]

def row_fingerprints(c):
    snapshot={}
    for table in db_tables(c):
        ident='"'+table.replace('"','""')+'"'
        columns=[r[1] for r in c.execute(f"PRAGMA table_info({ident})")]
        selected=",".join('"'+key.replace('"','""')+'"' for key in columns)
        digest=hashlib.sha256()
        count=0
        for row in c.execute(f"SELECT {selected} FROM {ident} ORDER BY rowid"):
            digest.update(json.dumps(list(row),sort_keys=True,default=str,ensure_ascii=False).encode("utf-8"))
            digest.update(b"\n")
            count+=1
        snapshot[table]={"columns":columns,"count":count,"sha256":digest.hexdigest()}
    return snapshot

def compare_original(c,snapshot):
    mismatches=[]
    for table,info in snapshot.items():
        if table not in db_tables(c):
            mismatches.append(table+": missing table")
            continue
        ident='"'+table.replace('"','""')+'"'
        cols={r[1] for r in c.execute(f"PRAGMA table_info({ident})")}
        if not set(info["columns"])<=cols:
            mismatches.append(table+": removed or renamed existing columns")
            continue
        names=",".join('"'+key.replace('"','""')+'"' for key in info["columns"])
        digest=hashlib.sha256()
        count=0
        for row in c.execute(f"SELECT {names} FROM {ident} ORDER BY rowid LIMIT ?",(info["count"],)):
            digest.update(json.dumps(list(row),sort_keys=True,default=str,ensure_ascii=False).encode("utf-8"))
            digest.update(b"\n")
            count+=1
        if count!=info["count"] or digest.hexdigest()!=info["sha256"]:
            mismatches.append(table+": original rows changed or deleted")
    return mismatches

def rehearse(db_path):
    db_path=Path(db_path).expanduser().resolve(strict=True)
    if not db_path.is_file():
        raise ValueError("The path must be a readable SQLite database")
    with db_path.open("rb") as source_file:
        if source_file.read(16)!=b"SQLite format 3\0":
            raise ValueError("The path must be a readable SQLite database")
    with tempfile.TemporaryDirectory(prefix="taskafdy-upgrade-rehearsal-") as temp:
        # Make a real *pre-upgrade* baseline snapshot first. Neither migration
        # nor restoration touches the source database.
        baseline_path=Path(temp)/"pre-upgrade.sqlite3"
        src=sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True,timeout=15)
        try:
            baseline=row_fingerprints(src)
            with closing(sqlite3.connect(baseline_path)) as dst:
                src.backup(dst)
                dst.commit()
        finally:
            src.close()
        with closing(sqlite3.connect(baseline_path)) as saved:
            snapshot_errors=compare_original(saved, baseline)
            source_integrity=saved.execute("PRAGMA integrity_check").fetchone()[0]
            source_foreign_keys=len(list(saved.execute("PRAGMA foreign_key_check")))
        if snapshot_errors or source_integrity!="ok" or source_foreign_keys:
            return {"ok":False,"error":"Pre-upgrade backup failed integrity/preservation checks",
                    "snapshot_mismatches":snapshot_errors,
                    "source_integrity":source_integrity,
                    "source_foreign_key_violations":source_foreign_keys}
        # Migrate a *different* copy of the preserved baseline.
        staging=Path(temp)/"staging.sqlite3"
        with closing(sqlite3.connect(baseline_path)) as src_copy, closing(sqlite3.connect(staging)) as dst:
            src_copy.backup(dst)
            dst.commit()
        import server
        import audit_integrity
        original=server.DB_PATH
        try:
            server.DB_PATH=staging
            server.init_db()
            with closing(server.db()) as migrated:
                diffs=compare_original(migrated,baseline)
                health=audit_integrity.verify(migrated)
                migrated_counts={t:migrated.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                                 for t in db_tables(migrated)}
            # Test recovery from the untouched PRE-UPGRADE baseline, not from
            # the already-migrated database. This represents an actual rollback.
            restored=Path(temp)/"restored-original.sqlite3"
            with closing(sqlite3.connect(baseline_path)) as from_original, closing(sqlite3.connect(restored)) as to_restored:
                from_original.backup(to_restored)
                to_restored.commit()
            with closing(sqlite3.connect(restored)) as check:
                recovery=compare_original(check,baseline)
                restored_tables=db_tables(check)
                # Restoring the pre-upgrade snapshot must not include any
                # application tables created by the new release.
                if restored_tables!=list(baseline):
                    recovery.append("Restored table list differs from pre-upgrade snapshot")
                restore_integrity=check.execute("PRAGMA integrity_check").fetchone()[0]
                if restore_integrity!="ok":
                    recovery.append("Restore SQLite integrity_check: "+str(restore_integrity))
            return {"ok":not(diffs or recovery or not health["ok"]),
                    "original_tables":len(baseline),"original_rows":sum(v["count"] for v in baseline.values()),
                    "migrated_tables":len(migrated_counts),
                    "mismatches":diffs,"restore_mismatches":recovery,
                    "pre_upgrade_snapshot_valid":not snapshot_errors,
                    "restored_from_pre_upgrade_backup":not recovery,
                    "integrity":health}
        finally:
            server.DB_PATH=original

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",required=True)
    args=parser.parse_args()
    try:
        report=rehearse(args.database)
        print(json.dumps(report,indent=2))
        raise SystemExit(0 if report["ok"] else 1)
    except Exception as exc:
        print(json.dumps({"ok":False,"error":str(exc)}))
        raise SystemExit(1)
