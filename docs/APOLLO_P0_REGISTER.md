# TaskAFDY Apollo P0 implementation and acceptance register — 21 November 2026

Working branch: `feat/apollo-p0-closure`. Draft PR #4 targets `feat/apollo-frontend-vnext`, not `main`.
Use the official repository M1–M5 roadmap. The backend, SQLite schema and legacy static UI remain unchanged.

## Agreed frontend scope

UI-07 Clients and UI-08 Invoices are **retired from the Apollo replacement**; retain original IDs and historical Python/SQLite records for compatibility. The mandatory Apollo parity scope is **23 screens**. No billing metrics appear in the new Insights UI.

## P0 implementation inventory

| ID | Milestone | Current branch implementation | Implementation status | Closure evidence still required |
|---|---|---|---|---|
| P0-01 Insights | M2 | `Insights.tsx` with workspace-scoped operational task metrics, status distribution and Work Item count; `insightActivityModel.test.mjs` | Automated VERIFIED | Manual reporting/accessibility UAT |
| P0-02 Activity | M2 | `ActivityView.tsx` with authorized workspace event list and actor/action/target search; pure tests | Automated VERIFIED | Manual multi-role UAT |
| P0-03 Data Setup | M3 | `DataSetup.tsx` collection create/edit/archive, typed records, page builder, page access, owner governance settings, JSON export; `dataSetupModel.test.mjs` | Automated VERIFIED (core workflows) | Import/export equivalence, historical schema edge cases and manual role/accessibility UAT |
| P0-04 Administration | M4 | Existing Workflow/Process/Team studios retained; `AdminIntegrations.tsx`, `IntegrationControls.tsx`, `Microsoft365Controls.tsx` add workspace readiness/audit, incoming/outgoing hooks, mapped import sources, SharePoint/Excel one-way mappings and two-way mirrors, opt-in sync actions | Automated VERIFIED (synthetic configuration) | Microsoft Graph live-tenant delivery, multi-role UAT and external error-path checks |

New end-to-end script: `tests/browser_apollo_p0.py` runs real Vite + Python + isolated SQLite + Chromium and is wired into `.github/workflows/apollo-frontend.yml`. It exercises M2 screens, M3 record/page authoring and M4 safe configuration, with viewport checks. It must **pass at the exact final commit** before declaring P0 code verification complete.

One early CI run (44847756554) failed solely on an ambiguous Playwright governance-heading selector; the test selector was corrected in a later commit. Earlier branch successes are not equivalent to latest-commit acceptance.

## Scope and safety boundaries

- No duplicate implementation of `WorkflowAdvanced.tsx`, `ProcessStudio.tsx`, `TeamStudio.tsx`, Form Builder or existing Python engines.
- New code uses only existing authenticated Python HTTP APIs and Apollo Core/Wind React components.
- Microsoft Graph/SharePoint/Excel interactions and webhook delivery require configured external services, independent manual testing and explicit authorization. Tests create synthetic mappings without contacting a remote provider.
- `test/m3-browser-acceptance` contains legacy browser scenarios to reuse selectively; do not merge its legacy UI files into Apollo.
- Custom Pages operator-facing rendering (UI-16), Settings (UI-12), Help (UI-13) and full 23-screen acceptance belong to remaining parity/M5 work, **not falsely closed by this P0 register**.

## P0 closure decision

**P0 engineering implementation and configured automated verification COMPLETE** at final source/test commit `d4f9a6ab3fa617c42fe367d1eb20552f7d6bf2a0`: Apollo CI run 44851738730 and staging CI run 44851738710 passed. Scoped P0 Chromium browser testing includes task insights, activity, collection/record authoring, custom page management, outgoing hook configuration, synthetic SharePoint mapping persistence, 320/390/768/1280 layout checks. **P0 formal milestone acceptance remains OPEN** for independent code review, manual role/accessibility/legacy parity UAT and real external provider delivery. No production replacement, no merge to `main`, and no claim of live-tenant verification.

Never silently move unfinished M4 or M3 functionality to M5, and never claim tenant integration acceptance from synthetic tests.

## CI verification evidence — 21 November 2026

- Apollo frontend CI: https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44849682008 — **PASS** at `8792488`.
- Backend staging acceptance: https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44849682069 — **PASS** at `8792488`.
- Both checks cover the latest behavior-changing source/test commit. Later code-review remediations were separately tested. Their final source/test commit is `d4f9a6a`; subsequent documentation-only commits do not alter code behavior.

## Final reviewed engineering closeout — 21 November 2026

The P0 review identified **15 findings**, all resolved with fixes and inline GitHub replies. Remediations cover required boolean/decimal collection fields, preserving multi-line select input, clearing stale records when switching collections, restrictive default page permissions, outgoing hook payload field selection, JSON list paths, handling HTTP 200 error statuses in import/M365 sync, and displaying integration history/failures. Targeted browser regressions verify the Data Setup field types, owner/admin-only page permissions, webhook payload fields and JSON path persistence using isolated synthetic SQLite.

- Final verified source/test SHA: `d4f9a6ab3fa617c42fe367d1eb20552f7d6bf2a0`.
- Apollo frontend CI PASS: https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44851738730
- Backend staging acceptance PASS: https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44851738710
- Review threads: 15/15 addressed and resolved; a submitted automated review is not a human approval.
- P0 **engineering closeout = COMPLETE**. P0 **business/release acceptance = OPEN** pending independent approval, manual multi-role/a11y and legacy parity UAT, and live external-integration acceptance. No production cutover and no authorization to merge the Apollo replacement into `main`.
