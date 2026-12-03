#!/usr/bin/env python3
"""Checks clearing your own time in tools/rr3_cc_server.py v5.90 (issue
#639, docs/clear-time.md) with made-up requests (no game, no HTTP):
- rr3_cc_blob.header() reads "rrclear:<event|all>:<nonce>" strings (bad
  ones ignored);
- a sync carrying "rrclear:<event>:<nonce>" removes that player's best and
  ghost on the event (others untouched), before the request's own results;
  the ghost file moves to ghosts/cleared/ and the entry is kept in
  --times-cleared; the same nonce again does nothing (the phone sends it
  for 24 h);
- after a clear, a slower time is stored as the new best;
- "all" clears every event the player has a time or ghost on;
- at most 10 orders in 24 h; the 11th is refused and logged;
- site: GET me/times lists times (rank, ghost) and clears; POST
  me/times/restore puts a clear back within 24 h while no new time is
  stored, refuses after a new time or after 24 h; admins restore any
  time (admin/times, admin/times/restore), never over a faster time;
- the log of clears survives a restart (nonces still applied once).

Usage: python3 tools/tests/rr3_cc_clear_test.py
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change

E1, E2, CAR = 65371, 65372, 483
A, B = "1111111111111111", "2222222222222222"
T0 = 1_800_000_000.0


def request(android_id, results=(), extra=()):
    """A sync with header strings `extra` and a 10451 of (event, lap_ms) results."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14") + tuple(extra))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    subs = b""
    if results:
        p = blob.u32(len(results)) + b"".join(
            blob.RACE_RECORD.pack(7469, ev, blob.MODE_TIME_TRIAL, 0, 0, 0, ms, 0, 0, CAR, 0, 50.0, 0, 0, 0, 0, 0)
            for ev, ms in results)
        subs += blob.u32(10451, 4933, 0, len(p)) + p
    return blob.wrap(blob.wrap(h + subs, 1), 2)


# --- header parsing --------------------------------------------------------
plain, _ = blob.unwrap(request(A, extra=("rrclear:65371:0123abcd", "rrclear:all:deadbeef00",
                                         "rrclear:x:0123abcd", "rrclear:65371:XYZ")))
assert blob.header(plain)["clears"] == [(65371, "0123abcd"), ("all", "deadbeef00")], blob.header(plain)
assert blob.header(plain)["android_id"] == A

d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))


def make_times():
    t = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"))
    t.holds = False                     # #606 holds are checked in their own test
    return t


times = make_times()
ghosts = server.Ghosts(os.path.join(d, "ghosts"), "http://x")
clog = os.path.join(d, "cleared.jsonl")
server.TIME_CLEARS[0] = server.TimeClears(clog, ghosts)
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))


def sync(aid, results=(), extra=()):
    reply, info = server.answer_for(request(aid, results, extra), times, ghosts, friends=friends)
    return info


def fake_ghost(member, event, lap):
    name = f"{member}_{event}"
    with open(os.path.join(ghosts.dir, name + ".bin"), "wb") as f:
        f.write(b"G" * 10)
    ghosts.ghosts[name] = {"lap_ms": lap, "car": CAR, "ghost_id": "x", "date": "2026-11-12"}
    ghosts.save()


sync(A, [(E1, 70000), (E2, 80000)])
sync(B, [(E1, 72000)])
kA, kB = (server.player_key(blob.unwrap(request(x))[0], key) for x in (A, B))
mA, mB = times.members[kA], times.members[kB]
fake_ghost(mA, E1, 70000)
fake_ghost(mB, E1, 72000)
assert times.rows(E1, kB)[1] == 1                       # B second

# --- clear one event ----------------------------------------------------------
info = sync(A, extra=("rrclear:65371:aaaa0001",))
assert "cleared 65371: 65371 70000 ms + ghost" in info, info
assert kA not in times.data[str(E1)] and kB in times.data[str(E1)] and kA in times.data[str(E2)]
assert f"{mA}_{E1}" not in ghosts.ghosts and f"{mB}_{E1}" in ghosts.ghosts
assert os.listdir(os.path.join(ghosts.dir, "cleared")) and not os.path.exists(os.path.join(ghosts.dir, f"{mA}_{E1}.bin"))
assert times.rows(E1, kB)[1] == 0                       # B moved up
rec = [json.loads(x) for x in open(clog)]
assert rec[-1]["entry"]["time_ms"] == 70000 and rec[-1]["ghost"]["lap_ms"] == 70000, rec
assert json.load(open(os.path.join(d, "times.json")))[str(E1)].get(kA) is None, "saved"
# the same nonce again (the phone keeps sending it): nothing; a slower time is a new best
info = sync(A, [(E1, 75000)], extra=("rrclear:65371:aaaa0001",))
assert "cleared" not in info and times.data[str(E1)][kA]["time_ms"] == 75000, info

# --- restore (site) -------------------------------------------------------------
tok = friends.new_session(kA, T0)


def web(method, path, body=b"", tok=tok, now=None):
    u = path.split("?")
    q = {k: [v] for k, v in (kv.split("=", 1) for kv in u[1].split("&"))} if len(u) > 1 else {}
    h = {"Cookie": f"prr_session={tok}", "X-PRR": "1"}
    return server.web_answer(method, u[0], q, h, body, "9.9.9.9", times, friends, now or T0 + 60)


import time as _t  # noqa: E402
now = _t.time()
st, _, data, _ = web("GET", "/prr/api/me/times", now=now)
assert st == 200 and {x["event"] for x in data["times"]} == {E1, E2}, data
assert data["cleared"][0]["event"] == E1 and data["cleared"][0]["undo"] is False, data   # a new time since
assert data["clears_left"] == 9
st, _, data, info = web("POST", "/prr/api/me/times/restore", json.dumps({"event": E1}).encode(), now=now)
assert st == 409 and "new time" in data["error"], (st, data)
# clear again, then undo
info = sync(A, extra=("rrclear:65371:aaaa0002",))
assert "75000 ms" in info, info
st, _, data, info = web("POST", "/prr/api/me/times/restore", json.dumps({"event": E1}).encode(), now=_t.time())
assert st == 200, (st, data, info)
assert times.data[str(E1)][kA]["time_ms"] == 75000
# the first clear (70000 + ghost) is too old for the player, an admin can still restore it
times.data[str(E1)].pop(kA)
st, _, data, _ = web("POST", "/prr/api/me/times/restore", json.dumps({"event": E1}).encode(), now=_t.time() + 2 * 86400)
assert st == 409 and "24 h" in data["error"], data
st, _, data, _ = web("POST", "/prr/api/admin/times/restore", json.dumps({"member": mA, "event": E1}).encode())
assert st == 403, data
times.admins = {mB}
tokB = friends.new_session(kB, T0)
st, _, data, _ = web("GET", f"/prr/api/admin/times?member={mA}", tok=tokB, now=_t.time())
assert st == 200 and data["member"] == mA, data
st, _, data, info = web("POST", "/prr/api/admin/times/restore", json.dumps({"member": mA, "event": E1}).encode(),
                        tok=tokB, now=_t.time() + 2 * 86400)
assert st == 200, (st, data, info)
assert times.data[str(E1)][kA]["time_ms"] == 70000 and f"{mA}_{E1}" in ghosts.ghosts, "time and ghost back"
assert os.path.exists(os.path.join(ghosts.dir, f"{mA}_{E1}.bin"))
# admins never restore over a faster time
info = sync(A, extra=("rrclear:65371:aaaa0003",))
sync(A, [(E1, 60000)])
st, _, data, _ = web("POST", "/prr/api/admin/times/restore", json.dumps({"member": mA, "event": E1}).encode(),
                     tok=tokB, now=_t.time())
assert st == 409 and "faster" in data["error"], data

# --- clear all, then the daily cap -------------------------------------------------
info = sync(A, extra=("rrclear:all:bbbb0001",))
assert f"{E1} 60000 ms" in info and f"{E2} 80000 ms" in info, info
assert kA not in times.data[str(E1)] and kA not in times.data[str(E2)]
for i in range(10):
    info = sync(A, extra=(f"rrclear:{E2}:cccc{i:04x}",))
assert "refused: 10 clears in 24 h" in info, info

# --- restart: the log is read back, nonces stay applied ------------------------------
server.TIME_CLEARS[0] = server.TimeClears(clog, ghosts)
sync(A, [(E2, 90000)])
info = sync(A, extra=("rrclear:all:bbbb0001",))
assert "cleared" not in info and times.data[str(E2)][kA]["time_ms"] == 90000, info
print("rr3_cc_clear_test: all checks passed")
