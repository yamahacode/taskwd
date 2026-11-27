# TaskAFDY v5.2 — Local Design System QA

## Automated regression
Seven bounded unittest groups ran with the tests directory explicitly on
`PYTHONPATH` (required by older tests that import test helpers directly).

| Group | Tests | Result |
|---|---:|---|
| 1 | 24 | PASS |
| 2 | 51 | PASS |
| 3 | 54 | PASS |
| 4 | 54 | PASS |
| 5 | 38 | PASS |
| 6 | 53 | PASS |
| 7 | 51 | PASS |
| **Total** | **325** | **PASS** |

The six new design-system tests cover stylesheet order, single canonical light/dark
theme definitions, reduced-motion/high-contrast/validation styles, PWA offline cache
assets, colour contrast and third-party source-verification documentation.

## Chromium UI verification
`python tests/browser_smoke_v52.py` — PASS in a controlled Chromium HTTP bridge.

Covered: authentication, bundled CSS light/dark theme properties, Help-page design-system
section, Work Board navigation, Form Builder drag-to-add, form submission correction,
Microsoft 365 synchronization setup and client-side JavaScript errors.

A staging screenshot with generated test-only data is saved as
`previews/design_system_v52_dashboard.png`. This browser bridge does NOT replace
normal installed-browser acceptance on the user's actual computer.

## Other automated checks
- `node --check`: all five local JavaScript files — PASS.
- Python compilation: server, workflow engine, browser smoke — PASS.
- Tinycss2 stylesheet parse: tokens.css, styles.css and components.css — no parse errors.
- Live local server: `/`, `/tokens.css`, `/styles.css`,
  `/components.css`, and `/service-worker.js` return HTTP 200, correct types — PASS.
- Test runs use temporary SQLite databases. No original business database was supplied
  or modified.

## Release limitations
- Apollo repository source, components, licensing and dependencies: NOT VERIFIED.
- Installed-device, independent accessibility/visual QA: OUTSTANDING.
- Historical business database acceptance: OUTSTANDING.
- Live Microsoft 365 integration and independent security assessment: OUTSTANDING.
- This release adds no database migration or new business logic.
