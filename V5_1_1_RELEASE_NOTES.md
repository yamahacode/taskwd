# TaskAFDY Studio v5.1.1 — Closure Assurance Release

**Base:** v5.1 Form Submission Synchronization & Operational Assurance.

**Classification:** Staging/acceptance release; **NOT production certified**.

## Changes in this release

- Fixed `manage.restore()` when the destination is corrupt and its `backups/` directory has not been created. The damaged bytes are preserved in a private safety copy before the verified SQLite backup replaces them.
- Added `ops_monitor.py`, a **read-only** local operations and backup freshness probe suitable for an OS scheduler. Detects missing/invalid/stale backup copies, failed jobs, audit issues, and integration conflicts; exits non-zero on warnings. It never calls Graph or any other remote service.
- Added `closure_verify.py` to generate a redacted, repeatable JSON closure-status report, combining read-only migration/rollback rehearsal, aggregate historical-record counts, embedded attachment byte-length checks, backup integrity, local monitoring, and SHA-256 receipts for evidence files. It **cannot** certify production or accept evidence as authoritative without owner/assessor review.
- Expanded `tests/browser_native_acceptance_v481.py` with operational readiness and real-HTTP form submission/revision checks in its **isolated temporary database**. It can be run on the target machine; it does not use the production database.
- Added 9 regression tests (backup recovery, invalid/newer backups, local offline monitoring, report privacy, no false certification).
- Included the two new commands in Dockerfile packaging, updated documentation, and retained the entire existing app.

## Verification evidence

- **315 automated tests passed** in 7 independently run groups (original 306 + 9 new tests).
- **Controlled Chromium UI bridge:** passed registration, Work Board and Form Builder drag-and-drop, form submissions/corrections, Data Setup, two-way sync configuration and operational dashboard.
- **Native `localhost` browser test in this environment:** **blocked** by `ERR_BLOCKED_BY_ADMINISTRATOR`; target-device test still needed.
- Python source compilation and all 5 JavaScript syntax checks passed.
- Synthetic v4.9 and earlier migration/restore rehearsals passed; **the user's real historical database was not provided**.
- Live SharePoint and Excel tenant integration and independent security assessment were **not performed**.

## Pending production gates (cannot be closed from source alone)

1. Actual historical DB migration and sample record review approved by data owner.
2. Encrypted backup successfully restored and tested on a **second device**, including attachments and historical audit.
3. Installed native browser/OS test run; mobile, uploads, permissions, workflow, offline recovery.
4. Live Microsoft 365 List and Excel round trips, conflicts, permissions, timeouts, token renewal (currently not automatic), Excel concurrency.
5. Independently commissioned security review and fixes.
6. Operational alert delivery, retention policy, incident response, restart drill and owner production sign-off.

For safe step-by-step execution see `CLOSURE_PLAN_EXECUTION.md`. Tests passing does not authorize replacing a live installation.
