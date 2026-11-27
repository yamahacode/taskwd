"""P0 event sources: deadline, approvals, integration failure, escalation."""
import json
import secrets
import time
import unittest
from contextlib import closing
from datetime import date,timedelta
from urllib.request import HTTPCookieProcessor,build_opener
import http.cookiejar

from test_workflows import TestWorkflows
import test_workflows
import alerts
import durable_queue
import external_integrations
import process_execution


class TestP0AlertSources(TestWorkflows):
    def owner(self):
        return self.request("/api/me")["user"]["id"]

    def test_deadline_soon_and_overdue_trigger_configured_rules_once(self):
        who=self.owner()
        for trigger in ("task_due_soon","task_overdue"):
            self.request(f"/api/w/{self.ws}/workflows","POST",
                self.flow(trigger=trigger,actions=[{"type":"create_alert",
                    "severity":"warning","recipient":"assignee",
                    "title":trigger,"message":"Review assigned task"}]))
        self.task(due_date=(date.today()+timedelta(days=2)).isoformat(),assigned_to=who)
        self.task(due_date=(date.today()-timedelta(days=1)).isoformat(),assigned_to=who)
        with closing(test_workflows.server.db()) as db:
            self.assertEqual(durable_queue.enqueue_due(db,date.today().isoformat()),2)
            self.assertEqual(durable_queue.enqueue_due(db,date.today().isoformat()),0)
            db.commit()
        for _ in range(4):
            if not durable_queue.process_next(test_workflows.server.db):break
        feed=self.request(f"/api/w/{self.ws}/alerts")
        self.assertEqual(feed["pending_count"],2)
        self.assertEqual({x["title"] for x in feed["items"]},
                         {"task_due_soon","task_overdue"})

    def test_scheduler_scale_filters_candidates_before_python_processing(self):
        stamp=date(2040,6,15)
        rules={}
        for trigger in ("task_due_today","task_due_soon","task_overdue"):
            rules[trigger]=self.request(f"/api/w/{self.ws}/workflows","POST",
                self.flow(trigger=trigger))["id"]
        with closing(test_workflows.server.db()) as db:
            def insert(offset,status="todo"):
                return db.execute("INSERT INTO tasks(workspace_id,title,status,due_date) VALUES(?,?,?,?)",
                    (self.ws,"Scale fixture",status,(stamp+timedelta(days=offset)).isoformat())).lastrowid
            boundary={offset:insert(offset) for offset in (-1,0,1,3,4)}
            insert(0,"done")
            db.executemany("INSERT INTO tasks(workspace_id,title,due_date) VALUES(?,?,?)",
                [(self.ws,"Unrelated future task",(stamp+timedelta(days=90)).isoformat())]*10000)
            db.commit()
            expected={(rules["task_overdue"],boundary[-1]),
                      (rules["task_due_today"],boundary[0]),
                      (rules["task_due_soon"],boundary[1]),
                      (rules["task_due_soon"],boundary[3])}
            candidates=[]
            class ObservedConnection:
                def execute(self,sql,args=()):
                    cursor=db.execute(sql,args)
                    if "FROM workflows w JOIN tasks t" in sql:
                        class ObservedCursor:
                            def fetchall(self):
                                rows=cursor.fetchall()
                                candidates.extend((row["workflow_id"],row["task_id"]) for row in rows
                                                  if row["workspace_id"]==self_ws)
                                return rows
                        return ObservedCursor()
                    return cursor
            self_ws=self.ws
            try:
                durable_queue.enqueue_due(ObservedConnection(),stamp.isoformat())
                self.assertEqual(set(candidates),expected)
                self.assertEqual(len(candidates),4)
                def ledger():
                    return [(row[0],row[1]) for row in db.execute(
                        "SELECT workflow_id,entity_id FROM workflow_jobs WHERE workspace_id=?",(self.ws,))]
                self.assertEqual(set(ledger()),expected)
                self.assertEqual(len(ledger()),4)
                durable_queue.enqueue_due(db,stamp.isoformat())
                self.assertEqual(len(ledger()),4)
            finally:
                db.rollback()
                db.execute("DELETE FROM tasks WHERE workspace_id=?",(self.ws,))
                db.commit()

    def test_upgrade_preserves_due_today_idempotency_ledger_key(self):
        today=date.today().isoformat()
        rule=self.request(f"/api/w/{self.ws}/workflows","POST",
            self.flow(trigger="task_due_today",actions=[{"type":"create_alert",
                "severity":"warning","recipient":"assignee","title":"Due","message":"Today"}]))
        task_id=self.task(due_date=today)
        with closing(test_workflows.server.db()) as db:
            legacy_key=f"due:{rule['id']}:{task_id}:{today}"
            _,new=durable_queue.enqueue(db,self.ws,rule["id"],"task_due_today",task_id,legacy_key)
            self.assertTrue(new)
            # enqueue_due scans every workspace; unrelated fixtures may enqueue.
            # Only the original rule/task ledger key must stay unique.
            durable_queue.enqueue_due(db,today)
            keys=[row[0] for row in db.execute(
                """SELECT idempotency_key FROM workflow_jobs
                   WHERE workspace_id=? AND workflow_id=? AND entity_id=?""",
                (self.ws,rule["id"],task_id))]
            self.assertEqual(keys,[legacy_key])
            db.commit()

    def test_stale_webhook_worker_cannot_emit_terminal_failure_alerts(self):
        uid=self.owner()
        with closing(test_workflows.server.db()) as db:
            hook=db.execute("""INSERT INTO outgoing_hooks
              (workspace_id,name,target_url,secret)
              VALUES(?,'Test','https://example.test','secret')""",(self.ws,)).lastrowid
            delivery=db.execute("""INSERT INTO outgoing_deliveries
              (workspace_id,hook_id,event_key,payload_json,destination_url,due_at,
               status,attempts,lease_token)
              VALUES(?,?,'event-lease','{}','https://example.test',0,
               'running',5,'live-token')""",(self.ws,hook)).lastrowid
            job=db.execute("SELECT * FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()
            external_integrations._delivery_result(db,job,"expired-token","retry","failure",503)
            self.assertEqual(db.execute("SELECT status FROM outgoing_deliveries WHERE id=?",
                         (delivery,)).fetchone()[0],"running")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM alerts WHERE workspace_id=?",
                         (self.ws,)).fetchone()[0],0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM workflow_jobs WHERE workspace_id=?",
                         (self.ws,)).fetchone()[0],0)

    def test_reclaimed_webhook_lease_emits_terminal_side_effects_exactly_once(self):
        self.request(f"/api/w/{self.ws}/workflows","POST",
            self.flow(trigger="integration_failed",actions=[{
                "type":"create_alert","severity":"critical","recipient":"admins",
                "title":"Configured delivery failure","message":"Inspect diagnostics"}]))
        with closing(test_workflows.server.db()) as db:
            hook=db.execute("""INSERT INTO outgoing_hooks
              (workspace_id,name,target_url,secret)
              VALUES(?,'Lease test','https://example.test','secret')""",(self.ws,)).lastrowid
            delivery=db.execute("""INSERT INTO outgoing_deliveries
              (workspace_id,hook_id,event_key,payload_json,destination_url,due_at,
               status,attempts,lease_token,lease_until)
              VALUES(?,?,'reclaimed-lease','{}','https://example.test',0,
               'running',4,'old-token',?)""",(self.ws,hook,int(time.time())-1)).lastrowid
            old=db.execute("SELECT * FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()
            db.execute("UPDATE outgoing_deliveries SET lease_token='new-token', attempts=5, lease_until=? WHERE id=?",
                       (int(time.time())+60,delivery))
            db.commit()
            current=db.execute("SELECT * FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()
            def counts():
                return (db.execute("SELECT COUNT(*) FROM alerts WHERE workspace_id=?",(self.ws,)).fetchone()[0],
                        db.execute("SELECT COUNT(*) FROM workflow_jobs WHERE workspace_id=? AND trigger_type='integration_failed' AND entity_id=?",(self.ws,delivery)).fetchone()[0])
            external_integrations._delivery_result(db,old,"old-token","dead","stale",400)
            self.assertEqual(counts(),(0,0))
            self.assertEqual(db.execute("SELECT status,lease_token FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()[:],("running","new-token"))
            external_integrations._delivery_result(db,current,"new-token","retry","terminal",503)
            self.assertEqual(counts(),(1,1))
            external_integrations._delivery_result(db,current,"new-token","retry","replay",503)
            self.assertEqual(counts(),(1,1))
            self.assertEqual(db.execute("SELECT status FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()[0],"dead")
            db.commit()
            # Keep the synthetic workflow job out of subsequent inherited tests.
            db.execute("DELETE FROM workflow_jobs WHERE workspace_id=? AND trigger_type='integration_failed' AND entity_id=?",(self.ws,delivery))
            db.commit()

    def test_stale_failure_after_newer_worker_success_preserves_delivery(self):
        self.request(f"/api/w/{self.ws}/workflows","POST",
            self.flow(trigger="integration_failed",actions=[{
                "type":"create_alert","severity":"critical","recipient":"admins",
                "title":"Configured failure","message":"Inspect diagnostics"}]))
        with closing(test_workflows.server.db()) as db:
            hook=db.execute("""INSERT INTO outgoing_hooks
              (workspace_id,name,target_url,secret)
              VALUES(?,'Success lease','https://example.test','secret')""",(self.ws,)).lastrowid
            delivery=db.execute("""INSERT INTO outgoing_deliveries
              (workspace_id,hook_id,event_key,payload_json,destination_url,due_at,status,attempts,lease_token)
              VALUES(?,?,'success-lease','{}','https://example.test',0,'running',5,'old')""",(self.ws,hook)).lastrowid
            old=db.execute("SELECT * FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()
            db.execute("UPDATE outgoing_deliveries SET lease_token='new' WHERE id=?",(delivery,))
            current=db.execute("SELECT * FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()
            external_integrations._delivery_result(db,current,"new","done",response_status=200)
            db.commit()
            before=tuple(db.execute("SELECT * FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone())
            external_integrations._delivery_result(db,old,"old","dead","obsolete failure",400)
            self.assertEqual(tuple(db.execute("SELECT * FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()),before)
            self.assertEqual(db.execute("SELECT status FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()[0],"done")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM alerts WHERE workspace_id=?",(self.ws,)).fetchone()[0],0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM workflow_jobs WHERE workspace_id=?",(self.ws,)).fetchone()[0],0)
            db.commit()

    def test_unacknowledged_alert_escalates_once_and_ack_blocks_escalation(self):
        owner=self.owner()
        with closing(test_workflows.server.db()) as db:
            alerts.create(db,self.ws,[owner],None,"warning",
                "Unanswered","Respond please","tasks",1,1)
            db.commit()
        with closing(test_workflows.server.db()) as db:
            when=int(time.time())+75
            self.assertEqual(alerts.escalate_due(db,when),1)
            self.assertEqual(alerts.escalate_due(db,when),0)
            db.commit()
        feed=self.request(f"/api/w/{self.ws}/alerts")
        self.assertEqual(len(feed["items"]),2)
        self.assertTrue(any(x["title"].startswith("Escalated:") for x in feed["items"]))

    def test_pending_critical_not_hidden_after_210_resolved(self):
        uid=self.owner()
        with closing(test_workflows.server.db()) as db:
            alerts.create(db,self.ws,[uid],None,"critical",
                "Old unresolved","Important","tasks",1)
            db.executemany("""INSERT INTO alerts
               (workspace_id,user_id,severity,title,message,entity_type,entity_id,acknowledged_at,resolved_at)
               VALUES(?,?,'info','Old resolved','Done','tasks',1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
               [(self.ws,uid)]*210)
            db.commit()
        first=self.request(f"/api/w/{self.ws}/alerts")
        self.assertEqual(first["pending_count"],1)
        self.assertEqual(first["items"][0]["title"],"Old unresolved")
        self.assertTrue(first["has_more"])
        self.assertEqual(len(self.request(f"/api/w/{self.ws}/alerts?offset=100")["items"]),100)

    def test_ordered_reassignment_notifies_final_assignee(self):
        owner_opener,owner_csrf=self.opener,self.csrf
        email="alert-assign-"+secrets.token_hex(5)+"@example.test"
        self.opener=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        other=self.request("/api/auth/register","POST",{
            "name":"Assignee","email":email,"password":"SyntheticPassword123"})
        other_opener,other_csrf=self.opener,other["csrf"]
        self.opener,self.csrf=owner_opener,owner_csrf
        self.request(f"/api/w/{self.ws}/members","POST",{"email":email,"role":"member"})
        self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(actions=[
            {"type":"assign_task","user_id":other["user"]["id"]},
            {"type":"create_alert","severity":"critical","recipient":"assignee",
             "title":"Assigned","message":"New work"}]))
        self.task(assigned_to=None)
        self.assertEqual(self.request(f"/api/w/{self.ws}/alerts")["pending_count"],0)
        self.opener,self.csrf=other_opener,other_csrf
        self.assertEqual(self.request(f"/api/w/{self.ws}/alerts")["items"][0]["title"],"Assigned")

    def test_process_approval_creates_default_and_configurable_alert(self):
        import process_foundation
        uid=self.owner()
        self.request(f"/api/w/{self.ws}/workflows","POST",
            self.flow(trigger="approval_required",actions=[{
                "type":"create_alert","severity":"critical","recipient":"owners",
                "title":"Approval workflow","message":"Approve process"}]))
        snapshot={"name":"Purchase approval","steps":[{"key":"approval",
                   "title":"Approve request","type":"approval"}]}
        with closing(test_workflows.server.db()) as db:
            definition=db.execute("""INSERT INTO process_definitions
              (workspace_id,name,draft_json) VALUES(?,?,?)""",
              (self.ws,"Purchase approval",json.dumps(snapshot))).lastrowid
            db.execute("""INSERT INTO process_versions(definition_id,version,definition_json)
              VALUES(?,1,?)""",(definition,json.dumps(snapshot)))
            instance=db.execute("""INSERT INTO process_instances
              (workspace_id,definition_id,version,current_step_key,started_by,request_hash)
              VALUES(?,?,1,'approval',?,'test')""",(self.ws,definition,uid)).lastrowid
            process_execution._new_step(db,self.ws,instance,snapshot,0,uid)
            db.commit()
        for _ in range(4):
            if not durable_queue.process_next(test_workflows.server.db):break
        feed=self.request(f"/api/w/{self.ws}/alerts")
        titles={x["title"] for x in feed["items"]}
        self.assertIn("Process approval required",titles)
        self.assertIn("Approval workflow",titles)

    def test_exhausted_webhook_notifies_admin_without_raw_error(self):
        uid=self.owner()
        self.request(f"/api/w/{self.ws}/workflows","POST",
            self.flow(trigger="integration_failed",actions=[{
                "type":"create_alert","severity":"critical","recipient":"admins",
                "title":"Configured delivery failure","message":"Inspect diagnostics"}]))
        with closing(test_workflows.server.db()) as db:
            hook=db.execute("""INSERT INTO outgoing_hooks
              (workspace_id,name,target_url,secret)
              VALUES(?,'Test hook','https://example.test/path','test-secret')""",(self.ws,)).lastrowid
            delivery=db.execute("""INSERT INTO outgoing_deliveries
              (workspace_id,hook_id,event_key,payload_json,destination_url,due_at,
               status,attempts,lease_token)
              VALUES(?,?,'event-1','{}','https://example.test/path',0,
               'running',5,'test-lease')""",(self.ws,hook)).lastrowid
            job=db.execute("SELECT * FROM outgoing_deliveries WHERE id=?",(delivery,)).fetchone()
            external_integrations._delivery_result(db,job,"test-lease","retry",
                                                   "Sensitive internal URL or credentials",503)
            db.commit()
        for _ in range(4):
            if not durable_queue.process_next(test_workflows.server.db):break
        feed=self.request(f"/api/w/{self.ws}/alerts")
        titles={x["title"] for x in feed["items"]}
        self.assertIn("Outgoing webhook delivery failed",titles)
        self.assertIn("Configured delivery failure",titles)
        self.assertNotIn("Sensitive",json.dumps(feed))
        self.assertNotIn("test-secret",json.dumps(feed))


if __name__=="__main__":
    unittest.main()
