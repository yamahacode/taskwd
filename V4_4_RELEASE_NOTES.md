# TaskAFDY Studio v4.4 — Data Setup & Workflow Recovery

Date: 17 November 2026  
Base: recovered v4.3 source, upgraded in place.  
Release classification: **development / staging only** — not certified for a production business database.

## Delivered

### Admin → Data Setup
- Admin-only, workspace-scoped collections with 1–40 typed fields (text, number, boolean, date, email).
- Create, edit and archive collections. Existing records survive archival, and a populated collection cannot remove/retype fields.
- Create and update collection records. No direct SQL access or browser ability to change the SQLite database file.
- Owner-controlled retention policy setting (metadata only; automatic deletion is intentionally not enabled).
- Owner-controlled workflow approval switch, and governance activity list.
- SharePoint connector configuration and synchronization status in Data Setup.
- Durable workflow job status in Data Setup.

### Workflow linking, governance and recovery
- Child outputs `created_task_id` and `work_item_id` can map to parent variables via `output_mapping`; later text actions can use `{{output.variable}}`.
- Published workflow version snapshots are pinned for queued jobs, including linked child versions.
- SQLite queue with idempotency keys, retries, leases and recovery of expired leases; job state and successful business actions commit together.
- Scheduled `task_due_today` workflows are enqueued and processed by the worker; manually enqueued jobs are supported.
- Two-person workflow draft approval: with policy enabled, the workspace owner must approve a draft edited by a different user before publication. A changed draft invalidates approval.
- Direct workflow PATCH/initial active creation, rollback and form-managed automation changes are blocked when approval is enabled. Workflow definitions can still be saved as drafts.

### Microsoft 365 adapter (limited)
- Admin-configured outbound form response mappings to SharePoint Lists or Excel table rows in a SharePoint workbook.
- Form submissions enqueue a local outbox record in the same SQLite transaction.
- Manual sync in Data Setup and optional automatic sync on the local worker (`TASKAFDY_GRAPH_SYNC_AUTO=1`).
- SharePoint item links saved when returned by Microsoft Graph.
- Graph calls use an externally supplied **delegated** token (`TASKAFDY_GRAPH_ACCESS_TOKEN`); credentials are never saved in TaskAFDY SQLite.
- Failures stay visible in outbox with retry counts; submissions remain stored locally.

## Features still NOT fully closed

1. **Microsoft 365 live verification:** No Microsoft tenant or Graph token was provided; the Graph adapters have only mocked integration tests. The connector currently pushes new submissions *outbound*. It is **not bidirectional synchronization**, does not pull changes back from SharePoint, and does not resolve remote Excel edit conflicts.
2. **Remote delivery idempotency:** A remote write can succeed immediately before TaskAFDY loses power and records completion; retransmission may produce a duplicate in SharePoint or Excel. A fully idempotent reconciliation strategy and stable remote identifier column are still needed.
3. **Production-grade audit immutability:** Governance events and workflow journals are stored in local SQLite. They are not independently replicated, cryptographically tamper-evident, or certified for regulatory evidence preservation. They still depend on local database backup discipline.
4. **Queue coverage:** Queued scheduled and explicitly enqueued workflows have crash recovery; normal task/form event workflows remain synchronous for backward compatibility. Very long or distributed-running processes are not supported.
5. **Workflow output contracts:** Output mapping covers the two bounded created-record identifiers, not arbitrary structured child return payloads or persistent cross-execution variables.
6. **Browser E2E:** Chromium exists in the test host but navigation to a localhost browser session was blocked by its administrator. Therefore complete browser, accessibility, device, and production security E2E tests **were not completed**.
7. **Data setup scope:** Custom collections are workspace scoped; they do not yet have a graphical workflow action palette, and no remote SQL server or database migration wizard is supplied.
8. **Formal security review:** The unit/integration tests are not a substitute for independent security, load, concurrency or compliance testing.

## Microsoft 365 setup

Set `TASKAFDY_GRAPH_ACCESS_TOKEN` on the **server process**, using a valid delegated token issued for an authorized Microsoft user; grant Microsoft Graph/SharePoint permissions appropriate to the configured list and workbook. Set `TASKAFDY_GRAPH_SYNC_AUTO=1` to attempt outbound sync automatically while the server runs; otherwise Admin → Data Setup → Sync queued responses starts a manual sync. Tokens expire and must be renewed outside the app. Do not paste token values into the Data Setup fields, logs, support tickets, or client-side JS.

From Admin → Data Setup → Configure connection select an internal form, select SharePoint List or Excel table, enter the corresponding Microsoft Graph resource IDs and field-to-column map as JSON, and save. Names must match actual destination columns/table order. Excel table rows are **appended**, not merged with existing rows. A Microsoft tenant and a real delegated token are required to verify behavior.

## Approval workflow

Admin → Data Setup → enable "Require approval before workflow publication" (owner only). Create new workflows paused. Editor: Save draft. A **different workspace owner** opens the workflow and clicks "Approval status / Approve". Editor: Publish draft. If the draft changes, approval is invalidated. **Single-owner workspaces cannot publish their own changed drafts with approval enforced.** Add a separate administrator/owner and ensure a different owner approves, or do not enable this switch until staff responsibilities are configured.

## Database setup and installation

1. **Stop your existing server**. Do not delete your v4.3 installation or source database.
2. Make a **verified backup** of the live database using the original `manage.py backup` or the backup scripts; retain an off-machine encrypted copy.
3. Extract this v4.4 ZIP to a **separate folder**. Configure `TASKAFDY_DB` to a **copy** of your original database. Never point a test instance at the only live copy.
4. Start `python server.py` or the provided local launcher. `init_db()` creates the new schema without clearing historical records. Verify submissions, invoices, workflow versions and roles before any deployment cutover.
5. Run `python -m unittest discover -s tests -q`. On Windows use `py -m unittest discover -s tests -q`.
6. Stop the server before restoring with `python manage.py restore --input <backup-file> --server-stopped` (after setting `TASKAFDY_DB` appropriately).
7. Restore verification and migration tests are synthetic. **A migration rehearsal using your real historical database has not occurred** because that database was not provided.

## Validation completed

- Full local Python test suite: 149 tests passed (including inherited integration tests and regression cases; see QA_V4_4.md for current verified count).
- JavaScript syntax validation and ZIP CRC integrity verified.
- v4.3 fixture migrates and restores, preserving original user/workspace records.
- Microsoft Graph export tests use mocked transport; **not live tenant**.
- Full Chromium browser E2E blocked by environment policy; **not passed**.

## Known operational limits

TaskAFDY is designed as a local-first SQLite web app, not a multi-server distributed job cluster. Workers require a running application server. Excel workbook API endpoints can require delegated Microsoft Graph permissions that differ from SharePoint List permissions. Form submissions are never deleted simply because a sync fails.
