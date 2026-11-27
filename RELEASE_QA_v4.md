# TaskAFDY v4.0 — Integrated Release QA & UX Report

**Review date:** 15 November 2026  
**Base release:** v3.9.2 QA-Verified Local  
**Candidate:** v4.0 Unified Automation — local Python/SQLite PWA  
**Overall assessment:** **Conditional pass for local pilot use. Not production-certified.**

## What changed against the six requested gaps

| Issue | Implemented in code | Evidence / limitations |
|---|---|---|
| Unified Automation Workspace | **Yes** | Form Connections is now a read-only summary with a route to the same Workflow Builder. The builder opens the saved managed form workflow, edits Work Item, Task, assignment, due-date and Calendar mappings, previews safely and saves the existing rule. No second workflow executor. |
| My Tasks / My Day personalization | **Yes** | Default is Assigned to me, with All workspace and Unassigned alternatives. Backend supports `tasks?scope=mine`; My Day focuses on the current user's tasks. Calendar events remain workspace-wide and are labeled as such. |
| Team role changes / removal | **Yes** | Workspace owners/admins may change permitted roles or remove other members. Last owner and self-removal protections, cross-workspace denial, task unassignment on removal, and form-workflow assignment reference safeguards were tested. |
| Mobile touch / accessibility | **Partially verified** | Primary responsive controls have 44px target minimum, keyboard focus and reduced-motion styles. 16 main pages rendered at 360, 390, 430, 768, 1024 and 1440px; no page-level overflow or JS errors in controlled browser harness. **Real TalkBack/VoiceOver and physical devices remain untested.** |
| SMTP invoice sending | **Functionally verified on local SMTP server** | Real loopback SMTP test accepted invoice email with PDF MIME attachment; invalid/failed SMTP did not mark invoice sent. SSL/STARTTLS now use verified Python system CA context. **Real SMTP provider credentials, inbox delivery and bounce handling remain untested.** |
| Security / backup / PWA readiness | **Key foundations improved; external gates remain** | Host allowlist, CSRF/session handling, response security headers, login throttling, SQLite backup/verification/restore, offline recovery of damaged database, local bind defaults, PWA manifest and SW asset tests. **External penetration testing, physical PWA installs, Docker container build, production deployments and Google Play submission not completed.** |

## Functional tests

- **44 automated unit/integration tests** (full Python `unittest` suite, including v3.9.2 regressions) — **PASS**.
- Source syntax: Python backend & tooling compile, and all five JavaScript assets pass `node --check`.
- Controlled browser/UI: all 16 navigable pages at six viewport widths (96 page-width checks); no uncaught JS errors or page overflow in this harness.
- Representative authenticated form E2E via local API bridge:
  1. Admin creates and publishes an internal form.
  2. Admin opens **Form → Connections → Workflow Builder**.
  3. Admin maps `Urgent` to task priority `urgent`, selects assignee and due date.
  4. Admin previews and saves the enabled automation.
  5. Employee submits the form.
  6. Work Item, Task (correct priority/assignee/date), and optional Calendar event are created.
  7. Submission-to-generated-record links persist.
- Team selector interaction: owner changed a member role, then restored it.
- Task filters: Assigned to me showed only the signed-in user's assignments; All workspace included others.
- Backup: one-click backup entry point created one self-contained SQLite file; integrity verification and offline recovery were exercised.
- SMTP: local test server accepted an invoice message with attached PDF; network failure did not write a sent timestamp.

## Known gaps / release acceptance gates

1. **Real devices:** The browser environment forbids direct navigation to localhost.
   UI tests therefore used an isolated Chromium page with real local API
   calls through a controlled test bridge. This does **not** prove full normal
   browser networking, iOS/Android PWA installation, Touch/VoiceOver, or
   offline service-worker operation on physical hardware.
2. **External email:** No real SMTP account or internet delivery was available.
   A local SMTP relay test verifies the code path, but inbox acceptance,
   provider-specific auth, and delivery failures must be tested with a
   provider the deployment owner controls.
3. **Docker:** Backend startup from the Dockerfile’s manifest has been
   simulated. An actual Docker image build and container run remain untested
   because Docker is not available here.
4. **Security:** This is not a penetration test, independent code-security
   certification, GDPR compliance determination, or public-internet production audit.
   Do not expose the bare Python server directly to the internet.
5. **Google Play:** A PWA/source tree is not an Android App Bundle, so native
   packaging, developer declarations and Google Play review still apply.
6. **Workflow boundaries:** General and form-managed automations use supported
   triggers, conditions and ordered actions. Arbitrary script execution,
   complex branching BPMN, external connectors, and approval chains are
   outside the implemented engine scope.
7. **Offline writes:** The service worker caches the public shell only. Task,
   invoice, and form writes still require reaching the local server.

## Acceptance recommendations

Before a team rollout: install on two actual Android devices and one iPhone,
exercise keyboard/VoiceOver/TalkBack and landscape layouts; send a real SMTP
test invoice and inspect recipient inbox; restore a live snapshot to a second
computer; test reverse-proxy TLS/security configuration; run an independent
security review; verify role changes with real team members.

**Verdict:** The six workstreams have been addressed in the code to the
extent verifiable in this environment. Physical-device, external-service,
and production compliance tests cannot be certified here. **Conditional
pass for controlled local pilot**, not blanket production certification.
