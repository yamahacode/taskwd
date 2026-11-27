# TaskAFDY Studio v4.8.1 — Extended Quality Assurance

Based on v4.8 Workflow Assurance. This release focuses on migration validation,
audit guard verification and expanded browser acceptance coverage. No features
requiring internet connectivity were added; local-first behavior is unchanged.

**Automated checks:** 216 Python tests passed; Chromium UI test-bridge scenario
passed task and form drag-and-drop. Normal browser navigation could not be tested
here because this environment blocks `localhost`.

**Fixes:**
- Rehearsal restoration now tests the untouched pre-upgrade backup, not a copy of
  the migrated state.
- Audit-integrity check flags triggers whose bodies no longer protect history.
- Adds native target-device browser acceptance script and new regression tests.

**Not production certified:** full installed-browser coverage, historical database
migration/restore, and independent penetration testing still require the operator's
actual environment and are explicitly outstanding.

See `QA_V4_8_1.md` and `ACCEPTANCE_CHECKLIST.md`.
