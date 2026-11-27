# TaskAFDY M1 — Persistent Process Foundation

**Release:** TaskAFDY Studio v5.4 + M1 Process Foundation  
**Status:** controlled STAGING; not authorized for production use  
**Date:** 19 November 2026  
**Base source:** `TaskAFDY-Studio-v5.4-Governed-Forms-Simulated-Acceptance.zip`  
**Operational database:** **not included**; the application initializes local SQLite on first run.

## Product decision

M1 gives a running task a durable link to an immutable published process definition, its published version, its current step and its execution history. M1 **does not** implement step completion, approval blocking, branching, automatic continuation, form-to-step bindings or governed instance migration; these are M2/M3 features. Existing standalone task behavior is preserved.

## Work plan and delivery

| Workstream | Acceptance criterion | Result |
|---|---|---|
| M1-01 Baseline and non-destructive schema | v5.4 legacy data preserved, six process tables created | PASS (synthetic migration) |
| M1-02 Versioned process definition | Admin draft, expected revision guard, immutable publish, later versions | PASS |
| M1-03 Instance creation | Published version pinned at start, first step activated | PASS |
| M1-04 Task binding | New or existing task bound uniquely, task detail/list exposes process | PASS |
| M1-05 Audit and access | Immutable events, workspace role checks, CSRF, orphan protection | PASS |
| M1-06 Replay and persistence | Idempotency key, conflict on mismatched payload, restart retains records | PASS |
| M1-07 Basic UI | Processes page, admin draft/publish, start process, process history, task indicator | Source/static checks PASS; live Chromium navigation BLOCKED by sandbox policy |
| M1-08 Regression and recovery | Existing tests and synthetic upgrade/backup/restore | PASS (final counts in QA evidence) |

## Data model

M1 creates six **additive** tables; existing TaskAFDY SQLite business tables remain authoritative:

- `process_definitions`: workspace-scoped process identity, current admin draft and draft/published revisions.
- `process_versions`: immutable published JSON snapshots; `(definition_id,version)` is the version key.
- `process_instances`: one running process per start, pinned to one published version with current step and idempotency fingerprint.
- `process_step_instances`: active first-step record; later steps are defined but not activated by M1.
- `process_task_links`: one-task-to-one-instance/step binding; cross-workspace insertion blocked in SQLite and application.
- `process_events`: append-only history, with SQL triggers blocking update/delete.

SQL constraints prevent deleting published versions and process-linked tasks. A process instance cannot switch versions through any M1 API. Standalone tasks remain valid and unbound.

## Operator demonstration (isolated workspace)

1. Extract this ZIP to a **new** staging folder. Keep the old application and business database intact.
2. Run `start-windows.bat` or `python launch.py`; open the displayed local URL. The app uses its SQLite database inside `data/` unless `TASKAFDY_DB` is explicitly set.
3. Sign in as an owner/admin. Open **Processes → New process**. Provide a process name and 1–24 lines using `key | title | type`. Example:

   ```text
   request | Submit request | task
   review | Manager review | approval
   execute | Perform work | task
   verify | Verify result | task
   ```

4. Save draft and choose **Publish**. The `request` task is executable at M1; later declared steps are placeholders for M2 routing.
5. Choose **Start**. A new process instance and first-step task are created in one local database operation. Open **My Tasks** to view its process name, pinned version and current step. Open **History** from the process or task.
6. Edit the process draft and publish a second version. Verify an existing instance still points to v1 while new instances pin v2.
7. Use a separate member account to start and view processes. Confirm members cannot edit definitions; viewers cannot start; unrelated workspaces cannot read the process.

### API contract (for integration tests)

All requests require a local authenticated session; non-GET calls require `X-CSRF-Token`. Paths are workspace scoped.

| Method | Endpoint | Purpose |
|---|---|---|
| GET/POST | `/api/w/{wid}/process-definitions` | Published definitions for members; full drafts/create for admins |
| GET/PATCH | `/api/w/{wid}/process-definitions/{id}` | Read; admin save draft with `expected_revision` |
| POST | `/api/w/{wid}/process-definitions/{id}/publish` | Admin publish with `expected_revision` |
| GET | `/api/w/{wid}/process-definitions/{id}/versions` | Admin published version history |
| GET/POST | `/api/w/{wid}/process-instances` | List/start from latest published version |
| GET | `/api/w/{wid}/process-instances/{id}` | Pinned definition, step, links and events |
| POST | `/api/w/{wid}/process-instances/{id}/task-links` | Admin link an existing task to active step |
| GET | `/api/tasks/{id}` | Existing task plus optional `process` metadata |

**Starting an instance:** `POST /process-instances` with `{"definition_id": 1, "idempotency_key": "request-123"}`. Can also supply `task_id` to bind a pre-existing unbound workspace task, or `title` when creating a task. The start key is optional for manual starts, but recommended for callers that can retry.

## Interaction with the existing engine

The new orchestrator **does not replace** TaskAFDY's existing trigger-based `workflow_engine.py` and durable queue. Starting an instance that creates a task emits the existing `task_created` event. The process version is pinned independently of any automated workflow job. A task status change does **not** automatically advance the process in M1; the UI explicitly warns users.

## QA and evidence

- Contract: `python -m unittest discover -s tests -p test_m1_process_foundation.py -v`
- Packaging: `python -m unittest discover -s tests -p test_m1_packaging.py -v`
- Complete suite: `python -m unittest discover -s tests -p 'test_*.py' -q` (run in extracted application directory).
- Synthetic migration: `python tests/migration_m1_acceptance.py --baseline-v54-zip /path/to/v5.4.zip --output qa/m1_migration_acceptance.json`
- `qa/m1_migration_acceptance.json` records schema, legacy record counts, backup and restore results.
- A browser script `tests/browser_m1_acceptance.py` is provided. In the current sandbox Chromium failed to open loopback with `net::ERR_BLOCKED_BY_ADMINISTRATOR`; therefore the UI browser interaction was **not** certified in this release environment.

## Production blockers and next milestones

**M2:** step/approval commands, role-aware transition guards, durable continuation, conditions, exceptions, reassignments, cancellation, idempotent retries, server-side rejection of invalid state changes.

**M3:** reusable step/form bindings, visual process designer, dependencies, validation before publication, safe migrations of selected running instances.

**Deployment gates (remain open):** authorized business-database upgrade and record-by-record reconciliation, real Windows/browser/mobile acceptance, live Microsoft 365 tenant consent and sync, security review, off-device recovery and explicit production decision.

## Non-destructive installation and rollback

Before upgrading, create an encrypted, verified backup using the existing installation's tools. Never overwrite its `data/` directory or point the new app at a live business database without an approved copy and a controlled migration. For rollback, stop the staging instance and restore the verified pre-upgrade database copy; returning to older code against an already migrated DB is **not** an approved rollback procedure. Published process versions and event history should remain with the upgraded schema and are not safely interpretable by v5.4 without M1.
