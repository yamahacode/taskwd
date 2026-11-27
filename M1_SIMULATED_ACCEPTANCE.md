# TaskAFDY M1 — Simulated Acceptance Report

**Baseline:** v5.4 package. **Candidate:** v5.4 + M1. **Decision:** staging candidate only, production unauthorized.

## Verified by executable tests

- Process admin creates and publishes a draft; revisions and immutable versions enforced.
- Process instance starts on pinned version, creates first-step task and writes append-only audit events.
- Task list/detail exposes process link; an existing task can be bound to one process; duplicate bindings and linked-task deletion rejected.
- v2 publication does not modify a running v1 instance.
- Member/owner/viewer and other-workspace access restrictions enforced; unpublished drafts are not exposed to non-admins.
- Retry idempotency and concurrency checks prevent duplicate starts with the same request key; mismatched payload is rejected.
- Repeated schema initialization preserves existing process data.
- v5.4 synthetic SQLite database is migrated additively; original records and verified backups remain unchanged. A migrated copy is restored independently and passes integrity/FK checks.
- Docker packaging includes all required M1 and form lifecycle imports.

## Browser limitation

The separate Playwright browser acceptance script was attempted against a temporary local HTTP server. Chromium returned `net::ERR_BLOCKED_BY_ADMINISTRATOR` before loading the app. **No live browser acceptance pass is claimed** in this environment. Static JavaScript checks and HTTP API tests pass, but a real installed-browser UAT remains required.

## Scope warning

Process steps after the first are descriptive published configuration in M1; the current step does not advance when a task is marked `done`. Approval enforcement, form-to-step requirements, conditional routing and escalation belong to M2/M3.

See `M1_PROCESS_FOUNDATION.md`, `qa/m1_migration_acceptance.json`, `tests/test_m1_process_foundation.py` and the release QA manifest for reproducible evidence.
