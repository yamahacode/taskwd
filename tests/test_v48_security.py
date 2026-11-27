"""Security regressions: access control, CSRF, origin/host checks, secrets."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler
from test_forms import Client
import server

class SecurityV48(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.old=server.DB_PATH
        server.DB_PATH=Path(cls.temp.name)/"security.sqlite3"
        server.init_db()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
        cls.port=cls.http.server_address[1]
        cls.admin=Client(cls.port)
        cls.ws=cls.admin.signup("Owner")
        cls.member=Client(cls.port)
        cls.member.signup("Worker")
        email=cls.member.request("/api/me")["user"]["email"]
        cls.admin.request(f"/api/w/{cls.ws}/members","POST",{"email":email,"role":"member"})
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close()
        server.DB_PATH=cls.old
        cls.temp.cleanup()
    def request_raw(self,path,method="GET",payload=None,headers=None):
        h={"Content-Type":"application/json",**(headers or {})}
        req=Request(f"http://127.0.0.1:{self.port}"+path,
                    data=json.dumps(payload or {}).encode() if method!="GET" else None,
                    method=method,headers=h)
        try:
            with build_opener(ProxyHandler({})).open(req,timeout=8) as r:
                return r.status,dict(r.headers)
        except HTTPError as e:
            return e.code,dict(e.headers)
    def test_no_session_cannot_read_workspace_information(self):
        self.assertEqual(self.request_raw(f"/api/w/{self.ws}/tasks")[0],401)
        self.assertEqual(self.request_raw(f"/api/w/{self.ws}/workflow-jobs")[0],401)
    def test_member_cannot_administer_database_or_workflows(self):
        base=f"/api/w/{self.ws}"
        self.member.request(base+"/data-setup",error=403)
        self.member.request(base+"/workflow-jobs",error=403)
        self.member.request(base+"/audit-integrity",error=403)
    def test_session_write_requires_csrf(self):
        self.assertEqual(self.admin.request(f"/api/w/{self.ws}/tasks","POST",
                     {"title":"Allowed task"})["ok"],True)
        # A cookie without X-CSRF-Token is insufficient.
        cookies=next(x.cookiejar for x in self.admin.opener.handlers if hasattr(x,"cookiejar"))
        auth="; ".join(c.name+"="+c.value for c in cookies)
        status,_=self.request_raw(f"/api/w/{self.ws}/tasks","POST",{"title":"Forbidden"},
                                  {"Cookie":auth})
        self.assertEqual(status,403)
    def test_cross_origin_and_host_validation(self):
        cookies=next(x.cookiejar for x in self.admin.opener.handlers if hasattr(x,"cookiejar"))
        auth="; ".join(c.name+"="+c.value for c in cookies)
        path=f"/api/w/{self.ws}/tasks"
        status,_=self.request_raw(path,"POST",{"title":"Forbidden"},
                   {"Cookie":auth,"X-CSRF-Token":self.admin.csrf,"Origin":"https://untrusted.invalid"})
        self.assertEqual(status,403)
        status,_=self.request_raw("/api/health","GET",headers={"Host":"attacker.invalid"})
        self.assertEqual(status,403)
    def test_admin_can_verify_audit_integrity(self):
        result=self.admin.request(f"/api/w/{self.ws}/audit-integrity")
        self.assertEqual(result,{"ok":True,"issues":[]})

    def test_private_data_response_is_not_cached(self):
        # Response must include no-store for authenticated private APIs.
        result=self.admin.request(f"/api/w/{self.ws}/tasks")
        self.assertIsInstance(result,list)
        status,headers=self.request_raw(f"/api/w/{self.ws}/tasks","GET")
        self.assertEqual(status,401)
        self.assertEqual(headers.get("Cache-Control"),"no-store")
