> Historical design/review notes. For current v4.0 status see [RELEASE_QA_v4.md](RELEASE_QA_v4.md).

# TaskAFDY Studio v3.5 — Polished UI and Workflow Studio

## v3.5 Workflow Builder design
A new Admin dashboard and Workflow Builder use the same offline typography, ASML-inspired blue, and 2–4px shape language as the Work Management pages. The builder presents **01 Trigger / 02 Conditions / 03 Actions** as a connected vertical flow rather than exposing JSON or code. The rule library offers starter templates and current enablement states; a dry-run preview and history make outcomes inspectable. On mobile, the library becomes a compact horizontal list, the editor becomes a single-column flow, templates remain accessible, and touch targets remain readable.

## v3.4 refinement
The goal is a quieter, more usable Work Management interface: a single clear page action, less decorative blue, calmer white surfaces, readable data, and fewer elements competing for attention. On phones, the global **Create** action is now in the header rather than covering content, and the status-board tabs remain touch-friendly. The Overview progress card is lighter and shorter, leaving more room for tasks above the fold. No new font CDN or remote service is used.

## Design direction

The user requested an **ASML-inspired blue**, reduced **2–4px corners**, and a **modern mobile app view**. TaskAFDY now uses a crisp, density-aware enterprise look instead of oversized rounded cards. Colors are inspiration only; this is not affiliated with ASML and does not use its logo. Work Management and offline operation remain unchanged.

## Token rules

| Element | CSS radius | Examples |
|---|---:|---|
| Micro and controls | **2px** | badges, buttons, text fields, status chips, app tabs |
| Surfaces and overlays | **4px** | cards, lists, Work Item board columns, modal sheets |
| Circular (intentional) | **50%** | avatars, activity dots, progress rings |

Tokens: `--radius-micro`, `--radius-control`, `--radius-surface`, `--radius-overlay` in `static/styles.css`. Negative CSS border radii are invalid, so the requested `-2,4` has been implemented as a practical **2px to 4px range**.

## Typography and colors

Local-first font stack: Inter if installed, Segoe UI Variable, SF Pro, Roboto, Noto Sans, and system UI; no external font requests. Clear hierarchy across page headings, navigation, form labels and numeric KPI values. Primary blue `#009FE3` with accessible darker button treatments, light blue tints, cool neutral backgrounds, green completion cues and amber/red attention cues. Light and dark modes supported.

## Phone layout

1. **Top app bar:** compact 60px brand row, quick search, workspace avatar.
2. **Bottom navigation:** Home, Work, Tasks, Board, More; touch targets at least 44px for primary actions and safe-area padding for phones with gesture indicators.
3. **Quick Create:** a raised blue Create control above tabs. Opens an accessible bottom sheet for Work Item, Task, Calendar event and Invoice.
4. **Overview:** condensed actionable daily-focus panel, 2×2 KPI cards, priority queue and upcoming schedule, all aligned to the mobile viewport.
5. **Work Items:** one-row summary strip, searchable Work Item ledger, large tap targets.
6. **Board:** on phones, status tabs switch a *single full-width lane*. On desktop, the four status columns remain visible with drag-and-drop.
7. **Tasks / Invoices:** wide table data becomes stacked mobile rows, not a forced sideways-scrolling table.
8. **Forms:** touch-oriented bottom dialogs, 16px mobile inputs to reduce auto-zoom, aligned action buttons.
9. **Small screens:** layouts checked at 360, 390, 430, and 768px; navigation remains visible, main document has no horizontal overflow.

## Previews

The `previews/` folder contains current browser-rendered screenshots (illustrative sample workspace data): `mobile-overview.png`, `mobile-work-items.png`, `mobile-board.png`, `mobile-tasks.png`, `mobile-invoices.png`, `mobile-quick-create.png`, `mobile-create-work-item.png`, `mobile-dark.png`, and `desktop-overview.png`.

## What this release is

A **locally hosted responsive web application / PWA**, not a native Android or iPhone app. The server remains Python + SQLite on your computer. To use the UI on a different phone, expose the local server only over a trusted LAN. A trusted HTTPS origin is typically required to install the PWA from a second device. Google Play/App Store packaging and review remain separate work.
