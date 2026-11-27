# TaskAFDY Studio v5.0 — Two-Way Collection Sync & Assurance

## Delivered
- **Admin → Data Setup → SharePoint/Excel**: create, enable/disable and run a two-way collection mirror (SharePoint List or Excel workbook table).
- Stable remote `TaskAFDYKey` required in every remote row, plus an explicit local field-to-remote-column mapping.
- Create and update mapped Data Setup records in both directions; detect concurrent edits and retain unresolved conflicts without overwriting.
- Persist record links before sending remote creates; reuse keys on retry to reduce duplication.
- Never automatically delete local or remote records. Missing remote records are reported as conflicts.
- Mirror history and administrator-only endpoints with workspace checks, CSRF validation, remote input validation and per-mirror concurrency leases.
- Optional automatic mirror refresh when `TASKAFDY_GRAPH_MIRROR_AUTO=1`, a server token is available, and the Python server is running.
- Graph HTTP redirects are rejected before authentication headers can be forwarded to another host.
- Existing form-response one-way export/outbox, offline local storage, workflows, forms, pages and backups remain available.
- Deployment Dockerfile includes the new module; service-worker asset cache updated to v5.0.

## How to configure
1. Back up your existing SQLite database. Install v5.0 in a separate folder and test the migration on a copy.
2. Prepare an appropriate SharePoint List or named Excel table; **add a `TaskAFDYKey` column to it**. Each remote row must have a unique nonblank key (letters, numbers, underscore or hyphen); for existing rows assign stable keys before the first sync.
3. In Admin → Data Setup create/select a collection with typed fields, then choose **Add two-way collection sync**.
4. Select List or Excel, enter IDs, map collection field keys to actual destination column names, and save.
5. Configure a least-privilege, authorized Microsoft Graph access token in the server environment (`TASKAFDY_GRAPH_ACCESS_TOKEN`). Never paste a token into a form, support chat or workspace record.
6. Click **Sync now**. Review history and conflicts before enabling optional automatic syncing:
   `TASKAFDY_GRAPH_MIRROR_AUTO=1`
7. Trial with non-sensitive test records; verify create, update, simultaneous edits, network failures and restoration.

## Important limitations
- **Not live Microsoft 365 verified**: Graph endpoints, permissions, Excel row update semantics and token lifecycle need testing with your real tenant.
- Two-way mirroring applies to **Data Setup collections**, not historical Form Submission records. Existing form response export remains outbound-only and may have at-least-once remote delivery semantics after network uncertainty.
- This is **create/update synchronization only**; neither side is automatically deleted. Conflicts must be resolved manually by bringing mapped values into agreement.
- Excel row positions are rechecked before updates, but Excel has no cross-app atomic compare-and-swap guarantee here. External reordering/parallel edits remain a live testing risk.
- Very large sources (>500 rows in one sync), blank/duplicate `TaskAFDYKey` values, and unsupported relationship fields fail closed. Pagination is restricted to Microsoft Graph.
- Automatic syncing uses the local scheduler, **only while the Python server runs and internet access is available**. There is no automatic Microsoft OAuth token refresh.
- No live historical database was available; only an old-release synthetic fixture was migrated and restored.
- Installed-device browser testing and independent penetration testing remain outstanding. **Not production certified.**

## Release confidence
- Five groups of automated `unittest` regression tests passed, totalling **270 tests**, zero failures.
- Isolated v4.9 database upgrade/restore rehearsal passed with unchanged source digest.
- Controlled Chromium bridge smoke test passed, including new mirror configuration. Native localhost browser navigation was blocked by the host environment.
- Python compilation, JS syntax and ZIP integrity checks: see `QA_V5_0.md`.
