# Two-way form submission synchronization — operator guide

This is an *opt-in* extension of Data Setup's two-way collection mirrors. Existing form-response export connections remain supported.

## How to configure
1. Sign in as a workspace owner or admin.
2. Publish an internal form.
3. Open **Admin → Data Setup → Two-way Form Submission synchronization**.
4. Select the published form, SharePoint List or Excel table, destination identifiers and mapping fields.
5. Ensure the remote destination has a unique text column `TaskAFDYKey` (or the configured key name) and every mapped destination column.
6. Supply an authorized Microsoft Graph delegated access token in the server environment (`TASKAFDY_GRAPH_ACCESS_TOKEN`), never in the browser configuration.
7. Test on a throwaway destination and perform **Sync now**, then inspect conflicts and recent runs.

The remote List/Excel table and TaskAFDY use the same stable row key to avoid duplicates across retries. A failed network operation may leave a provisional local link until the next successful sync.

## Synchronization policy
- New local submissions are exported once; a local correction creates a new revision and can be exported as an update.
- New remote rows are imported only for published forms with valid required answers. The imported submission has no local submitter and no workflow event.
- Updated remote answers are saved as *new revision snapshots*. Original employee answers and historical field snapshots remain untouched.
- If local and remote answers change independently, or a remote row disappears, a conflict is retained; the worker never silently deletes a record.
- Mapped fields may not be removed or change type while a mirror is enabled.
- Attachments and review-status updates are excluded from two-way sync.

## Connection requirement
The local Python/SQLite server remains available offline. Microsoft 365 sync requires internet, a Microsoft Graph token with relevant site/workbook permissions, and a reachable destination. Auto-sync is deliberately disabled unless both:
```
TASKAFDY_GRAPH_MIRROR_AUTO=1
TASKAFDY_GRAPH_FORM_MIRROR_AUTO=1
```
are set. No OAuth refresh/interactive login is part of this build.

## Security / error handling
- Only workspace admins can manage mirrors or correct submissions.
- No arbitrary Microsoft Graph URL is accepted; the connector pins the Graph service and rejects redirects.
- Incoming row values are validated against the form field snapshot and required fields before import.
- Revision records have SQLite update/delete blockers, and `Verify audit integrity` checks their presence.
- Conflict list and run histories are local; operators must resolve differences in both systems before retrying. Remote deletes are always non-destructive.
- The 500-remote-record bound and Excel index concurrency limits require live acceptance for larger workplaces.
