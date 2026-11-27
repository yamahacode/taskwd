#!/usr/bin/env python3
"""Launch TaskAFDY on your own computer and open the browser automatically."""
import socket
import threading
import webbrowser
from http.server import ThreadingHTTPServer

import server

def choose_port():
    for port in range(8000, 8020):
        with socket.socket() as test:
            test.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                test.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No free local port between 8000 and 8019.")

def main():
    server.init_db()
    port=choose_port()
    with ThreadingHTTPServer(("127.0.0.1", port), server.Handler) as httpd:
        stop_scheduler, scheduler=server.start_workflow_scheduler()
        url=f"http://127.0.0.1:{port}"
        print("\\n  TaskAFDY Work Management — local workspace", flush=True)
        print("  Running: "+url,flush=True)
        print("  Database: "+str(server.DB_PATH),flush=True)
        print("  The data stays on this computer.",flush=True)
        print("  Press Ctrl+C to stop.\\n",flush=True)
        threading.Timer(1.0,lambda:webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\\nTaskAFDY stopped.",flush=True)
        finally:
            stop_scheduler.set()
            scheduler.join(timeout=2)

if __name__=="__main__":
    main()
