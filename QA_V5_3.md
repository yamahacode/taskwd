# TaskAFDY Studio v5.3 — Consolidation Verification

**Date:** 19 November 2026  
**Release:** Staging candidate; **not authorized for production**.

## Source reconciliation
- v5.2.2 UI/engines retained, v5.2 Microsoft OAuth restored by targeted changes to
  `server.py`, `m365_connector.py`, `static/app.js`, and `Dockerfile`.
- Recovery included `m365_auth.py`, `m365_live_probe.py`, two OAuth test files,
  and setup/audit documents.
- All **22 distinct TaskAFDY source/acceptance archives** validated by ZIP CRC;
  two additional duplicates were detected in the ChatGPT Library.
- Historical screenshots and acceptance kits were retained under `previews/`
  and `tools/`, not mixed into runtime code. Transient old WAL/SHM sidecar files
  intentionally excluded. See `CONSOLIDATION_PROVENANCE.json`.
- SQLite schema/migrations unchanged relative to v5.2.2. No operational database.

## Verification executed in isolated environment
| Check | Result |
|---|---|
| OAuth regression tests | 14/14 PASS (included in full suite) |
| Full Python regression suite | **348 tests PASS; 0 failed** |
| Python compilation | PASS |
| JavaScript syntax checks (5 scripts) | PASS |
| Chromium UI bridge smoke | PASS: sign-in, task board, drag/drop Form Builder, form corrections, sync configuration, local design |
| Chromium responsive alignment | PASS: 18 principal pages at desktop/tablet/phone; no page errors in sweep |
| Chromium 320px mobile interaction | PASS: navigation and task dialog |
| Historical acceptance-kit tests | 11/11 PASS (tooling only) |
| Release archive CRC and file checks | PASS after packaging |

Two initial full-suite failures were old checks pinned to the prior v5.2/5.2.2
version strings. They were updated to the **v5.3** title/cache values, then the
full suite was rerun with 348 passes. No implementation tests were skipped.

## Boundaries
- Browser testing uses a real Chromium browser with a synthetic-origin bridge to
  an isolated local backend, not an installed Windows browser.
- Microsoft Graph calls are mocked; live tenant, consent, retries and
  SharePoint/Excel bidirectional operations are still **unverified**.
- Production database history, user data, installation migration, independent
  security assessment, operational backup custody, full accessibility and
  production release acceptance remain open.
- No existing installation or operational database was modified.

## Repeat verification
From the extracted application folder:

```sh
python -m unittest discover -s tests -q
python -m compileall -q .
node --check static/app.js
python tests/browser_smoke_v521.py
python tests/browser_alignment_v522.py
python tests/browser_mobile_alignment_v522.py
```

Browser commands require Playwright and compatible Chromium installation.
For historical upgrade verification, use the hardened kit in
`tools/historical-acceptance/`.
