# TaskAFDY Studio v4.9 — Quality Assurance Results

**Status:** Staging release. This QA covers a controlled local test environment, not an installed production environment.

## Automated checks

- Full regression suite: **234 tests passed, 0 failed** (`python -m unittest discover -s tests -q`).
- Python compilation: five core application modules passed.
- Frontend JavaScript: all five bundled JavaScript source files passed `node --check`.
- Chromium interactive smoke test: passed using the controlled local API bridge.

## Browser smoke scenarios passed

- Register and sign in to the local test application.
- Open main navigation, Work Board and Workflow Builder.
- Drag tasks on the Work Board and drag fields in the Form Builder.
- Create a custom page and add a record via Data Setup.
- Configure an advanced multi-condition form visibility rule.
- Open the Form Builder's Autofill setup, configure local record mapping, and run a form autofill lookup.

**Limit:** The test browser connects to the local Python backend through a controlled test bridge. Normal network navigation on an actual installed Windows/macOS/Linux browser remains an acceptance requirement.

## New feature/security coverage

- Page read and write role enforcement for members and viewers.
- Workspace-scoped relation targets and linked-record existence.
- Validation of dropdown choices, text lengths, and numeric bounds.
- Schema change protection for existing collection records.
- Chained AND/OR conditional visibility and hidden-answer rejection.
- Authenticated, role-scoped autofill; safe handling of missing/duplicate matches.
- Existing workflow and webhook regression tests.

## Database compatibility

A migration rehearsal used a database created by the v4.8.1 application containing synthetic pages, collection records, forms, and form submissions. After v4.9 schema initialization, those records and answers remained present; new form and page permission columns were created. The untouched pre-upgrade backup retained its original SHA256 digest.

**Limit:** The user's historical live SQLite database was not supplied, so its migration/restore cannot be certified.

## Offline behavior

All new page, relationship, visibility, and local autofill capabilities use the local SQLite database and Python server. They do not require internet access while the server is running. External SharePoint/webhook/website interactions still require connectivity.

## Not certified

- Installed-device browser/device and accessibility acceptance.
- Migration and restore against the user's actual production database.
- Independent security assessment, penetration test, and production concurrency/load test.
- Live Microsoft 365 and other third-party integration testing.

**Installation safety:** Back up the previous SQLite database and use a separate staging folder. Test a *copy* of business records before replacing the installed version.
