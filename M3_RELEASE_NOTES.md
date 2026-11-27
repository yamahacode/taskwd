# M3 Staging Release Notes

- Visual step configuration in Processes: add, remove, reorder, assign, route, bind forms and field-map without editing JSON.
- Binding records an exact published form version and cannot cross workspaces.
- Runtime requires and audits pinned form submissions before a bound step can advance.
- Form answers map to process conditions; conflicting manual overrides fail.
- Version-safe file uploads, idempotent form submissions and deletion protection added.
- Historical pinned form submissions are retained locally; external form-triggered workflows and M365 sync are deferred when the live form version has changed, to prevent incompatible mappings.
- Published process versions, previous submission snapshots, and running instance definitions remain intact.
- SQLite migration is additive: `process_form_submissions` is the only new application table.
- M1/M2 tests retained. Existing forms and standalone task/automation behavior remain unchanged.
- **Staging only:** Browser/operator UAT and live tenant verification still outstanding.

See `M3_PROCESS_STUDIO.md` for contract, verification, limitations and operator walkthrough.
