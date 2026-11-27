**Current status (v5.2.2):** Apollo UI was subsequently verified from the
user-provided source ZIP in v5.2.1 and 34 MIT-licensed generic SVG icons are
now bundled locally. See [APOLLO_VERIFIED_REVIEW.md](APOLLO_VERIFIED_REVIEW.md)
and [COMPACT_UI_GUIDE.md](COMPACT_UI_GUIDE.md). The original v5.2 design
decisions below are retained as historical context.

---

# TaskAFDY v5.2 — Local design system

## Scope and Apollo UI verification
This is an independent local design-system implementation built on TaskAFDY's existing
vanilla JavaScript / HTML / CSS frontend. The linked UiPath Apollo UI repository was
**not verified** in this environment: the repository contents, components, dependency
versions, exact licence and asset notices were not available for direct inspection.
**No Apollo code, icons, fonts, or other assets have been copied.** Do not install or
redistribute Apollo components until the upstream source and its licence are reviewed.
This release is not represented as Apollo-compatible.

## File organization and cascade
- `static/tokens.css`: canonical light and dark design variables (including the original
  TaskAFDY brand palette and 2–4 px compact corner system). Shared spacing, focus,
  motion and feedback tokens were introduced here.
- `static/styles.css`: existing views, layouts and responsive behavior. Duplicate global
  root theme definitions were consolidated into `tokens.css`.
- `static/components.css`: common interactive controls, validation/focus/disabled states,
  tables, dialogs, toasts, Workflow Builder, Form Builder and Data Setup finishing styles.
- `static/index.html`: loads tokens, legacy layout, then the component layer in that order.
- `static/service-worker.js`: precaches the styles for offline local-server operation.
- `server.py`: serves the new CSS files from an explicit public static-file allowlist.

## Usage conventions
| Purpose | Style | Guidance |
|---|---|---|
| Primary action | `.btn.primary` | One primary action per dialog or short section |
| Secondary action | `.btn` | Distinguish from dangerous or destructive operations |
| Error field | `[aria-invalid="true"]` | Pair with a useful error message and `aria-describedby` |
| Loading action | `.btn[aria-busy="true"]` | Announce progress; disable repeat submission in business logic |
| Navigation | `.nav-link` | Mark active destinations and maintain keyboard focus |
| Data surfaces | `.card`, existing tables | Preserve overflow access on narrow screens |
| Dialog | `.modal` | Keep dialog controls and descriptive labels accessible |
| Workflow Builder | `.wf-step-panel`, `.wf-editor-shell` | Keep visually distinct stages and focus cues |
| Form Builder | `.fb-field-shell`, `.fb-type-button` | Allow field move controls for keyboard/touch fallback |
| Data Setup | `.settings-card`, `.setting-row` | Keep labels, field types, validation and permissions visible |

## Accessibility
The component layer provides a high-contrast keyboard focus ring, supports `prefers-reduced-motion`
and `forced-colors`, and improves control sizes on phones. This is **not** a WCAG certification.
Use meaningful labels, error associations and keyboard alternatives in newly developed screens.
Screen reader, full installed-browser and contrast audits remain acceptance requirements.

## Offline and compatibility
All CSS assets are stored in `static/` and served locally. No CDN, web font dependency,
framework runtime or backend/database change is introduced. This release uses the existing
Python/SQLite architecture; a local server must still be running for business operations.

## Upstream Apollo adoption gate
When the Apollo UI repository is supplied: inspect `LICENSE` / notices / package manifests,
list actual components and framework/runtime requirements, compare component behaviors and
accessibility, then approve or reject each proposed reuse item. Log exact attribution
requirements before importing any upstream source.
