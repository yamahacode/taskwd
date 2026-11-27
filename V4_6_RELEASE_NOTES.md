# TaskAFDY Studio v4.6 — Incoming webhook integration

This is a direct upgrade of v4.5 Dynamic Pages & Forms.

## Added

- Admin → Data Setup → **Incoming webhooks**: create an endpoint attached to an active `webhook_received` workflow, view endpoints, enable/disable, rotate one-time secrets, and view limited delivery/worker status.
- API `POST /api/hooks/{endpoint_key}`: 256-bit+ Bearer token, required idempotency key, JSON-object validation, request-size and rate limits, replay-safe queueing, and HTTP 202 acknowledgements.
- Workflow Builder trigger **Incoming webhook received**, linked-child workflow support, and `{{payload.field}}` placeholders in supported action text fields.
- Immutable published versions are pinned at enqueue; existing SQLite recovery worker handles interrupted executions and retries.
- Audit of webhook management changes via workspace governance history.
- Dockerfile includes `incoming_webhooks.py`. PWA cache version incremented.

## Important limitations

- Webhooks are **incoming only**; no outgoing webhooks and no authenticated polling of external web pages.
- Internet access is not provided automatically. Use HTTPS reverse proxy and configure allowed external host names. The app remains local-first.
- HTTP 202 means **queued**, not successful workflow execution. Inspect Job and Webhook Events screens for outcome.
- Retention policy settings are informational; raw webhook payloads remain until removed via an approved data retention procedure.
- No provider-specific HMAC signature or mTLS, IP allowlisting, cancel-queued-event UI, or full external/browser production verification.
- The work in previous versions (SharePoint sync restrictions, site production readiness, etc.) remains subject to previous release notes.

## Upgrade

1. Back up the existing v4.5 SQLite DB and attachments, and keep the original installation untouched.
2. Unpack in a separate directory and point `TASKAFDY_DB` to a **copy** of your database.
3. Run the app so it creates the two new webhook tables in-place. No destructive changes to existing records are made.
4. Create a webhook-triggered workflow, enable it, create a webhook in Data Setup, then send a test HTTP request per `WEBHOOK_SETUP.md`.
5. Verify task output, job status and event history before exposing the endpoint externally.

See `WEBHOOK_SETUP.md` for configuration, security and usage.
