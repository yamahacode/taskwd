# Production acceptance steps — TaskAFDY v5.0

**Never test against the only copy of live data.**
1. Shut down the current installation; create and verify a SQLite backup with the existing backup tools, including attachments and runtime configuration.
2. Run `python verify_upgrade.py --database /absolute/path/to/backup.sqlite3`. This tests a *copy* and restores the pre-upgrade copy. Confirm all results are `ok: true`.
3. Start v5.0 with an isolated staging database path (`TASKAFDY_DB`) and verify counts of Work Items, forms, submissions, invoices, workflow history, data collections and record links before/after.
4. On your actual computer, install Playwright in a test Python environment and run `python tests/browser_native_acceptance_v481.py`; then manually test custom pages, Form Builder, workflow drag-and-drop, a complete submission-to-task workflow and the integration controls in your installed browser.
5. On a test tenant, create a SharePoint List and Excel table with a `TaskAFDYKey` column. Set the least-privilege `TASKAFDY_GRAPH_ACCESS_TOKEN` in the server environment (never in the UI). Verify create/update on both sides, stable keys, a simultaneous-edit conflict, Excel table reordering, token expiry, retry after network loss, and no duplicate inserts.
6. Confirm Microsoft Graph permissions, consent and credential renewal strategy; the built-in token is an externally supplied token and is not auto-refreshed.
7. Arrange an independent security assessment of authentication, data segregation, backups, webhooks, uploads, audit protection, external URLs, Graph integration and reverse-proxy/TLS settings.
8. Complete a verified restoration of a pre-upgrade backup on a separate machine; confirm record counts and history. Keep backup retention and offline restore procedures documented.
9. Approve go-live only when all items pass and known Excel concurrency/idempotency risks are addressed for your production usage.

**Known limitations:** external services require internet, while core local features require only the local Python server; two-way sync is for managed Data Setup collections, not form submissions; remote deletions are never applied.
