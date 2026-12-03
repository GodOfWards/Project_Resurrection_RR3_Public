#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v6.86 (issue #1294, from the server
diagnostic #1293) with made-up data (no game, no network):
- K16 WholeLines: a thread's text is held until its newline, so another
  thread's line can't land in the middle of it; many threads printing at
  once leave only whole lines; flush() sends an unfinished line;
- K1: --asset-update, --asset-test, --liveries, --news, --server-vars,
  --update-callout, --race-teams, --race-teams-test and --custom-rooms
  given without --answer refuse to start, naming the flag and --answer;
  with --answer, in a report mode, or (--custom-rooms) not given they
  don't;
- K2: --ghosts off and --omp-results off refuse a normal start, not a
  report mode;
- K4: HEAD under /prr/ gets the status and headers and no body (the bytes
  on the wire end with the blank line); GET still gets the body.
- v6.99 (#1353): runs with or without the optional plugins (rr3_attest.py,
  rr3_cc_update.py): --no-attest is given only when rr3_attest.py is
  here; /prr/api/att/check and /prr/update are a plugin's (404 without).
- CC v7.0 (#1357): with the plugins loaded (rr3_attest.py v1.9,
  rr3_cc_update.py v1.1), HEAD on every plugin route (PLUGIN_PATHS), with
  the plugins off (503) and on (405/403), gets no body; HEAD then GET on
  one keep-alive socket: the second answer parses cleanly. Skipped without
  the plugin files.

Usage: python3 tools/tests/rr3_cc_hygiene_test.py
"""
import http.client
import io
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..")
sys.path.insert(0, TOOLS)
import rr3_cc_server as server  # noqa: E402

assert tuple(map(int, server.VERSION.split("."))) >= (6, 86), server.VERSION     # v6.86 or later (v6.87: #1295)


# --- K16: whole lines ---------------------------------------------------------
class Slow(io.StringIO):
    """A stream that yields between writes, so unprotected prints interleave."""
    def write(self, s):
        time.sleep(0)
        return super().write(s)


raw = Slow()
w = server.WholeLines(raw)
a_wrote, b_done = threading.Event(), threading.Event()


def thread_a():
    w.write("A line")
    a_wrote.set()
    b_done.wait(5)
    w.write("\n")


def thread_b():
    a_wrote.wait(5)
    w.write("B line")
    w.write("\n")
    b_done.set()


ta, tb = threading.Thread(target=thread_a), threading.Thread(target=thread_b)
ta.start(), tb.start()
ta.join(), tb.join()
assert raw.getvalue() == "B line\nA line\n", repr(raw.getvalue())

raw = Slow()
w = server.WholeLines(raw)
N, T = 2000, 8


def spam(t):
    for k in range(N):
        print(f"[{t:04d}] line {k} " + "x" * (k % 50), file=w, flush=(k % 3 == 0))


ths = [threading.Thread(target=spam, args=(t,)) for t in range(T)]
for t in ths:
    t.start()
for t in ths:
    t.join()
lines = raw.getvalue().split("\n")
assert lines[-1] == "" and len(lines) == N * T + 1, len(lines)
for ln in lines[:-1]:
    assert ln.count("[") == 1 and ln.startswith("[") and " line " in ln, repr(ln)
for t in range(T):          # each thread's lines in its own order
    mine = [int(ln.split()[2]) for ln in lines[:-1] if ln.startswith(f"[{t:04d}]")]
    assert mine == list(range(N)), t

raw = io.StringIO()
w = server.WholeLines(raw)
print("progress", end="", file=w)
assert raw.getvalue() == ""
w.flush()
assert raw.getvalue() == "progress"
print(" done", file=w)
assert raw.getvalue() == "progress done\n"
assert w.encoding == raw.encoding                 # other attributes from the stream

# --- K1, K2: start_refused ---------------------------------------------------------
def args(**kw):
    d = {m: None for m in server.ANSWER_FLAGS + server.REPORT_MODES}
    d.update(liveries_pack=False, liveries_report=False, stats_report=False, omp_speed_report=False,
             ghost_top_report=False, held_report=False, lb_banned_report=False,
             answer=False, ghosts="data/ghosts", omp_results="data/rr3-omp-results.jsonl")
    d.update(kw)
    return types.SimpleNamespace(**d)


assert server.start_refused(args()) is None                          # nothing given: starts
assert server.start_refused(args(answer=True)) is None
for m in server.ANSWER_FLAGS:
    flag = "--" + m.replace("_", "-")
    why = server.start_refused(args(**{m: "x"}))
    assert why and why.startswith(flag + " ") and "--answer" in why, (m, why)
    assert server.start_refused(args(answer=True, **{m: "x"})) is None, m
    assert server.start_refused(args(held_report=True, **{m: "x"})) is None, m
assert server.start_refused(args(custom_rooms="off")) is not None     # given, even 'off'
assert server.start_refused(args(asset_uptake_report="", news="x")) is None   # report given without MD5
for m in ("ghosts", "omp_results"):
    flag = "--" + m.replace("_", "-")
    why = server.start_refused(args(answer=True, **{m: "off"}))
    assert why and why.startswith(flag + " off"), why
    assert server.start_refused(args(**{m: "off"})) is not None
    assert server.start_refused(args(answer=True, ghost_top_report=True, **{m: "off"})) is None
    assert server.start_refused(args(answer=True, lb_banned_report=True, **{m: "off"})) is None

# The real command line: refused before anything is made (a refusal that failed would
# start a server and hit the timeout).
d = tempfile.mkdtemp()
script = os.path.join(TOOLS, "rr3_cc_server.py")
cases = [([f"--{m.replace('_', '-')}", os.path.join(d, "x")], f"--{m.replace('_', '-')} needs --answer")
         for m in server.ANSWER_FLAGS]
NO_ATT = ["--no-attest"] if os.path.isfile(os.path.join(TOOLS, "rr3_attest.py")) else []     # v6.99 (#1353)
cases += [(["--answer"] + NO_ATT + ["--ghosts", "off"], "--ghosts off works only with a report mode"),
          (["--answer"] + NO_ATT + ["--omp-results", "off"], "--omp-results off works only with a report mode")]
for argv, want in cases:
    p = subprocess.run([sys.executable, script, "--port", "0"] + argv, cwd=d, capture_output=True,
                       text=True, timeout=60)
    assert p.returncode == 1 and want in p.stderr, (argv, p.returncode, p.stdout[-300:], p.stderr[-300:])
assert os.listdir(d) == [], os.listdir(d)         # nothing named 'off' or anything else made

# --- K4: HEAD under /prr/ has no body --------------------------------------------
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"))
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
srv = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times, None, None,
                                                                     frozenset(), friends))
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]


def wire(method, path):
    s = socket.create_connection(("127.0.0.1", port), timeout=10)
    s.sendall(f"{method} {path} HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n".encode())
    data = b""
    while True:
        b = s.recv(65536)
        if not b:
            break
        data += b
    s.close()
    head, _, body = data.partition(b"\r\n\r\n")
    status = int(head.split(b" ")[1])
    length = [int(ln.split(b":")[1]) for ln in head.split(b"\r\n") if ln.lower().startswith(b"content-length:")]
    return status, length, body


for path in ("/prr/api/me", "/prr/api/nothing", "/prr/api/att/check", server.MEMBER_MOVE_PATH,
             "/prr/update"):
    gs, gl, gb = wire("GET", path)
    hs, hl, hb = wire("HEAD", path)
    assert hb == b"", (path, hb)
    assert hs == gs and hl == gl, (path, gs, hs, gl, hl)
    assert gl and gl[0] == len(gb), (path, gl, gb)
assert len(wire("GET", "/prr/api/nothing")[2]) > 0           # a JSON error body for GET
c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)   # keep-alive still works after HEAD
c.request("HEAD", "/prr/api/me")
r = c.getresponse()
r.read()
c.request("GET", "/prr/api/me")
r = c.getresponse()
assert r.status in (200, 401) and len(r.read()) == int(r.getheader("Content-Length")), r.status
srv.shutdown()

# --- CC v7.0 (#1357): HEAD on the plugins' routes has no body -------------------
plugins_here = all(os.path.isfile(os.path.join(TOOLS, m + ".py")) for m in server.PLUGIN_MODULES)
if plugins_here:
    import contextlib
    import rr3_attest as A
    import rr3_cc_update as U

    class Att:
        """Stand-in for rr3_attest.Attestation: nobody is attested."""
        def player_for(self, prefix):
            return None

        def attested(self, key):
            return False

        def new_nonce(self):
            return "n"

    def plugin_server(on):
        if on:
            att = A.CCAttest(server, Att(), token_key=os.urandom(32), asset_gate_enforce=True)
            upd = U.CCUpdate(server, att, types.SimpleNamespace(signers=("devel",), status=lambda: {},
                                                                has_updater=lambda m, n: False))
        else:
            att = A.CCAttest(server, None)
            upd = U.CCUpdate(server, att)
        h = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(
            None, 503, times, None, None, frozenset(), friends, admin_key=os.urandom(32) if on else None,
            plugins=[att, upd]))
        threading.Thread(target=h.serve_forever, daemon=True).start()
        return h

    def keep_alive(port, path):
        """HEAD then GET on one socket: (first answer's head, second answer's status)."""
        s = socket.create_connection(("127.0.0.1", port), timeout=10)
        s.sendall(f"HEAD {path} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
        data = b""
        while b"\r\n\r\n" not in data:
            b = s.recv(65536)
            assert b, (path, data)
            data += b
        head, _, rest = data.partition(b"\r\n\r\n")
        time.sleep(0.2)                     # a body after the head would arrive by now
        s.setblocking(False)
        try:
            rest += s.recv(65536)
        except BlockingIOError:
            pass
        s.setblocking(True)
        assert rest == b"", (path, head, rest)      # nothing after the HEAD answer's blank line
        if b"connection: close" in head.lower():
            s.close()
            return head, None
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n".encode())
        data = b""
        while True:
            b = s.recv(65536)
            if not b:
                break
            data += b
        s.close()
        assert data.startswith(b"HTTP/1."), (path, data[:120])
        head2, _, body2 = data.partition(b"\r\n\r\n")
        length = [int(ln.split(b":")[1]) for ln in head2.split(b"\r\n")
                  if ln.lower().startswith(b"content-length:")]
        assert length and length[0] == len(body2), (path, head2, body2)
        return head, int(head2.split(b" ")[1])

    bodies = 0
    for on in (False, True):
        srv = plugin_server(on)
        port = srv.server_address[1]
        with contextlib.redirect_stdout(io.StringIO()):
            for path in server.PLUGIN_PATHS:
                gs, gl, gb = wire("GET", path)
                hs, hl, hb = wire("HEAD", path)
                assert hs != 404, (on, path, hs)        # the plugin answered
                assert hb == b"", (on, path, hs, hb)
                # (a plugin may answer HEAD otherwise than GET: e.g. the challenge's 405)
                if gl or path != A.ASSET_GATE_PATH:     # the gate's 204 has no length (closes)
                    assert gl and gl[0] == len(gb), (on, path, gl, gb)
                bodies += bool(gb)
                keep_alive(port, path)
        srv.shutdown()
    assert bodies >= 8, bodies              # GET still gets the JSON bodies HEAD must not
    print("rr3_cc_hygiene_test: plugin routes checked (HEAD, keep-alive)")
else:
    print("rr3_cc_hygiene_test: no plugin files: plugin HEAD check skipped")

print("rr3_cc_hygiene_test: OK (whole lines, refused flags, HEAD without a body)")
