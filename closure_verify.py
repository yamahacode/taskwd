#!/usr/bin/env python3
"""TaskAFDY production closure evidence aggregator (never self-certifies production).

All database checks operate on a read-only input and temporary staging copies.
Use a BACKUP of your actual database, not the running production file.
Untrusted reports are receipts for human review, not security certifications.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import acceptance_v51
import ops_monitor


def _evidence(path,kind):
    path=Path(path).expanduser().resolve(strict=True)
    if not path.is_file():raise ValueError("Evidence must be a regular file")
    size=path.stat().st_size
    if size>10*1024*1024:raise ValueError("Evidence file exceeds 10MB")
    blob=path.read_bytes()
    evidence={"provided":True,"sha256":hashlib.sha256(blob).hexdigest(),
              "size_bytes":size,"classification":"Unverified operator-supplied evidence"}
    if kind=="browser":
        try:
            doc=json.loads(blob)
            evidence["native_test_report_valid"]=(
                isinstance(doc,dict) and doc.get("ok") is True and
                doc.get("run")=="native localhost browser" and
                isinstance(doc.get("checks"),list) and
                {"signup","Work Board drag-and-drop","Form Builder drag-and-drop"}
                .issubset(set(doc["checks"])))
        except (ValueError,TypeError):
            evidence["native_test_report_valid"]=False
    return evidence


def run(database=None,backup_dir=None,browser_report=None,m365_report=None,security_report=None):
    gates={
        "actual_database":{"state":"blocked","reason":"No owner-authorized historical database backup supplied"},
        "backup_restoration":{"state":"blocked","reason":"No actual backup recovery evidence"},
        "installed_browser":{"state":"blocked","reason":"Native target-device browser evidence unavailable"},
        "live_microsoft_365":{"state":"blocked","reason":"No authorized tenant round-trip evidence"},
        "independent_security":{"state":"blocked","reason":"Independent assessor sign-off is not available"},
        "operational_monitoring":{"state":"blocked","reason":"Local operational checks and alert routing pending"},
    }
    output={"version":"5.1.1","production_signoff":False,"gates":gates,
            "scope":"Automated closure preparation, not a production certificate"}
    if database is not None:
        try:
            db=Path(database).expanduser().resolve(strict=True)
            # The hash of the supplied bytes is a repeatable receipt; read-only
            # backup/migration checks are performed by acceptance_v51.
            with db.open("rb") as f:
                original_digest=hashlib.file_digest(f,"sha256").hexdigest()
            result=acceptance_v51.run(db)
            output["database_rehearsal"]=result
            with db.open("rb") as f:
                post_hash=hashlib.file_digest(f,"sha256").hexdigest()
            unchanged=original_digest==post_hash
            result["source_unchanged"]=unchanged
            result["source_sha256"]=original_digest
            # Non-sensitive business inventory for data-owner comparison.
            # Blob length validation detects truncated attachments in the
            # supplied copy; row hashing also covers the complete blob bytes.
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
                tables={row[0] for row in c.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                keys=("workspaces","tasks","invoices","forms","form_submissions",
                      "form_uploads","workflows","workflow_versions","workflow_runs")
                counts={key:c.execute(f'SELECT COUNT(*) FROM "{key}"').fetchone()[0]
                        for key in keys if key in tables}
                corrupted_uploads=(c.execute(
                    "SELECT COUNT(*) FROM form_uploads WHERE file_size!=length(blob)").fetchone()[0]
                    if "form_uploads" in tables else None)
            output["historical_inventory"]={"counts":counts,
                  "attachment_length_mismatches":corrupted_uploads,
                  "note":"Counts only; compare business samples manually before signing off."}
            if corrupted_uploads:
                result["database_acceptance_passed"]=False
                result["attachment_length_check"]="failed"
            if result["database_acceptance_passed"] and unchanged:
                gates["actual_database"]={"state":"awaiting_owner_review",
                    "reason":"Rehearsal passed; owner must verify backup provenance and historical business samples"}
                gates["backup_restoration"]={"state":"awaiting_device_restore",
                    "reason":"Temporary restore passed; separate-device encrypted backup recovery remains unverified"}
            else:
                gates["actual_database"]={"state":"failed","reason":"Migration or source-preservation check failed"}
                gates["backup_restoration"]={"state":"failed","reason":"Temporary restore did not pass all checks"}
            try:
                monitor=ops_monitor.run(db,backup_dir=backup_dir)
                output["local_monitoring"]=monitor
                if monitor["status"]=="healthy":
                    gates["operational_monitoring"]={"state":"awaiting_alert_drill",
                        "reason":"Local health and backup checks healthy; independent alert delivery not demonstrated"}
                else:
                    gates["operational_monitoring"]={"state":"needs_attention",
                        "reason":"Local monitoring reports warnings; see local_monitoring"}
            except (ValueError,OSError) as exc:
                output["local_monitoring"]={"status":"error","error_type":type(exc).__name__}
        except Exception as exc:
            # Don't dump internal paths or employee data into closure reports.
            output["database_rehearsal"]={"passed":False,"error_type":type(exc).__name__}
            gates["actual_database"]={"state":"failed","reason":"Migration/recovery inspection did not complete"}
    evidence={}
    for kind,path in (("browser",browser_report),("microsoft_365",m365_report),("security",security_report)):
        if path is not None:
            try:evidence[kind]=_evidence(path,kind)
            except (ValueError,OSError) as exc:
                evidence[kind]={"provided":False,"error_type":type(exc).__name__}
    if evidence:output["evidence_receipts"]=evidence
    if evidence.get("browser",{}).get("native_test_report_valid"):
        gates["installed_browser"]={"state":"awaiting_device_review",
             "reason":"Native-browser report supplied; requires verification on actual installed device"}
    if evidence.get("microsoft_365",{}).get("provided"):
        gates["live_microsoft_365"]={"state":"awaiting_tenant_review",
             "reason":"Integration evidence supplied; verify real tenant identity, round trips, permissions and errors"}
    if evidence.get("security",{}).get("provided"):
        gates["independent_security"]={"state":"awaiting_assessor_review",
             "reason":"Assessment file supplied; independent scope and findings must be reviewed and approved"}
    output["remaining_gates"]=sum(gate["state"] not in ("passed",) for gate in gates.values())
    output["next_action"]="Review gate states and collect real-environment evidence; do not deploy to production based on this report alone."
    return output


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",type=Path,help="Authorized copy of historical SQLite database")
    parser.add_argument("--backup-directory",type=Path,help="Directory containing independent database backups")
    parser.add_argument("--browser-report",type=Path,help="JSON output from native Playwright browser test")
    parser.add_argument("--m365-report",type=Path,help="Redacted evidence of real Graph List and Excel round trips")
    parser.add_argument("--security-report",type=Path,help="Independent assessor's signed/approved findings report")
    parser.add_argument("--report",type=Path,help="Write redacted closure status JSON (mode 0600)")
    args=parser.parse_args(argv)
    data=run(args.database,args.backup_directory,args.browser_report,args.m365_report,args.security_report)
    output=json.dumps(data,indent=2,sort_keys=True)
    print(output)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(args.report,os.O_CREAT|os.O_TRUNC|os.O_WRONLY,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as f:f.write(output+"\n")
    # It is intentional that no self-attested or synthetic run can authorize production.
    return 2 if not data["production_signoff"] else 0

if __name__=="__main__":
    raise SystemExit(main())
