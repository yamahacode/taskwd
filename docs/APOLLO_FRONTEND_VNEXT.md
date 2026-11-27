# TaskAFDY Frontend — Replacement Contract

Status (23 November 2026): **merged into main; production release still blocked pending acceptance**.

## Post-merge scope and rollback clarification

The original frontend-only migration contract below documents the initial decision and
must not be interpreted as a current claim that no backend files or SQLite schema changed.
The separately reviewed P0 alert feature (PR #10, later included in PR #2) introduced
`alerts.SCHEMA` initialization in `server.py` plus persisted alert and event hooks.
Those additions are present in the merged development baseline.

For any upgrade or rollback: take a consistent SQLite backup first, rehearse additive
schema compatibility and restore on an isolated copy, and preserve alert history.
Rolling back React assets alone does not undo Python/schema changes; reverting the
backend or dropping the alerts table is **not** an authorized production rollback.
Historical data acceptance, live provider checks, human UAT and explicit release
authorization remain separate mandatory gates.

The remainder of this document includes dated historical implementation checkpoints.

## Merge-history reconciliation — 26 November 2026

GitHub PR metadata confirms PR #3 (M1–M3, d28dff8) merged directly into main; PRs #4–#11 merged into the Apollo feature branch: #4 d62756d, #5 cd6713f5, #6 7e32dd72, #7 7d903a57, #8 79b38366, #9 eda55b61, #10 89e8eca7, #11 0f9ae4d1. PR #2 integrated the feature branch into main at 4a0940c6 on 22 November; PR #12 stabilization merged at f0aaf930. PR #13 remains open and unmerged. Historical draft labels below describe their original checkpoints, not current PR state.

| Milestone | Integration disposition | Acceptance disposition |
|---|---|---|
| M1 | Integrated via #2/#3 | Formal acceptance not established |
| M2 | Integrated via #2/#3/#4 | Formal acceptance not established |
| M3 | Integrated via #2/#3/#4 | Formal acceptance not established |
| M4 | Workflow/Process Studio integrated via #2/#4 | Operator acceptance and remediation regression evidence outstanding |
| M5 | Evidence and corrections integrated via #2/#6/#7/#12 | Historical data, human UAT, live provider and release approvals outstanding |

Merge metadata is not exact-head test evidence or product acceptance. All 13 original PR #2 review threads were unresolved at inspection. Backend remediation in #13 must be tracked separately from the original frontend-only contract. Production remains unauthorized. M6 acceptance packs (#8/#9) are evidence preparation, not completed human acceptance.

## Product decision

Replace TaskAFDY's entire **visual frontend** with Apollo Core + Apollo Wind (React/TypeScript).
Introduce Apollo React only for specialized builder canvases after engine compatibility is established.
Preserve the existing Python/SQLite backend, public and private APIs, stored entities, integrations,
authentication, permissions, data provenance, audit events, process versions, workflow execution and
all existing automation behaviors. **No backend or database change is authorized for this migration.**

## Immutable interfaces

- Python files such as \`server.py\`, \`workflow_engine.py\`, \`forms_engine.py\`,
  \`process_execution.py\`, \`process_forms.py\`, and integration adapters remain unchanged.
- Auth uses existing same-origin HttpOnly session cookie + \`/api/me\` CSRF; no new auth service.
- Existing endpoints, payloads, response schemas and errors are source of truth. Never write directly
  to SQLite from React.
- Browser must not disable permission, version, ownership or task-bound approval guards.
- Existing published definitions, audit logs, forms and saved workflow state retain their format.
- Maintain local-only deployment: built assets bundled locally; dev dependencies never required at runtime
  once the static frontend is built. Production remains unauthorized.

## UI architecture

- \`frontend/wind/\`: TypeScript + React + Apollo Wind + Apollo Core.
- Apollo Core semantic tokens and Wind component APIs take precedence; local CSS permitted for
  application layout, compact density, and app-specific geometry, not a competing component library.
- Compact targets: 12–14 px body, 32–36 px desktop controls, 44 px touch targets on mobile, small radii,
  1 primary action per surface, quiet supporting text, icon + accessible action names.
- Navigation is task-first, with clear Work / Operations / Configure groupings and path context.
- Responsive layouts: >=1280 desktop, 768 tablet, 390/320 mobile; no document-level overflow.
- Every interactive action has loading/error feedback and preserves form data during non-destructive navigation.
- Full keyboard navigation, visible focus, accessible names and confirmation for irreversible operations.
- Stable semantic \`data-*\` hooks for automation where needed.

## P1/P2 engineering verification closure — 21 November 2026 (PR #5, draft)

**Engineering implementation and the scoped automated regression gate are closed. Product acceptance, independent review, complete legacy parity and M5 release authorization remain open.** PR #5 (`feat/apollo-p1-p2-parity`) implements UI-12 Settings, UI-13 Help & Documentation and UI-16 operator Custom Pages on top of PR #4 P0. Existing Python/SQLite engines and runtime contracts remain unchanged.

**Exact verified source/test commit:** `9a7f293b34bd94307aa518de0f8a35c17658446f`.

- [Apollo frontend checks 44864224929](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44864224929) **PASS**: pinned dependencies, JavaScript unit tests, TypeScript, production build, real Python/Vite/Chromium acceptance, owner/member/viewer page ACL journey, linked Custom Page record persisted against ordinary Data Setup collection, Settings workspace creation and JSON export, and Help backup/restore/integration content.
- [Backend staging acceptance 44864225091](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44864225091) **PASS**: Python regressions, Windows SQLite/process, restart/recovery and legacy desktop/mobile Chromium.
- A failed intermediate run [44863927349](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44863927349) exposed a test synchronization race: the relation browser scenario inspected records before the save POST completed. Test correction `9a7f293b` explicitly waits for HTTP 201 and a visible persisted record, and the rerun passed.
- UI-12 **TESTED (scoped)**: account/workspace display, existing `POST /api/workspaces` creation, authorized workspace JSON download, administration navigation and backup guidance. Appearance/theme controls and unsupported account preference mutations still require scope/legacy parity decision.
- UI-13 **TESTED (scoped)**: getting-started, operational guidance, offline/server context, documented backup/verify/restore commands, Microsoft 365/webhook advice and browser smoke. Contextual help, content completeness and accessibility UAT remain open.
- UI-16 **TESTED (scoped)**: role-scoped page discovery, authorized typed create/edit, member/viewer read/write restrictions, relation selection through published pages or admin-accessible Data Setup collections and real-backend browser persistence. Historical schema changes, complex relations, accessibility and wider UAT remain open.
- **Non-automated release blockers**: independent PR review, owner/administrator/member/viewer UAT at desktop/mobile viewports, keyboard/focus and accessibility audit, real authorized historical-database comparison, performance/rollback approvals, and explicit owner frontend-cutover authorization. External Microsoft 365/webhook tenant acceptance remains separate. This checkpoint neither merges any branch nor authorizes deployment.

**Current implementation register: 22 TESTED (representative/scoped), 1 INTEGRATED, 0 SPECIFIED, 0 ACCEPTED.** This categorization does **not** imply full functional parity; known gaps are listed below. UI-07 Clients and UI-08 Invoices remain excluded from the 23-screen Apollo scope while existing Python/SQLite data is retained.

## M5 formal acceptance — 21 November 2026 (Draft PR, `audit/m5-formal-acceptance`)

Independent acceptance run after PR #6: see `docs/M5_FORMAL_ACCEPTANCE_REPORT.md` (decision **BLOCKED** — real historical data, live providers and named approvers unavailable; no screen ACCEPTED). Corrected five frontend accessibility defects (DEF-M5F-01…05) found by new computed-contrast, semantics, reflow, text-spacing and forced-colours checks. New automated checks: `browser_apollo_contrast_acceptance.py`, `browser_apollo_role_uat.py`, `browser_apollo_scale_performance.py`, `historical_fixture_apollo_compat.py` (all in the Apollo workflow). Evidence JSON: `docs/evidence/m5-formal-acceptance/`. Backend recommendation BE-REC-01 (HTTP 500 on a non-string workflow trigger) is documented, not changed.

## M5 correction cycle 3 — performance, rollback and equivalence closure — 21 November 2026 (PR #6, draft)

- **Bundle/loading (DEF-PERF-01):** the 721 KiB-gzip single entry chunk is now 106 KiB gzip; the Apollo canvas (575 KiB gzip) loads only for the two canvas builders; budgets are enforced by `npm run check`. Details, measurements and recommended follow-ups: `docs/APOLLO_FRONTEND_PERFORMANCE.md`. Verified against the **production build** by `tests/browser_apollo_production_build.py`.
- **Rollback rehearsal:** `tests/browser_apollo_rollback_rehearsal.py` — frontend-only rollback and roll-forward on one synthetic database; schema hash unchanged, integrity `ok`. Production rollback approval remains an owner action.
- **Equivalence closure:** `browser_apollo_equivalence_extended.py` now also covers multi-stage + conditional form with file upload (high and low severity), Form Connection runtime (work item, task, calendar event and links), calendar events, and conditional process routes (high → approval, low → skip) — 15 persisted sections compared, no differences. Remaining not compared: version-history screens, Microsoft 365/webhook delivery (external).
- Contrast: Accessible Apollo Light approved and implemented (`docs/M5_APOLLO_CONTRAST_DECISION.md`); rendered-state measurement and further corrections in the formal acceptance addendum.

## M5 correction cycle 2 — 21 November 2026 (PR #6, draft)

Audit PR: [PR #6](https://github.com/sagrado26/TaskAFDY-Studio/pull/6) (`audit/m5-apollo-parity-2026-11-21` → `feat/apollo-frontend-vnext`, Draft). Exact-head CI results are recorded in that PR; nothing here is an acceptance record.

New defects found and corrected (frontend only; each has a regression test):

| ID | Finding | Correction | Regression test |
|---|---|---|---|
| DEF-PARITY-03 | Legacy Team roster is visible to every role; Apollo hid Team inside Administration | Team nav for all roles, read-only roster for non-administrators | `browser_apollo_m5_screens.py` (member, viewer), `model.test.mjs` |
| DEF-PARITY-04 | Insights lacked legacy Team members metric and Work Item health | Added both | `browser_apollo_m5_screens.py`, `insightActivityModel.test.mjs` |
| DEF-ERR-01 | Invalid import-mapping JSON surfaced a raw `JSON.parse` message | `parseFieldMapping` readable errors | `integrationModel.test.mjs`, `browser_apollo_m5_screens.py` |
| DEF-COPY-01 | Member removal text omitted that tasks are unassigned (backend behaviour) | Copy corrected | covered by roster scenario |

New verification: `browser_apollo_m5_screens.py` (12 screen/role checks), `browser_apollo_equivalence_extended.py` (identical fixtures through legacy and Apollo; 11 persisted sections compared and required to be non-empty: work items, tasks, task comments, form submissions, process instances/events/steps, workflow runs, activity, governance audit, members; plus HTTP status codes of rejected operations, UI affordances and `audit-integrity`), `contrastTokens.test.mjs`. Contrast analysis and options: `docs/M5_APOLLO_CONTRAST_DECISION.md`. Full results: `docs/M5_APOLLO_PARITY_AUDIT_2026-11-21.md`.

Unchanged boundaries: no ACCEPTED status; legacy `static/index.html`, Python backend, SQLite schemas and production configuration untouched.

## M5 independent engineering audit — 21 November 2026 (branch `audit/m5-apollo-parity-2026-11-21`)

Baseline: `feat/apollo-frontend-vnext` @ `bd6033d`; PR #3, #4 and #5 merge commits (`d28dff8`, `d62756d`, `cd6713f`) are ancestors of HEAD. Clean working tree. No backend, SQLite schema, `static/index.html` or production configuration was modified. Status labels below are unchanged in meaning: nothing is ACCEPTED.

**Locally executed verification (Node 22.23.5, Python 3.13, Playwright 1.63.0 against pre-installed Chromium):**

| Check | Command | Result |
|---|---|---|
| Frontend install | `cd frontend/wind && npm ci` | PASS (615 packages) |
| Unit + TypeScript + build | `npm run check` | PASS — 100 unit tests, `tsc --noEmit`, `vite build` |
| Dependency audit | `npm audit --omit=dev --audit-level=high` | PASS for high/critical; 7 **low** advisories remain (transitive, unreviewed) |
| Python compile | `python -m compileall -q -x '(^|/)tools/' .` | PASS |
| Python regression | `python tools/ci_run_regression.py --timeout 180` | PASS — 46 modules, 506 tests |
| Historical SQLite rehearsal | `acceptance_v51.run` on `legacy_v43` and `legacy_v49_sample` | PASS; source SHA-256 unchanged |
| Restart / backup / recovery | `python tests/ci_restart_recovery.py` | PASS |
| Legacy Chromium (5 scenarios in `checks.yml`) | `python tests/<scenario>.py` | PASS (5/5) |
| Apollo Chromium | `browser_apollo_frontend_m1.py`, `browser_apollo_workflow_advanced.py`, `browser_apollo_p0.py` | PASS (3/3) |
| **New** responsive/a11y sweep | `browser_apollo_a11y_sweep.py` | PASS after fixes (see defects) |
| **New** legacy-vs-Apollo equivalence | `browser_apollo_legacy_equivalence.py` | PASS after fix (see defects) |

Environment limitations: the Windows lifecycle job and GitHub-hosted runners were not run locally; Playwright 1.63.0 was used instead of the CI pin 1.56.0 because the container's Chromium build is 1243. All databases were isolated synthetic SQLite.

**Defects found and corrected (frontend only):**

1. **DEF-A11Y-01 — modal dialogs did not trap keyboard focus and New task ignored Escape.** Reproduced by the sweep (focus escaped to the page behind; Escape did not close; focus was not restored). Fix: `ModalShell.tsx` + `useModalKeyboard.ts` (Escape, Tab/Shift+Tab wrap, focus restore) used by New task and Task Details; `modalFocus.test.mjs`.
2. **DEF-PARITY-01 — New task could not be created unassigned or assigned to another member.** Legacy defaults to Unassigned; Apollo forced the creator. The equivalence run showed this as the only persisted-state difference. Fix: Assignee select (default remains the creator, so existing behaviour and tests are unchanged); `newTaskPayload` in `taskWorkspaceModel.mjs` with tests.
3. **DEF-PARITY-02 — legacy Light/Dark appearance control missing from Settings.** Added as a browser-only preference using the legacy `taskafdy_theme` key. Two bugs found while verifying it: Apollo's dark tokens bind to `body.dark` and `main.tsx` unconditionally re-added `future-light`; both corrected (`themePreference.mjs`).
4. **Stale register status:** UI-14 was INTEGRATED although its tabs, audit-integrity and readiness controls are implemented and now covered by the sweep; re-classified TESTED (scoped).

**Automated accessibility/responsive coverage added:** every navigable screen and every Administration tab at 320/390/768/1280 px — no horizontal overflow, every visible control has an accessible name, keyboard focus is visible, dialog behaviour, dark-theme text contrast. **This is automated only; human accessibility assessment is PENDING.**

**Open findings (not corrected, require a decision):**

- **A11Y-OPEN-01 (design system):** in both themes' Apollo palette, muted text measures 4.39:1 (below WCAG AA 4.5:1) and white-on-accent primary buttons 3.47:1. These are Apollo Core token values; local overrides were deliberately not made. Needs design-system/accessibility owner decision.
- **B-1 (backend, undocumented elsewhere):** no account-preference API exists; Settings therefore cannot persist account preferences. No backend change was made.
- **Test-harness note (resolved):** `stop()` in `browser_apollo_frontend_m1.py` used to leave the `vite` child running between scenarios; it now terminates the whole process tree (DEF-CI-01).
- Not audited at depth in this pass (code/automation only, no independent exploratory UAT): per-screen edge cases for UI-02/04/05/06/09/10/11, historical Custom Page schemas, approval-rule and webhook error paths, live Microsoft 365. Their existing TESTED status rests on prior CI evidence plus this run's regression pass.
- Equivalence scope is narrow: registration, task creation (title/description/priority/due date/assignment), activity row, workspace and role rows. Edit, process, form, workflow and rejected-operation equivalence on matched fixtures remain OPEN.

## Feature parity register — implementation evidence updated 21 November 2026

Legend: **SPECIFIED** = identified but no native React equivalent; **UI IN PROGRESS** = partial UI not wired; **INTEGRATED** = wired to existing APIs but automated coverage insufficient; **TESTED** = representative model/browser scenarios passed; **ACCEPTED** = full feature parity, role/accessibility/UAT and release criteria signed off. **TESTED does not mean full legacy parity** and no row is yet ACCEPTED.

Evidence: [Apollo CI run 44795502440](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44795502440) passed TypeScript, build, pure JS tests and real-backend Chromium browser smoke at commit a7f496b; [backend staging run 44795502117](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44795502117) passed at the same commit. The verified backend from main PR #3 was subsequently incorporated on this feature branch only via two-parent merge b15a92c; run evidence for that integrated head is tracked separately and is not retrospectively attributed to older builds. The browser suite lives in tests/browser_apollo_frontend_m1.py; pure model tests live in frontend/wind/src/*.test.mjs.

| ID | Existing screen | Apollo implementation and supporting evidence | Status | Unclosed parity / acceptance gap |
|---|---|---|---|---|
| UI-01 | Overview | App.tsx task metrics, assigned queue; browser overview smoke | TESTED | Rich alerts, complete legacy dashboard widgets, manual UAT |
| UI-02 | Work Items | WorkItems.tsx search/details/create/edit/delete/link tasks; browser CRUD journey and workItemModel.test.mjs; **M5 cycle 2:** work item edit and delete (linked tasks preserved) in `browser_apollo_m5_screens.py`; create+edit matched against legacy in `browser_apollo_equivalence_extended.py` | TESTED | Rich legacy Work Item board details and bulk operations |
| UI-03 | My Tasks | App.tsx, TaskDetails.tsx: filter, details, assignment, due dates, checklist/comments; Chromium task-edit journey; **M5 cycle 2:** task edit (status/priority/due/assignee), checklist and comment persistence; create+edit matched against legacy incl. workflow comment and activity rows | TESTED | Full keyboard, role-based UAT and legacy corner cases |
| UI-04 | Work Item Board | TaskBoard.tsx four status columns, edit guard, open details; Chromium board move and taskWorkspaceModel.test.mjs; **M5 cycle 2:** board move persisted to SQLite (`browser_apollo_m5_screens.py`) | TESTED | Drag/drop or other legacy-specific board interactions; mobile UAT |
| UI-05 | My Day | MyDay.tsx overdue/today/week/later/unscheduled buckets; browser nav and pure model test; **M5 cycle 2:** independently code-audited (bucket model, assignment filter); no new defect found; no new browser scenario | TESTED | Personal scheduling refinements, real-world date/time UAT |
| UI-06 | Calendar | CalendarView.tsx month grid, date agenda, event CRUD, task due dates; Chromium event journey and model tests; **M5 cycle 2:** independently code-audited (event validation, month grid); no new defect found; legacy calendar is month-only, so Apollo's month view matches its modes (an earlier note about week/day modes was incorrect) | TESTED | Complex scheduling and timezone UAT |
| UI-09 | Team | TeamStudio.tsx membership, role transitions; browser member→viewer and teamPolicy.test.mjs; **M5 cycle 2:** Team is now a top-level screen for every role (read-only roster for member/viewer, management stays administrator-only; DEF-PARITY-03); verified for member and viewer, removal copy corrected to match backend (tasks are unassigned) | TESTED | Wider access/invitation flows, owner/member/viewer UAT |
| UI-10 | Insights | Insights.tsx task metrics, status distribution, work-item count; insightActivityModel.test.mjs; **M5 cycle 2:** added legacy Team members metric and Work Item health (DEF-PARITY-04); verified in Chromium | TESTED | Browser acceptance, metrics parity and accessibility evidence pending |
| UI-11 | Activity | ActivityView.tsx authorized workspace activity feed, query filter; insightActivityModel.test.mjs; **M5 cycle 2:** search/filter and empty state verified in Chromium; actor/field names verified against `GET /activity` | TESTED | Browser acceptance, search/filter parity and accessibility evidence pending |
| UI-12 | Settings | WorkspaceSupport.tsx account/workspace view, creation via existing API, JSON export, backup guidance, **client-side Light/Dark appearance (shares legacy `taskafdy_theme` key; no backend API)**; Chromium owner smoke; themePreference.test.mjs; a11y sweep persistence/reload/contrast | TESTED | Backend account-preference mutation does not exist and is NOT invented (documented gap B-1); human a11y and manual role UAT pending |
| UI-13 | Help & Documentation | WorkspaceSupport.tsx start/process/form/installation/backup/restore/M365/webhook guidance; browser smoke | TESTED | Complete legacy help parity, contextual guidance and accessibility UAT pending |
| UI-14 | Administration | App.tsx Configure navigation: Process Studio, Form governance, Workflow configuration, Team and access, Data Setup, Integrations (readiness, audit-integrity verification, webhooks, M365); admin-guard smoke; a11y sweep visits every admin tab at 320/390/768/1280; **M5 cycle 2:** import-source mapping now reports a readable error for invalid JSON (DEF-ERR-01) with no record created | TESTED (scoped, re-classified from INTEGRATED by the 21 Nov audit) | Functional per-tab role UAT, live Microsoft 365/webhook provider testing, human accessibility review |
| UI-15 | Data Setup | DataSetup.tsx collection schemas, records, governance settings; dataSetupModel.test.mjs | TESTED | Browser acceptance, import/export, dynamic pages and integration admin parity pending |
| UI-16 | Custom Pages | CustomPages.tsx typed record and ACL journeys; relation to ordinary Data Setup collection persisted in Chromium; **M5 cycle 2:** record stored before optional fields were added is edited through Apollo; stored values preserved; backend refusal to drop/retype stored fields verified | TESTED | Historical schema, complex relationships, accessibility and manual UAT pending |
| UI-17 | Workflow Builder | WorkflowStudio.tsx Apollo canvas, bounded rule editor, drafts, impact, versions, preview; browser publish journey and workflowDraftModel.test.mjs | TESTED | Advanced controls, linked workflow input/output mapping, hook selectors, approvals and run diagnostics |
| UI-18 | Processes | Operations.tsx published process start, advance, history, bound form; Chromium real-backend process journey; **M5 cycle 2:** approval journey verified: requester cannot approve (UI disabled, API 403, state unchanged), independent administrator approves and rejects; matched against legacy | TESTED | Multi-role approval UAT, historical process cases |
| UI-19 | Process Studio | ProcessStudio.tsx native Apollo nodes, conditional routes, typed comparisons, pinned forms/maps, versions; processAuthoringModel.test.mjs and Chromium authoring journey | TESTED | Visual polish, all route/role cases, accessibility UAT |
| UI-20 | My Forms | Operations.tsx published forms register and open; Chromium operator role checks | TESTED | Personal submission register and richer history |
| UI-21 | Form Builder | FormStudio.tsx, FormVisibilityEditor.tsx, FormAutofill.tsx, FormPreview.tsx: stage/field/visibility/autofill/draft lifecycle; browser and formAuthoringModel.test.mjs | TESTED | Full legacy complex-form cases, manual authoring UAT |
| UI-22 | Complete Form | Operations.tsx: multi-stage, conditional, upload and process-bound submissions; Chromium attachment/stage/visibility/autofill journeys; **M5 cycle 2:** standalone form submission by a member matched against legacy (same persisted answers/status) | TESTED | Full multi-role and accessibility acceptance |
| UI-23 | Form Responses | FormResponses.tsx authorized review, revision/status, linked records, Excel export; M4 browser response journey | TESTED | Role UAT, large/historical response exports |
| UI-24 | Form Connections | FormConnections.tsx, formConnectionsModel.mjs: governed form→work item/task/event, preview/activation; browser dry-run and persistence | TESTED | Complex mapping combinations, external/integration acceptance |
| UI-25 | Auth / Workspace | App.tsx login/register/logout, workspace selector and isolation; browser role/switch tests, model.test.mjs | TESTED | Manual session/security UAT, 320/390/768/1280 acceptance |

**P1/P2 current scope (23 screens): 23 TESTED (scoped), 0 INTEGRATED, 0 SPECIFIED, 0 ACCEPTED.** Verified P1/P2 source/test commit `9a7f293b` passed Apollo CI 44864224929 and staging CI 44864225091. This is representative automated coverage, not human parity/UAT approval. All 23 screens still require final acceptance and the legacy frontend stays in place until explicit owner authorization.

## M5 acceptance handoff — independent sign-off required (21 November 2026)

**Engineering gate:** P1/P2 implemented, scoped automation green at `9a7f293b`. This is a handoff for review, **not** an approval record. The legacy frontend remains active. PR #5 remains draft on top of PR #4; PR #4 remains separate from draft PR #2. The following evidence must be collected on an **exact PR-head commit** before any merge or cutover decision.

| Gate | Required evidence and reviewer | State |
|---|---|---|
| A. Code review and branch compatibility | Independent reviewer examines PR #5 diff, CSRF/workspace isolation, state races, page ACL and relation loading; reconciles PR #4/PR #2 branch heads and any `main` backend updates. | OPEN — no independent sign-off recorded |
| B. Functional parity by role | Owner/admin/member/viewer browser journeys now execute in the same isolated SQLite test, including ACL read/write restrictions and role changes; 23-screen manual operator evidence and reviewer signatures still required. | PARTIAL — four-role automated journey PASS; full manual UAT OPEN |
| C. Mobile and accessibility | Automated horizontal-overflow checks on UI-12/13/16 at 320/390/768/1280 passed on `a4aa3967`; keyboard tab/focus/escape, screen-reader names/status, high zoom, form errors and human legacy comparison remain to be reviewed. | PARTIAL — responsive CI PASS; independent accessibility UAT OPEN |
| D. Historical dataset and safety | CI now runs non-destructive migration/restore with before/after SHA-256 checks on legacy v4.3 and v4.9 synthetic fixture databases. Independently authorized real business backup and manual history/attachment inspection unavailable. | PARTIAL — fixture rehearsal PASS; real-data acceptance OPEN |
| E. Legacy-vs-Apollo equivalence | Chromium now verifies a task created via Apollo appears in the retained legacy UI against the same isolated backend. Complete matched-workflow comparisons on independent synthetic DB copies are still required. | PARTIAL — cross-frontend task smoke PASS; full equivalence OPEN |
| F. Integrations | Test genuine authorized Microsoft 365 tenant/webhook paths (consent, denied permissions, retry, reconciliation and no duplicate delivery). Do not infer this from local mock/contract tests. | OPEN |
| G. Performance and rollback | Record bundle size, cold/warm launch, navigation latency and mobile resource use; rehearse reversible frontend-only rollback without migrating or deleting SQLite data. | OPEN |
| H. Acceptance and authorization | Named owner signs 23-screen product acceptance and separately authorizes merge/cutover; production release requires another explicit authorization. | OPEN |

**M5 responsive engineering evidence:** At source/test commit `44a28e58`, Apollo CI [44865026407](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44865026407) failed because the new 320 px Help overflow assertion measured 596 px document width. Commit `a4aa39679f230722a138b03221ae0d903d3d73ec` wrapped long backup/restore command blocks. Exact-head [Apollo CI 44865305633](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44865305633) **PASS** (including all 320/390/768/1280 Settings/Help/Custom Pages responsive checks); [staging CI 44865305584](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44865305584) **PASS** (Python, Windows/SQLite, recovery, legacy desktop/mobile). This closes scoped horizontal-overflow regression verification, **not accessibility acceptance**.

**M5 B/D/E automated evidence (21 November 2026):** Source/test head `8c851dd3999d8ce54e565991017ed066122b5048` — [Apollo CI 44866447028](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44866447028) **PASS**, including owner/admin/member/viewer journeys and Apollo-created task visibility in the retained legacy UI. [Staging CI 44866446944](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44866446944) **PASS**, including migration, backup/restore and unchanged SHA-256 on synthetic SQLite legacy v4.3/v4.9 fixtures. These are scoped automated sub-gates only; no real historical business backup, full 23-screen human UAT, or independent matched-database parity comparison was supplied. No merge or production approval implied.

**Current known screen-level exceptions:** UI-12 appearance/theme parity and any desired account preference backend contract; UI-13 full legacy documentation/help completeness; UI-16 complex/historical linked-record behavior. Other parity-row exceptions remain listed individually in the register and cannot be implicitly waived. UI-07/08 (Clients/Invoices) stay outside this migration scope by product decision; legacy Python APIs/data must remain intact.

**Release guard:** never replace `static/index.html`, merge to `main`, change production configuration or claim 23/23 accepted solely because CI is green.

## Mandatory backend contract tests

- All existing 460 Python tests across 45 modules (recorded accepted main baseline).
- Three-role process execution and independent approval; request cannot self-approve.
- Published workflow and form versions immutable; rollback and historical submissions preserved.
- Task CRUD, assignment and role enforcement; process-bound task transition rejects bypass attempts.
- M365/SharePoint/Excel/webhook settings are preserved; live tenant acceptance separately required.
- Form data setup schemas, stored records, retention settings and audit events unchanged.
- Historical SQLite schema migration, backup/restore and restart checks.
- Responsive desktop/mobile, keyboard/screen-reader and local-offline operation.

## Acceptance gate before replacing \`static/index.html\`

1. All feature-parity register rows are IMPLEMENTED and TESTED, not merely linked to legacy.
2. Existing Python tests and new frontend/browser scenarios all green.
3. Browser operator UAT for owner, admin, member and viewer, desktop/mobile, with recorded evidence.
4. Old and new frontend on independent synthetic DB copies produce equal required outcomes.
5. Approved cutover/rollback instructions, static bundle performance measurements, accessibility findings resolved.
6. Owner explicitly authorizes frontend cutover to \`main\`; production remains separately authorized.

## First migration slice (M1)

An isolated UI is being built under \`frontend/wind\` against existing Python HTTP APIs.
M1 includes local auth/workspace selection, Overview, My Work, All Tasks, Forms/Processes registers,
and task creation/completion. Other controls remain in the current frontend until their React parity
is established. **The M1 pilot is not a finished UI replacement.**

## Subsequent scopes

M2 — Work Items, board, My Day, calendar, Insights and Activity. Clients and Invoices are excluded from the Apollo replacement by owner decision (21 Nov 2026); existing backend data and endpoints remain preserved.
M3 — Forms, Form Builder, submissions, connections and data setup.
M4 — Workflow Builder and Process Studio, transition/evidence management and administration.
M5 — Feature-parity closure, performance, accessibility and controlled cutover.

## Change control

- All frontend changes occur on \`feat/apollo-frontend-vnext\` or successor topic branches.
- No edits to Python, operational database, migrations, integrations, or current legacy \`static/\`
  outside separately reviewed and approved defect corrections.
- No production release from this branch.

## Implementation checkpoint — Apollo native canvases and role separation (20 Nov 2026)

This checkpoint records **implementation in the draft PR**, not production acceptance.

- **General users (including members):** task-first Overview/My Work, published Forms, process start/history, step completion, independent approval actions under server authorization. Viewer roles remain read-only.
- **Workspace administrators/owners:** separate Configure workspace; process definition editing, impact preflight, publish and Apollo-native Process Studio canvas. The configuration workspace is not exposed to member/viewer navigation.
- **Official canvas components:** `@uipath/apollo-react/canvas` `BaseCanvas`, `StageNode`, `CanvasZoomControls`; `@uipath/apollo-react/canvas/xyflow/react` for graph interaction. No homemade canvas or node drawing.
- **Process canvas semantics:** supports existing ordered steps, conditional forward routes, rejection routes and version-pinned publishes. Node layout coordinates are presentation-only; route/step changes go through the Python API. Native node visual does not imply unsupported parallel/BPMN execution.
- **Workflow canvas semantics:** trigger → AND conditions → ordered actions; view-only during this slice. Workflow authoring, versions, simulation, run logs and publishing still need full React parity.
- **Apollo styling:** Core/Wind semantic variables replace custom hardcoded colors in the pilot shell; Future Light theme and Apollo React canvas CSS are bundled.
- **Test additions:** pure graph-model tests and native Chromium operator/admin canvas test scenarios. Treat coverage as provisional until the latest GitHub CI revision passes.

### Explicitly incomplete features

Full Form Builder, file/attachment forms, complete advanced form field widgets, complete workflow authoring, conditional route and mapping editors, data setup, integrations, and other non-M1 surfaces remain open in the migration parity register. **Do not cut over from the legacy frontend yet.**

### Safety gates

- No Python API, SQLite schema, backend execution engine, or integration adapter modifications in this checkpoint.
- Keep existing `main` and operational installations untouched.
- Require backend regression, React type-check/build, browser role/permission tests, and operator UAT before a merge.

## Frontend continuation checkpoint — M4/M5 authoring and operator parity (20 Nov 2026)

Mainline backend verified-defect fixes were merged as PR #3 (`main` HEAD `d28dff8`). This draft frontend PR #2 has **not** merged those changes into its older base. Reconcile both lines before release; do not overwrite backend fixes.

### Implemented within this draft PR

- **Admin Form Builder**: nine supported backend field types, stable field keys, basic conditional display, multi-stage form structure, submitter roles, versioned draft/save, compatibility impact checks, publish and restore historical versions as new versions. Field/stage mutations are immutable and have unit coverage. Published forms and historic submissions are untouched by unsaved drafts.
- **Operator Form Renderer**: published-form listing, multi-stage fill/validation, conditional visibility and cleanup of hidden answers, optional PDF/PNG/JPEG/TXT attachments (512KB bound) to the existing workspace-scoped upload API; pinned process forms use the process-instance upload/submit routes.
- **Admin Workflow Builder**: native Apollo React stage-node canvas, bounded trigger → AND conditions → ordered actions model, workflow draft editing, impact review, publish, rollback, dry-run preview, and recent run history. The canvas does not imply graph branching or support arbitrary execution code.
- **Role boundaries**: general members have operator task/forms/process surfaces, admins/owners configure definitions, and viewers receive read-only user actions; backend workspace authorization remains authoritative.
- **Visual foundation**: official Apollo Core/Wind token system; `@uipath/apollo-react/canvas` `BaseCanvas` and `StageNode` for both Process Studio and workflow diagrams.

### Remaining before full frontend parity

- Advanced Form Builder autofill, workflow/connection mapping editors and response-review administration.
- Process Studio visual conditional-route and form field-map editing, version-impact and role-acceptance edge cases.
- Workflow Builder complex custom controls, linked-child workflow mapping, outgoing webhook selectors, contextual condition-value pickers, governance approvals, and advanced error/retry navigation.
- Full general-user task/work-item boards, calendar, client/invoice operations, reporting/activity, personal submissions/history, and mobile operator acceptance.
- Administration Data Setup, member access and integration/settings surfaces including Microsoft 365/SharePoint/Excel.
- Dependency lockfile for fully reproducible Apollo installs; transient npm registry 404 errors have appeared for unavailable Tiptap `3.35.0` transitive tarballs. A 3.34.0 extension override was added but complete lockfile/pinning is not yet confirmed.

### CI and acceptance status

A successful Apollo build and Chromium acceptance run for the initial form and workflow authoring slice exists on `7ea8ef8`: `44725596820`. Subsequent multi-stage upload and member/viewer tests are separate and should not be called passing until their latest workflow completes. Keep PR #2 **draft** and do not cut over from legacy frontend until comprehensive parity and regression gates pass.

## Operational Work Items migration checkpoint (20 Nov 2026)

The Apollo frontend now includes a **general-user Work Items surface** (`frontend/wind/src/WorkItems.tsx`) wired to the existing `/api/w/{wid}/work-items` and `/api/work-items/{id}` contracts. It provides search, create, edit, task-linked progress, and a details panel. Viewer access is read-only; member/admin/owner write requests remain subject to the Python authorization layer.

The new Work Items implementation uses Apollo Wind inputs, cards, badges and buttons with semantic tokens. The legacy work-item `color` value is retained unchanged when editing; `#009FE3` is the **existing API default for new records**, not a UI color token. No database or backend files changed.

Coverage includes `workItemModel.test.mjs`, role-aware navigation tests, and a Chromium create/edit journey in `tests/browser_apollo_frontend_m1.py`. **Status is integrated pending final CI verification and broader parity**: work-item-specific board interactions, rich linked-task management, permissions UAT, and full legacy parity remain to be accepted. This is not a cutover authorization.

## M3 operational workspace checkpoint (20 Nov 2026)

Changes remain restricted to draft PR #2 and preserve the accepted Python/SQLite API.
This checkpoint describes **implemented React code, not completed UAT or authorization to cut over**.

| Surface | Apollo implementation | Existing server contract |
|---|---|---|
| Work Items | Search, create/edit/delete, linked task count and new linked task | `/api/w/{wid}/work-items`, `/api/work-items/{id}` |
| Task detail | Full metadata edit, assignment, work-item link, due date, comments/checklist/delete | `/api/tasks/{id}`, `/api/tasks/{id}/checklist`, `/api/tasks/{id}/comments` |
| Board | Four status lanes with accessible status-select transitions and detail opening | `/api/tasks/{id}` PATCH |
| My Day | Overdue, due today, next seven days, later and unscheduled assigned work | Existing task list |
| Calendar | Six-week month grid, day agenda, tasks due, create/edit/delete events | `/api/w/{wid}/events`, `/api/events/{id}` |
| Create task | Title, description, priority, due date, optional linked Work Item | `/api/w/{wid}/tasks` POST |

Authorization: viewer has no create/edit/delete controls. Status/assignment editing and board shortcuts are withheld from process-bound tasks; server guards remain authoritative. Comment/checklist operations still go through role-checked APIs.

Verification coverage: pure `taskWorkspaceModel.test.mjs` for ordered status lanes, immutable patch shapes, local date and six-week calendar boundaries, event windows and due-date buckets; `model.test.mjs` for all-role navigation; Playwright real-backend Chromium journeys for work-item editing/linking, task details, status move, My Day, calendar and legacy process/form workflows. **Final CI, owner/member/viewer UAT, keyboard and mobile acceptance remain required.**

Remaining frontend-replacement work beyond this slice includes richer work-item board management, Insights, Activity, clients and invoices, advanced scheduling, administration and data/integration parity. The legacy UI remains in place.

## M4 authoring parity implementation checkpoint — 20 Nov 2026

**Status: implemented on draft PR #2, pending final browser and role-based UAT.** These changes do not authorize cutover or change the Python/SQLite runtime.

### Process Studio parity

- Native Apollo React `BaseCanvas` and `StageNode` remain the primary process graph. Routing is still an ordered, forward-only process model, **not** arbitrary BPMN branches.
- Inspector now authors the backend-supported conditional routes (maximum 8 per step), typed text/number/boolean comparisons and later-step destinations, with live Apollo edges.
- Step assignee selection respects eligible workspace members; approvals can only choose owners/admins. Step type changes remove properties forbidden by the backend.
- A published form can be bound to a step and its **published version pinned**; scalar form fields can map to process data keys. Older pinned version fields are loaded from form history. Updating a bound form version resets stale mappings for review.
- Move-up/down protects the first-step rule and forward references. Existing delete/required-field validation, draft optimistic revisions, impact checks and publish remain intact.
- Published process history is visible. `Restore as draft` creates a **new unpublished revision** through the existing PATCH API; historical published versions and running instances remain pinned.
- Pure-model checks: `processAuthoringModel.test.mjs`; real-browser process publish with routed/mapped steps is covered in `tests/browser_apollo_frontend_m1.py`.

### Form Studio parity

- Conditional field visibility editor supports the exact Python `equals`/`not_equals` grammar and grouped AND/OR rules, restricted to earlier select, radio or checkbox fields (maximum eight rules).
- Existing versioned forms can now be previewed without submitting answers, reordering fields within stages, editing stage descriptions and reviewing compatibility before publishing.
- New Data Setup autofill editor maps permitted collection sources, source lookup columns and up to 20 form fields while the backend validates workspace access and schema compatibility. The operator form renderer uses the authorized autofill API and requires confirmation of the filled values before submission.
- Administrator response review shows pinned snapshots, effective/original answers, linked records and sync revisions; changes review status via the existing admin-only PATCH endpoint and offers existing Excel export. Historic submissions are not replaced.
- Archive, discard saved draft and delete unused form actions use existing guarded endpoints and preserve server-side dependency/history constraints.
- A new Form Connections builder edits and previews the legacy managed-workflow mapping for form submission → Work Item, task, calendar event, including choice-based priority and assignee mapping. Dry-run does not write records; enabling a live connection requires confirmation. It edits the **currently live form**, never silently applies unsaved form draft fields.
- Unit coverage: `formAuthoringModel.test.mjs`, `formConnectionsModel.test.mjs`, existing `formDraftModel.test.mjs` and `formSubmissionModel.test.mjs`. Chromium browser tests cover conditional preview/publish, autofill, responses, process routes, connections and read-only roles.

### Outstanding gates

- Confirm final combined Apollo frontend and Python staging acceptance on the same branch head. Earlier first-pass M4 browser runs exposed selector/visibility integration errors; do not count the new slice green until the latest run passes.
- Manual owner/admin/member/viewer authoring and submission UAT, 320/390/768/1280 viewport inspection, accessibility/focus review, and historical data migration samples before any release.
- `main` includes reviewed backend corrections absent from the draft PR base; reconcile those changes before cutover, but do not merge the frontend PR or edit `main` without explicit authorization.

## M5 advanced Workflow Builder implementation checkpoint — 20 Nov 2026

This checkpoint supersedes the *historical* earlier note that main PR #3 had not been incorporated. Merge commit b15a92c has main d28dff8 as its second parent and preserves the entire Apollo feature tree; compare now reports **0 behind main**. No edits or merges to main were made during this feature work.

### Implemented on the draft Apollo branch

- Native Apollo workflow canvas remains bounded to trigger → conjunction of conditions → ordered actions. It is not a free-form BPMN execution engine.
- Custom control authoring now supports add/edit/delete with backend-aligned lowercase keys, uniqueness, maximum eight controls, text/number/choice types and validated numeric defaults.
- Child-workflow selectors restrict choices to the same trigger and exclude the current workflow. Input mapping binds each declared child custom control to a supported source field or its default; output mapping binds created_task_id/work_item_id into validated parent variables (maximum eight); on_failure supports fail/continue.
- Outgoing webhook action selection uses only enabled workspace destinations returned by the authorized Python API; no secrets are displayed. Assignment selectors use workspace members, and apply_form_connection defaults to the exact published form scope.
- Condition editor uses contextual status, priority, currency, workspace member, Work Item, incoming webhook and scoped form-answer choices. The backend's restricted contains operator is not presented for numeric/choice/checkbox conditions.
- Saved-draft approval panel uses the existing workflow approval API; owner approval is only offered for saved and unchanged definitions, with independent approver enforcement delegated to the backend.
- Read-only execution diagnostics expose workflow runs, parent linkage, version/detail, durable jobs/attempts/errors, and outgoing delivery attempts/errors. Automatic retries are delegated to the existing engine; **no unsupported manual retry action was introduced**.
- Pure tests: workflowAdvancedModel.test.mjs plus prior workflowDraftModel.test.mjs. New real-browser scenario tests/browser_apollo_workflow_advanced.py authors custom controls, maps parent→child inputs/outputs, chooses fail/continue and publishes against an isolated SQLite backend; Apollo CI is configured to run this alongside tests/browser_apollo_frontend_m1.py.

### Remaining acceptance boundaries

- Only successful CI runs on the latest exact commit count as verified. Manual multi-role approval UAT, genuine external webhook delivery checks, long-chain/cycle edge cases, historical version behavior, full keyboard/viewport inspection and performance remain outstanding.
- M3 and M4 implementations are recorded above and in the evidence-aligned 25-screen register. Historical checkpoint only: Clients and Invoices were subsequently removed from scope; Insights, Activity and Data Setup entered implementation on the P0 follow-up branch. Custom Pages and broader administration remain open.
- Do not merge draft PR #2 to main, replace the production static frontend, or claim full 23-screen parity without explicit acceptance.

## Owner-approved scope revision and P0 follow-up — 21 November 2026

Clients and Invoices are **removed from the product migration scope**, not erased from SQLite or the existing Python API. Keep original UI identifiers UI-07/UI-08 retired for traceability. The active parity target is **23 screens**. No code under `static/` or Python backend changes in this branch.

P0 working branch: `feat/apollo-p0-closure`, based on `feat/apollo-frontend-vnext`. Includes M2 Insights and Activity, M3 Data Setup management and unit tests. Their new parity rows remain IMPLEMENTED until CI/browser acceptance is verified. The remaining P0 M4 administration/integrations scope requires a detailed endpoint-by-endpoint closure audit. This branch is not a production release.

### P0 automated verification checkpoint — 21 November 2026

P0-01 Insights, P0-02 Activity, P0-03 Data Setup and P0-04 administration/configuration are implemented on `feat/apollo-p0-closure` with real-backend Chromium coverage, responsive checks and regression CI passing at `8792488`. This is **engineering implementation verified**, not formal M2–M4 parity acceptance. The M4 administration screen remains INTEGRATED because full external/tenant operations and role-based acceptance are outstanding. Independent PR review, live provider validation, multi-role/accessibility UAT and final M5 cutover controls remain open. Both Clients and Invoices remain excluded from 23-screen frontend scope with historical backend data preserved.

### P0 final engineering review and regression closeout — 21 November 2026

P0 implementation (M2 Insights and Activity, M3 Data Setup and page authoring, M4 integration administration) passed source/test CI at `d4f9a6ab3fa617c42fe367d1eb20552f7d6bf2a0`: [Apollo frontend CI](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44851738730) and [staging acceptance](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44851738710). All 15 automated review findings were remediated and review threads resolved. **Implementation verified does not equal formal acceptance.** The 23-screen parity target remains 19 TESTED (scoped), 1 INTEGRATED, 3 SPECIFIED, 0 ACCEPTED. Manual multi-role/keyboard/a11y acceptance, real Microsoft 365 and webhook delivery, and controlled cutover remain blocked on evidence/authorization. PR #4 targets the Apollo integration branch only and must not be interpreted as approval to merge PR #2 to `main` or to deploy production.
