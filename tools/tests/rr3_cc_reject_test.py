#!/usr/bin/env python3
"""Checks the admin reject of any stored time in tools/rr3_cc_server.py
v6.09 (issue #768, docs/cheat-detection.md) with made-up data (no game,
no HTTP socket):
- a `reject member N event E time T` line in --lb-banned acts on a stored
  time that is not held: the entry goes (or its "prev" comes back), the
  ghost of that lap is forgotten, a "(not held)" line is logged; it acts
  once and the line stays;
- a line for another time does nothing (a newer, different time stays);
- approve stays held-only (file line and admin_act);
- the rejected exact time is not stored again when it is sent again; a
  different time is;
- the Admin tab (POST /prr/api/admin/held): reject of a non-held time
  (the line is written to the file), 404 for a time that isn't stored,
  approve of a non-held time still 404;
- a rejected WTT time earns no prize (--prize-events).

Usage: python3 tools/tests/rr3_cc_reject_test.py
"""
import contextlib
import io
import json
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change

EVENT, WTT, CAR = 3703, 74842, 194
T0 = 1_800_000_000
LOG = []


class Clock:
    """A clock that moves 2 s per call, so the lists re-read at once."""
    t = 0.0

    def __call__(self):
        Clock.t += 2.0
        return Clock.t


def history(*races):
    """A 10451 payload: races = (event, time ms, car, PR)."""
    out = struct.pack("<I", len(races))
    for ev, ms, car, pr in races:
        out += blob.RACE_RECORD.pack(7469, ev, blob.MODE_TIME_TRIAL, 0, 0, 0, ms, 0, 0, car, 0, pr, 0, 0, 0, 0, 0)
    return out


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def add_line(path, text):
    with open(path, "a") as f:
        f.write(text + "\n")


def quiet(fn, *a, **k):
    """Run fn, return (its result, what it printed)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        r = fn(*a, **k)
    return r, out.getvalue()


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"))
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
keys = [f"h:{c * 64}" for c in "abcdef"]
kA, kB, kC, kD, kE, kF = keys
mA, mB, mC, mD, mE, mF = (times.add_member(k) for k in keys)
lbfile, afile = os.path.join(d, "lb-banned.txt"), os.path.join(d, "lb-admins.txt")
write(lbfile, "")
banned = server.HiddenList(lbfile, log=LOG.append, clock=Clock(), label="lb-banned", diff=True, actions=True)
admins = server.HiddenList(afile, log=LOG.append, clock=Clock(), label="lb-admins", diff=True)
times.lb_banned, times.friends, times.admins = banned, friends, admins
ghosts = server.Ghosts(os.path.join(d, "ghosts"), "http://x")
os.makedirs(ghosts.dir, exist_ok=True)
times.ghosts = ghosts


def entry(ms, **kw):
    return dict(name="", time_ms=ms, car=CAR, pr=30.0, date="2026-11-10", **kw)


def ghost(member, event, lap):
    ghosts.ghosts[f"{member}_{event}"] = {"lap_ms": lap, "car": CAR, "ghost_id": "g", "date": "x"}
    write(os.path.join(ghosts.dir, f"{member}_{event}.bin"), "x")


# --- a file line rejects a stored time that is not held -------------------------------------
times.data[str(EVENT)] = {kA: entry(55535), kB: entry(59400), kC: entry(60000)}
ghost(mA, EVENT, 55535)
assert not times.held(kA, EVENT)
add_line(lbfile, f"reject member {mA} event {EVENT} time 11111   # another time: does nothing")
assert quiet(times.apply_actions)[0] == 0 and times.data[str(EVENT)][kA]["time_ms"] == 55535
add_line(lbfile, f"reject member {mA} event {EVENT} time 55535   # test")
n, out = quiet(times.apply_actions)
assert n == 1 and kA not in times.data[str(EVENT)], times.data[str(EVENT)]
assert f"member {mA} event {EVENT} rejected: 55535 ms by lb-banned.txt (not held)" in out, out
assert f"{mA}_{EVENT}" not in ghosts.ghosts and not os.path.exists(os.path.join(ghosts.dir, f"{mA}_{EVENT}.bin"))
assert kA not in json.load(open(times.path))[str(EVENT)]                        # saved
assert quiet(times.apply_actions)[0] == 0                                        # acts once, the line stays
assert times.data[str(EVENT)][kB]["time_ms"] == 59400                           # others untouched

# --- the rejected exact time isn't stored again; a different one is ------------------------
n, out = quiet(times.add_history, history((EVENT, 55535, CAR, 30)), kA, now=T0)
assert n == 0 and kA not in times.data[str(EVENT)], out
assert f"member {mA} event {EVENT} time 55535 not stored (rejected by an admin)" in out, out
n, _out = quiet(times.add_history, history((EVENT, 58000, CAR, 30)), kA, now=T0)
assert n == 1 and times.data[str(EVENT)][kA]["time_ms"] == 58000
assert quiet(times.apply_actions)[0] == 0 and times.data[str(EVENT)][kA]["time_ms"] == 58000   # newer time stays
# a faster than stored, rejected time is still refused; the stored best stays
n, _out = quiet(times.add_history, history((EVENT, 55535, CAR, 30)), kA, now=T0)
assert n == 0 and times.data[str(EVENT)][kA]["time_ms"] == 58000

# --- prev comes back when one is kept -------------------------------------------------------
times.data["9100"] = {kB: entry(40000, prev={"name": "", "time_ms": 45000, "car": CAR, "pr": 30.0, "date": "x"})}
add_line(lbfile, f"reject member {mB} event 9100 time 40000")
n, out = quiet(times.apply_actions)
assert n == 1 and times.data["9100"][kB]["time_ms"] == 45000, times.data["9100"]
assert "(not held), previous 45000 ms back" in out, out

# --- approve stays held-only -------------------------------------------------------------------
times.data["9101"] = {kC: entry(41000)}
add_line(lbfile, f"approve member {mC} event 9101 time 41000")
assert quiet(times.apply_actions)[0] == 0 and times.data["9101"][kC] == entry(41000)
assert times.admin_act("approve", mC, 9101, 41000, "test") == "no such held time"
assert times.admin_act("reject", mC, 9101, 1, "test") == "no such stored time"
# a held time: approve and reject as before
times.data["9102"] = {kD: entry(42000, held=["t2"], held_at=T0)}
assert quiet(times.admin_act, "approve", mD, 9102, 42000, "test")[0] is None and not times.held(kD, 9102)

# --- the Admin tab -----------------------------------------------------------------------------
tA = friends.new_session(kA, T0)
write(afile, f"member {mA}\n")


def api(method, what, token, body=None):
    hdr = {"Cookie": f"{server.COOKIE}={token}", "X-PRR": "1"}
    return server.web_answer(method, server.WEB_PREFIX + "api/" + what, {}, hdr,
                             json.dumps(body).encode() if body is not None else b"", "1.2.3.4", times, friends,
                             now=T0)


times.data["9103"] = {kE: entry(43000), kF: entry(44000)}
ghost(mE, 9103, 43000)
code, _h, data, _i = quiet(api, "POST", "admin/held", tA, {"action": "reject", "member": mE, "event": 9103,
                                                          "time_ms": 1})[0]
assert code == 404 and data["error"] == "no such stored time", (code, data)
code, _h, data, _i = quiet(api, "POST", "admin/held", tA, {"action": "approve", "member": mF, "event": 9103,
                                                          "time_ms": 44000})[0]
assert code == 404 and data["error"] == "no such held time", (code, data)
(code, _h, data, _i), out = quiet(api, "POST", "admin/held", tA, {"action": "reject", "member": mE, "event": 9103,
                                                                  "time_ms": 43000})
assert code == 200, (code, data)
assert kE not in times.data["9103"] and times.data["9103"][kF]["time_ms"] == 44000
assert f"{mE}_9103" not in ghosts.ghosts
assert f"rejected: 43000 ms by member {mA} (not held)" in out, out
assert f"reject member {mE} event 9103 time 43000   # by member {mA}" in open(lbfile).read()
assert quiet(times.apply_actions)[0] == 0                                        # the written line: done already
assert quiet(times.add_history, history((9103, 43000, CAR, 30)), kE, now=T0)[0] == 0   # and blocks a re-send

# --- a rejected WTT time earns no prize --------------------------------------------------------
times.wtt = lambda ev: (T0 - 7 * 86400, T0 - 3600) if ev == WTT else None
times.data[str(WTT)] = {kF: entry(48640, t=T0 - 86400), kD: entry(54000, t=T0 - 86400)}
ecsv = os.path.join(d, "prize-events.csv")
write(ecsv, f"event_id,start,end\n{WTT},{T0 - 7 * 86400},{T0 - 3600}\n")
prizes = server.PrizeList(ecsv, os.path.join(d, "prize-sent.json"))
add_line(lbfile, f"reject member {mF} event {WTT} time 48640")
assert quiet(times.apply_actions)[0] == 1 and kF not in times.data[str(WTT)]
quiet(times.add_history, history((WTT, 48640, CAR, 30)), kF, now=T0 - 7200)     # sent again in the week
r, info = prizes.reply(mF, kF, times, T0)
assert r == blob.u32(0) and str(WTT) not in prizes.sent.get(str(mF), {}), info
r, info = prizes.reply(mD, kD, times, T0)                                      # the others still get theirs
assert r == blob.u32(1, WTT), info

print("rr3_cc_reject_test: all checks passed")
