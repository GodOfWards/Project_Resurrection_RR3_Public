#!/usr/bin/env python3
"""Checks the v7.04 limits of tools/rr3_cc_server.py (pc-threat-model.md 4,
5.3) with made-up requests (no game; HTTP only on 127.0.0.1):
- RequestRate: a key gets its burst, then its rate; another key has its own
  bucket; a kind with rate 0 and mode "off" never count; "log" counts but
  refuse() is False, "enforce" refuses; the "rate:" line counts requests
  past the limit, the keys that sent them and the busiest counts, with no
  key in it, and starts a new minute (None when nothing came);
- over HTTP, --rate-mode enforce: a player past --sync-burst gets 429
  (Retry-After) with no request line, another player is still answered;
  an IP past --ip-burst gets 429 on a site request; log mode answers
  everything and counts it;
- cloud save upload keys: 256 in all; when all are younger than
  SAVE_SLOT_YOUNG_S a 10660 gets none (status 1) and no pending key is
  dropped; an old one is dropped for a new one as before; a member's own
  2 per member still rotate;
- site member search: --search-per-min per member, then 429; another
  member still searches; 0 = no cap;
- link codes: --link-ip-tries wrong codes per IP, then "too many tries
  from this address" (another IP still tries); --link-global-tries is
  logged once when reached (log only: codes still work) and under
  enforce refuses every code until the hour's count drops.

Usage: python3 tools/tests/rr3_cc_rate_limit_test.py
"""
import contextlib
import http.client
import http.server
import io
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402


def request(android_id, *types):
    """A made-up Android sync (header as in rr3_cc_secret_check_test.py)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, 4) + blob.u32(0) for t in (types or (68,)))
    return blob.wrap(blob.wrap(h + body, 1), 2)


def unit():
    clock = [1000.0]
    r = server.RequestRate({"sync": (2.0, 3), "ip": (0, 5)}, mode="enforce", clock=lambda: clock[0])
    assert [r.refuse("sync", "a") for _ in range(4)] == [False, False, False, True], "burst 3, then refused"
    assert not r.refuse("sync", "b"), "another key: its own bucket"
    clock[0] += 0.5                                     # 2/s: one token back
    assert not r.refuse("sync", "a") and r.refuse("sync", "a")
    assert not any(r.refuse("ip", "x") for _ in range(50)), "rate 0: that kind is off"
    line = r.line()
    assert line.startswith("rate (enforce): sync (limit 2/s burst 3): 2 past the limit from 1 key(s) "
                           "(since start 2), busiest this minute 6, 1"), line
    assert "ip" not in line.split(": ", 1)[1] and "'a'" not in line and " a," not in line, line
    assert r.line() is None, "a new minute, nothing yet"
    log = server.RequestRate({"sync": (1.0, 1)}, mode="log", clock=lambda: clock[0])
    assert log.over("sync", "a") is False and log.over("sync", "a") is True
    assert log.refuse("sync", "a") is False, "log: never refused"
    line = log.line()
    assert line.startswith("rate (log, nothing refused): sync") and "2 past the limit from 1 key(s)" in line, line
    off = server.RequestRate({"sync": (1.0, 1)}, mode="off")
    assert not any(off.over("sync", "a") for _ in range(5)) and off.line() is None
    assert (server.SYNC_RATE, server.SYNC_BURST, server.IP_RATE, server.IP_BURST, server.RATE_MODE[0]) == \
        (2.0, 60, 20.0, 200, "log")


def saves_unit(d):
    s = server.CloudSaves(os.path.join(d, "saves"), None)
    assert server.SAVE_SLOTS_MAX == 256 and server.SAVE_SLOT_YOUNG_S == 300
    keys = [s.new_slot(3000 + i, "h:1")[0] for i in range(server.SAVE_SLOTS_MAX)]
    assert all(keys) and len(s.slots) == server.SAVE_SLOTS_MAX
    assert s.new_slot(9999, "h:1") == (None, None), "all young: none for a new member"
    assert set(s.slots) == set(keys), "nobody's pending upload was dropped"
    assert s.new_slot(3001, "h:1") == (None, None), "full and young: a member with one key waits too"
    own = server.CloudSaves(os.path.join(d, "saves-own"), None)
    o = [own.new_slot(5, "h:1")[0] for _ in range(3)]
    assert all(o) and o[0] not in own.slots and o[1] in own.slots, "a member's own 2 keys still rotate"
    s.slots[keys[1]]["time"] -= server.SAVE_SLOT_YOUNG_S + 1      # one is old now
    k3, _ = s.new_slot(9999, "h:1")
    assert k3 and keys[1] not in s.slots, "an old key is dropped for the new one, as before"
    # the 10660 reply when none is free
    times = server.Times(os.path.join(d, "t2.json"), None, "PRR", False, server_key=b"k" * 32,
                         members_path=os.path.join(d, "m2.json"))
    reply, names = server.answer_for(request("dddddddddddddddd", 10660), times, saves=s)
    assert "save upload slot: all 256 in use, refused" in names, names
    reply2, names2 = server.answer_for(request("dddddddddddddddd", 10660), times, saves=s)
    assert "refused" in names2


def link_unit():
    saved = server.RATE_MODE[0]
    try:
        c = server.LinkCodes(ip_tries=3, global_tries=5)
        code, _ = c.new(1, 100.0)
        for _ in range(3):
            assert c.owner(2, "AAAA-AAAA", 100.0, "203.0.113.10") == (None, "wrong or expired code")
        assert c.owner(3, "AAAA-AAAA", 100.0, "203.0.113.10")[1] == "too many tries from this address: wait an hour"
        assert c.owner(3, code, 100.0, "203.0.113.10")[1].startswith("too many"), "the IP is locked, right code too"
        assert c.owner(3, code, 100.0, "203.0.113.11") == (1, None), "another IP still links"
        server.RATE_MODE[0] = "log"
        assert c.owner(4, "BBBB-BBBB", 101.0, "203.0.113.12")[1] == "wrong or expired code"
        assert c.note == ""
        assert c.owner(4, "BBBB-BBBB", 101.0, "203.0.113.13")[1] == "wrong or expired code"
        assert "global cap of 5 wrong link codes an hour reached, log only" in c.note, c.note
        assert c.owner(5, code, 102.0, "203.0.113.14") == (1, None), "log only: codes still work"
        server.RATE_MODE[0] = "enforce"
        assert c.owner(5, code, 102.0, "203.0.113.14")[1] == "too many tries: linking is paused, try again later"
        later = 100.0 + server.LINK_TRIES_S + 1
        code, _ = c.new(1, later)                       # the first one expired (LINK_CODE_TTL)
        assert c.owner(5, code, later, "203.0.113.14") == (1, None), "the hour passed"
        assert (server.LINK_IP_TRIES, server.LINK_GLOBAL_TRIES) == (20, 300)
        free = server.LinkCodes(ip_tries=0, global_tries=0)
        code, _ = free.new(1, 100.0)
        for i in range(8):
            free.owner(10 + i, "AAAA-AAAA", 100.0, "203.0.113.10")
        assert free.owner(30, code, 100.0, "203.0.113.10") == (1, None), "0 = no cap"
    finally:
        server.RATE_MODE[0] = saved


def http_checks(d):
    saved = server.RATE_LIMIT[0], server.SEARCH_PER_MIN[0]
    out = io.StringIO()
    times = server.Times(os.path.join(d, "t.json"), None, "PRR", False,
                         server_key=b"k" * 32, members_path=os.path.join(d, "m.json"))
    friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"),
                             os.path.join(d, "resets.txt"))
    times.friends = friends
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                            server.make_handler(None, 503, times, friends=friends, plugins=[]))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def call(method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
        with contextlib.redirect_stdout(out):
            c.request(method, path, body, {"User-Agent": "RealRacing3/14.0.1", **(headers or {})})
            r = c.getresponse()
            data = r.read()
        c.close()
        return r.status, r.getheader("Retry-After"), data

    try:
        # enforce: per player
        server.RATE_LIMIT[0] = server.RequestRate({"sync": (0.001, 3), "ip": (0, 1)}, mode="enforce")
        got = [call("POST", "/CC_Sync.php", request("aaaaaaaaaaaaaaaa"))[0] for _ in range(4)]
        assert got == [200, 200, 200, 429], got
        status, retry, _ = call("POST", "/CC_Sync.php", request("aaaaaaaaaaaaaaaa"))
        assert (status, retry) == (429, "10")
        assert call("POST", "/CC_Sync.php", request("bbbbbbbbbbbbbbbb"))[0] == 200, "another player"
        lines = [x for x in out.getvalue().splitlines() if "CC_Sync" in x]
        assert len(lines) == 4, lines                    # the refused ones have no line of their own
        line = server.RATE_LIMIT[0].line()
        assert "sync (limit 0.001/s burst 3): 2 past the limit from 1 key(s)" in line, line
        assert "aaaa" not in line and server.player_key(blob.unwrap(request("aaaaaaaaaaaaaaaa"))[0],
                                                         times.server_key) not in line

        # enforce: per IP (site requests too)
        server.RATE_LIMIT[0] = server.RequestRate({"sync": (0, 1), "ip": (0.001, 2)}, mode="enforce")
        got = [call("GET", server.WEB_PREFIX + "api/me")[0] for _ in range(3)]
        assert got[2] == 429 and got[0] != 429, got
        assert call("POST", "/CC_Sync.php", request("cccccccccccccccc"))[0] == 429, "same IP"
        assert call("GET", "/time")[0] == 200, "/time is never limited"

        # log: everything answered, counted
        server.RATE_LIMIT[0] = server.RequestRate({"sync": (0.001, 1), "ip": (0.001, 1)}, mode="log")
        assert [call("POST", "/CC_Sync.php", request("aaaaaaaaaaaaaaaa"))[0] for _ in range(3)] == [200] * 3
        line = server.RATE_LIMIT[0].line()
        assert line.startswith("rate (log, nothing refused): ") and "2 past the limit from 1 key(s)" in line, line

        # search per member
        server.RATE_LIMIT[0] = None
        server.SEARCHES.clear()
        server.SEARCH_PER_MIN[0] = 2
        pk = {x: server.player_key(blob.unwrap(request(x * 16))[0], times.server_key) for x in "ab"}
        tok = {x: friends.new_session(pk[x], time.time()) for x in "ab"}

        def search(x):
            return call("GET", server.WEB_PREFIX + "api/search?q=zz",
                        headers={"Cookie": f"{server.COOKIE}={tok[x]}"})
        assert [search("a")[0] for _ in range(3)] == [200, 200, 429]
        assert search("a")[1] == "60" and "search refused (2 a minute)" in out.getvalue()
        assert search("b")[0] == 200, "another member"
        server.SEARCH_PER_MIN[0] = 0
        assert search("a")[0] == 200, "0 = no cap"
    finally:
        server.RATE_LIMIT[0], server.SEARCH_PER_MIN[0] = saved
        httpd.shutdown()


def main():
    assert tuple(map(int, server.VERSION.split("."))) >= (7, 4), server.VERSION
    unit()
    link_unit()
    with tempfile.TemporaryDirectory() as d:
        with contextlib.redirect_stdout(io.StringIO()):
            saves_unit(d)
        http_checks(d)
    print("rr3_cc_rate_limit_test: all checks passed")


if __name__ == "__main__":
    main()
