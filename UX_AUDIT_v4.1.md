# TaskAFDY Studio v4.1 — Focused UX Audit and Visual Simplification

**Review date:** 15 November 2026  
**Compared:** v4.0 Unified Automation → v4.1 Focused UX  
**Goal:** Surface essential work and next actions; reduce visual and textual repetition; use icons only when they are recognizable and accessible.

## Executive conclusion

The app was functional but visually over-explained many interactions: headings were repeated, privacy/local storage reminders appeared on multiple screens, the same creation action could appear in the header and an empty state, and the workflow/form editors mixed essential controls with permanent tutorial text. Those elements diverted attention from work data. v4.1 removes that friction without changing existing workflows, permissions, or storage.

The design deliberately keeps a visible label for ambiguous actions, progress, urgency, payment status, and failures. **Icon-first does not mean icon-only everywhere.** Icon-only controls must expose accessible names and title tooltips, retain visible keyboard focus, and meet mobile touch targets.

## Screen-by-screen review

| Page | Redundant or distracting content | v4.1 response | Remaining caveat |
|---|---|---|---|
| Overview | Multiple repeated summary and creation prompts, oversized emphasis | Compact personal focus summary, three metrics, actionable assigned task list | Verify with a larger organization and long project names |
| My Day | Long introductory and overlapping task explanations | Compact date and assigned-first scope controls | Workspace-wide calendar entries remain clearly marked |
| My Tasks | Dense filter labels and empty-state duplicate creation | Mine / All / Unassigned segmented controls, icon switches for Board and List | Continue usability testing for large task lists |
| Work Items | Summary grid repeated information from the list | Searchable work list with progress/count and concise row actions | Bulk actions not in scope |
| Work Item Board | Repeated work names and tutorial text on cards | Compact lanes, status indicators, reduced card description | Long titles need real data review |
| Calendar | Repeated descriptions and mixed task/event cues | Consistent event/task icons and tighter hierarchy | Dragging events not added |
| Clients | Long row actions and repeated creation prompts | Icon-based edit, single primary CTA | Check with many clients |
| Invoices | Large totals, repeated button text in rows | Compact totals and accessible PDF, email and status action icons | Invoice email requires configured SMTP |
| Team | Persistent, verbose access explanations | Optional "Role guide" disclosure; compact role/removal controls | Role permissions still need real-team user testing |
| Insights | Decorative or inconsistent icon mix | Unified SVG icon language | Chart explanations remain when meaningful |
| Activity | Redundant copy around audit entries | Preserve the log; reduce competing banners via shared header | Rich filtering not part of this pass |
| Settings | Long persistent technical setup instructions | Move backup/deployment help into optional details | Backup documentation retained |
| Admin | Large hero card plus navigation duplication | Compact status metrics and direct tiles for Workflows, Forms, Team, Storage | More dashboard metrics may be needed later |
| Workflow Builder | Permanent tutorials, duplicate template/action affordances | Canvas-first, templates optional, shorter block labels, properties in context | Complex flows on narrow phones can still require scrolling |
| My Forms | Large onboarding guidance even for existing forms | Forms or submissions first; guidance appears when relevant | Long-form completion needs accessibility review |
| Form Builder | Repeated titles, advanced keys shown for everyone | Canvas and fields prioritized; advanced keys behind disclosure; more succinct component labels | Field inspector remains long on phones; step-based mobile edit could improve further |

## Priority and visibility rules

1. **Primary:** current task/form/invoice, status, deadline, one page-specific creation action.
2. **Secondary:** filters, search, lists and contextual actions; visible but compact.
3. **Tertiary:** advanced mapping keys, role guidance, workflow templates, setup/help; available behind disclosure.
4. **Always visible when relevant:** validation errors, failed execution, destructive confirmations, permissions and payment status.
5. **Icon-only where unambiguous:** Search, Edit, Delete, Download PDF, Email, List/Board toggle, Remove field, Open details. Preserve `aria-label`, tooltip and keyboard focus.
6. **Text where meaning is risky or ambiguous:** Work Item vs Task, Save workflow, Publish, Pay/Unpaid, status and priorities, confirmations.

## Key changes with practical benefit

- On mobile the header **+** performs the page-specific create action. Do not show a second page-level Create button beside it. On an empty Overview, keep the onboarding CTA and suppress the header +.
- When there are no invoices on mobile, present a single labeled **Add first client** or **Create invoice** empty-state CTA instead of an ambiguous header +. Starting an invoice without a client opens **Add Client** directly with one short instructional message. This removes a dead-end error.
- Work Item and task list items emphasize their title, priority, date and current state, with details available from the row.
- Admin, Team and advanced form/workflow settings are progressively disclosed rather than permanently dominating the canvas.
- Compact cards and lines retain ASML-inspired blue, modern sans typography and 2–4px rounded corners.

## Testing completed

- 52 automated unit/integration/regression checks: 44 existing v4.0 checks plus eight UX-focused tests.
- `node --check` on the four app scripts.
- Controlled Chromium browser previews connected to the actual Python/SQLite API through a local test harness because direct browser navigation to localhost was blocked. The app was exercised at desktop (1365px) and mobile (390px) widths. All 16 main mobile screens rendered without page-level horizontal overflow or uncaught JavaScript exceptions.
- Mobile header **+** was tested on Work Items, Tasks and Invoices; the zero-clients invoice path opened Add Client.
- Screenshots use seed/example data, not user records.

## Still not verified / not in scope

- Real-world moderated usability testing with employees and admins; the design decisions are heuristic.
- Native accessibility certification (WCAG 2.2 audits, VoiceOver, TalkBack, switch access, 200%-400% zoom).
- Phone PWA install/notification behavior on physical iOS and Android devices.
- External SMTP provider delivery, network outage resilience, cloud deployment and production security.
- Large-data performance, exhaustive keyboard navigation of every modal, and a long-lived 24-hour workflow-scheduler run.
- No new workflow action types, client billing rules or mobile native app were added in this visual-focused release.

**Release verdict:** suitable for a **controlled local UX pilot**, not a production or Google Play certification.
