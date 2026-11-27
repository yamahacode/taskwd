# TaskAFDY — Google Play preparation checklist

**Current state:** TaskAFDY Local is a self-hosted PWA, not a distributable Android app bundle. It has **not** been reviewed by Google Play and is **not guaranteed compliant**.

Before publishing an Android version:

1. Decide how Android users will access their data. `127.0.0.1` on a phone is the *phone*, not the PC hosting TaskAFDY. A distributed app will likely need a hosted HTTPS backend or a genuinely on-device backend and storage architecture.
2. Package the web UI using an appropriate maintained Android approach (such as a carefully reviewed Trusted Web Activity when the HTTPS origin and installability requirements are met, or a native/WebView shell with the necessary native functionality). Produce a signed Android App Bundle and test on current supported Android versions.
3. Provide accurate privacy disclosures, a production privacy policy, and any required Google Play Data safety declarations. Describe personal data you actually collect and where you store it. Review Google Play requirements at the time of submission.
4. Implement and document account and user-data deletion as needed for account-based apps; add appropriate in-app and web-based deletion pathways when applicable.
5. Add secure server-side controls appropriate to the actual deployment (HTTPS, login rate limiting, password recovery, backup/recovery, audit, abuse protection).
6. Ensure app icons, screenshots, contact/support information, store listing, permissions and target Android API compatibility meet the then-current Play Console requirements.
7. Test accessibility, resizing, offline/error behavior, invoice exports, and cross-device login/sync scenarios.

This checklist is guidance, not a current compliance certification. No third-party payment collection is implemented in this build.
