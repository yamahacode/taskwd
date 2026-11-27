"""Durable scheduled-job recovery and version-pinning tests."""
import time
from test_workflows import TestWorkflows
import test_workflows
import durable_queue

class TestV44Queue(TestWorkflows):
    def test_enqueued_job_survives_worker_crash_and_uses_pinned_version(self):
        task=self.task(priority="low")
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",self.flow(trigger="task_priority_changed",
            actions=[{"type":"set_status","value":"progress"}]))["id"]
        job=self.request(f"/api/w/{self.ws}/workflow-jobs/enqueue","POST",{
            "workflow_id":wf,"trigger":"task_priority_changed","entity_id":task,
            "idempotency_key":f"manual-{wf}-{task}"})["id"]
        again=self.request(f"/api/w/{self.ws}/workflow-jobs/enqueue","POST",{
            "workflow_id":wf,"trigger":"task_priority_changed","entity_id":task,
            "idempotency_key":f"manual-{wf}-{task}"})
        self.assertEqual(again["id"],job)
        self.assertFalse(again["created"])
        self.request(f"/api/workflows/{wf}","PATCH",{"actions":[{"type":"set_status","value":"done"}]})
        with __import__("contextlib").closing(test_workflows.server.db()) as c:
            claim=durable_queue.claim(c,lease_seconds=1)
            c.execute("UPDATE workflow_jobs SET lease_until=? WHERE id=?",(int(time.time())-1,job))
            c.commit()
        self.assertTrue(durable_queue.process_next(test_workflows.server.db))
        result=self.request(f"/api/tasks/{task}")
        self.assertEqual(result["status"],"progress")
        jobs=self.request(f"/api/w/{self.ws}/workflow-jobs")
        found=next(x for x in jobs if x["id"]==job)
        self.assertEqual(found["status"],"done")
        self.assertFalse(durable_queue.process_next(test_workflows.server.db))

    def test_concurrent_due_today_aliases_share_one_job(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import closing
        from datetime import date
        from threading import Barrier
        task=self.task()
        wf=self.request(f"/api/w/{self.ws}/workflows","POST",
                        self.flow(trigger="task_due_today"))["id"]
        day=date.today().isoformat()
        keys=[f"due:{wf}:{task}:{day}",f"due:{wf}:{task}:task_due_today:{day}"]
        barrier=Barrier(2)
        def enqueue(key):
            with closing(test_workflows.server.db()) as c:
                barrier.wait(timeout=10)
                result=durable_queue.enqueue(c,self.ws,wf,"task_due_today",task,key)
                c.commit()
                return result
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results=list(pool.map(enqueue,keys))
            self.assertEqual(results[0][0],results[1][0])
            self.assertEqual(sum(int(result[1]) for result in results),1)
            with closing(test_workflows.server.db()) as c:
                rows=c.execute("SELECT id FROM workflow_jobs WHERE workspace_id=? AND entity_id=? AND trigger_type=?", (self.ws,task,"task_due_today")).fetchall()
                self.assertEqual([row[0] for row in rows],[results[0][0]])
        finally:
            with closing(test_workflows.server.db()) as c:
                c.execute("DELETE FROM workflow_jobs WHERE workspace_id=? AND entity_id=? AND trigger_type=?", (self.ws,task,"task_due_today"))
                c.commit()
