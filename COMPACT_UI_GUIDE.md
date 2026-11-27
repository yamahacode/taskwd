# TaskAFDY compact UI — design rules

**Goal:** make work faster to scan. Keep labels only where they are needed to understand or perform an action.

- Navigation: icon + short label; active state remains visible; help navigation is simply **Help**.
- Actions: icon + verb for primary and destructive actions. Icon-only buttons require a `title` and `aria-label`.
- Workflows / Forms / Data Setup: consistent 18 px icons, tighter grouped controls, minimal hint text. Advanced instructions can remain in contextual help.
- Density: narrower desktop sidebar, shorter desktop rows, smaller page gutters. Do not reduce input text below 14 px or mobile touch targets below 44 px.
- Styling: preserve TaskAFDY blue and existing dark/light themes; continue use of `tokens.css`.
- Offline: serve assets from `/apollo-icons/*` through Python and precache in `service-worker.js`.
- Third-party notices: retain `third_party/apollo-ui-MIT-LICENSE.txt` in distributed packages.

## Where to extend the design
For new icons: select a generic icon from Apollo's action/object/navigation set, review licence and SVG safety, then (1) add it to `static/apollo-icons`, (2) whitelist the exact path in `server.py`, (3) precache in `service-worker.js`, and (4) register it in `compact-apollo.css` and `APOLLO_LOCAL_ICONS`.

Avoid importing the full Apollo framework for isolated buttons or tables.
