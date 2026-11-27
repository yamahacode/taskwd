# TaskAFDY Studio v5.4 M3 — Extended Local Playwright Acceptance

**Date:** 2026-11-20  
**Source:** `TaskAFDY-Studio-v5.4-M3-Integrated-Process-Studio-Staging.zip`  
**Artifact:** Isolated QA candidate; the source staging ZIP and any operational database remain unchanged.  
**Method:** Chromium Playwright DOM/browser interactions using actual bundled application HTML/CSS/JS bridged to a local Python HTTP server and a disposable SQLite database. This does not represent native localhost navigation, Windows-installed browser acceptance, or live Microsoft 365 acceptance.

## Result summary

| Area | Verified outcome |
|---|---|
| M3 admin Process Studio | Add/remove step, attach published form, map field, save draft, publish, start instance, inspect history: PASS |
| Form Builder | Add stage/field, publish, mobile multi-stage submission, preserve answers, remove stage, restore previous version: PASS |
| Three independent browser sessions | Employee submits required form → independent manager approves → employee executes and verifies: PASS |
| Process persistence | Four linked tasks complete, one form submission, 14 audit events recorded: PASS |
| Approval separation | Requester cannot approve own request in the tested flow: PASS |
| Responsive Process screen | 320, 390, 768, 1280 pixels; no document-level horizontal overflow: PASS |
| Legacy responsive sweep | 54 view/viewport combinations rendered, zero JavaScript page errors; one intentional horizontal-scrolling Form Builder palette observation |
| Mobile modal & navigation | Sidebar/More menu, 320px dialog geometry: PASS |
| Focused Python regression | 127 test executions, 0 failures (M1–M3, v5.4, forms, workflows, form connections): PASS |
| JavaScript syntax | `app.js`, `process_ui.js`, `process_builder_ui.js`: PASS |
| Synthetic M2 → M3 upgrade | 59 → 60 application tables, record counts preserved, SQLite integrity and foreign keys PASS; backup/restore PASS |

## UI finding and repair

**QA-UI-01 — Mobile notification stack obscures content.** Prior M3 code allowed all success messages to remain onscreen for 4.5 seconds. Reproduced in Chromium at 320 × 740: six visible notifications occupied **317.5 pixels** (approximately 43% of screen height). The separate QA candidate caps simultaneously visible notifications at two and uses compact mobile padding. Retested at 320 × 740: **77.6 pixels**; newest notification retained, no document overflow, and the form/process UI scenarios passed. 

Changed production source files (QA copy only):
- `static/app.js` — bound notification stack to latest two messages.
- `static/styles.css` — compact mobile notification padding and typography.

Added repeatable browser tests:
- `tests/browser_m3_notification_qa.py`
- `tests/browser_m3_three_roles.py`

## Open acceptance requirements

- Native Windows / Edge / Chrome installation and direct browser navigation.
- Service-worker/PWA real navigation and offline/reconnect interactions on target machine.
- Migration and restore using a protected copy of the **actual** operational database (not the synthetic fixture).
- Authorized live Microsoft 365/SharePoint/Excel OAuth and sync validation.
- Independent accessibility and high-volume concurrency evaluation; broader full-suite run on this exact QA patch is still required before release promotion.

**Decision:** Extended *simulated* UI acceptance passes. This QA package is not a production release and is not a new authoritative version. Keep original M3 unchanged until formal promotion.
