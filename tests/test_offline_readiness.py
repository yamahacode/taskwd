"""Offline-first regression checks for the local TaskAFDY installation.

These tests require only Python's standard library; no internet or cloud credentials.
"""
import http.cookiejar
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener, urlopen

ROOT = Path(__file__).resolve().parents[1]

class OfflineReadiness(unittest.TestCase):
    def test_browser_assets_are_local_and_apis_are_not_cached(self):
        html=(ROOT/"static/index.html").read_text()
        for target in re.findall(r'<(?:script|link)\b[^>]*?(?:src|href)="([^"]+)"',html):
            self.assertTrue(target.startswith("/"),f"Remote asset requires internet: {target}")
            self.assertTrue((ROOT/"static"/target.lstrip("/")).is_file(),target)
        sw=(ROOT/"static/service-worker.js").read_text()
        self.assertIn('url.pathname.startsWith("/api/")',sw)
        self.assertIn('event.request.method!=="GET"',sw)
        self.assertIn("caches.match(event.request)",sw)

    def test_cached_shell_explains_local_server_is_required(self):
        js=(ROOT/"static/app.js").read_text()
        self.assertIn("function renderServerUnavailable()",js)
        self.assertIn("Start TaskAFDY on this computer",js)
        self.assertIn("An internet connection is not required.",js)
        self.assertIn('id="retry-local-server"',js)
        self.assertNotIn('toast("Connected to local server")',js)

    def test_task_records_survive_offline_server_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            database=Path(directory)/"local.sqlite3"
            env=os.environ.copy()
            env["TASKAFDY_DB"]=str(database)
            env["TASKAFDY_GRAPH_SYNC_AUTO"]="0"
            env["TASKAFDY_INTEGRATION_ALLOWED_HOSTS"]=""
            with socket.socket() as listening:
                listening.bind(("127.0.0.1",0))
                port=listening.getsockname()[1]
            base=f"http://127.0.0.1:{port}"
            jar=http.cookiejar.CookieJar()
            client=build_opener(ProxyHandler({}),HTTPCookieProcessor(jar))
            def request(path, method="GET", payload=None, csrf=""):
                req=Request(base+path,
                    data=json.dumps(payload).encode() if method!="GET" else None,
                    method=method,
                    headers={"Content-Type":"application/json","X-CSRF-Token":csrf})
                with client.open(req,timeout=5) as res:
                    return json.loads(res.read().decode())
            def start():
                process=subprocess.Popen(
                    [sys.executable,"server.py","--host","127.0.0.1","--port",str(port)],
                    cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                for _ in range(200):
                    if process.poll() is not None:break
                    try:
                        with urlopen(base+"/api/health",timeout=.2) as res:
                            if res.status==200:return process
                    except (URLError,TimeoutError):time.sleep(.08)
                process.terminate()
                raise AssertionError("Offline local server failed to start")
            first=start()
            try:
                auth=request("/api/auth/register","POST",{
                    "name":"Offline Test","email":"offline@example.test","password":"offline-passphrase-123"})
                wid=auth["workspaces"][0]["id"]
                task=request(f"/api/w/{wid}/tasks","POST",{
                    "title":"Offline record preserved","status":"todo","priority":"medium"},auth["csrf"])
                identifier=task["id"]
                self.assertTrue(database.exists())
            finally:
                first.terminate()
                try:first.wait(timeout=5)
                except subprocess.TimeoutExpired:first.kill();first.wait()
            second=start()
            try:
                state=request("/api/me")
                self.assertEqual(state["user"]["name"],"Offline Test")
                self.assertEqual(next(x for x in request(f"/api/w/{wid}/tasks") if x["id"]==identifier)["title"],
                    "Offline record preserved")
            finally:
                second.terminate()
                try:second.wait(timeout=5)
                except subprocess.TimeoutExpired:second.kill();second.wait()
