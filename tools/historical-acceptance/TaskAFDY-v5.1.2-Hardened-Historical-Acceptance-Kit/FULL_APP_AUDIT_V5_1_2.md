# TaskAFDY Studio v5.1.2 — Full Application Review and Remediation Register

**Review date:** 18 November 2026  
**Baseline:** v5.1.1 source ZIP.  
**Output:** v5.1.2 documentation/QA update (not a new production certification).  
**Methods:** source inventory and route/module inspection, existing release documentation, read-only database fixture review, two legacy migration/restore rehearsals, and full automated regression tests (see `QA_V5_1_2.md`). Live provider credentials, your business database, and a native target-device deployment were not supplied.

## Executive assessment

TaskAFDY is a local-first work management platform with a Python standard-library HTTP server, SQLite storage, a JavaScript SPA, configurable forms/collections and automation. Its functional foundation is broad. The highest-priority outstanding issues concern **real-data acceptance, external integration credentials/concurrency, independent security validation and deployment operations** — not a need to rebuild the app.

**Status vocabulary:** `Implemented` means source code and/or tests cover it; it is not necessarily live-provider certified. `Partial` means a limited implementation; `Open` means not delivered or unverified.

## Application coverage

| Module | Current capability based on code | Known limitations / verification |
|---|---|---|
| Overview / Work Items | Dashboards, Work Items, linked tasks, activity | Full target-device usability/accessibility check pending |
| Tasks / My Day / Work Board | Assignment, priority, due dates, board drag-and-drop, comments/checklists | Real-browser/accessibility checks required |
| Calendar | Events, task due dates, forms-generated events | Long-running scheduler requires local server |
| Clients / Invoices | Clients, line items, PDF export, paid trigger, SMTP option | SMTP provider and invoice delivery not live tested |
| Team | Owner/admin/member/viewer roles, invites | Independent role-boundary and file access testing pending |
| Internal Forms | Draft/publish, typed fields, conditional AND/OR, response records, attachments, corrections/revisions, Excel export | No dedicated anonymous survey reporting or scoring |
| Workflow Builder | Triggers, conditions/actions, child linking, input/output mapping for supported fields, version history, draft/publish/approval, durable jobs and logs | Bounded engine (max 6 conditions / 8 actions); no general long-running human approval task or arbitrary branching |
| Data Setup | Guided page/form setup, typed logical collections, relationships, validation, role access, record management | Collections are JSON-backed logical records, not direct physical SQL DDL; no arbitrary SQL by design |
| Webhooks | Authenticated incoming endpoints, signed outgoing delivery, queues, retry/history | Live senders/receivers and provider-specific signature support need verification |
| External data | Approved JSON API, static HTML tables, read-only SQLite, scheduled imports and lookup | No JavaScript-rendered login/browser scraping, native SQL Server/Postgres/MySQL connector |
| SharePoint & Excel | Data Setup collection and internal submission two-way mapping, conflict detection, revision preservation | Live tenant unverified; manual token provision; Excel concurrency and conflicts unresolved automatically |
| Audit / Ops | Append-only guards, integrity checks, read-only operational monitor | SQLite administrator/file-system access bypasses in-DB guards; independently secured off-device audit/alerts absent |
| Offline/PWA | Local workflows/forms/records while server runs, shell cache and unavailable-server notice | No browser-only record editing when Python server is stopped |
| Backup/restore | SQLite online backups, verification, offline restoration with safety copy, staging migration checks | Encryption, scheduling, offsite storage, second-device disaster recovery are operator responsibilities |

## Prioritized findings and solutions

| ID | Priority | Finding | Evidence | Recommended closure |
|---|---|---|---|---|
| F01 | **Critical** | No real historical database in either supplied source archive, so actual migration, attachment and history preservation remain unverified. | `data/.gitkeep`; `tests/fixtures/`; `acceptance_v51.py` | Run real owner-authorized backup through acceptance tools; inspect representative business records, attachment bytes and versions; obtain written data-owner approval. |
| F02 | **Critical** | Not certified on the actual installed browser/OS. Controlled Chromium is not equivalent to full native acceptance. | `CLOSURE_PLAN_EXECUTION.md`; `tests/browser_native_acceptance_v481.py` | Run native Playwright and manual keyboard/mobile/upload/drag-drop/roles checks on the intended OS/browser versions. |
| F03 | **Critical** | No independent security penetration test or production network configuration approval. | `SECURITY_REVIEW_SCOPE.md`; `SECURITY_AND_PWA.md` | Qualified assessor reviews authentication, workspace isolation, CSRF, uploads, webhooks, SSRF, backup security, concurrency, Graph scopes, HTTPS/proxy and remediation retest. |
| F04 | **Critical** | Real disaster-recovery objective not proved: only temporary-fixture restore, not real second-device recovery, offsite backup and operator alert drill. | `manage.py`; `ops_monitor.py`; `CLOSURE_PLAN_EXECUTION.md` | Perform encrypted off-device backup and second-device restore; document RPO/RTO; schedule/monitor backup jobs and verify on-call notification. |
| F05 | **High** | Microsoft 365 two-way sync has not been verified against a live tenant. | `m365_mirrors.py`; `m365_form_mirrors.py`; QA notes | Test dedicated SharePoint List and Excel table with unique keys, permissions, updates, conflict/offline/timeout cases and upload evidence. |
| F06 | **High** | Graph access token is supplied through `TASKAFDY_GRAPH_ACCESS_TOKEN`; automatic OAuth acquisition/renewal is not provided. | `m365_connector.py` (`graph_call`) | Add standards-based MSAL/OAuth flow and secure credential lifecycle, or operate a documented safe rotation process with expiry monitoring. |
| F07 | **High** | Excel simultaneous edits and remote-delete handling remain deliberately limited. Conflicts are recorded but no general conflict resolution workflow is present. | `m365_mirrors.py`; `m365_form_mirrors.py`; release notes | Add admin conflict-resolution view and audit trail; test ETag/concurrency safeguards; define explicit deletion/tombstone policy before enabling propagation. |
| F08 | **High** | Local read-only monitoring does not send alerts automatically; operations acceptance and incident ownership are not recorded. | `ops_monitor.py`; `ops_health.py` | Add OS scheduler + approved alert channel; rehearse failed backup/queue/sync and document incident owner and thresholds. |
| F09 | **High** | App-supplied SQLite integrity guards are not independent WORM/off-device audit retention. | `audit_integrity.py`; `workflow_engine.py` | For regulated/critical records, send signed append-only audit events to restricted off-device log storage, rotate keys and test tampering. |
| F10 | **Medium** | Static webpage collector cannot render JavaScript-authenticated pages; external DB integration limited to read-only SQLite. | `external_integrations.py` | Provide opt-in approved connectors (SQL Server, PostgreSQL, MySQL) and authorized browser-based collection with domain allowlists and PII controls. |
| F11 | **Medium** | Richer approval and survey analysis are not completed as full business modules: no general long-running human approval step inside workflows, dedicated anonymous survey scoring or unrestricted branch graph. | `workflow_engine.py` action types; `forms_engine.py` | Add business-case-defined approval queues, role-controlled survey reporting and branch-node validation with tests. |
| F12 | **Medium** | Custom pages use JSON-backed collections and the form builder uses versioned response records; unrestricted physical SQL table/column creation is intentionally not present. | `data_setup.py`; `forms_engine.py` | Keep logical collections by default; if physical DDL is necessary, design a separate migration service with schema backups and administrator review. |
| F13 | **Medium** | No browser-only offline record-edit queue when the local Python server is stopped. | `static/service-worker.js`; `OFFLINE_OPERATION_GUIDE.md` | Keep server-running offline as a supported mode, or explicitly scope a client-side encrypted edit/sync queue with conflict handling. |
| F14 | **Medium** | Retention controls are configurable but no automated retention enforcement/deletion schedule is established. | `data_setup.py`; UI retention setting | Agree retention policy and legal holds; implement auditable scheduled retention with safe deletion/archiving tests. |
| F15 | **Low (fixed in this package)** | Initial HTML title, PWA cache version and Quick Start documentation were behind the actual source release; in-app Help page absent. | Previous `static/index.html`, `static/service-worker.js`, `QUICK_START.md` | Updated title/cache, replaced Quick Start, added offline-friendly Help & Documentation navigation and detailed guides. |

## Fixes delivered in v5.1.2

1. Added **Help & Documentation** to the authenticated application navigation, with feature introductions, local setup, database backup, restore, upgrades and troubleshooting. No cloud dependency.
2. Added `APP_USER_MANUAL.md` and `DATABASE_INSTALL_BACKUP_GUIDE.md` for roles, pages, integration, startup, database configuration, backup/restore, and historical migration acceptance.
3. Aligned the HTML title, service-worker cache identifier, Quick Start and README to this documentation release.
4. Added checks for the integrated documentation and release metadata; retained the existing source modules and database schema.
5. Ran non-destructive migration and restore rehearsals on the two bundled legacy SQLite fixtures. **No live business data was handled.**

## Closure order and decision gates

**P0: Do not production-cutover until approved.** Owner supplies an authorized consistent database backup to be tested *locally*, and data owner validates historical records; complete second-device restoration; run native installed browser tests; commission independent security assessment.

**P1: Real integrations.** Configure a Microsoft 365 test tenant with least-privilege Graph permissions and test two-way List/Excel sync; document an access-token rotation/renewal plan, Excel concurrent edits, conflict handling and retry safety.

**P2: Operational reliability.** Configure encrypted backups/offsite retention, automatic scheduling, alert delivery and recovery drills. Assign an application owner, backup owner and incident escalation path.

**P3: Requested feature extensions.** Only after reliability and live acceptance, prioritize general human approvals, broader database connectors, advanced survey analytics, and browser-independent offline editing if business requirements justify them.

## Technical evidence and caveats

- `python -m unittest discover -s tests -q` exercises the shipped unit/regression suite; see `QA_V5_1_2.md` for results obtained during this review.
- `python acceptance_v51.py --database tests/fixtures/legacy_v43.sqlite3` and `... legacy_v49_sample.sqlite3` passed. See `HISTORICAL_DATABASE_ACCEPTANCE.md`.
- This review is not a full security penetration test, licensed accessibility audit or production load test.
- Production sign-off remains **open**. Source coverage, simulated Microsoft Graph tests and fixture migrations do not prove live-tenant or installed-device behavior.

### Useful documents

`APP_USER_MANUAL.md` · `DATABASE_INSTALL_BACKUP_GUIDE.md` · `HISTORICAL_DATABASE_ACCEPTANCE.md` · `QA_V5_1_2.md` · `SECURITY_REVIEW_SCOPE.md` · `CLOSURE_PLAN_EXECUTION.md`.
