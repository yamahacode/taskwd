# TaskAFDY Studio v4.7.1 — Offline Operation Guide

## What 'offline' means

TaskAFDY's **core application runs without internet access** on the computer hosting it.
Start the Python launcher and open `http://127.0.0.1:8000` (or the port printed by
the launcher). Authentication, Work Items, tasks, forms, workflows, Data Setup,
local PDF exports and SQLite persistence use the local process and do not depend
on an outside cloud provider.

**The local Python server must remain running.** Installing a PWA caches
the application shell, not its database or API responses. If the server stops,
the cached interface may still open but it cannot display or submit business
records. v4.7.1 now shows a clear 'Start TaskAFDY on this computer' message and
a 'Retry local connection' action instead of a misleading sign-in form.

## Features that require external connectivity when used

- SharePoint Lists / Excel in SharePoint and Microsoft Graph.
- Outgoing webhooks to internet destinations and incoming webhooks sent from
  remote applications (the latter need a reachable HTTPS endpoint).
- External JSON/API and remote HTML table imports; any remote autofill based on
  refreshable source data will remain at its last successfully imported copy.
- SMTP email delivery.
- Any remote client accessing TaskAFDY across a network.

When internet access is unavailable, core local work can continue. External
delivery jobs or imports may fail or be retried later according to their configured
policies. **Do not assume every expired or exhausted job will eventually succeed:**
review delivery histories and retry failures as appropriate.

## Recommended start and recovery

1. Install Python 3.10+ *before* going offline.
2. Extract this package into a writable directory, not directly inside a ZIP.
3. Keep `data/taskafdy.sqlite3` in a persistent location. When upgrading,
   stop the old app, back up its database, then test with a copy.
4. Launch with `start-windows.bat`, `Start TaskAFDY.command` or
   `sh start-mac-linux.sh` and leave the terminal/server running.
5. Open the URL displayed by the launcher. You can disconnect from the
   internet, but don't close the local server.
6. If you see 'Start TaskAFDY on this computer', restart the launcher and
   click 'Retry local connection'.
7. Back up the SQLite database regularly using `manage.py backup`. Store
   additional encrypted copies on a separate drive and verify restoration.

## Verification conducted on the packaged source

- All Python unittest tests, including offline-specific restart/persistence checks.
- The local API's health endpoint, authentication and a persisted task after
  restarting the Python server with no external integrations configured.
- Browser UI rendering of the new server-unavailable notice in headless Chromium
  via a document-level harness (the environment blocks direct Chromium visits
  to `localhost`).
- Local front-end assets and a service worker that excludes private API data
  from its cache.
- JavaScript syntax validation and ZIP archive integrity.

## Limitations and remaining test gates

- Full browser navigation to the live local server is restricted by the test
  environment and has not been certified. Test the app in a normal browser on
  the actual installation computer before production use.
- The PWA cannot read/write business records **with the local Python server
  stopped**; it does not offer a separate browser-only offline database.
- Remote SharePoint/webhook/API behavior cannot be validated here without
  real, approved endpoints and credentials.
- Operating-system-specific launcher and file-permission behavior should be
  tested on the actual Windows/macOS/Linux target system.
