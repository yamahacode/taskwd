"""M2 acceptance: durable, role-controlled process transitions."""
import unittest
from contextlib import closing
from test_m1_process_foundation import Client, TestM1ProcessFoundation
import server


class TestM2ProcessExecution(TestM1ProcessFoundation):
    # Inherit the M1's isolated HTTP server and data fixtures, plus old regression cases.
    def member_user(self, role="member"):
        user = Client(self.host)
        _, email = user.register()
        self.admin.call(self.root + "/members", "POST", {"email": email, "role": role}, 201)
        return user

    def make_process(self, steps, actor=None):
        record = self.admin.call(self.root + "/process-definitions", "POST",
                                 {"name": "M2 repair", "steps": steps}, 201)
        self.admin.call(self.root + f"/process-definitions/{record['id']}/publish", "POST",
                        {"expected_revision": record["draft_revision"]})
        actor = actor or self.member_user()
        started = actor.call(self.root + "/process-instances", "POST",
                             {"definition_id": record["id"], "idempotency_key": "m2-" + str(record['id'])}, 201)
        return record, started, actor

    def advance(self, actor, run, step, decision="complete", **extra):
        return actor.call(self.root + f"/process-instances/{run['id']}/advance", "POST",
                          {"expected_step_key": step, "decision": decision, "idempotency_key": step + "-" + decision,
                           **extra})

    def test_request_approve_execute_verify_creates_tasks_and_preserves_history(self):
        steps = [{"key": "request", "title": "Request", "type": "task"},
                 {"key": "approve", "title": "Approve", "type": "approval"},
                 {"key": "execute", "title": "Execute", "type": "task"},
                 {"key": "verify", "title": "Verify", "type": "task"}]
        definition, run, member = self.make_process(steps)
        self.advance(member, run, "request")
        approval = member.call(self.root + f"/process-instances/{run['id']}")
        self.assertEqual(approval["current_step_key"], "approve")
        self.assertEqual(len(approval["task_links"]), 2)
        member.call(self.root + f"/process-instances/{run['id']}/advance", "POST",
                    {"expected_step_key": "approve", "decision": "approve", "idempotency_key": "unauthorized"}, 403)
        self.advance(self.admin, run, "approve", "approve")
        self.advance(member, run, "execute")
        completed = self.advance(member, run, "verify")
        self.assertEqual(completed["status"], "completed")
        audit = member.call(self.root + f"/process-instances/{run['id']}")
        self.assertEqual([x['step_key'] for x in audit['step_instances']],
                         ['request', 'approve', 'execute', 'verify'])
        self.assertEqual([x['status'] for x in audit['step_instances']], ['completed'] * 4)
        self.assertEqual(len(audit['task_links']), 4)
        self.assertTrue(any(e['event_type'] == 'instance_completed' for e in audit['events']))
        self.assertTrue(all(self.admin.call(f"/api/tasks/{x['task_id']}")['status'] == 'done'
                            for x in audit['task_links']))

    def test_conditional_route_and_required_information(self):
        steps = [{"key": "request", "title": "Request", "type": "task", "required_fields": ["severity"],
                  "routes": [{"field": "severity", "equals": "high", "to": "review"}], "next": "execute"},
                 {"key": "review", "title": "Review", "type": "approval", "next": "execute"},
                 {"key": "execute", "title": "Execute", "type": "task"}]
        definition, run, member = self.make_process(steps)
        member.call(self.root + f"/process-instances/{run['id']}/advance", "POST",
                    {"expected_step_key": "request", "decision": "complete"}, 400)
        result = self.advance(member, run, "request", data={"severity": "low"})
        self.assertEqual(result['current_step_key'], 'execute')
        self.assertEqual(len(member.call(self.root + f"/process-instances/{run['id']}")['step_instances']), 2)

    def test_idempotency_stale_state_and_linked_task_bypass(self):
        _, run, member = self.make_process([{"key": "request", "title": "Request", "type": "task"},
                                            {"key": "execute", "title": "Execute", "type": "task"}])
        linked = self.admin.call(f"/api/tasks/{run['task_id']}")
        member.call(f"/api/tasks/{run['task_id']}", "PATCH", {
            "title": linked['title'], "description": linked['description'], "status": "done",
            "priority": linked['priority']}, 409)
        first = self.advance(member, run, 'request')
        second = self.advance(member, run, 'request')
        self.assertEqual(first, second)
        member.call(self.root + f"/process-instances/{run['id']}/advance", "POST",
                    {"expected_step_key": "request", "decision": "complete", "idempotency_key": "different"}, 409)
        self.assertEqual(len(member.call(self.root + f"/process-instances/{run['id']}")['step_instances']), 2)

    def test_reassign_and_cancel_are_audited(self):
        _, run, member = self.make_process([{"key": "request", "title": "Request", "type": "task"}])
        other = self.member_user()
        other_id = other.call('/api/me')['user']['id']
        member.call(self.root + f"/process-instances/{run['id']}/reassign", "POST",
                    {"assignee_id": other_id}, 403)
        out = self.admin.call(self.root + f"/process-instances/{run['id']}/reassign", "POST",
                              {"assignee_id": other_id})
        self.assertEqual(self.admin.call(f"/api/tasks/{run['task_id']}")['assigned_to'], other_id)
        self.admin.call(self.root + f"/process-instances/{run['id']}/cancel", "POST",
                        {"reason": "Duplicate request"})
        other.call(self.root + f"/process-instances/{run['id']}/advance", "POST",
                   {"expected_step_key": "request", "decision": "complete", "idempotency_key": "closed"}, 409)
        history = self.admin.call(self.root + f"/process-instances/{run['id']}")
        self.assertEqual(history['status'], 'cancelled')
        self.assertIsNone(self.admin.call(f"/api/tasks/{run['task_id']}")['assigned_to'])
        self.assertIn('task_reassigned', [e['event_type'] for e in history['events']])
        self.assertIn('instance_cancelled', [e['event_type'] for e in history['events']])



    def test_secondary_linked_task_requires_explicit_completion(self):
        _,run,member=self.make_process([{'key':'request','title':'Request','type':'task'},
                                        {'key':'verify','title':'Verify','type':'task'}])
        created=self.admin.call(self.root+'/tasks','POST',{'title':'Additional prerequisite'},201)
        self.admin.call(self.root+f"/process-instances/{run['id']}/task-links",'POST',{'task_id':created['id']},201)
        member.call(self.root+f"/process-instances/{run['id']}/advance",'POST',{
            'expected_step_key':'request','decision':'complete','idempotency_key':'before-prerequisite'},409)
        member.call(self.root+f"/process-instances/{run['id']}/task-completions",'POST',{
            'task_id':created['id']},403)
        result=self.admin.call(self.root+f"/process-instances/{run['id']}/task-completions",'POST',{
            'task_id':created['id']})
        self.assertEqual(result['task_id'],created['id'])
        again=self.admin.call(self.root+f"/process-instances/{run['id']}/task-completions",'POST',{
            'task_id':created['id']})
        self.assertEqual(again['already_completed'],True)
        next_step=self.advance(member,run,'request')
        self.assertEqual(next_step['current_step_key'],'verify')

    def test_approval_cannot_be_self_approved_and_rejection_is_terminal(self):
        steps=[{'key':'request','title':'Request','type':'task'},
               {'key':'approve','title':'Approve','type':'approval'},
               {'key':'execute','title':'Execute','type':'task'}]
        _, run, member=self.make_process(steps)
        self.advance(member,run,'request')
        result=self.advance(self.admin,run,'approve','reject')
        self.assertEqual(result['status'],'cancelled')
        run_detail=self.admin.call(self.root+f"/process-instances/{run['id']}")
        self.assertEqual(len(run_detail['step_instances']),2)
        self.assertIn('instance_rejected',[e['event_type'] for e in run_detail['events']])
        _, self_run, _=self.make_process(steps,actor=self.admin)
        self.advance(self.admin,self_run,'request')
        self.admin.call(self.root+f"/process-instances/{self_run['id']}/advance",'POST',{
            'expected_step_key':'approve','decision':'approve','idempotency_key':'self'},403)

    def test_rejection_routes_to_rework_and_published_version_remains_pinned(self):
        steps=[{'key':'request','title':'Request','type':'task'},
               {'key':'approve','title':'Approve','type':'approval','on_reject':'rework'},
               {'key':'rework','title':'Repair','type':'task'},
               {'key':'verify','title':'Verify','type':'task'}]
        definition,run,member=self.make_process(steps)
        self.advance(member,run,'request')
        self.advance(self.admin,run,'approve','reject')
        self.assertEqual(self.admin.call(self.root+f"/process-instances/{run['id']}")['current_step_key'],'rework')
        newer=self.admin.call(self.root+f"/process-definitions/{definition['id']}",'PATCH',{
            'expected_revision':1,'steps':[steps[0],steps[-1]]})
        self.admin.call(self.root+f"/process-definitions/{definition['id']}/publish",'POST',
                        {'expected_revision':newer['draft_revision']})
        self.advance(member,run,'rework')
        last=self.advance(member,run,'verify')
        self.assertEqual(last['version'],1)
        self.assertEqual(last['status'],'completed')
        self.assertEqual(self.admin.call(self.root+f"/process-instances/{run['id']}")['definition']['steps'][1]['key'],'approve')

    def test_invalid_route_cannot_be_published(self):
        invalid=[{'key':'request','title':'Request','type':'task','next':'request'},
                 {'key':'verify','title':'Verify','type':'task'}]
        self.admin.call(self.root+'/process-definitions','POST',{'name':'Loop','steps':invalid},400)
        invalid[0]['next']='missing'
        self.admin.call(self.root+'/process-definitions','POST',{'name':'Missing','steps':invalid},400)
        invalid[0].pop('next')
        invalid[0]['routes']=[{'field':'flag','equals':'x','to':'request'}]
        self.admin.call(self.root+'/process-definitions','POST',{'name':'Bad route','steps':invalid},400)

    def test_replay_survives_database_restart_and_concurrent_transitions(self):
        from concurrent.futures import ThreadPoolExecutor
        _,run,member=self.make_process([{'key':'request','title':'Request','type':'task'},
                                        {'key':'verify','title':'Verify','type':'task'}])
        with closing(server.db()) as c, c:
            user_id=member.call('/api/me')['user']['id']
            email=c.execute('SELECT email FROM users WHERE id=?',(user_id,)).fetchone()['email']
        clients=[]
        for _ in range(3):
            client=Client(self.host)
            auth=client.call('/api/auth/login','POST',{'email':email,'password':'long-test-password'})
            client.csrf=auth['csrf']
            clients.append(client)
        body={'expected_step_key':'request','decision':'complete','idempotency_key':'one-command'}
        def execute(client):
            return client.call(self.root+f"/process-instances/{run['id']}/advance",'POST',body)
        with ThreadPoolExecutor(max_workers=3) as pool:
            results=list(pool.map(execute,clients))
        self.assertEqual(len({r['current_step_key'] for r in results}),1)
        self.assertEqual(results[0],results[1])
        server.init_db()
        self.assertEqual(execute(member),results[0])
        audit=member.call(self.root+f"/process-instances/{run['id']}")
        self.assertEqual(len(audit['step_instances']),2)
        with closing(server.db()) as c, c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(c.execute('SELECT count(*) FROM process_commands WHERE instance_id=?',(run['id'],)).fetchone()[0],1)

    def test_transaction_failure_leaves_step_and_tasks_unchanged(self):
        _,run,member=self.make_process([{'key':'request','title':'Request','type':'task'},
                                        {'key':'verify','title':'Verify','type':'task'}])
        with closing(server.db()) as c, c:
            c.execute("CREATE TRIGGER m2_abort_new_task BEFORE INSERT ON tasks WHEN NEW.title='Verify' BEGIN SELECT RAISE(ABORT,'test blocked task insert'); END")
            c.commit()
        member.call(self.root+f"/process-instances/{run['id']}/advance",'POST',{
            'expected_step_key':'request','decision':'complete','idempotency_key':'atomic'},409)
        detail=member.call(self.root+f"/process-instances/{run['id']}")
        self.assertEqual(detail['current_step_key'],'request')
        self.assertEqual(detail['step_instances'][0]['status'],'active')
        self.assertEqual(self.admin.call(f"/api/tasks/{run['task_id']}")['status'],'todo')
        with closing(server.db()) as c, c:
            c.execute('DROP TRIGGER m2_abort_new_task');c.commit()
        success=self.advance(member,run,'request')
        self.assertEqual(success['current_step_key'],'verify')


if __name__ == '__main__':
    unittest.main()
