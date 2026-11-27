"""QA regressions: the local launcher and Docker distribution must include automations."""
from pathlib import Path
import importlib.util
import re
import sqlite3
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]

class StartupPaths(unittest.TestCase):
    def test_docker_copies_all_python_dependencies(self):
        docker=(ROOT/"Dockerfile").read_text()
        copied=set()
        for line in docker.splitlines():
            tokens=line.split()
            if tokens and tokens[0].upper()=="COPY":
                copied.update(tokens[1:-1])
        for name in ("server.py","workflow_engine.py","forms_engine.py","form_connections.py","data_setup.py","durable_queue.py","m365_connector.py","excel_export.py"):
            self.assertTrue(name in copied or "." in copied, f"Missing {name} in Docker image")

    def test_launcher_uses_shared_scheduler(self):
        launcher=(ROOT/"launch.py").read_text()
        self.assertIn("server.start_workflow_scheduler(",launcher)

    def test_scheduler_worker_runs_and_can_stop(self):
        from threading import Event
        from unittest.mock import patch
        spec=importlib.util.spec_from_file_location("qa_scheduler_backend",ROOT/"server.py")
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as temp:
            mod.DB_PATH=Path(temp)/"qa.sqlite3"
            mod.init_db()
            hit=Event()
            with patch.object(mod.durable_queue,"enqueue_due",side_effect=lambda c:hit.set()):
                stop,worker=mod.start_workflow_scheduler(interval_seconds=0.05)
                try:
                    self.assertTrue(hit.wait(2),"Scheduler never checked the database")
                finally:
                    stop.set()
                    worker.join(timeout=2)
                self.assertFalse(worker.is_alive(),"Scheduler did not stop cleanly")

    def test_server_exposes_testable_scheduler(self):
        spec=importlib.util.spec_from_file_location("qa_backend_server",ROOT/"server.py")
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertTrue(callable(getattr(mod,"start_workflow_scheduler",None)))

if __name__=="__main__":
    unittest.main()
