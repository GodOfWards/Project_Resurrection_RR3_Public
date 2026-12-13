#!/usr/bin/env python3
"""Checks the limits of tools/rr3_cc_server.py v5.1-v5.12, v5.81, v5.83, v6.87 and rr3_cc_blob.py
(issue #143, analysis/server-safety.md) with made-up requests (no game;
HTTP only on 127.0.0.1):
- unwrap() accepts what the game sends (XOR around zlib, zlib, plain)
  and refuses, quickly, nested XOR layers (v5.0 took 11.5 s for 30 KB);
- a zlib body that unpacks past its declared size or past 4 MB is
  refused (v5.0 unpacked 200 KB into 200 MB);
- a Time Trial result with PR NaN, infinity, over 1000 or below 0, or a
  negative car id is not stored; a sane one is; a bad entry already in
  the times file is not sent;
- over HTTP: Content-Length over 1 MB (syncs: 8 MB, v5.40) gets 413, a negative or non-number
  one 400, a chunked sync over 8 MB 413, a bad chunk size 400; the
  server still answers afterwards; the handler has a socket timeout;
- v5.10 (8.5): with --max-connections 2, a third connection is closed at
  once and served again once one closes; a request dripping in byte by
  byte is cut off at the whole-request deadline (REQUEST_S);
- v5.81 (#248): with 1 remote and 2 local slots, a second phone
  connection (from 127.0.0.2) and a third local one are each closed and
  logged with their pool; a phone is served while every local slot is
  taken; --local-connections 0 keeps one shared pool;
- v5.83 (#248): defaults 256 phone slots, listen queue 512, keep-alive
  2 s, no per-IP cap; the first request keeps the 30 s read timeout, an
  idle connection is closed after --keepalive-s, 0 closes after every
  answer (Connection: close); --per-ip caps one IP's phone connections
  (not this machine's); the "slots:" line counts busy/peak slots,
  refusals, requests and the slowest one, and "slow:" lines and the
  timing never show a query or a save/ghost key; the lock times its waits;
- v6.87 (#1295): the lock watchdog logs a hold longer than --lock-watch-s
  with the holder's thread, request and stack (once, again only after
  LOCK_WATCH_EVERY_S) and its length at the release; short holds log
  nothing; 0 = off;
- v5.12 (item 6): one IP adds at most NEW_PLAYERS_PER_IP new players an
  hour (known players and other IPs still served; 0 = no cap); a player
  has at most SLOTS_PER_PLAYER open ghost upload keys and all players
  SLOTS_MAX; a leaderboard sends the LB_ROWS fastest rows plus the asking
  player's own, with the full player count; with --events, results and
  ghosts for other events are dropped; --names is re-read only when it
  changes.

Usage: python3 tools/tests/rr3_cc_limits_test.py
"""
import contextlib
import http.client
import http.server
import io
import json
import math
import os
import socket
import struct
import sys
import tempfile
import threading
import time
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
from rr3_ghost_sample import make_ghost  # noqa: E402

EVENT = 65371


def request(android_id, results=()):
    """A sync request with a 10451 upload of (car, pr, lap_ms) results
    and a 10477 leaderboard request."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    subs = b""
    if results:
        p = blob.u32(len(results)) + b"".join(
            blob.RACE_RECORD.pack(7469, EVENT + i, blob.MODE_TIME_TRIAL, 0, 0, 0, ms,
                                  0, 0, car, 0, pr, 0, 0, 0, 0, 0)
            for i, (car, pr, ms) in enumerate(results))
        subs += blob.u32(10451, 4933, 0, len(p)) + p
    p = blob.u32(0, 1, EVENT, 1, 1, 0, 0)
    subs += blob.u32(10477, 3573, 0, len(p)) + p
    return blob.wrap(blob.wrap(h + subs, 1), 2)


def refused(body, words):
    try:
        blob.unwrap(body)
    except (ValueError, zlib.error) as e:
        assert words in str(e), e
        return
    raise AssertionError(f"accepted, expected {words!r}")


# unwrap: what the game sends, and what it refuses
for mode in ((1, 2), (1,), (0,)):
    b = b"plain body"
    for m in mode:
        b = blob.wrap(b, m)
    assert blob.unwrap(b) == (b"plain body", list(reversed(mode))), mode
b = blob.wrap(blob.wrap(blob.wrap(os.urandom(30000), 1), 2), 2)   # v5.0 unwrapped any number
t = time.monotonic()
refused(b, "nested XOR")
assert time.monotonic() - t < 1, "nested layers not refused quickly"
bomb = blob.wrap(b"\0" * (64 << 20), 1)                             # 64 MB, declared
refused(bomb, "over the limit")
lie = struct.pack("<I", 100) + zlib.compress(b"\0" * (64 << 20))    # declares 100 bytes
refused(struct.pack("<II", blob.checksum(lie), 1) + lie, "size mismatch")
short = struct.pack("<I", 100) + zlib.compress(b"\0" * 10)
refused(struct.pack("<II", blob.checksum(short), 1) + short, "size mismatch")

# results: only sane car ids and PRs are stored
d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"))
bad = [(483, math.nan, 60000), (483, math.inf, 60000), (483, -math.inf, 60000),
       (483, 1e9, 60000), (483, -1.0, 60000), (-1, 50.0, 60000)]
_, info = server.answer_for(request("aaaaaaaaaaaaaaaa", bad + [(483, 66.9, 61000)]), times)
stored = {int(e): v for e, v in times.data.items()}
assert list(stored) == [EVENT + len(bad)], stored
assert "stored 1 new best" in info, info
# a bad entry already in the file (from v5.0) is not sent; an event with only bad ones gets no rows (v5.30)
times.data[str(EVENT)] = {"h:bad": dict(name="x", time_ms=1, car=483, pr=math.nan, date="2026-10-21"),
                          "h:bad2": dict(name="y", time_ms=2, car=-1, pr=50.0, date="2026-10-21")}
rows, me = times.rows(EVENT, "h:me")
assert rows == [] and me == -1, rows
times.data[str(EVENT)]["h:good"] = dict(name="z", time_ms=3, car=483, pr=50.0, date="2026-10-21")
times.save([EVENT])     # CC v7.41 (#1413 F11): a stored time drops the event's cached board (add_history does)
rows, _ = times.rows(EVENT, "h:me")
assert [r["key"] for r in rows] == ["h:good"], rows

# HTTP limits
assert server.make_handler(None, 503).timeout == server.TIMEOUT_S > 0
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]


def raw(head, body=b""):
    """Send raw HTTP; return the status code."""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.sendall(head.encode() + body)
        return int(s.recv(1024).split()[1])


def post(body):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("POST", "/CC_Sync.php", body)
    r = c.getresponse()
    return r.status, r.read()


out = io.StringIO()
with contextlib.redirect_stdout(out):
    big = server.SYNC_MAX_BODY + 1                                 # v5.40: syncs up to 8 MB
    assert raw(f"POST /CC_Sync.php HTTP/1.1\r\nHost: x\r\nUser-Agent: RealRacing3/14.0.1 CFNetwork/1 Darwin/2\r\n"
               f"Content-Length: {big}\r\n\r\n") == 413
    assert f"length {big}; ua RealRacing3/14.0.1 CFNetwork/1 Darwin/2" in out.getvalue(), out.getvalue()
    assert raw(f"PUT /ghosts/x HTTP/1.1\r\nHost: x\r\nContent-Length: {server.MAX_BODY + 1}\r\n\r\n") == 413, \
        "non-sync bodies keep the 1 MB limit"
    two_mb = 2 << 20                                                # an iOS-sized sync is read, not refused
    assert raw(f"POST /CC_Sync.php HTTP/1.1\r\nHost: x\r\nContent-Length: {two_mb}\r\n\r\n",
               b"a" * two_mb) != 413
    assert raw("POST /CC_Sync.php HTTP/1.1\r\nHost: x\r\nContent-Length: -1\r\n\r\n") == 400
    assert raw("POST /CC_Sync.php HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n") == 400
    chunk = b"%x\r\n" % (600 << 10) + b"a" * (600 << 10) + b"\r\n"
    assert raw("POST /CC_Sync.php HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n",
               chunk * 14 + b"0\r\n\r\n") == 413                   # 8.4 MB > SYNC_MAX_BODY
    assert raw("POST /CC_Sync.php HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n",
               b"zz\r\n") == 400
    status, reply = post(request("bbbbbbbbbbbbbbbb"))
    assert status == 200 and reply, status
    status, _ = post(b)                                             # nested layers: recorded, not answered
    assert status == 503, status
httpd.shutdown()

# v5.10 (8.5): connection cap and whole-request deadline
capped = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times), 2)
threading.Thread(target=capped.serve_forever, daemon=True).start()
cport = capped.server_address[1]
with contextlib.redirect_stdout(io.StringIO()) as log:
    idle = [socket.create_connection(("127.0.0.1", cport), timeout=5) for _ in range(2)]
    time.sleep(0.3)                                 # both are being handled (waiting for a request line)
    third = socket.create_connection(("127.0.0.1", cport), timeout=5)
    t0 = time.monotonic()
    assert third.recv(100) == b"" and time.monotonic() - t0 < 2, "third connection not closed"
    third.close()
    for c in idle:
        c.close()
    time.sleep(0.3)                                 # slots released
    c = http.client.HTTPConnection("127.0.0.1", cport, timeout=10)
    c.request("POST", "/CC_Sync.php", b"")
    assert c.getresponse().status == 503            # served again
    c.close()
assert "refused: 1 so far (all 2 slots busy)" in log.getvalue(), log.getvalue()
server.REQUEST_S, saved_deadline = 1, server.REQUEST_S
try:
    slow = socket.create_connection(("127.0.0.1", cport), timeout=5)
    slow.sendall(b"POST /CC_Sync.php HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n")
    t0, cut = time.monotonic(), None
    while time.monotonic() - t0 < 4:
        try:
            slow.sendall(b"1\r\na\r\n")         # one byte every 0.2 s, each read well inside TIMEOUT_S
        except OSError:
            cut = time.monotonic() - t0
            break
        slow.settimeout(0.2)
        try:
            if slow.recv(100) == b"":
                cut = time.monotonic() - t0
                break
        except socket.timeout:
            pass
        except OSError:
            cut = time.monotonic() - t0
            break
    assert cut is not None and cut < 3, f"slow request not cut off ({cut})"
    slow.close()
finally:
    server.REQUEST_S = saved_deadline
capped.shutdown()

# v5.81 (#248): connections from this machine (Caddy) have their own slots.
# 127.0.0.2 is loopback on Linux but not "this machine" to CC: a phone.
split = server.CappedHTTPServer(("0.0.0.0", 0), server.make_handler(None, 503, times), 1, 2)
threading.Thread(target=split.serve_forever, daemon=True).start()
sport = split.server_address[1]


def refused(c):
    t0 = time.monotonic()
    try:
        return c.recv(100) == b"" and time.monotonic() - t0 < 2
    except OSError:
        return True


with contextlib.redirect_stdout(io.StringIO()) as log:
    phone = socket.create_connection(("127.0.0.1", sport), timeout=5, source_address=("127.0.0.2", 0))
    local = [socket.create_connection(("127.0.0.1", sport), timeout=5) for _ in range(2)]
    time.sleep(0.3)                                 # 1 remote + 2 local slots taken
    phone2 = socket.create_connection(("127.0.0.1", sport), timeout=5, source_address=("127.0.0.2", 0))
    assert refused(phone2), "second phone connection not closed (remote pool of 1)"
    local3 = socket.create_connection(("127.0.0.1", sport), timeout=5)
    assert refused(local3), "third local connection not closed (local pool of 2)"
    for c in [phone2, local3, phone]:
        c.close()
    time.sleep(0.3)
    # local pool still full: a phone gets in anyway (the point of v5.81)
    c = http.client.HTTPConnection("127.0.0.1", sport, timeout=10, source_address=("127.0.0.2", 0))
    c.request("POST", "/CC_Sync.php", b"")
    assert c.getresponse().status == 503, "phone not served while Caddy's slots are full"
    c.close()
    for c in local:
        c.close()
    time.sleep(0.3)
    c = http.client.HTTPConnection("127.0.0.1", sport, timeout=10)
    c.request("POST", "/CC_Sync.php", b"")
    assert c.getresponse().status == 503, "local connection not served again"
    c.close()
out = log.getvalue()
assert "refused: 1 so far (all 1 slots busy)" in out, out
assert "refused: 1 so far (all 2 local slots busy)" in out, out
split.shutdown()
assert split.slots_for(("127.0.0.1", 1))[1] and split.slots_for(("::1", 1))[1]
assert not split.slots_for(("203.0.113.5", 1))[1]
shared = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times), 3, 0)
assert shared.slots_for(("127.0.0.1", 1)) == (shared.slots, False), "local 0: one shared pool"
shared.server_close()

# v5.83 (#248): listen queue, short keep-alive, per-IP cap, timing and the "slots:" line
assert server.MAX_CONNECTIONS == 256 and server.LISTEN_QUEUE == 512 and server.KEEPALIVE_S == 2
assert server.PER_IP == 0, "per-IP cap must be off by default"
q = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times), 3, 0)
assert q.request_queue_size == 512, q.request_queue_size
q.server_close()
q = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times), 3, 0, listen_queue=7)
assert q.request_queue_size == 7
q.server_close()


def served(c, path="/CC_Sync.php"):
    c.request("POST", path, b"")
    r = c.getresponse()
    r.read()
    return r


def closed_within(sock, limit):
    """True if the server closes sock within limit seconds."""
    sock.settimeout(limit)
    try:
        return sock.recv(100) == b""
    except socket.timeout:
        return False
    except OSError:
        return True


ka = server.CappedHTTPServer(("0.0.0.0", 0), server.make_handler(None, 503, times), 4, 2,
                             keepalive_s=0.5, per_ip=1)
threading.Thread(target=ka.serve_forever, daemon=True).start()
kport = ka.server_address[1]
server.SLOW_MS, saved_slow = 0, server.SLOW_MS      # every request gets a "slow:" line here
try:
    with contextlib.redirect_stdout(io.StringIO()) as log:
        # the first request keeps TIMEOUT_S: a phone that waits 1 s (> keep-alive) is still served
        c = http.client.HTTPConnection("127.0.0.1", kport, timeout=10, source_address=("127.0.0.2", 0))
        c.connect()
        time.sleep(1)
        assert served(c).status == 503, "first request not served after 1 s"
        assert served(c).status == 503, "second request within the keep-alive not served"
        t0 = time.monotonic()
        assert closed_within(c.sock, 3), "idle connection not closed after --keepalive-s"
        assert time.monotonic() - t0 < 2, f"closed after {time.monotonic() - t0:.1f} s, not ~0.5 s"
        c.close()
        time.sleep(0.2)
        assert ka.busy == {False: 0, True: 0} and ka.ip_open == {}, (ka.busy, ka.ip_open)
        # per-IP cap 1: a second phone connection from the same IP is closed, another IP is served
        hold = socket.create_connection(("127.0.0.1", kport), timeout=5, source_address=("127.0.0.2", 0))
        time.sleep(0.3)
        again = socket.create_connection(("127.0.0.1", kport), timeout=5, source_address=("127.0.0.2", 0))
        assert refused(again), "second connection from one IP not closed (--per-ip 1)"
        again.close()
        other = http.client.HTTPConnection("127.0.0.1", kport, timeout=10, source_address=("127.0.0.3", 0))
        assert served(other).status == 503, "another IP not served"
        other.close()
        locs = [http.client.HTTPConnection("127.0.0.1", kport, timeout=10) for _ in range(2)]
        for lc in locs:                             # this machine (Caddy) is never capped per IP
            lc.connect()
        assert all(served(lc).status == 503 for lc in locs), "local connections capped per IP"
        for lc in locs:
            lc.close()
        hold.close()
        time.sleep(0.8)
        line = ka.stats_line()
        assert "phone 0 busy (peak 2 of 4)" in line and "local 0 (peak 2 of 2)" in line, line
        assert "refused this minute: 0 phone, 0 local, 1 per-IP" in line, line
        assert "5 requests" in line and "(POST /CC_Sync.php)" in line, line
        assert "most from one IP 1 (cap 1)" in line, line
        line = ka.stats_line()                      # a new minute starts at zero
        assert "0 requests" in line and "1 per-IP" not in line.split("(since")[0], line
    out = log.getvalue()
    assert "refused: 1 so far (per-IP cap 1 reached)" in out, out
    assert "slow: POST /CC_Sync.php from 127.0.0.2 took" in out, out
finally:
    server.SLOW_MS = saved_slow
ka.shutdown()
ka.server_close()

# --keepalive-s 0: every answer says Connection: close and the connection ends
k0 = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times), 2, 0, keepalive_s=0)
threading.Thread(target=k0.serve_forever, daemon=True).start()
with contextlib.redirect_stdout(io.StringIO()):
    c = http.client.HTTPConnection("127.0.0.1", k0.server_address[1], timeout=10)
    r = served(c)
    assert r.getheader("Connection") == "close", r.getheaders()
    assert c.sock is None or closed_within(c.sock, 2), "connection not closed with keep-alive 0"
    c.close()
k0.shutdown()
k0.server_close()

# the timing lines never show a query (login codes) or a save/ghost key
H = server.make_handler(None, 503, times)
h = H.__new__(H)
for path, shown in (("/prr/login?code=SECRET", "/prr/login"), ("/save/abcdef0123", "/save/..."),
                    ("/ghost/k?x=1", "/ghost/..."), ("/rr3/live/asset_list/x.bin", "/rr3/live/...")):
    h.path = path
    assert h.log_path() == shown, (path, h.log_path())

# the server lock counts its waits per thread
tl = server.TimedLock()
tl.take_wait()
tl.acquire()
threading.Timer(0.3, tl.release).start()
with tl:
    pass
assert tl.take_wait() >= 0.25 and tl.take_wait() == 0.0

# v6.39 (#1008): and how long each thread held it
tl.take_held()
with tl:
    time.sleep(0.2)
assert tl.take_held() >= 0.15 and tl.take_held() == 0.0
held = []
t2 = threading.Thread(target=lambda: (tl.acquire(), time.sleep(0.2), tl.release(), held.append(tl.take_held())))
t2.start()
t2.join()
assert held[0] >= 0.15 and tl.take_held() == 0.0, "per thread"

# v6.87 (#1295): the lock watchdog names a long holder, its request and its stack
wl = server.TimedLock()
assert wl.holder is None and server.lock_holder_line(wl) is None
lines = []
assert server.start_lock_watch(wl, 0) is None, "0 = off"
server.start_lock_watch(wl, after=0.3, every=0.5, log=lambda t, **k: lines.append(t), tick=0.05)


def slow_holder():
    server.REQUEST_WHAT[threading.get_ident()] = "POST /CC_Sync.php"
    with wl:
        time.sleep(1.0)
    server.REQUEST_WHAT.pop(threading.get_ident(), None)


ht = threading.Thread(target=slow_holder, name="holder-test")
ht.start()
ht.join()
held_lines = [x for x in lines if " lock: held " in x and "released" not in x]
assert 1 <= len(held_lines) <= 2, lines                 # at 0.3 s, again after 0.5 s (not every tick)
assert "by holder-test (POST /CC_Sync.php): " in held_lines[0], held_lines[0]
assert "slow_holder" in held_lines[0], "the holder's stack, newest first: " + held_lines[0]
rel = [x for x in lines if x.endswith(", released")]
assert len(rel) == 1 and "by holder-test (POST /CC_Sync.php)" in rel[0], lines
lines.clear()
with wl:                                                # a short hold: no line
    time.sleep(0.05)
time.sleep(0.2)
assert not lines and wl.holder is None, lines

# v6.39 (#1008): /time numbers its log line without the server lock
th = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times))
threading.Thread(target=th.serve_forever, daemon=True).start()
with server.lock:
    c = http.client.HTTPConnection("127.0.0.1", th.server_address[1], timeout=3)
    c.request("GET", "/time")
    r = c.getresponse()
    assert r.status == 200 and r.getheader("X-Request-Start"), "answered while another thread holds the lock"
    c.close()
th.shutdown()

# v6.39 (#1008): the slots: line names the longest lock holder of the minute
st = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times), 8)
st.note_request(50, 0, "POST /time", 0)
st.note_request(900, 10, "POST /CC_Sync.php", 750)
line = st.stats_line()
assert "lock held max 750 ms (POST /CC_Sync.php)" in line, line
st.server_close()


# v5.12 (item 6): fake-player caps
def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


d = tempfile.mkdtemp()
t6 = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                  members_path=os.path.join(d, "members.json"), new_per_ip=3)
ids = [f"{i:016x}" for i in range(1, 6)]
for a in ids[:3]:
    assert server.answer_for(request(a), t6, ip="10.0.0.1")[0] is not None
reply, info = server.answer_for(request(ids[3]), t6, ip="10.0.0.1")
assert reply is None and "refused" in info, info
assert len(t6.members) == 3
assert server.answer_for(request(ids[0]), t6, ip="10.0.0.1")[0] is not None    # known player: served
assert server.answer_for(request(ids[3]), t6, ip="10.0.0.2")[0] is not None    # other IP
assert t6.allow_new("h:new", "10.0.0.1", now=time.time() + server.NEW_PLAYER_WINDOW_S + 1)
t6.new_per_ip = 0
assert all(t6.allow_new(f"h:x{i}", "10.0.0.3") for i in range(50))

g = server.Ghosts(os.path.join(d, "ghosts"), None)
keys = [g.new_slot("h:a", 1000, "x")[0] for _ in range(5)]
assert set(g.slots) == set(keys[-server.SLOTS_PER_PLAYER:]), g.slots
saved_max, server.SLOTS_MAX = server.SLOTS_MAX, 4
try:
    for i in range(10):
        g.new_slot(f"h:p{i}", 2000 + i, "x")
    assert len(g.slots) == 4, len(g.slots)
finally:
    server.SLOTS_MAX = saved_max

rows = [dict(i88=i) for i in range(250)]
assert server.top_rows(rows, 5, 100) == (rows[:100], 5)
assert server.top_rows(rows, 200, 100) == (rows[:100] + [rows[200]], 100)
assert server.top_rows(rows, -1, 100) == (rows[:100], -1)
assert server.top_rows(rows[:50], 40, 100) == (rows[:50], 40)
for i in range(150):
    t6.data.setdefault(str(EVENT), {})[f"h:{i:04d}"] = dict(name=f"p{i}", time_ms=60000 + i, car=483,
                                                           pr=50.0, date="2026-10-27")
me_key = server.player_key(blob.unwrap(request(ids[0]))[0], key)
t6.data[str(EVENT)][me_key] = dict(name="me", time_ms=99999, car=483, pr=50.0, date="2026-10-27")
lb = payloads(server.answer_for(request(ids[0]), t6, ip="10.0.0.1")[0])[0]
me_row, best, total, n = struct.unpack_from("<iIII", lb)
assert (me_row, best, total, n) == (server.LB_ROWS, 60000, 151, server.LB_ROWS + 1), (me_row, best, total, n)

t7 = server.Times(os.path.join(d, "t7.json"), None, "PRR", False, server_key=key,
                  members_path=os.path.join(d, "m7.json"), events=frozenset([EVENT]))
_, info = server.answer_for(request("cccccccccccccccc", [(483, 66.9, 61000), (483, 66.9, 62000)]), t7)
assert list(t7.data) == [str(EVENT)], t7.data
assert "dropped 1 result(s) for events not in --events" in info, info
g7 = server.Ghosts(os.path.join(d, "g7"), None, frozenset([EVENT]))
for ev, kept in ((EVENT + 1, False), (EVENT, True)):
    k, _ = g7.new_slot("h:a", 1000, "x")
    assert g7.put(k, make_ghost(ev, 483, 60000)) == 200
    link = (blob.u32(ev) + blob.string(k) + blob.string("id") + blob.u32(60000, 0, 483)
            + struct.pack("<4f", 0, 0, 0, 0))
    ok, info = g7.link(link, "h:a")
    assert ok == 1 and (f"1000_{ev}" in g7.ghosts) == kept, (ev, info)

names = os.path.join(d, "names.json")
with open(names, "w") as f:
    json.dump({"h:zz": "First"}, f)
t8 = server.Times(os.path.join(d, "t8.json"), None, "PRR", False, names_path=names)
assert t8.display_name("h:zz") == "First"
reads = []
real_load = json.load
json.load = lambda f, *a, **k: reads.append(1) or real_load(f, *a, **k)
try:
    for _ in range(100):
        t8.display_name("h:zz")
finally:
    json.load = real_load
assert not reads, len(reads)                            # unchanged file: not re-read
with open(names, "w") as f:
    json.dump({"h:zz": "Second"}, f)
os.utime(names, ns=(time.time_ns(), time.time_ns() + 10**9))
assert t8.display_name("h:zz") == "Second"
print("all checks passed")
