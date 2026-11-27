# TaskAFDY local backup, verification, and recovery

TaskAFDY stores account, role, forms, Work Items, Tasks, Invoice, attachment,
and automation data together in **SQLite**. Backups contain sensitive
information and should be kept encrypted in an access-controlled location.

## Back up (online)

- Windows: double-click `backup-windows.bat`
- macOS/Linux: `sh backup-mac-linux.sh`
- CLI: `python manage.py backup --output backups/taskafdy-manual.sqlite3`

The backup uses SQLite’s online backup API, writes a private file, refuses
to overwrite an existing backup, and checks `integrity_check`, foreign keys,
and the expected tables before reporting success. Online backup may run
while the local app is open.

### Verify a backup

```bash
python manage.py verify --file backups/taskafdy-manual.sqlite3
```

### Restore (OFFLINE)

1. Close TaskAFDY on the computer and stop any Docker container serving it.
2. Choose a **verified** backup.
3. In the project folder, run:
   ```bash
   python manage.py restore --input backups/taskafdy-manual.sqlite3 --server-stopped
   ```
4. TaskAFDY first preserves the previous database under `backups/before-restore-*`
   and then atomically replaces the destination.
5. Restart TaskAFDY and verify Work Items, a test form response and an invoice.

The `--server-stopped` switch is an operator acknowledgement: the restore
tool cannot forcibly terminate a running server. Restoring while the server
is using the file can cause data loss and is **not supported**.

Even if the local database is corrupted, a safe copy of the damaged bytes is
preserved and a valid backup can be restored.

### Upgrade from v3.9.x

Do not overwrite an old installation in place. Copy the old `data/` folder
after stopping the server; retain a separate offline backup. Database schema
migrations are additive but cannot substitute for a recovery plan.

### Recommended operator policy

Back up daily while the app is in use, and separately before upgrades;
keep one encrypted copy on a different drive, verify restores periodically,
and retain snapshots appropriate for your business. **Automatic off-device
backup scheduling is not installed by default**; use your OS scheduler if
you need it.
