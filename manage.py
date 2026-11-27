#!/usr/bin/env python3
"""TaskAFDY local SQLite backup/restore/verify. No third-party dependencies.

Stop the server before restore. Backups contain private workspace data,
including form responses, invoice details and file attachments.
"""
import argparse
import os
import shutil
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

BASE=Path(__file__).resolve().parent
DEFAULT_DB=Path(os.environ.get("TASKAFDY_DB",str(BASE/"data"/"taskafdy.sqlite3"))).expanduser()
REQUIRED={"users","workspaces","members","tasks","invoices","workflows","forms","form_submissions","form_uploads","form_connections"}

def verify(path):
    if not path.is_file():
        raise ValueError(f"Database file not found: {path}")
    # Read-only connection: verify without creating/migrating anything.
    with closing(sqlite3.connect("file:"+str(path.absolute())+"?mode=ro",uri=True,timeout=10)) as conn:
        status=conn.execute("PRAGMA integrity_check").fetchone()[0]
        if status!="ok": raise ValueError("SQLite integrity check failed: "+status)
        keys={x[0] for x in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing=REQUIRED-keys
        if missing: raise ValueError("Not a complete TaskAFDY database: "+", ".join(sorted(missing)))
        errors=list(conn.execute("PRAGMA foreign_key_check"))
        if errors: raise ValueError(f"Foreign key violations found: {len(errors)}")
    return True

def snapshot(source,target):
    source=Path(source).expanduser()
    target=Path(target).expanduser()
    if not source.is_file(): raise ValueError("Source database not found")
    if source.resolve()==target.resolve(): raise ValueError("Backup destination must differ from source")
    target.parent.mkdir(parents=True,exist_ok=True)
    # Fail rather than overwrite old backups.
    fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(str(source),timeout=15)) as inp:
            with closing(sqlite3.connect(str(target),timeout=15)) as out:
                inp.backup(out)
                # Complete all WAL writes and store backups as self-contained DB files.
                out.commit()
                out.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                out.execute("PRAGMA journal_mode=DELETE")
                out.commit()
        verify(target)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target

def restore(source,dest,acknowledged):
    if not acknowledged: raise ValueError("Pass --server-stopped to acknowledge the server is not running")
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    verify(source)
    if source.resolve()==dest.resolve():raise ValueError("Source and destination are the same file")
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        folder=dest.parent/"backups"
        folder.mkdir(parents=True, exist_ok=True)
        stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        safety=folder/("before-restore-"+stamp+".sqlite3")
        try:
            snapshot(dest,safety)
        except (ValueError,sqlite3.Error):
            # A damaged destination must not block recovery of a valid backup.
            # Preserve the existing bytes for forensics before overwriting.
            # Use exclusive creation and private permissions, including on Windows.
            fd=os.open(safety,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            with os.fdopen(fd,"wb") as preserved, open(dest,"rb") as corrupted:
                shutil.copyfileobj(corrupted,preserved)
            print("Safety copy of damaged database:",safety)
        else:
            print("Safety backup:",safety)
    temp=dest.with_suffix(dest.suffix+".restoring")
    if temp.exists():raise ValueError(f"Temporary restore file already exists: {temp}")
    try:
        snapshot(source,temp)
        # Ensure stale WAL/shm state from a previously stopped server cannot affect the restore.
        for suffix in ("-wal","-shm"):
            Path(str(dest)+suffix).unlink(missing_ok=True)
        os.replace(temp,dest)
        if os.name!="nt":os.chmod(dest,0o600)
    finally:
        temp.unlink(missing_ok=True)
    return dest

def main(argv=None):
    parser=argparse.ArgumentParser(description="Back up, verify, or restore the local TaskAFDY SQLite database")
    sub=parser.add_subparsers(dest="action",required=True)
    b=sub.add_parser("backup",help="Create a consistent, private SQLite backup")
    b.add_argument("--output",required=True,type=Path)
    v=sub.add_parser("verify",help="Check integrity, FKs and schema")
    v.add_argument("--file",required=True,type=Path)
    r=sub.add_parser("restore",help="Restore offline; automatically backs up current database")
    r.add_argument("--input",required=True,type=Path)
    r.add_argument("--server-stopped",action="store_true")
    args=parser.parse_args(argv)
    try:
        if args.action=="backup":
            print("Backup created:",snapshot(DEFAULT_DB,args.output))
        elif args.action=="verify":
            verify(args.file);print("Database verified:",args.file)
        elif args.action=="restore":
            print("Restored:",restore(args.input,DEFAULT_DB,args.server_stopped))
    except (ValueError,sqlite3.Error,OSError) as exc:
        print("Error:",exc,file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":sys.exit(main())
