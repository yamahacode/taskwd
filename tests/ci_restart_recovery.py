#!/usr/bin/env python3
"""Staging-only restart, idempotency, SQLite backup/restore acceptance.

Starts two local TaskAFDY servers sequentially, on a disposable database.
No external network, production data, or Microsoft 365 credentials are used.
"""
import json
from contextlib import closing
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_m1_process_foundation import Client


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start(db):
    chosen = port()
    env = {**os.environ, "TASKAFDY_DB": str(db),
           "TASKAFDY_INTEGRATION_ALLOWED_HOSTS": "", "PYTHONDONTWRITEBYTECODE": "1"}
    proc = subprocess.Popen([sys.executable, "server.py", "--port", str(chosen)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    host = f"http://127.0.0.1:{chosen}"
    opener = build_opener(ProxyHandler({}))
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(f"Server exited early: {proc.stderr.read().decode()[-2000:]}")
        try:
            with opener.open(host + "/api/health", timeout=1) as response:
                if response.status == 200:
                    return proc, host
        except Exception:
            time.sleep(0.1)
    proc.terminate()
    raise RuntimeError("Server health check timed out")


def stop(proc):
    proc.terminate()
    try:
        proc.wait(timeout=6)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)
    if proc.stderr:
        proc.stderr.close()


def inspect_db(path):
    with closing(sqlite3.connect(path)) as conn:
        count = lambda table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return {"integrity": conn.execute("PRAGMA integrity_check").fetchone()[0],
                "foreign_key_errors": len(conn.execute("PRAGMA foreign_key_check").fetchall()),
                "instances": count("process_instances"), "events": count("process_events"),
                "tasks": count("tasks"), "submissions": count("process_form_submissions")}


def run():
    with tempfile.TemporaryDirectory(prefix="taskafdy-ci-recovery-") as td:
        db = Path(td) / "acceptance.sqlite3"
        backup = Path(td) / "mid_process_backup.sqlite3"
        proc, host = start(db)
        try:
            admin, employee, manager = Client(host), Client(host), Client(host)
            wid, _ = admin.register()
            _, employee_email = employee.register()
            _, manager_email = manager.register()
            root = f"/api/w/{wid}"
            admin.call(root + "/members", "POST", {"email": employee_email, "role": "member"}, 201)
            admin.call(root + "/members", "POST", {"email": manager_email, "role": "admin"}, 201)
            form = admin.call(root + "/forms", "POST", {"name": "CI intake", "status": "published",
                "fields": [{"id": "severity", "label": "Severity", "type": "select",
                            "options": ["high", "low"], "required": True}]}, 201)
            steps = [
                {"key": "request", "title": "Request", "type": "form", "form_id": form["id"],
                 "form_version": 1, "field_map": {"severity": "severity"}, "required_fields": ["severity"],
                 "routes": [{"field": "severity", "equals": "high", "to": "approve"}], "next": "execute"},
                {"key": "approve", "title": "Approve", "type": "approval", "next": "execute"},
                {"key": "execute", "title": "Execute", "type": "task", "next": "verify"},
                {"key": "verify", "title": "Verify", "type": "task"},
            ]
            definition = admin.call(root + "/process-definitions", "POST",
                                    {"name": "CI request-to-verify", "steps": steps}, 201)
            admin.call(root + f"/process-definitions/{definition['id']}/publish", "POST",
                       {"expected_revision": definition["draft_revision"]})
            instance = employee.call(root + "/process-instances", "POST",
                                     {"definition_id": definition["id"], "idempotency_key": "ci-process-1"}, 201)
            path = root + f"/process-instances/{instance['id']}"
            employee.call(path + "/form-submissions", "POST",
                          {"answers": {"severity": "high"}, "idempotency_key": "ci-request-form"}, 201)
            employee.call(path + "/advance", "POST",
                          {"expected_step_key": "request", "decision": "complete",
                           "idempotency_key": "ci-submit-request"})
            before = admin.call(path)
            assert before["current_step_key"] == "approve", before
            assert before["version"] == 1
            assert len(before["form_submissions"]) == 1
            with closing(sqlite3.connect(db)) as source, closing(sqlite3.connect(backup)) as restored:
                source.backup(restored)
            precheck = inspect_db(db)
            restored_check = inspect_db(backup)
            assert precheck == restored_check and precheck["integrity"] == "ok", (precheck, restored_check)
            assert precheck["foreign_key_errors"] == 0
        finally:
            stop(proc)

        proc, host = start(db)
        try:
            for client in (admin, employee, manager):
                client.host = host
            after = admin.call(path)
            assert after["current_step_key"] == "approve" and after["version"] == 1, after
            employee.call(path + "/advance", "POST",
                          {"expected_step_key": "approve", "decision": "approve",
                           "idempotency_key": "ci-self-approval"}, 403)
            approval = {"expected_step_key": "approve", "decision": "approve",
                        "idempotency_key": "ci-manager-approval"}
            manager.call(path + "/advance", "POST", approval)
            replay = manager.call(path + "/advance", "POST", approval)
            assert replay["current_step_key"] == "execute", replay
            employee.call(path + "/advance", "POST", {"expected_step_key": "execute",
                          "decision": "complete", "idempotency_key": "ci-execute"})
            final = employee.call(path + "/advance", "POST", {"expected_step_key": "verify",
                          "decision": "complete", "idempotency_key": "ci-verify"})
            detail = admin.call(path)
            assert final["status"] == detail["status"] == "completed", detail
            assert len(detail["task_links"]) == 4
            assert all(item["task_status"] == "done" for item in detail["task_links"]), detail
            assert len(detail["step_instances"]) == 4
            assert len(detail["form_submissions"]) == 1
            assert detail["version"] == 1
        finally:
            stop(proc)
        postcheck = inspect_db(db)
        assert postcheck["integrity"] == "ok" and postcheck["foreign_key_errors"] == 0, postcheck
        with closing(sqlite3.connect(backup)) as conn:
            row = conn.execute("SELECT current_step_key,status FROM process_instances WHERE id=?",
                               (instance["id"],)).fetchone()
        assert row == ("approve", "active"), row
        result = {"status": "PASS", "database": "synthetic disposable SQLite only",
                  "restart": "session and process persisted", "approval": "independent authorized approval",
                  "idempotency": "repeated approval did not duplicate transition",
                  "restore": "snapshot preserved pending approval",
                  "steps": len(detail["step_instances"]), "tasks": len(detail["task_links"]),
                  "form_submissions": len(detail["form_submissions"]),
                  "events": len(detail["events"]), "pre_backup": precheck,
                  "restored_backup": restored_check, "final_database": postcheck}
        out = Path(os.environ.get("TASKAFDY_QA_OUTPUT", ROOT / "qa" / "ci_browser"))
        out.mkdir(parents=True, exist_ok=True)
        (out / "ci_restart_recovery.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    run()
