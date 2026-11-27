# v4.7 QA checklist

Automated: **200 tests passed, 0 failed** in final regression run.
- Outgoing hook creation and secret non-disclosure; invalid hosts rejected.
- Workflow `send_webhook` action queues delivery; HMAC signature verified in a mocked delivery transport; 2xx completion and retryable 5xx.
- Admin authorization and workspace isolation.
- External JSON list mapping, update-in-place, lookup autofill, atomic validation failure.
- HTML first-table parsing and readonly SQLite copy import.
- Source required-field mapping validation; reject private DNS resolutions and unapproved hosts.
- JavaScript syntax checks (`node --check`), Python compilation, ZIP integrity and legacy regression tests.

Staging verification still required:
1. Restore a copy of the v4.6 database and confirm all workflows/versions/forms/submissions.
2. Enter real allowed HTTPS hostnames in the server environment; check TLS and DNS restrictions.
3. Configure your receiving endpoint, verify HMAC signature, test 2xx/4xx/5xx, rotate secret and inspect retries.
4. Connect a real JSON API and a real public static HTML table, verify field types and permission scopes.
5. If using SQLite import, test against a copy of the authorized database under a read-only directory.
6. Verify automatic refresh after restart, disabled connectors, and linked-record updates.
7. Browser-test admin modal creation, Workflow Builder selection, import logs, and autofill.
8. Scan logs/backups for leaked credentials, verify private backup storage, and perform an independent security review.

No real third-party URLs or credentials were used in automated tests. Never claim production sign-off based on mocked transports alone.
