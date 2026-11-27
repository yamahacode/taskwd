# Internal Form Connections — v4.0 Unified Automation

## Single place to edit automations

**Admin → Form Builder → select a form → Connections** is a **read-only**
summary of that form's current automation. Choose **Edit in Workflow Builder**
to configure or preview form-based automation.

The destination workflow is also available under
**Admin → Workflow Builder → Internal Form Automations**.

### Visual flow

`Form submitted → Work Item → Task + assignment → optional Calendar event`

These steps are backed by the **existing workflow engine**; the builder does
not create a second scheduler or execution service. Each form maps to one
managed `form_submitted` workflow containing an `apply_form_connection` action.
This prevents conflicting edits between form and workflow screens.

### Field mapping

- Work Item: new parent Work Item, or link to an existing workspace Work Item;
  title and description values can come from form answers.
- Task: choose title/description, map priority form options to task priorities,
  assign a workspace member by fixed ID or a choice-to-member mapping,
  and map a date answer to the task due date.
- Scheduler: optionally create a linked Calendar event based on the due-date
  field, with configured local times.
- Submission: keep direct source ↔ generated-record links and execution log.
- Validation: invalid fields, unknown members, unsupported priority choices,
  bad dates and inaccessible workspaces are rejected before activation/execution.
- Preview: safe dry-run uses sample answers without writing records.
- Activation: enable/disable controls are inside the Workflow Builder.

### Employee flow

An authenticated employee submits a published internal form through
**My Forms**. The workflow engine evaluates the saved rule, creates matching
records, and exposes the generated links in that submission's response.
The request remains internal to the workspace. There are no public or
anonymous form submission endpoints.

### Known engine boundaries

Form-managed integrations use an ordered, predictable action sequence.
The general Workflow Builder supports other task/work-item/invoice triggers,
conditions, and bounded actions. It does not execute arbitrary scripts or
offer a full unrestricted branching BPMN engine. No workflows execute while
the local TaskAFDY server is stopped.

See `WORKFLOW_ENGINE.md` and `RELEASE_QA_v4.md`.
