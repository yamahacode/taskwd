# TaskAFDY Studio v5.2.2 — Alignment QA
A presentation-only patch to v5.2.1.

- Fixed invisible Apollo search icon on small screens.
- Added explicit accessible search label.
- Added current-page feedback for dynamically created pages.
- Prevented hidden mobile navigation controls receiving keyboard focus; added menu expanded-state signalling.
- Updated PWA asset cache identifier to v5.2.2.
- Added responsive sweep and static regression tests and an alignment audit report.

**Compatibility:** No SQLite migration, server-side API change, new runtime dependency, or external asset.
**Deployment:** Install in a separate staging folder. Preserve original database and attachments. Device acceptance and existing production gates remain open.
