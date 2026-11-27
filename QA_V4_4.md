# v4.4 verification checklist

**149 automated tests passed, 0 failed (final regression run).**

- [x] Original v4.3 code extracted and extended (not rebuilt).
- [x] Admin Data Setup CRUD and archival tests.
- [x] Workspace scope, authentication and CSRF middleware inherited and regression tested.
- [x] Child output mapping test.
- [x] Owner/author separation in draft approval test.
- [x] Durable job lease-recovery and published-version pinning test.
- [x] SharePoint List export and Excel table append with mocked Graph.
- [x] SharePoint permission error/outbox retention with mocked Graph.
- [x] v4.3 SQLite fixture migration and backup/restore test.
- [x] JavaScript syntax checks; Dockerfile dependencies and PWA version updated.
- [ ] Real Microsoft tenant and workbook/list permission testing: requires valid delegated token.
- [ ] Bidirectional synchronization, conflict management, and remote exactly-once delivery.
- [ ] Browser E2E: browser test host blocked localhost requests by administrator.
- [ ] Production-grade immutable/external audit ledger and third-party penetration test.
- [ ] Live legacy database migration: real customer data not included in attached source.
- [ ] Long-running workflow process persistence beyond queued job execution.

Run the automated suite from the project root:
`python -m unittest discover -s tests -q`.

The project is a **staging-quality implementation** with known outstanding integration and production certification gaps.
