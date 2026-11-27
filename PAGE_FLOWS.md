# TaskAFDY v4.0 — Unified Page Flows

## Navigation

**Overview** — personal task queue and workspace activity

**Work Management** — Work Items → Work Item Detail → My Tasks →
Work Item Board; My Day → Calendar

**Business** — My Forms, Clients, Invoices, Team

**Admin** — Form Builder, Workflow Builder, run logs, Settings

## Admin journey: create and connect an internal form

1. Admin → Form Builder → New Form.
2. Drag components onto the form, click a field to edit its settings.
3. Add validations and conditions, then publish internally.
4. Form Builder → saved form → **Connections** (status and destination summary).
5. Choose **Edit in Workflow Builder**.
6. In the one editor, select the Form Submitted trigger, configure Work Item
   creation/lookup, map Task title/priority/owner/due date, and optionally
   create a calendar event.
7. Preview with sample answers; correct errors; **Save and Enable**.
8. Review execution history and generated links.

The same form-managed automation appears in Workflow Builder's
**Internal Form Automations** list. There is no second mapping editor.

## Employee journey

**My Forms → Published Form → Submit → Workflow Engine → Work Item +
assigned Task + (optional) Calendar event → Response Links → Records**

Employees may view their own responses and linked records in their workspace.

## My Tasks / My Day

**My Tasks → Assigned to me** by default; optional **All workspace** and
**Unassigned** filters. My Day uses the same personal selection for due and
upcoming tasks; shared Calendar events are explicitly labeled.

## Team administration

**Team → Choose member → Change role → Confirm** or
**Team → Choose member → Remove → Confirm**.
Non-owner admins cannot modify owners or admins; the final owner is protected.
Removing a member unassigns open Tasks. Members actively referenced by form
automation assignment mappings must be reassigned first.

## Invoicing

**Clients → Invoice → Generate PDF → (optional) Send via configured SMTP**.
A network or authentication failure does not record a successful send.

## Backups / deployment

**Backup scripts → Verify → Offline Restore** (stop the server before restore).
PWA installation on physical phones requires trusted HTTPS and operator tests.
