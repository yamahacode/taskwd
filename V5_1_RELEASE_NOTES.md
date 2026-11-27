# TaskAFDY Studio v5.1 — Form Submission Sync and Operational Assurance

Version: 5.1
Base: v5.0 source package, retaining local SQLite operation and existing interfaces.

## Delivered
- Separate two-way SharePoint List and SharePoint-hosted Excel-table mirrors for internal form submissions.
- Stable TaskAFDYKey per remote row, local link ledger, retry-safe provisional link keys, manual conflicts, no remote or local deletion.
- Remote-created submissions are imported with submitter unset and the current form definition; these imports do **not** run employee-submission workflows.
- Remote edits and administrator corrections create append-only revisions; the original `form_submissions.answers_json`, form name, and field snapshot stay unchanged.
- The UI shows effective corrected answers and export-to-Excel includes effective answers; original answers remain available for audit when revisions exist.
- Only supported non-file fields can be mapped. Changes that remove or retype actively mirrored fields are blocked until the mirror is disabled.
- Admin → Data Setup provides form-sync setup, enable/disable, manual sync, history, conflicts, and operational health.
- Admin-only correction UI, optimistic revision check to reject stale corrections, restricted permissions, append-only revision guards.
- Local operational health endpoint: audit/database integrity, pending/failed workflow jobs, expired leases, integration delivery failures and sync conflicts.
- Non-destructive operator CLI for database migration rehearsal and real backup-and-restore comparison.

## Usage
1. Back up your current SQLite file using `python manage.py backup --output /secure/backup/taskafdy-before-v51.sqlite3`.
2. Extract v5.1 separately, keep `TASKAFDY_DB` pointed at a COPY of your production database for staging.
3. Run `python acceptance_v51.py --database /path/to/your/authorized/backup.sqlite3 --report acceptance.json` to verify the supplied file.
4. Start TaskAFDY. Under Admin → Data Setup, create a published form and add a two-way submission mirror.
5. Provision a unique `TaskAFDYKey` column in the remote SharePoint List or Excel table and configured mapped columns.
6. Supply `TASKAFDY_GRAPH_ACCESS_TOKEN` as a server environment variable. Manual sync operates on demand. Automatic form sync requires both `TASKAFDY_GRAPH_MIRROR_AUTO=1` and `TASKAFDY_GRAPH_FORM_MIRROR_AUTO=1` plus a valid token.
7. Review conflicts and health after an import. Offline tasks/forms still work with the local Python server running; Graph operations need internet.

## Scope and limitations
- Remote rows containing required or unsupported values fail safely; the run is logged without rewriting historical answers.
- Remote files/attachments and form review statuses are not mirrored.
- New remote submissions are not attributed to a local employee and deliberately do not trigger TaskAFDY workflows.
- Unique remote keys must be present; Graph scans are capped at 500 records per configured destination.
- Remote deletion is intentionally non-destructive and appears as a conflict.
- Concurrent remote Excel edits are not fully transactionally protected by Graph row index checks; test in a real tenant before production.
- Microsoft Graph token renewal is not automatic. No live tenant was provided or tested.
- Real historical database migration, installed-device browser acceptance, independent penetration testing, full load/concurrency verification, external backup scheduling/restore drills, and **production sign-off are pending** without user environment/evidence.
- Local audit guards protect normal application SQL, not an adversary with physical control over the SQLite file. Protect device and off-site backups.

## Test evidence
Refer to `QA_V5_1.md`. The full automated suite passed 306 tests in seven groups, and a controlled Chromium UI bridge passed the new screens and correction flow. This does not replace an installed native-browser acceptance test.
