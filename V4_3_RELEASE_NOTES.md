# TaskAFDY Studio v4.3 — Workflow Safety Release

## Scope and verification (2026-11-17)

This package is an incremental update to the uploaded TaskAFDY Studio v4.2 local application.
It retains its existing Python/SQLite server and JavaScript user interface.

### Implemented and tested
- Archived workflows replace destructive deletion. Version rows and execution logs remain in the database.
- Published workflow definitions are loaded from the stored version JSON at invocation time.
- Workflow invocation controls are scoped to that call, rather than being written to the child's published definition.
- Linked child workflows evaluate their own conditions.
- Parent-child audit journals are written **after** action savepoints close, preserving logged failures and relationships for transaction-local action rollback.
- Child logs are marked `rolled_back` when a later ancestor failure reverses their business actions.
- Draft/publish lifecycle with explicit `Save draft` and `Publish draft` UI controls for previously saved workflows.
- Publishing checks the draft's base version; stale drafts are blocked (HTTP 409).
- Form-managed workflow updates now append published snapshots.
- Archived workflow version history remains retrievable by authorized administrators.
- New safety regression tests for archival, draft version conflicts, child conditions, version pinning, and rollback log behavior.

### Important limitations / unfinished requests
- Existing `Save & activate` still publishes directly for backward compatibility. Use `Save draft`/`Publish draft` for staged changes; an organization-wide approval gate is not enforced.
- Version pinning applies to each synchronous workflow invocation. There is **no** persistent, resumable, multi-day workflow queue or durable worker. Do not assume interruption recovery.
- Logs are retained when internal action savepoints roll back. A rollback of the **whole enclosing database transaction** (or a crash before commit) may still erase logs.
- Version storage still relies on SQLite permissions; no cryptographic tamper-evidence or database-level immutable trigger is provided.
- The uploaded package did not include the live production database. No historical submission data was restored or migrated.
- Linked child output mappings and persistent parent variables are not implemented.
- Microsoft SharePoint Lists / Graph authentication, SharePoint Excel synchronization and record links are **not implemented or verified**.
- Admin-managed arbitrary database collections are **not implemented**.
- Additional conditional visibility / survey authoring beyond existing forms is not comprehensively tested.
- Offline multi-user concurrency, production security, accessibility, backup restoration with real data and browser end-to-end testing remain open.

## Install safely
1. Back up the entire original TaskAFDY folder and SQLite `.sqlite3` database, including its WAL/SHM files if present (prefer application-off or SQLite online-backup API).
2. Unpack into a **new directory**. Never overwrite the only copy of an existing installation.
3. First start against a **copy** of the existing database. Startup performs an additive migration for `workflows.archived_at`, creates `workflow_drafts` and adds missing workflow version metadata.
4. Use `QUICK_START.md` in the package for OS-specific setup. Create a test workflow and test rollback, submissions, drafts, and linked runs.
5. Verify backups restore successfully before any live cutover. Do not activate Microsoft integration without a separately implemented and authenticated connector.

## Administration API additions
- `GET /api/workflows/{id}/draft` — read a saved draft.
- `POST /api/workflows/{id}/draft` — validate and save a draft without activating it.
- `POST /api/workflows/{id}/publish` — publish a saved draft; JSON body `{ "expected_version": N }`.
- `DELETE /api/workflows/{id}/draft` — discard a draft.
- Existing `GET /api/workflows/{id}/versions` also works on archived workflows.

All above routes require an authenticated workspace owner/admin. Form Connection managed rules remain governed by Form Builder.

## Tests
Run from the extracted application directory:
`python -m unittest discover -s tests -q`

Latest verification: **81 tests passed, 0 failures**. JavaScript syntax check (`node --check static/workflow_ui.js`) passed.

This is a **development / preproduction release**, not a no-gaps or production-ready certification.
