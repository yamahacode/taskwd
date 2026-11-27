# TaskAFDY Studio v5.1.2 — User & Administrator Guide

TaskAFDY is a **local-first business management application**. It combines team work, tasks, calendars, clients, invoices, private forms, workflows, managed collections and integrations in one workspace. Core operations run with the Python server and local SQLite database; cloud connectors need connectivity.

## Navigation and day-to-day use

| Page | Main use | Typical actions |
|---|---|---|
| Overview | Workspace dashboard | Review assigned work, overdue tasks and activity |
| Work Items | Group related business work | Create/edit work items and connect tasks |
| My Tasks | Personal and workspace tasks | Assign, prioritize, set dates, comment, use checklists |
| Work Item Board | Kanban task status | Drag task cards between lanes |
| My Day | Daily focus | See work due and assigned |
| Calendar | Team and personal events | Create/view events and due dates |
| My Forms | Employee requests/surveys | Submit published internal forms, view own submissions |
| Clients | Client directory | Create/update client information |
| Invoices | Local billing | Invoice line items, PDF exports, paid status; optional SMTP email |
| Team | Workspace users | Invite members, assign owner/admin/member/viewer permissions |
| Insights | Summary analytics | Read dashboard information (not a dedicated survey analytics suite) |
| Activity | Workspace log | View recorded business activity |
| Admin | Workspace controls | Administration and access settings |
| Form Builder | Internal forms | Create drafts, fields, conditions, publish and review submissions |
| Workflow Builder | Business automation | Configure triggers, conditions, actions, child workflows, version approval |
| Data Setup | No-code data & integrations | Create pages/collections, configure fields, records, access, SharePoint/Excel, webhooks and source imports |
| Settings | User and workspace preferences | Change available local settings |
| Help & Documentation | Built-in help | Setup, features, backups, restore, troubleshooting |

## Creating a new form or custom page

1. An owner or administrator opens **Admin → Data Setup**, chooses **New page or form**, and selects the required type.
2. Provide the label/description, then define field labels, stable keys, types, required constraints and validation.
3. For custom pages, configure collection relationships and permitted view/edit roles. These are *logical SQLite-backed collections*, not arbitrary physical SQL tables.
4. For forms, use **Form Builder** for visibility conditions, dropdown choices, preview, publish, response review, and optional database-backed autofill.
5. Connect a form to automation in **Workflow Builder** when a submission should create a task, Work Item or other supported action.
6. Test a submission or record against a staging database before publishing.

Existing form responses retain the submitted form version and original answer snapshot. Remote corrections are tracked in a revision history; a remote edit should not silently replace an original employee answer.

## Workflow Builder

- Choose an event trigger: task create/status/priority/due today, Work Item create, invoice paid, internal form submitted, or incoming webhook received.
- Define supported conditions and sequential actions. Some actions create tasks, Work Items, comments, review updates or outgoing webhooks.
- A workflow can call another enabled workflow with input/output mappings; circular links are blocked.
- Save drafts, validate, publish and review version history. Where configured, a different authorized administrator must approve publication.
- Inspect execution history and queued jobs when debugging. Versioned queued jobs help preserve execution context after server interruption.
- **Limits:** This is not a general programming-language engine. It has bounded numbers of conditions/actions, no arbitrary SQL or scripts, no general long-running human approval step, and no fully generic IF/ELSE branching graph.

## Integrations

- **Incoming webhooks:** configure an endpoint and secret under Data Setup. External senders must provide a valid Bearer token and unique delivery key.
- **Outgoing webhooks:** configure an allowlisted HTTPS destination, then add *Send outgoing webhook* to a workflow. Failed deliveries are tracked for retries.
- **External data sources:** import from approved JSON APIs, static HTML tables, or read-only SQLite sources. Field mappings transfer records into managed collections, where lookup/autofill can use imported values.
- **Microsoft 365:** Data Setup collections and internal-form submissions can be synchronized with mapped SharePoint Lists or Excel tables using a server-provided Microsoft Graph access token. Conflicts are recorded for human attention; deletion is not automatically propagated.
- **Connectivity:** offline use does not perform live remote calls; check outboxes and sync logs after connectivity returns.

## Roles and privacy

Owner/admin can configure protected administrative functions. Members can participate in workspace operations and submit permitted internal forms; viewers receive limited read-only access. Custom pages have additional view/write role settings. Workspace permissions are enforced by the backend, not merely hidden by the UI.

Form responses can contain employee information; do not distribute the database, export files, screenshots or backup files without authorization. Secrets belong in server environment variables, not in client-side fields.

## Backups, upgrade and offline use

Run a consistent SQLite backup with:
```bash
python manage.py backup --output backups/taskafdy-manual.sqlite3
python manage.py verify --file backups/taskafdy-manual.sqlite3
```
For restoration **stop the server first**:
```bash
python manage.py restore --input backups/taskafdy-manual.sqlite3 --server-stopped
```

Install and configure database locations using `DATABASE_INSTALL_BACKUP_GUIDE.md`. **Do not point staging and live instances at the same SQLite file.**

The PWA caches application-shell assets, *not the business database*. If the Python server is stopped, the UI may remain visible but records cannot be opened or saved.

## Troubleshooting and acceptance

- Server unavailable: restart TaskAFDY's Python launcher and retry local connection.
- Permission denied: verify workspace and page/form role assignments.
- Invalid form: inspect required fields, conditions and field definitions.
- Workflow not executed: check published state, trigger matching, queue status and run logs.
- Data source error: validate allowlisted HTTPS host, field mappings, credentials and import history.
- SharePoint conflict: review local and remote changes before deciding which side to retain; there is no general automatic conflict-resolution policy.
- Before production: perform a backup-to-second-device restoration, real historical-record comparison, actual installed-browser tests, authorized tenant sync tests and independent security assessment.

For the latest findings, see `FULL_APP_AUDIT_V5_1_2.md`. For database installation and historical acceptance steps, see `DATABASE_INSTALL_BACKUP_GUIDE.md`.
