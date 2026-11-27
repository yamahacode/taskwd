# M5 accessibility contrast decision — Apollo Future Light

Status: **approved Accessible Apollo Light token-alias implementation on the audit branch, subject to exact-head CI and human accessibility acceptance.**
Evidence: `frontend/wind/src/contrastTokens.test.mjs` (reads the official Apollo Core token CSS) and the
measurements below, taken in Chromium against the built Apollo UI on 21 November 2026.

## Measured failures (WCAG 2.x AA, 4.5:1 for normal text)

| Element | Foreground / background | Ratio | Where it comes from |
|---|---|---|---|
| Muted/helper text (`.quiet`, descriptions) on raised cards | `#71717b` on `#f4f4f5` | **4.39:1** | `--foreground-muted` = `--color-foreground-de-emp` |
| Same text on the page background / white | `#71717b` on `#fafafa` / `#ffffff` | 4.62 / 4.83 (pass) | same token |
| Primary buttons ("New task", "Create workspace") | `#fafafa` on `#0092b8` | **3.47:1** | Wind `Button` default = `bg-primary`; `--primary` = `--brand` = `--color-primary` |

Dark theme (`future-dark`) measured no text-contrast failures on the audited screens. The failing values are Apollo token
values, not colours written by TaskAFDY code (`app.css` contains no hex values; this is enforced by `designTokens.test.mjs`).

## What the official Apollo configuration offers

| Option | Result | Local colour override? |
|---|---|---|
| A. Use official `--color-primary-darker` (`#005f78` in Future Light) as the primary button background (`--primary: var(--color-primary-darker)`) | button text **6.92:1** (pass) | No hex; one token alias. Changes the accent shade, so **needs design approval** |
| B. Keep Future Light but only place muted text on `--surface` / white, not on the zinc-100 card | muted text 4.62–4.83 (pass) | No colour change; layout/surface decision |
| C. Switch the whole app to Apollo's standard `light` theme (`--color-foreground-de-emp` `#526069`, 5.9:1 on cards) or `light-hc` (`#374652`, 9.7:1) | muted text passes | No overrides, but **changes the approved visual identity** (not authorized) |
| D. Use `--color-foreground-secondary` (`#18181b`) for helper text | passes (16:1) | No hex, but removes the visual hierarchy between primary and helper text |
| E. Request upstream Apollo adjustment of Future Light `--color-foreground-de-emp` (≥ 4.5:1 on zinc-100) | passes everywhere | None locally; schedule depends on Apollo |

Note: the standard `light` and `light-hc` themes in Apollo Core keep the **brand button background fixed at `#0092b8`**
in this build (Wind's `--primary` resolves through `--brand`), so switching theme alone does **not** fix the button contrast;
option A (or an Apollo update) is required for buttons.

## Approved implementation — Accessible Apollo Light

On 21 November 2026 the design direction was approved in conversation after review of a visual concept. The source changes
are limited to Apollo semantic token aliases in `frontend/wind/src/app.css`:

- `body.future-light { --primary: var(--color-primary-darker); }` for primary button backgrounds (reported ratio approximately 6.92:1 for normal button text).
- On raised TaskAFDY card surfaces only, `--foreground-muted: var(--color-foreground-secondary)` to keep helper text readable against zinc-100 cards.
- No hexadecimal colour values, competing component system, or changes to Apollo Future Dark.

This chooses a stronger official text token on cards rather than changing card backgrounds globally. Layout and typography
still distinguish metadata from main content, though the darker helper text needs a human visual review. The original
measurements above describe the **previous unmodified theme**, not the corrected implementation.

Regressions: `designTokens.test.mjs` checks the aliases and `browser_apollo_a11y_sweep.py` checks the resolved light-theme
tokens in Chromium. Verify the actual computed foreground/background contrast across button hover, disabled, focus,
raised cards and responsive screens before claiming full WCAG AA compliance. No production release or accessibility
acceptance is implied; human screen-reader, zoom and forced-colours assessment remains pending.

## M5 formal acceptance addendum — rendered-state measurement (21 November 2026)

The approved aliases above were re-measured with `tests/browser_apollo_contrast_acceptance.py`, which reads *computed*
foreground and the composited ancestor background in Chromium (not token declarations) across every navigation screen,
every Administration tab and the New task dialog, in Future Light and Future Dark. On merge commit `7e32dd7` it found
failures the earlier sweep could not see (it only measured headings and paragraphs):

| Finding (Future Light unless stated) | Measured before | Root cause | Correction (official tokens only) | Measured after |
|---|---|---|---|---|
| Active navigation item and avatar text | 2.85:1 (dark: 4.42:1) | `--foreground-accent` = `--color-primary` on the selected surface | light: `--foreground-accent: var(--color-primary-darker)`; dark: `var(--color-foreground-link)` | 5.69:1 light, 5.77:1 dark |
| Logo mark | 3.47:1 | `.wind-logo` used `--brand` (unaltered accent) | `background: var(--primary)` (already `--color-primary-darker`) | 6.92:1 |
| Sidebar section labels, role text, "Sign out", "View all", search placeholder | 4.39:1 | the approved muted alias covered cards only, and Wind resolves `--muted-foreground` once on `<body>` | alias extended to the sidebar and top bar and `--muted-foreground` re-declared with it | 4.62:1 or higher |
| Native placeholders (New task textarea) | 3.66:1 | browser default placeholder colour | `::placeholder` set to `--color-foreground-hover` (light) / `--color-foreground-de-emp` (dark) | 7.02:1 light, 5.68:1 dark |
| Text-field and select boundaries (WCAG 1.4.11) | 1.1:1 light, 1.19:1 dark | Apollo's Future input variant is a borderless fill; several app rules wrote `border:1px solid var(--border)` where `--border` is already `1px solid #…`, an invalid declaration that silently dropped the border | `--input` mapped to `--color-foreground-de-emp`; boundary restored on Wind inputs; invalid declarations replaced | 4.39:1 light, 6.75:1 dark |
| Task titles / user name clipped under WCAG 1.4.12 text spacing | content lost | `text-overflow: ellipsis` | wrap with `overflow-wrap: anywhere` | no new clipping |
| No navigation landmark | n/a | primary navigation was a labelled `<aside>` | `<nav aria-label="Main navigation">` inside the sidebar | one `main`, one `nav`, one `h1` per screen |

Regression tests: `designTokens.test.mjs` (token wiring, invalid `solid var(--border)`, placeholders, ellipsis),
`landmarks.test.mjs`, and the browser measurement above. Before-fix evidence:
`docs/evidence/m5-formal-acceptance/contrast_baseline_BEFORE_fix_at_7e32dd7.json`.

**Design owner confirmation still required:** (1) the visible borders on form fields depart from Apollo's borderless Future
input style, (2) the muted-text alias flattens secondary text towards primary text on raised surfaces, and (3) placeholder
tokens. These meet WCAG 2.2 AA numerically but are visual decisions. Automated contrast does not establish full WCAG
compliance; screen-reader, real-browser zoom, Windows High Contrast and visual-hierarchy assessment remain human tasks.
