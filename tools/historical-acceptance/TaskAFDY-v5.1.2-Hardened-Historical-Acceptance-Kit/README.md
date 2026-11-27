# TaskAFDY v5.1.2 — Closure Acceptance Kit

A **separate, non-destructive verification package** for the 14 outstanding findings in `FULL_APP_AUDIT_V5_1_2.md`. It makes no business-app feature changes and does not include a database or credentials.

Files:
- `CLOSURE_REGISTER.md` / `FINDINGS_REGISTER.json` — F01–F14 with closure conditions and evidence owners.
- `PARALLEL_ACCEPTANCE_RUNBOOK.md` — step-by-step staging, backup, browser, SharePoint, security and disaster-recovery acceptance.
- `run_local_acceptance.py` — optional acceptance harness against an authorized **database backup copy**; no production DB writes.
- `EVIDENCE_REVIEW_TEMPLATE.json` / `review_evidence.py` — operator evidence review and file receipts (not security certification).
- `evidence/fixtures/` — synthetic legacy fixture runs and example review output.

Requirements: the separately extracted **TaskAFDY v5.1.2 application package**, Python compatible with that app, and optional Playwright Chromium for native-browser tests. No new production installation or schema modifications.

**Results in this environment:** both included v4.3 and v4.9 SQLite fixtures passed migration/restore without source alteration. Native local Chromium still returned `ERR_BLOCKED_BY_ADMINISTRATOR` here. The actual historical database, live Microsoft tenant, target-device browser, independent security report and second-device disaster recovery were not supplied. All 14 findings therefore remain open pending documented evidence and review.

Start with `PARALLEL_ACCEPTANCE_RUNBOOK.md`. Never send confidential business DBs or secrets through unsecured channels.

## Updated safety controls

This hardened edition stages historical database checks from a strict read-only connection, refuses the default and `TASKAFDY_DB` configured live paths, rejects WAL sidecars, and will not overwrite existing evidence reports. See `SAFE_HISTORICAL_ACCEPTANCE_STEPS.md` first.

