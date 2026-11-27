#!/usr/bin/env python3
"""Report completeness of TaskAFDY F01-F14 operator evidence, never auto-certify."""
import argparse, hashlib, json, os
from pathlib import Path

def sha256_file(path):
    h=hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda:source.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()

def check(template, evidence_root):
    review=json.loads(Path(template).read_text())
    root=Path(evidence_root).resolve(strict=True)
    if not root.is_dir():raise ValueError("Evidence root must be a directory")
    statuses={}
    for i in range(1,15):
        id=f"F{i:02d}"
        row=review["findings"].get(id)
        if not isinstance(row,dict):
            statuses[id]={"status":"MISSING_RECORD"}
            continue
        receipt=[]
        for path in row.get("evidence_files",[]):
            if not isinstance(path,str) or path.startswith("/") or "\\" in path:
                receipt.append({"status":"REJECTED_PATH"})
                continue
            resolved=(root/path).resolve()
            if not resolved.is_relative_to(root) or not resolved.is_file() or resolved.is_symlink():
                receipt.append({"status":"REJECTED_PATH"})
                continue
            if resolved.stat().st_size==0:
                receipt.append({"status":"EMPTY_FILE"})
                continue
            receipt.append({"status":"FILE_PRESENT_UNVERIFIED","sha256":sha256_file(resolved),
                           "size_bytes":resolved.stat().st_size})
        decision=row.get("decision","OPEN")
        if decision not in ("OPEN","IN_REVIEW","ACCEPTED_WITH_EVIDENCE","DEFERRED_WITH_SIGNED_RISK"):
            decision="INVALID"
        has_receipts=bool(receipt) and all(x["status"]=="FILE_PRESENT_UNVERIFIED" for x in receipt)
        approved=bool(row.get("reviewer_name_or_role") and row.get("review_date_utc")
                      and row.get("approver_name_or_role") and row.get("approval_date_utc")
                      and row.get("observable_result"))
        valid_review=(decision in ("ACCEPTED_WITH_EVIDENCE","DEFERRED_WITH_SIGNED_RISK")
                      and has_receipts and approved)
        # This reports recorded operator approval only; signatures and file contents
        # are not independently verified. Never implies production signoff.
        statuses[id]={"status":"OPERATOR_RECORDED_REVIEW_READY" if valid_review else "OPEN",
                      "decision_recorded":decision,
                      "evidence_file_count":len(receipt),
                      "evidence_receipts":receipt,
                      "human_authenticity_verified":False}
    return {"production_signoff":False,"independent_certification":False,
            "findings":statuses,
            "review_ready_count":sum(x["status"]=="OPERATOR_RECORDED_REVIEW_READY" for x in statuses.values()),
            "notice":"Report checks evidence receipt presence and record completeness; does not validate approval authenticity, assess content or certify the deployment."}
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--review",required=True)
    a.add_argument("--evidence-dir",required=True)
    a.add_argument("--report",required=True)
    args=a.parse_args()
    try:
        r=check(args.review,args.evidence_dir)
        out=Path(args.report);out.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(r,f,indent=2);f.write("\n")
        print(json.dumps({"report_written":True,"review_ready_count":r["review_ready_count"],
                          "production_signoff":False}))
        return 0
    except Exception as e:
        print(json.dumps({"report_written":False,"error_type":type(e).__name__}))
        return 2
if __name__=="__main__":
    raise SystemExit(main())
