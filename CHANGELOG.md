# v5.2.2 — UI Alignment & Accessibility QA
- Fixed hidden header search icon at mobile breakpoints and labelled search.
- Added active state and accessible current-page semantics for custom page navigation.
- Hid closed off-canvas sidebar from keyboard focus and tracked menu expanded state.
- Reviewed 18 principal screens across responsive widths and tested 320px mobile interactions.
- Corrected outdated Apollo licence/source status in entry-point documentation.
- No backend logic, database schema or migration changes.
- See `ALIGNMENT_AUDIT_V5_2_2.md`, `QA_V5_2_2.md`.

# v5.2 — Local design tokens, shared controls, and builder UX

- Consolidated 11 top-level light/dark token rules into `static/tokens.css`.
- Added spacing, high-contrast focus, semantic feedback, and motion tokens.
- Added locally authored shared component states in `static/components.css`.
- Improved workflow stages, form field selection and Data Setup controls.
- Updated local static-file allowlist and offline service-worker cache.
- Extended in-app Help & Documentation with design-system guidance.
- Added six dedicated design-system regression tests and Chromium UI smoke.
- No Apollo assets/code included; upstream source/licence remains unverified.
- No business backend or database migration changes.

---

# v5.1.2 — Application audit, offline documentation and operator guides

- Added in-app Help & Documentation navigation and user-facing help page.
- Added full audit, remediation register and historical-database acceptance evidence.
- Replaced stale Quick Start and updated browser document title/PWA cache name.
- Added comprehensive database installation, configuration, consistent backup and safe offline restoration instructions.
- Added documentation regression tests; existing business logic, schema and externally supplied tokens are unchanged.
- Production acceptance gates remain open: real business database, live tenant, installed browser, second-device restore, independent security review.

## v5.1.1 — Closure Assurance Toolkit
- Fixed disaster restoration when no safety-backups directory exists; damaged bytes are preserved first.
- Added a read-only offline health and backup freshness monitoring CLI with error exit codes.
- Added privacy-conscious migration/history/attachment check and evidence-status CLI; production approval remains a manual external gate.
- Expanded native browser test for form corrections and operational readiness.
- Added 9 tests; 315 total regression tests pass, plus controlled Chromium UI bridge.
- Added closure procedures, independent security review scope, and documented remaining live-environment acceptance.

## v4.9 — Advanced Data Setup & Forms
- New relation (linked record) and select fields for Data Setup collections.
- Added optional max_length and numeric min/max constraints, validated on reads/writes.
- Published custom pages to workspace members/viewers with separate read/write roles.
- Chained conditions and visual ALL/ANY (AND/OR) form visibility controls.
- Role-scoped, exact-match form autofill from permitted Data Setup collections.
- Safe schema evolution guards for stored records and dependent form-autofill mappings.
- Fixed Custom Page view title and Copy as New record action.
- Preserved the local-first SQLite architecture and existing versioned submissions.

## 4.8 — Workflow Assurance
- Durable job ledger for task, form, work-item, and invoice events; captured actor/event values and version pins.
- Fixed disabled-child execution under queued workflow version pinning.
- Append-only history guards, admin integrity check, and non-destructive upgrade rehearsal tool.
- New regression/security/browser-interaction smoke scripts and synthetic legacy fixtures.

## v4.6 — Incoming webhooks
- One-time token-backed incoming endpoint creation, rotation, enable/disable and event monitoring.
- New webhook_received workflow trigger, payload-field templating, idempotent durable event queueing.
- Request validation, authentication, workspace admin controls and integration tests.
- See WEBHOOK_SETUP.md and V4_6_RELEASE_NOTES.md for limitations.

## TaskAFDY v4.1 — Focused UX & Accessible Icon Actions (15 November 2026)

- Reduced duplicated titles, onboarding prompts, local-use reminders, and oversized decorative statistics while keeping essential statuses and data visible.
- Redesigned Overview, Work Items, My Tasks, Work Item Board, Invoices, Team, Admin, Workflow Builder, and Form Builder for scanning and task focus.
- Standardized SVG action icons for edit, delete/remove, PDF, email, search, list/board switches, and disclosure, preserving `aria-label` and tooltips.
- Moved advanced configuration and secondary explanations into optional disclosure sections.
- Added context-aware mobile + creation action. When there are no invoices on mobile, a single labeled CTA starts client setup or invoice creation, instead of an ambiguous + icon; when an invoice has no clients, the flow opens Add Client directly.
- Kept ASML-inspired blue, 2–4px radii, the existing local database schema, form workflows, invoicing, and team access controls.
- Added eight targeted UX checks; 52 automated regression tests pass. Tested controlled desktop and mobile rendering with a local API bridge, not native installation or real-user usability study.
- **Not certified:** physical-device PWA installation, email via real SMTP provider, production security or WCAG audit. See `UX_AUDIT_v4.1.md`.

---

## TaskAFDY v4.0 — Unified Automation + Local Release Hardening (15 November 2026)

- Consolidated form-to-work automation editing in **Admin → Workflow Builder**.
  Form Builder → Connections is now a status/destination summary with an
  Edit in Workflow Builder link. Existing `apply_form_connection` rules survive.
- My Tasks/My Day default to tasks assigned to the signed-in user; optional
  All workspace and Unassigned filters.
- Team administrators can change roles and remove members with owner
  safeguards and protection of workflow assignment references.
- Mobile main controls target at least 44px, responsive layouts and
  reduced-motion/focus-visible behavior; ASML-inspired blue and sharp corners.
- Configurable verified TLS SMTP email sending for PDF invoices; local
  SMTP integration test and safe handling of failed connections.
- Verified SQLite backup, offline recovery (including damaged database case),
  one-click backup scripts and backup verification.
- Added server security headers, explicit host allowlist, secure cookies under
  trusted TLS proxy, local login throttling, request-origin validation.
- Expanded automated regression coverage, static PWA asset checks, desktop
  and mobile page rendering and form→record integration checks.
- **Not certified:** real SMTP provider, physical Android/iOS devices, actual
  Docker image build, native Play Store package, production security audit.

---

## v3.9.2 — QA Hotfix (14 November 2026)

- Fixed the one-click desktop launcher so due-today workflow automation runs during normal local use, with clean scheduler shutdown.
- Fixed Docker's backend module manifest (`workflow_engine.py`, `forms_engine.py`, `form_connections.py`).
- Added four startup/deployment regression tests; 34/34 automated tests pass.
- Preserved executable permission for macOS/Linux launcher files.
- Added the comprehensive `QA_REPORT.md`; known limitations include My Tasks/My Day workspace-wide task lists, non-unified workflow/form connections editing, missing role-change/removal controls, untested real SMTP, and unverified physical-device PWA packaging.

# TaskAFDY Studio v3.9.1 — UX QA Hotfix

## Targeted corrections (14 November 2026)
- Fix false unsaved-form flag that blocked opening **Form Builder → Connections** even after saving.
- Close Task edit modal before navigating to a linked source form response; other response links are then usable.
- Bump PWA shell cache to load revised `forms_ui.js`.
- Add `UX_E2E_REVIEW.md` and QA screenshot montage with test method, verified results, and v4.0 recommendations.
- No database schema changes. Existing SQLite data stays compatible.

**Not included:** Unified Automation Workspace v4.0; the generic Workflow Builder still cannot visually edit a form-managed Connections rule. See the review.

# v3.9 — Form Connections (14 November 2026)

- Added **Admin → Form Builder → Select Form → Connections** with 3 destination
  cards (Work Items, Tasks & assignments, Scheduler), field-mapping controls,
  sample-answer dry-run preview and activate/pause controls.
- Extended the existing form-submitted engine with a managed connection action;
  no duplicate dispatcher, third-party service or script execution.
- Added selected-priority-to-task mapping, per-option assignee mapping to
  workspace members, and completion-date-to-task-deadline/optional-event mapping.
- Added two-way links between submissions and generated Work Items/Tasks;
  a submission also links to any generated Calendar events.
- Added validation, schema-change protection, run error feedback and
  workspace-scoped export of connection metadata.
- Added four focused backend integration tests; **30 tests pass**.
- Updated mobile/desktop connection UI with the ASML-inspired blue theme and
  sharp 2–4px corners.

# v3.8 — Internal Employee Form Builder (14 November 2026)

- Added **Admin → Form Builder** with a drag-and-drop field library, ordered canvas, tap-to-edit mobile sheet, click-to-edit field inspector, role-based publication, and form lifecycle (draft / published / archived).
- Added **My Forms** for authenticated workspace members to fill published forms, attach supported small files, and view their own submission history.
- Added admin-only response review statuses: submitted, in review, completed, rejected.
- Added validated, workspace-isolated SQLite form definitions, submission versions/field snapshots and protected attachments.
- Added `Form submitted` trigger and form-answer condition/action mapping to existing workflow engine: Create Work Item, Create Task, Set review status. Execution history and atomic action rollback remain in effect.
- Preserved previous task, Work Item, scheduling, invoice, collaboration, and workflow features. Local only; **no public forms**.
- See `INTERNAL_FORMS.md` for permissions, data and error handling, features and limitations.

# v3.7 Workflow Designer

- Jotform-inspired component library + canvas + contextual properties panel with Plane-inspired clean layout.
- Drag-and-drop and accessible reorder buttons; click components to configure.
- Persistent custom controls (up to 8) with server validation, SQLite migration and safe literal placeholders for task titles/comments.
- Frontend checks required values before preview/save. Server remains the authority for rules and workspace access.
- Safe preview renders substituted title/comment values; no data changes in dry run.
- Full mapping and limitations in WORKFLOW_BUILDER_REVIEW.md.
- Retains local-only operation, Work Management, scheduler, invoices and ASML-style blue with sharp 2–4px corners.

## v4.7 — External integrations (staging)
- Added SQLite-backed outgoing webhook destinations, signature rotation, queued HTTPS deliveries, retry/lease recovery, and workflow `send_webhook` action.
- Added allowlisted JSON, static HTML-table, and server-approved read-only SQLite import sources.
- Added scheduled refresh, validated field mappings, stable-key record updates, failure logs and ID-based admin autofill.
- Added Data Setup integration controls; all prior modules retained.
- 200 automated regression tests pass. Live HTTP/third-party and browser interaction verification remain outstanding.

## v5.1 — Form Submission Sync & Operational Assurance
- Two-way SharePoint/Excel form submission mirrors, revision history, admin correction flow and safe conflict handling.
- Admin-only operational monitoring and non-destructive migration/backup acceptance CLI.
- Audit guard verification for revision records, controlled browser UI checks, updated release docs.
- Live tenant, target device and independent security sign-off remain pending.
