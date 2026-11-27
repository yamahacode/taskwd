#!/usr/bin/env python3
"""Read-only local operations and backup readiness probe.

Designed for an OS scheduler. This does not contact remote integrations, certify
security, or modify the database. Exit 2 when warnings need attention.
"""
import argparse
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import manage
import audit_integrity
import ops_health


def run(database, backup_dir=None, max_backup_age_hours=24):
    db=Path(database).expanduser().resolve(strict=True)
    if not 1 <= max_backup_age_hours <= 24*365:
        raise ValueError("Backup age threshold must be between 1 hour and 1 year")
    # Verification deliberately opens the supplied database in read-only mode.
    manage.verify(db)
    result={"status":"healthy","database_integrity":True,
            "backup":{"status":"not_configured"},
            "local_operations":{"status":"not_checked"},
            "warnings":[],
            "scope":"Local read-only health and backup inspection; remote services are not tested."}
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row
        try:
            integrity=audit_integrity.verify(c)
            if not integrity["ok"]:
                result["warnings"].append("Audit integrity protections need review")
            workspaces=[row[0] for row in c.execute("SELECT id FROM workspaces ORDER BY id")]
            warnings=[]
            per_workspace=[]
            for wid in workspaces:
                health=ops_health.snapshot(c,wid)
                per_workspace.append({"workspace_id":wid,"status":health["status"],
                                      "warnings":health["warnings"],
                                      "workflow_jobs":health["workflow_jobs"],
                                      "integration_failures":health["integration_failures"]})
                warnings.extend(health["warnings"])
            result["local_operations"]={"status":"healthy" if not warnings else "attention",
                                          "workspace_count":len(workspaces),
                                          "workspaces":per_workspace}
            result["warnings"].extend(sorted(set(warnings)))
        except sqlite3.OperationalError as exc:
            # A missing table is an expected pre-migration case. Other SQL
            # errors must not be mislabeled as an old schema.
            if "no such table" in str(exc).lower():
                result["local_operations"]={"status":"schema_upgrade_required"}
                result["warnings"].append("Local operations tables require a version upgrade")
            else:
                result["local_operations"]={"status":"error",
                                            "error_type":type(exc).__name__}
                result["warnings"].append("Local operations check failed")
    if backup_dir is not None:
        directory=Path(backup_dir).expanduser()
        inspected=0
        failures=0
        available=[]
        if directory.is_dir():
            for file in sorted(directory.glob("*.sqlite3"),key=lambda f:f.stat().st_mtime,reverse=True):
                if file.is_symlink() or not file.is_file() or file.resolve()==db:
                    continue
                inspected+=1
                try:
                    manage.verify(file)
                    available.append(file)
                    break
                except (OSError,ValueError,sqlite3.Error):
                    failures+=1
        if available:
            age=max(0,(time.time()-available[0].stat().st_mtime)/3600)
            state=("healthy" if age<=max_backup_age_hours else "stale")
            if failures and state=="healthy":
                state="degraded"
            result["backup"]={"status":state,"age_hours":round(age,2),
                               "threshold_hours":max_backup_age_hours,
                               "invalid_count":failures,
                               "valid_backup_found":True,
                               "recovery_test":"Integrity only; full restoration on a second device remains required."}
            if state=="stale":result["warnings"].append("No recent valid backup available")
            if failures:result["warnings"].append("Some backup files are invalid")
        else:
            result["backup"]={"status":"invalid" if inspected else "missing",
                               "valid_backup_found":False,"inspected":inspected,
                               "invalid_count":failures}
            result["warnings"].append("No valid backup available")
    else:
        result["warnings"].append("Backup directory not configured; recovery readiness unverified")
    if result["warnings"]:
        result["status"]="attention"
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",type=Path,required=True)
    parser.add_argument("--backup-directory",type=Path)
    parser.add_argument("--max-backup-age-hours",type=float,default=24)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args(argv)
    try:
        data=run(args.database,args.backup_directory,args.max_backup_age_hours)
    except (ValueError,OSError,sqlite3.Error) as exc:
        data={"status":"error","warnings":["Local monitoring failed"],"error_type":type(exc).__name__,
              "scope":"Local health probe failed"}
    output=json.dumps(data,indent=2,sort_keys=True)
    print(output)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(args.report,os.O_CREAT|os.O_TRUNC|os.O_WRONLY,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as file:file.write(output+"\n")
    return 0 if data["status"]=="healthy" else 2

if __name__=="__main__":
    raise SystemExit(main())
