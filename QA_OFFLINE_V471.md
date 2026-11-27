# TaskAFDY Studio v4.7.1 — Offline Readiness QA

Date: 17 November 2026

## Results
- Full automated Python unittest regression: **203 tests passed, 0 failures**.
- New offline-focused tests: **3 passed** (local asset/dependency scan,
  offline-server help screen, and task persistence across server restart).
- Python source compilation: **13 files passed**.
- JavaScript syntax (`node --check`): **5 files passed**.
- Local HTTP backend health check: **passed** without external credentials.
- Browser UI: headless Chromium rendered the new 'Start TaskAFDY' server-unavailable
  screen in a document-level harness. This does **not** establish that full browser
  navigation, all drag-and-drop controls, or every feature were tested.
- Real Chromium navigation to `http://127.0.0.1:<port>/` was blocked by this
  environment (`ERR_BLOCKED_BY_ADMINISTRATOR`); a complete real-origin browser
  test remains outstanding.
- External SharePoint, Microsoft Graph, SMTP, remote webhooks and API sources:
  no live credential/end-to-end verification performed.

## What changed from 4.7
- API connectivity errors now show a local-server-unavailable screen rather than
  an ordinary sign-in page.
- The recovery screen explains that internet is not required but the local
  Python server must be running, and offers Retry.
- Removed a misleading browser `online` event notification that implied the
  local server was connected.
- Bumped service worker cache revision to ensure updated shell assets are used.
- Added explicit offline regression tests and operation guide.

## Offline operating envelope
TaskAFDY operates on localhost using Python + SQLite with bundled front-end
assets. Work Items, forms, internal workflows, Data Setup, clients, invoices
and other local features can run without **internet access**, while the local
server is available.

If the local server is stopped or the computer hosting it is inaccessible,
a cached PWA shell can open but business records cannot load or be submitted.
Remote integrations need their external systems to be reachable. Offline
delivery failures are preserved/retried under existing queue policies;
manual review of terminal failures is still required.

## Pre-production / target-device checks still needed
- Full real-browser workflows including drag-and-drop, file uploads, form
  submissions and workflow approvals on the user's actual computer.
- Windows/macOS/Linux launcher verification and file permission checks.
- Real external integration credentials and endpoints, if used.
- Restoring an actual copy of the user's production database.
- Independent security and data recovery assessment.

This is a staged offline-readiness improvement, not a blanket production
certification or a claim of browser-only data entry without a local server.
