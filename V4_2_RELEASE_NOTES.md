# TaskAFDY Studio v4.2 — Workflow Safety Upgrade

Built from the user-provided TaskAFDY v4.1 Focused UX Local source ZIP.

## Implemented
- Admin-only linked workflow action with same-trigger child selection, input field-to-control mapping and `fail`/`continue` child failure handling.
- Child-only reusable workflow setting to avoid automatic duplicate execution from an event.
- Circular workflow link validation, runtime cycle guard, maximum nesting depth 12, and workspace isolation.
- Version history snapshots on new workflow creation, successful editing, and rollback. Existing v4.1 workflows receive an initial version during database startup migration.
- Validation endpoint and visual Validate button. Saving / restoring always invokes server-side validation.
- One-click rollback: appends a new version; prior version snapshots remain available.
- Parent-child execution logs with recorded workflow version; transaction savepoints revert failed workflow actions.
- Admin-only XLSX export of internal form responses (Excel file, literal text cells, no macros).
- Original forms, conditional visibility, form submission automation, work items, tasks, invoicing, and local app infrastructure preserved.

## Known limits / not yet implemented
- **SharePoint Lists and SharePoint-hosted Excel synchronization are not connected.**
  These need an authorized Microsoft 365 account, tenant/application permissions, OAuth handling, and conflict rules.
- Generic admin-managed database collection CRUD is not in this release.
- Complex output mappings (child workflow results mapped to parent custom variables) are not in this release.
- Child input mappings currently accept fields from the same triggering entity and map into child custom controls.
- Linked workflows must share the same trigger. Nested linking is capped at 12 levels.
- Child failure logs may not be retained if the parent workflow fails and rolls back the outer savepoint.
- The scheduler performs runs synchronously; this is not a persistent durable job queue for long-running workflow work.
- The ZIP does not include your previous SQLite business database. **Do not overwrite existing local data.**
- Microsoft 365 and live UI browser testing were not performed.

## Installation / recovery
1. Back up the original ZIP and the live SQLite database from the old installation first.
2. Extract the v4.2 ZIP to a **new folder**. Don't replace the v4.1 folder while users are working.
3. Follow `QUICK_START.md` for your operating system. The application performs non-destructive schema migrations on startup.
4. To retain historical submissions, copy the existing SQLite database into the new installation's configured data path **only after taking a backup**, and stop the old application before transferring.
5. Use Workflow Studio → select a workflow → Version history / Validate / Run linked workflow.
6. Create a reusable child workflow first, save it, then select it as a Run linked workflow action in the parent.
7. For surveys, use the existing internal Form Builder; admins can export form responses from the Responses view.

## Smoke tests
`python -m unittest discover -s tests -q`

The supplied package excludes live user records and credentials.
