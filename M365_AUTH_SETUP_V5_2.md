# TaskAFDY v5.2 — Microsoft 365 Authentication Setup

> **Status:** The authentication implementation is exercised by offline tests. Real tenant consent, OAuth enrollment, Excel permissions, and renewal after actual expiry have **not** been verified in Microsoft 365. F06 requires live acceptance before closure.

## What changed

TaskAFDY retains the original `TASKAFDY_GRAPH_ACCESS_TOKEN` option for backward compatibility. It also supports automatic OAuth access-token acquisition/renewal through `m365_auth.py`. Tokens and refresh-token files are not stored in the TaskAFDY SQLite database or exposed in the admin APIs. Each Graph call still uses the fixed Graph origin and rejects redirects.

**Choose one mode** on the *application server*, not in the browser:

| Mode | Environment | Used for |
|---|---|---|
| `legacy` | `TASKAFDY_GRAPH_AUTH_MODE=legacy`, `TASKAFDY_GRAPH_ACCESS_TOKEN` | Existing manual delegated token; expires unless replaced |
| `client_credentials` | Tenant GUID, app/client GUID, client secret | App-only SharePoint List access; automatic new access tokens as they expire |
| `delegated` | Tenant GUID, client GUID, scopes, private token-cache path | Delegated SharePoint Lists **and Excel workbook** APIs; device login once, automatic refresh afterward |

**Important:** Excel workbook endpoints generally require delegated Graph permission support, so TaskAFDY rejects `client_credentials` mode for `/workbook/` endpoints rather than attempting an unsupported write. Verify the supported permissions in the tenant's Microsoft Graph documentation and obtain administrator consent as needed.

## Microsoft Entra setup

Use a dedicated Microsoft Entra app registration in an organization-owned tenant. Record its **tenant ID** and **application (client) ID** as GUIDs. Assign the minimum approved Graph permissions for the target SharePoint sites, lists, and Excel workbooks. Obtain any required tenant administrator consent. Avoid using production employee data for first integration tests.

### Option A — App-only SharePoint Lists

On a local shell in the app server environment, configure:

```bash
export TASKAFDY_GRAPH_AUTH_MODE=client_credentials
export TASKAFDY_GRAPH_TENANT_ID=<your-tenant-guid>
export TASKAFDY_GRAPH_CLIENT_ID=<your-app-guid>
# Supply TASKAFDY_GRAPH_CLIENT_SECRET through a protected secret manager / process environment.
python m365_auth.py status
```

The app requests tokens at the fixed Microsoft identity endpoint with OAuth2 `client_credentials` and the Graph `.default` application permissions. Tokens are cached in server memory and replaced before expiry; no refresh token is required. **Do not use this mode for Excel workbook endpoints.** Store and rotate any client secret securely and do not commit it to project files.

### Option B — Delegated OAuth for SharePoint Lists and Excel

Configure a public-client/device-code-compatible Microsoft Entra app as approved by your tenant administrator, with approved *delegated* permissions and `offline_access`:

```bash
export TASKAFDY_GRAPH_AUTH_MODE=delegated
export TASKAFDY_GRAPH_TENANT_ID=<your-tenant-guid>
export TASKAFDY_GRAPH_CLIENT_ID=<your-app-guid>
export TASKAFDY_GRAPH_SCOPES='offline_access User.Read Files.ReadWrite'
export TASKAFDY_GRAPH_TOKEN_FILE='/absolute/private/credentials/taskafdy-graph-refresh.json'
python m365_auth.py login
```

`login` displays Microsoft's device-login address and a short user code. Complete sign-in in your browser with an authorized account. The long-lived refresh token is saved to the private file, **not printed**, and is automatically exchanged for fresh access tokens on subsequent requests. Any rotated refresh token is saved by atomic file replacement. On Linux/macOS its permissions must be owner-only (`chmod 600`) and it must belong to the server user. On Windows, restrict NTFS ACLs to the service account and administrators and use device encryption.

**Do not store the token file inside the extracted app, a source repository, a public folder, or a backed-up location accessible to untrusted users.** For containers, mount a separate persistent, access-restricted directory for the token file; the stock `compose.yaml` only persists application data. Consider an OS-backed secret vault in a managed production deployment.

Use the least-privilege scopes appropriate to your tenant; the example above may need additional approved scopes for SharePoint Lists. Use the `TASKAFDY_GRAPH_SCOPES` environment variable to record the exact approved scope set. Device sign-in must be repeated if the refresh token is revoked or expired.

### Option C — Legacy manual token

For existing staging installations only, continue providing `TASKAFDY_GRAPH_ACCESS_TOKEN` and optionally `TASKAFDY_GRAPH_AUTH_MODE=legacy`. This mode **does not** auto-renew. Remove legacy token variables when switching modes to avoid operator confusion.

## Check configuration without displaying secrets

```bash
python m365_auth.py status
```

The status output shows only mode, configuration state, and whether the chosen mode is eligible for Excel workbook authentication (not whether permissions have been approved). Do not paste token files, authorization codes, access tokens, or secrets into issue trackers or chat.

From the Admin → Data Setup SharePoint/Excel section, TaskAFDY reports the configured mode and whether server-side credentials are available. Credentials are not returned.

## Read-only live connectivity probe (optional)

Run this **only after your administrator authorizes testing** against a dedicated test List/Excel table:

```bash
python m365_live_probe.py --site-id <site-id> --list-id <list-id> \
    --report private-acceptance/list-probe.json

python m365_live_probe.py --drive-id <drive-id> --item-id <workbook-item-id> \
    --table-name <table-name> --report private-acceptance/excel-probe.json
```

The probe performs GET requests only, and its JSON report contains no remote item payloads. **A read-only probe does not close F05**: two-way create/update/conflict/offline/retry tests must still be performed and signed off.

## Failure handling

- Invalid tenant/app GUIDs: configuration fails before network use.
- Missing delegated token-cache file: TaskAFDY requires a new `login` enrollment.
- Unauthorized Graph response: the app returns a sanitized error; verify roles, permissions and consent, never log token contents.
- Network offline: queued jobs and local data remain; retry when connectivity returns.
- Excel use with app-only token: rejected with a clear delegated-authentication requirement.
- Key or credential rotation: use the identity provider's standard rotation process; confirm the test tenant still syncs after rotation.

## Live F06 closure criteria

1. Verify delegated device login and that the local cache file is restricted and does not enter database backups.
2. Verify SharePoint and Excel sync against authorized test resources, using the intended identity and minimum scopes.
3. Test token expiry/renewal using a real expired access token (not only the mocked tests), then verify writes succeed again.
4. Revoke consent or refresh token; confirm a safe error, zero credential leakage and successful controlled re-enrollment.
5. Record an operator, administrator review, environment, date, redacted logs and results.

Until these pass, **F06 is implementation-ready, not production-accepted**.
