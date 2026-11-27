# TaskAFDY F05/F06 — Live Microsoft 365 Acceptance Matrix

**Never use production employee records as test data.** Use an authorized tenant, separate SharePoint List and Excel table with the required `TaskAFDYKey` key/column, a private staging database, and explicit tenant-admin permission.

This runbook is an *acceptance procedure*. Its presence does not mean any external test has run.

| Case | Procedure | Evidence and acceptance |
|---|---|---|
| M01 — Authorization | Verify supported OAuth mode, tenant consent, least-privilege scopes and authenticated test identity | Admin-approved redacted permission listing; no token values |
| M02 — List local→remote | Create a Data Setup record, sync, inspect the new SharePoint List item | One item, correct `TaskAFDYKey` and field mappings |
| M03 — List remote→local | Edit a field in the List and sync | Local value updated, stable link, no duplicates |
| M04 — Excel local→remote | Add a Data Setup record and sync to a dedicated Excel table | One keyed row; workbook columns match mapping |
| M05 — Excel remote→local | Edit a table row directly, then sync | Correct local change, stable ID |
| M06 — Form submissions | Submit a test form, sync to List/Excel, edit remotely, sync again | Original answers unchanged; imported edit represented as a revision; no duplicate workflow |
| M07 — Concurrent edits | Change the same field locally and remotely before running sync | Conflict recorded; neither side silently overwritten |
| M08 — Excel race | Simultaneously edit a row while the sync worker updates it | Conflict or safe retry, no lost update (currently not proven) |
| M09 — Connectivity | Disconnect internet, queue writes, reconnect, sync | No local data loss, work resumes without duplicates |
| M10 — Permissions/expiry | Remove Graph permission or let token expire, attempt sync, restore access | Sanitized failure, correct retry behavior; no secret logged |
| M11 — OAuth renewal | Expire access token, force refresh, repeat authorized List/Excel operations | Works with new token and no user token paste |
| M12 — Remote deletion | Delete a remote test record, run sync | Local data remains; conflict/manual deletion policy applies |
| M13 — Restart | Restart local Python server during queued work, reconnect and sync | No duplicate tasks/submissions, correct execution logs |
| M14 — Scale | Sync a representative number of rows and retry a 429/5xx response | Within documented 500-row cap or documented limit; no data corruption |
| M15 — Independent review | Data owner/integration admin review redacted evidence and known limitations | Dated approval/rejection with findings addressed or accepted |

The read-only `m365_live_probe.py` may support M01 by verifying Graph GET connectivity; it cannot execute M02–M15. Do not approve F05 or F06 unless all agreed cases are completed with the actual intended tenant.

**Record per case:** case ID, date/time, OS, app version, list/table test resource identifiers in restricted evidence only, result, redacted screenshot/log, finding, reviewer and approval decision.

**Current status:** F05 open (no live tenant access); F06 OAuth code implemented and tested offline, but live token/consent/renewal remains unverified. Production deployment not signed off.
