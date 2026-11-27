# Superseded Apollo source gate

**Status:** Resolved for the user-provided Apollo UI ZIP in v5.2.1.
Read [APOLLO_VERIFIED_REVIEW.md](APOLLO_VERIFIED_REVIEW.md) for confirmed licence,
framework, and component details. The earlier caution below is kept as historical
design-stage context, not as the current state.

---

# Apollo UI Source and Reuse Gate — OPEN

Upstream requested repository: `https://github.com/UiPath/apollo-ui.git`.

## Verified from available materials
TaskAFDY v5.1.2 uses vanilla JavaScript, HTML, CSS, and a Python/SQLite backend.
Its locally bundled components include buttons, fields, tables, modals, navigation,
Work Board, Workflow Builder, Form Builder, and Data Setup. TaskAFDY's CSS has
light/dark variables and compact 2–4 px radius styling.

## Not verified
The actual Apollo UI repository was not available for direct inspection.
Therefore this review cannot verify:
- Apollo's `LICENSE` and attribution or other legal obligations.
- The published component inventory, demos or supported accessibility behaviors.
- Its package manifests, runtime framework, peer dependencies or build requirements.
- Whether specific icons, fonts or assets have separate licences.

## Decision
**No upstream Apollo code, icons, CSS, fonts or packages have been imported.**
The delivered improvements are independently authored using TaskAFDY's own patterns.

## Component comparison and local recommendations
| TaskAFDY area | Existing local controls | Recommended adoption policy |
|---|---|---|
| Global actions | `.btn`, `.icon-action` | Continue local component styles; examine Apollo button states after source verification |
| Field controls | inputs, selects, form validations | Local validation/focus standards; compare Apollo only after license/accessibility check |
| Tables | Work Item / invoice / settings rows | Standardize local overflow, row actions and tabular numbers |
| Dialogs and alerts | `.modal`, `.toast` | Consistent overlay, width, focus and error treatment |
| Workflow Builder | `.wf-step-panel`, workflow canvas | Keep current drag logic; evaluate visual patterns only |
| Form Builder | `.fb-field-shell`, palette, property inspector | Preserve existing field schema and drag/move logic |
| Data Setup | `.settings-card`, collection editors | Preserve backend permissions and typed logical collections |

## When Apollo source becomes available
1. Record the repository commit, `LICENSE`, NOTICE files, package manifests and actual components.
2. Compare framework and runtime requirements to TaskAFDY's vanilla JavaScript frontend.
3. Audit typography/icons for local redistribution rights; inventory third-party assets.
4. Test keyboard, screen-reader, light/dark and offline behavior on each candidate control.
5. Choose source reuse only if rights/compatibility are verified; otherwise adapt patterns
   in original local code without copying upstream implementation.

This gate cannot be marked complete without inspecting the real repository.
