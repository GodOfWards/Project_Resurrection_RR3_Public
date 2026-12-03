#!/usr/bin/env python3
"""Checks /time in tools/rr3_cc_server.py v5.36 (issues #197, #325) over HTTP
on 127.0.0.1 (no game):
- GET and POST /time (also with a query string; POST as the game sends it,
  with and without a body) get 200, an empty body and X-Request-Start = the
  server's Unix time in seconds, readable by strtod;
- it is answered without --answer (no times store);
- other paths (GET /, GET /timex, POST /timex) still get --status.
It does not show that the game takes the time; only a test in game with a
lib made with rr3_cc_local.py sync v2 does.

Usage: python3 tools/tests/rr3_cc_time_test.py
"""
import http.client
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_server as server  # noqa: E402

httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]


def get(method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path, body=body)
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, r.getheader("X-Request-Start"), body


for method, path, sent in (("GET", "/time", None), ("GET", "/time?x=1", None),
                           ("POST", "/time", None), ("POST", "/time", b""), ("POST", "/time?x=1", b"abc")):
    before = time.time()
    status, stamp, body = get(method, path, sent)
    after = time.time()
    assert status == 200 and body == b"", (status, body)
    assert stamp is not None, "no X-Request-Start"
    assert before - 0.01 <= float(stamp) <= after + 0.01, (before, stamp, after)

for method, path in (("GET", "/"), ("GET", "/timex"), ("POST", "/timex")):
    status, stamp, _ = get(method, path)
    assert status == 503 and stamp is None, (method, path, status, stamp)

httpd.shutdown()
print("rr3_cc_time_test: all checks passed")
