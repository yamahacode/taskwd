# TaskAFDY Studio — M5 Security Review (technical, independent-of-implementation pass)

**Review date:** 21 November 2026  
**Target:** `sagrado26/TaskAFDY-Studio`, Apollo vNext PR #2, `feat/apollo-frontend-vnext` at `0ee505300fc752824aa1ff1e996d209e27467b48`.  
**Disposition:** **SEC-01 / SEC-02 / SEC-03 technical remediation VERIFIED and CLOSED** against commit `a931cf54205cc18dc67e789c3cc128f7966b8916`. Formal independent human security sign-off remains outstanding. This is a code/evidence review performed by an AI assistant, separately from the preceding implementation work; **not** an independent human assessor's attestation, formal penetration test, or production security approval.

## Scope and methods

Read the PR #2 file diff against `main`, Apollo UI/auth/integration modules, the Python server's authentication, CSRF, membership, custom-page and export handlers, outbound-network validation, the Vite development proxy and GitHub Actions installation workflow. Checked API paths and role restrictions against the previously executed Chromium suite and current vNext CI. No real employee data, production instance, Microsoft 365 tenant, external URL target or live credentials were accessed. No dynamic adversarial pentest was conducted.

**Baseline evidence:** Apollo checks https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44875435922 and staging acceptance https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44875435911 both passed at the reviewed head. Their scope is automated functional/regression, **not security certification**. Review includes prior cross-workspace negative tests: task/page GET and record POST by a signed-in nonmember return 404, including a POST using a valid CSRF token.

## Findings

### SEC-01 — Logout can falsely report success after session revocation fails — MEDIUM

**Source:** `frontend/wind/src/App.tsx`, `logout()`, around lines 204–207; `server.py`, `/api/auth/logout`, around lines 698–704.

The frontend's `finally` clause unconditionally clears `session` and presents the unauthenticated screen even when `POST /api/auth/logout` rejects or cannot reach the server. The Python backend revokes the server-side session only when it actually handles the POST. Thus, on a network failure, 403 or server error, a user may believe logout succeeded while the session cookie remains valid and the page can reauthenticate on reload. **Scenario:** with an active session, interrupt the logout request; the UI clears, but the server still retains the session. This is a source-supported failure-mode finding; the network interruption has not been dynamically reproduced in CI.

**Impact:** Shared-device privacy / false sign-out. **Remediation:** Treat server revocation as the primary success condition. If it fails, show a persistent explicit warning that sign-out was not confirmed; retry or offer a safe route to complete it. Do not silently claim successful logout. Add a browser test that intentionally fails logout and validates subsequent `/api/me` behavior. **State: CLOSED — verified in exact-head Chromium/CI as detailed below.**

### SEC-02 — Frontend dependency resolution is not reproducible or audited — MEDIUM (supply-chain control)

**Source:** `frontend/wind/package.json`, `.github/workflows/apollo-frontend.yml` (`npm install --no-audit --no-fund`), absence of a committed `frontend/wind/package-lock.json` or `npm-shrinkwrap.json` at review time.

Top-level dependencies are version-pinned in part, but there is no lockfile, and CI calls `npm install` (not `npm ci`) with audit disabled. Transitive dependency versions can change between executions without source modifications; the build cannot be exactly reconstructed, and this workflow produces no npm advisory report. This **does not prove** an installed package is malicious or vulnerable.

**Impact:** Nonrepeatable security provenance and untracked vulnerable dependency updates. **Remediation:** Generate/review and commit a lockfile, use `npm ci` in CI, add a separately reported dependency audit with documented triage (do not conflate a noisy advisory list with confirmed exploitability), and consider pinning Actions to reviewed commit SHAs. **State: CLOSED — verified in exact-head Chromium/CI as detailed below.**

### SEC-03 — Workspace-specific UI states are not universally reset on workspace switch — LOW (confidentiality/misattribution hardening)

**Source:** `frontend/wind/src/App.tsx`, around lines 382–407 renders `Operations`, `ProcessStudio`, `FormStudio`, `WorkflowStudio` and `TeamStudio` without workspace-specific React `key`; `frontend/wind/src/WorkflowStudio.tsx` initial state/fetch around lines 61–120; `TeamStudio.tsx` around lines 19–36.

Some components preserve a previous workspace's lists until the next workspace fetch resolves: e.g. `TeamStudio` sets `people` when a fetch completes, but does not first clear it; `WorkflowStudio` retains `rules`, `hooks`, `members` and `runs` while the new `wid` reload is pending. Both APIs authorize the new request on the backend; **this is not evidence of a backend cross-workspace access-control bypass**. It is a transient stale-data display/misattribution risk if one logged-in operator belongs to multiple workspaces.

**Impact:** Confusing exposure of previously authorized workspace information under another workspace's heading, and possible wrong-context edits. **Remediation:** Key every workspace-scoped component by `wid` (and mode where appropriate), immediately clear prior data during switching, cancel/ignore stale requests by generation, and add a delayed-response browser test. **State: CLOSED — two-workspace member-register browser regression passed.**

## Controls with supporting positive evidence

- `server.py`: session cookie has `HttpOnly` and `SameSite=Lax`; `Secure` is added in explicitly configured trusted-HTTPS-proxy mode. Server stores a hash of the random session token; CSRF checked for authenticated non-GET requests with constant-time comparison.
- `server.py`: server-side workspace membership is verified on scoped APIs; page read/write ACL checks and relation-target authorization are enforced independently from frontend button visibility. Chromium checks include valid-CSRF viewer denied write and signed-in nonmember denied task/page reads/writes.
- `server.py`: `X-Frame-Options: DENY`, `nosniff`, CSP for the legacy backend-served frontend, `Referrer-Policy`, and `Cache-Control: no-store` on JSON responses. Vite's development origin handling must not be treated as proof of deployed-header parity.
- `frontend/wind`: PR #2 added no `dangerouslySetInnerHTML`, `eval`, `new Function`, or new browser local/session storage use based on scanned added diff lines. React escaping limits direct HTML injection risk in examined views.
- `external_integrations.py`: remote URL validation requires HTTPS and an allowlisted public DNS host, rejects IP literals/nonpublic resolution and redirects, and pins the resolved IP for network requests. No live SSRF probe has been run.

## Required closure checks

1. Fix **SEC-01** and validate logout failure recovery, including a `/api/me` check after a failed revoke.
2. Fix **SEC-02** with reviewed lockfile, deterministic installation and documented advisory triage.
3. Fix and dynamically test **SEC-03** or document an approved accepted low-severity risk with evidence.
4. Have a human reviewer who did not implement these changes evaluate the exact final PR #2 SHA and associated tests; obtain explicit security sign-off.
5. Conduct authorized dynamic tests on isolated staging, including cross-role API matrix, IDOR on form uploads/revisions, CSRF and origin checks, multi-workspace stale-response cases, integration SSRF denial, session termination and restored backup protections.

**Security gate decision:** **NOT APPROVED** for release. A code review and green CI are not substitutes for an independently signed security assessment. No merge to `main` or production deployment is authorized by this report.

## Remediation closure — 21 November 2026

**Exact verified branch head:** `a931cf54205cc18dc67e789c3cc128f7966b8916` on `feat/apollo-frontend-vnext`. Both workflows PASS:
- Apollo frontend vNext checks: https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44878307572
- TaskAFDY staging acceptance: https://github.com/sagrado26/TaskAFDY-Studio/actions/runs/44878307570

| Finding | Corrective change | Regression evidence | State |
|---|---|---|---|
| SEC-01 MEDIUM | `App.tsx` only discards authenticated UI after the server confirms `POST /api/auth/logout`. On failed/aborted revocation, it keeps the session visible and displays a clear `Sign-out was not confirmed` warning, with retry available. It also invalidates the in-flight workspace refresh generation on successful sign-out. | `tests/browser_apollo_frontend_m1.py` intercepts and aborts logout, verifies the UI remains signed in and `/api/me` returns 200, then retries, verifies the sign-in UI and `/api/me` returns 401. Exact-head Apollo CI PASS. | **CLOSED** |
| SEC-02 MEDIUM | Committed `frontend/wind/package-lock.json` (npm lockfile v3, 690 package records); added fixed `rollup: 4.68.7` override after an unpublishable `4.68.8` tarball caused the first deterministic CI attempt to fail. Regular Apollo CI now uses `npm ci --no-audit --no-fund` and a separate `npm audit --omit=dev --audit-level=high` security gate. Temporary write-enabled lockfile bootstrap workflow was deleted. | Exact-head Apollo CI: deterministic installation PASS, audit for high/critical production advisories PASS, frontend tests/TypeScript/build PASS. The audit gate does **not** certify the absence of lower-severity or dev-only advisories. | **CLOSED** |
| SEC-03 LOW | Added workspace-specific React keys to `Operations` (process and form modes), `ProcessStudio`, `FormStudio`, `WorkflowStudio`, `TeamStudio`, and `WorkspaceSettings`. The existing workspace selector also resets to Overview on change. This ensures prior workspace component state is destroyed when changing workspaces. | `tests/browser_apollo_p0.py` switches to a secondary workspace, confirms a member from the original workspace is absent, switches back and confirms the member is visible in the correct workspace. Exact-head Apollo Chromium PASS. | **CLOSED** |

**Scope of closure:** These three source-review findings are technically fixed, with automated regression evidence and green combined CI. **They are not an independent human penetration test or a signed security release acceptance.** PR #2 remains draft and production remains unchanged. Further release controls (full authorized adversarial review, integration exercise, 23-screen human UAT, historical business-data acceptance and rollback approval) remain OPEN.

**Security release gate:** **NOT SIGNED OFF** until an authorized human independent reviewer verifies the final candidate and records approval. No automatic permission to merge PR #2 into `main`.
