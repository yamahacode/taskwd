"""Append-only database guards and offline integrity check for TaskAFDY audit records.

Triggers prevent normal application SQL from modifying audit/version history.
A privileged user who can alter the SQLite file or drop triggers remains outside
the protection boundary; retain protected off-device backups for independent proof.
"""
import sqlite3
import re

GUARDED_TABLES=("workflow_runs","workflow_run_links","workflow_versions","governance_audit")
def schema(c):
    for table in GUARDED_TABLES:
        # Static internal identifiers, not user input.
        for operation in ("UPDATE","DELETE"):
            c.execute(f"""CREATE TRIGGER IF NOT EXISTS protect_{table}_{operation.lower()}
                BEFORE {operation} ON {table}
                BEGIN SELECT RAISE(ABORT, 'Historical audit records are immutable'); END""")

def verify(c):
    issues=[]
    integrity=c.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity!="ok":
        issues.append("SQLite integrity_check: "+str(integrity))
    fk=list(c.execute("PRAGMA foreign_key_check"))
    if fk:issues.append(f"Foreign key violations: {len(fk)}")
    for table in GUARDED_TABLES:
        for operation in ("update","delete"):
            name=f"protect_{table}_{operation}"
            row=c.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?",
                          (name,)).fetchone()
            if row is None:
                issues.append("Missing audit guard: "+name)
                continue
            # A trigger with the right name but an inert body is not a guard.
            # Ignore only SQLite's formatting and IF NOT EXISTS decoration.
            expected=(f"CREATE TRIGGER protect_{table}_{operation} "
                      f"BEFORE {operation} ON {table} "
                      "BEGIN SELECT RAISE(ABORT, 'Historical audit records are immutable'); END")
            normalized=lambda sql: re.sub(r"\s+"," ",re.sub(r"(?i)\bIF NOT EXISTS\b","",sql)).strip().lower()
            if normalized(row[0])!=normalized(expected):
                issues.append("Modified audit guard: "+name)
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='form_submission_sync_revisions'").fetchone():
        # Form corrections must remain append-only, including after migrations.
        for operation in ("update","delete"):
            name="guard_form_sync_revision_"+operation
            row=c.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?",(name,)).fetchone()
            expected=(f"CREATE TRIGGER {name} BEFORE {operation.upper()} "
                      "ON form_submission_sync_revisions BEGIN "
                      "SELECT RAISE(ABORT,'Form submission revisions are append only'); END")
            if row is None:
                issues.append("Missing submission revision guard: "+name)
            else:
                normalized=lambda sql: re.sub(r"\s+","",re.sub(r"(?i)\bIF NOT EXISTS\b","",sql)).lower()
                if normalized(row[0])!=normalized(expected):
                    issues.append("Modified submission revision guard: "+name)
    return {"ok":not issues,"issues":issues}
