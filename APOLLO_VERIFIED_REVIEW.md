# UiPath Apollo UI → TaskAFDY: verified local adaptation

Source: user-provided `apollo-ui.zip`, inspected locally. No online verification was performed.

## Verified repository facts
- Repository: Apollo v.4 Design System. The root `LICENSE` and relevant package manifests declare **MIT**, copyright 2025 UiPath. The root licence text is included in `third_party/apollo-ui-MIT-LICENSE.txt`.
- `@uipath/apollo-core` provides design tokens/fonts, `@uipath/apollo-ui-icons` provides **1300+ SVG icons**, and `@uipath/apollo-react` depends on **React >=18.3.0**, Material UI for its legacy components, and unique canvas features.
- The Apollo React README says its Material UI section is in **maintenance mode** and recommends `@uipath/apollo-wind` (React + Tailwind/shadcn) for new general UI development.
- Monorepo development requires Node >=22.12.0 and pnpm >=11. TaskAFDY's runtime does not require those tools.
- Apollo includes a `third-party/` icon directory with product/brand symbols. **None of those icons was copied.**

## What we actually reused
Only a curated selection of 34 generic SVG icons from `packages/apollo-ui-icons/src/svg/` (navigation, actions, objects, social, indicators). The SVGs are stored as local files in `static/apollo-icons/`. CSS applies them as masks so both TaskAFDY themes control icon colour. No fonts, MUI, React, Tailwind, shadcn, Node runtime, or remote assets were imported.

## Why this fits TaskAFDY
- TaskAFDY v5.2 is HTML + vanilla JS + CSS backed by Python/SQLite.
- Adding a React framework would increase build/deployment complexity for a local-first system.
- Generic local icon assets and tighter layout tokens improve scanning with minimal regression risk.
- All important actions keep visible labels; icon-only buttons retain the existing accessible names.
- Icon assets are served by TaskAFDY's existing static allowlist and precached for offline use.

## Limits
This adapts Apollo icons and interaction conventions, not a complete port of Apollo components. A full visual and screen-reader acceptance test on the target installed browser is still required. Third-party icons and font assets were deliberately excluded.
