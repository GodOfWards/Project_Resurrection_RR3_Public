#!/usr/bin/env python3
"""Checks the admin member move inside tools/rr3_cc_server.py v5.91+
(POST /prr/api/member/move, #275 Part A) with made-up data (no game; HTTP
only on 127.0.0.1): member 900025 (the phone's new key) moved onto 1001.
- wrong or missing X-PRR-Admin: 401; GET: 405; a bad body: 400; no
  MemberMove (or no admin key): 503;
- refused with 409, nothing written: FROM = TO, an unknown id, FROM or TO
  in an OMP room (MP's live status: "lobby"; an open match: "race") unless
  "force": true;
- a dry run answers the counts (rr3_member_move.py v2's lines) and changes
  nothing, in memory or on disk;
- apply: CC's memory and files hold the merged data (members, times,
  usernames and claims, mail, friends, secret, ghosts and their .bin files,
  cloud saves, OMP league, open matches, invites; v5.93: FROM's race
  history lines become TO's (v7.07: read and rewritten before the server
  lock, only the lines added since under it; same file as
  rr3_member_move.relabel_history), the re-send check follows them, the backup
  holds the old file); TO's state afterwards in
  the answer; a backup folder with the old files and files.json; one row in
  the moves log; FROM's and TO's website sessions end, another player's
  stays; an in-flight ghost or cloud save PUT on a dropped slot gets 404;
  900025 is unknown afterwards;
- answers and the log line carry no player key, secret or other member id;
- locks: the move waits for a held cloud saves lock and then finishes (no
  deadlock); moves, slot requests and server-lock users running together
  all finish; in the source, every use of a saves lock outside CloudSaves
  sits inside `with lock:`, and CloudSaves never takes the server lock.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_member_move_test.py
"""
import ast
import base64
import http.client
import http.server
import io
import itertools
import json
import os
import re
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change

ADMIN = b"k" * 32
O, N, X = "h:" + "a" * 64, "h:" + "b" * 64, "h:" + "c" * 64
SECRET_N = "5e" * 32


HIST = ('{"t":1,"member":900025,"event":9,"mode":13,"time_ms":500,"car":1,"f7":0,"f8":0}\n'
        'not json\n'
        '{"t":2, "member": 1001, "event": 9, "mode": 13, "time_ms": 600, "car": 1, "f7": 0, "f8": 0}\n'
        '{"t":3,"member":1000,"event":9,"mode":13,"time_ms":700,"car":1,"f7":0,"f8":0}\n'
        '{"t":4,"member":900025,"event":8,"mode":5,"time_ms":800,"car":2,"f7":0,"f8":0}\n')
HIST_AFTER = HIST.replace('"member":900025', '"member":1001')     # the others byte for byte

def entry(t):
    return {"car": 1, "pr": 100, "time_ms": t, "name": "n", "date": "2026-11-01"}


def setup(d):
    w = lambda p, x: (os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True),
                      json.dump(x, open(os.path.join(d, p), "w")))
    w("rr3-members.json", {"next": 900026, "members": {O: 1001, N: 900025, X: 1000}})
    w("rr3-leaderboard.json", {"1": {O: entry(100), N: entry(90)}, "2": {O: entry(50)}, "3": {N: entry(70)},
                               "4": {O: entry(10), N: entry(20), X: entry(5)}})
    w("rr3-usernames.json", {O: "Tom2", N: "other", X: "Xena"})
    w("rr3-username-claims.json", {"claims": {"tom2": {"member": 1001, "name": "Tom2", "since": "2026-11-01"},
                                              "other": {"member": 900025, "name": "other", "since": "2026-11-09"},
                                              "xena": {"member": 1000, "name": "Xena", "since": "2026-11-01"}},
                                   "taken": {}})
    w("rr3-mail.json", {X: [{"time": 5, "event": 1, "sender": O}], O: [{"time": 3, "event": 2, "sender": X}]})
    w("rr3-friends.json", {"friends": [[O, X, 1], [N, X, 2]], "requests": [[N, O, 3]]})
    w("rr3-secrets.json", {O: "a" * 64, N: SECRET_N, X: "c" * 64})
    w("rr3-shadowed.json", [O])
    w("rr3-omp-leagues.json", {"1001": {"pick": 1, "served": 1}, "900025": {"pick": 3}})
    w("rr3-omp-matches.json", {"7:1000,900025": {"id": 5, "match": 5, "starters": [[1000, 1], [900025, 2]],
                                               "reports": {}},
                               "7:1000,900002": {"id": 6, "match": 6, "starters": [[1000, 1], [900002, 2]],
                                               "reports": {}}})
    w("rr3-omp-invites.json", {"11": {"owner": 1000, "members": [1001]}, "12": {"owner": 1000, "members": [900002]}})
    sv = os.path.join(d, "saves")
    for mem, name in (("1001", "20261101T000000000000Z-" + "a" * 32 + ".bin"),
                      ("900025", "20261109T000000000000Z-" + "b" * 32 + ".bin")):
        os.makedirs(os.path.join(sv, mem), exist_ok=True)
        open(os.path.join(sv, mem, name), "w").write(name)
    w("saves/pins.json", {"900025": "20261109T000000000000Z-" + "b" * 32 + ".bin"})
    w("saves/site.json", {"members": {"900025": {"optin": True, "picks": [5.0]}}})
    w("saves/slots.json", {"slots": {"s1": {"member": 900025, "time": time.time(), "put": False},
                                     "s2": {"member": 1000, "time": time.time(), "put": False}},
                           "restores": {}})
    open(os.path.join(d, "rr3-race-history.jsonl"), "w").write(HIST)             # v5.93
    w("mp-status.json", {"updated": time.time(), "room_list": [
        {"state": "lobby", "players": 1, "max": 8, "members": [1001]}]})


class Clock:
    """MpStatus's clock: every call is a new second, so the file is re-read."""
    c = itertools.count(0, 2)

    def __call__(self):
        return float(next(self.c))


def build(d):
    p = lambda x: os.path.join(d, x)
    times = server.Times(p("rr3-leaderboard.json"), None, None, 0, False, None, b"s" * 32,
                         p("rr3-usernames.json"), p("rr3-members.json"), server.Mail(p("rr3-mail.json")),
                         None, 0, p("rr3-shadowed.json"), False, None, p("rr3-username-claims.json"))
    ghosts = server.Ghosts(p("ghosts"), "http://x")
    ghosts.slots = {"u1": {"player": N, "member": 900025, "time": time.time(), "put": False},
                    "u2": {"player": X, "member": 1000, "time": time.time(), "put": False}}
    ghosts.ghosts = {"900025_1": {"lap_ms": 5}, "1001_1": {"lap_ms": 9}, "900025_3": {"lap_ms": 7}}
    for f in ("900025_1", "1001_1", "900025_3"):
        open(p(f"ghosts/{f}.bin"), "w").write(f)
    ghosts.save()
    friends = server.Friends(p("rr3-secrets.json"), p("rr3-friends.json"))
    saves = server.CloudSaves(p("saves"), "http://x")
    store = server.OmpStore(p("rr3-omp-matches.json"), p("rr3-omp-results.jsonl"), b"s" * 32, log=lambda *_: None)
    leagues = server.OmpLeagues(p("rr3-omp-leagues.json"))
    invites = server.OmpInvites(p("rr3-omp-invites.json"))
    mp = server.MpStatus(p("mp-status.json"), clock=Clock())
    server.RACE_HISTORY[0] = server.RaceHistory(p("rr3-race-history.jsonl"), log=lambda *_: None)    # v5.93
    mm = server.MemberMove(times, ghosts, friends, saves, store, leagues, invites, mp,
                           p("member-moves"), p("rr3-member-moves.jsonl"))
    return dict(times=times, ghosts=ghosts, friends=friends, saves=saves, store=store, leagues=leagues,
                invites=invites, mp=mp, mm=mm)


def serve(o, admin=ADMIN, mm=True):
    h = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(
        None, 503, o["times"], o["ghosts"], friends=o["friends"], admin_key=admin, saves=o["saves"],
        results=o["store"], member_move=o["mm"] if mm else None))
    threading.Thread(target=h.serve_forever, daemon=True).start()
    return h.server_address[1]


def call(port, body, key=ADMIN, method="POST"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    hdr = {"Content-Type": "application/json"}
    if key is not None:
        hdr["X-PRR-Admin"] = base64.b64encode(key).decode()
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    c.request(method, server.MEMBER_MOVE_PATH, body=data if method == "POST" else None, headers=hdr)
    r = c.getresponse()
    out = r.read()
    c.close()
    return r.status, json.loads(out) if out else None


def snapshot(d):
    out = {}
    for root, _dirs, files in os.walk(d):
        for f in files:
            out[os.path.relpath(os.path.join(root, f), d)] = open(os.path.join(root, f), "rb").read()
    return out


def lock_order_check():
    """Every saves lock used outside CloudSaves sits inside `with lock:`;
    CloudSaves never names the server lock nor calls a function that does."""
    src = open(server.__file__).read()
    tree = ast.parse(src)
    parents = {}
    for node in ast.walk(tree):
        for ch in ast.iter_child_nodes(node):
            parents[ch] = node

    def holds_server_lock(node):
        while node in parents:
            node = parents[node]
            if isinstance(node, ast.With) and any(isinstance(it.context_expr, ast.Name)
                                                  and it.context_expr.id == "lock" for it in node.items):
                return True
        return False

    cloud = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "CloudSaves")
    inside_cloud = set(ast.walk(cloud))
    n_uses = 0
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and node.attr == "lock" and node not in inside_cloud
                and not (isinstance(node.value, ast.Name) and node.value.id == "self")
                and isinstance(node.value, ast.Name) and node.value.id in ("saves", "sv")):
            n_uses += 1
            assert holds_server_lock(node), f"saves lock outside `with lock:` at line {node.lineno}"
    assert n_uses >= 1, "the member move's saves lock was not found"
    takers = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)
              and any(isinstance(x, ast.Name) and x.id == "lock" for x in ast.walk(n))}
    for node in ast.walk(cloud):
        assert not (isinstance(node, ast.Name) and node.id == "lock"), f"CloudSaves names `lock` (line {node.lineno})"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in takers, f"CloudSaves calls {node.func.id}, which takes the server lock"


def history_unit():
    """v7.07 (#1413 F7): the race history pass in two parts (history_prepare
    without the lock, history_tail + history_commit under it) gives the same
    file as rr3_member_move.relabel_history, with lines appended in between
    (one still being written at the pass), a bad line kept byte for byte, a
    hard-linked backup listed in files.json, and a pass redone when the
    file was replaced meanwhile."""
    import rr3_member_move as mm
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "h.jsonl")
        first = HIST + "not json\n" + '{"t":2,"member":900025,"event":1}\n'
        later = '{"t":3,"member":900025,"event":2}\n{"t":4,"member":5,"event":2}\n'
        open(path, "w").write(first + '{"t":3,"member":900025,')     # the last line half written
        h = server.history_prepare(path, 900025, 1001, True)
        assert h["n"] == HIST.count('"member":900025') + 1 and h["end"] == len(first.encode()), h
        with open(path, "ab") as f:                                      # the line ends, another comes
            f.write(later[len('{"t":3,"member":900025,'):].encode())
        ref = os.path.join(d, "ref.jsonl")
        open(ref, "w").write(first + later)
        mm.relabel_history(ref, 900025, 1001)
        server.history_tail(h)
        assert h["n"] == HIST.count('"member":900025') + 2, h
        folder = os.path.join(d, "backup")
        os.makedirs(folder)
        old = open(path, "rb").read()
        server.history_commit(h, folder, d)
        assert open(path, "rb").read() == open(ref, "rb").read()
        assert open(os.path.join(folder, "h.jsonl"), "rb").read() == old
        assert json.load(open(os.path.join(folder, "files.json"))) == {"h.jsonl": path}
        assert not [x for x in os.listdir(d) if x.endswith(".tmp")]
        # the file replaced between the pass and the lock: the pass is done again
        open(path, "w").write(HIST)
        h = server.history_prepare(path, 900025, 1001, True)
        tmp1 = h["tmp"]
        open(path + ".new", "w").write(HIST + HIST)
        os.replace(path + ".new", path)
        server.history_tail(h)
        assert h["n"] == 2 * HIST.count('"member":900025'), h
        server.history_discard(h)
        assert not os.path.exists(tmp1) and not [x for x in os.listdir(d) if x.endswith(".tmp")]
        assert server.history_prepare(os.path.join(d, "none"), 1, 2, True) is None


def main():
    lock_order_check()
    history_unit()
    with tempfile.TemporaryDirectory() as d:
        setup(d)
        o = build(d)
        sess_n = o["friends"].new_session(N)
        sess_o = o["friends"].new_session(O)
        sess_x = o["friends"].new_session(X)
        port = serve(o)
        off = serve(o, mm=False)
        nokey = serve(o, admin=None)

        log = io.StringIO()
        real, sys.stdout = sys.stdout, log
        passes = []                     # v7.07 (#1413 F7): the race history pass runs without the lock
        real_prepare = server.history_prepare

        def prepare(*a, **k):
            passes.append(server.lock.locked())
            return real_prepare(*a, **k)
        server.history_prepare = prepare
        try:
            assert call(port, {"from": 900025, "to": 1001}, key=b"wrong")[0] == 401
            assert call(port, {"from": 900025, "to": 1001}, key=None)[0] == 401
            assert call(port, {}, method="GET")[0] == 405
            for bad in (b"{", {"from": "900025", "to": 1001}, {"from": 900025}, {"from": 900025, "to": 1001, "apply": 1},
                        {"from": 0, "to": 1001}, [1, 2]):
                assert call(port, bad)[0] == 400, bad
            assert call(off, {"from": 900025, "to": 1001})[0] == 503
            assert call(nokey, {"from": 900025, "to": 1001})[0] == 503
            before = snapshot(d)
            code, a = call(port, {"from": 1001, "to": 1001, "apply": True})
            assert code == 409 and a["reason"] == "same", a
            code, a = call(port, {"from": 1999, "to": 1001, "apply": True})
            assert code == 409 and a["reason"] == "unknown", a
            code, a = call(port, {"from": 900025, "to": 1001, "apply": True})       # 1001 in an MP lobby
            assert code == 409 and a["reason"] == "in-omp-room" and a["in_room"] == {"1001": "lobby", "900025": "race"}, a
            assert snapshot(d) == before, "a refusal wrote something"

            # dry run, forced past the lobby; 900025 is also in an open match
            code, a = call(port, {"from": 900025, "to": 1001, "force": True})
            assert code == 200 and a["apply"] is False and a["forced"] == {"1001": "lobby", "900025": "race"}, a
            c = a["counts"]
            assert (c["times_kept"], c["times_from_faster"], c["ghosts_moved"], c["ghosts_dropped"]) == (2, 1, 2, 0), c
            assert c["claim"] == "to kept" and c["league"] == "to kept, from dropped", c
            assert c["omp_matches_dropped"] == 1 and c["omp_invites_dropped"] == 1, c
            assert c["save_files_moved"] == 1 and c["save_keys_dropped"] == 1, c
            assert c["history_moved"] == 2 and "race history: 2 line(s) of 900025 now 1001" in a["lines"], c
            assert any(x.startswith("ghosts: 2 of 900025's moved") for x in a["lines"]), a["lines"]
            assert snapshot(d) == before, "a dry run wrote something"
            assert o["times"].members[N] == 900025 and "900025_1" in o["ghosts"].ghosts

            # MP's status no longer lists 1001; 900025's open match still counts (race)
            json.dump({"updated": time.time(), "room_list": []}, open(os.path.join(d, "mp-status.json"), "w"))
            code, a = call(port, {"from": 900025, "to": 1001, "apply": True})
            assert code == 409 and a["in_room"] == {"900025": "race"}, a

            # in-flight PUTs started before the move hold slots it drops
            code, a = call(port, {"from": 900025, "to": 1001, "apply": True, "force": True})
            assert code == 200 and a["apply"] is True, a
            assert passes and not any(passes), passes       # every pass made before the lock
            assert not [x for x in os.listdir(d) if x.endswith(".tmp")]
        finally:
            sys.stdout = real
            server.history_prepare = real_prepare
        t, g, f, sv = o["times"], o["ghosts"], o["friends"], o["saves"]
        r = lambda x: json.load(open(os.path.join(d, x)))
        # memory and files agree
        assert t.members == {N: 1001, X: 1000} and t.by_member == {1001: N, 1000: X}
        assert r("rr3-members.json") == {"next": 900026, "members": {N: 1001, X: 1000}}
        assert {e: v[N]["time_ms"] for e, v in t.data.items()} == {"1": 90, "2": 50, "3": 70, "4": 10}
        assert r("rr3-leaderboard.json") == t.data and all(O not in v for v in t.data.values())
        assert t.usernames == {N: "Tom2", X: "Xena"} == r("rr3-usernames.json")
        assert set(t.claims) == {"tom2", "xena"} and t.claimed_by == {1001: "tom2", 1000: "xena"}
        assert r("rr3-username-claims.json")["claims"] == t.claims
        assert t.display_name(N) == "Tom2"
        assert t.mail.data == {X: [{"time": 5, "event": 1, "sender": N}], N: [{"time": 3, "event": 2, "sender": X}]}
        assert r("rr3-mail.json") == t.mail.data
        assert f.pairs == {frozenset((N, X)): 1} and f.requests == {}
        assert r("rr3-friends.json") == {"friends": [sorted([N, X]) + [1]], "requests": []}
        assert f.secrets == {N: SECRET_N, X: "c" * 64} == r("rr3-secrets.json")
        assert oct(os.stat(os.path.join(d, "rr3-secrets.json")).st_mode & 0o777) == "0o600"
        assert t.shadowed == {N} and r("rr3-shadowed.json") == [N]
        assert g.ghosts == {"1001_1": {"lap_ms": 5}, "1001_3": {"lap_ms": 7}} and set(g.slots) == {"u2"}
        assert sorted(x for x in os.listdir(g.dir) if x.endswith(".bin")) == ["1001_1.bin", "1001_3.bin"]
        assert open(os.path.join(g.dir, "1001_1.bin")).read() == "900025_1"
        assert r("ghosts/index.json") == {"slots": g.slots, "ghosts": g.ghosts}
        assert not os.path.exists(os.path.join(d, "saves", "900025"))
        assert os.listdir(os.path.join(d, "saves", "1001", "moved-from-900025"))
        assert sv.pins == {} and sv.site == {"1001": {"optin": True, "picks": [5.0]}} and set(sv.slots) == {"s2"}
        assert r("saves/site.json") == {"members": sv.site} and r("saves/pins.json") == {}
        assert o["leagues"].data == {"1001": {"pick": 1, "served": 1}} == r("rr3-omp-leagues.json")
        assert list(o["store"].open) == ["7:1000,900002"] and list(r("rr3-omp-matches.json")) == ["7:1000,900002"]
        assert o["invites"].rooms == {"12": {"owner": 1000, "members": [900002]}} == r("rr3-omp-invites.json")
        # v5.93: race history relabelled, the re-send check follows it
        assert open(os.path.join(d, "rr3-race-history.jsonl")).read() == HIST_AFTER
        rh = server.RACE_HISTORY[0]
        assert 900025 not in rh.recent and (9, 13, 500, 1, 0, 0) in rh.recent[1001] \
            and (9, 13, 600, 1, 0, 0) in rh.recent[1001], rh.recent
        rec = dict(event=9, mode=13, time_ms=500, car=1, f7=0, f8=0, build=7469, f3=0, f4=0, f5=0, f10=0,
                   pr=1.0, stats=[0.0] * 5)
        assert rh.add([rec], 1001) == (0, 1, 0)                 # the moved line still counts as kept
        # sessions: FROM's and TO's ended, X's kept
        assert f.session(sess_n) is None and f.session(sess_o) is None and f.session(sess_x) == X
        # in-flight PUTs on dropped slots: CC's usual unknown-slot answer
        assert sv.put("s1", b"x")[0] == 404 and g.put("u1", b"x") == 404
        # answer: TO afterwards, backup
        assert a["to_after"] == {"times": 4, "ghosts": 2, "mail": 1, "friends": 1, "username": "Tom2"}, a
        b = a["backup"]
        assert os.path.dirname(b) == os.path.join(d, "member-moves") and b.endswith("-900025-1001")
        assert json.loads(before["rr3-members.json"]) == json.load(open(os.path.join(b, "rr3-members.json")))
        assert open(os.path.join(b, "rr3-secrets.json"), "rb").read() == before["rr3-secrets.json"]
        assert open(os.path.join(b, "rr3-race-history.jsonl"), "rb").read() == before["rr3-race-history.jsonl"]
        assert sorted(os.listdir(os.path.join(b, "ghosts"))) == ["1001_1.bin", "900025_1.bin", "900025_3.bin",
                                                                 "index.json"]
        assert open(os.path.join(b, "saves", "slots.json"), "rb").read() == before["saves/slots.json"]
        assert "saves/900025" not in str(json.load(open(os.path.join(b, "files.json"))))
        assert a["backup_files"] == len(json.load(open(os.path.join(b, "files.json"))))
        rows = [json.loads(x) for x in open(os.path.join(d, "rr3-member-moves.jsonl"))]
        assert len(rows) == 1 and rows[0]["from"] == 900025 and rows[0]["to"] == 1001 and rows[0]["how"] == "cc"
        # no keys, secrets or other member ids in answers or the log
        text = log.getvalue() + json.dumps(a) + open(os.path.join(d, "rr3-member-moves.jsonl")).read()
        text = text.replace(d, "")
        for bad in ("h:", SECRET_N, "aaaa", "bbbb"):
            assert bad not in text, bad
        assert not re.search(r"\b100[02]\b", text), "another member id in an answer or the log"
        assert "/prr/api/member/move 900025 -> 1001 forced: applied" in log.getvalue(), log.getvalue()
        assert "locks " in log.getvalue()
        # 900025 is gone
        code, a = call(port, {"from": 900025, "to": 1001})
        assert code == 409 and a["reason"] == "unknown"

        # locks: a held saves lock makes the move wait, then it finishes
        setup2 = os.path.join(d, "two")
        os.makedirs(setup2)
        setup(setup2)
        json.dump({"updated": time.time(), "room_list": []}, open(os.path.join(setup2, "mp-status.json"), "w"))
        o2 = build(setup2)
        port2 = serve(o2)
        sys.stdout = io.StringIO()
        try:
            done = []
            o2["saves"].lock.acquire()
            th = threading.Thread(target=lambda: done.append(call(port2, {"from": 900025, "to": 1001, "force": True})))
            th.start()
            time.sleep(0.3)
            assert not done, "the move did not wait for the saves lock"
            o2["saves"].lock.release()
            th.join(10)
            assert done and done[0][0] == 200, done
            # moves, slot requests and server-lock users together: all finish
            stop = time.time() + 1.5
            errors = []

            def slots():
                while time.time() < stop:
                    o2["saves"].new_slot(1000, "h")

            def server_lock_users():
                while time.time() < stop:
                    with server.lock:
                        with o2["saves"].lock:
                            pass

            def moves():
                while time.time() < stop:
                    if call(port2, {"from": 900025, "to": 1001, "force": True})[0] != 200:
                        errors.append("move")
            ths = [threading.Thread(target=x) for x in (slots, server_lock_users, moves, moves)]
            for x in ths:
                x.start()
            for x in ths:
                x.join(15)
            assert not any(x.is_alive() for x in ths), "deadlock"
            assert not errors, errors
        finally:
            sys.stdout = real
    print("rr3_cc_member_move_test: all checks passed")


if __name__ == "__main__":
    main()
