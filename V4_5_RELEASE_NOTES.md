# TaskAFDY Studio v4.5 — Dynamic Pages and Forms

## Delivered
- Admin → Data Setup → **New page or form** two-stage wizard.
- Page: creates a workspace-scoped managed collection with typed columns and an admin custom page in navigation; create/edit records and copy an existing record into a new entry.
- Form: creates a draft in the existing versioned internal Form Builder, with typed fields and existing form submission and workflow trigger infrastructure.
- Add column: safe UI for adding fields to active collections. Existing records retained, new required columns forbidden when records exist.
- Input validation (field keys, types, required fields), workspace permission checks, CSRF, duplicate page-slug conflict handling and archiving.
- Original Work Board task-card drag-and-drop, Form Builder drag-and-drop and Workflow Builder condition/action drag-and-drop remain unchanged.
- Existing Workflow Builder already supports adding conditions, actions, and custom controls; editing connected forms may be restricted by enabled approval policy.

## Important scope and limitations
- Dynamic pages are admin-only in this release. Publishing generated pages for employee/self-service access requires a separate permissions feature.
- Managed collections are **logical typed tables backed by validated JSON records** in SQLite, not physical SQL tables dynamically created through arbitrary DDL.
- Forms use existing versioned forms/submissions tables, not one physical table per form.
- The field builder supports text, number, checkbox/boolean, date and email. Use the existing Form Builder for additional types and conditional visibility.
- "Copy as new" prepopulates a record from another record within the same custom page, not from external websites.
- Webhooks and load/collect data from external web pages are **not implemented**. They require domain allowlists, authentication, SSRF protections, rate limits, data provenance and privacy safeguards.
- No live browser drag/drop certification or full production security audit. Original design drag/drop handlers verified in source; unit/integration tests don't simulate real pointer gestures.
- Microsoft 365 integration remains subject to live credentials/permissions testing and has no full bidirectional sync.

## Running
Follow QUICK_START.md. First make an independent backup of any production database before trying this release. Install and test in a separate directory. The SQLite schema creates the new dynamic_pages metadata table on startup.

## Testing
Tests are in tests/test_v45_builder.py plus the existing suite. Review the new API endpoint /api/w/{workspace_id}/data-builder and Data Setup controls.
