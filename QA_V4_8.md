# QA — v4.8 Workflow Assurance

| Check | Outcome |
| --- | --- |
| Durable task/form event jobs and recovery tests | Passed (test_v48_assurance.py) |
| New admin security access/CSRF/Origin/Host tests | Passed (test_v48_security.py) |
| Synthetic v4.7.1 DB upgrade rehearsal (39 tables, 8 rows) | Passed |
| Synthetic v4.3 fixture migration/backup/restore test | Passed |
| Chromium UI smoke with local API test bridge | Passed for registration, task board drag, Forms and Workflows navigation |
| Normal Chromium localhost navigation | Environment-blocked; target device required |
| Historical production database upgrade | Not tested (database not provided) |
| Independent production security certification | Not performed |

**Final automated regression:** 213 tests passed, 0 failures (`python -m unittest discover -s tests -q`).
Python source compilation passed (15 top-level modules); `node --check` passed for all
five frontend JavaScript files. The ZIP package was also integrity-checked.

The full regression suite result is recorded in this release handoff. Run locally:

    python -m unittest discover -s tests -q
    python tests/browser_smoke_v48.py
    python verify_upgrade.py --database /absolute/path/to/your/taskafdy.sqlite3

The Playwright browser script requires Playwright and Chromium installed. The
regular app itself remains Python standard library + bundled static assets.
