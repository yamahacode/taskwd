# TaskAFDY Apollo — M6 Human UAT Execution Pack

Status: **READY TO EXECUTE — NOT ACCEPTED**  
Baseline: PR #8 merged to `feat/apollo-frontend-vnext` at `79b38366667eebd4a09a5d04254b819c6aa96497`.  
Decision owner: the business owner has identified themselves as the designated final approver in conversation. This does not constitute completed tests.  
Scope: 23 Apollo frontend screens (UI-07 Clients and UI-08 Invoices expressly excluded; remain available through legacy paths). Source of truth: `docs/APOLLO_FRONTEND_VNEXT.md` and `docs/M5_FORMAL_ACCEPTANCE_REPORT.md`.

## Before the first test

- Work only in a separately installed **staging environment** with a disposable database, approved backups and synthetic records. Do not change production or the original operational SQLite file.
- Provide distinct Owner, Administrator, Member and Viewer accounts and at least two workspaces for isolation testing. Use different browser profiles or private sessions, not shared cookies.
- Run desktop and mobile browser sessions. Record browser/version, OS, viewport, tested commit, staging URL, test dataset identifier, tester and execution date. Never paste passwords, auth cookies, personal information or raw business records into the acceptance report.
- Set up one published test form with stages, conditional visibility and a synthetic attachment; one published process with an independent approval step; a workflow draft and published version; a Custom Page and Data Setup collection; at least one task with an assignee, checklist and due date.
- Identify **test prerequisites** that are unavailable. Mark those scenarios `BLOCKED`, never `PASS`. Each screen remains `PENDING` until an authorized human signs it.

## Outcomes and evidence

Each row below is a human-executed scenario, **not a claim of execution**. The expected outcomes reflect implemented capabilities documented in the parity audit. Record every run using this template:

| Field | Value |
|---|---|
| Scenario ID | e.g. UAT-03 |
| Tester / account role | __________ |
| Date, commit, browser and viewport | __________ |
| Dataset / staging environment | __________ |
| Expected versus actual result | __________ |
| Outcome | **PASS / FAIL / BLOCKED / NOT RUN** |
| Screenshot or recording reference (redacted) | __________ |
| Defect ID and retest commit, if any | __________ |
| Approver and approval date | __________ |

**Screen-level disposition:** `ACCEPTED` requires all mandatory scenarios for that screen to pass and the business owner or delegated role approver to sign. `ACCEPTED WITH EXCEPTION` requires a written, specific exception and risk acceptance. `REJECTED` means a required scenario fails. `BLOCKED` means a required environment, data, person or decision is missing. An automated PASS in `docs/M5_FORMAL_ACCEPTANCE_REPORT.md` is supporting evidence, not a human result.

## Human execution matrix — all 23 scoped screens

| Scenario | Screen | Role | Actions in the UI | Expected observation |
|---|---|---|---|---|
| UAT-01 | UI-01 Overview | Member / Owner | Sign in; compare task totals and assigned queue against All Tasks and My Work, including a task changed in another tab; refresh. | Overview loads without confusing metrics; displayed task counts and assignment match the same staging records; updates are understandable. |
| UAT-02 | UI-02 Work Items | Member / Viewer | Create and edit a test Work Item, link a task, reload, then remove only a disposable Work Item; switch to Viewer. | Work Item edits persist, linked-task handling follows documented behaviour, and Viewer cannot mutate it. Note any missing legacy board/bulk operations as explicit scope decisions. |
| UAT-03 | UI-03 My Tasks | Member / Viewer | Create assigned task; change title, due date, priority and status; add checklist/comment; refresh and use keyboard through dialog. | Values and activity persist; completion is reflected in task views; dialog receives/returns focus correctly; Viewer cannot edit. |
| UAT-04 | UI-04 Work Item Board | Member / Viewer | Move a disposable task between status columns; reload; repeat at 390px mobile width; attempt as Viewer. | State persists and board is usable without unintended horizontal clipping or unauthorized changes. If expected drag/drop is absent, document the product decision, not an assumed pass. |
| UAT-05 | UI-05 My Day | Member | Set due dates for yesterday, today, this week and no date; inspect buckets around local midnight and daylight-saving edge cases where feasible. | Only current user's work is grouped appropriately; no task disappears or lands in the wrong date bucket. |
| UAT-06 | UI-06 Calendar | Member | Create, edit and delete a synthetic event; place a task due date on the calendar; change month and reload. | Month grid and agenda show correct dates, event persistence and sensible timezone handling. Legacy month-only mode is the parity baseline. |
| UAT-09 | UI-09 Team | Owner / Administrator / Member / Viewer | Review roster for all roles; change a test member's role with authorized account; attempt to edit as Member and Viewer; remove disposable membership. | Roster remains readable to all roles; management is admin/owner only; role restrictions apply; removal copy matches task unassignment. |
| UAT-10 | UI-10 Insights | Owner / Member | Change a staging task's status and inspect task counts, work-item health and team member totals; compare with records. | Metrics reconcile and labels are understandable; note any requested legacy analytics as a separate scope decision. |
| UAT-11 | UI-11 Activity | Owner / Member | Create/update a task or form record; use filter/search and empty-result state; refresh. | Authorized actions appear in readable chronological activity, and filters/empty state explain results. |
| UAT-12 | UI-12 Settings | Owner / Viewer | Toggle Future Light/Dark; reload; inspect workspace information; as Owner create test workspace and export its JSON if safe. | Theme preference persists locally; workspace data belongs to the selected workspace; unsupported account preference editing is not falsely implied. |
| UAT-13 | UI-13 Help & Documentation | Owner / Member | Follow start, form, process, backup, recovery and integration guidance; confirm navigation and screen-reader headings. | Instructions match the actual current UI and do not imply credentials or features that are not configured. |
| UAT-14 | UI-14 Administration | Owner / Administrator / Member / Viewer | Open each tab (Process Studio, Form governance, Workflow configuration, Team and access, Data Setup, Integrations); exercise read-only readiness and audit-integrity; check nonadmins. | Admin tabs render and remain restricted; readiness failures and integration setup gaps are accurately described; no credential is exposed. |
| UAT-15 | UI-15 Data Setup | Owner / Administrator / Member | Create disposable collection, add typed fields and records, edit optional field; try an invalid import and a restricted governance action. | Valid records persist, errors are clear and no data is created on invalid import; governance follows owner-only rules. |
| UAT-16 | UI-16 Custom Pages | Owner / Member / Viewer | Publish a test Custom Page, add/edit typed record and relation, extend schema with optional field, reopen older record. | Existing values survive schema evolution; relation is accurate; field/record ACLs match the configured roles. |
| UAT-17 | UI-17 Workflow Builder | Owner / Administrator | Create draft rule, preview impact, publish, inspect history; cause a synthetic trigger and review run diagnostics. | Draft/publish lifecycle and resulting actions are understandable and accurate; advanced linked-workflow configuration gaps are logged. |
| UAT-18 | UI-18 Processes | Member / Administrator / Viewer | Start published test process; submit bound form; attempt requester self-approval; independently approve/reject from authorized admin. | Requester cannot approve own restricted step; independent admin can act; correct route, state and history persist. |
| UAT-19 | UI-19 Process Studio | Owner / Administrator | Create a draft process with conditional routes and approval node; pin form/version; publish and inspect revisions; reopen canvas. | Process definition and conditional routing persist and remain legible; visual canvas is keyboard/a11y-reviewed. |
| UAT-20 | UI-20 My Forms | Member / Viewer | Open published form listing as a Member and as Viewer; inspect accessible forms and empty states. | Only authorized forms are visible; opening a form transitions clearly into permitted submission activity. |
| UAT-21 | UI-21 Form Builder | Owner / Administrator | Author multistage form with required field, conditional field, visibility, autofill and preview; publish; revise draft. | Preview matches published runtime; invalid states are explained; previous versions remain accessible. |
| UAT-22 | UI-22 Complete Form | Member / Viewer | Complete a published multi-stage form, test required and conditional fields, upload harmless test file and submit; retry invalid/missing values. | Validation and stage transitions are clear; submitted answers/attachment persist; unauthorized action is rejected. |
| UAT-23 | UI-23 Form Responses | Owner / Administrator / Member | View a synthetic submission, revise its status if permitted, inspect linked records, export spreadsheet after validating scope. | Role restrictions apply and exports contain only authorized expected records, with correct types and status. |
| UAT-24 | UI-24 Form Connections | Owner / Administrator | Configure a disposable form-to-task/Work Item/event connection; preview dry-run and activate; submit synthetic form. | Mapped records and links are created only as configured; duplicate and invalid mapping behaviour is clear. Live external integrations have a separate gate. |
| UAT-25 | UI-25 Auth / Workspace | Owner / Member / Viewer | Sign in/out, attempt wrong password, switch between two staging workspaces, refresh; attempt unauthorized cross-workspace record access. | Sessions and selections are clear; wrong credentials show useful error; no cross-workspace data leaks; refresh/logout behave correctly. |

## Required cross-screen accessibility assessment

A human tester must evaluate both **Future Light** and **Future Dark**, including a 320px viewport, 390px mobile, 768px tablet and 1280px desktop. Test at real browser zoom 200% and 400% where supported (device-pixel-ratio emulation alone is insufficient). Verify keyboard-only operation of tasks, dialogs, forms and canvas authoring; focus order, visible focus ring, Escape and focus restoration; an actual screen reader (NVDA/JAWS/VoiceOver); forced colours / Windows High Contrast; legible field boundaries, placeholders, errors, success messages and the stronger muted-text colour treatment. The design owner must approve the current visible field borders and text hierarchy.

Record each observation with exact browser, OS, theme, screen and reproducible steps. Automated contrast tests are supporting evidence only and must not be labelled complete WCAG 2.2 AA certification.

## Required business decisions and exclusions

1. **Clients and Invoices:** UI-07/UI-08 are explicitly outside the 23-screen Apollo migration; validate the retained legacy access route separately before a production cutover.
2. **Legacy parity gaps:** Rich Overview widgets, Work Item bulk board functionality, account-preference mutation without a backend API, advanced workflow controls and historical form exports cannot be presumed accepted. Record each as a required fix, approved exception or scope exclusion.
3. **Historical operations:** Only synthetic databases have been tested. The controlled M6 SQLite snapshot gate does not establish compatibility until a representative owner-approved backup is run and a business sample is reviewed.
4. **Live Microsoft 365 and webhook providers:** No live tenant/endpoint evidence exists. Approve a separate integration test round, or explicitly exclude these integrations from initial production scope if that matches the deployment requirements.
5. **Production authorization:** Business owner preapproval is recorded, but a release decision must name the exact tested build, staging/production environment, exceptions, backup, rollback plan and sign-off date. Do not infer approval of unperformed checks.

## Defect handling and release decision

- Severity **P0**: data loss, auth bypass, cross-workspace disclosure, unrecoverable release. **P1**: core role workflow cannot be completed or an essential accessibility operation is inaccessible. **P2**: workaround exists with tolerable operational impact. **P3**: minor cosmetic or documentation defect.
- P0/P1 remain release-blocking; exceptions for P2/P3 require business-owner acceptance and a referenced follow-up issue.
- For each failure: record scenario, environment, expected versus actual, steps, evidence reference, severity and issue ID. After a correction, run automated regression and require a fresh **human retest** against the corrected commit.
- Final report must state totals for `PASS/FAIL/BLOCKED/NOT RUN` and `ACCEPTED/ACCEPTED WITH EXCEPTION/REJECTED/BLOCKED`, include explicit signature references, and retain independent data/integration/security evidence.

## Sign-off form (do not prepopulate with acceptance)

| Approval domain | Authorized approver | Date | Exact build | Decision | Exceptions / evidence |
|---|---|---|---|---|---|
| Owner / business workflow UAT | Business owner (identity to be recorded at execution) | — | — | PENDING | — |
| Administrator UAT | — | — | — | PENDING | — |
| Member UAT | — | — | — | PENDING | — |
| Viewer UAT | — | — | — | PENDING | — |
| Human accessibility and design | — | — | — | PENDING | — |
| Historical data and restore | — | — | — | BLOCKED (snapshot missing) | — |
| M365 and webhook acceptance | — | — | — | BLOCKED (environment missing) | — |
| Release candidate go/no-go | Business owner | — | — | PENDING | — |

**At publication: 23/23 scoped screens PENDING HUMAN UAT; 0 ACCEPTED.**
