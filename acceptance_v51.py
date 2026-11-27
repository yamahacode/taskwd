#!/usr/bin/env python3
"""Non-destructive TaskAFDY upgrade and recovery acceptance.

Runs against a READ-ONLY SQLite source and temporary copies. Never upgrades,
replaces, or modifies the supplied database. Run on a genuine pre-upgrade BACKUP
of production only after getting authorization from the data owner.
"""
import argparse
import json
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing
import manage
import verify_upgrade

def run(database):
    database=Path(database).expanduser().resolve(strict=True)
    if not database.is_file(): raise ValueError("Database path must be a file")
    result={"database_kind":"supplied file; provenance must be verified by operator",
            "database_path_redacted":True,
            "migration":{"passed":False},
            "backup_restore":{"passed":False},
            "installed_browser":{"passed":False,"reason":"Must be run on target device"},
            "independent_security":{"passed":False,"reason":"Requires qualified external assessment"},
            "live_sharepoint":{"passed":False,"reason":"Requires authorized tenant and permissions"},
            "production_signoff":False}
    result["migration"] = verify_upgrade.rehearse(database)
    with tempfile.TemporaryDirectory(prefix="taskafdy-acceptance-") as td:
        base=Path(td)
        safe=base/"preupgrade-backup.sqlite3"
        restored=base/"restored.sqlite3"
        manage.snapshot(database,safe)
        # Simulate loss of a local DB and prove recovery from the real backup snapshot.
        with closing(sqlite3.connect(restored)) as dest:
            dest.execute("CREATE TABLE disposable(marker TEXT)")
            dest.execute("INSERT INTO disposable VALUES('must disappear after restore')")
            dest.commit()
        manage.restore(safe,restored,acknowledged=True)
        with closing(sqlite3.connect(safe)) as src, closing(sqlite3.connect(restored)) as dst:
            baseline=verify_upgrade.row_fingerprints(src)
            mismatch=verify_upgrade.compare_original(dst,baseline)
            if "disposable" in verify_upgrade.db_tables(dst):
                mismatch.append("Disaster restore left temporary data behind")
            result["backup_restore"]={"passed":not mismatch and manage.verify(restored),
                                        "restored_table_count":len(baseline),
                                        "restored_row_count":sum(x["count"] for x in baseline.values()),
                                        "mismatches":mismatch}
    result["database_acceptance_passed"]=bool(result["migration"].get("ok")
                                          and result["backup_restore"].get("passed"))
    # A successful synthetic/real-database rehearsal does not constitute deployment sign-off.
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",required=True,help="Path to an authorized, preferably copied database")
    parser.add_argument("--report",type=Path,help="Write redacted JSON report")
    args=parser.parse_args()
    try:
        report=run(args.database)
        data=json.dumps(report,indent=2)
        if args.report:
            args.report.parent.mkdir(parents=True,exist_ok=True)
            args.report.write_text(data+"\\n")
        print(data)
        return 0 if report["database_acceptance_passed"] else 1
    except Exception as exc:
        print(json.dumps({"ok":False,"error":type(exc).__name__+"; "+str(exc)}))
        return 1

if __name__=="__main__":
    raise SystemExit(main())
