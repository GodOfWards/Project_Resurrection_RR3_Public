#!/usr/bin/env python3
"""Checks --entry-report of tools/rr3_cc_server.py v7.09 (issue #1290,
Time Trial cut exploit, draft rule t10) with made-up ghosts on a round
track (no game, no network):
- ghost_entry_exit: entry = speed over the first 416 ms (the lap starts),
  exit = speed over the 416 ms before the lap time (the finishing lap
  crosses the same line), match = metres from sample 0 to the point at the
  lap time; a clean flying lap has entry = exit, a lap that starts off a
  cut is faster at entry, a rolling start (lap 1) slower;
- skips: unreadable file, no sample after the lap time, first sample not
  at 0 ms, a position that is not a finite number;
- entry_would_hold: over T10_OVER and T10_MIN, crossings matched;
- entry_report: read-only (index unchanged), totals, skip reasons, the
  line-mismatch count, the spread and start kinds over trusted matched
  ghosts, the threshold table, the top list (cut first, "would hold",
  untrusted marked and kept out of the table), the stored time's state,
  --entry-event lists every ghost of the event;
- the command line: --entry-report runs it and exits.
Usage: python3 tools/tests/rr3_cc_entry_test.py
"""
import json
import math
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
from rr3_ghost_sample import make_ghost  # noqa: E402

EV, EV2, CAR = 9900, 9901, 194
L = 3000.0                       # track length, metres
R = L / (2 * math.pi)


def profile(v0, v1, ramp_s):
    """Distance (m) after t s: speed v0 at the line, linear to v1 over ramp_s, then v1."""
    def s(t):
        if t < ramp_s:
            return v1 * t + (v0 - v1) * (t - t * t / (2 * ramp_s))
        return v1 * t + (v0 - v1) * ramp_s / 2
    return s


def lap_of(s):
    lo, hi = 0.0, 1000.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if s(mid) < L else (lo, mid)
    return round(hi * 1000)


def loop_ghost(s, lap_ms=None, extra_ms=1500, ev=EV):
    """A ghost driven round the track with distance function s; lap_ms
    written in the record (default: the real lap)."""
    real = lap_of(s)
    lap_ms = real if lap_ms is None else lap_ms
    n = (real + extra_ms) // 208 + 1

    def path(i, t):
        a = s(t / 1000) / R
        return R * math.cos(a), R * math.sin(a)
    return make_ghost(event=ev, car=CAR, lap_ms=lap_ms, samples=n, path=path), lap_ms


# --- ghost_entry_exit and entry_would_hold ------------------------------------------------
clean, lap_c = loop_ghost(profile(50, 50, 1))
c = server.ghost_entry_exit(clean, lap_c)
assert abs(c["entry"] - 50) < 0.1 and abs(c["exit"] - 50) < 0.1 and c["match"] < 0.5, c
assert not server.entry_would_hold(c)
cut, lap_x = loop_ghost(profile(58, 50, 2))           # 8 m/s carried over, gone in 2 s
c = server.ghost_entry_exit(cut, lap_x)
assert 56.9 < c["entry"] < 57.4 and abs(c["exit"] - 50) < 0.1 and c["match"] < 0.5, c
assert server.entry_would_hold(c) and not server.entry_would_hold(c, over=0.15)
assert not server.entry_would_hold(c, at_least=8)
roll, lap_r = loop_ghost(profile(30, 50, 3))          # lap 1: the game's rolling start
c = server.ghost_entry_exit(roll, lap_r)
assert c["entry"] < 32 and abs(c["exit"] - 50) < 0.1 and not server.entry_would_hold(c), c
c = server.ghost_entry_exit(cut, lap_x + 900)         # wrong lap time: the crossings don't meet
assert c["match"] > server.ENTRY_MATCH_M and not server.entry_would_hold(c), c
short, _l = loop_ghost(profile(50, 50, 1), extra_ms=-2000)
assert server.ghost_entry_exit(short, lap_c) == {"skip": "no sample after the lap"}
assert server.ghost_entry_exit(b"not a ghost", 60000) == {"skip": "unreadable"}
late = make_ghost(event=EV, car=CAR, lap_ms=60000, samples=300, path=lambda i, t: (float(i), 0.0))
assert server.ghost_entry_exit(late, 60000)["match"] > 200          # a straight line never comes back
nan = make_ghost(event=EV, car=CAR, lap_ms=60000, samples=300, at=(5, float("nan"), 0.0))
assert server.ghost_entry_exit(nan, 60000) == {"skip": "bad position"}
assert server.ghost_at([(0, 0, 0), (10, 0, 100)], 50) == (5, 0) and server.ghost_at([(0, 0, 0)], 50) is None
assert server.ghost_points(b"x") is None

# --- entry_report ---------------------------------------------------------------------------
d = tempfile.mkdtemp()
gdir = os.path.join(d, "ghosts")
os.makedirs(gdir)
index, members, usernames, times = {}, {}, {}, {}


def put(member, body, lap_ms, ev=EV, time_ms=None, held=None):
    name = f"{member}_{ev}"
    with open(os.path.join(gdir, name + ".bin"), "wb") as f:
        f.write(body)
    index[name] = {"lap_ms": lap_ms, "car": CAR, "date": "2026-12-03"}
    key = f"h:{member:064x}"
    members[key] = member
    usernames[key] = f"P{member}"
    e = {"time_ms": time_ms or lap_ms}
    if held:
        e["held"] = held
    times.setdefault(str(ev), {})[key] = e


for i in range(10):                                   # honest flying laps, 49.5 .. 50.4 m/s
    v = 49.5 + i / 10
    body, lap = loop_ghost(profile(v, v, 1))
    put(5000 + i, body, lap)
for i in range(3):                                    # rolling starts
    body, lap = loop_ghost(profile(30 + i, 50, 3))
    put(5100 + i, body, lap)
put(5200, cut, lap_x)                                 # the cut, trusted: shown, would hold
put(5201, cut, lap_x, held=["t2"])                    # the same, untrusted (banned)
put(5300, cut, lap_x + 900)                           # line mismatch
put(5400, short, lap_c)                               # no sample after the lap
put(5500, b"garbage", 60000)                          # unreadable
body, lap = loop_ghost(profile(50, 50, 1), ev=EV2)
put(5000, body, lap, ev=EV2)                          # another event
with open(os.path.join(gdir, "index.json"), "w") as f:
    json.dump({"ghosts": index}, f)
paths = [os.path.join(d, n) for n in ("times.json", "members.json", "usernames.json")]
for p, obj in zip(paths, (times, {"members": members}, usernames)):
    with open(p, "w") as f:
        json.dump(obj, f)
before = open(os.path.join(gdir, "index.json")).read()
r = server.entry_report(gdir, *paths, {5201})
assert open(os.path.join(gdir, "index.json")).read() == before, "report wrote the index"
lines = r.splitlines()
assert lines[0].startswith(f"entry report (v{server.VERSION}, #1290 draft t10): 17 ghost(s) measured, "
                           "skipped: 1 no sample after the lap, 1 unreadable; 1 with the finish more than 15 m"), r
assert "trusted, matched: 15;" in r, r                # 11 flying (10 + EV2), 3 rolling, the trusted cut
assert "start kind (entry vs exit): 3 more than 5% slower (rolling start, lap 1), 11 within 5% (flying " \
       "start), 1 more than 5% faster" in r, r
assert "  OVER 4%: MIN 1: 1, MIN 2: 1, MIN 3: 1" in r and "  OVER 2%: MIN 1: 1, MIN 2: 1, MIN 3: 1" in r, r
assert "  OVER 10%: MIN 1: 1, MIN 2: 1, MIN 3: 1" in r, r        # +14 %: held at every step
top = [ln for ln in lines if ln.startswith("  member ")]
assert len(top) == 17 and top[0].startswith(("  member 5200 P5200, event 9900",
                                             "  member 5201 P5201 [untrusted], event 9900")), top[:3]
cut_lines = [ln for ln in top if "member 5200 " in ln or "member 5201 " in ln]
assert all("would hold" in ln and "+14." in ln for ln in cut_lines), cut_lines
assert "[untrusted]" in [ln for ln in top if "member 5201 " in ln][0] and "stored time held t2" in r, r
assert "line mismatch; stored time" in [ln for ln in top if "member 5300 " in ln][0], top
assert "stored time 59.840 s shown" in [ln for ln in top if "member 5200 " in ln][0], top
assert all("member 5400 " not in ln and "member 5500 " not in ln for ln in top)
assert "km/h" in top[0] and "finish 0." in top[0], top[0]
r_top = server.entry_report(gdir, *paths, {5201}, top=2)
assert "top 2 by entry over exit" in r_top and len([ln for ln in r_top.splitlines() if ln.startswith("  member ")]) == 2
r_ev = server.entry_report(gdir, *paths, set(), event=EV2)
assert "1 ghost(s) measured on event 9901" in r_ev and "every ghost on the event" in r_ev, r_ev
assert "member 5000 P5000, event 9901" in r_ev and ": ok; stored time" in r_ev, r_ev
assert server.entry_report(os.path.join(d, "none"), *paths).startswith("entry report: no ghosts")

# --- the command line -----------------------------------------------------------------------
out = subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_cc_server.py"), "--entry-report",
                      "--ghosts", gdir, "--times", paths[0], "--members", paths[1], "--usernames", paths[2],
                      "--entry-event", str(EV2)], capture_output=True, text=True, timeout=120)
assert out.returncode == 0 and "1 ghost(s) measured on event 9901" in out.stdout, (out.returncode, out.stdout,
                                                                                    out.stderr[-2000:])
assert "entry_report" in server.REPORT_MODES

print("rr3_cc_entry_test: OK")
