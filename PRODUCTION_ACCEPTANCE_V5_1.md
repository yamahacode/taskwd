# TaskAFDY v5.1 — Production acceptance and sign-off gates

**State: NOT CERTIFIED FOR PRODUCTION.** A green unit suite or synthetic migration is not a live acceptance certificate. Do not replace a current production database without a separate backup and owner approval.

## Acceptance gates

| Gate | Evidence currently available | Required for closure |
|---|---|---|
| Form submission two-way sync | Mock Graph API tests, controlled UI | Authorized List and Excel table with real credentials, round-trip import/export, conflict and timeout tests |
| Historical database migration | Pre-upgrade backup and restore using v4.9 fixture | Run `acceptance_v51.py` against an authorized COPY of your actual historical DB, compare record counts and business samples, sign off by data owner |
| Installed browser acceptance | Controlled Chromium UI bridge including form sync and correction | Run native Playwright acceptance on the actual operating system with a clean staging server, verify tasks, workflows, form submissions, uploads, drag/drop, mobile and reload |
| Security assessment | Automated permission, CSRF, Graph endpoint and audit tests | Independent security professional reviews access, storage, credentials, hosting/networking, file handling, tenant permissions, and penetration-testing evidence |
| Backup restoration | Database backup and offline restore tested on fixtures | Schedule encrypted backups to a different disk; restore your real database to a second device; verify attachments, audit, forms, invoices and history |
| Operational monitoring | Authenticated health endpoint and failure counts | Define owner/alerts, alert delivery, logging retention and response time; demonstrate recovery of failed jobs and integration conflicts |
| Live operations | Local-first run and static smoke tests | Verify HTTPS/proxy settings if exposed, worker scheduling, offsite backups, credential renewal, restart recovery and resource limits |

## Safe database acceptance command
Run using a *copy* of your authorized historical SQLite database (do not upload personal employee data into a public test service):
```bash
python acceptance_v51.py --database /path/to/your/backup.sqlite3 --report acceptance.json
```
This command never overwrites the supplied database. It creates temporary migration and restore copies, verifies original rows/foreign keys/audit protections, then deletes its temporary database copies.

## Native browser acceptance
Run on the target computer:
```bash
python tests/browser_native_acceptance_v481.py
```
Use an isolated staging instance, never the production database. A controlled Chromium smoke test passed in this environment; it cannot prove the installed browser/server route works on your computer.

## Operational status
The admin Data Setup page includes **Local operational readiness** and `GET /api/w/{workspace_id}/operations/readiness`, restricted to admins. It shows current DB integrity and workflow/integration warnings, not live remote-service availability.

## Production approval criteria
Production sign-off requires named application owner approval, database-owner migration acceptance, evidence of encrypted recoverable backups, native-browser acceptance, real Microsoft 365 synchronization, security assessor approval, and rollback plan. None of these can be inferred from the synthetic tests alone.

The owner should also document breach response, retention policy, credential rotation, and incident response for employee form data. Keep previous v5.0 app source and a pre-upgrade database backup until all gates pass.
