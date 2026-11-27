# TaskAFDY — Safe historical database acceptance (Steps 1–4)

This kit is **not** a production upgrade. It checks an independent historical backup and records evidence. It does not include your business database.

## Step 1 — Create a verified independent backup on your original computer

Open a terminal in your **original TaskAFDY installation folder**, not the extracted staging folder. Run (replace the private path with a new unique filename):

```bash
python manage.py backup --output "/private/backups/taskafdy-preupgrade-YYYYMMDD.sqlite3"
python manage.py verify --file "/private/backups/taskafdy-preupgrade-YYYYMMDD.sqlite3"
```

Choose a new file name; do not overwrite existing backups. This uses SQLite's backup API and creates a self-contained database snapshot. Keep an encrypted second copy off the computer. Locate and back up any attachments or exports stored outside the SQLite file. Keep integration configuration and secrets in a separate protected recovery inventory.

**Do not copy an actively written SQLite data file with a normal file-copy command.** The app's backup utility handles an active database consistently.

## Step 2 — Run the hardened acceptance runner on the independent backup

Extract the **TaskAFDY v5.1.2 application ZIP** and **this kit ZIP** into separate directories. From this kit's directory:

```bash
python run_local_acceptance.py --app-dir "/path/to/TaskAFDY-Studio-v5.1.2-Audit-Documentation" --database-backup "/private/backups/taskafdy-preupgrade-YYYYMMDD.sqlite3" --confirm-backup-copy --backup-directory "/private/backups" --report "/private/evidence/database-acceptance-YYYYMMDD.json"
```

Use one line on Windows PowerShell. The runner refuses an explicitly configured live database (`TASKAFDY_DB`), the app's default live database path, symlinks, and SQLite backups with WAL sidecar files. It opens the supplied snapshot strictly read-only, stages a **temporary copy**, and runs schema migration plus restoration on temporary copies. It checks that the source SHA-256 hash did not change. It writes a **new, private JSON report** and refuses to overwrite an existing report. The `--confirm-backup-copy` flag is a statement by the operator, not a technical proof that the file is a backup.

A report status of `PASSED_SAMPLED_TEST` confirms automated checks only, **not full historical business acceptance**. Inspect `checks.historical_backup_rehearsal` and its `migration`, `backup_restore`, and `input_unchanged` values. Report `local_health: attention` may reflect old fixture schema/backup-age warnings.

## Step 3 — Review actual business records and files

On a separate test installation, compare source and upgraded records, including:
- Earliest/recent employee submissions, answers, and revisions.
- Uploaded attachments **and actual file bytes**, including files stored separately.
- Work Items, tasks, clients, invoices, and invoice PDF output.
- Workflow definitions, published versions, parent/child execution logs, and approvals.
- Workspace membership and role access.

Record counts and representative record IDs in a restricted evidence report, with discrepancies and remediation actions. Do not upload unredacted employee records, access tokens, or the production SQLite database into a chat.

## Step 4 — Approve only with complete evidence

The data owner signs the historical-record comparison; an operations owner confirms backup restoration on a **second isolated device**; the application owner confirms installed-browser checks. A separate production approver reviews all evidence. **No runner output grants production approval automatically.**

If any historical record or file is missing, stop the upgrade, retain the original system, and investigate before retrying.

## Safety/limitations

The safeguards prevent known dangerous operations, but no script can reliably identify every nonstandard active-database location. Always use the application's `manage.py backup` command, run against an independently stored copy, and avoid pointing this kit at a running production data file.
