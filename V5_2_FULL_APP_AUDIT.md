# TaskAFDY Studio v5.2 — Full Application Review and Action Register

**Reviewed:** 19 November 2026  
**Baseline:** v5.1.2 source extracted from `TaskAFDY-Studio-v5.1.2-Audit-Documentation.zip`; focused Microsoft Graph changes in this v5.2 staging package.  
**Review method:** Source inspection across Python backend, SQLite schema/migrations, web assets, Microsoft Graph adapters, workflow engine, admin UI and operational utilities; existing and new automated tests; JavaScript syntax/Python compilation; migration rehearsal against the bundled legacy fixtures. **Not a penetration test, installed-device acceptance, or live Microsoft 365 acceptance.**

## Executive conclusion

**Do not approve production cutover yet.** The application contains functional modules for work management, forms, no-code database collections, workflows, invoices, and integrations. The v5.2 change removes a known *code-level* obstacle in F06 (manual-only Graph token supply), but real OAuth consent and renewal remain unverified. F05 remains open until SharePoint List and Excel workbook operations succeed in an approved tenant, including conflict and failure cases. None of the real historical database, native installed browser, independently commissioned security, or real second-device disaster-recovery approvals has been provided.

### New development and evidence

- Introduced `m365_auth.py`: automatic Microsoft Entra app-only client credentials for SharePoint Lists; delegated device-code enrollment and automatic access/refresh-token renewal for Graph workbook endpoints; original manual token mode remains available.
- Token acquisition requests only use Microsoft identity HTTPS endpoints; Graph transport still requires `graph.microsoft.com`, blocks redirects, and sanitizes network/HTTP errors.
- The delegated refresh token is stored outside SQLite in an explicitly configured owner-restricted local file and atomically rotated. On Windows, correct NTFS ACLs and encrypted storage remain operator responsibilities.
- Updated manual and scheduled synchronization checks to recognize configured OAuth modes, without returning secrets in the admin API. Updated Data Setup status, built-in Help content, release title, service worker cache and Docker file list.
- Added read-only live connectivity tool `m365_live_probe.py` which **does not modify remote resources or constitute F05 acceptance**.
- **333 automated regression tests passed** in six groups: 28+74+78+33+61+59. This includes 14 new tests checking OAuth acquisition/caching, Excel mode requirements, refresh rotation, file permissions, sanitized errors, tenant-change isolation, device enrollment, and read-only live-probe contract.
- Python compilation and five frontend JavaScript syntax checks passed. Bundled v4.3 and v4.9 fixture migration/restore commands completed successfully. **Neither fixture is the real business database.**

## Module-by-module coverage

| Module | Confirmed in source | Gap or acceptance evidence still needed |
|---|---|---|
| Overview, Work Items, Tasks, My Day, Board | Local workspace records, assignments, statuses, Kanban drag | Native installed-browser, role and accessibility acceptance; load testing |
| Calendar | Events, due dates, form-connected events | Server must run to process scheduled events |
| Clients and Invoices | Client records, invoice creation/PDF, SMTP sender | SMTP delivery not accepted with actual provider; invoice/report accuracy review |
| Team, sessions, workspaces | Roles, password hashing, session cookies, CSRF, workspace checks | External penetration test; hardened production TLS/proxy/backup permissions |
| Internal Forms/Surveys | Form Builder, conditional AND/OR, attachments, submission revisions, response export | Dedicated anonymous surveys/analytics/scoring absent; browser upload review |
| Workflow Builder | Versioned drafts, rollback, child linking, field mapping, approval policy, durable events, execution logs | No general human approval waiting step / arbitrary branching; crash/retry QA on real installation |
| Admin → Data Setup | Logical collections, typed fields/relations, custom pages, permissions, autofill | No physical table/column DDL by design; retention scheduling not enforced |
| Incoming/outgoing webhooks | Authenticated incoming requests, signed outbound queue and delivery history | Real provider test, signatures/rotation, external failures and rate limits |
| External data collector | Approved JSON APIs, static HTML, read-only SQLite | No authenticated JS-page automation or native PostgreSQL/MySQL/SQL Server |
| Microsoft 365 collections and forms | Two-way mapping, stable keys, revision preservation, conflict detection, non-destructive remote deletes | **F05 live tests missing**; Excel race/ETag, conflict decisions, row-size limits |
| Microsoft Graph authentication | **New OAuth modes in v5.2**, with automatic token renewal and backward compatibility | **F06 live enrollment, consent, expiry and token revocation unverified** |
| Audit/operations | In-DB append-only triggers, integrity checks and local monitoring | Separate off-device WORM retention, automatic notifications not implemented |
| Database, backup and restore | SQLite backup/verify/restore and migration rehearsal tools | Real historical database, attachments, off-device encrypted restore, RPO/RTO |
| Local offline mode | Local DB works without internet while Python server runs; app-shell cache | No full browser-only data edits when local server stops |
| In-app Help | User guidance integrated in v5.1.2, Graph options expanded in v5.2 | Native keyboard/screen-reader review |

## Findings register: issues and concrete solutions

**Critical (release gates)**

| ID | Issue and evidence | Closure action | Status |
|---|---|---|---|
| F01 | No historical customer database is present; `tests/fixtures/` contains only small samples | Run `acceptance_v51.py` on a verified, authorized backup copy, compare real forms, invoices, attachments and workflow history, obtain data-owner approval | **OPEN** |
| F02 | Browser automation is not a complete installed-OS/browser acceptance | Test actual target installation with native browser, drag-and-drop, uploads, roles, mobile and keyboard support; sign off | **OPEN** |
| F03 | Automated security tests do not replace an independent assessment | Commission scope in `SECURITY_REVIEW_SCOPE.md`; remediate critical/high findings; retest | **OPEN** |
| F04 | Real second-device encrypted backup/restore and incident drill not demonstrated | Restore verified business backup and attachments to another device, measure RTO/RPO, record owner approval | **OPEN** |

**High priority (integrations, operations, durability)**

| ID | Issue and evidence | Closure action | Status |
|---|---|---|---|
| F05 | `m365_mirrors.py`, `m365_form_mirrors.py` have mocked tests but no live tenant evidence | Use `M365_LIVE_ACCEPTANCE_V5_2.md` M01–M15 against approved test List/table; record actual remote/local outcomes, expiry, conflicts and retry evidence | **OPEN — requires tenant** |
| F06 | Previously only `TASKAFDY_GRAPH_ACCESS_TOKEN`; new `m365_auth.py` adds automatic OAuth renewal | Test real device-code login, app consent, token expiry/revocation, file permissions and re-enrollment; sign off | **CODE IMPLEMENTED, LIVE ACCEPTANCE OPEN** |
| F07 | Excel update checks the remote key then writes (`m365_mirrors.py::_write`), with no proven atomic `If-Match` protection. Existing conflict table lacks a complete user resolution workflow | Add concurrency-safe remote update strategy and tested admin conflict decisions; define remote deletion policy | **OPEN** |
| F08 | `ops_monitor.py` is read-only and does not send alerts | Schedule OS monitor, add approved alert channel and rehearse failed backup/queue/sync and acknowledgement | **OPEN** |
| F09 | `audit_integrity.py` / SQLite triggers are not independent immutability against filesystem administrator access | Ship signed audit events to separate restricted immutable/off-device storage; verify tamper attempts | **OPEN** |
| A01 | Legacy one-way `m365_connector.py::sync_one` uses remote POST without a stable remote idempotency key in the one-way path; a successful remote write followed by lost local acknowledgement could duplicate | Prefer stable keyed two-way mirror for new integrations; or add remote unique submission key and recovery reconciliation in outbox | **OPEN — additional integration risk** |
| A02 | Graph adapter limits remote reconciliation to 500 items per sync (`m365_mirrors.py::_read_pages`) | Add paged incremental/delta sync with checkpoints and scale/load tests before large deployments | **OPEN — documented scale limit** |

**Scoped feature limitations (need business decisions)**

| ID | Current limitation | Solution / explicit acceptance |
|---|---|---|
| F10 | No JS-rendered authenticated page collection, no native PostgreSQL/MySQL/SQL Server adapters | Implement only approved connectors with secure credentials, read-only queries and host restrictions, or accept scope |
| F11 | No general human workflow approvals or dedicated anonymous survey analytics | Define business workflows and build bounded approval tasks/reporting if required |
| F12 | Data Setup collections are typed JSON logical tables, not arbitrary physical DDL | Keep as intentional safety architecture unless an approved schema-migration service is required |
| F13 | No editing in cached browser shell if local Python server is stopped | Keep documented server-running offline mode or scope encrypted client-side outbox with conflict handling |
| F14 | Retention settings exist but scheduled enforcement/legal holds are not implemented | Define policy with data owner, implement auditable enforcement and test backup retention effects |

## Security observations specific to v5.2

- `m365_auth.py` supports **client secret** app-only OAuth. Consider certificate/managed identity or a proper secret manager for production. Avoid committing secrets to environment files.
- Delegated refresh token is currently an owner-restricted **file**. It is not encrypted by TaskAFDY. Require protected volume or OS encryption, strict ACLs, rotation/revocation procedure, and no source-control inclusion.
- The identity/Graph protocols have **not** been exercised against live Microsoft servers here. Tenant-specific permissions, consent, Conditional Access and throttling must be tested.
- App-only authentication intentionally fails for Graph `/workbook/` actions; delegated token or a separately approved design is required. Operators must not assume one app-only credential can serve all Excel APIs.
- `server.py` limits allowed Host headers and requires CSRF for authenticated writes; these protections are present in source, not production-penetration certified. Only authorized HTTPS/proxy setups should expose it beyond localhost.
- Production databases and backups may contain employee data. Use encrypted off-device backup policies and authorized data-owner review.

## Release decision

**v5.2 = staging/verification package; production sign-off is not granted.** No new functional issue was detected by the available regression tests, but this is not proof of zero gaps. All F01–F14 remain subject to closure or formally approved scoped limitation. F06's code capability has advanced; F05 is not closed without live evidence. F07, A01 and A02 deserve attention before high-volume remote use.

**Recommended next action:** Configure an approved Microsoft Entra test app and dedicated List/Excel table, run the read-only probe, then complete the M01–M15 acceptance matrix with a reviewer. Keep the existing installation and database intact until F01–F04 are signed off.
