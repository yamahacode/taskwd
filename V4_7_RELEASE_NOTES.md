# TaskAFDY Studio v4.7 — Outgoing Webhooks & External Data Sources

## Delivered
- Outgoing webhooks: admin-managed HTTPS destinations, one-time signing secret, signed `X-TaskAFDY-Signature: sha256=...`, per-delivery ID, payload field allowlist, asynchronous SQLite outbox, exponential retry with status/error logs, and disabled-endpoint handling. Workflow Builder action: **Send outgoing webhook**. The outbound URL is pinned when the delivery is queued.
- External JSON: pull JSON list results from an approved HTTPS URL. Optional dot-separated path such as `data.items`. Bearer token from a server environment variable (`TASKAFDY_CONNECTOR_TOKEN_*`).
- External HTML: parse the **first HTML table** from a non-JavaScript public web page, using its header row as column names.
- External SQLite: server-operator-approved filename inside `TASKAFDY_EXTERNAL_DB_DIR`, read-only SQL `SELECT` from one validated table. **No arbitrary SQL**.
- Import to admin-managed Data Setup collections with typed source → destination field mappings, source unique keys, update-in-place for previously imported rows, max 100 rows per import and 512 KB per remote response, no deletion of absent records, and import history.
- Manual **Collect now** and optional automated refresh (every 5–10080 minutes).
- **Autofill by ID**: select an imported record in Admin → Data Setup and prefill a **new custom-page record** (review before saving). Employee form autofill and live per-keystroke lookup are not included.
- Server-side validation, admin-only configuration, workspace scoping, safe error reporting, and database migrations that create only additive tables.
- Existing forms, work items, workflows, incoming webhooks, and Microsoft 365 modules retained.

## Getting started

Back up your existing `data/taskafdy.sqlite3` and files first. Extract v4.7 into a **new directory**. Start it using existing Quick Start instructions and test it against a **copy** of your v4.6 database.

The **server operator** must explicitly authorize external hosts before administrators can add external URLs:

```
TASKAFDY_INTEGRATION_ALLOWED_HOSTS=api.example.org,webhooks.example.org
```

Only **HTTPS on port 443**, exact listed DNS hosts, verified TLS, and public globally routed IP addresses are accepted. HTTP, loopback, private network IPs, URL credentials, and redirect following are blocked. DNS is resolved immediately before establishing a TLS connection and the verified numeric address is used for the socket.

For an API token, set `TASKAFDY_CONNECTOR_TOKEN_CONTACTS` in the server environment, and enter **that variable name only** in the integration form; the token itself is not sent to the browser.

For read-only local SQLite sources, set:

```
TASKAFDY_EXTERNAL_DB_DIR=/path/to/operator-approved/sqlite/files
```

Admin → Data Setup → **External data sources** → Add data source → Choose JSON API, HTML table or SQLite → Choose destination collection → Map destination columns to the matching external field names → Enter the source ID field → Choose manual or scheduled refresh → Save → Collect now. Source IDs must remain stable for updates to be matched correctly. The import updates only records previously linked to that source; manual records are never auto-matched.

To send outgoing webhooks: Admin → Data Setup → **Outgoing webhooks** → Create destination → Save the **one-time signing secret**. Workflow Builder → open an existing workflow or create a new one → add action **Send outgoing webhook** → choose destination → validate/publish as usual. Receivers should compare the HMAC-SHA256 over the exact raw UTF-8 request body with the `X-TaskAFDY-Signature` using constant-time comparison. Deduplicate using `X-TaskAFDY-Delivery`. Respond with HTTP 2xx to acknowledge. 408, 429, 5xx, network failure and timeouts are retryable (up to five attempts); other 4xx responses are terminal. Delivery is **at least once**, not exactly once.

## Data retention and security

- Webhook signing secrets are stored **in the local SQLite database** to support background signatures; protect database backups and filesystem permissions as sensitive credentials.
- Only explicitly chosen scalar entity fields are sent. Full incoming webhook payloads and form answers are **not** sent automatically.
- The integration source cache stores **only mapped, validated values**. It does not persist unmapped web/API columns. Logs do not expose tokens.
- External data is untrusted and field values are validated against the destination collection schema.
- Configuration and logs are scoped to authorized workspace administrators and protected by existing session and CSRF checks.
- Source URLs containing API tokens in query parameters are discouraged. Use a server-side bearer-token variable.
- The import cap is 100 rows per run; this release does not support pagination or incremental remote cursors.
- Scheduled imports run in the local server scheduler; if the server is off, the next due import is performed when it starts.
- Webhook deliveries are stored and retried after interruption; an HTTP request that succeeds immediately before a process crash may be sent again.

## Not included / requires further integration

- Dynamic JavaScript webpage rendering, browser automation, scraping arbitrary sites, authenticated website login, and downloading attachments.
- Direct PostgreSQL, MySQL, SQL Server, Oracle, or SharePoint database drivers. These systems may be integrated through their approved HTTPS JSON APIs; native connectors require separate credentials/drivers.
- Two-way remote database writeback, remote record deletion, webhook event replay controls supplied by the receiver, full native website autofill, or employee-form autofill.
- Live internet endpoint verification (this environment has no external network), provider-specific signatures, and independent production security certification.
- Full browser/UI interaction certification; JavaScript syntax and automated backend tests do not replace hands-on staging tests.

## Verification completed

- 200 automated tests passed, 0 failures in the final regression suite.
- JavaScript syntax validation passed for `app.js`, `workflow_ui.js`, `forms_ui.js`, and `connections_ui.js`.
- Python modules compiled; packaged ZIP integrity checked.
- Actual browser smoke navigation was **blocked by this environment** (`ERR_BLOCKED_BY_ADMINISTRATOR`), so UI interactions remain unverified.
- Network transport is verified with mocked HTTPS responses; no real external API, webhook destination, or Microsoft 365 tenant was contacted.

**Deployment status: staging/testing release.** Do not replace a production installation before validating a restored backup, running representative workflow actions, and testing external URLs with real credentials in your own environment.
