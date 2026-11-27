# TaskAFDY M3 — Integrated Process Studio and Form-to-Step Connections

**Release:** v5.4 M3 staging candidate (19 November 2026). **Production is not authorized.**
**Baseline:** v5.4 M2 archived source. M1/M2 implementations and existing operational records are preserved. The release archive does **not** include a live business database.

## Scope delivered

- **Process Studio** replaces the `key | title | type | JSON` administrator editor with compact, editable step cards. Admins can add, remove, reorder, assign step owners, configure required process data, select next/rejection targets, add conditional routes, and attach a published form.
- **Version-pinned bindings:** a process draft can bind any manual step (`task`, `form`, `approval`) to a form. The published process stores `form_id`, the exact `form_version`, and explicit field mappings (`process_field → form_field`). A process instance remains pinned to its process version; submitted evidence uses that version of the form, even if the live form is edited later.
- **Impact preflight:** administrators can inspect `/process-definitions/{id}/impact` to see active instances and bound form versions before publishing. Existing running processes retain their published process and form versions. The server validates form publication, workspace ownership, form-field mappings, step keys, forward-only routing, assignments and draft revision.
- **Step-specific submissions:** an employee opens **Processes → History → Fill attached form** and submits it from the active step. The server validates the pinned form fields, member role, assigned step, published version and submission idempotency. The submission receives its own immutable process-step link and audit event.
- **Form evidence is required:** where a form is bound to a step, non-rejection advancement requires a linked form submission created through the process endpoint. A standalone submission to the same form does not satisfy that requirement. Mapped answers can satisfy required process fields and select conditional routes; the advance endpoint rejects attempts to override those answers with conflicting data.
- **Attachments:** the process-form upload endpoint validates files against the pinned field definition. It works even after the live form definition has been republished.
- **Deletion guard:** forms referenced by published processes or process drafts cannot be deleted; they may be archived subject to the existing form governance. Published process versions and process events remain immutable.

## Contract

M3 does **not** replace the existing TaskAFDY Workflow Builder, Form Builder, Workflow Engine, or Task Management module. It connects them through the process instance and creates **one additive** table (`process_form_submissions`) with workspace, version, uniqueness and immutable-row guards. Database schema increases from 59 to 60 application tables (excluding SQLite internal tables).

| HTTP | Route (prefix `/api/w/{workspace_id}`) | Use |
|---|---|---|
| GET | `/process-definitions/{id}/impact` | Administrator publish preflight |
| GET | `/process-instances/{id}/form` | Read active step's pinned form snapshot |
| POST | `/process-instances/{id}/form-upload` | Upload evidence against pinned form version |
| POST | `/process-instances/{id}/form-submissions` | Submit pinned form evidence (`answers`, `idempotency_key`) |
| GET | `/process-instances/{id}` | Includes `form_submissions` evidence summaries |
| POST | `/process-instances/{id}/advance` | M2 transition command also validates bound form and mapped answers |

**Permission model:** process editing and publishing require admin/owner role; form submission requires edit permission, permitted form role, and assignment to the active step unless the actor is an admin/owner. Approval steps require an independent admin/owner, even if a form is attached. Workspace access and CSRF enforcement are handled by the existing HTTP layer.

**Integration safety:** if the pinned form version no longer matches the current published form, the local process submission is accepted, but the live form-triggered workflow and Microsoft 365 synchronization are deliberately deferred and an `form_integration_deferred` event is recorded; administrators must reconcile the new external mapping before enabling delivery. Matching current versions continue to use the existing form-triggered integration path.

**Idempotency:** reusing the same form submission command key with identical input returns its original submission, even after the process has advanced. Reusing it with changed input fails. A step cannot silently replace already submitted evidence.

**Versions:** an admin may explicitly switch an existing binding to the latest published form version. Older running instances remain unchanged. Field types and old submissions are never overwritten during process activation.

## Suggested hands-on acceptance (staging only)

1. Extract ZIP into a new folder. Preserve the existing app and database. Start `start-windows.bat`.
2. Create three accounts: administrator/owner, requesting member, and independent manager (admin/owner). Put all in one workspace.
3. In Form Builder, publish a form with required `severity` (High/Low) and optional `description` fields.
4. In Processes, create four step cards: **Request (form)** → **Approve (approval)** → **Execute (task)** → **Verify (task)**. Attach the published form to Request, map `severity` into process data, set the High route to Approve, and set the default route to Execute. Publish v1 after reviewing impact.
5. As requesting member, start the process. Confirm Request task in My Tasks and Process History. Attempt to complete before form submission; it must be blocked.
6. Fill the attached form with High severity. Complete Request: it must route to Approve. The requester cannot self-approve. Independent manager approves; member completes Execute and Verify. Confirm status **Completed**, correct task links, and immutable event timeline.
7. Publish a new version of the form, changing its fields. A process already started on v1 must still present and accept the pinned old form definition. New process versions can explicitly bind the new form version.
8. Attempt an unauthorized submission and cross-workspace form mapping: both must be blocked. Retry an accepted form submission with the original idempotency key and payload: no second record should appear.
9. Restart server. Confirm process history, version pinning and submitted evidence persist. Test a protected backup/restore to a different directory.
10. Test keyboard navigation, small-screen layout, file attachments and assistive technology on the actual target device. Record screenshots and sign-off separately.

## Verification results and limitations

The API/integration test suite and migration rehearsal are contained in `qa/m3_regression_matrix.json` and `qa/m3_migration_acceptance.json`. `tests/test_m3_process_forms.py` covers form-to-step routing, version pinning, authorization, retries, file evidence, dependency blocking and an integrated completion simulation.

**Not validated by this staging build:** real installed-browser walkthrough (Chromium navigation blocked by execution environment policy), live Microsoft 365 tenant synchronization, migration using your actual operational database, independent security review, or production release. A full BPMN designer, parallel/join steps, arbitrary process graph migration, automated external approval workflows and generalized child-process orchestration are also outside this M3 scope.

**Rollback:** Take a verified online SQLite backup before upgrade. Restore the M2 application *and its matching pre-upgrade database backup* together if rollback is necessary. Do not run older M2 code against an upgraded live database or delete new tables manually.
