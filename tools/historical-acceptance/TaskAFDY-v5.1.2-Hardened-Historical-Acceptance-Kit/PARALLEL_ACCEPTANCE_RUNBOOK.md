# TaskAFDY v5.1.2 — Parallel Acceptance Runbook

**Objective:** Obtain independently reviewable closure evidence for F01–F14 while the existing working installation stays unchanged. This kit contains **no business database** and does not confer production approval.

## 0. Assign owners and secure evidence

- Nominate the data owner (F01/F12/F14), application owner (F02/F11/F13), security assessor (F03/F09), backup/operations owner (F04/F08), integration administrator (F05–F07/F10), and deployment approver.
- Agree the target operating system, web browser versions, business records to sample, maximum acceptable data loss (RPO), recovery time (RTO), and requirements accepted as limitations.
- Keep evidence in a restricted, encrypted folder **outside** the app/project and never commit or send credentials, private employee responses or raw databases to a public repository/chat.
- Continue using the current production installation during tests. Use a **separate staging folder**.

## 1. Obtain a valid copy of the historical business database (F01)

On the **existing installation**, run its own backup command while the application is available:

```bash
python manage.py backup --output /secure/private/backups/taskafdy-preupgrade.sqlite3
python manage.py verify --file /secure/private/backups/taskafdy-preupgrade.sqlite3
```

Replace the placeholder paths with a private folder on your computer. Copy this verified snapshot to an isolated staging machine/folder. Record the file SHA-256 using your OS tool or the runner below. Never overwrite the live database and never copy the SQLite data file while it is actively writing unless using the app's SQLite backup command. Include required attachment locations and configurations in the separate protected recovery inventory.

**Run non-destructive rehearsal** from a shell in the Closure Kit directory. Set `--app-dir` to the extracted *v5.1.2 application folder*, not the ZIP file:

```bash
python run_local_acceptance.py \
  --app-dir "/path/to/TaskAFDY-Studio-v5.1.2-Audit-Documentation" \
  --database-backup "/secure/private/backups/taskafdy-preupgrade.sqlite3" \
  --confirm-backup-copy \
  --backup-directory "/secure/private/backups" \
  --report "/secure/private/evidence/db-acceptance.json"
```

For Windows PowerShell, the same command may be used on one line (remove the `\` line-continuation characters) and replace example paths with Windows paths. For example:

```powershell
python .\run_local_acceptance.py --app-dir "C:\TaskAFDY-Staging\v5.1.2" --database-backup "D:\PrivateBackups\taskafdy-preupgrade.sqlite3" --confirm-backup-copy --backup-directory "D:\PrivateBackups" --report "D:\PrivateEvidence\db-acceptance.json"
```

The runner imports TaskAFDY's original `acceptance_v51.py` and `ops_monitor.py`. It runs migrations on *temporary copies*, checks restoration and hashes the input before and after. Old-version fixtures may report local-health warnings because they lack new tables or no recent independent backup exists. These warnings are not database migration failures.

**Manual record acceptance is mandatory:** Data owner compares several actual forms and revisions (including very old/new responses), invoices/line items, Work Items/tasks, workflow versions/executions, role access, and attachment bytes with the original installation. Record discrepancies and sign a dated acceptance. The automated row hash/count comparison cannot establish the business meaning of historical records. **Without this step, F01 stays open.**

## 2. Installed-browser acceptance on target device (F02)

On the computer where TaskAFDY will be used, install the Playwright test dependencies only if permitted by IT, and from the extracted app directory:

```bash
python -m pip install playwright
python -m playwright install chromium
```

Then run from the **Closure Kit directory**:

```bash
python run_local_acceptance.py --app-dir "/path/to/TaskAFDY-Studio-v5.1.2-Audit-Documentation" --run-native-browser --report "/secure/private/evidence/browser-acceptance.json"
```

It starts a local server with a **throwaway temporary database**, not the live database. Require exit status/check `PASSED_AUTOMATED_ONLY` before the manual review below. This browser test can fail in locked-down environments even if the app server works; capture that as a blocker, not a pass.

Manually test in the installed browser(s): Work Board, Form Builder and Workflow Builder drag/drop; employee/member/viewer/owner permissions; file upload/download; form creation, chained conditions, revisions, autofill; custom pages and linked fields; workflow draft/publish/rollback; task and form queue recovery across server restart; 320px/mobile and keyboard navigation; PWA reload; internet disconnected while the local Python server remains running; clear messaging when the server is stopped. Record device, OS/browser versions, actual result and dated screenshots (redacted).

## 3. Second-device disaster recovery (F04) + operations (F08)

- Transfer a **verified encrypted backup** to a different computer/VM, stop TaskAFDY there, restore through `manage.py restore` and verify DB plus attachments.
- Run the acceptance runner against that restored **copy** and compare source hashes, counts, actual records, attachments and workflow history. Record time to restore (RTO) and backup age (RPO).
- Schedule `python ops_monitor.py --database <staging.sqlite3> --backup-directory <private-backups> --max-backup-age-hours 24 --report <ops.json>` on the target OS. Its exit status 2 signals that attention is needed; it **does not send alerts itself**.
- Configure an approved alert delivery mechanism with real recipient and test failed backup, stale backup, worker interruption, failed sync and tampered audit protection; capture message receipt and on-call acknowledgement.

## 4. Microsoft 365 and data handling (F05–F07)

Use an authorized **test tenant**, dedicated SharePoint List and Excel table, and no production employee data. Verify:
- Two-way creation and edits for Data Setup collections and form submissions using stable `TaskAFDYKey`.
- Original submission answers stay unchanged; remote corrections are revisions and do not re-trigger workflows.
- Competing simultaneous local/remote edits become inspectable conflicts (never silent overwrite).
- Expired/revoked token, least-privilege scopes, retries after offline periods, duplicate delivery and Excel concurrent edits.
- Track Graph access-token acquisition/renewal or approved manual expiry monitoring; do not paste token values into evidence.
- Agree and sign a remote-delete policy before implementing destructive propagation.
A simulated/mock Graph test is **not** a live-tenant acceptance result.

## 5. Independent security and audit assurance (F03/F09)

Commission a qualified independent assessor against the packaged `SECURITY_REVIEW_SCOPE.md`. Require a signed report covering auth, CSRF, workspace isolation, file attachments, Graph token handling, webhook signatures, SSRF, backups, SQLite tampering, offline cache, deployment, TLS/proxy, rate limits and concurrency. Fix critical/high findings and require retest. Test independently protected off-device audit retention (append-only controls inside SQLite alone are insufficient).

## 6. Decision records for scoped feature gaps (F10–F14)

Record whether the business needs dynamic JS page harvesting/SQLServer-Postgres-MySQL connectors, long-running human approvals and survey scoring, physical SQL schema changes, browser-only editing when server stops, and scheduled retention/holds. For each, either implement and test the defined requirement or obtain signed, risk-reviewed acceptance of the explicitly limited feature. F14 also needs a legal/data-owner retention decision.

## 7. Review evidence by finding ID

Store evidence files under a private evidence directory. Copy `EVIDENCE_REVIEW_TEMPLATE.json` to that folder and fill each F01–F14 record with observable result, environment/date, file names, defects, reviewer and approver. The optional `review_evidence.py` checks file existence and SHA-256 receipts; it **cannot** validate the quality of evidence or authenticate signatures.

```bash
python review_evidence.py --review "/secure/private/evidence/review.json" --evidence-dir "/secure/private/evidence" --report "/secure/private/evidence/review-summary.json"
```

`FINDINGS_REGISTER.json` and `CLOSURE_REGISTER.md` state the specific acceptance condition for every finding. **No tool in this kit can mark the app production-certified.** The deployment authority makes a separate, documented sign-off only after all mandatory critical/high gates pass or an authorized, justified risk decision exists.

## 8. Examples of reports included

`evidence/fixtures/` contains reports from the two **bundled test databases**, not real business history. They demonstrate that the checks execute and the original files remain unchanged. An automated pass for synthetic legacy data is not a sign-off for F01, F04 or F05.

## Known external blockers

Your real historical database, installed device, Microsoft 365 tenant, backup storage, off-device audit archive and independent assessor are **not accessible from this environment**. Their acceptance cannot be truthfully claimed until the named owners supply and review evidence.

## Hardened historical source acceptance

Use `SAFE_HISTORICAL_ACCEPTANCE_STEPS.md` for the revised four-step procedure and backup-source safeguards. The historical source remains open for sign-off until real records, attachments, and a second-device recovery have been reviewed.
