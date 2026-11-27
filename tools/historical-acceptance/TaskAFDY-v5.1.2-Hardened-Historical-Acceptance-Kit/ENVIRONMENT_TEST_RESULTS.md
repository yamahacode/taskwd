# Local acceptance evidence — 18 November 2026

**Scope:** TaskAFDY Studio v5.1.2 source ZIP and included synthetic legacy test databases. No actual historical business DB, installed target device, Microsoft 365 tenant or independent assessor credentials were supplied.

| Check | v4.3 fixture | v4.9 fixture |
|---|---|---|
| Original SQLite tables | 23 | 39 |
| Original recorded rows | 4 | 7 |
| Migrated tables | 50 | 50 |
| Migration/row comparison mismatches | 0 | 0 |
| Backup restore/row comparison mismatches | 0 | 0 |
| Input file unchanged (SHA-256) | Yes | Yes |
| Result | Fixture acceptance passed | Fixture acceptance passed |

Native Playwright browser test attempted against localhost in this environment: **blocked** (`ERR_BLOCKED_BY_ADMINISTRATOR`). It is not evidence of failure of the application itself or of successful target-device browser acceptance.

Acceptance-kit unit tests: **4 passed, 0 failed.** The source app's earlier v5.1.2 QA report records **319 tests passed**, but the full application regression suite was **not rerun for this kit** because the business source was unchanged.

All 14 F01–F14 findings remain **open** until their required real-world evidence is provided, reviewed and signed. F15 is recorded fixed in the baseline audit. No production sign-off has occurred.

The generated fixture JSON files contain redacted, synthetic test results. `evidence/browser-this-environment.json` records the browser restriction; it does not mark F02 passed.
