# M6 Release Candidate — Historical Data Acceptance Preparation

> **Post-merge stabilization update — 22 November 2026.** PR #2 was merged into `main` at `4a0940c6c7ab36a9ca2a622893fcebf4f7231f3e`. Earlier branch-specific instructions below are historical and do not authorize production. The historical-database acceptance workflow is updated in the stabilization PR to permit **only manually approved runs dispatched on protected `main`**, checking out the exact immutable dispatch SHA; its dedicated runner, required environment approval, sanitized external snapshot and approved hash remain mandatory. Apollo frontend CI is configured to run on `main` pushes as well as pull requests. These configuration changes **do not establish** historical-data, live-provider, human UAT, or release acceptance. Do not supply real operational data to GitHub-hosted runners.

## Status (21 November 2026)

**Engineering preparation only. No operational database or provider credentials have been supplied.**
Baseline: `feat/apollo-frontend-vnext` at PR #7 merge commit `7d903a57d47bb925edec3b66feee3caf8062fde6`.
Both post-merge Apollo and staging CI workflows were green at that baseline.
The business owner has declared themselves the authorized human approver and indicated **conditional production preapproval** in conversation. This is authorization to proceed with release preparation, **not** retrospective evidence that manual UAT, real historical-data validation, external integration tests or accessibility verification passed.

## Historical SQLite acceptance

The repository has a real operational database **path** (`data/taskafdy.sqlite3`), but operational database files and backups are deliberately ignored by Git. They are not available on GitHub-hosted runners. The committed `tests/fixtures/legacy_v43.sqlite3` and `legacy_v49_sample.sqlite3` are synthetic.

A new manual-only workflow `.github/workflows/historical-database-acceptance.yml` is prepared. It is intentionally **not** a pull-request-triggered workflow and never processes third-party PR code on a machine with sensitive records.

### Provisioning prerequisite — controlled operator action

1. Make an online-consistent SQLite backup using the documented `manage.py backup` tool, without touching the live original.
2. Create a **sanitized** representative backup (remove credential/session records, personal information and business secrets while preserving relational history and valid record counts). Have the data owner approve its provenance, representativeness and permitted use.
3. Store it **outside the Git checkout**, in a restricted folder on a dedicated isolated Linux self-hosted runner labelled `taskafdy-historical-acceptance`. Runner access must be limited to trusted maintainers and the job must not access the original operational database.
4. Configure the GitHub environment `historical-data-acceptance` with required reviewers and the environment variable `TASKAFDY_APPROVED_SNAPSHOT_PATH` pointing to the approved snapshot file. Prevent arbitrary pull-request workflows from running on the runner.
5. Record the approved SHA-256 through a trusted offline channel and supply it as the `approved_sha256` manual dispatch input. Set `owner_approval` true only after authorization.
6. The workflow is restricted to the `feat/apollo-frontend-vnext` ref. **GitHub requires `workflow_dispatch` workflow files to exist on the default branch** to enable a manual dispatch. Until this workflow is approved and registered on the default branch through the normal protected process, use the equivalent script locally on an isolated acceptance runner. Do not merge PR #2 merely to enable this workflow.

Equivalent safe invocation on a controlled staging machine:

```bash
python3 tests/release_snapshot_acceptance.py \
  --database /secure/approved/sanitized-history.sqlite3 \
  --sha256 '<64-character-approved-sha256>' \
  --workspace /path/to/TaskAFDY-Studio \
  --report /secure/reports/m6-historical-redacted.json
```

**Never commit, upload as an artifact or paste the SQLite file, passwords, tokens, raw logs, raw report paths or business record values.** The receipt contains only boolean readiness results and history-table presence flags. Do not include the snapshot path in publicly readable workflow inputs.

### Independent security review corrections

The PR #8 review identified and resolved four acceptance-gate defects before integration:

- **WAL/journal integrity:** refuse any adjacent SQLite `-wal`, `-shm`, or `-journal` sidecar; inventory and staging use immutable read-only source connections. An approved SHA-256 of the main file alone is insufficient when a live sidecar exists.
- **Direct script execution:** add the repository root to the Python import path so `acceptance_v51` can be loaded with no external `PYTHONPATH`.
- **Report collision:** create a brand-new receipt with exclusive file creation and restrictive permissions; never overwrite an existing file, approved database, hard link, or symlink.
- **Output confidentiality:** silence the existing migration/recovery utility's stdout and stderr so file paths and internal details cannot enter GitHub Actions logs.

Automated regression checks cover each of these security boundaries. Any approved snapshot must be a consistent *standalone* backup file rather than a live SQLite database with WAL activity.

### Exact test boundary

The tool verifies SHA-256, source location outside checkout, SQLite quick check, core schema, existence of some history-bearing records, source digest preservation, additive migration rehearsal and disposable backup/restore using existing `acceptance_v51.run`.

A successful result is **`AWAITING_OWNER_REVIEW`**, never `ACCEPTED`. Required additional evidence: representative historical process/version/form-submission and attachment samples, live Apollo UI rendering against the sanitized staging copy, independent recovery on the intended target device, and explicit owner sign-off. Missing historical domains remain documented in the receipt. A real historical data blocker is **not closed** merely because this preparation code or its synthetic unit tests pass.

## Live-provider acceptance: independent gate

No Microsoft 365 tenant, SharePoint test site, Excel workbook, approved webhook endpoint or credentials were provided in this change. Existing Python mocks remain useful unit evidence but do not prove live-provider behaviour.

Before release, the owner must provide a nonproduction M365 tenant, least-privilege test account, test SharePoint site/Excel workbook, controlled outgoing webhook receiver and inbound signed webhook emitter. Validate authenticated round trips, authorization, permission denial, retry/idempotency, secret protection and auditable failures. Test on synthetic data only; use approved secrets rather than Git commit or artifact material. No live operations were executed in this branch.

## Other remaining release gates

- 23-screen human acceptance and visual-hierarchy decisions, by the designated business owner and relevant role testers.
- Manual screen-reader, real zoom and Windows High Contrast review. Automated colour measurements are evidence, not a WCAG compliance certificate.
- Independent security review and target-device performance/rollback acceptance.
- Owner review of genuine historical snapshot provenance, coverage, migration, restore and Apollo UI sample results.
- Live Microsoft 365/webhook acceptance, or documented explicit scope exclusion if those integrations are not part of this release.

**Do not mark the release READY or deploy while these checks are unverified.** PR #2 remains a Draft `main` candidate; this preparation PR targets the Apollo development branch only.
