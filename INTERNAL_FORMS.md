# TaskAFDY Studio v3.8 — Internal Forms

This release adds an **internal employee Form Builder** to the existing local TaskAFDY app. It is **not a public form service**: users must sign in and be members of a workspace. There are no anonymous or external-customer submission links.

## Where to find it

- **Admin → Form Builder** (workspace owners/admins): Create, edit, publish, unpublish, archive forms, inspect responses and set review status.
- **Workspace → My Forms** (members who are allowed to submit): Browse published internal forms, fill and submit them, and review their own submission history.
- **Admin → Workflow Builder** (workspace owners/admins): Connect a published form to an automation with the `Form submitted` trigger.

On smaller screens, open **More** for Admin links. The mobile form designer provides a tap-to-edit field settings sheet.

## Create an internal request form

1. Sign into TaskAFDY as the owner/admin of the correct workspace.
2. Navigate to **Admin → Form Builder**, choose **New form**, set the form name and instructions.
3. Add fields by clicking the field library or dragging fields onto the canvas. The library includes short text, long text, email, number, date, dropdown, radio/single choice, checkbox, and file attachment.
4. Click a field to edit its label, unique field key, hint, placeholder, required state, dropdown choices, and conditional visibility. Use the up/down controls or drag the fields to reorder.
5. Set which employee roles may submit: owner, admin, and/or member. Viewer access is intentionally excluded.
6. **Save draft**, then **Publish** when ready. Members see published forms only in workspaces they belong to.

**Conditional visibility:** A field may depend on an **earlier** dropdown, single-choice, or yes/no field. Chained dependencies are not supported in this version. Hidden values are excluded from saved answers on the server. Required fields are enforced only while visible.

**File uploads:** PDF, PNG, JPG/JPEG and plain UTF-8 TXT files up to **512 KiB per file**. Files are stored in the **local SQLite database**, subject to authenticated workspace/submitter access controls. Backing up the SQLite file also backs up attachments.

## Connect a form to a workflow

Open **Admin → Workflow Builder** and create or edit a workflow.

- **Trigger:** `Form submitted`. Choose the form from the workspace forms selector.
- **Optional conditions:** Compare selected `answer:<field_key>` values for supported field types.
- **Actions:** `Create Work Item`, `Create Task`, or `Set review status`.
- **Answer substitutions:** Supported text fields may use placeholders such as `{{answer.request_title}}`, `{{form_name}}`, and `{{submitter}}`.

Example: Employee submits an **IT Equipment Request** form → engine creates a new Work Item with the submission title → creates a Task linked to it → sets submission status to **In review**. All of this happens within the existing SQLite transaction and is recorded in workflow run history.

**Important:** In this version, a "review status" is a tracking state, **not** a multi-step human approval or notification process. External/public submissions, emailed form links, arbitrary scripting, SMS, and webhooks are not included.

## Security and access

- All form API routes are behind authenticated TaskAFDY session and workspace checks.
- Owners and admins manage definitions and can review workspace responses.
- Authorized members fill published forms; each member can only view their own responses.
- Viewers cannot submit forms. Cross-workspace access is denied.
- Workflow definitions are admin-controlled and cannot run user-supplied code.
- Changes to a form create a new version; each submission saves a snapshot of the field definition to preserve historical context.
- File references are validated by form, field, workspace, and submitter.
- Authentication is local. For access from another device, secure your LAN and enable HTTPS for a fully installed phone PWA.

The software is a local-first starter, **not a formally security-audited or production-approved platform**. For sensitive employee data, apply your organization's retention, encryption-at-rest, backup, and access-control policies before operational use.

## Local data & upgrades

The database file is `data/taskafdy.sqlite3`. **Before upgrading**, stop your previous TaskAFDY server and copy the database file to a safe backup location. Extract v3.8 into a new folder, then copy the old database file into the new folder's `data/` directory. The app creates the new form tables on startup without deleting existing Work Items, Tasks, invoices, or workflow rules.

**If a new workspace membership does not appear immediately**, use the workspace switcher's refresh option or sign out and back in.

## Error handling

The server rejects malformed field definitions, duplicate or invalid field keys, invalid dropdown conditions, unknown answer fields, missing required answers, unsupported files or file sizes, reused uploads, cross-workspace requests, and unauthorized submissions. All submitted answers are checked on the server even if client-side validation was bypassed.

Workflow action errors roll back their action sequence and are visible in **Admin → Workflow Builder → Execution History**. Form submission records remain available for troubleshooting subject to access permissions.

## Tests

```bash
python -m unittest discover -s tests -q
```

The v3.8 suite includes tests for role permissions, form publication, field validation, conditional visibility, file attachment isolation, workflow-triggered Work Item and Task creation, submission review, and the existing application features.

## API summary (authenticated only)

| Endpoint | Main purpose |
|---|---|
| `GET /api/w/{workspace}/forms` | List forms visible to current member |
| `POST /api/w/{workspace}/forms` | Owner/admin creates form |
| `GET, PATCH, DELETE /api/w/{workspace}/forms/{form}` | Read, edit or archive form with role checks |
| `POST /api/w/{workspace}/forms/{form}/submissions` | Submit a published form |
| `POST /api/w/{workspace}/forms/{form}/uploads` | Stage attachment for current member |
| `GET /api/w/{workspace}/forms/{form}/submissions` | Authorized response listing |
| `GET /api/w/{workspace}/my-form-submissions` | Employee's own submission history |
| `GET, PATCH /api/w/{workspace}/form-submissions/{response}` | Read submission / admin review status |
| `GET /api/w/{workspace}/form-files/{attachment}` | Authenticated protected file download |
