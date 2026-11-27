# TaskAFDY Studio v4.6 — Incoming webhooks

Incoming webhooks allow a trusted external service to POST JSON into TaskAFDY. Each accepted event is written to SQLite and **queued** for an enabled workflow. The HTTP response acknowledges receipt, **not workflow completion**.

## Admin setup

1. In **Workflow Builder**, create and **enable** a workflow whose trigger is **Incoming webhook received**. Choose an action, for example **Create task**, with title `Process order {{payload.order_id}}`. Another supported action is **Create Work Item**, or invoke a linked webhook-triggered workflow.
2. In **Admin → Data Setup → Incoming webhooks**, choose **Create webhook**.
3. Enter a name and choose the active incoming-webhook workflow.
4. **Save the endpoint URL and secret immediately.** The secret is shown only once and only its SHA-256 digest is stored in SQLite.
5. In the sending system, configure an HTTP POST to the shown endpoint with two required headers: `Authorization: Bearer YOUR_SECRET` and `X-Idempotency-Key: UNIQUE_EVENT_ID`, plus `Content-Type: application/json`.

Example when TaskAFDY is running locally:

```bash
curl -i -X POST 'http://127.0.0.1:8000/api/hooks/YOUR_ENDPOINT_KEY' \
  -H 'Authorization: Bearer YOUR_SECRET' \
  -H 'X-Idempotency-Key: order-created-001' \
  -H 'Content-Type: application/json' \
  --data '{"order_id":"ORD-001","status":"new"}'
```

Response is HTTP **202 Accepted**, e.g. `{"accepted":true,"event_id":12,"job_id":32,"created":true}`. The `created:false` response indicates the same event ID and payload were already received. Reusing an idempotency key for different JSON is a **409 Conflict**.

The worker normally processes queued jobs during the server's scheduler run (up to about a minute after reception). **Admin → Data Setup → Incoming webhooks → Events** shows each accepted event's job status, attempts, and errors, without exposing the JSON payload.

### Validation and failures

- Authentication: 256-bit+ randomly generated bearer secret; invalid secrets receive **401**, and secret rotation invalidates the previous one immediately.
- Only administrator accounts can create, list, edit, disable, rotate or view endpoint delivery logs. Management uses the existing login session and CSRF validation.
- Incoming requests require `application/json` objects up to 64 KiB, bounded nested depth, and a unique 8–96-character event ID (`X-Idempotency-Key`).
- Endpoint receive cap: 500 **new** events/hour per endpoint. Repeat deliveries do not count again.
- A disabled endpoint returns 404; if its configured workflow is not active, the incoming request returns 409 without saving an event.
- Events and their queued workflows are stored in SQLite within one transaction. Each queued job pins published workflow versions and uses the existing retry/recovery mechanism (default four attempts).
- Payload fields available in task or work-item name/description templates are **top-level lowercase** identifiers such as `{{payload.order_id}}`. Nested objects or arbitrary JSON paths are stored but are not template-accessible. Conditions can select webhook name or endpoint ID.
- Incoming webhooks do not run arbitrary scripts/SQL, expose private records to the sender, or automatically trigger other external systems. Incoming webhook events retain their JSON in the database; use only data your organization's policies permit.

## Networking and security

The default server is **local-only** (`127.0.0.1`); for an internet-facing webhook use a hardened HTTPS reverse proxy and set `TASKAFDY_ALLOWED_HOSTS` for its externally reachable hostname. TLS termination and public routing **are not included**. Never expose the standard local HTTP listener directly to the internet, and never put the secret in a URL, browser page, log or query string. Configure independent network restrictions, monitoring and backup encryption before production use.

Browsers sending an `Origin` header are deliberately rejected; incoming webhooks are designed for server-to-server communication, not cross-origin scripts.

**Security caveats:** Current auth is a shared bearer secret, not provider-specific HMAC verification, mutual TLS, or IP allowlisting. If your sender supports request signing, those controls can be added as a provider-specific extension. This release does not include live third-party delivery certification or end-to-end browser QA.

## Administration and recovery

- Disable an endpoint in Data Setup to stop new messages.
- Rotate the secret to revoke a compromised key. Update the sender immediately.
- Check **Data Setup → Durable workflow jobs** for queued, retrying and failed runs.
- Events already accepted before disabling a hook remain queued and will still run using their pinned versions; there is no admin cancellation UI in v4.6.
- Back up the entire SQLite database, including `incoming_webhooks`, `incoming_webhook_events` and `workflow_jobs`, before upgrading or restoring.
- The database retains raw JSON payloads until an operator implements an approved retention procedure; the retention-days setting does **not** automatically purge them.
