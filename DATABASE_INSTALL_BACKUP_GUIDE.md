# TaskAFDY Studio v5.1.2 — Installation, Database Setup, Backup & Recovery

**Audience:** application owner, workspace administrator, and the person responsible for the SQLite database.  
**Release status:** staging; do not switch a live installation until the signed acceptance gates pass.  
**Important:** This application stores personal data (including employee form responses) in SQLite. Keep database files and backup archives private, access-controlled, and encrypted when stored or transported.

## 1. Understand the architecture

TaskAFDY is a local-first Python application. Its browser UI is served by a local Python HTTP server, and business data resides in SQLite. It does **not** need a cloud account for its core functions.

- Application directory: the folder containing `launch.py`, `server.py`, `manage.py`, and `static/`.
- Default database path: `data/taskafdy.sqlite3` relative to the application directory.
- Override database location: set `TASKAFDY_DB` **before launching**. Choose an absolute path on a persistent, access-controlled local drive.
- The browser's Admin → Data Setup manages **logical collections, fields and records**. It intentionally does not grant raw SQL access or permit browser users to switch database-file paths.
- Core tasks, forms, local workflows, invoices and clients can work without the internet **while the local Python server is running**.
- SharePoint / Microsoft Graph, SMTP, and remote webhooks require network connectivity and provider configuration when used.

## 2. Requirements and initial installation

1. Install **Python 3.10 or later** and make sure you can run `python` (Windows) or `python3` (macOS/Linux). TaskAFDY's local Python server uses the standard library.
2. Download and extract the entire TaskAFDY ZIP to a persistent writable directory, for example `C:\TaskAFDY\app` (Windows) or `~/TaskAFDY/app` (macOS/Linux). **Do not run it inside the ZIP or a temporary downloads folder.**
3. Keep this directory private. Do not place `data/`, backups, or files containing credentials in a public web directory, synced public folder, or shared repository.
4. **Windows:** double-click `start-windows.bat`, or from a terminal in the extracted directory run `py -3 launch.py`.
5. **macOS:** run `Start TaskAFDY.command` or `sh start-mac-linux.sh`; **Linux:** run `sh start-mac-linux.sh`. Alternatively run `python3 launch.py`.
6. The launcher prints the local address, usually `http://127.0.0.1:8000`. Keep the terminal/server running, open the address, and create or sign in to your local account.
7. Verify that you can create a sample Work Item, task, and form submission, then view them again after restarting the server.
8. Keep the old app and its database unchanged until the new staging copy passes acceptance.

### Choosing a permanent database location

The *default* is `<app folder>/data/taskafdy.sqlite3`. For custom storage, set the environment variable before starting TaskAFDY.

Windows PowerShell **for the current terminal only**:
```powershell
$env:TASKAFDY_DB = 'D:\PrivateTaskAFDYData\taskafdy.sqlite3'
py -3 launch.py
```

macOS/Linux **for the current terminal only**:
```bash
export TASKAFDY_DB="$HOME/private-taskafdy-data/taskafdy.sqlite3"
python3 launch.py
```

Create the private directory first. **If you change the path, the server sees a different database.** It does not automatically copy records from the previous path. Do not confuse a new empty database with successful migration. For persistent configuration, set the variable in your launch/service configuration rather than relying on a one-time shell.

## 3. Configure business data from Admin → Data Setup

1. Sign in as an owner or administrator and open **Admin → Data Setup**.
2. Choose **New page or form**. Decide whether to create a custom page (records stored in a typed logical collection) or a draft internal form (responses stored in the forms submission engine).
3. Name the resource; add columns/fields, data types, required rules, choices, validation, linked collections, and visibility/access options.
4. Save and review the draft; only publish or enable it when validated.
5. If necessary, configure a related workflow, data source mapping, or SharePoint/Excel synchronization. Keep external sync disabled until it is tested on a dedicated test collection.
6. Test with a sample record. Add optional fields to existing collections; avoid destructive changes to populated fields.

**Database note:** Custom collections are *logical* typed tables backed by JSON data stored inside SQLite; the admin wizard does not create unrestricted physical tables or permit arbitrary SQL. Avoid manual edits with a database browser on a live instance.

## 4. Create a consistent backup

Backups contain personal and business information. Use unique filenames and store a separate encrypted/off-device copy. The built-in tool uses the SQLite online backup API, so a backup can be made while the local server is active.

Windows (PowerShell, from the app directory):
```powershell
py -3 manage.py backup --output 'backups\taskafdy-before-upgrade-2026-11-18.sqlite3'
py -3 manage.py verify --file 'backups\taskafdy-before-upgrade-2026-11-18.sqlite3'
```

macOS/Linux:
```bash
python3 manage.py backup --output backups/taskafdy-before-upgrade-2026-11-18.sqlite3
python3 manage.py verify --file backups/taskafdy-before-upgrade-2026-11-18.sqlite3
```

Or use `backup-windows.bat` / `sh backup-mac-linux.sh`. The built-in backup command **refuses to overwrite** an existing backup. If the suggested filename already exists, use a different name.

Make a second copy to encrypted removable storage or a protected off-device location. For routine use, schedule backups with your OS scheduler; there is **no bundled always-on backup scheduling or automatic alert delivery service**.

## 5. Restore a backup (server MUST be stopped)

1. Confirm that the backup is from the intended workspace/installation and has passed `manage.py verify`.
2. Stop TaskAFDY (close the launcher terminal or stop the container/service). Confirm no other app instance is using the target database.
3. Retain an independent copy of the existing `data/` directory and original app folder.
4. Run the restore command in the app folder:

Windows:
```powershell
py -3 manage.py restore --input 'backups\taskafdy-before-upgrade-2026-11-18.sqlite3' --server-stopped
```

macOS/Linux:
```bash
python3 manage.py restore --input backups/taskafdy-before-upgrade-2026-11-18.sqlite3 --server-stopped
```

5. The restore tool verifies the input, preserves the current destination in a `backups/before-restore-*` file if one exists, and replaces the database. It is **not a live restore**.
6. Restart TaskAFDY. Verify actual Work Items, employee form submissions, attachments, invoices, client records, workflow versions and run history. Do not consider an SQLite integrity check alone sufficient business validation.
7. Keep the pre-upgrade backup until the owner has signed acceptance.

**Note:** `--server-stopped` is a manual acknowledgement; the tool does not terminate a running server. Restore when another server connection is open can cause data loss.

## 6. Upgrade with historical data safely

1. In the **old running installation**, use its backup tool to produce a consistent copy. If that release does not have a compatible tool, stop the server and make an offline copy of the complete SQLite database (including WAL/SHM if present); prefer using the old release's supported backup method.
2. Verify the backup and store a second immutable, encrypted copy.
3. Extract the new source into a **separate staging directory**. Do not overwrite the old app.
4. Run an **offline, non-destructive** migration rehearsal against the verified source backup:
```bash
python3 acceptance_v51.py --database /secure/path/taskafdy-original-backup.sqlite3 --report acceptance.json
python3 closure_verify.py --database /secure/path/taskafdy-original-backup.sqlite3 --backup-directory /secure/path/backups --report closure-status.json
```
Windows can use `py -3` in place of `python3`. These tools use temporary staging copies and do not alter the supplied source.
5. Read the JSON report. A pass on database migration and restore means **technical rehearsal passed**; it does not close installed-browser, live Microsoft 365, independent security or data-owner acceptance gates.
6. Stop the staging server and put a **copy** of the backup in the staging `data/` path (or set staging `TASKAFDY_DB` to that copy). Launch the new version, allowing it to apply its schema additions.
7. Compare actual business records before/after: count and spot-check users, teams, Work Items, tasks, invoices, clients, forms, responses, uploaded files, workflow versions, execution logs and corrections. Include attachments and representative historical records.
8. Verify recovery by restoring the pre-upgrade backup to an **isolated second device**. Record the test date, owner, OS/browser, errors and sign-off.
9. Only after owner review, live tenant tests, security and deployment acceptance should you plan a production cutover with a tested rollback.

**The source ZIP does not contain your original production SQLite database.** The included `tests/fixtures/` databases are synthetic test fixtures, not your historical business data.

## 7. Routine operational checks and monitoring

Read-only health and backup freshness:
```bash
python3 ops_monitor.py --database /secure/path/to/copy-or-staging.sqlite3 --backup-directory /secure/path/backups --max-backup-age-hours 24 --report monitoring.json
```
The command checks local database integrity, workflow/sync failure counts and backup age. Exit status `2` indicates local attention is required. Connect it to your OS scheduler and an approved alerting tool; it does **not** send alerts automatically.

A separate closure report is available through `closure_verify.py`. It deliberately never grants production sign-off based on automated reports alone.

## 8. Optional Docker setup

`docker compose up --build -d` uses `compose.yaml`, binds the app to `127.0.0.1:8000` by default, and mounts `./data` to `/app/data`. The host `data/` folder must be persistent and writable. Keep off-device backups outside the container and test restore with the container stopped. If changing database path, ensure it points inside the mounted persistent volume; otherwise a container rebuild can lose access to that file.

## 9. Security and offline checklist

- Use a strong local account password; restrict file-system access to the app, data and backups.
- Keep token/SMTP/Graph secrets in server environment variables; never include them in form fields, screenshots, code archives, or support chat.
- Do not expose TaskAFDY's local HTTP service on a public interface without qualified security review, HTTPS and safe reverse proxy configuration.
- Do not assume automatic OAuth token refresh, bidirectional deletion sync, conflict auto-resolution, or complete simultaneous Excel-edit protection; these are separate gaps.
- Browser/PWA offline shell **cannot read or save business records if the Python server is stopped**.
- Perform a restoration drill, native browser testing, and external integration/security acceptance before production cutover.

## 10. Common problems

| Symptom | Check |
|---|---|
| “Start TaskAFDY / Retry local connection” | Launch the Python server; verify printed port and that it is still running. |
| New empty account/database after moving folders | Compare `TASKAFDY_DB` value and actual database path before making any changes. |
| Backup command says destination exists | Use a unique filename; overwrite protection is intentional. |
| Restore fails verification | Check source file is a complete valid TaskAFDY SQLite backup, not an arbitrary file or partial copy. |
| Permission denied saving records | Ensure the database directory is writable by the server process and role/workspace permissions allow the action. |
| Sync does not run | Check connectivity, approved Graph token, remote destination/permissions, unique key column, sync history and unresolved conflicts. |
| Workflow did not execute | Inspect queued jobs, published workflow state, execution logs and manual-retry safety. |

See `FULL_APP_AUDIT_V5_1_2.md`, `APP_USER_MANUAL.md`, `CLOSURE_PLAN_EXECUTION.md`, and the built-in **Help & Documentation** page for more.
