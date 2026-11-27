#!/usr/bin/env python3
"""TaskAFDY acceptance evidence runner.

Read-only source: never opens the supplied DB for writing, migrates only temporary
copies via the app's own acceptance_v51 utility, and starts native browser testing
against a completely separate throwaway database.

This is a test/evidence tool, never a production sign-off.
"""
import argparse
import datetime as dt
import hashlib
import importlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

def sha256_file(path):
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for buf in iter(lambda:stream.read(1024*1024),b""):
            h.update(buf)
    return h.hexdigest()

def safe_write_json(path,record):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.suffix.lower()!=".json":
        raise ValueError("Evidence report must have a .json extension")
    # Never truncate existing evidence or a database accidentally passed as --report.
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as file:
        json.dump(record,file,indent=2,sort_keys=True)
        file.write("\n")

def run(app_dir,db=None,backup_dir=None,run_browser=False,run_suite=False,confirmed_copy=False):
    app=Path(app_dir).expanduser().resolve(strict=True)
    for name in ("server.py","acceptance_v51.py","manage.py","ops_monitor.py",
                 "tests/browser_native_acceptance_v481.py"):
        if not (app/name).is_file():
            raise ValueError("Not a valid TaskAFDY v5.1.2 app directory (missing required module)")
    report={
      "application_baseline":"TaskAFDY Studio v5.1.2",
      "timestamp_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
      "production_signoff":False,
      "closure_status":"OPEN: external human and live-environment approvals required",
      "scope":"Non-destructive automated checks only; no live Microsoft 365 or security certification",
      "checks":{}
    }
    if db is not None:
        if not confirmed_copy:
            raise ValueError("Database checks require --confirm-backup-copy. Never point this at the live database.")
        unresolved=Path(db).expanduser()
        if unresolved.is_symlink():
            raise ValueError("Symlink database sources are not accepted")
        source=unresolved.resolve(strict=True)
        if not source.is_file():
            raise ValueError("Database backup must be a regular non-symlink file")
        # Reject the app's default live DB and any explicitly configured live DB.
        # samefile also catches hard-links and differently spelled paths.
        active_candidates=[app/"data"/"taskafdy.sqlite3"]
        configured=os.environ.get("TASKAFDY_DB")
        if configured:
            active_candidates.extend([Path(configured).expanduser(),
                                      app/Path(configured).expanduser()])
        for live in active_candidates:
            try:
                if live.is_file() and os.path.samefile(source,live):
                    raise ValueError("Refusing active database; create a separate verified backup first")
            except FileNotFoundError:
                pass
        # A standalone backup should not rely on uncheckpointed WAL sidecars.
        if any(Path(str(source)+suffix).exists() for suffix in ("-wal","-shm")):
            raise ValueError("Database has WAL sidecars; create a consistent backup with manage.py first")
        with source.open("rb") as stream:
            if stream.read(16)!=b"SQLite format 3\x00":
                raise ValueError("Backup is not a recognized SQLite file")
        original=sha256_file(source)
        # Strict read-only input. All acceptance/migration operations use a
        # throwaway snapshot; the original path is never passed to app utilities.
        with tempfile.TemporaryDirectory(prefix="taskafdy-safe-acceptance-") as temp_dir:
            staged=Path(temp_dir)/"supplied-backup-copy.sqlite3"
            with closing(sqlite3.connect(source.as_uri()+"?mode=ro&immutable=1",
                                         uri=True,timeout=15)) as readonly:
                integrity=readonly.execute("PRAGMA integrity_check").fetchone()[0]
                fk_violations=len(list(readonly.execute("PRAGMA foreign_key_check")))
                if integrity!="ok" or fk_violations:
                    raise ValueError("Source backup integrity or foreign-key verification failed")
                with closing(sqlite3.connect(staged)) as scratch:
                    readonly.backup(scratch)
                    scratch.commit()
            sys.path.insert(0,str(app))
            try:
                acceptance=importlib.import_module("acceptance_v51")
                ops_monitor=importlib.import_module("ops_monitor")
                database_result=acceptance.run(staged)
                monitor=ops_monitor.run(staged,backup_dir=Path(backup_dir) if backup_dir else None)
            finally:
                if sys.path[0]==str(app):sys.path.pop(0)
        unchanged=(sha256_file(source)==original)
        report["checks"]["historical_backup_rehearsal"]={
          "status":"PASSED_SAMPLED_TEST" if database_result.get("database_acceptance_passed") and unchanged else "FAILED",
          "input_sha256":original,
          "input_unchanged":unchanged,
          "migration":database_result.get("migration"),
          "backup_restore":database_result.get("backup_restore"),
          "actual_business_data_owner_approved":False,
          "note":"Source backup checks only; requires owner provenance and sampled record/attachment review."
        }
        report["checks"]["local_health"]={
          "status":monitor.get("status","error"),
          "backup":monitor.get("backup",{}),
          "warnings":monitor.get("warnings",[]),
          "note":"Local read-only checks, no production alert delivery or second-device restore."
        }
    else:
        report["checks"]["historical_backup_rehearsal"]={"status":"NOT_RUN","reason":"Owner-authorized historical backup not supplied"}
    if run_browser:
        try:
            p=subprocess.run([sys.executable,str(app/"tests/browser_native_acceptance_v481.py")],
                             cwd=app,capture_output=True,text=True,timeout=150)
            try:
                raw=json.loads(p.stdout.strip())
            except json.JSONDecodeError:
                raw={}
            ok=p.returncode==0 and raw.get("ok") is True and raw.get("run")=="native localhost browser"
            report["checks"]["native_browser_automation"]={
              "status":"PASSED_AUTOMATED_ONLY" if ok else "FAILED_OR_BLOCKED",
              "exit_code":p.returncode,
              "checks":raw.get("checks",[]) if ok else [],
              "error_class":"browser_or_environment_failure" if not ok else None,
              "note":"Must be run on target device and supplemented by manual OS/browser/role/accessibility checks."
            }
        except (OSError,subprocess.TimeoutExpired):
            report["checks"]["native_browser_automation"]={
              "status":"FAILED_OR_BLOCKED","error_class":"launch_failure_or_timeout"}
    else:
        report["checks"]["native_browser_automation"]={
          "status":"NOT_RUN","reason":"Use --run-native-browser on intended installed device"}
    if run_suite:
        try:
            p=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-q"],
                             cwd=app,capture_output=True,text=True,timeout=900)
            found=re.search(r"Ran (\d+) tests? in",p.stdout+"\n"+p.stderr)
            report["checks"]["automated_regression"]={
              "status":"PASSED" if p.returncode==0 else "FAILED",
              "count":int(found.group(1)) if found else None,
              "exit_code":p.returncode,
              "note":"Automated suite coverage does not imply security certification."
            }
        except (OSError,subprocess.TimeoutExpired):
            report["checks"]["automated_regression"]={"status":"FAILED_OR_TIMEOUT"}
    return report

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-dir",required=True,help="Extracted TaskAFDY v5.1.2 application directory")
    parser.add_argument("--database-backup",help="Authorized independent COPY of historical SQLite database")
    parser.add_argument("--confirm-backup-copy",action="store_true",
                        help="Affirm source file is NOT the running database and use was authorized")
    parser.add_argument("--backup-directory",help="Private folder with independently stored verified SQLite backups")
    parser.add_argument("--run-native-browser",action="store_true",
                        help="Run browser test against a throwaway test DB on this device")
    parser.add_argument("--run-regression-suite",action="store_true")
    parser.add_argument("--report",required=True,help="Private output JSON path")
    args=parser.parse_args(argv)
    try:
        if args.database_backup:
            db_path=Path(args.database_backup).expanduser().resolve(strict=True)
            report_path=Path(args.report).expanduser().resolve()
            if report_path==db_path:
                raise ValueError("Evidence report cannot overwrite the database backup")
        report=run(args.app_dir,args.database_backup,args.backup_directory,
                   args.run_native_browser,args.run_regression_suite,args.confirm_backup_copy)
        safe_write_json(args.report,report)
        print(json.dumps({"report_written":True,"production_signoff":False,
                          "check_statuses":{k:v.get("status") for k,v in report["checks"].items()}},indent=2))
        return 0 if all(v.get("status") not in ("FAILED","FAILED_OR_BLOCKED","FAILED_OR_TIMEOUT")
                        for v in report["checks"].values()) else 2
    except Exception as exc:
        print(json.dumps({"report_written":False,"error_type":type(exc).__name__,
                          "production_signoff":False}))
        return 2

if __name__=="__main__":
    raise SystemExit(main())
