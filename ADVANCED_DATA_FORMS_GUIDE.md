# TaskAFDY Studio v4.9 — Advanced Data Setup & Forms Guide

## What changed

v4.9 upgrades the existing TaskAFDY application. All collection records remain in
the workspace-scoped SQLite `data_records` table as validated JSON. New Pages
remain logical database tables, not user-supplied SQL or physical SQL tables.
Old form responses continue to reference immutable field snapshots.

## Create a new database-backed Page

1. Sign in as a workspace owner or administrator.
2. Open **Admin → Data Setup → New page or form**, and choose **New Page**.
3. Enter a name, description, and lowercase unique identifier.
4. Add one or more fields. Available types are Text, Email, Number,
   Date, Yes/No, Dropdown, and Linked record.
5. For a Dropdown, enter a comma-separated set of distinct choices.
   For Linked record, choose an existing unarchived collection.
   Optional field settings include maximum text length and numeric bounds.
6. Create the page. Open it through the Custom Pages navigation section.
   Add records using the New record button. Linked-record inputs show permitted
   records from the target collection.

**Data safety:** Adding optional columns preserves existing records. Removing
or changing the type of columns containing records is blocked. New required
columns cannot be added to a collection with existing records. Existing values
must satisfy any tightened validation rules.

## Grant employee or viewer access to a Page

In **Admin → Data Setup**, choose **Access** beside a custom page. Owners and
administrators always have full access. Optionally allow:
- Members to view the page.
- Members to create and update records.
- Viewers to view the page (read-only).

Employees cannot change page permissions or collection schemas. A member must
have permission to read the linked target collection before writing its linked
record ID. Archived collections and pages are not displayed to employees.
Pages are private to administrators by default.

## Advanced form visibility

Open **Form Builder**, select a field, and use **Configure AND / OR rules** in
Field Properties. Add up to eight comparisons referring only to earlier dropdown,
radio, or checkbox fields. A condition can refer to an earlier field that is
itself conditional, making chained visibility possible.

Use **ALL** for AND, **ANY** for OR, and choose Equals or Not equals. Fields
whose source fields are hidden also remain hidden. Hidden fields do not
contribute answers to submissions. The server validates all conditions,
independently of the browser.

## Configure form autofill

1. Create a Data Setup collection with a reliable **unique lookup value**, such
   as an internal staff ID, and add a matching record.
2. If employees will use autofill, publish the source Page for the **member**
   role with read permission. Keep write permission disabled if unnecessary.
3. Open **Form Builder** and add a lookup field (text, email, number or dropdown)
   and one or more destination fields.
4. Choose **Autofill setup**, select a source collection, the form lookup field,
   the source lookup column and the destination field mappings.
5. Save or publish the form. Employees enter the lookup value, then press
   **Autofill from records**.
6. Values are populated only from the same workspace, only from a collection
   the employee is authorized to view, and only for the explicitly mapped
   fields. Duplicates or missing matches display an error.

Autofill is an explicit lookup, not background web crawling or a remote API
call. The existing external data import connector may update a Data Setup
collection first; the form lookup then uses the local copy. The original
submission and its versioned field snapshot remain intact.

## Offline operation and installation

TaskAFDY's Python server and SQLite database are local. Core tasks, forms,
pages and workflows continue without internet connectivity **while the
local server is running**. SharePoint, remote webhooks and remote data fetches
still need a network connection when invoked.

Before installing v4.9, back up your existing SQLite database and run the
upgrade against a copied database in a separate folder. Do not overwrite the
previous release or your only data copy. See `BACKUPS.md`,
`OFFLINE_OPERATION_GUIDE.md` and `ACCEPTANCE_CHECKLIST.md`.

## Important limits

- Relationships are validated logical links to an existing record ID, not
  physical SQL foreign-key columns or cascading cross-collection deletes.
- Custom pages have basic record grids and role settings; a full visual
  relationship/query designer and per-record ACLs are future work.
- Autofill supports exact-match lookup of locally managed collection records;
  uniqueness is checked at lookup time, not by an enforced collection index.
- v4.9 does not complete bidirectional SharePoint/Excel synchronization,
  an independent security assessment, or installed-device acceptance testing.
