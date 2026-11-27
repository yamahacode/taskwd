# Independent TaskAFDY security assessment — required scope

This document is a **test scope for an independent assessor**, not a security certificate.

**Environment:** Isolated v5.1.1 staging deployment with synthetic user accounts and data. The local server must not be exposed to the internet during uncontrolled testing. Record the OS, Python/runtime versions, network/proxy configuration and deployment topology.

## Minimum tests
- Authentication: session expiry, password security, account enumeration, privileged sign-in, default credentials and login abuse.
- Authorization: owner/admin/member/viewer and workspace isolation across Tasks, Forms, historical submissions, custom pages/collections, workflows, Data Setup and Graph configuration.
- CSRF, cookies, CORS, host-header validation, redirects, injection/XSS, security headers and server-side input limits.
- File uploads/downloads, content-type handling, attachment retention and data exfiltration risks.
- Incoming webhook secret protection, replay/idempotency, rate limiting, request-size bounds and token rotation.
- Outgoing webhooks, URL allowlists, DNS rebinding/SSRF, Graph redirect/token leakage and confidential error reporting.
- Workflow execution/action validation, circular references, approval bypass, queue interruption/retry/deduplication, audit ledger mutability and malicious SQLite file modifications.
- Form submission revision permissions and remote synchronization conflict/duplicate/race behavior.
- Data-at-rest encryption, backup/restore access, secure deletion policies, logging retention and local PWA cache of private responses.
- HTTPS/reverse-proxy controls for remotely accessible installations, OS permissions, process isolation and patch/update procedures.
- Dependency vulnerability inventory, denial of service, concurrent writes, disk exhaustion and recovery after forced termination.

## Deliverables
A dated signed report with scope and environment, reproduction steps, severity, affected versions, evidence, remediation owners, retests and remaining risk acceptance. No production sign-off while critical/high vulnerabilities remain unaddressed.

**Known boundaries to check explicitly:** SQLite audit triggers cannot stop a privileged file administrator; Graph token renewal is manual; Excel concurrent remote changes are not fully protected; the local app requires its Python server to remain running.
