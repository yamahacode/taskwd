# TaskAFDY v5.1.2 — Historical Database Acceptance Evidence

**Acceptance state: PARTIAL — legacy fixtures passed; actual historical business database NOT accepted.**  
**Date:** 18 November 2026  
**Source inspected:** `TaskAFDY-Studio-v5.1.1-Closure-Assurance.zip` and the original v4.1 source archive. Neither archive contains a live business database. This package contains only synthetic fixtures under `tests/fixtures/`.

## Executed migration/restore checks

Command used for each fixture:
```bash
python acceptance_v51.py --database tests/fixtures/legacy_v43.sqlite3
python acceptance_v51.py --database tests/fixtures/legacy_v49_sample.sqlite3
```

| Evidence | Legacy v4.3 fixture | Legacy v4.9 fixture |
|---|---|---|
| Acceptance script return code | 0 | 0 |
| Source tables | 23 | 39 |
| Source rows across tables | 4 | 7 |
| Tables after additive migration | 50 | 50 |
| Original row comparison | No mismatches | No mismatches |
| Pre-upgrade backup restored | Yes | Yes |
| Restored row comparison | No mismatches | No mismatches |
| SQLite/audit integrity | Passed | Passed |
| **Represents your live database?** | **No** | **No** |

The source database files were read as inputs; the migration and recovery tests ran using temporary copies. Backup/restore was tested against disposable destinations. A sample fixture passing does not establish acceptance of real employee responses, attachments, client records or invoices.

## Blockers to actual historical acceptance

1. **Owner-authorized production backup** not supplied. The ZIP contains no source business data, so real counts, attached files, actual schema drift, and confidential historical records cannot be checked.
2. **Data-owner review** is required for representative legacy Work Items, invoices, forms, submissions, corrections, uploads and workflow versions.
3. **Second-device restore** must be performed and documented to establish real disaster recovery.
4. **Installed-browser verification** and application-user sign-off remain outstanding.
5. Production sign-off additionally requires live tenant integration and independent security review.

## Safe acceptance steps using the real backup

**Do not upload unredacted employee submissions or integration credentials into a chat.** Run the verification utilities locally on a copy of a consistent backup.

1. In the old installation, create a verified SQLite online backup. Store a second encrypted copy outside the computer.
2. Extract the current staging package to a separate folder.
3. Run:
   ```bash
   python acceptance_v51.py --database /private/path/to/your-original-backup.sqlite3 --report historical-migration.json
   python closure_verify.py --database /private/path/to/your-original-backup.sqlite3 --backup-directory /private/backup-directory --report closure-status.json
   ```
4. Review results: `database_acceptance_passed:true` means **technical migration/recovery checks passed on that supplied backup**. It does not mean owner approval or production sign-off. `closure_verify.py` intentionally keeps `production_signoff:false`.
5. In an isolated staging installation, point `TASKAFDY_DB` at a **different copy** of the same source backup and let TaskAFDY initialize its schema. Compare historical records and file downloads with the original installation.
6. Restore the pre-upgrade backup on a second device; verify the same business records, attachments, and historical workflow versions.
7. Record the backup SHA-256, run date, source version, database owner, exceptions, and signed approval. Never share a file path containing credentials.

### Required real-data evidence checklist

- [ ] Authorized backup provenance and recorded SHA-256
- [ ] Verified backup (SQLite integrity and foreign keys)
- [ ] Original row counts and preserved historical records
- [ ] Representative old form submissions and attached files opened
- [ ] Old client/invoice records and generated invoice PDFs reviewed
- [ ] Workflow versions, approval history and execution logs inspected
- [ ] Pre-upgrade backup restored on a second isolated device
- [ ] Installed browser and access roles checked
- [ ] Data owner approved migration and recovery evidence
- [ ] Separate production deployment authority signed release

**Conclusion:** Technical acceptance is demonstrated on two small synthetic fixtures only. Your historical business database cannot be marked complete until an authorized backup is checked and a data owner signs the actual-record review.
