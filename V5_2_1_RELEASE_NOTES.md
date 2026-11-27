# TaskAFDY Studio v5.2.1 — Compact icon-first UI

## Included
- Imported 34 generic UiPath Apollo UI SVG icons under the MIT licence, locally bundled.
- Substituted reusable icons for navigation and common commands with accessible text preserved.
- Shortened nonessential navigation headings and admin-card descriptions.\n- Help page opens as a compact quick-start with accessible expandable sections; full instructions remain available.
- Added `compact-apollo.css`: denser desktop layout, focus states, and preserved mobile touch targets.
- Added static-route allowlisting and service-worker caching for the icons.
- Added source/licence review and compact UI guidance.

## Not changed
- Python backend, database schema, task logic, workflows, forms, and Microsoft 365 integration.
- Original theme colours and overall brand identity.
- Existing controls' action IDs and event handlers.

## Acceptance
- Automated tests: 329 passed in groups, 0 failures.
- Controlled Chromium browser bridge: passed, including icon-mask render and updated Help page. Installed-device browser acceptance: still pending.
- No new historical database migration required.
- This is a staging UI refresh, not production certification.
