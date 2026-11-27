# M2 Process Execution — Staging Release Notes

**Status:** Implementation-complete staging candidate. **Not production-authorized.**

M2 extends the version-pinned M1 process foundation into durable process execution. New endpoints support controlled step completion, independent approvals/rejections, forward-only conditional routing, prerequisite data, reassignments, audited cancellation and supplementary linked-task completion. Tasks for subsequent process steps are created atomically with each state transition. The workflow event bridge remains active.

**Verification:** 44/44 regression modules, 432/432 tests passed (isolated-module matrix). Synthetic M1 database upgraded from 58 to 59 tables, all seeded records preserved; repeated init, foreign keys, integrity, backup and restore passed. Python and JS syntax checks passed.

**Open:** Chromium local browser navigation was blocked by the environment; operator desktop/mobile acceptance is pending. Real operational database migration, live Microsoft 365 tenant testing, external security review and production approval are out of scope. The `form` and `automation` step types require M3 bindings for true automatic form / adapter execution; M2 processes these as manual steps.

**Install:** Extract to a separate staging directory and run `start-windows.bat`. Do not overwrite a live installation. Preserve and verify a private backup of any existing business database before an authorized migration. See `M2_PROCESS_EXECUTION.md` for the API, operator scenarios, known limitations and rollback instructions.
