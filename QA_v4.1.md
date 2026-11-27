# TaskAFDY v4.1 — Release QA Checklist

## Build identity
- Source tree: TaskAFDY-v4.1-Focused-UX-LOCAL
- Foundation: TaskAFDY v4.0 local Python + SQLite app
- Design: ASML-inspired blue, 2–4px corners, modern sans-serif and compact icon system
- PWA asset cache: taskafdy-studio-focused-ux-v4.1

## Functional and visual verification
- Automated regressions: **52/52 passing** after packaging (see the test command below).
- Scripts: `node --check static/app.js`, `node --check static/workflow_ui.js`, `node --check static/forms_ui.js`, `node --check static/connections_ui.js`.
- Browser preview: 16 main mobile routes at 390px and selected desktop routes at 1365px, with controlled local-API forwarding; no page-level horizontal overflow or uncaught JS exceptions in the checked screens.
- Contextual mobile create: Work Item, Task, and invoice prerequisite (Add Client) tested.
- A subset of icon actions checked for accessible labels; **this is not an exhaustive accessibility audit**.
- Existing backup, forms, workflows, invoicing, team, authentication and local storage backed by the same v4.0 server code.

## Repeat checks after extraction
```sh
python -m unittest discover -s tests -q
node --check static/app.js
node --check static/workflow_ui.js
node --check static/forms_ui.js
node --check static/connections_ui.js
```

## Release limitations
The Chromium screenshots were generated in a **controlled browser harness** with an API bridge because direct localhost access was blocked. This does not verify ordinary LAN networking, local HTTPS, push permissions, actual device installation or live SMTP delivery. Production security and full accessibility conformance remain unverified. Run a controlled pilot before rollout.
