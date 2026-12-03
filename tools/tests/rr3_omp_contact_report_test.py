#!/usr/bin/env python3
"""Checks tools/rr3_omp_contact_report.py v1.1 (issue #1309) with made-up
races (no game, no network). Each race file is written by
rr3_mp_server.py's own Replays class, so the report reads MP's format.
- a ram from behind: one hit, rear-end, given by the rammer;
- a side swipe: one hit, side, given by the car moving sideways;
- a clean close pass (2.2 m apart, in a corner): no approach, no hit;
- two ghost cars driving through each other in a corner, no velocity
  change: one approach (overlap), no hit;
- a missing sample: one sample dropped right before a ram still gives the
  hit; a 2 s hole is crossed on the velocity for 250 ms only, never further;
- the heading convention (sign and zero) is learnt from the samples;
- v1.1: each replay matched to CC's settled record (same member ids,
  closest "started", 120 s before the launch to 1800 s after it): only
  "contact": true races counted; ghost and unknown races only totalled;
  no results file = every race unknown; --contact counts every race;
- the CLI: --date picks the day folder, --results, --json, the flag
  (--flag-min-races, --flag-rate), the given/race spread, unreadable
  files and lines, no player names in the output.

Usage: python3 tools/tests/rr3_omp_contact_report_test.py
"""
import argparse
import contextlib
import io
import json
import math
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_mp_server as mp  # noqa: E402
import rr3_omp_contact_report as rep  # noqa: E402

T0 = 1_800_000_000              # 2027-01-15 08:00 UTC
A, B = 7340001, 7340002


def pos(x, y, vx, vy, hd, fl, clk, node=0):
    """msg 12's body: x/y and velocity in 1/256 m and m/s, heading in degrees."""
    return struct.pack("<iihhhhhhhBQ", round(x * 256), round(y * 256), node, round(vx * 256), round(vy * 256),
                       round(hd), 0, 0, 0, fl, clk)


def heading(vx, vy, prev=None):
    """The game's heading for a direction of travel: degrees, opposite sign
    (analysis/omp-replays.md section 8), unwrapped against prev."""
    h = -math.degrees(math.atan2(vy, vx))
    if prev is not None:
        h = prev + ((h - prev + 180) % 360 - 180)
    return h


def along_x(x, y):
    return int(x // 5) % 30000              # a spline node every 5 m along +x


def around(x, y):
    return int(math.atan2(y, x) % (2 * math.pi) * 100 / 5)     # every 5 m on a 100 m circle


SEQ = [0]
LAUNCHES = {}                       # race id -> its launch, Unix ms


def write_race(folder, cars, unix=T0, members=(A, B), skip=None, node=along_x):
    """cars: per slot a function t (s after the launch) -> (x, y, vx, vy,
    flags); samples every 208 ms from 0 to 6 s, slot i offset by 70 ms x i.
    skip: {slot: set of sample times (ms) left out}. Returns the race id."""
    skip = skip or {}
    with contextlib.redirect_stdout(io.StringIO()):
        replays = mp.Replays(folder)
        room = mp.Room(3, 1001, 1)
        SEQ[0] += 1                         # one race an hour: the race ids differ
        start = unix + 3600 * SEQ[0]
        launch = (start + 10) * 1000
        rid = replays.start(room, [(f"Name{i}", 400 + i, m) for i, m in enumerate(members)], now=100.0,
                            unix=start)
        LAUNCHES[rid] = launch
        replays.record(room, 0xFF, mp.REPLAY_LAUNCH, b"\x01" + struct.pack("<Q", launch), now=110.0)
        recs = []
        for slot, f in enumerate(cars):
            hd = None
            for n in range(30):
                t = n * 208 + 70 * slot
                x, y, vx, vy, fl = f(t / 1000)
                hd = heading(vx, vy, hd) if math.hypot(vx, vy) > 0.1 else (hd or 0)
                if t in skip.get(slot, ()):
                    continue
                recs.append((t, slot, pos(x, y, vx, vy, hd, fl, launch + t, node(x, y))))
        for t, slot, body in sorted(recs):
            replays.record(room, slot, 12, body, now=110.0 + t / 1000)
        replays.close(room, "test")
    return rid


def straight(x0, y0, vx, vy, fl=2):
    return lambda t: (x0 + vx * t, y0 + vy * t, vx, vy, fl)


def after(t_c, before, then):
    """before until t_c, then `then` (velocities) starting where before was at t_c."""
    def f(t):
        if t < t_c:
            return before(t)
        x, y, *_ = before(t_c)
        vx, vy, fl = then
        return (x + vx * (t - t_c), y + vy * (t - t_c), vx, vy, fl)
    return f


def arc(r, v, phase, fl=2):
    """Anticlockwise on a circle of radius r at v m/s, starting phase rad behind 0."""
    w = v / r

    def f(t):
        a = w * t - phase
        return (r * math.cos(a), r * math.sin(a), -v * math.sin(a), v * math.cos(a), fl)
    return f


def cfg(**kw):
    ns = argparse.Namespace(step=rep.STEP_MS, max_gap=rep.MAX_GAP_MS, extrapolate=rep.EXTRAPOLATE_MS,
                            car_length=rep.CAR_LENGTH, car_width=rep.CAR_WIDTH, margin=rep.MARGIN, merge=rep.MERGE_MS,
                            window=rep.WINDOW_MS, side_dv=rep.SIDE_DV, drop_dv=rep.DROP_DV, align=rep.ALIGN_DEG,
                            flag_rate=rep.FLAG_RATE, flag_min_races=rep.FLAG_MIN_RACES, contact=False)
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


def one(folder, rid):
    path = next(p for p in rep.find_files(folder) if p.endswith(rid + ".rpl.gz"))
    h, recs = rep.read_replay(path)
    return rep.analyse_race(h, recs, cfg())


def main():
    d = tempfile.mkdtemp()
    folder = os.path.join(d, "replays")

    # 1. ram from behind: A at 40 m/s, 20 m behind B at 30 m/s; boxes touch at 1.55 s, at 1.6 s (0.5 m in)
    #    A loses 10 m/s, B gains 8
    ram = [after(1.6, straight(0, 0, 40, 0), (30, 0, 2)), after(1.6, straight(20, 0, 30, 0), (38, 0, 2))]
    r = one(folder, write_race(folder, ram))
    assert len(r["approaches"]) == 1 and len(r["hits"]) == 1, r
    hit = r["hits"][0]
    assert hit["kind"] == "rear-end" and hit["given"] == A and hit["taken"] == B and hit["by"] == 0, hit
    assert 1500 <= hit["t_ms"] <= 1600 and hit["dv"]["drop"][0] >= 9, hit

    # 2. side swipe: side by side at 40 m/s, B 4 m to A's left drifts in at 2.5 m/s from 1 s; boxes touch
    #    about 1.75 s, at 1.9 s A is pushed 4 m/s to its right, B straightens. A guest (C) drives the same
    #    road 30 m ahead: the road's direction is the median of the three, so B's swerve doesn't move it
    b_in = after(1.0, straight(0, 4, 40, 0), (40, -2.5, 2))
    swipe = [after(1.9, straight(0, 0, 40, 0), (40, -4, 2)), after(1.9, b_in, (40, 0, 2)), straight(30, 2, 40, 0)]
    r = one(folder, write_race(folder, swipe, members=(A, B, None)))
    assert len(r["hits"]) == 1, r
    hit = r["hits"][0]
    assert hit["kind"] == "side" and hit["given"] == B and hit["taken"] == A, hit
    assert hit["dv"]["side"][0] >= 3.5, hit

    # 3. clean close pass in a corner: A (r 100 m, 32 m/s) passes B (r 103.5 m, 28 m/s): 1.5 m between
    #    the cars, more than the two 0.5 m margins
    r = one(folder, write_race(folder, [arc(100, 32, 0.15), arc(103.5, 28, 0.0)], node=around))
    assert r["approaches"] == [] and r["hits"] == [], r

    # 4. ghosts through each other on the same line in the corner: an overlap, no velocity change, no hit
    r = one(folder, write_race(folder, [arc(100, 32, 0.15), arc(100, 28, 0.0)], node=around))
    assert len(r["approaches"]) == 1 and r["hits"] == [], r
    assert r["approaches"][0]["ms"] >= 1000, r["approaches"]

    # 5a. a missing sample: A's sample at 1.456 s (just before the ram) is lost: still one rear-end hit
    r = one(folder, write_race(folder, ram, skip={0: {1456}}))
    assert len(r["hits"]) == 1 and r["hits"][0]["given"] == A, r["hits"]

    # 5b. a 2 s hole: A's last sample before it at 1.04 s (x 41.6), the next at 3.12 s 50 m to the side;
    #     B parked at x 70: A would reach it on its velocity, but only 250 ms are extrapolated
    hole = {0: {t for t in range(0, 6240, 208) if 1040 < t < 3120}}
    a_go = straight(0, 0, 40, 0)
    a_hole = (lambda t: a_go(t) if t <= 1.04 else (41.6, 50, 40, 0, 2))
    r = one(folder, write_race(folder, [a_hole, straight(70, 0, 0, 0, 0)], skip=hole))
    assert r["approaches"] == [], r["approaches"]
    #     B parked at x 49 instead: reached within 250 ms of A's last sample (boxes with margins meet at ~1.09 s)
    r = one(folder, write_race(folder, [a_hole, straight(49, 0, 0, 0, 0)], skip=hole))
    assert len(r["approaches"]) == 1 and 1040 <= r["approaches"][0]["t_ms"] <= 1290, r["approaches"]

    # 6. heading convention: learnt sign and zero on a lap of a circle (heading = 30 - direction, unwrapped)
    samples = []
    for n in range(60):
        a = n * 0.1
        samples.append((n * 200, 0, 0, -30 * math.sin(a), 30 * math.cos(a), 30 - math.degrees(a + math.pi / 2), 2, n))
    sign, off = rep.heading_convention(samples)
    assert sign == -1 and abs(rep.wrap(off - math.radians(30))) < 0.01, (sign, off)
    angs = rep.with_angles(samples)
    assert all(abs(rep.wrap(s[5] - math.atan2(s[4], s[3]))) < 0.02 for s in angs)

    # 7. the races' records in CC's results file (v1.1)
    write_race(folder, ram, unix=T0 + 86400)
    ram1, swipe_, pass_, ghost_, ram5a, hole_far, hole_near, ram2 = LAUNCHES
    at = (lambda rid, d=0: LAUNCHES[rid] // 1000 + d)     # a record's "started": launch + d s

    def record(rid, started, contact=None, members=(A, B), rec_id=None):
        r = {"id": rec_id or rid.replace("-", "")[-6:], "week": 1, "track": 1, "started": started,
             "settled": started + 300,
             "players": [{"member": m, "position": i + 1} for i, m in enumerate(members)] + [{"member": 0}]}
        if contact is not None:
            r["contact"] = contact
        return json.dumps(r)
    lines = [
        record(ram1, at(ram1, -300), rec_id="before"),      # the same members' race before: not the closest
        record(ram1, at(ram1, -5), True),                   # contact: counted
        record(swipe_, at(swipe_, -5), True),               # contact (a guest in the race: left out of the ids)
        record(pass_, at(pass_, -5)),                       # no "contact": a ghost race
        record(ghost_, at(ghost_, -5), True),               # contact: its overlap counts, no hit
        record(ram5a, at(ram5a, -5), False),                # "contact": false: ghost, its ram left out
        record(hole_far, at(hole_far, 121)),                # launch 121 s before "started": unknown
        record(hole_near, at(hole_near, -1801), True),      # launch 1801 s after "started": unknown
        record(hole_near, at(hole_near, -5), True, members=(A, 7340099)),   # other members: unknown
        record(ram2, at(ram2, 120), True),                  # launch 120 s before "started": still matched
        "not json", "",
        json.dumps({"id": "g", "started": at(ram1), "players": [{"member": 0}, {"member": 0}]}),  # guests: skipped
        json.dumps({"id": "x", "started": "soon", "players": [{"member": A}]}),
    ]
    results = os.path.join(d, "rr3-omp-results.jsonl")
    with open(results, "w") as f:
        f.write("\n".join(lines) + "\n")
    res = rep.Results(results)
    assert res.found and res.records == 10 and res.bad == 2, (res.records, res.bad)
    for rid, want in ((ram1, "contact"), (swipe_, "contact"), (pass_, "ghost"), (ghost_, "contact"),
                      (ram5a, "ghost"), (hole_far, "unknown"), (hole_near, "unknown"), (ram2, "contact")):
        path = next(p for p in rep.find_files(folder) if p.endswith(rid + ".rpl.gz"))
        got = res.match(*rep.read_replay(path))
        assert got[1] == want, (rid, got, want)
    assert res.match(*rep.read_replay(next(p for p in rep.find_files(folder) if ram1 in p)))[0] \
        == ram1.replace("-", "")[-6:]                       # the closest record, not the one 300 s before

    def run(*args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rep.main(["--replays", folder, *args])
        return out.getvalue()

    # 8. the CLI, one day, with the results file: 3 contact races (ram, swipe, ghost overlap), 2 ghost, 2 unknown
    t = run("--date", "2027-01-15", "--results", results)
    assert "7 race(s) read: 3 contact, 2 ghost and 2 unknown (left out); 0 unreadable" in t, t
    assert "rr3-omp-results.jsonl: 10 record(s), 2 unreadable line(s)" in t, t
    assert "contact races only" in t and "approaches" in t, t
    assert "flagged: none" in t and "Name0" not in t and "Name1" not in t, t
    j = json.loads(run("--date", "2027-01-15", "--results", results, "--json"))
    assert j["source"] == "results" and j["race_modes"] == {"contact": 3, "ghost": 2, "unknown": 2}, j
    assert sorted(j["unknown_races"]) == sorted([hole_far, hole_near]), j["unknown_races"]
    ma, mb = (next(r for r in j["members"] if r["member"] == m) for m in (A, B))
    assert ma["races"] == 3 and ma["approaches"] == 3 and ma["hits_given"] == 1 and ma["hits_taken"] == 1, ma
    assert mb["races"] == 3 and mb["hits_given"] == 1 and mb["hits_taken"] == 1, mb
    assert {h["race"] for h in j["hits"]} == {ram1, swipe_}, j["hits"]       # the ghost race's ram is left out
    assert all(h["record"] for h in j["hits"]) and j["guest_slots"] == 1, j

    # 9. both days, flag at 3+ races: A gave 2 hits in 4 contact races (0.5, flagged), B 1 in 4
    j = json.loads(run("--results", results, "--json", "--flag-min-races", "3"))
    assert j["race_modes"] == {"contact": 4, "ghost": 2, "unknown": 2} and j["flagged"] == [A], j
    assert j["given_per_race"] == {"members": 2, "median": 0.375, "p90": 0.5, "max": 0.5}, j["given_per_race"]
    t = run("--results", results, "--flag-min-races", "3")
    assert "FLAG" in t and f"flagged: {A}" in t and "rear-end: member 7340001 -> member 7340002" in t, t
    assert "median 0.375, p90 0.5, max 0.5" in t, t
    t = run("--results", results, "--flag-min-races", "3", "--flag-rate", "0.6")
    assert "flagged: none" in t, t

    # 10. no results file: every race unknown, nothing counted
    j = json.loads(run("--date", "2027-01-15", "--results", os.path.join(d, "none.jsonl"), "--json"))
    assert j["source"] == "none" and j["race_modes"] == {"contact": 0, "ghost": 0, "unknown": 7}, j
    assert j["members"] == [] and j["hits"] == [] and not j["results"]["found"], j
    assert "NOT FOUND" in run("--date", "2027-01-15", "--results", os.path.join(d, "none.jsonl"))

    # 11. --contact: every race counted (as v1.0's --contact), the results file not read
    j = json.loads(run("--from", "2027-01-15", "--to", "2027-01-16", "--contact", "--json",
                       "--flag-min-races", "3", "--results", os.path.join(d, "none.jsonl")))
    assert j["source"] == "forced" and j["races"] == 8 and j["race_modes"]["contact"] == 8, j
    ma, mb = (next(r for r in j["members"] if r["member"] == m) for m in (A, B))
    assert ma["races"] == 8 and ma["hits_given"] == 3 and ma["hits_taken"] == 1, ma   # 3 rams; the swipe
    assert mb["hits_given"] == 1 and mb["hits_taken"] == 3, mb
    assert ma["approaches"] == 6 and mb["approaches"] == 6, (ma, mb)                 # + ghost and 5b
    assert ma["given_per_race"] == 0.375 and not ma["flag"], ma                      # under 0.5
    assert all(h["race"] and h["time"] for h in ma["hits"]), ma["hits"]

    # 12. an unreadable file is counted, not fatal
    with open(os.path.join(folder, "2027-01-15", "20270115-000000-99.rpl.gz"), "wb") as f:
        f.write(b"not gzip")
    j = json.loads(run("--date", "2027-01-15", "--results", results, "--json"))
    assert j["races"] == 7 and j["unreadable"] == 1 and j["race_modes"]["contact"] == 3, j
    print("rr3_omp_contact_report_test: all checks passed")


if __name__ == "__main__":
    main()
