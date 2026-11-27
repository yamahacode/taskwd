# TaskAFDY Studio v5.1.2 — Audit & Documentation Release

This release is focused on **review, operational usability and documentation**, not a complete implementation of every outstanding advanced feature.

### Delivered
- Authenticated in-app **Help & Documentation** page linked from the main navigation.
- Full feature inventory with evidence-based gaps, priorities and proposed solutions.
- Updated Quick Start and detailed installation, database location, backup/restore, migration and offline operations guide.
- Two legacy fixture migration-and-recovery rehearsals; both passed without original-row mismatches.
- Version-correct browser title and service-worker cache key, plus documentation tests.

### Not included
- Actual historical business database migration acceptance (no production database supplied).
- Real Microsoft 365 tenant validation, automatic Graph OAuth renewal, complete Excel concurrency policy.
- Native target-device/browser certification or independent security assessment.
- Automatic off-device encrypted backups/alert delivery or second-device recovery sign-off.

### Upgrade
Source/db schema unchanged. Install in a separate folder and preserve previous install. Never restore onto a running TaskAFDY server; use `DATABASE_INSTALL_BACKUP_GUIDE.md`.

### Sign-off
**Staging only.** Approval must be based on real database provenance and sampled records, tested backup recovery, live provider testing, installed-browser acceptance, and an independent security assessment.
