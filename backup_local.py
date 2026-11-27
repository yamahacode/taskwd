#!/usr/bin/env python3
"""Create a timestamped, verified SQLite backup in backups/. Safe while the server runs."""
from datetime import datetime, timezone
from pathlib import Path
import sys
from manage import DEFAULT_DB, BASE, snapshot

def main():
    stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    target=BASE/"backups"/f"taskafdy-{stamp}.sqlite3"
    try:
        result=snapshot(DEFAULT_DB,target)
    except (OSError,ValueError) as exc:
        print(f"Backup failed: {exc}",file=sys.stderr)
        return 1
    print(f"Verified private backup: {result}")
    print("Keep an encrypted copy on a different physical disk.")
    return 0

if __name__=="__main__":
    sys.exit(main())
