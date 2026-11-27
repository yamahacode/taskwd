# M5 Formal Acceptance & Release Readiness Report — Apollo frontend vNext

Date: 21 November 2026 · Branch `audit/m5-formal-acceptance` → `feat/apollo-frontend-vnext` (Draft PR; never `main`)
Scope: frontend, tests and documentation only. No backend code, SQLite schema, `static/index.html`, authorization policy,
production configuration, credential or real data was changed or used. Clients and Invoices (UI-07/UI-08) are outside the
23-screen scope. All databases in this report are disposable synthetic SQLite files.

**Final decision (section H): BLOCKED.** Engineering validation is complete and every defect found was corrected, but formal
acceptance cannot be declared: no real historical dataset exists, no live-tenant credentials were authorized, and no named
human approver exists for UAT, accessibility or release. **No screen is ACCEPTED. No sign-off is claimed.**

---

## A. Baseline

| Item | Result |
|---|---|
| Starting branch / commit | `feat/apollo-frontend-vnext` @ `7e32dd72d020a4390ac9eb38a17c21666adf553d` ("Merge PR #6") |
| Acceptance branch | `audit/m5-formal-acceptance`, created from that commit (working tree was clean) |
| PR #6 integration | [PR #6](https://github.com/sagrado26/TaskAFDY-Studio/pull/6) state *merged* into `feat/apollo-frontend-vnext`; `git merge-base --is-ancestor 7e32dd7…` confirmed against the fetched branch head |
| CI on `7e32dd7` — Apollo frontend vNext checks | **success** — [run 44948978132](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44948978132) (single job, all steps including the nine Apollo browser scripts) |
| CI on `7e32dd7` — TaskAFDY staging acceptance | **success** — [run 44948978092](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44948978092): Full Python regression, Restart/idempotency/SQLite recovery, Chromium desktop & mobile acceptance, Windows SQLite & process regression — 4/4 jobs success |
| Environment | Node 22.23.5, Python 3.13.18, Playwright 1.63.0 (container Chromium build 1243; CI pins 1.56.0), Linux. Windows jobs were **not** run locally (CI only) |

Exact-head CI for the *final* commit of this PR is recorded in the Draft PR description (a document cannot name its own commit).

## B. Functional acceptance matrix (23 screens)

**Reading the status column.** `TESTED` = exercised by passing automated checks on synthetic data. It is *not* acceptance.
`ACCEPTED` requires a named human approver and has been assigned to **no** screen. All suites below were re-executed in this
milestone (local results in section G; CI results in section A / PR description). Key:
`M1`=browser_apollo_frontend_m1 · `WA`=workflow_advanced · `P0`=browser_apollo_p0 · `A11Y`=a11y_sweep (every screen & admin tab ×
320/390/768/1280) · `CON`=contrast_acceptance (new) · `UAT`=role_uat (new) · `LEQ`/`EEQ`=legacy-vs-Apollo matched-fixture equivalence ·
`M5S`=m5_screens · `PB`=production_build · `SCL`=scale_performance (new) · `HIST`=historical_fixture_apollo_compat (new) · `RB`=rollback_rehearsal ·
unit = `npm run test` (117 tests).

| ID | Screen | Scenarios and evidence (this milestone) | Defects found → corrected | Open gaps | Status |
|---|---|---|---|---|---|
| UI-01 | Overview | metrics + assigned queue (M1, P0); 4 widths (A11Y); both themes (CON); role nav (UAT); 2 000-task render (SCL) | DEF-M5F-01/02/04/05 (shell-wide) | rich legacy dashboard widgets | TESTED — PENDING HUMAN UAT |
| UI-02 | Work Items | create/edit/delete, linked tasks preserved (M5S); create+edit matched to legacy (EEQ); member create, viewer 403 (UAT) | — | board details, bulk operations | TESTED — PENDING HUMAN UAT |
| UI-03 | My Tasks | status/priority/due/assignee edit, checklist, comment persisted (M5S, EEQ); member create/update, viewer 403 + unchanged state (UAT); 2 000 rows + search 93 ms (SCL) | — | keyboard-only full pass; corner cases | TESTED — PENDING HUMAN UAT |
| UI-04 | Work Item Board | board move persisted (M5S); 2 000 cards render 709 ms (SCL); 4 widths (A11Y) | — | drag/drop, mobile UAT | TESTED — PENDING HUMAN UAT |
| UI-05 | My Day | bucket model (unit); member opens (UAT); a11y/contrast (A11Y, CON) | — | real-date UAT | TESTED — PENDING HUMAN UAT |
| UI-06 | Calendar | event CRUD (M1); month grid; member opens (UAT); calendar events matched to legacy (EEQ) | — | timezone / complex scheduling UAT | TESTED — PENDING HUMAN UAT |
| UI-09 | Team | roster for all roles, management admin-only (M5S, UAT); role change rules owner/admin (UAT) | — | invitation flows | TESTED — PENDING HUMAN UAT |
| UI-10 | Insights | metrics + Team members + Work Item health (M5S) | — | metric parity beyond legacy sections | TESTED — PENDING HUMAN UAT |
| UI-11 | Activity | filter + empty state (M5S, P0); audit-integrity read (UAT) | — | — | TESTED — PENDING HUMAN UAT |
| UI-12 | Settings | workspace create, export, Light/Dark persists across reload (A11Y); `Settings` contrast both themes (CON) | — | no account-preference API (backend gap B-1, not invented) | TESTED — PENDING HUMAN UAT |
| UI-13 | Help & Documentation | renders, headings/semantics, 4 widths (A11Y, CON) | — | content parity | TESTED — PENDING HUMAN UAT |
| UI-14 | Administration | six tabs at 4 widths (A11Y); contrast per tab (CON); admin guard + hidden for member/viewer (UAT); webhooks/audit-integrity/readiness reads (UAT) | DEF-M5F-02/03 (field borders, muted text) | live providers | TESTED (scoped) — PENDING HUMAN UAT |
| UI-15 | Data Setup | collection/record create, schema edit, governance settings owner-only (P0, UAT: admin 403, member 403) | — | import/export parity | TESTED — PENDING HUMAN UAT |
| UI-16 | Custom Pages | typed records, ACL, historical-schema record edit, backend refusal to drop stored fields (P0, M5S) | — | real historical schemas | TESTED — PENDING HUMAN UAT |
| UI-17 | Workflow Builder | draft/publish/versions/impact (M1, WA); workflow create via API (UAT); canvas lazy-loaded (PB) | — | advanced controls | TESTED — PENDING HUMAN UAT |
| UI-18 | Processes | start/advance/history; approval: requester cannot approve (UI + API 403), independent admin approves/rejects; matched to legacy (M5S, EEQ) | — | multi-role human UAT | TESTED — PENDING HUMAN UAT |
| UI-19 | Process Studio | native nodes, conditional routes, versions (M1); canvas on demand (PB) | — | visual polish | TESTED — PENDING HUMAN UAT |
| UI-20 | My Forms | published register, open (M1, M5S) | — | personal submission register | TESTED — PENDING HUMAN UAT |
| UI-21 | Form Builder | stages/fields/visibility/autofill/draft lifecycle (M1, unit) | — | complex legacy forms | TESTED — PENDING HUMAN UAT |
| UI-22 | Complete Form | multi-stage, conditional, upload, process-bound; standalone submission matched to legacy (M1, EEQ) | — | multi-role accessibility acceptance | TESTED — PENDING HUMAN UAT |
| UI-23 | Form Responses | review, revision/status, Excel export (M1) | — | large/historical exports | TESTED — PENDING HUMAN UAT |
| UI-24 | Form Connections | governed form→work item/task/event, dry run, runtime matched to legacy (M1, EEQ) | — | complex mappings, live integrations | TESTED — PENDING HUMAN UAT |
| UI-25 | Auth & Workspace | register/login/logout, workspace switch, cross-workspace 404 reads and writes (P0, UAT); wrong-credential error contrast (CON) | — | session/security UAT | TESTED — PENDING HUMAN UAT |

Cross-cutting checks per the 10 acceptance dimensions (all screens unless stated): navigation + accessible names, overflow at four
widths (A11Y: 0 findings), CRUD where supported (rows above), persistence (re-read through API in M5S/EEQ/UAT), permissions
(UAT), validation/error handling (invalid mapping JSON, rejected writes; error banner contrast), loading/empty states (Activity
empty state, `Suspense` status text, lazy-chunk failure recovery in PB), historical compatibility (section E), responsive
behaviour (A11Y, CON reflow), workflow consistency (EEQ: 15 persisted sections compared, all non-empty, no differences).

**Defects found and corrected in this milestone (all frontend; each has a failing-first regression test)**

| ID | Finding | Reproduction (before) | Root cause → fix | Regression test |
|---|---|---|---|---|
| DEF-M5F-01 | Accent text on selected surface: active nav item/avatar 2.85:1 (dark 4.42:1); logo 3.47:1 | `CON` on `7e32dd7`: 128 text + 34 control failures | `--foreground-accent`/`.wind-logo` used the unaltered accent → official `--color-primary-darker` (light), `--color-foreground-link` (dark), `--primary` for logo | `designTokens.test.mjs`, `CON` |
| DEF-M5F-02 | Muted text, nav labels, role text, "View all", placeholders 4.39:1; native textarea placeholder 3.66:1 | `CON` before/after | muted alias covered cards only and Wind resolves `--muted-foreground` once on `<body>`; native placeholders used browser default → alias extended + `--muted-foreground` re-declared, official placeholder tokens | `designTokens.test.mjs`, `CON` |
| DEF-M5F-03 | Text-field/select boundaries 1.1:1 (WCAG 1.4.11); several borders silently missing | `CON` input-boundary 5/5 failing; probe showed `border:0` | `--border` is already `1px solid #…` in Future themes, so `1px solid var(--border)` is an **invalid declaration**; Apollo Future inputs are borderless → `--input` token, boundary restored, declarations fixed | `designTokens.test.mjs` (invalid-declaration guard), `CON` |
| DEF-M5F-04 | No navigation landmark (labelled `<aside>` instead) | `CON` semantics check, 16/16 screens | `<nav aria-label="Main navigation">`; aside renamed | `landmarks.test.mjs`, `CON` |
| DEF-M5F-05 | Task titles / user name ellipsis-clipped under WCAG 1.4.12 text spacing | `CON` text-spacing check | `text-overflow: ellipsis` → wrapping | `designTokens.test.mjs`, `CON` |

Baseline evidence of the failures: `docs/evidence/m5-formal-acceptance/contrast_baseline_BEFORE_fix_at_7e32dd7.json`
(taken on unmodified `7e32dd7` before select elements and Administration/dialog states were added to the measurement; the
extra states exposed no additional product defect beyond the native placeholder).

**Backend engineering recommendation (not changed, per constraints):** **BE-REC-01** — `POST /api/w/<id>/workflows` with a
non-string `trigger` (e.g. an object) raises an unhandled `TypeError` (`dict in dict`, `workflow_engine.py:133-134`) and returns
HTTP 500 instead of 400. The Apollo UI never sends this; recorded as an observation in `role_uat.json`.

## C. Role-based UAT (automated portion — `tests/browser_apollo_role_uat.py`, 46 PASS / 0 FAIL / 1 OBSERVATION)

Expected results derive from `server.py` authorization rules (viewer read-only `member()` l.450; admin-gated routes l.449; owner-only
`data-settings` l.1261; administrator/role changes l.1690-1702) — nothing invented. Every denial was asserted on the server
(HTTP status) and, for viewer, by re-reading state as owner. Full rows: `docs/evidence/m5-formal-acceptance/role_uat.json`.

| Role | Scenario (expected → actual) | Status |
|---|---|---|
| Owner | Add admin/member/viewer 201 ✔ · roster shows 4 roles ✔ · Data Setup collection create 201 ✔ · owner-only governance settings 200 ✔ · webhooks (integration config) read 200 ✔ · create workflow 201 ✔ · audit-integrity `ok:true` ✔ · grant/change administrator role 200 ✔ | PASS ×13 |
| Administrator | Data Setup collection create 201 ✔ · webhooks read 200 ✔ · audit-integrity 200 ✔ · viewer→member 200 ✔ · grant admin 403 ✔ · change an administrator 403 ✔ · governance settings 403 ✔ · Administration and Team navigation present ✔ | PASS ×9 |
| Member | Create task 201 ✔ · update task status 200 ✔ · create work item 201 ✔ · add member 403 ✔ · create collection 403 ✔ · read webhooks 403 ✔ · governance settings 403 ✔ · Administration hidden ✔ · Team roster visible ✔ · New task offered ✔ · My Day and Calendar open ✔ | PASS ×12 |
| Viewer | List tasks 200 ✔ · create task 403 ✔ · edit task 403 ✔ · create work item 403 ✔ · state unchanged (re-read) ✔ · outsider (other workspace) read tasks/roster and create task → 404 ✔ · Administration hidden ✔ · Team roster visible ✔ · no New task button ✔ | PASS ×11 |
| All | No uncaught page errors across scenarios | PASS ×1 (46 PASS rows + 1 backend OBSERVATION in total) |

Additional role evidence re-run this milestone: `M5S` (approval path, member/viewer Team roster), `P0` (Custom Page ACL journey
owner/admin/member/viewer incl. valid-CSRF viewer POST → 403), `EEQ` (rejection status codes equal in legacy and Apollo), legacy
`browser_m3_three_roles.py`.

**PENDING HUMAN UAT (needs judgement or a named person — not passed here):** form submission and process execution by real
operators on realistic forms; approval operations with real approver pairs; visual hierarchy and wording per role; owner-run
workspace/user administration on a staging copy; mobile-device use of My Day/Calendar; Workflow/Process/Form governance review.
Owner, Administrator, Member and Viewer UAT signatories: **none named**.

## D. Accessibility (WCAG 2.2 AA — automated assertions only)

Measured in Chromium from *computed* styles composited over the real ancestor backgrounds (`browser_apollo_contrast_acceptance.py`):
16 navigation screens, 6 Administration tabs and the New task dialog, in Future Light and Future Dark. Threshold 4.5:1 (3:1 large
text and non-text). **Result after corrections: 0 failures in both themes.** Evidence: `docs/evidence/m5-formal-acceptance/contrast_acceptance.json`.

| Element class | Light: count / lowest ratio | Dark: count / lowest ratio |
|---|---|---|
| Normal text | 412 / 4.83 | 412 / 5.68 |
| Muted / helper text | 144 / 4.62 | 144 / 6.75 |
| Button and link text | 538 / 4.62 | 538 / 5.77 |
| Input labels | 42 / 16.12 | 42 / 16.12 |
| Entered values | 56 / 16.12 | 56 / 13.55 |
| Placeholders | 8 / 7.02 | 8 / 5.68 |
| Status badges | 2 / 16.12 | 2 / 16.12 |
| Status messages | 10 / 4.62 | 10 / 6.75 |
| Error banner (real API rejection) | 7.18 | 6.84 |
| Field/select boundary (1.4.11, ≥3) | 56 / 4.39 | 56 / 6.75 |
| Disabled controls (exempt, reported) | 7 / 6.92 | 7 / 7.59 |

Buttons (text on fill): primary rest **6.92** / hover **5.56** (light), **8.41** / **6.94** (dark); secondary rest 16.97 / hover 15.68 (light),
7.59 / 10.01 (dark). Margins in light are thin at 4.62:1 (muted/button text) — a future palette change could regress; the test gates this.

| Check | Result |
|---|---|
| Keyboard order and visible focus (Overview Tab sweep) | PASS — every focused element shows an outline or ring (`A11Y`); focus indicator = 2 px offset ring plus 4 px primary-coloured ring, both themes |
| Modal focus trap, Escape, restore (New task, Task details) | PASS (`A11Y`, `modalFocus.test.mjs`) |
| Accessible names for every visible control, 4 widths × all screens/tabs | PASS, 0 findings (`A11Y`) |
| Structure: `lang`, title, one `main`, one `nav`, one `h1`, no heading jumps, no duplicate ids, valid `aria-labelledby` (16 screens) | PASS after DEF-M5F-04 |
| Reflow 320/390/768/1280 on all screens; 400 %-zoom equivalent (320 CSS px at DPR 4) | PASS — no horizontal scroll (`A11Y`, `CON`) |
| Text-spacing override (1.4.12) on Overview, All Tasks, Settings at 390 px | PASS after DEF-M5F-05 |
| Forced-colors (`forced_colors: active` emulation) on 3 screens | PASS — every control retains a text name or border/outline |

**Outstanding human assessments (not claimed):** screen-reader announcements (NVDA/JAWS/VoiceOver) for dialogs, live regions and the
canvases (Process Studio/Workflow Builder are third-party canvases with only structural checks); real browser zoom to 200–400 %;
Windows High Contrast on hardware; visual hierarchy review of the stronger muted text and visible field borders (design-owner
decision, see `docs/M5_APOLLO_CONTRAST_DECISION.md` addendum); drag-and-drop and canvas keyboard alternatives (WCAG 2.5.7);
gradients/images/charts (the measurement skips non-text graphics beyond field boundaries). **Complete WCAG 2.2 AA compliance is
not asserted.** Accessibility reviewer: **none named**.

## E. Data compatibility

| Evidence | Result |
|---|---|
| `acceptance_v51.run` on `legacy_v43` and `legacy_v49_sample` (migration → backup → disaster restore → compare) | PASS both; restored rows 4 / 7; 0 mismatches; **source SHA-256 unchanged** (`fixture_migration_restore.json`) |
| Apollo readability after migration (`historical_fixture_apollo_compat.py`, private copy, session minted in the copy only) | PASS: tasks, forms, data collections and data records equal source counts via the unchanged API; work-items/workflows/activity/members endpoints return 200; `audit-integrity` `ok:true`; Apollo UI lists the legacy tasks ("Legacy task", "Keep this task") with no page errors; sources unmodified |
| Restart, SQLite backup/restore, idempotency (`tests/ci_restart_recovery.py`) | PASS (integrity ok, 0 FK errors) |
| Legacy → Apollo → legacy roll-forward/rollback on one DB | PASS, schema SHA-256 unchanged (`rollback_rehearsal.json`) |
| Matched legacy-vs-Apollo outcome comparison | PASS, 15 sections, no differences (`browser_apollo_equivalence_extended.py`) |

**Not verifiable with available data — ACCEPTANCE BLOCKER:** the repository contains only two tiny synthetic fixtures
(4 and 7 rows total). They contain **no** published workflow definitions, workflow versions, process instances, form submissions,
attachments, version history or meaningful audit chains. Therefore historical forms *with submissions*, published workflow
definitions, historical process instances, historical Custom Page schemas, version history and audit-trail continuity are
**UNVERIFIED against real data**. Per instruction, synthetic evidence is **not** substituted for this: an owner-authorized
consistent backup (provenance, counts, redaction approval) is required, run with `acceptance_v51.py` / `closure_verify.py` on a copy,
followed by a second-device restore and data-owner review (procedure: `docs/M5_RELEASE_READINESS_EXECUTION.md` §3). Data owner: **none named**.

## F. Integrations (Microsoft 365 and webhooks)

Inspected existing contracts; no integration functionality was invented or modified. Isolated mocks (no network, no credentials);
all executed locally this milestone (module test counts include inherited base tests) and inside the 46-module / 506-test regression:

| Area | Module (tests) | Result |
|---|---|---|
| Authentication/authorization, credential protection | `test_v52_graph_auth` (11): client-credentials acquisition + cache, tenant change does not reuse token, delegated refresh rotation, private token-cache permissions, errors do not echo secrets, scope validation | PASS |
| M365 connection, SharePoint list + Excel table, outbox preserved on Graph error | `test_v44_m365` (15), `test_v50_mirrors` (17), `test_v51_form_mirrors` (22): two-way sync, conflicts, append-only revisions, Excel key columns, disabled endpoint, credentials not leaked | PASS |
| Read-only live probe contract (redaction, no remote call on bad identifiers) | `test_v52_live_probe_contract` (3) | PASS |
| Webhook payload, field mapping, delivery/retry | `test_v46_webhooks` (16: authenticated ingest, dedupe, rotation, admin-only, cross-workspace), `test_v47_integrations` (20: signed outgoing delivery, retries, unsafe-host/DNS rejection, source import rollback, mapping validation) | PASS |
| Queue durability, audit | `test_v44_queue` (11), `test_v481_audit_guard` (1), `audit-integrity` through the UI/API (`UAT`) | PASS |
| Apollo admin surface | role gating of webhooks/integrations (member 403, admin/owner 200) (`UAT`); readiness, webhooks and M365 panels (`M1`, `P0`) | PASS |

**Live-provider testing: NOT PERFORMED.** No tenant, no approved credentials, no authorization. Unverified live operations:
M365 OAuth consent/renewal, SharePoint list and Excel create/update/conflict/race, throttling (429/5xx), real webhook sender
delivery, real outgoing endpoint delivery. The runbook is `M365_LIVE_ACCEPTANCE_V5_2.md` (cases M01–M15, none executed; M08 Excel
race is documented as not proven). Outstanding configuration: tenant app registration and scopes, a staging SharePoint list/Excel
table with the `TaskAFDYKey` column, approved outbound hosts (`TASKAFDY_ALLOWED_HOSTS` / approved external hosts), a named
integration administrator. Legacy-vs-Apollo comparison of M365/webhook delivery remains not compared (needs external systems).

## G. Release readiness

**Verification run (local, final code, isolated synthetic data):**

| Required check | Result |
|---|---|
| Frontend unit tests | PASS — 117/117 (`npm run test`) |
| TypeScript type check | PASS (`tsc --noEmit`) |
| Production build + bundle budget gate | PASS |
| Dependency security audit (`npm audit --omit=dev --audit-level=high`) | PASS — 0 high/critical; **7 low** advisories remain (same count as the PR #6 audit; not assessed further) |
| Full Python regression | PASS — 46 modules / 506 tests (run at the start of this milestone on the unchanged backend; this PR adds Python *test scripts* only, no backend code) |
| Chromium desktop/mobile acceptance (legacy 5 scenarios) | PASS 5/5 |
| Apollo Chromium: M1, workflow_advanced, P0, M5 screens | PASS |
| Accessibility regression (`a11y_sweep` + `contrast_acceptance`) | PASS, 0 findings |
| Legacy/Apollo matched-fixture equivalence (`legacy_equivalence`, `equivalence_extended`) | PASS, no differences |
| Production-build acceptance (`production_build`) | PASS |
| Role UAT, scale/performance, historical-fixture compatibility | PASS (new) |
| Backup/recovery (`ci_restart_recovery`, `acceptance_v51` fixtures) | PASS |
| Rollback rehearsal | PASS |
| Windows SQLite and process regression | **Not run locally** — GitHub `windows-latest` job; result recorded for the exact head in the PR description |

**Performance (reproducible; synthetic; loopback; no throttling unless stated; Chromium headless; `vite preview` of `dist`; temp SQLite):**

| Measurement | Value |
|---|---|
| Bundle (gzip) | initial JS 106 797 B (budget 150 KiB), initial CSS 404 359 B (budget 430 KiB), canvas 574 871 B loaded on demand only |
| Route-level lazy loading | canvas chunk not requested on initial load or Overview; requested only when opening Process Studio/Workflow Builder; ordinary lazy views fetch only their own chunk (`PB`) |
| Cold load, slow-4G + 4× CPU throttle | DOMContentLoaded 3 048 ms, load 3 054 ms, 512 190 B transferred; warm cached load 47 ms DCL |
| 2 000 synthetic tasks (seeded through the API in 12.4 s) | All Tasks first render 575 ms (2 000 DOM rows), search to 1 row 93 ms, Board 709 ms (2 000 cards), My Work 32 ms, Insights 352 ms |
| Navigation between screens with 2 000 tasks | median 47–59 ms per round trip; first (cold chunk) 348–837 ms; 0 ms main-thread long tasks during the loop |
| Failed resource loading | blocked lazy chunk → retryable error, shell stays usable, in-place retry recovers (`PB`) |
| Backend stopped mid-session | shell stays visible with a visible error; after restart on the same DB the session works without re-login and all 2 000 tasks remain (`SCL`) |

Observations (no defect): tables and board render every record (no pagination/virtualization) — fine at 2 000, **not measured
above 2 000**; no approved performance budget for task volume exists, so none is asserted; real-device/real-network and Core Web
Vitals field data are outstanding.

**Security:** SEC-01/02/03 remain closed per `docs/M5_SECURITY_REVIEW_2026-11-21.md`; role/permission and cross-workspace denials re-verified
server-side (section C); credentials not logged (section F). BE-REC-01 (HTTP 500 on malformed trigger) is a robustness issue, not an
authorization bypass. **Independent human security sign-off: OPEN.**

**Recovery and rollback:** SQLite backup/restore and process-restart recovery PASS (isolated). Frontend rollback rehearsal PASS: legacy
frontend reads and edits Apollo-created data and Apollo sees the legacy edit after roll-forward, schema hash unchanged, integrity ok.
This is a rehearsal on a disposable installation; **no production rollback was performed and none is authorized.**

**Open defects:** none open in the frontend scope (DEF-M5F-01…05 corrected and verified). Open recommendation: BE-REC-01 (backend).
Open items needing people/data/access (see H): real historical data, live M365 and webhook providers, human accessibility
assessment, design-owner decision on the contrast treatment, role UAT, independent PR/security review, owner release authorization.

## H. Final decision

**3. BLOCKED** — required data, credentials, environment and decisions are unavailable.

Why not "READY FOR HUMAN UAT": the instructions require an unavailable real historical dataset to be recorded as an acceptance
blocker, and live-tenant verification, named UAT/accessibility/release approvers and a design-owner decision are also missing.
Why not "ENGINEERING CORRECTIONS REQUIRED": every verified frontend defect was corrected and re-tested; no verified defect remains
open (BE-REC-01 is a separate backend recommendation).

Blockers to clear before controlled release: (1) owner-authorized real historical backup + data-owner review + second-device restore;
(2) authorized M365 tenant/credentials and approved webhook endpoints for cases M01–M15; (3) named UAT approvers per role and
completion of the PENDING HUMAN UAT scenarios on a staging copy; (4) human accessibility assessment (screen reader, zoom,
forced colours/High Contrast, visual hierarchy) and design-owner sign-off on the token treatment; (5) independent code and security
review of the combined PR #2; (6) real-device performance measurement and approved budgets; (7) explicit owner authorization for any
production frontend cutover. Windows CI result for the final head and the Draft PR's engineering review remain required before merge.

**Formal acceptance has not been given. Authorized sign-off: none.**
