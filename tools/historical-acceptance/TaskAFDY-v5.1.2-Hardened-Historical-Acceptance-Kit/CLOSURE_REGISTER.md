# TaskAFDY v5.1.2 — F01–F14 Closure Register

**Production approval: NOT GRANTED.** Baseline source: `FULL_APP_AUDIT_V5_1_2.md`. All 14 findings below remain open until evidence is reviewed by the named authority; code and fixture tests are not closure evidence for real systems.

| ID | Priority | Finding | Evidence required | Approver |
|---|---|---|---|---|
| F01 | Critical | Historical database migration and content preservation | Real database backup, acceptance JSON, signed sampling and source hash | Data owner |
| F02 | Critical | Installed browser and OS acceptance | Native browser JSON, manual signed device matrix and screenshots | App owner |
| F03 | Critical | Independent production security assessment | Signed assessment, issues and remediation retest report | Security assessor |
| F04 | Critical | Disaster recovery and off-device restore | Second-device recovery log, checksums, restoration and alert receipts | Backup and operations owner |
| F05 | High | Live Microsoft 365 synchronization | Redacted Graph test cases, destination IDs, conflict and retry logs | Microsoft 365 administrator |
| F06 | High | Graph token lifecycle | Token lifecycle specification, scoped permissions and successful expiry/rotation evidence | Integration/security owner |
| F07 | High | Remote conflict and delete policy | Conflict-resolution tests and signed deletion policy | Integration owner |
| F08 | High | Operational alert delivery and ownership | Scheduler config, recipient receipt, incident owner and drill results | Operations owner |
| F09 | High | Independent audit retention | Retention config, signed log event and tamper alert result | Security/data governance owner |
| F10 | Medium | External data collector and connectors | Business need decision, connector validation or limitation acceptance | Product/integration owner |
| F11 | Medium | Human approvals and survey analytics | Requirements, role and approval tests or signed deferment | Product/workflow owner |
| F12 | Medium | Physical SQL schema management | Architecture decision record and any migration tests | Data owner |
| F13 | Medium | Browser editing when local server stops | Offline support decision and device test results | App owner |
| F14 | Medium | Automated retention and legal holds | Retention/hold policy, deletion tests, approved controls | Data protection owner |

## Evidence handling

Store sensitive reports on an encrypted private device. Share only redacted acceptance summaries. Record: finding ID, test procedure, test date, environment/device, input backup hash (where relevant), observable result, defects, remediation retest, evidence location/hash and named owner approval. A report file being present does **not** prove the test passed. An approver must inspect underlying evidence.

## Closure decisions

For F10–F13, an explicitly documented, owner-approved limitation or deferral may be acceptable if business and security impact is assessed; it must not be misrepresented as implemented functionality. Critical findings F01–F04 cannot be closed by deferring real verification. F05–F09 must have live and operational evidence or remain open.
