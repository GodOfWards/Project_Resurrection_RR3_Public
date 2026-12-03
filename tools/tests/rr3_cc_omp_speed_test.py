#!/usr/bin/env python3
"""Checks --omp-speed-report of tools/rr3_cc_server.py v6.31 (issue #914)
with made-up races written by rr3_mp_server.py's own Replays class (no
game, no network).
- speed from positions: hypot(dx, dy) / 10 / (dt / 1000) x 3.6, samples
  100-600 ms apart; a jump over 1000 km/h is left out and counted; a
  player with fewer than 50 speeds is left out and counted;
- reference: the median p98 of 5+ other members with the same car (on the
  same track when --omp-results names it), else the room's other players;
- a car 1.5x its usual speed is listed (x1.25), with the phone's v p98;
  honest players are not; --omp-speed-flag moves the line;
- an untrusted member is measured and listed "(untrusted)" but never part
  of a reference;
- totals first and last; no player names in the output.

Usage: python3 tools/tests/rr3_cc_omp_speed_test.py
"""
import contextlib
import io
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_mp_server as mp  # noqa: E402

T0 = 1_800_000_000
CHEAT, GUEST_CAR = 7349999, 300


def pos(x, clk, kmh):
    vx = round(kmh / 3.6 * 256)
    return struct.pack("<iihhhhhhhBQ", x, 0, 0, vx, 0, 0, 0, 0, 0, 2, clk)


def drive(rep, room, slot, kmh, n=100, t0=0, jump=False):
    """n position samples 208 ms apart at kmh along x (raw units: dm x 25.6)."""
    x, clk = 0, 1_000_000 + t0
    for i in range(n):
        step = kmh / 3.6 * 0.208 * 10 * 25.6
        x += round(step * (40 if jump and i == n // 2 else 1))
        clk += 208
        rep.record(room, slot, 12, pos(x, clk, kmh), now=10.0 + i * 0.208)


def main():
    d = tempfile.mkdtemp()
    folder = os.path.join(d, "replays")
    results = os.path.join(d, "results.jsonl")
    recs = []
    with contextlib.redirect_stdout(io.StringIO()):
        rep = mp.Replays(folder)
        for k in range(6):                  # six honest races: car 100 ~240 km/h, car 200 ~200 km/h
            room = mp.Room(10 + k, 1001, 1)
            a, b = 7340001 + k, 7340101 + k
            unix = T0 + 3600 * k
            rep.start(room, [("A", 100, a), ("B", 200, b)], now=0.0, unix=unix)
            drive(rep, room, 0, 238 + k, jump=(k == 0))
            drive(rep, room, 1, 198 + k)
            rep.close(room, "test")
            recs.append({"started": unix, "track": 24, "players": [{"member": a}, {"member": b}]})
        room = mp.Room(30, 1001, 1)         # the case: car 100 at 370 km/h, an honest car 100, a guest
        unix = T0 + 3600 * 7
        rep.start(room, [("Cheat", 100, CHEAT), ("Fair", 100, 7340001), ("Gus", GUEST_CAR, None),
                         ("Short", 200, 7340201)], now=0.0, unix=unix)
        drive(rep, room, 0, 370)
        drive(rep, room, 1, 241)
        drive(rep, room, 2, 230)
        drive(rep, room, 3, 300, n=20)      # too few speeds: left out
        rep.close(room, "test")
        recs.append({"started": unix, "track": 24, "players": [{"member": CHEAT}, {"member": 7340001},
                                                               {"member": 7340201}]})
    with open(results, "w") as f:
        f.write("".join(json.dumps(r) + "\n" for r in recs))

    # speeds: 240 km/h along x is 240 km/h; the jump is left out
    c = {"t": [0, 208, 416, 1500], "x": [0, 139, 278, 9999], "y": [0, 0, 0, 0]}
    sp, j = server.omp_speeds(c)
    assert len(sp) == 2 and all(abs(v - 240.6) < 1 for v in sp) and j == 0, (sp, j)   # 1084 ms: skipped
    c = {"t": [0, 208, 416], "x": [0, 139, 9000], "y": [0, 0, 0]}
    assert server.omp_speeds(c)[1] == 1

    out = server.omp_speed_report(folder, None, {100: "Camaro"})
    lines = out.splitlines()
    assert lines[0] == lines[-1] and lines[0].startswith("omp speed report: 7 replay(s) read (0 unreadable), "
                                                         "15 player-race(s) measured (1 with fewer than 50"), out
    assert "1 jump(s) over 1000 km/h left out" in lines[0], lines[0]
    assert "reference: 0 same car+track, 14 same car, 1 room, 0 none" in lines[0], lines[0]
    assert "1 at x1.25 or more" in lines[0], lines[0]
    assert len(lines) == 3, out
    hit = lines[1]
    assert f"slot 0 member {CHEAT}, car 100 Camaro, track ?, league 1: p98 370 max 370 km/h" in hit, hit
    assert "(car) x1.5" in hit and "phone v p98 370 (positions x1.00)" in hit, hit
    assert "Cheat" not in out and "Fair" not in out and "Gus" not in out

    # with --omp-results: same car on the same track; the cheat is untrusted: listed, never a reference
    out = server.omp_speed_report(folder, results, {}, untrusted={CHEAT})
    lines = out.splitlines()
    assert "reference: 14 same car+track, 0 same car, 1 room, 0 none" in lines[0], lines[0]
    assert f"member {CHEAT} (untrusted), car 100, track 24" in lines[1] and "(car+track) x1.5" in lines[1], out
    # the guest's room reference: median of 370 and 241; the cheat stays in the room (it is the race)
    assert len(lines) == 3, out

    # the flag line moves; nothing listed at x2
    out = server.omp_speed_report(folder, results, {}, flag=2.0)
    assert "0 at x2.00 or more" in out and len(out.splitlines()) == 2, out
    # no replays: a report that says so
    out = server.omp_speed_report(os.path.join(d, "none"))
    assert out.startswith("omp speed report: 0 replay(s) read") and "p98/reference: none" in out, out
    print("rr3_cc_omp_speed_test: all checks passed")


if __name__ == "__main__":
    main()
