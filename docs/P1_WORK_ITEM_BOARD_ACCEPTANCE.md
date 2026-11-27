# P1 Work Item Board interaction acceptance

## Change scope

The existing Apollo Task Board already groups tasks into four status columns and permits authorized users to change task status using a select control. This P1 addition supports dragging ordinary editable cards between columns while preserving the existing keyboard/touch-friendly status selector.

- **No new backend permission bypass:** drop data is validated against the current in-memory task, supported status set and `canEditTask`; the server validates the actual task again before PATCH.
- **Process-bound tasks:** not draggable and still navigate into process step controls.
- **Viewer role:** no drag or state mutation, but board remains visible.
- **Accessibility:** status select remains usable by keyboard and on touch devices where HTML Drag and Drop is not supported. Drop targets receive a visible outline. The board keeps its responsive 320px layout.
- **Persistence:** status changes use the existing `/api/tasks/:id` contract, CSRF protection and refreshed task dataset; no parallel task model or new privileged endpoint.
- **Concurrency:** a single active update disables further moves; the server's current status is fetched and compared with the displayed card. When changed concurrently, the board refreshes and rejects the stale move rather than overwriting another user's status. Process membership is rechecked before PATCH.

## Required evidence

- Unit: `frontend/wind/src/taskBoardDragModel.test.mjs` rejects unknown IDs, malformed payloads, same-status drops, unauthorized Viewer moves and process-bound tasks.
- Chromium: `tests/browser_apollo_board_p1.py` drags a synthetic task from To do to In progress, checks the actual persisted status, switches to 320px, changes to Done using the select fallback, checks persistence and no document overflow.
- Existing Apollo browser acceptance, backend regression, scale and role tests must remain green.

## Not automatically accepted

Bulk multi-task moves, multi-card selection and legacy board features not covered by the parity register remain separate product decisions; this change does not assert their implementation. Real operational data, full human accessibility UAT and production sign-off remain outstanding.

**Status:** P1 engineering in review; no production deployment authorized.
