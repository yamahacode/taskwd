# Apollo frontend performance and loading practices

Status: engineering baseline for M5. Synthetic measurements on isolated test data only; **not production performance
certification** and not a replacement for device testing on real hardware.

## Practices applied (Vercel React guidance, adapted to this Vite SPA)

| Practice | Application | Verified by |
|---|---|---|
| Route-level code splitting / dynamic import of heavy, rarely used code | Every view except sign-in, shell and Overview is a `React.lazy` chunk (`src/lazyViews.ts`); the Apollo canvas (~2.2 MB) loads only for Process Studio and Workflow Builder | `scripts/check-bundle-budget.mjs`, `tests/browser_apollo_production_build.py` |
| Load CSS with the code that needs it | Canvas CSS moved from `main.tsx` to `src/canvasStyles.ts`, imported only by the two canvas studios | `designTokens.test.mjs`; production test asserts shell styles are unchanged after the late CSS |
| Preload on user intent | Navigation items preload their chunks on hover/focus; the task-details chunk is preloaded when the browser is idle | `navPreloaders` in `lazyViews.ts` |
| Stable vendor chunk for caching | React/ReactDOM/scheduler in `react-vendor` (changes rarely) | Vite `manualChunks` |
| Eliminate request waterfalls | Workspace data, Insights data and TaskDetails data load with `Promise.all`; remaining sequential awaits are mutation→reload dependencies (reviewed) | code review |
| Hoist static values out of render | Admin tab list hoisted (`ADMIN_TABS`) | review |
| Explicit performance budgets as a gate | `npm run budget` runs inside `npm run check` | CI |
| Resilient lazy loading | Failed dynamic imports are never cached (`retryLoader.mjs`); `ViewErrorBoundary` shows an alert with Try again and Reload page (some browsers cache a failed module fetch until reload); the shell stays usable | `retryLoader.test.mjs`, production-build test (chunk blocked, then recovered) |
| Accessible loading states | `Suspense` fallbacks render `role="status"` text; no layout jump for the shell | a11y sweep |

## Measured effect (gzip)

| Asset | Before | After |
|---|---|---|
| Entry JavaScript | 721,005 B in one chunk | 106,322 B (46 kB app + 60 kB React vendor) |
| Initial CSS | 453,801 B | 404,298 B (canvas CSS now lazy) |
| Canvas library | in the entry | 574,868 B, loaded on demand |
| Cold load, slow 4G + 4× CPU throttle (synthetic) | not measured | DOMContentLoaded 3.07 s, 512 kB transferred |
| Warm cached load | not measured | DOMContentLoaded 107 ms |

Budgets enforced (`scripts/check-bundle-budget.mjs`): initial JS ≤ 150 KiB gz, initial CSS ≤ 430 KiB gz, ordinary lazy
view ≤ 20 KiB gz (Form Studio exempt), canvas ≤ 650 KiB gz, and the entry may not reference the canvas chunk.

## Known remaining cost and recommended follow-ups (not done: need decisions or upstream changes)

1. **Initial CSS (404 KiB gz) is now the dominant first-load cost.** It is Apollo Wind's full Tailwind stylesheet
   (`@uipath/apollo-wind/styles.css`). Reducing it requires either an Apollo-supported per-component or purged
   stylesheet, or building Tailwind against this application's own sources — both are design-system/dependency
   decisions. Do not hand-prune the vendor CSS.
2. **Canvas chunk (575 KiB gz)** is outside the normal path; further reduction depends on Apollo React tree-shaking.
3. Device and real-network measurements on target hardware, and Core Web Vitals field data, remain required for any
   performance sign-off.

## Rollback rehearsal

`tests/browser_apollo_rollback_rehearsal.py` (isolated synthetic SQLite): the production Apollo build writes a task;
Apollo is stopped and the backend restarted; the retained legacy UI reads and edits the same database; Apollo is
served again and shows the legacy edit. `sqlite_master` is byte-identical before and after, `integrity_check` is `ok`,
and there are no foreign-key violations. Frontend rollback therefore needs no data or schema action. Production
rollback procedure approval and a rehearsal on the real deployment remain owner actions.
