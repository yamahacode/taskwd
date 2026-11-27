# TaskAFDY M2 — Process Execution & Controlled Acceptance

**Build:** TaskAFDY Studio v5.4 M2, staging candidate. **Production not authorized.**  
**Baseline:** v5.4 M1 process foundation ZIP. The original baseline and operational databases are unchanged.  
**Database:** local SQLite; default `data/taskafdy.sqlite3` under the extracted app; the ZIP contains **synthetic test fixtures only**.

## What M2 now does

M2 adds an explicit, transactional process orchestrator to the existing M1 foundation and task / workflow engines.

- A process instance remains pinned to the exact published definition version it started with.
- A member completes an assigned step using a **process transition**, not a direct task status edit.
- The server validates process status, expected step, user role/assignment, step requirements and the decision.
- Approvals require an administrator or owner **other than the user who started the instance**. The server rejects self-approval. Rejections either route to a configured later step or terminate the process with an audit event.
- Step conditions support **forward-only** routing using typed equality checks on provided, validated step data. No executable formulas or arbitrary JavaScript are allowed.
- Completion of a step updates its primary task, creates the next step and task, updates process state and records events in **one SQLite transaction**. A failed task creation rolls back the whole transition.
- An immutable command journal (`process_commands`) makes retries safe: the same command key and payload return the original response, while reused keys with different payloads are rejected.
- Admins can reassign an active step or cancel an instance with a reason. Cancellation removes active work from assigned queues but preserves records and history.
- Additional tasks linked to an active step can be completed independently with server-side authorization; the primary step cannot advance until all additional tasks are complete.
- Existing `task_created` and `task_status_changed` workflow events are emitted for process-driven task changes. Standalone tasks retain their earlier behavior. Direct status/assignee changes for process-bound tasks are rejected.
- The Processes interface exposes compact completion, approve/reject, reassign, cancel and history actions. A process draft may include advanced options as a JSON fourth column; **a fully visual transition designer is M3**.

## Operator walkthrough — isolated database only

1. Extract this ZIP to a **new directory**. Do not replace an active installation or copy a live SQLite file while it is writing. Start `start-windows.bat` or `python launch.py`.
2. Sign in as an owner; create a second **member** account and add that user to the workspace. The member should start the process to establish independent approval ownership.
3. In **Processes → New process**, use these steps, one per line:

   ```text
   request | Submit request | task
   approve | Manager approval | approval
   execute | Perform work | task
   verify | Verify work | task
   ```
4. Publish v1. The member starts an instance. A Request task appears in My Tasks with process context.
5. The member opens **History → Complete step**. The approval step is activated with a new task. The member cannot approve it; the admin/owner opens History and chooses **Approve**.
6. The member completes Execute and Verify via the process controls; the process becomes `completed`. Confirm four step instances and four linked tasks, all completed, with an immutable chronological event history.
7. Start a second process and choose **Reject** on approval; the instance terminates as `cancelled` with an `instance_rejected` audit event unless an `on_reject` forward route is configured.
8. Publish v2 with a changed step list. Confirm the existing v1 instance remains pinned to v1; new instances start v2.
9. Restart the application; verify history and version pinning persist. Replay an existing command key through an API client; it must return the same result without adding steps.

### Optional conditional routing

The fourth pipe-delimited process-step column accepts a compact JSON object of advanced options. Example:

```text
request | Submit request | task | {"required_fields":["severity"],"routes":[{"field":"severity","equals":"high","to":"approve"}],"next":"execute"}
approve | Manager approval | approval | {"next":"execute"}
execute | Perform work | task
```

The high-severity choice activates approval; other values go directly to execution. Targets must refer to **later** steps; backward edges and cycles are rejected. Advanced configuration is intentionally compact; M3 will supply a visual process builder.

## Public API (workspace-scoped, authenticated, CSRF-protected)

| Method | URL | Request | Outcome |
|---|---|---|---|
| POST | `/api/w/{wid}/process-instances/{id}/advance` | `expected_step_key`, `decision`, `idempotency_key`, optional `data` | Transition current step; `decision=complete` or `approve/reject` for approvals |
| POST | `/api/w/{wid}/process-instances/{id}/task-completions` | `task_id` | Complete a supplementary linked task, without advancing the process |
| POST | `/api/w/{wid}/process-instances/{id}/reassign` | `assignee_id` | Admin reassigns active step |
| POST | `/api/w/{wid}/process-instances/{id}/cancel` | `reason` | Admin cancels active instance with audit reason |
| GET | `/api/w/{wid}/process-instances/{id}` | — | Current state, pinned definition, steps, tasks and audit events |

**Conflict semantics:** stale step, closed instance, duplicate different-payload command, missing prerequisite tasks → HTTP 409; invalid payload or missing required fields → 400; insufficient permission → 403; absent instance → 404.

## Schema and compatibility

One **additive** table `process_commands` with immutable-row triggers is introduced. Synthetic M1 → M2 migration grows the schema from **58 to 59 tables**, without rewriting or dropping the six M1 process tables. Existing unbound tasks and workflow engine are preserved. Re-initializing the schema is safe. **Never downgrade an upgraded operational database using old code**; rollback means restoring the verified pre-upgrade database backup and application together.

## Acceptance evidence

- Source/API contract and inherited regression: `python -m unittest discover -s tests -p 'test_*.py' -q` (may time out in restrictive hosts); parallel isolated module matrix is saved at `qa/m2_regression_matrix.json`.
- M2-focused integration: `python -m unittest discover -s tests -p test_m2_process_execution.py -q`.
- Synthetic migration/recovery: `python tests/migration_m2_acceptance.py /path/to/M1.zip` pass the archived M1 ZIP path as its argument.
- Static code: `python -m py_compile server.py process_foundation.py process_execution.py` and `node --check static/app.js && node --check static/process_ui.js`.
- Browser acceptance: inherited `tests/browser_m1_acceptance.py` cannot reach the local test server in the current environment (`net::ERR_BLOCKED_BY_ADMINISTRATOR`). **A real browser walkthrough of M2 remains outstanding**, including mobile interaction and keyboard / accessibility checks.

## Limits and remaining release gates

1. **M2 implementation verification is not production acceptance.** Real installed Windows browser/mobile acceptance, real business database reconciliation, live Microsoft 365 tenant synchronization, independent security review and production authorization are open.
2. M2 step `form` is a **manual step**; governed form-version-to-step bindings, submission requirements and automatic submission-triggered transitions are **M3**. Step type `automation` also needs M3 adapter binding; M2 does not automatically run arbitrary integrations merely because that step type is present.
3. Conditional routing reads step input supplied through the transition command. Cross-step data mapping, parallel gateways, arbitrary BPMN semantics and graphical edge editing are **outside M2**.
4. The command journal deduplicates transition commands; independently submitted cancellation and reassignment operations must be performed carefully and reviewed in history. Admins must operate in a controlled staging environment.

**Acceptance disposition:** M2 API implementation and automated regression **complete**, with live browser/operator and production gates **open**. Do not claim unrestricted release sign-off until those checks are performed.
