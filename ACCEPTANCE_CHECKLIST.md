# TaskAFDY — Final acceptance checklist

Perform on the actual installation computer. Use a *copy* of live data in a
separate staging directory. Never share integration passwords in a chat.

## 1. Browser and offline checks
- [ ] Run `python tests/browser_native_acceptance_v481.py` using a temporary DB.
- [ ] Confirm Work Board, Form Builder and Workflow Builder drag/drop in a normal browser.
- [ ] Create a Form, submit a response and confirm the response and workflow job.
- [ ] Test file attachments, PDF downloads, role-specific admin screens.
- [ ] Restart the local server while disconnected from internet and confirm saved records.
- [ ] Confirm external integrations fail/retry gracefully when internet is disabled.

## 2. Real database migration/rollback
- [ ] Stop the running old server.
- [ ] Verify and encrypt an independent pre-upgrade SQLite backup.
- [ ] Run `python verify_upgrade.py --database /path/to/your/backup.sqlite3`.
- [ ] Confirm `ok: true`, `restored_from_pre_upgrade_backup: true`, no mismatches.
- [ ] Stage the app using a SECOND copy, inspect historical submissions/invoices/workflows.
- [ ] Test restoring the original backup into a clean staging install.
- [ ] Never overwrite your currently working installation until acceptance is signed off.

## 3. Security acceptance
- [ ] Verify admin/member/viewer access on a real browser.
- [ ] Confirm HTTPS/reverse proxy before allowing remote webhook traffic.
- [ ] Review secrets/token rotation, backup access and sensitive employee data.
- [ ] Test simultaneous form submissions and task updates for duplicate actions.
- [ ] Confirm off-device encrypted backups and rollback recovery.
- [ ] Obtain independent authorized security assessment before public production exposure.

## Note
A pass in a Chromium test bridge or automated unit tests does not substitute for
the target-device checks above.
