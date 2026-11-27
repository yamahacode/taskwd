# Configured SMTP delivery — TaskAFDY v4.0

## How it works

The Invoice → Send action attaches the generated invoice PDF to a text email.
It writes `sent_at` **only after the SMTP server accepts the email**; network,
authentication, TLS, or address failures return an error and keep `sent_at`
unchanged so the user can retry. SMTP acceptance is **not** proof of inbox
delivery, and this does not implement bounce or delivery-status tracking.

## Required environment variables

| Variable | Value |
|----------|-------|
| `TASKAFDY_SMTP_HOST` | Your mail provider's SMTP host |
| `TASKAFDY_SMTP_PORT` | Usually `465` (implicit TLS) or `587` (STARTTLS) |
| `TASKAFDY_SMTP_SECURITY` | `ssl` or `starttls` |
| `TASKAFDY_SMTP_FROM` | Authorized sender email address |
| `TASKAFDY_SMTP_USER` | Provider SMTP username, if required |
| `TASKAFDY_SMTP_PASSWORD` | Provider SMTP app-password/token, if required |

**Set before you launch the server. Never put credentials in code, source
control, screenshots, or support messages.** Use your provider's instructions
for account setup and authentication.

Windows PowerShell example (values are placeholders):
```powershell
$env:TASKAFDY_SMTP_HOST = 'smtp.example.com'
$env:TASKAFDY_SMTP_PORT = '587'
$env:TASKAFDY_SMTP_SECURITY = 'starttls'
$env:TASKAFDY_SMTP_FROM = 'billing@example.com'
$env:TASKAFDY_SMTP_USER = 'billing@example.com'
$env:TASKAFDY_SMTP_PASSWORD = 'your-app-password'
python launch.py
```

macOS/Linux example (substitute your real values):
```bash
export TASKAFDY_SMTP_HOST='smtp.example.com'
export TASKAFDY_SMTP_PORT='465'
export TASKAFDY_SMTP_SECURITY='ssl'
export TASKAFDY_SMTP_FROM='billing@example.com'
export TASKAFDY_SMTP_USER='billing@example.com'
export TASKAFDY_SMTP_PASSWORD='your-app-password'
python3 launch.py
```

## Verification

- **Automated:** a real local loopback SMTP collector accepted a MIME message
  with an invoice PDF, and TaskAFDY recorded its accepted timestamp.
- **Automated failure path:** refused connection or invalid port returned
  an appropriate error and did not mark the invoice sent.
- **TLS:** SSL and STARTTLS use the Python default verified certificate context.
- **Still required at your own provider:** send a test invoice to an inbox you
  control; verify authentication, certificate trust, spam folder, attachments,
  and provider delivery logs. Those credentials and live network access are
  not available in this build environment.

`TASKAFDY_SMTP_SECURITY=plain` is permitted **only** for a local test server
with hostname `127.0.0.1`, `localhost`, or `::1`; authentication is disabled
in this mode. Never use plaintext SMTP on a network.
