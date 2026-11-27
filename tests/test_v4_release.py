"""v4 release regression checks: permissions, ownership, personalization and delivery."""
import email
import os
import secrets
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from test_forms import Client, server

ROOT=Path(__file__).resolve().parents[1]

class SMTPCollector(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"220 taskafdy-local-smtp ESMTP ready\r\n")
        data=[]
        in_data=False
        while True:
            line=self.rfile.readline()
            if not line:break
            if in_data:
                if line.strip()==b".":
                    self.server.messages.append(b"".join(data))
                    in_data=False
                    data=[]
                    self.wfile.write(b"250 Queued\r\n")
                else:
                    data.append(line[1:] if line.startswith(b"..") else line)
                continue
            upper=line.upper()
            if upper.startswith((b"EHLO",b"HELO")):
                self.wfile.write(b"250-localhost\r\n250 SIZE 3000000\r\n")
            elif upper.startswith((b"MAIL FROM:", b"RCPT TO:")):
                self.wfile.write(b"250 OK\r\n")
            elif upper.startswith(b"DATA"):
                in_data=True
                self.wfile.write(b"354 End with dot\r\n")
            elif upper.startswith(b"QUIT"):
                self.wfile.write(b"221 Bye\r\n")
                break
            elif upper.startswith(b"NOOP"):
                self.wfile.write(b"250 OK\r\n")
            else:
                self.wfile.write(b"500 unsupported\r\n")

class ReleaseFeatures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        server.DB_PATH=Path(cls.tmp.name)/"workspace.sqlite3"
        server.init_db()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.port=cls.http.server_address[1]
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        self.owner=Client(self.port)
        self.wid=self.owner.signup("Owner")
        self.root=f"/api/w/{self.wid}"

    def join(self,role="member"):
        other=Client(self.port)
        other.signup("Employee")
        uid=other.request("/api/me")["user"]["id"]
        mail=other.request("/api/me")["user"]["email"]
        self.owner.request(self.root+"/members","POST",{"email":mail,"role":role})
        return other,uid

    def test_team_admin_role_changes_and_ownership_protection(self):
        employee,uid=self.join()
        viewer,viewer_id=self.join("viewer")
        self.assertEqual(self.owner.request(self.root+f"/members/{viewer_id}","PATCH",{"role":"member"})["role"],"member")
        self.assertEqual(next(x for x in self.owner.request(self.root+"/members") if x["id"]==viewer_id)["role"],"member")
        self.assertEqual(employee.request(self.root+f"/members/{viewer_id}","DELETE",error=403)["error"],"Admin permissions required")
        own_id=self.owner.request("/api/me")["user"]["id"]
        self.owner.request(self.root+f"/members/{own_id}","DELETE",error=409)
        self.owner.request(self.root+f"/members/{own_id}","PATCH",{"role":"admin"},error=409)
        task=self.owner.request(self.root+"/tasks","POST",{"title":"Assigned to employee","assigned_to":uid})["id"]
        self.assertEqual(self.owner.request(self.root+f"/members/{uid}","DELETE")["ok"],True)
        self.assertEqual(self.owner.request("/api/tasks/"+str(task))["assigned_to"],None)
        self.assertEqual(employee.request(self.root+"/tasks",error=404)["error"],"Workspace not found")

    def test_personal_task_scope(self):
        employee,uid=self.join()
        owner_id=self.owner.request("/api/me")["user"]["id"]
        self.owner.request(self.root+"/tasks","POST",{"title":"Owner task","assigned_to":owner_id})
        self.owner.request(self.root+"/tasks","POST",{"title":"Employee task","assigned_to":uid})
        self.assertEqual({x["title"] for x in employee.request(self.root+"/tasks?scope=mine")},{"Employee task"})
        self.assertEqual({x["title"] for x in self.owner.request(self.root+"/tasks?scope=mine")},{"Owner task"})
        self.assertGreaterEqual(len(employee.request(self.root+"/tasks?scope=all")),2)
        employee.request(self.root+"/tasks?scope=invalid",error=400)

    def test_security_headers(self):
        from urllib.request import urlopen
        with urlopen(f"http://127.0.0.1:{self.port}/") as response:
            self.assertEqual(response.headers.get("X-Frame-Options"),"DENY")
            self.assertTrue(response.headers.get("Content-Security-Policy"))
            self.assertEqual(response.headers.get("Referrer-Policy"),"same-origin")

    def test_smtp_delivery_to_actual_local_test_server(self):
        collector=socketserver.ThreadingTCPServer(("127.0.0.1",0), SMTPCollector)
        collector.daemon_threads=True
        collector.messages=[]
        thread=threading.Thread(target=collector.serve_forever,daemon=True);thread.start()
        try:
            client=self.owner.request(self.root+"/clients","POST",{"name":"Test Client","email":"receiver@example.test"})["id"]
            inv=self.owner.request(self.root+"/invoices","POST",{"client_id":client,"issued_on":"2026-11-01",
                "due_on":"2026-12-01","items":[{"description":"Service","qty":1,"unit_price":"20"}]})["id"]
            env={"TASKAFDY_SMTP_HOST":"127.0.0.1","TASKAFDY_SMTP_PORT":str(collector.server_address[1]),
                 "TASKAFDY_SMTP_SECURITY":"plain","TASKAFDY_SMTP_FROM":"billing@example.test"}
            with patch.dict(os.environ,env):
                sent=self.owner.request(f"/api/invoices/{inv}/send","POST",{})
                self.assertEqual(sent["sent_to"],"receiver@example.test")
            self.assertEqual(len(collector.messages),1)
            msg=email.message_from_bytes(collector.messages[0])
            self.assertTrue(any(p.get_content_type()=="application/pdf" for p in msg.walk()))
            self.assertIsNotNone(self.owner.request(f"/api/invoices/{inv}")["sent_at"])
        finally:
            collector.shutdown();collector.server_close()

    def test_smtp_failure_does_not_mark_invoice_sent(self):
        client=self.owner.request(self.root+"/clients","POST",{"name":"Other Client","email":"recipient@example.test"})["id"]
        inv=self.owner.request(self.root+"/invoices","POST",{"client_id":client,"issued_on":"2026-11-01",
             "due_on":"2026-12-01","items":[{"description":"Service","qty":1,"unit_price":"20"}]})["id"]
        env={"TASKAFDY_SMTP_HOST":"127.0.0.1","TASKAFDY_SMTP_PORT":"1",
             "TASKAFDY_SMTP_SECURITY":"plain","TASKAFDY_SMTP_FROM":"billing@example.test"}
        with patch.dict(os.environ,env):
            self.owner.request(f"/api/invoices/{inv}/send","POST",{},error=502)
        self.assertIsNone(self.owner.request(f"/api/invoices/{inv}")["sent_at"])

    def test_backup_integrity_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"backup.sqlite3"
            env={**os.environ,"TASKAFDY_DB":str(server.DB_PATH)}
            result=subprocess.run([sys.executable,str(ROOT/"manage.py"),"backup","--output",str(target)],
                                  capture_output=True,text=True,env=env)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue(target.exists())
            self.assertFalse(Path(str(target)+"-wal").exists(),"Backup must be self-contained")
            self.assertFalse(Path(str(target)+"-shm").exists(),"Backup must be self-contained")
            result=subprocess.run([sys.executable,str(ROOT/"manage.py"),"verify","--file",str(target)],
                                  capture_output=True,text=True,env=env)
            self.assertEqual(result.returncode,0,result.stderr)
            # Recover a backup into a separate, offline database, and validate its records.
            restore_dest=Path(tmp)/"offline-restored.sqlite3"
            restore_env={**env,"TASKAFDY_DB":str(restore_dest)}
            outcome=subprocess.run([sys.executable,str(ROOT/"manage.py"),"restore","--input",
                                    str(target),"--server-stopped"],
                                   capture_output=True,text=True,env=restore_env)
            self.assertEqual(outcome.returncode,0,outcome.stderr)
            import sqlite3
            with sqlite3.connect(str(restore_dest)) as restored:
                self.assertGreater(restored.execute("SELECT count(*) FROM users").fetchone()[0],0)
            # Restore requires explicit acknowledgement, even for an offline target.
            denied=subprocess.run([sys.executable,str(ROOT/"manage.py"),"restore","--input",
                                   str(target)],capture_output=True,text=True,env=restore_env)
            self.assertNotEqual(denied.returncode,0)
            # Recovery from a corrupted destination must still succeed.
            restore_dest.write_bytes(b"invalid-SQLite-file")
            outcome=subprocess.run([sys.executable,str(ROOT/"manage.py"),"restore","--input",
                                    str(target),"--server-stopped"],
                                   capture_output=True,text=True,env=restore_env)
            self.assertEqual(outcome.returncode,0,outcome.stderr)
            with sqlite3.connect(str(restore_dest)) as restored:
                self.assertGreater(restored.execute("SELECT count(*) FROM users").fetchone()[0],0)
            self.assertTrue(any((Path(tmp)/"backups").glob("before-restore-*.sqlite3")))

    def test_smtp_bad_port_rejected_before_delivery(self):
        client=self.owner.request(self.root+"/clients","POST",
            {"name":"Port Test","email":"test@example.test"})["id"]
        inv=self.owner.request(self.root+"/invoices","POST",
            {"client_id":client,"issued_on":"2026-11-01","due_on":"2026-12-01",
            "items":[{"description":"Service","qty":1,"unit_price":"20"}]})["id"]
        with patch.dict(os.environ,{"TASKAFDY_SMTP_HOST":"localhost","TASKAFDY_SMTP_PORT":"invalid",
                                    "TASKAFDY_SMTP_FROM":"billing@example.test"}):
            self.owner.request(f"/api/invoices/{inv}/send","POST",{},error=400)
        self.assertIsNone(self.owner.request(f"/api/invoices/{inv}")["sent_at"])

    def test_host_header_rejected(self):
        from urllib.request import Request, urlopen
        from urllib.error import HTTPError
        req=Request(f"http://127.0.0.1:{self.port}/api/health",headers={"Host":"outside.invalid"})
        with self.assertRaises(HTTPError) as ctx: urlopen(req)
        self.assertEqual(ctx.exception.code,403)

if __name__=="__main__":unittest.main()
