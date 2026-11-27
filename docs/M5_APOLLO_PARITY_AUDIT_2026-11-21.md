# M5 Apollo Functional Parity Audit — 21 November 2026 (updated after correction cycle 3)

Audit PR: [PR #6](https://github.com/sagrado26/TaskAFDY-Studio/pull/6) (Draft; `audit/m5-apollo-parity-2026-11-21` → `feat/apollo-frontend-vnext`).
Scope: frontend, tests and documentation only. No backend, SQLite schema, `static/index.html`, production configuration, credentials or real data were used. **No screen is ACCEPTED.** Exact-head CI results are recorded as a comment on PR #6 (a docs-only record cannot name its own commit).

## 1. Baseline
Start `bd6033d` on `feat/apollo-frontend-vnext`, clean tree. PR #3 (`d28dff8`), PR #4 (`d62756d`) and PR #5 (`cd6713f`) merges are ancestors. Audit PR opened at `8f42412`: Apollo frontend CI run 44925438326 and backend staging CI run 44925438376 both completed successfully on that exact head (before cycle-2 changes).

## 2. Local verification of code commit `2dbad4b` (isolated synthetic SQLite; Node 22.23.5, Python 3.13, Playwright 1.63.0)
| Check | Result |
|---|---|
| `npm ci`; `npm run check` (108 unit tests, bundle budget gate, `tsc --noEmit`, `vite build`) | PASS |
| `npm audit --omit=dev --audit-level=high` | PASS (7 low advisories remain) |
| `python -m compileall`; `tools/ci_run_regression.py` | PASS — 46 modules / 506 tests |
| `tests/ci_restart_recovery.py` (restart, backup/restore) | PASS |
| Legacy Chromium: 5 scenarios from `checks.yml` | PASS 5/5 |
| Apollo Chromium: `frontend_m1`, `workflow_advanced`, `p0` | PASS 3/3 |
| `browser_apollo_a11y_sweep.py` — every screen and admin tab at 320/390/768/1280: overflow, names, focus, dialogs, dark contrast | PASS, 0 findings |
| `browser_apollo_legacy_equivalence.py` | PASS, no differences |
| `browser_apollo_m5_screens.py` | PASS, 12 checks |
| `browser_apollo_equivalence_extended.py` | PASS: 15 sections compared (all non-empty), no differences |
| `browser_apollo_production_build.py` (serves `dist`; lazy canvas chunk, CSS cascade, chunk-failure retry, synthetic load metrics) | PASS |
| `browser_apollo_rollback_rehearsal.py` (frontend rollback/roll-forward; schema hash unchanged; integrity ok) | PASS |
Not run locally: Windows lifecycle job (GitHub Windows runner); Playwright pin 1.56.0 (container Chromium is build 1243).

## 3. Defects found and corrected (all frontend; each has a regression test)
| ID | Finding | Resolution |
|---|---|---|
| DEF-A11Y-01 | Dialogs did not trap focus; New task ignored Escape; focus not restored | `ModalShell`/`useModalKeyboard`; `modalFocus.test.mjs`, sweep |
| DEF-PARITY-01 | New task forced the creator as assignee | Assignee select incl. Unassigned; equivalence tests |
| DEF-PARITY-02 | Legacy Light/Dark preference missing; dark tokens ineffective (body class handling) | `themePreference.mjs`; sweep |
| DEF-PARITY-03 | Team roster hidden from member/viewer (legacy shows it) | Team nav for all roles, read-only for non-admins; m5 screens test |
| DEF-PARITY-04 | Insights lacked Team members and Work Item health | Added; `insightActivityModel.test.mjs`, m5 screens test |
| DEF-ERR-01 | Invalid import-mapping JSON showed raw parser text | `parseFieldMapping`; `integrationModel.test.mjs` |
| DEF-COPY-01 | Member removal text omitted task unassignment | Corrected to backend behaviour |
| DEF-CI-01 | CI run 44932524677 (head `814e4b3`) failed: earlier dev-server scenarios left Vite running on 5173, so the production-build scenario was served by a stale dev server and timed out. Local runs hid this because processes were killed between scripts | `stop()` now terminates the whole process tree; production/rollback scenarios assert they are served the built assets; verified by running all nine Apollo scripts in CI order with no cleanup between them |
| DEF-CI-02 | CI run 44933892015 (head `cb3ec5f`) failed in the chunk-failure check: after "Try again" the view did not recover on the runner's Chromium (browsers may cache a failed module fetch until reload). Everything before it, including all other Apollo scenarios and the 15-section equivalence, passed | Error state now offers both "Try again" and "Reload page"; the test accepts either recovery path and a test-only switch exercises the reload path (both verified locally) |
| DEF-RES-01 | (introduced and fixed within the performance work) a failed lazy chunk would blank the view and the rejected import stayed cached | `retryLoader.mjs`, `ViewErrorBoundary`; `retryLoader.test.mjs`, production-build test |
| DEF-PERF-01 | Monolithic entry chunk (721 KiB gzip) loaded the Apollo canvas for every user | Route-level code splitting, lazy canvas CSS, intent preloading, vendor chunk, budget gate (`docs/APOLLO_FRONTEND_PERFORMANCE.md`) |
| REG-01 | UI-14 status stale | Re-classified TESTED (scoped) |
Verified without defect: approval path (UI mirrors backend independent-approver rule; self-approval API 403), historical Custom Page schema edit (backend refuses dropping/retyping stored fields; new optional fields editable), viewer/member permission denials, Activity filter/empty state, board move, work-item delete preserving tasks.
Reproduction proof: `browser_apollo_m5_screens.py` fails on the pre-correction sources at the Insights "Team members" assertion; the equivalence run showed the assignment difference before DEF-PARITY-01.

## 4. Legacy-vs-Apollo equivalence (separate identical fixtures, both UIs)
Compared after normalizing ids/timestamps (15 sections, all non-empty): work items, calendar events, form uploads, Form Connection generated links, process form submissions, tasks (incl. assignee, work item, status, priority, due date), task comments (workflow-generated), form submissions (answers, version, status), process instances/events/steps (member starts → independent administrator approves → member completes), workflow runs, activity events, governance audit, members. Also equal: HTTP status of rejected operations (viewer writes, requester self-approval, member adding a member = 403), UI affordances (requester cannot approve, viewer cannot create) and `audit-integrity` result.
**Not compared:** version-history screens and Microsoft 365/webhook delivery (needs external systems). Multi-stage/conditional forms with uploads, Form Connection runtime, calendar events and conditional process routes are now compared (cycle 3).

## 5. Accessibility
Automated: no overflow at 320/390/768/1280, all visible controls named, visible focus, modal focus trap/Escape/focus restore, dark theme text contrast ≥ 4.5:1.
**Accessible Apollo Light implementation:** user-approved Apollo semantic token aliases now map primary button backgrounds to `--color-primary-darker` and raised-card supporting text to `--color-foreground-secondary`; see `docs/M5_APOLLO_CONTRAST_DECISION.md`. The previous ratios (4.39:1 muted text on cards, 3.47:1 primary buttons) describe the uncorrected Future Light theme. Exact-head CI, full rendered-state contrast verification and human assessment (screen reader, zoom, forced colours) remain pending.

## 6. 23-screen matrix (statuses unchanged in meaning; none ACCEPTED)
| ID | Screen | Evidence | Status | Open gaps | Accessibility | Role evidence |
|---|---|---|---|---|---|---|
| UI-01 | Overview | App.tsx task metrics, assigned queue; browser overview smoke | TESTED | Rich alerts, complete legacy dashboard widgets, manual UAT | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-02 | Work Items | WorkItems.tsx search/details/create/edit/delete/link tasks; browser CRUD journey and workItemModel.test.mjs; **M5 cycle 2:** work item edit and delete (linked tasks preserved) in `browser_apollo_m5_screens.py`; create+edit matched against legacy in `browser_apollo_equivalence_extended.py` | TESTED | Rich legacy Work Item board details and bulk operations | Automated sweep only; human review PENDING | owner automated; viewer writes rejected (API 403) |
| UI-03 | My Tasks | App.tsx, TaskDetails.tsx: filter, details, assignment, due dates, checklist/comments; Chromium task-edit journey; **M5 cycle 2:** task edit (status/priority/due/assignee), checklist and comment persistence; create+edit matched against legacy incl. workflow comment and activity rows | TESTED | Full keyboard, role-based UAT and legacy corner cases | Automated sweep only; human review PENDING | owner/member/viewer automated; viewer writes rejected |
| UI-04 | Work Item Board | TaskBoard.tsx four status columns, edit guard, open details; Chromium board move and taskWorkspaceModel.test.mjs; **M5 cycle 2:** board move persisted to SQLite (`browser_apollo_m5_screens.py`) | TESTED | Drag/drop or other legacy-specific board interactions; mobile UAT | Automated sweep only; human review PENDING | owner automated |
| UI-05 | My Day | MyDay.tsx overdue/today/week/later/unscheduled buckets; browser nav and pure model test; **M5 cycle 2:** independently code-audited (bucket model, assignment filter); no new defect found; no new browser scenario | TESTED | Personal scheduling refinements, real-world date/time UAT | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-06 | Calendar | CalendarView.tsx month grid, date agenda, event CRUD, task due dates; Chromium event journey and model tests; **M5 cycle 2:** independently code-audited (event validation, month grid); no new defect found; legacy calendar is month-only, so Apollo's month view matches its modes (an earlier note about week/day modes was incorrect) | TESTED | Complex scheduling and timezone UAT | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-09 | Team | TeamStudio.tsx membership, role transitions; browser member→viewer and teamPolicy.test.mjs; **M5 cycle 2:** Team is now a top-level screen for every role (read-only roster for member/viewer, management stays administrator-only; DEF-PARITY-03); verified for member and viewer, removal copy corrected to match backend (tasks are unassigned) | TESTED | Wider access/invitation flows, owner/member/viewer UAT | Automated sweep only; human review PENDING | owner/admin manage; member and viewer read-only roster automated |
| UI-10 | Insights | Insights.tsx task metrics, status distribution, work-item count; insightActivityModel.test.mjs; **M5 cycle 2:** added legacy Team members metric and Work Item health (DEF-PARITY-04); verified in Chromium | TESTED | Browser acceptance, metrics parity and accessibility evidence pending | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-11 | Activity | ActivityView.tsx authorized workspace activity feed, query filter; insightActivityModel.test.mjs; **M5 cycle 2:** search/filter and empty state verified in Chromium; actor/field names verified against `GET /activity` | TESTED | Browser acceptance, search/filter parity and accessibility evidence pending | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-12 | Settings | WorkspaceSupport.tsx account/workspace view, creation via existing API, JSON export, backup guidance, **client-side Light/Dark appearance (shares legacy `taskafdy_theme` key; no backend API)**; Chromium owner smoke; themePreference.test.mjs; a11y sweep persistence/reload/contrast | TESTED | Backend account-preference mutation does not exist and is NOT invented (documented gap B-1); human a11y and manual role UAT pending | Automated sweep only; human review PENDING | owner automated |
| UI-13 | Help & Documentation | WorkspaceSupport.tsx start/process/form/installation/backup/restore/M365/webhook guidance; browser smoke | TESTED | Complete legacy help parity, contextual guidance and accessibility UAT pending | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-14 | Administration | App.tsx Configure navigation: Process Studio, Form governance, Workflow configuration, Team and access, Data Setup, Integrations (readiness, audit-integrity verification, webhooks, M365); admin-guard smoke; a11y sweep visits every admin tab at 320/390/768/1280; **M5 cycle 2:** import-source mapping now reports a readable error for invalid JSON (DEF-ERR-01) with no record created | TESTED (scoped, re-classified from INTEGRATED by the 21 Nov audit) | Functional per-tab role UAT, live Microsoft 365/webhook provider testing, human accessibility review | Automated sweep only; human review PENDING | admin guard; member/viewer have no Administration (automated) |
| UI-15 | Data Setup | DataSetup.tsx collection schemas, records, governance settings; dataSetupModel.test.mjs | TESTED | Browser acceptance, import/export, dynamic pages and integration admin parity pending | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-16 | Custom Pages | CustomPages.tsx typed record and ACL journeys; relation to ordinary Data Setup collection persisted in Chromium; **M5 cycle 2:** record stored before optional fields were added is edited through Apollo; stored values preserved; backend refusal to drop/retype stored fields verified | TESTED | Historical schema, complex relationships, accessibility and manual UAT pending | Automated sweep only; human review PENDING | owner/member/viewer ACL journey automated |
| UI-17 | Workflow Builder | WorkflowStudio.tsx Apollo canvas, bounded rule editor, drafts, impact, versions, preview; browser publish journey and workflowDraftModel.test.mjs | TESTED | Advanced controls, linked workflow input/output mapping, hook selectors, approvals and run diagnostics | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-18 | Processes | Operations.tsx published process start, advance, history, bound form; Chromium real-backend process journey; **M5 cycle 2:** approval journey verified: requester cannot approve (UI disabled, API 403, state unchanged), independent administrator approves and rejects; matched against legacy | TESTED | Multi-role approval UAT, historical process cases | Automated sweep only; human review PENDING | requester, independent administrator and viewer automated |
| UI-19 | Process Studio | ProcessStudio.tsx native Apollo nodes, conditional routes, typed comparisons, pinned forms/maps, versions; processAuthoringModel.test.mjs and Chromium authoring journey | TESTED | Visual polish, all route/role cases, accessibility UAT | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-20 | My Forms | Operations.tsx published forms register and open; Chromium operator role checks | TESTED | Personal submission register and richer history | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-21 | Form Builder | FormStudio.tsx, FormVisibilityEditor.tsx, FormAutofill.tsx, FormPreview.tsx: stage/field/visibility/autofill/draft lifecycle; browser and formAuthoringModel.test.mjs | TESTED | Full legacy complex-form cases, manual authoring UAT | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-22 | Complete Form | Operations.tsx: multi-stage, conditional, upload and process-bound submissions; Chromium attachment/stage/visibility/autofill journeys; **M5 cycle 2:** standalone form submission by a member matched against legacy (same persisted answers/status) | TESTED | Full multi-role and accessibility acceptance | Automated sweep only; human review PENDING | member automated (matched to legacy) |
| UI-23 | Form Responses | FormResponses.tsx authorized review, revision/status, linked records, Excel export; M4 browser response journey | TESTED | Role UAT, large/historical response exports | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-24 | Form Connections | FormConnections.tsx, formConnectionsModel.mjs: governed form→work item/task/event, preview/activation; browser dry-run and persistence | TESTED | Complex mapping combinations, external/integration acceptance | Automated sweep only; human review PENDING | Not independently verified; manual UAT PENDING |
| UI-25 | Auth / Workspace | App.tsx login/register/logout, workspace selector and isolation; browser role/switch tests, model.test.mjs | TESTED | Manual session/security UAT, 320/390/768/1280 acceptance | Automated sweep only; human review PENDING | owner/admin/member/viewer and workspace isolation automated |

## 7. Outstanding acceptance gates
| Gate | State |
|---|---|
| Automated regression (frontend, backend, SQLite, recovery, Chromium) | Green locally at `2dbad4b`; exact-head CI on PR #6 |
| Independent code review of PR #6 | OPEN |
| Manual role UAT and exploratory testing of all 23 screens | OPEN |
| Remaining equivalence scope (version-history screens; M365/webhook delivery) | OPEN — external systems needed for the latter |
| Design-system decision on contrast (button accent, muted text) | Approved and implemented using official Apollo tokens; exact-head CI, rendered-state and human accessibility checks pending |
| Human accessibility assessment | OPEN |
| Backend account-preference API (Settings) | Not supported; not invented — decision only |
| Historical/real data validation | OPEN — needs authorized data |
| Live Microsoft 365 / webhook providers | OPEN — needs tenant and credentials |
| Performance and rollback | Automated synthetic baseline, budgets and frontend-rollback rehearsal DONE (`docs/APOLLO_FRONTEND_PERFORMANCE.md`); device/real-network measurement and production rollback approval OPEN |
| Owner acceptance and release authorization | OPEN |

## 8. Recommendation
**Engineering complete for the automated scope — ready for independent acceptance review, with explicit exceptions.** Further engineering is not expected to reduce risk until the open items above, which need people or external access (design-owner contrast decision, UAT, real data, live providers, accessibility assessment), are scheduled. This is not a production-release recommendation.
