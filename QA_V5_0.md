# TaskAFDY v5.0 — QA evidence and boundaries

**Development test result:** 270 Python `unittest` tests passed, zero failed, executed in five groups because a combined invocation exceeded the environment's per-command limit:
- Group 1: 28 tests, pass
- Group 2: 74 tests, pass
- Group 3: 78 tests, pass
- Group 4: 33 tests, pass
- Group 5: 57 tests, pass

**Integration tests (mock Graph):**
- List/Excel remote create, update and column order mapping
- Two-way remote imports; conflict hold; no local delete on remote missing
- Persisted remote keys across ambiguous POST failure
- Duplicate-key rejection and unsafe pagination URL rejection
- Member denied admin APIs; missing OAuth token rejected
- Sync lease prevents overlapping calls
- Excel missing-key fails without writing, and record schema mappings remain protected

**Browser:** Chromium controlled API-bridge scenario passed: account creation, task board/form field drag-and-drop, custom page, forms, autofill, plus new Microsoft 365 mirror setup UI. Native localhost test **did not pass**: `ERR_BLOCKED_BY_ADMINISTRATOR` (test host restriction), so real installed-browser sign-off is not possible here.

**Migration:** Created a v4.9-era SQLite fixture with user, workspace, task, form, collection and record using the v4.9 code. `verify_upgrade.py` rehearsed schema migration and **actual pre-upgrade backup restore**; `ok:true`, original 39 tables and 7 rows retained, migrated 44 tables, no record mismatches, original source untouched.

**Security:** Added targeted negative access, anti-SSRF pagination, secret-safe error and concurrency tests; Graph redirects blocked. The automated checks are not an independent security audit, penetration test, supply-chain assessment, or infrastructure certification.

**Production acceptance remains pending:** live Microsoft Graph integration; upgrade of the user's actual SQLite database; native browser/device testing; independent security review; external Excel row concurrency tests.

Do not deploy over production until `LIVE_ACCEPTANCE_V5_0.md` has been completed using real systems.
