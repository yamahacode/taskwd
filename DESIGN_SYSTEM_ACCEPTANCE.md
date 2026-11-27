# TaskAFDY v5.2 — Design System Acceptance

## Automated verification
1. Run `python -m unittest discover -s tests -p 'test_v52_local_design_system.py' -v`.
2. Run `python -m unittest discover -s tests -p 'test_*.py'` for the existing regression suite.
3. Check JavaScript syntax (`node --check static/*.js` individually).
4. Start the Python server and request `/`, `/tokens.css`, `/styles.css` and `/components.css`.
5. Confirm `/api/` data is not intercepted by the service-worker cache.

## Installed browser / visual checks
Test Chrome, Edge, Firefox, Safari where available, on desktop and at 390px / 768px /
1280px widths. Confirm light/dark themes, interactive keyboard focus, data tables,
dialog scrolling, form validation, dragging and moving fields, workflow stages,
Data Setup field configuration, success/error toasts, reduced-motion mode and
forced-colors mode. Ensure local startup with Wi-Fi off and the Python server running.

## Pass criteria
- No regression in creating/updating business records or workflows.
- Shared tokens are authoritative across light and dark themes.
- All new files load from the local TaskAFDY server; no network fonts or UI CDN.
- Existing screen flows remain functional with keyboard and touch.
- At least 4.5:1 text contrast for the main focus and primary-action colours.
- Apollo licence/dependency gate remains open until source can be inspected.

## Limits
Source/syntax checks are not proof of end-to-end installed-device accessibility.
The Apollo repository and exact licence have not been verified. No third-party UI code is used.
