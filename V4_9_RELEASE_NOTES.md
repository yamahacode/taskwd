# TaskAFDY Studio v4.9 — Advanced Data Setup & Forms

**Release type:** staging / development, based on v4.8.1 Extended QA.

## Delivered
- No-code collection relationships: `relation` field type, linked collection,
  record existence and workspace checks. UI chooser lists records visible to
  the current user.
- Advanced typed fields: dropdown choices, text length bounds, number
  min/max limits, with server-side validation and safe schema updates.
- Dynamic custom-page access: separate member/viewer read permissions and
  optional member write permission, enforced on every request. Pages default
  to administrator-only access.
- Forms: chained conditional visibility, visual AND/OR editor with up to 8
  comparisons and Equals/Not equals; hidden answers omitted by server.
- Form autofill: admin-configured local collection lookup and target-field
  mapping; role-scoped authenticated lookup with duplicate/missing-record
  errors and no arbitrary SQL access.
- Compatibility: versioned forms and historical submissions retained;
  existing task, workflow, Webhook, SharePoint outbound and offline-local
  functions remain in the package.
- Fixed custom page view title and Copy as New to produce a new record.

## Changes to database schema
- `dynamic_pages.read_roles_json` and `dynamic_pages.write_roles_json` added
  with admin-only defaults.
- `forms.autofill_json` added with an empty default.
- Additional field metadata remains inside the pre-existing managed
  collections' `fields_json` columns. New form conditions are stored
  inside the existing form definitions.
- No existing collection record or form submission data is dropped by these
  migrations.

## Setup and verification
See `ADVANCED_DATA_FORMS_GUIDE.md` and `QA_V4_9.md`.
Keep the existing SQLite database backed up; test a copy before installation.
Use the normal TaskAFDY Windows/macOS/Linux local launcher.

## Out of scope / not certified
- Physical SQL table creation from browser input.
- Per-record custom-page permissions, enforced unique lookup indexes,
  nested arbitrary condition trees, or live remote autofill.
- External two-way SharePoint/Excel synchronization and native PostgreSQL,
  MySQL or SQL Server connectors.
- Installed-device browser acceptance, migration of your actual production
  database and independent production security testing.

Core local functionality remains available without the internet when
the local TaskAFDY Python server is running.
