# TaskAFDY Studio v4.8 — Workflow Assurance

**Status: staging candidate; not yet independently certified for production.**

Built on the user's v4.7.1 local-first application. Does not bundle the user's
original production SQLite file. Keep the old installation and a verified offline
backup before updating.

## Changes delivered

1. **Durable task/form events:** Task creation, task status changes, task priority
   changes, Work Item creation, invoice paid, and form submission now insert
   SQLite workflow jobs in the same transaction as their originating records.
   The HTTP handler tries to process the jobs immediately after committing.
   If the local process stops between commit and execution, the existing
   scheduler reclaims and resumes pending jobs after the server restarts.
2. **Pinned event and definition:** Jobs capture a copy of the entity values
   that triggered the event, the actor, and published workflow/child versions.
   Disabled/archived child workflows are excluded from new execution pins.
3. **Append-only protection:** SQL triggers block UPDATE/DELETE of historical
   workflow runs, parent-child run links, published versions, and governance
   audit records. This intentionally disallows modifying published versions
   even in development tests; tests were adapted to simulate real failures.
4. **Admin verification:** Admin → Data Setup has a Verify audit integrity action
   backed by `GET /api/w/<workspace_id>/audit-integrity`.
   The check runs SQLite integrity_check, foreign_key_check, and checks audit
   guard presence.
5. **Safe migration rehearsal:** `verify_upgrade.py --database PATH` opens the
   input DB read-only, creates a temporary SQLite backup, applies the new schema
   only to the temporary copy, compares preexisting rows, validates integrity,
   and rehearses restore. JSON results contain counts, not business data.
6. **Additional testing:** New regression tests cover event recovery, saved
   event values, version-pinning, append-only guards, access restrictions,
   CSRF, Origin/Host validation, and a browser-rendered UI smoke scenario.

## Automated verification

- Full Python regression suite: **213 passed, 0 failed**.
- Chromium UI smoke (JavaScript test bridge to actual Python server): **passed**
  for registration, navigation and Work Board drag-and-drop.
- JavaScript syntax: 5 source files passed; top-level Python compilation passed.
- Synthetic v4.7.1 database upgrade and restore: 39 tables and 8 rows,
  no modified historical rows or detected integrity problems.
- Synthetic v4.3 fixture backup/restore test: passed.

## Verification limitations

- **Real historical DB:** Not supplied. The rehearsal has been exercised with
  a synthetic database created by original v4.7.1 code containing a workspace,
  employee, task, client, invoice, form, and form submission. That is not proof
  that the user's real historical database will upgrade cleanly.
- **Browser:** Browser JavaScript/UI interaction smoke uses headless Chromium
  with a JS-to-local-backend test bridge because direct navigation to localhost
  is blocked in the test environment. Registration, dashboard/task navigation,
  board drag-and-drop, and Forms/Workflow Builder navigation were exercised.
  Native browser-to-local-server, Form Builder drag/reorder, file uploads and
  all admin modal flows still require target-device acceptance testing.
- **Security:** Dedicated automated negative tests cover roles, CSRF, Origin,
  Host, and private-response caching. This is NOT an independent penetration
  test, comprehensive concurrency assessment, or production certification.
- **Audit durability:** Triggers protect against ordinary SQL DML, not a person
  with operating-system access who can alter SQLite files, delete databases,
  drop triggers or modify backups. For stronger assurance use encrypted,
  access-restricted, off-device or write-once audit backups/anchors.
- **Crash recovery:** The job lease and action changes are committed atomically.
  External side effects need receiver-side idempotency; a network connection
  or computer loss cannot be fully simulated by these unit tests. The local
  Python server must be running for queued jobs to execute.

## Migration guidance

1. Stop the old server and create a verified backup of its SQLite database.
2. Keep v4.7.1 and the backup untouched.
3. Run from the v4.8 directory:
   `python verify_upgrade.py --database /absolute/path/to/your/taskafdy.sqlite3`
4. If the JSON report is not `ok: true`, DO NOT proceed with replacement.
5. Copy your database into an isolated staging installation, set TASKAFDY_DB
   to that copy, launch v4.8 and test Forms, Work Items, Workflows and reports.
6. Verify Admin → Data Setup → Verify audit integrity, execute workflows, confirm
   historical records and backup restoration, then evaluate any live upgrade.

## Unfinished production acceptance items

- Native full-browser interaction test on target OS and installed package.
- Migration rehearsal and restore using a copy of user's actual historical DB.
- Independent security assessment, concurrent execution/load testing, and
  protected off-device audit retention.
