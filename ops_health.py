"""Administrator-only operational diagnostics. Does not contact remote services or expose secrets."""
import time
import audit_integrity

def snapshot(c, wid):
    checks=audit_integrity.verify(c)
    def count(query,params=()):
        return c.execute(query,params).fetchone()[0]
    jobs={name:count("SELECT COUNT(*) FROM workflow_jobs WHERE workspace_id=? AND status=?",(wid,name))
          for name in ("pending","running","retry","done","dead")}
    now=int(time.time())
    jobs["expired_leases"]=count("""SELECT COUNT(*) FROM workflow_jobs
        WHERE workspace_id=? AND status='running' AND lease_until<?""",(wid,now))
    outgoing=count("""SELECT COUNT(*) FROM outgoing_deliveries
        WHERE workspace_id=? AND status='dead'""",(wid,))
    # No external network dependency: inspect only the local outboxes and run ledgers.
    form_failed=count("""SELECT COUNT(*) FROM m365_form_mirror_runs
        WHERE workspace_id=? AND status='failed'""",(wid,))
    collection_failed=count("""SELECT COUNT(*) FROM m365_mirror_runs
        WHERE workspace_id=? AND status='failed'""",(wid,))
    outbox=count("""SELECT COUNT(*) FROM m365_outbox
        WHERE workspace_id=? AND status='failed'""",(wid,))
    unresolved=count("""SELECT COUNT(*) FROM m365_form_mirror_conflicts x
        JOIN m365_form_mirrors m ON m.id=x.mirror_id
        WHERE m.workspace_id=? AND x.resolved_at IS NULL""",(wid,))
    # Never expose database paths, tokens, or business record data in health results.
    warnings=[]
    if not checks["ok"]:warnings.append("Audit/database integrity check failed")
    if jobs["dead"]:warnings.append("Workflow jobs have exhausted retries")
    if jobs["expired_leases"]:warnings.append("Workflow jobs have expired execution leases")
    if form_failed or collection_failed: warnings.append("Microsoft 365 sync failures need review")
    if unresolved:warnings.append("Form sync conflicts need manual reconciliation")
    if outbox or outgoing:warnings.append("Outbound integrations have failed deliveries")
    return {"status":"attention" if warnings else "healthy",
            "database_integrity":checks["ok"],
            "audit_issues":checks["issues"],
            "workflow_jobs":jobs,
            "integration_failures":{"outgoing_webhooks":outgoing,"form_sync_runs":form_failed,
                                    "collection_sync_runs":collection_failed,
                                    "form_sync_conflicts":unresolved,"legacy_form_exports":outbox},
            "warnings":warnings,
            "note":"Local status only; not proof of remote availability or production certification."}
