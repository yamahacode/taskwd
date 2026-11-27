> Historical design/review notes. For current v4.0 status see [RELEASE_QA_v4.md](RELEASE_QA_v4.md).

# TaskAFDY — End-to-End QA and UX Evaluation
**Date:** 14 November 2026  
**Build reviewed:** v3.9 Form Connections (local Python/SQLite); two targeted fixes supplied in v3.9.1.  
**Target experience:** proposed v4.0 Unified Automation Workspace (**not yet implemented**).

## Executive verdict
- **Backend regression tests:** 30 of 30 pass in the original and corrected source.
- **As-shipped administrator journey:** BLOCKED when opening `Form Builder → Connections` after a saved form. The field capture routine marks a form dirty even if nothing changed.
- **After targeted correction:** One live, authenticated, two-role end-to-end journey PASSED from form design through the workflow engine to Work Item, Task, Calendar and back-links.
- **Second navigation defect corrected:** Task modal remained open when jumping to a source response, blocking the response's links.
- **Readiness:** Core integrated workflow is functional. The proposed unified v4.0 UI is not built and cannot be certified. Admin configuration UX needs improvement before calling it polished or production-ready.

## Test method and limits
- Tested a clean **copy** of the supplied v3.9 source with a fresh temporary SQLite database, two illustrative local users, and a running local HTTP server.
- Ran `python -m unittest discover -s tests -q` in the original and the patch: **30 passing tests** each.
- Used **Chromium/Playwright** at 1280 × 850 and 390 × 844. The browser environment blocks direct navigation to localhost, so browser fetches were transparently forwarded by a Python bridge to the **real local HTTP API**. Browser DOM/events, frontend JavaScript, backend requests, sessions (via separate HTTP cookie jars), and persistence were exercised. This differs from ordinary browser networking; service-worker registration, browser cookie policy, file downloads, and installation on physical devices were **not certified**.
- This is **exploratory single-tester QA**, not a formal penetration test, usability study, or accessibility certification.

## End-to-end scenarios
| Journey / assertion | Observed result |
|---|---|
| Admin creates a local account and opens workspace | PASS |
| Admin builds and publishes a five-field internal form | PASS |
| Admin adds an existing local employee as a workspace member | PASS |
| Admin opens the form's Connections tab on original v3.9 | **FAIL** (false unsaved state) |
| Same navigation after v3.9.1 correction | PASS |
| Admin maps title, description, priority choice, assignee choice, and due date | PASS |
| Dry-run preview shows output without writing records | PASS |
| Admin enables Connections; managed form-submitted workflow appears | PASS |
| Employee refreshes membership, switches workspace, and sees published form | PASS (refresh is manual) |
| Empty required form is blocked client-side | PASS |
| Employee submits an urgent request with assignee and due date | PASS |
| Engine generates Work Item, Task, and optional Calendar event | PASS |
| Generated Task has `urgent` priority, `assigned_to=2`, due `2026-11-18` | PASS |
| Calendar event uses requested date and mapped 11:00–12:00 time | PASS |
| Workflow run is recorded as successful | PASS |
| Employee can review submission and see links to three generated records | PASS |
| Task editor displays source-response link | PASS |
| Task editor → Form Response on original v3.9 | **FAIL** (dialog not closed) |
| Same return navigation and linked Work Item after v3.9.1 correction | PASS |
| Anonymous form access, employee workflow configuration, workspace isolation | PASS (401 / 403 / 404) |
| Malformed date rejected; no extra submission saved | PASS (400) |
| Mobile Connections page at 390px has no horizontal page overflow | PASS |

### Verified data example
A mock employee submitted “Air conditioner stopped cooling” with **Urgent**, assignee **Jamie Worker**, and due **18 Nov 2026**. The database contained one corresponding Work Item, one linked Task with correct priority/assignee/due date, one linked Calendar event, a form response, and a successful workflow run. Submission details exposed all three generated-record links.

## UX findings — prioritized
### P1 — Blocker: form change detection (FIXED IN v3.9.1)
**Evidence:** `fcTab()` calls `fbCapture()`; previously `fbCapture()` set `FB().dirty=true` unconditionally for a selected field. The Connections tab was unreachable without additional workarounds.  
**Fix:** Compare captured values with the previous draft before marking dirty; correctly detect changes even if no field is selected. The live flow and unit suite pass after the fix.

### P1 — Broken modal navigation (FIXED IN v3.9.1)
**Evidence:** Clicking `Open response #1` from the Task modal changed views but left the modal overlay on screen, intercepting clicks on generated records.  
**Fix:** Close the modal before transitioning to a source response or another linked record. Retested Task → Response → Work Item on mobile.

### P1 — Automation is configured in two different places (NOT FIXED)
The Form Connections editor builds a **managed workflow** internally. The generic Workflow Builder still lists it, but renders the internal `apply_form_connection` action as a generic/unclear block, rather than showing what the rule actually creates. The administrator cannot understand the full active automation from one canvas.  
**v4 action:** One editable workflow definition and a single builder. A form's `Connections` tab should show a **read-only summary + Edit workflow** button; do not offer a second independent mapping editor.

### P1 — Conflicting form submission feedback on automation failure (SOURCE REVIEW; NOT REPRODUCED LIVE)
The `fbSend()` frontend shows an error toast when the returned `automation` contains a failure but subsequently also displays `Form submitted successfully`. Both statements can be true for the submission, but their proximity obscures the failed automation.  
**v4 action:** Show a distinct state: **Form received / Automation needs attention**, with a link to the run and clear explanation that generated work may be missing.

### P2 — Form Connections is long and dense on phones (NOT FIXED)
At 390px the Configuration view stacks Work Items, Tasks, Scheduler, Output Preview, sample values, and Activation into a lengthy page. Sample measured mapping controls are **38px high**, below the recommended 44px touch-target goal. There is no persistent publish/test bar.  
**v4 action:** Mobile stepper **Trigger → Map Data → Actions → Test → Activate**, 44px+ interactive target regions, sticky bottom Test/Save actions, tap-to-open properties sheet.

### P2 — Workspace invitation discovery (NOT FIXED)
The employee's new workspace only appeared after choosing **Refresh workspaces** from the sidebar. The affordance is an unlabeled icon, particularly hidden on mobile.  
**v4 action:** Refresh membership automatically when opening the workspace switcher and show an explicit “New workspace available” message.

### P2 — Workflow run visibility / traceability (NOT FIXED)
The Workflow Builder lists active rules and a run history, but it does not display a plain-language step-by-step summary for managed Connections with trace links and per-step status.  
**v4 action:** Show ordered execution records: **Form submitted → Work Item created → Task assigned → Date scheduled**, with each record clickable and failures attributable to one step.

### P3 — Preview and enable states need stronger language (NOT FIXED)
The dry run correctly writes no records. Distinguish **Preview sample**, **Save draft**, **Enable live workflow**, and **Test with a recent submission** more visibly, with a review/confirmation state.

## What is working well
- Internal-only access and admin permissions were enforced in observed HTTP tests.
- Server-side validation catches malformed dates; client-side form required fields are also enforced.
- Data mapping to existing Work Items/Tasks/Calendar avoids creating a parallel work model.
- Dry-run preview and managed workflow run logging are strong foundations.
- ASML-inspired blue and compact corner radii remain consistent, and checked mobile screens did not overflow horizontally.
- Employee form submission is markedly simpler than administrator configuration.

## Heuristic UX scorecard (subjective, not user-study metrics)
| Dimension | Assessment |
|---|---|
| Employee form submission | **8/10** — straightforward fields and status history |
| Data mapping and execution reliability | **8/10** for tested scenario; more failure/retry testing needed |
| Admin setup discoverability | **5/10** — split editors, first-run complexity |
| Workflow visual clarity | **4/10** — managed rule cannot be understood from canvas |
| Mobile administrator workflow | **5/10** — long mappings, small targets |
| Overall current UX | **6/10** — good foundation, significant admin friction |

## Recommended v4.0 single-source-of-truth design
**Admin → Automation** with tabs **Forms | Workflows | Runs**.

1. **Forms:** Define fields and publish internally; a Form Connections view displays *linked workflow status and field usage* and provides **Open in Workflow Builder**.
2. **Workflows:** One visual editor with **Trigger → Conditions/Map answers → Actions → Review & Activate**; node clicks open a configuration panel; actions are real existing TaskAFDY operations.
3. **Runs:** Plain-language timeline, input snapshot, per-step outcomes, generated Work Item/Task/Event links, failure reasons, and safe retry controls.
4. **Mobile:** Compact list/stepper of nodes with a properties bottom sheet, not a three-column desktop canvas squeezed into a phone.

**Non-negotiable acceptance gates:** No conflicting editors; preserve existing workflow migrations; idempotent submission/retry handling; role-bound actions; reliable failure display; no action executed by a dry run; 44px+ touch regions; keyboard-accessible reordering; confirm on unsaved changes; verified signed-in browser run and on-device PWA check.

## Release contents
The attached **v3.9.1 QA hotfix** includes only two small JavaScript corrections: accurate Form Builder dirty tracking and dialog closure on linked navigation, plus an updated PWA cache key. It **does not** implement the v4.0 unified Automation UI. Back up the previous local `data` folder and stop the server before upgrading.
