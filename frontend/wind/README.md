# TaskAFDY Frontend

The Apollo Core/Wind frontend was merged into `main` on 22 November 2026.
**A merged frontend is not a production release or signed operator acceptance.**
Python engines and SQLite data remain authoritative, but alerts added an additive
persistent SQLite schema and backend event hooks. Verify migration and rollback
against a disposable, owner-approved backup before any production cutover.

## Run on Windows (two PowerShell windows)

**Server** (from TaskAFDY repository root):

```powershell
py -3 launch.py
```

**TaskAFDY frontend** (from the same repository checkout):

```powershell
cd frontend\wind
npm install
npm run check
npm run dev
```

Open **http://127.0.0.1:5173**. Existing TaskAFDY login credentials work.
The Vite dev server proxies `/api` to Python port 8000, preserving session and CSRF semantics.
For first testing, use a fresh local staging SQLite database, not an operational record set.

Requires Node.js 22+ for the local frontend build. Python remains required for the backend.
The React toolchain is a **build/development dependency**; after cutover, static assets should be
served locally by Python without Node at runtime.

## Acceptance scope

The merged Apollo implementation includes task management, the board, calendar,
forms and response review, Process Studio, Workflow Studio, Data Setup, alerts and
administration surfaces. **Implementation does not mean parity or acceptance.**
Advanced use cases, historical data, live-provider tests, accessibility and human UAT
still require separate validation. The legacy UI remains available during cutover preparation.

The complete feature parity register, immutable backend contracts and cutover criteria are in
[`docs/APOLLO_FRONTEND_VNEXT.md`](../../docs/APOLLO_FRONTEND_VNEXT.md).

## Rules

- Scope, review and regression-test backend/schema changes against existing SQLite history.
- Do not replace `static/index.html` while any feature is missing.
- Preserve `data-action` behavior and API semantics. Update browser selectors only when unavoidable.
- No cloud deployment or production release authorization.
- All assets must work from a locally bundled frontend; no remote fonts/icons/scripts at runtime.
- Preserve pinned Apollo packages and the reviewed lockfile; prefer `npm ci` for reproducibility.

## Verification

Run `npm run check` for JavaScript view-model tests, strict TypeScript validation and a Vite
production build. GitHub PR CI runs these and the existing Python/browser/restart checks.
Visual and operator acceptance are separate mandatory gates; CI green alone is insufficient.
