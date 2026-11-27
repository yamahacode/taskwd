# v4.7.1 — Local/Offline Reliability Update

Based on v4.7. No existing database tables or business data have been
removed or migrated in this small interface update.

Changes:
1. Clear local server unavailable screen, with retry, if browser assets load
   but the Python server cannot be reached.
2. No misleading browser online-event message.
3. Updated PWA shell cache revision.
4. New regression tests for local assets, offline warning and SQLite record
   persistence across a server restart.
5. Offline operation guide and QA report.

**Important:** Internet can be disconnected while the local TaskAFDY server is
running. This is not a browser-only/offline-first data engine; if the server
stops, records cannot be read or written until it is restarted.

See OFFLINE_OPERATION_GUIDE.md and QA_OFFLINE_V471.md.
