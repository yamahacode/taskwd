# TaskAFDY v4.0 — Unified Workflow Engine

All automation editing is under **Admin → Workflow Builder**. General
Trigger/Condition/Action rules use the Jotform-inspired canvas. Managed
internal-form automations open a connected sequence with Work Item, Task,
assignment, due-date and optional Calendar field mapping.

**Form Builder → Connections** is read-only and links to that same workflow
editor. Each saved form integration still uses the existing `form_submitted`
event and `apply_form_connection` action in the bounded local engine. It is
not a separate execution service.

Existing managed automations and execution logs are preserved. Due-today
rules run only while the local server and its scheduler are active.

---

# TaskAFDY v3.8 — Local Workflow Engine

TaskAFDY includes a **bounded rules engine** designed for predictable task and business automations. It is a local, step-based visual builder rather than an arbitrary script or branching graph executor.

## Where to find it
Sign in to a workspace as an **owner** or **admin** → **Admin** → **Workflow Builder**. On mobile, open **More** first.

Workflow editing, simulation and run logs are restricted to the owner and admins. Standard workspace members may trigger existing enabled rules by creating/changing tasks as usual; viewers cannot mutate tasks. Each workspace has separate rules and logs.

## Rule model

**Trigger → Conditions (all must match) → Actions (in order)**

Triggers:
- `task_created`
- `task_status_changed`
- `task_priority_changed`
- `task_due_today`
- `work_item_created`
- `invoice_paid` (only unpaid → paid)

Condition fields depend on the trigger. Task rules can compare status, priority, title, Work Item and assignee; Work Item rules compare name; invoice rules compare status, currency and invoice number. Operators are *is*, *is not*, and *contains* (text fields only). You can add up to 6 conditions.

Task-trigger actions:
- `set_status` — Backlog / To do / In progress / Done
- `set_priority` — Low / Medium / High / Urgent
- `assign_task` — must be a current workspace member
- `add_comment` — `[Automation]` prefix, attributed to the workflow owner or a remaining workspace member
- `create_task` — follow-up task inheriting the source Work Item, when applicable

Work Item and invoice-trigger actions only allow `create_task` (for a new Work Item, the new task belongs to that Work Item). You can add up to 6 actions.

No external calls, arbitrary commands, payment collection, email sending, or custom scripts are executed by these rules. There is no user-supplied executable code or SQL.

## Preview vs execution

The **Preview rule** control evaluates a draft against an existing record and explains which actions *would* run. It does not write data and does not create a run log. Preview evaluates the current sample record *as if* the chosen trigger had just fired; it does not cause an actual status change or invoice payment.

Only **enabled** rules respond to real events. Save a rule and switch on **Active workflow** to start executing it. All execution attempts are recorded in `workflow_runs` with a success/failure outcome. Each workflow's actions use a SQLite savepoint: if a later action fails, earlier actions in the same workflow are rolled back. A rule's failure is logged without preventing the initiating manual operation.

Automation-generated task updates and newly created follow-up tasks **do not trigger further workflows**, deliberately avoiding infinite action loops.

## Due-today scheduling

While the local `server.py` process is running, a scheduler checks due-today tasks about once every 60 seconds. Each enabled due-today rule is evaluated at most once per `(workflow, task, due date)`; completed tasks are not included. When the app is closed, schedules do not execute and earlier dates are not replayed. For always-on automations, the server must remain running.

## Internal HTTP API (session + CSRF required)

- `GET /api/w/<workspace-id>/workflows` — rules in one workspace (admin)
- `POST /api/w/<workspace-id>/workflows` — create rule (admin)
- `PATCH /api/workflows/<id>` — update rule, including enabling/disabling (admin)
- `DELETE /api/workflows/<id>` — remove rule, retaining historical log entries (admin)
- `POST /api/w/<workspace-id>/workflows/preview` — dry-run a draft against `entity_id` (admin)
- `GET /api/w/<workspace-id>/workflow-runs` — recent audit entries (admin)

Example create payload:

```json
{
  "name": "Escalate urgent work",
  "description": "Route urgent tasks into progress",
  "trigger": "task_created",
  "conditions": [{"field":"priority","operator":"is","value":"urgent"}],
  "actions": [{"type":"set_status","value":"progress"}],
  "enabled": false
}
```

All definitions are validated on the backend before saving; unsupported fields, actions and cross-workspace references are rejected.

## Database and upgrades

`workflow_engine.py` adds three SQLite tables when `server.init_db()` runs:
- `workflows` — rules and their enabled state
- `workflow_runs` — execution history
- `workflow_scheduled_events` — schedule de-duplication

The legacy Work Items / Tasks / Events / Invoices model is unchanged. When upgrading from v3.4, **stop the app and back up `data/taskafdy.sqlite3` before launching v3.5**.

Run the tests with:

```sh
python -m unittest discover -s tests -v
```

This release is local-first and is **not** Google Play-certified or a distributed native Android app.


## v3.8 — Form submissions as workflow events

Admin-managed **internal-only forms** can fire the `form_submitted` workflow trigger. The rule can target one specific published form and optionally check form answer values using supported `answer:<field_key>` conditions. The engine supports `create_work_item`, `create_task`, and `set_review_status` form-trigger actions; a newly created task can be linked to the Work Item created earlier in the same action sequence. Template variables `{{answer.key}}`, `{{form_name}}`, and `{{submitter}}` insert sanitized literal text where the builder supports text fields. The engine writes run history and rolls back failed action sequences. It does not execute arbitrary scripts or public webhooks.

See [INTERNAL_FORMS.md](INTERNAL_FORMS.md) for form permissions, field types, review UI and submission handling.
