# TaskAFDY Studio v5.1.2 — Quick Start (Local/Staging)

**This is a staging build.** Its automated regression tests and migration fixture tests do not replace production acceptance of your real database, installed computer or Microsoft 365 tenant.

1. **Install Python 3.10+** on the host computer. Core local operation uses Python's standard library; internet access is not required once installed.
2. **Extract the ZIP to a private, writable directory.** Do not run directly inside an archive.
3. **New installation:** leave `data/` empty, then start TaskAFDY with `start-windows.bat`, `Start TaskAFDY.command` (macOS), `sh start-mac-linux.sh` (Linux), or `python launch.py`.
4. Open the local address printed by the launcher, usually `http://127.0.0.1:8000`, and create/sign in to your local account. Keep the Python server running.
5. **Existing installation:** back up your *original* database first, retain the old source, run the rehearsal on a verified backup and test v5.1.2 in a separate staging folder. Never point staging and live at the same database.
6. Admins can open **Data Setup** for collections and the new **Help & Documentation** navigation page for in-app usage, backup, recovery and troubleshooting.
7. Before switching any production installation, run native browser acceptance, owner-approved historical data comparison, second-device recovery, live tenant sync and independent security review.

**Create a unique online backup** (from the app folder):
```bash
python manage.py backup --output backups/taskafdy-manual.sqlite3
python manage.py verify --file backups/taskafdy-manual.sqlite3
```
**Restore:** stop the server, then:
```bash
python manage.py restore --input backups/taskafdy-manual.sqlite3 --server-stopped
```

**Read the complete setup guide:** `DATABASE_INSTALL_BACKUP_GUIDE.md`.  
**Application manual:** `APP_USER_MANUAL.md`.  
**Audit and limitations:** `FULL_APP_AUDIT_V5_1_2.md`.  
**Historical acceptance evidence:** `HISTORICAL_DATABASE_ACCEPTANCE.md`.  
**Tests:** `python -m unittest discover -s tests -q`.

Cloud integrations need separate credentials/online connectivity. Browser/PWA assets may be cached offline, but business records require the local Python server to be running.
