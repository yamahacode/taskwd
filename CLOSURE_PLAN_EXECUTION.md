# TaskAFDY v5.1.1 — Production closure execution plan

**Rule:** Stay on the current installation until all gates have evidence and a named owner signs. Never provide credentials or employee data in chat, public bug reports, or unencrypted storage.

## A. Prepare the authorized staging environment

1. Stop the old TaskAFDY server before any restoration. Keep its source and configuration unchanged.
2. Make a consistent verified SQLite backup using the **existing installation's** backup tool:
   ```
   python manage.py backup --output /secure/external-backups/taskafdy-before-upgrade.sqlite3
   python manage.py verify --file /secure/external-backups/taskafdy-before-upgrade.sqlite3
   ```
   Choose a private, preferably encrypted storage volume, and make a SECOND independent copy. If using Windows, replace the example path with a secure drive/folder.
3. Extract v5.1.1 in a different directory. For testing, set `TASKAFDY_DB` to **a COPY** of the source backup; never point staging at the live database.
4. Run non-destructive acceptance and record evidence:
   ```
   python closure_verify.py --database /secure/external-backups/taskafdy-before-upgrade.sqlite3 --backup-directory /secure/external-backups --report closure-status.json
   ```
   The command intentionally exits with status 2 while external approvals are open. Read the JSON gate states, not just the exit code. It exposes only table counts, hashes and aggregate health.
5. Have the data owner compare pre/post counts **and representative records** (forms and revisions, attachments, invoices, tasks, workflow runs/versions, employees, audit) in staging. Compare a variety of old and new records, not only totals. Date and sign the approval.

## B. Backup and disaster recovery on a second device

1. Take an encrypted backup **off the source device**. Restore onto a new, isolated computer or VM with no access to live databases.
2. Verify the recovered DB with `python manage.py verify --file /path/to/restored.sqlite3` and repeat `closure_verify.py --database /path/to/restored.sqlite3`.
3. Start a staging server and open records, invoices, form uploads and workflow versions; verify the attachment data is intact. Demonstrate rollback to the pre-upgrade app source/database.
4. Schedule private backups at an agreed interval, with retention and offsite copies. Use `ops_monitor.py` to report local health:
   ```
   python ops_monitor.py --database /path/to/staging.sqlite3 --backup-directory /secure/external-backups --max-backup-age-hours 24 --report local-ops.json
   ```
   Exit code 0 means **local checks healthy only**. Exit code 2 means attention required; route this code to an operator alert using your OS scheduler/monitoring service. No alerts are delivered automatically by the script.
5. Trigger an alert intentionally (use a **staging** copy with missing/old backups), and verify the real on-call recipient receives it. Also rehearse an interrupted workflow and retry in staging.

## C. Browser acceptance on your actual computer

Run this on Windows, macOS or Linux with Python and Playwright Chromium installed, from the extracted project:
```
python -m pip install playwright
python -m playwright install chromium
python tests/browser_native_acceptance_v481.py > native-browser.json
```
This creates a **temporary SQLite database**, not your business data. The native script checks registration, actual HTTP/cookie/CSRF navigation, Work Board and Form Builder drag-and-drop, operations page, submission and append-only correction, and reload.

Then manually check: Workflow Builder drag/drop and publish, employee/member/viewer access, upload/download, form validation and chained conditions, custom pages, mobile viewport, network disconnect with local server still running, and local server restart persistence. Record the OS/browser versions and screenshots in a private review folder. The native test report is not a substitute for those checks.

## D. Microsoft 365 tenant acceptance

Use a throwaway SharePoint List and Excel table in an **approved test tenant** with unique `TaskAFDYKey`, mapped columns, and authorized Graph permissions. Keep the Graph token in a server environment variable (`TASKAFDY_GRAPH_ACCESS_TOKEN`), not in UI screenshots or reports. With local form sync enabled:

1. Create and update local Form submissions and Data Setup records; verify corresponding List and Excel rows appear once with the stable key.
2. Edit both remote and local data separately; verify the other direction updates, preserving original submission answers in the audit revision ledger.
3. Edit both ends before syncing; verify a conflict, not silent overwrite. Test permission denial, expired token, offline mode/retry and connectivity loss.
4. Verify prevention of duplicate remote records and safe handling of remote deletion. Test concurrent Excel edits on a throwaway workbook.
5. **Current limitation:** automatic OAuth token renewal and full Excel row concurrency protection are not implemented. Production approval must include an accepted, documented workaround or a follow-up implementation and retest.
6. Save a redacted integration evidence report with test destination identifiers, test date, permitted scopes, run logs and issues (no tokens).

## E. Independent security and operations

Engage a qualified assessor and provide `SECURITY_REVIEW_SCOPE.md`. Scope includes authentication, CSRF, workspaces/roles, file upload security, arbitrary database reads, webhook signatures, Graph permission limits, localhost/HTTPS deployment, backup encryption, retention, PWA caching, and denial-of-service/concurrency. Fix high/critical findings and obtain a signed retest report.

Set a named incident owner, escalation route, service restart method, monitoring thresholds, alert delivery, and RPO/RTO. Test an interrupted job, outbox timeout, sync conflict and disk/backup failure. Record outcomes.

## F. Consolidate evidence and approve manually

Assemble:
- Hash and accepted provenance of the original business DB backup; sampled data-owner sign-off.
- Second-device restoration and rollback sign-off.
- Installed-browser native JSON and manual mobile/permissions/upload checklist.
- Live Microsoft 365 test logs and accepted limitations.
- Qualified security assessor's signed report and retest evidence.
- Operational alert/recovery drill, retention and incident ownership.

You can attach **redacted reports only** to the closure aggregator:
```
python closure_verify.py --database /path/to/authorized-backup.sqlite3 --backup-directory /path/to/external-backups --browser-report native-browser.json --m365-report m365-redacted.json --security-report assessor-summary.pdf --report closure-status.json
```
File hashes are evidence receipts, **not verification of contents or qualifications**. Every gate requiring owner/assessor approval remains open until signed externally. Do not proceed solely because tests or the CLI print success.

## How to interpret the result

- `awaiting_owner_review` means a read-only migration rehearsal passed and the owner must review actual records.
- `awaiting_device_restore` means a temporary restore worked, not independent disaster recovery.
- `awaiting_device_review` means a native-browser report was supplied, not installation certification.
- `awaiting_tenant_review` or `awaiting_assessor_review` mean evidence files exist; they have **not** been approved.
- `production_signoff:false` is intentionally always returned. A named human deployment authority must approve a separate final release record after all gates close.
