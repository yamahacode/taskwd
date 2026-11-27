#!/usr/bin/env python3
"""Owner-provisioned historical SQLite acceptance; never modify supplied backup.

Run only on a dedicated access-controlled runner with an approved, consistent
and sanitized snapshot. Report contains no paths, business values, row counts
or credentials. Green engineering checks never imply production sign-off.
"""
import argparse
import os
import sys
from contextlib import redirect_stdout, redirect_stderr
import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

# Direct invocation sets sys.path[0] to tests/, but acceptance_v51 is at repo root.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

HISTORICAL_TABLES = (
    "form_submissions", "workflow_runs", "workflow_versions",
    "process_instances", "process_events", "audit_events", "activity",
)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def within(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def validate_source(path, workspace, expected_sha256):
    source = Path(path).expanduser().resolve(strict=True)
    checkout = Path(workspace).resolve(strict=True)
    if not source.is_file() or within(source, checkout):
        raise ValueError("Unsafe or missing snapshot location")
    if source.suffix.lower() not in (".sqlite3", ".sqlite", ".db"):
        raise ValueError("Snapshot must be a SQLite file")
    # A standalone approved backup must not incorporate unverified WAL transactions.
    for suffix in ("-wal", "-shm", "-journal"):
        if Path(str(source) + suffix).exists():
            raise ValueError("Snapshot has an unapproved SQLite sidecar")
    if len(expected_sha256) != 64 or any(c not in "0123456789abcdef" for c in expected_sha256.lower()):
        raise ValueError("A valid expected SHA-256 digest is required")
    if digest(source) != expected_sha256.lower():
        raise ValueError("Snapshot SHA-256 did not match the approved digest")
    return source


def inventory(source):
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity check failed")
        names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"users", "workspaces", "tasks"}.issubset(names):
            raise ValueError("Snapshot lacks the required operational schema")
        present = {}
        for name in HISTORICAL_TABLES:
            if name in names:
                present[name] = db.execute('SELECT COUNT(*) FROM "' + name + '"').fetchone()[0] > 0
            else:
                present[name] = False
        any_business_data = any(
            db.execute('SELECT 1 FROM "' + name + '" LIMIT 1').fetchone()
            for name in ("tasks", "workspaces")
        )
        return {
            "history_domains_present": [k for k, v in present.items() if v],
            "history_domains_missing": [k for k, v in present.items() if not v],
            "has_business_data": bool(any_business_data),
        }


def execute(source, expected_sha256, workspace, rehearsal=None):
    result = {
        "classification": "OWNER_REVIEW_REQUIRED", "source_unchanged": False,
        "sha256_matched": False, "migration_rehearsal_passed": False,
        "temporary_restore_passed": False, "real_history_coverage": False,
        "status": "BLOCKED", "data_values_recorded": False,
    }
    try:
        source = validate_source(source, workspace, expected_sha256)
        result["sha256_matched"] = True
        baseline = digest(source)
        result.update(inventory(source))
        # Reject sidecars created after the initial validation, before staging.
        validate_source(source, workspace, expected_sha256)
        with tempfile.TemporaryDirectory(prefix="taskafdy-rc-db-") as tmp:
            stage = Path(tmp) / "stage.sqlite3"
            with closing(sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True)) as src, closing(sqlite3.connect(stage)) as dst:
                src.backup(dst)
            if rehearsal is None:
                import acceptance_v51
                rehearsal = acceptance_v51.run
            # Existing migration/restore utilities print paths; never expose them in CI logs.
            with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
                evidence = rehearsal(stage)
            result["migration_rehearsal_passed"] = evidence.get("migration", {}).get("ok") is True
            result["temporary_restore_passed"] = evidence.get("backup_restore", {}).get("passed") is True
        result["source_unchanged"] = digest(source) == baseline
        result["real_history_coverage"] = bool(result["history_domains_present"])
        if all(result[k] for k in (
            "sha256_matched", "source_unchanged", "migration_rehearsal_passed",
            "temporary_restore_passed", "real_history_coverage", "has_business_data"
        )):
            result["status"] = "AWAITING_OWNER_REVIEW"
        else:
            result["status"] = "BLOCKED_INCOMPLETE_EVIDENCE"
    except Exception as exc:
        # Do not expose exception text; it may contain sensitive paths or values.
        result["failure_type"] = type(exc).__name__
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    # Exclusive creation prevents replacing the database, receipts or link aliases.
    try:
        report = Path(args.report).expanduser().absolute()
        report.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(report, flags, 0o600)
    except (OSError, ValueError):
        print("Historical snapshot gate: BLOCKED_REPORT_DESTINATION")
        return 1
    try:
        result = execute(args.database, args.sha256, args.workspace)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    except Exception:
        print("Historical snapshot gate: BLOCKED_REPORT_WRITE")
        return 1
    print("Historical snapshot gate: " + result["status"])
    return 0 if result["status"] == "AWAITING_OWNER_REVIEW" else 1

if __name__ == "__main__":
    raise SystemExit(main())
