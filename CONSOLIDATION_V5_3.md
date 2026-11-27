# TaskAFDY Studio v5.3 — Consolidation (staging)

## Purpose
This is a non-production consolidated candidate combining the **v5.2.2**
compact/Apollo UI and accessibility baseline with the **v5.2 Microsoft 365**
OAuth implementation. The older archives are retained separately; no
historical operational business database or credentials are included.

## Source provenance and reconciliation
- UI, application routes, workflow engine, form engine, database modules, icons,
  browser/desktop/mobile fixes: `TaskAFDY-Studio-v5.2.2-Alignment-Audit.zip`.
- OAuth acquisition, renewal, device enrollment, read-only probe, OAuth tests
  and Microsoft 365 documentation: `TaskAFDY-Studio-v5.2-M365-Assurance.zip`.
- `server.py`, `m365_connector.py`, `static/app.js`, `Dockerfile` use a
  **targeted integration**, retaining newer v5.2.2 changes. No old server,
  frontend bundle or schema was copied wholesale over the newer version.
- v1–v5.1.2 runtime module presence was checked against the v5.2.2 file
  inventory. Historical UI preview images are omitted from the runtime package.
- No changes were made to SQLite schema or migrations. Existing data stays
  in the original installation and must be backed up separately.

## Operating instructions
- Extract the whole ZIP to a new directory. Do not overlay a live installation.
- Use Python 3.10+ and run `start-windows.bat`, `sh start-mac-linux.sh`, or
  `python launch.py` (on Windows `py -3 launch.py`).
- Core local features require **no** Microsoft configuration. OAuth is **opt-in**.
- Read `M365_AUTH_SETUP_V5_2.md` before configuring a tenant. Run
  `python m365_auth.py status` for redacted status; delegated login is
  performed locally with `python m365_auth.py login`.
- Read `DATABASE_INSTALL_BACKUP_GUIDE.md`, preserve any existing business
  database/attachments outside source ZIP, and rehearse upgrades on a copy.

## Acceptance and known constraints
This release is **staging only**. Automated tests do not establish real
Microsoft tenant write/read compatibility, installed-device accessibility,
penetration security, historical business database migration, backup custody
or production authorization. Existing closure gates remain open until evidenced.
See `V5_2_FULL_APP_AUDIT.md`, `ALIGNMENT_AUDIT_V5_2_2.md` and
`M365_LIVE_ACCEPTANCE_V5_2.md`.

## Verification
`python -m unittest discover -s tests -q`

`python -m compileall -q .`

For browser tests, see `QA_V5_2_2.md`; browser test dependencies
and a compatible local Chromium install may be required.
