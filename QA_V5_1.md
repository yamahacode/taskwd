# TaskAFDY Studio v5.1 — QA evidence

## Automated regression
The complete Python unittest suite was run in **seven independent groups**, because the single-command run exceeded this tool's execution limit.

| Group | Tests | Result | Modules |
|---|---:|---|---|
| 1 | 24 | PASS | test_custom_controls, test_design_system, test_form_connections, test_forms, test_offline_readiness |
| 2 | 51 | PASS | test_server, test_startup_paths, test_v42_workflows, test_v43_safety, test_v44_access |
| 3 | 54 | PASS | test_v44_approval, test_v44_data_setup, test_v44_m365, test_v44_migration, test_v44_queue |
| 4 | 54 | PASS | test_v45_builder, test_v46_webhooks, test_v47_integrations, test_v481_audit_guard, test_v481_migration_rehearsal |
| 5 | 38 | PASS | test_v48_assurance, test_v48_security, test_v49_advanced, test_v4_pwa, test_v4_release |
| 6 | 66 | PASS | test_v4_ux_focus, test_v50_assurance, test_v50_mirrors, test_v50_upgrade, test_v51_form_mirrors |
| 7 | 19 | PASS | test_v51_operations, test_workflows |

**Total: 306 tests, 0 failing groups, zero failing tests.**

A legacy audit-guard test initially failed because its synthetic schema did not include the new revision table. The integrity checker was corrected and that regression group was rerun successfully.

## New integration coverage
- Authenticated admin-only creation, validation, activation and disabling of form mirrors.
- SharePoint List and Excel table mocked Graph round trips.
- Stable key and deduplication handling; remote new-row import.
- Original historical submission remains unchanged when a remote change creates a revision.
- Local correction revision syncing to Excel.
- Divergent local/remote edits create conflicts; invalid remote data fails safely, with all-row preflight preventing partial local imports.
- Reject mapped file fields; protect mapped schema fields while a mirror is enabled.
- Stale admin revision requests rejected, and members cannot revise or configure mirrors.
- Append-only revision SQL guards and audit-integrity check.
- Admin-only operational status and restricted diagnostics.
- Migration, original row preservation and backup/restore using the **included v4.9 synthetic fixture**.

## Browser
**Controlled Chromium UI bridge: PASS.** Confirmed registration, navigation, Work Board and Form Builder drag-and-drop, new submission sync setup, conflict screen, operational health screen, and answer-correction UI.

**Native localhost Chromium attempt: NOT PASSED (environment blocker).** Test returned `ERR_BLOCKED_BY_ADMINISTRATOR` when navigating to the locally running app. Target-device native browser acceptance is outstanding.

## Source checks
Python source compilation: PASS.
Five JavaScript syntax checks: PASS.
ZIP integrity: see final packaging verification.

## NOT verified / not certified
- Live Microsoft 365 tenant, permissions, Graph token renewal and Excel concurrency.
- Migration of the user's actual historical business database, including real attachments.
- Installation and normal browsing on the user's actual computer.
- Independent security penetration assessment, backup rotation/encryption, production monitoring alert delivery, full load testing.
- Formal production sign-off.

Automated tests are not a substitute for those gates. See `PRODUCTION_ACCEPTANCE_V5_1.md`.
