# TaskAFDY Studio v5.4 — Final Simulated Acceptance

**Result:** PASS for the stated isolated simulation. **Release decision:** STAGING ONLY; production gates remain open.

| Acceptance area | Evidence / scope | Result |
|---|---|---|
| Baseline source and Microsoft 365 OAuth compatibility | Retained v5.3 consolidated functionality; v5.2 auth and earlier release regression modules | PASS — automated |
| Safe form draft / publish / rollback | Admin/API test: published version unchanged by draft, history versions 1→2→3, stale-version/role guards | PASS |
| Form stages | Browser: admin adds a stage and field, saves draft, publishes; then removes a stage, verifies its fields are reassigned, and restores version 2 as version 4 | PASS |
| Mobile member behavior | Browser at 390 px: required field gate, Previous/Next, answer persistence, submission | PASS |
| Active workflow/form dependencies | Removals referenced in action templates or `answer:` conditions blocked; unrelated forms not blocked; parent-child mappings protected | PASS |
| SQLite upgrade | Synthetic v5.3 application generated owner, workspace, task, form, submission, workflow then upgraded | PASS |
| SQLite integrity | Before/after pragma checks; 50→52 tables; old record counts and answers retained | PASS |
| Backup and restore | SQLite online snapshot; verification; restore into isolated DB; form version history and existing workflows checked | PASS |
| Existing code regression | 41 independent test modules; 390 test executions, 0 failing, 0 timed out | PASS |
| Browser responsive regression | 18-page viewport sweep; 320 px navigation/modal smoke | PASS |
| Python/JavaScript syntax | `compileall` on changed Python and `node --check` on principal JS files | PASS |
| Actual business database and attachments | Real Windows/source machine not connected, data unavailable | NOT TESTED |
| Live Microsoft 365 | No approved tenant or credentials; mock/code-level tests only | NOT TESTED |
| Actual installed Windows & screen reader | Controlled headless Chromium bridge, not native installed-device acceptance | NOT TESTED |
| Independent security and real off-device recovery | Not within synthetic scope | NOT TESTED |

The automated suite was executed as **independent per-module processes** because the single `unittest discover` run exceeded the execution limit earlier. The 390 count includes tests inherited into more than one test class; it is the number of executed test cases, not distinct test functions.

The synthetic upgrade test requires the previously distributed `TaskAFDY-Studio-v5.3-Consolidated-Staging.zip`; it is not duplicated inside this release archive. Set the `TASKAFDY_V53_ZIP` environment variable when rerunning the exact historical upgrade rehearsal.

**Do not overwrite the existing installation, primary SQLite file or backups with this release without a reviewed migration plan and formal sign-off.**
