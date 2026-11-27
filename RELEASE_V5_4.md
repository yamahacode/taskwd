# TaskAFDY Studio v5.4 — Governed Forms & Simulated Acceptance

**Release status: STAGING — production installation not authorized.**

## Functional changes

- Existing published forms now use separate, private admin drafts. `Save Draft` leaves the live form unchanged; `Publish` validates the candidate and creates an immutable version snapshot. A version mismatch rejects stale publish attempts.
- Each form may have up to eight named stages. In the Form Builder, authorized admins can add, remove and reorder stages, and move fields between stages. Removing a stage reassigns its fields to an adjacent stage; it does not silently delete those fields. Drafts may temporarily contain empty stages, but publication rejects empty stages.
- The member form renderer provides Previous/Next controls, validates required fields at the relevant stage, preserves answers between stages, and retains the legacy single-page experience for forms without stages.
- A new Form Versions control permits restoration of a prior definition. Restoration creates a **new** version; prior submissions and their field snapshots remain unchanged.
- Form activation checks potentially destructive field removals/type changes against enabled Microsoft 365 form mirror mappings, form connections, and active workflows scoped to that form (including action tokens and answer-based conditions).
- Workflow activation and rollback check parent/child custom-control mappings, protecting active parent workflow dependencies.
- Existing authentication, tasks, workflows, forms, custom database collections, integrations, local offline operation, Apollo UI assets and historical migration utilities remain in the package. These features were exercised in the automated regression matrix, not all validated against real external providers.

## Operator workflow

1. Extract the entire ZIP into a new **staging** directory. Keep the existing installation and all actual business databases untouched.
2. Start the app with `start-windows.bat` on Windows or `python3 launch.py` on other platforms. Use Python 3.10 or later.
3. Create or sign in to a local admin/owner account.
4. Open **Form Builder**, select an existing form, edit its fields and/or stages, then **Save Draft**. Confirm users still see the earlier published version.
5. Select **Publish**. Dependent workflows, mappings and active form connections are checked first. To restore a previous form schema, open **Versions → Restore**.
6. Run end-to-end UAT using an independent member account and an **isolated** test database, including a two-stage form submission and a workflow whose published definition changes.

## Database and rollback

- The operational SQLite database is initialized at `data/taskafdy.sqlite3` unless `TASKAFDY_DB` points to a different authorized location. Actual historical business data is **not** bundled.
- Startup migrates old databases non-destructively by adding `forms.steps_json`, `form_versions`, and `form_drafts`. Schema expansion from 50 to 52 tables passed for a **synthetic v5.3 dataset**. Actual historical data migration remains untested.
- **Before switching an existing installation**, use its own `python manage.py backup --output <protected-path>` and `python manage.py verify --file <protected-path>` commands. Stop the server for restore and use `python manage.py restore --input <verified-path> --server-stopped`. Keep off-device encrypted backups according to local policy.
- Rollback of a published form definition does **not** restore the full application or database schema. An application rollback requires a separate tested database recovery procedure.

## Acceptance evidence

- `QA_V5_4.md`, `qa/v54_final_acceptance.json`
- `qa/v54_regression_matrix.json` — 41 modules PASS / 390 test executions PASS
- `qa/v54_migration_acceptance.json` — synthetic v5.3 → v5.4 upgrade and protected backup/restore PASS
- `tests/test_v54_form_governance.py`, `tests/test_v54_workflow_impact.py`
- `tests/browser_v54_acceptance.py`, `tests/migration_acceptance_v54.py` (requires archived v5.3 ZIP; set `TASKAFDY_V53_ZIP` if needed)

## Remaining production gates

- Actual historical business-database preservation and authorized business record sign-off
- Real installed Windows/browser, mobile hardware and accessibility acceptance
- Authorized Microsoft Entra / SharePoint List / Excel workbook two-way sync testing including token renewal and conflict handling
- Real network/offline operation under site policies, independent security review, production secrets, backup custody and off-device recovery drill
- Explicit deployment and production authorization

No live credentials, operational business database, or approved production configuration are included.
