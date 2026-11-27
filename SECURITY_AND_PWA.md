# Security and PWA deployment checklist — v4.0

## Tested safeguards

- Local launcher binds `127.0.0.1` by default; Docker Compose exposes
  `127.0.0.1:8000:8000` by default.
- Server rejects unexpected `Host` headers. If you intentionally enable
  local-network access, set `TASKAFDY_ALLOWED_HOSTS` to the specific LAN IPs
  or hostnames you will serve, and use a firewall and trusted HTTPS.
- Passwords are hashed and salted (PBKDF2-HMAC-SHA256); sessions use an
  HttpOnly SameSite=Lax cookie and a per-session anti-CSRF token.
- Per-workspace role checks and record isolation are enforced by the backend.
- Local authentication failures are throttled; invalid dates, unsafe form
  mappings, cross-workspace access and unauthorized team operations are blocked.
- Security response headers include CSP, X-Content-Type-Options,
  X-Frame-Options, Referrer-Policy, and Permissions-Policy.
- For **trusted HTTPS proxy** environments only, set
  `TASKAFDY_TRUST_HTTPS_PROXY=1`; then cookies add Secure and the app adds HSTS.
  Don't set this flag when serving plain HTTP.
- Private API responses, invoices, form attachments are not cached by the
  service worker; only the app shell is cached for basic offline startup.
- SMTP connection errors do not mark invoices as sent; TLS certificate
  verification uses Python’s default system trust.

**Do not publicly expose the raw Python server.** For remote access, deploy
behind a maintained HTTPS reverse proxy, firewall, backup policy, and
continuous security monitoring. This package has not passed an independent
penetration test or infrastructure security review.

## PWA assets

`static/manifest.webmanifest` uses standalone display, 192x192 and 512x512
local PNG icons, a scoped start URL, and ASML-inspired blue `#009FE3`.
`static/service-worker.js` caches only the public app shell.
Desktop `http://localhost` is treated as a secure context by modern browsers,
but phones accessing `http://192.168.x.x` are **not** generally eligible
for secure service-worker installation.

### Device acceptance checklist (must be run on real hardware)

1. Put the computer and device on the same trusted Wi-Fi network.
2. Use a LAN address explicitly allowed by `TASKAFDY_ALLOWED_HOSTS`.
3. Put a reverse proxy with a **trusted HTTPS certificate** in front of the
   local app; the certificate must be trusted by the device and use a matching
   DNS name. Configure allowed hostnames appropriately and test proxy headers.
4. On Android Chrome, visit the HTTPS URL and verify **Install app**,
   home-screen icon, launch in standalone display, orientation/safe areas,
   screen-reader labels (TalkBack), and navigation to the Automation Builder.
5. On iOS Safari, verify **Add to Home Screen** availability, startup,
   bottom safe-area padding, keyboard handling, forms, and VoiceOver.
6. Test Wi-Fi loss while opening a previously cached shell. The app is **not
   an offline write queue**: changes and submissions require reaching the
   local server.
7. Confirm forms, file attachments, task flows, notifications (if configured),
   PDF downloads and email handoff on a **real device**.
8. Verify the app is not publicly reachable from the internet, and that
   a recovered backup restores the latest critical records.

These are **required operator tests**, not certifications performed by this
release. There is no Android APK/AAB or App Store package in the ZIP.
Google Play requirements, disclosures, account deletion, and policy review
must be assessed separately before publication.

## Accessibility review

The responsive browser audit covered 16 main views at 360, 390, 430, 768,
1024 and 1440px without horizontal page overflow or JavaScript errors.
Mobile primary controls target ~44px minimum, CSS `:focus-visible` outlines
are provided, and reduced-motion preferences are respected. This is **not
a WCAG 2.2 conformance claim**; physical-device TalkBack/VoiceOver, color
contrast automation, keyboard-only, and user testing remain gates.
