# TaskAFDY Apollo — P0 Workflow-Configurable Alerts

## Release scope

Business decision: alerts are **P0** and must be usable before production. The configured trigger, conditions and actions belong in Workflow Studio; recipients manage resulting notifications in the Apollo Alert Center.

Implementation PR: #10. This file describes intended behavior and test boundaries, **not a production sign-off**.

### Delivered in this P0 slice

1. A `create_alert` action is available for task, Work Item, invoice, form, incoming webhook, due-today, due-soon (1–3 days), overdue task, process approval and terminal outgoing webhook failure triggers.
2. Workflow authors choose severity (`critical`, `warning`, `info`), title, message and recipient. Unsupported combinations fail validation. An optional 0–10,080 minute escalation timer notifies admins once if the alert remains unacknowledged.
3. The action records recipient-specific durable SQLite rows scoped by workspace and member; it does not send external mail or access any Microsoft tenant.
4. Each signed-in recipient (including a Viewer) can list their own recent alerts, acknowledge, mark read or resolve them. A different workspace or recipient cannot edit the alert; mutations require the existing CSRF session contract.
5. Apollo exposes Alert Center in the top bar with the current unacknowledged count, message, severity, task navigation, acknowledgement and resolution. It refreshes at workspace load, explicit data refresh and periodically while signed in.
6. Failed workflow runs notify administrators outside the action savepoint. Approval activation notifies the assignee. Terminal webhook delivery and failed import events notify administrators without leaking original errors or secrets. Workflow authors can add extra routing using supported triggers.

### Data/security guarantees

- Additive schema initialization. Existing workflows/tasks and legacy frontend are not changed by migration.
- Notifications are per-recipient rows, not shared records; workspace lookup and recipient validation run server-side. Removed workspace members cannot retrieve the old alerts.
- Alerts, acknowledgement and resolution survive app/server restart because they are SQLite-backed.
- Workflow actions participate in existing savepoint/transaction semantics. A failed workflow's normal actions roll back; the independent critical diagnostic alert is persisted when the failure journal is written.
- Notification bodies are plain React text; they are not evaluated as HTML.
- The browser displays no secrets, raw webhook payloads, or diagnostic error detail in critical failure alerts.
- Users who are not workspace administrators cannot create/edit workflow definitions simply by using the Alert Center.

### Required tests

- Unit: invalid severity/message/title/recipient, missing recipient and cross-workspace action rejection; task-triggered action creates a persistent alert; acknowledgement and resolution persist.
- Engine: failed workflow generates a separate critical admin alert.
- Browser: `tests/browser_apollo_alert_p0.py` authors a rule in Workflow Studio and tests notification persistence and acknowledgement against synthetic SQLite.
- Backend: `tests/test_p0_alert_sources.py` checks due-soon/overdue idempotency, process approval, exhausted webhook delivery, escalation, paginated pending alerts and ordered assignee delivery.
- CI: exact-head Apollo frontend build/unit/Chromium and Python staging regression suites pass; independent code/security review has no unresolved findings.

### Still outside this slice

- Real email or Microsoft Teams delivery; both require explicit provider authorization, tenant credentials and delivery/failure contract review.
- Snooze controls and customizable escalation role overrides remain outside this slice. Timed admin escalation is implemented.
- Web push/mobile OS delivery; the app is local-first and no push server has been authorized.
- Comprehensive Microsoft 365 provider failure signals still require a live integration acceptance environment; local outbound webhook and data-import failures are covered.
- Full human UAT and manual assistive-technology review are still required before production.

## Human acceptance walkthrough

As Owner, open Administration → Workflow configuration, create an enabled test workflow with `task_created` and the `Create Alert` action. Select severity `critical`, recipient `Triggering user`, and a test title/message. Save/publish according to governance settings. As the triggering user, create a task and confirm the Alert Center count updates. Open the alert, use its link to inspect the task, acknowledge and resolve it, reload and verify persistence. Repeat with Owner/Administrator recipients and a Viewer account to confirm role boundaries. Inspect failure diagnostics for an intentionally failed workflow in a disposable workspace. Test at desktop and mobile widths with keyboard-only controls and a screen reader.

Record the exact commit, browser, role, outcome and redacted screenshots in the M6 Human UAT pack. No scenario is accepted without a recorded human result.

## Release decision

P0 implementation is **IN PROGRESS** until exact-head CI, independent review and human acceptance pass. PR #2 to `main` and production cutover remain separately blocked by historical-data/live-integration/release gates.
