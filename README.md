# TaskAFDY Studio

**Local-first business process and work management platform** combining tasks, forms, configurable workflows and operational data in a single workspace.

## Core features

- **My Work & task management:** assign, prioritize, track and complete work with ownership and activity history.
- **Process Studio:** define and publish versioned business processes, configure steps, routing and role-based approvals.
- **Process execution:** run processes as persistent instances linked to tasks, with audit history, conditional transitions and restart/retry safeguards.
- **Form Builder:** create multi-stage forms with validation, conditional fields, draft/publish/rollback and step-specific form attachments.
- **Workflow Builder & engine:** automate actions through rules, linked workflows, execution logs and version controls.
- **Data Setup & integrations:** manage local collections and connect via webhooks and optional Microsoft 365 / SharePoint / Excel services.
- **Local-first operation:** Python backend, SQLite persistence, compact responsive HTML/CSS/JavaScript frontend, role-based access and backup tools.

## Run locally

Requires **Python 3.10+**. Extract or clone this repository into a private directory; on Windows double-click `start-windows.bat` or run:

```powershell
py -3 launch.py
```

The launcher displays the local browser address (typically `http://127.0.0.1:8000`). Core features require the local Python server to remain running. The default database is created under `data/taskafdy.sqlite3`; use the `TASKAFDY_DB` environment variable for a different protected location.

## Testing

The Python tests use the standard library and disposable SQLite databases. Focused process regression:

```bash
python -m unittest discover -s tests -p 'test_m3_process_forms.py' -v
```

Playwright browser scenarios are included in `tests/`; see [`qa/M3_EXTENDED_PLAYWRIGHT_ACCEPTANCE.md`](qa/M3_EXTENDED_PLAYWRIGHT_ACCEPTANCE.md) for the tested browser environment and results. CI runs targeted automated checks. Real Windows, historic operational data and live Microsoft 365 integration require separate acceptance.

## Status and documentation

**v5.4 M3 Playwright QA candidate — staging only. Not authorized for production.** The included SQLite databases under `tests/fixtures/` are *synthetic historical test fixtures*, not operational records. Do not commit real database files, secrets, access tokens or backups.

Documentation: [`QUICK_START.md`](QUICK_START.md), [`APP_USER_MANUAL.md`](APP_USER_MANUAL.md), [`M3_PROCESS_STUDIO.md`](M3_PROCESS_STUDIO.md), [`WORKFLOW_ENGINE.md`](WORKFLOW_ENGINE.md), [`DATABASE_INSTALL_BACKUP_GUIDE.md`](DATABASE_INSTALL_BACKUP_GUIDE.md).
