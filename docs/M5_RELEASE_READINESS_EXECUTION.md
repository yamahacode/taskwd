# TaskAFDY Studio — M5 readiness execution and hold points

**Scope:** Apollo vNext development branch (`feat/apollo-frontend-vnext`), after PR #4 and PR #5 were merged into that branch. PR #2 remains draft against `main`. **Disposition:** DEVELOPMENT INTEGRATION VERIFIED; M5 HUMAN ACCEPTANCE OPEN; NO CUTOVER AUTHORIZED.

This record distinguishes (a) executable evidence from disposable synthetic environments, (b) code-review findings, and (c) approvals only an authorized independent reviewer, data owner or release owner can provide. It is not a release certificate. No change to production, `main`, the Python backend, or SQLite schema is authorized by this record.

## 1. Code, security, authorization and branch compatibility

Technical source review inspected `App.tsx`, `CustomPages.tsx`, `customPageModel.mjs`, `WorkspaceSupport.tsx`, the browser suites and the existing Python APIs.

| Finding or check | Evidence | Disposition |
|---|---|---|
| CSRF and role enforcement | Browser suite sends a **valid session CSRF token** for the viewer-denied Custom Page POST and asserts HTTP 403. Member can edit before demotion; viewer cannot thereafter. | Automated regression exists; independent security assessor still required. |
| Custom Pages access | Authorized page read/write filtering and backend API enforcement; owner/admin fallback relation selectors for ordinary Data Setup collections; relation creation verified through real-backend Chromium. | Representative synthetic tests PASS at baseline; historical schemas and adversarial authorization audit open. |
| Workspace isolation | Browser suite checks that an authenticated user without workspace membership receives HTTP 404 for another workspace's tasks, page listing and record creation (with valid CSRF); owner/member/viewer ACL journeys remain covered. | Automated cross-workspace negative checks PASS on `5e3d3b0`; independent adversarial review still open. |
| Accessibility finding | Record edit actions previously had indistinguishable `Edit` names. Now `Edit record #<id>` with Chromium assertion; page selection exposes `aria-pressed`. | Automated Chromium regression PASS at merged vNext; human keyboard/screen-reader review open. |
| Branch ancestry | PR #4 and PR #5 were merged into `feat/apollo-frontend-vnext`, with P1/P2 merge commit `cd6713f5c3ac8824d33ecd8cf4a8e763b2112cd3`; both exact merge-head workflows passed. | Development integration resolved; PR #2 remains draft against `main`; human release acceptance not implied. |
| Review authorization | PR #5's technical audit was documented, but no independent human approval was recorded before development integration. | **BLOCKED** for release until qualified independent reviewer signs off on combined PR #2. |

**Security finding closure (21 November 2026):** SEC-01 (logout failure), SEC-02 (deterministic npm lockfile and high/critical production-dependency audit), and SEC-03 (workspace component state isolation) are **TECHNICALLY CLOSED** on verified vNext code head `a931cf54205cc18dc67e789c3cc128f7966b8916`. [Apollo CI 44878307572](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44878307572) and [staging CI 44878307570](https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44878307570) both **PASS**. Supporting proof, previous failure and residual scope are recorded in [M5 Security Review](M5_SECURITY_REVIEW_2026-11-21.md). **Independent human security sign-off and release authorization remain OPEN.** No `main` merge or production cutover implied.

## 2. Twenty-three-screen user acceptance

`docs/APOLLO_FRONTEND_VNEXT.md` is the authoritative screen register: **22 representative/scoped TESTED, 1 INTEGRATED (UI-14 Administration), 0 ACCEPTED**. A four-role synthetic Chromium journey (owner/admin/member/viewer) covers key navigation, page read/write permissions, member role transitions, data setup and operator actions. **This does not prove 23-by-4 full manual UAT.**

Required real-world evidence: named operator and role, exact candidate SHA, screen ID, keyboard and mobile viewport, fixture/record reference (redacted), expected result, actual result, PASS/FAIL/BLOCKED, defect link, date and independent signoff. Test each applicable screen with owner, admin, member and viewer. Negative permission outcomes count as success only when the server—not just the UI—enforces them.

**Gate B: BLOCKED pending human UAT.** Do not convert 22 TESTED into ACCEPTED automatically.

## 3. Authorized historical SQLite backup

Existing `acceptance_v51.py` rehearses migration and restore on **temporary copies**, using read-only historical source files. Staging CI now runs it against legacy v4.3 and v4.9 synthetic fixtures and checks that each source SHA-256 remains identical before and after. Evidence: `qa/ci_historical_fixture_acceptance.json` uploaded with the Python CI report. These fixtures are **not** an owner-authorized historical business database.

Owner-driven safe procedure, on an independently created and authorized **consistent backup**, never a running DB:

```bash
python acceptance_v51.py --database /private/path/to/authorized-copy.sqlite3 --report historical-migration.json
python closure_verify.py --database /private/path/to/authorized-copy.sqlite3 --report closure-status.json
```

Compare historical submissions, attachments, workflow versions, old clients/invoices (retained on the backend), record counts and audit history with a second independent copy; review sanitized exceptions and perform a second-device restore. Never upload employee records, tokens or unredacted backups. **Gate D: BLOCKED until backup provenance, actual data, and owner approval are available.**

## 4. Legacy-versus-Apollo outcome equivalence

The automated Chromium test creates a task through Apollo and confirms the retained legacy UI can read the same task through the isolated Python API. This is useful **fallback compatibility**, but uses **one** test backend. It is **not** a matched outcome comparison on two separate disposable databases.

To close Gate E, create two fresh databases from the same sanitized, authorized starting fixture and run the same scripted task, process, form, custom-page, role and audit scenarios independently against the two UIs. Normalize volatile IDs/timestamps; compare persisted business outcomes and negative authorization checks. Record scenario pairs and explain any legitimate UI differences. **Gate E: OPEN.**

## 5. Accessibility and performance

Automated responsive horizontal-overflow checks at 320/390/768/1280 pixels have passed for Settings, Help and Custom Pages. Custom Page selection supports keyboard Enter and `aria-pressed`; record Edit actions have unique accessible names pending exact-head verification. The browser suite also emits `qa/ci_apollo/m5_performance_baseline.json` with built asset raw/gzip sizes and an isolated development-browser navigation sample; this reporting passed after PR #5's development merge.

**Not yet certified:** real-device cold/warm launch and interaction latency, approved size/time budgets, color contrast, screen-reader announcements, focus traps and error recovery, high zoom, reduced motion and WCAG review after TaskAFDY branding. **Gate C/G: PARTIAL**; no fabricated numeric SLA or human accessibility pass.

## 6. Frontend-only rollback rehearsal and release decision

The cross-frontend smoke already proves the retained legacy frontend can read an Apollo-created record **while both serve the same disposable test backend**. That is a fallback smoke, **not an actual production cutover/rollback**.

Before release, in an isolated installation only: (1) take a verified SQLite snapshot; (2) record existing legacy `static/index.html` and static asset hashes; (3) point an isolated test ingress to the Apollo build without changing Python/SQLite; (4) exercise role journeys and compare data; (5) revert ingress/assets to the byte-identical legacy frontend; (6) verify records and audit integrity are intact, and measure recovery time; (7) obtain review and owner signoff.

**GO/NO-GO: NO-GO** until all 23 screens are formally accepted, independent code/security and accessibility reviews are signed, authorized historical data and integration tests pass, performance and rollback criteria are approved, and an owner explicitly authorizes the frontend cutover. Production requires separate release authority.

## Evidence tracking

- PR #5: https://github.com/sagrado26/TaskAFDY-Studio/pull/5
- Initial B/D/E automated pass at source/test `8c851dd3999d8ce54e565991017ed066122b5048`: Apollo CI https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44866447028 ; staging CI https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44866446944 .
- After documentation update `5addad03`: Apollo CI https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44866741995 and staging CI https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44866741981 both PASS.
- Merged vNext baseline `cd6713f5c3ac8824d33ecd8cf4a8e763b2112cd3`: Apollo CI https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44874655279 **PASS**; staging CI https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44874655391 **PASS**.
- Cross-workspace signed-in nonmember isolation regression `5e3d3b0149e63fd12e385bfb7ba90034e40b25ed`: Apollo CI https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44875167571 **PASS**; staging CI https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44875167585 **PASS**.

**Current human signatures:** independent reviewer — missing; UAT roles — missing; data owner — missing; accessibility reviewer — missing; release owner — missing.
