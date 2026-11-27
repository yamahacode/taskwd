> Historical design/review notes. For current v4.0 status see [RELEASE_QA_v4.md](RELEASE_QA_v4.md).

# TaskAFDY v3.8 — Workflow Builder: Forms + Rules Integration

| Source | Trigger | Supported actions |
|---|---|---|
| Internal employee form submitted | `form_submitted` | Create Work Item, Create Task, set review status |

Admin chooses the specific Form Builder form when configuring the trigger. Supported form answers can be used for simple conditions and literal field substitutions. Workflow runs remain workspace-isolated, action-atomic, logged, and admin-controlled. This is not a general-purpose branching graph or multi-level human approval engine.

**The employee Form Builder is implemented in v3.8**. Its component library is separate from workflow nodes: form fields collect validated data; workflow components act on that data. See [INTERNAL_FORMS.md](INTERNAL_FORMS.md).

# TaskAFDY v3.7 — Workflow Builder: Data, Actions & Errors

## Existing capabilities mapped to visual components

| Existing TaskAFDY function | Event / trigger | Available actions |
|---|---|---|
| Create a task | `task_created` | Set status, priority, assignee, comment, create follow-up |
| Update task status | `task_status_changed` | Same task actions |
| Update task priority | `task_priority_changed` | Same task actions |
| Task is due today | `task_due_today` | Same task actions |
| Create Work Item | `work_item_created` | Create task inside that Work Item |
| Mark invoice paid | `invoice_paid` | Create follow-up task |

Calendar events, email delivery, direct invoice modifications, external API calls, nested branches and arbitrary custom scripts are **not** currently supported workflow actions.

## Builder interaction design

- Three-column desktop workspace: searchable component library, connected canvas and selected component settings.
- Click any canvas node to edit it. Drag action/condition blocks to reorder; accessible Up and Down buttons provide a touch/keyboard alternative.
- Click or drag a component from the library to add it. Trigger changes reset incompatible conditions/actions intentionally.
- Custom Controls adds up to 8 typed workflow configuration fields. A control has key, label, type and default value.
- `{{key}}` token is substituted **literally** in existing Create Task and Add Comment actions, not interpreted as code. The value is configured at workflow level; this is not a per-execution input prompt.
- Mobile stacks canvas, settings and component library so nothing needs horizontal scrolling.

## Data lifecycle

1. Admin edits a draft in the browser; node click/reorder captures unsaved edits.
2. Client validates name, required action inputs, limits and custom control uniqueness.
3. Server revalidates trigger, conditions, action availability, action limits, member/workspace references, enabled state and custom controls.
4. SQLite stores structured fields as JSON; `custom_controls_json` has an additive migration and leaves older workflows intact.
5. Enabled rules run against workspace-scoped task, Work Item or invoice events. Actions are run in order in a database savepoint.
6. Rule execution success/failure is written to audit history. Failed action sequences are rolled back. Automated actions do not recursively trigger more workflows.
7. Preview checks a chosen existing entity and renders the action plan without writing the entity.

## Error and reliability safeguards

- Non-admin roles cannot manage or preview workflow definitions; references are checked within the workspace.
- Reject malformed fields, unsupported actions, duplicate/invalid custom keys, missing references and more than 6 conditions/6 actions/8 custom controls.
- UI shows readiness issues; API errors surface as toasts. Refresh shows execution failure history.
- Custom-control tokens use bounded literal substitution. No SQL expressions, arbitrary scripting or remote code execution.
- Due-today jobs run once per workflow/task/day **only while the local server is running**.
- Reordering applies to condition and action *sequence*; conditions are AND-only (not branching logic).
- Existing code does not expose retries, a dead-letter queue, concurrency conflict resolution or a workflow version/approval system. These are proposed future hardening areas.
- Workflow settings changes are not a replacement for a proper SQLite backup. Back up the database before upgrading.

## Verification

- Existing backend integration and UI design tests plus new control validation, substitution and execution tests.
- JavaScript syntax check.
- Browser-rendered offline mock of the canvas at desktop and mobile size, testing node selection, adding/reordering actions and editing a custom field.
- The browser could not navigate the localhost server due to environment networking restrictions. Full authenticated end-to-end UI navigation should be rechecked on the user's machine.
