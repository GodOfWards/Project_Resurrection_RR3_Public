#!/usr/bin/env python3
"""Checks tools/rr3_omp_contact_report.py v1.2 (issue #1309) with made-up
races (no game, no network). Each race file is written by
rr3_mp_server.py's own Replays class, so the report reads MP's format.
v1.2's hit test (#1309 spec): a reaction of one car (push, knock, jolt)
with another car near it.
- a push from behind (B pushed 4 m/s, A unchanged, 0.5 m away): one light
  hit, B struck, given by A (4 m/s faster), kind rear-end; never an
  approach;
- the same push at 5 m/s: heavy (15 km/h line);
- the same push with no car within 1.0 m: no hit, one unexplained;
- two ghost cars through each other in a steady corner: an approach, no
  hit, no reaction; a steady 40 deg/s corner gives no jolt; a clean
  close pass 1.5 m apart: no approach (true size);
- a ram where both cars react (A knocked -9 m/s, B pushed +8): one heavy
  hit, both struck, nobody given;
- a side hit: A's heading jolts 20 degrees (96 deg/s) with B touching and
  moving in: A struck, given by B, kind side (a guest on the same road);
- blame from speeds, not positions: a knocked car that was faster ran
  into the other (it gave the hit); a push with the near car at the same
  speed: no blame; a pusher that already shows ahead in the replay (the
  delay between phones) still gave the push;
- reactions() alone: a drop with the brake on is no knock, brake off is;
  a reset (300 m jump) and lag (45 m/s change) are left out; nothing
  before 2 s or below 11 m/s;
- box_gap: half the distance side by side or nose to tail, negative when
  overlapping, and the same as overlap() with that margin;
- the heading convention (sign and zero) is learnt from the samples;
- each replay matched to CC's settled record (same member ids, closest
  "started", 120 s before the launch to 1800 s after it): only
  "contact": true races counted; ghost and unknown races only totalled;
  no results file = every race unknown; --contact counts every race;
  --ghost-check runs the hit test on ghost races and lists their hits;
- the CLI: --date picks the day folder, --results, --json, the flag
  (--flag-min-races, --flag-rate), the given/race spread, heavy/light
  per member, unreadable files and lines, no player names in the output.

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
                            push_dv=rep.PUSH_DV, knock_dv=rep.KNOCK_DV, jolt=rep.JOLT_DEG_S, near=rep.NEAR_M,
                            touch=rep.TOUCH_M, heavy_dv=rep.HEAVY_DV, ghost_check=False, align=rep.ALIGN_DEG,
                            flag_rate=rep.FLAG_RATE, flag_min_races=rep.FLAG_MIN_RACES, contact=False)
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


def one(folder, rid):
    path = next(p for p in rep.find_files(folder) if p.endswith(rid + ".rpl.gz"))
    h, recs = rep.read_replay(path)
    return rep.analyse_race(h, recs, cfg())


def rotated(v, deg):
    """Velocity v m/s turned deg degrees to the right of +x (the road)."""
    return (v * math.cos(math.radians(deg)), -v * math.sin(math.radians(deg)), 2)


def car(samples):
    """Hand-made samples (t ms, x, y, vx, vy, flags) as with_angles gives them (angle = direction)."""
    return [(t, x, y, vx, vy, math.atan2(vy, vx), fl, 0) for t, x, y, vx, vy, fl in samples]


def main():
    d = tempfile.mkdtemp()
    folder = os.path.join(d, "replays")

    # 1. push from behind: B (30 m/s) 15.9 m ahead of A (34 m/s); at 2.6 s 1.0 m between them (gap 0.5)
    #    B is pushed to 34 m/s, A drives on: they stay 1.0 m apart, never overlapping
    push = [straight(0, 0, 34, 0), after(2.6, straight(15.9, 0, 30, 0), (34, 0, 2))]
    r_push = write_race(folder, push)
    r = one(folder, r_push)
    assert r["approaches"] == [] and len(r["hits"]) == 1 and r["unexplained"] == 0, r
    hit = r["hits"][0]
    assert hit["struck"] == [1] and hit["by"] == 0 and hit["given"] == A and hit["taken"] == B and hit["hit"] == 1, hit
    assert hit["kind"] == "rear-end" and not hit["heavy"] and not hit["jolt"] and hit["size_ms"] == 4.0, hit
    assert 2400 <= hit["t_ms"] <= 2600, hit
    assert [(y["slot"], y["type"]) for y in hit["reaction"]] == [(1, "push")], hit
    assert 0.4 <= hit["reaction"][0]["gap_m"] <= 0.7, hit

    # 2. the same push to 35 m/s (5 m/s, over 15 km/h): heavy
    r_heavy = write_race(folder, [straight(0, 0, 34, 0), after(2.6, straight(15.9, 0, 30, 0), (35, 0, 2))])
    hit = one(folder, r_heavy)["hits"][0]
    assert hit["heavy"] and hit["size_ms"] == 5.0, hit

    # 3. the same push with A 60 m behind: no hit, one unexplained reaction
    r_alone = write_race(folder, [straight(-60, 0, 34, 0), push[1]])
    r = one(folder, r_alone)
    assert r["hits"] == [] and r["unexplained"] == 1, r

    # 4. ghosts through each other on the same line in a steady corner: an overlap, no reaction, no hit
    r_ghost = write_race(folder, [arc(100, 32, 0.15), arc(100, 28, 0.0)], node=around)
    r = one(folder, r_ghost)
    assert len(r["approaches"]) == 1 and r["approaches"][0]["ms"] >= 1000, r["approaches"]
    assert r["hits"] == [] and r["unexplained"] == 0, r
    #    a steady 40 deg/s corner (r 50 m at 35 m/s) gives no jolt
    corner = [(n * 208,) + arc(50, 35, 0)(n * 0.208)[:4] + (2,) for n in range(30)]
    assert rep.reactions(car(corner), cfg()) == []
    #    a clean close pass in the corner, 1.5 m between the cars: no approach at true size
    r_pass = write_race(folder, [arc(100, 32, 0.15), arc(103.5, 28, 0.0)], node=around)
    r = one(folder, r_pass)
    assert r["approaches"] == [] and r["hits"] == [], r

    # 5. ram, both react: A (40 m/s) reaches B (30 m/s) at 3.0 s, 0.5 m into it; A knocked to 31, B pushed to 38
    both = [after(3.0, straight(0, 0, 40, 0), (31, 0, 2)), after(3.0, straight(34, 0, 30, 0), (38, 0, 2))]
    r_both = write_race(folder, both)
    r = one(folder, r_both)
    assert len(r["hits"]) == 1, r["hits"]
    hit = r["hits"][0]
    assert hit["struck"] == [0, 1] and hit["by"] is None and hit["given"] is None and hit["taken"] is None, hit
    assert hit["heavy"] and hit["size_ms"] == 9.0, hit
    assert sorted(y["type"] for y in hit["reaction"]) == ["knock", "push"], hit

    # 6. side hit: B (4 m to A's left) drifts in at 2 m/s from 2 s and touches A at 3.0 s; A's direction
    #    turns 20 degrees right (yaw rate 0 -> 96 deg/s -> 0), B straightens. A guest (C) on the same road
    #    30 m ahead gives the road's direction
    b_in = after(2.0, straight(0, 4, 40, 0), (40, -2, 2))
    side = [after(3.0, straight(0, 0, 40, 0), rotated(40, 20)), after(3.0, b_in, (40, 0, 2)), straight(30, 2, 40, 0)]
    r_side = write_race(folder, side, members=(A, B, None))
    r = one(folder, r_side)
    assert len(r["hits"]) == 1, r["hits"]
    hit = r["hits"][0]
    assert hit["struck"] == [0] and hit["by"] == 1 and hit["given"] == B and hit["taken"] == A, hit
    assert hit["kind"] == "side" and hit["jolt"] and hit["size_ms"] == 0.0 and not hit["heavy"], hit
    assert all(y["type"] == "jolt" and 60 <= y["value"] < 120 for y in hit["reaction"]), hit

    # 6b. blame from speeds (other folder: not in the CLI counts). A knock where the knocked car was faster:
    #     A (40 m/s) runs into B (30 m/s) at 3.0 s and drops to 30, B drives on: A did it, B was hit
    other = os.path.join(d, "other")
    r = one(other, write_race(other, [after(3.0, straight(0, 0, 40, 0), (30, 0, 2)), straight(34, 0, 30, 0)]))
    assert len(r["hits"]) == 1, r["hits"]
    hit = r["hits"][0]
    assert hit["struck"] == [0] and hit["by"] == 0 and hit["given"] == A and hit["taken"] == B, hit
    assert hit["hit"] == 1 and [y["type"] for y in hit["reaction"]] == ["knock"], hit
    #     a push with the near car beside at the same speed (3 m to the side, gap 0.5): B hit, no blame
    r = one(other, write_race(other, [straight(10, 3, 30, 0), after(2.6, straight(10, 0, 30, 0), (34, 0, 2))]))
    assert len(r["hits"]) == 1, r["hits"]
    hit = r["hits"][0]
    assert hit["struck"] == [1] and hit["by"] is None and hit["given"] is None and hit["taken"] == B, hit
    #     the pusher already ahead in the replay (the delay between phones): A (36 m/s, 2.5 m to the side)
    #     shows 5.6-8 m ahead of B (30) when B is pushed to 34: still A's push (faster), whatever the positions
    r = one(other, write_race(other, [straight(-7.4, 2.5, 36, 0), after(2.6, straight(0, 0, 30, 0), (34, 0, 2))]))
    assert len(r["hits"]) == 1 and r["hits"][0]["by"] == 0 and r["hits"][0]["given"] == A, r["hits"]

    # 7. reactions() alone
    slow = lambda fl: car([(2000 + n * 208, 30 * n * 0.208, 0, 30 if n < 3 else 24, 0, fl) for n in range(6)])
    assert rep.reactions(slow(1), cfg()) == []                       # brake on: no knock
    got = rep.reactions(slow(2), cfg())                              # brake off: a 6 m/s knock
    assert [(w, round(v, 1)) for _t, w, v in got] == [("knock", 6.0)], got
    jump = car([(2000 + n * 208, 30 * n * 0.208 + (300 if n >= 3 else 0), 0, 30 if n < 3 else 40, 0, 2)
                for n in range(6)])
    assert rep.reactions(jump, cfg()) == []                          # a reset (300 m in 208 ms)
    lag = car([(2000 + n * 208, 30 * n * 0.208, 0, 30 if n < 3 else -15, 0, 2) for n in range(6)])
    assert rep.reactions(lag, cfg()) == []                           # lag (45 m/s change)
    early = car([(n * 208, 30 * n * 0.208, 0, 30 if n < 3 else 36, 0, 2) for n in range(6)])
    assert rep.reactions(early, cfg()) == []                         # before 2 s
    crawl = car([(2000 + n * 208, 8 * n * 0.208, 0, 8 if n < 3 else 12, 0, 2) for n in range(6)])
    assert rep.reactions(crawl, cfg()) == []                         # under 11 m/s

    # 8. box_gap: side by side 3.0 m apart (1.0 m between) = 0.5; nose to tail 4.0 m (overlap 0.5) = -0.25
    st = (lambda x, y, a=0.0: rep.state(x, y, 30, 0, a, 2, 0))
    hl, hw = rep.CAR_LENGTH / 2, rep.CAR_WIDTH / 2
    assert abs(rep.box_gap(st(0, 0), st(0, 3.0), hl, hw) - 0.5) < 1e-9
    assert abs(rep.box_gap(st(0, 0), st(4.0, 0), hl, hw) + 0.25) < 1e-9
    for q in (st(3.1, 2.4, 0.4), st(-2, -2.9, -0.3), st(5, 1, 1.2)):
        g = rep.box_gap(st(0, 0), q, hl, hw)
        assert rep.overlap(st(0, 0), q, hl + g + 1e-6, hw + g + 1e-6) and not rep.overlap(st(0, 0), q, hl + g - 1e-3,
                                                                                            hw + g - 1e-3), g

    # 9. heading convention: learnt sign and zero on a lap of a circle (heading = 30 - direction, unwrapped)
    samples = []
    for n in range(60):
        a = n * 0.1
        samples.append((n * 200, 0, 0, -30 * math.sin(a), 30 * math.cos(a), 30 - math.degrees(a + math.pi / 2), 2, n))
    sign, off = rep.heading_convention(samples)
    assert sign == -1 and abs(rep.wrap(off - math.radians(30))) < 0.01, (sign, off)
    angs = rep.with_angles(samples)
    assert all(abs(rep.wrap(s[5] - math.atan2(s[4], s[3]))) < 0.02 for s in angs)

    # 10. the races' records in CC's results file
    r_push2 = write_race(folder, push, unix=T0 + 86400)
    at = (lambda rid, d=0: LAUNCHES[rid] // 1000 + d)     # a record's "started": launch + d s

    def record(rid, started, contact=None, members=(A, B), rec_id=None):
        r = {"id": rec_id or rid.replace("-", "")[-6:], "week": 1, "track": 1, "started": started,
             "settled": started + 300,
             "players": [{"member": m, "position": i + 1} for i, m in enumerate(members)] + [{"member": 0}]}
        if contact is not None:
            r["contact"] = contact
        return json.dumps(r)
    lines = [
        record(r_push, at(r_push, -300), rec_id="before"),  # the same members' race before: not the closest
        record(r_push, at(r_push, -5), True),               # contact: counted
        record(r_heavy, at(r_heavy, -5)),                   # no "contact": a ghost race (its hit: --ghost-check)
        record(r_alone, at(r_alone, 121)),                  # launch 121 s before "started": unknown
        record(r_alone, at(r_alone, -1801), True),          # launch 1801 s after "started": unknown
        record(r_alone, at(r_alone, -5), True, members=(A, 7340099)),   # other members: unknown
        record(r_ghost, at(r_ghost, -5), True),             # contact: its overlap counts, no hit
        record(r_pass, at(r_pass, -5), False),              # "contact": false: ghost
        record(r_both, at(r_both, -5), True),               # contact
        record(r_side, at(r_side, -5), True),               # contact (a guest in the race: left out of the ids)
        record(r_push2, at(r_push2, 120), True),            # launch 120 s before "started": still matched
        "not json", "",
        json.dumps({"id": "g", "started": at(r_push), "players": [{"member": 0}, {"member": 0}]}),  # guests: skipped
        json.dumps({"id": "x", "started": "soon", "players": [{"member": A}]}),
    ]
    results = os.path.join(d, "rr3-omp-results.jsonl")
    with open(results, "w") as f:
        f.write("\n".join(lines) + "\n")
    res = rep.Results(results)
    assert res.found and res.records == 11 and res.bad == 2, (res.records, res.bad)
    for rid, want in ((r_push, "contact"), (r_heavy, "ghost"), (r_alone, "unknown"), (r_ghost, "contact"),
                      (r_pass, "ghost"), (r_both, "contact"), (r_side, "contact"), (r_push2, "contact")):
        path = next(p for p in rep.find_files(folder) if p.endswith(rid + ".rpl.gz"))
        got = res.match(*rep.read_replay(path))
        assert got[1] == want, (rid, got, want)
    assert res.match(*rep.read_replay(next(p for p in rep.find_files(folder) if r_push in p)))[0] \
        == r_push.replace("-", "")[-6:]                     # the closest record, not the one 300 s before

    def run(*args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rep.main(["--replays", folder, *args])
        return out.getvalue()

    # 11. the CLI, one day, with the results file: 4 contact races (push, ghost overlap, both, side), 2 ghost,
    #     1 unknown
    t = run("--date", "2027-01-15", "--results", results)
    assert "7 race(s) read: 4 contact, 2 ghost and 1 unknown (left out); 0 unreadable" in t, t
    assert "rr3-omp-results.jsonl: 11 record(s), 2 unreadable line(s)" in t, t
    assert "contact races only" in t and "approaches" in t and "ghost check" not in t, t
    assert "flagged: none" in t and "Name0" not in t and "Name1" not in t, t
    assert "rear-end: member 7340001 -> member 7340002, light (slot 1 push 4 m/s" in t, t
    assert "member 7340001 and member 7340002 both struck, heavy" in t, t
    assert "side: member 7340002 -> member 7340001, light (slot 0 jolt" in t, t
    j = json.loads(run("--date", "2027-01-15", "--results", results, "--json"))
    assert j["version"] == "1.2" and j["source"] == "results", j
    assert j["race_modes"] == {"contact": 4, "ghost": 2, "unknown": 1} and j["unknown_races"] == [r_alone], j
    assert j["ghost_check"] is None and j["unexplained"] == 0, j
    ma, mb = (next(r for r in j["members"] if r["member"] == m) for m in (A, B))
    assert (ma["races"], ma["hits_given"], ma["hits_taken"], ma["unblamed"]) == (4, 1, 2, 0), ma
    assert (mb["races"], mb["hits_given"], mb["hits_taken"], mb["unblamed"]) == (4, 1, 2, 0), mb
    assert (ma["hits_heavy"], ma["hits_light"], mb["hits_heavy"], mb["hits_light"]) == (1, 2, 1, 2), (ma, mb)
    assert ma["approaches"] >= 1 and all("heavy" in x and x["role"] in ("given", "taken") for x in ma["hits"]), ma
    assert {h["race"] for h in j["hits"]} == {r_push, r_both, r_side}, j["hits"]   # the ghost race's push left out
    assert all(h["record"] for h in j["hits"]) and j["guest_slots"] == 1, j
    assert all("dv" not in h and "reaction" in h for h in j["hits"]), j["hits"]

    # 12. --ghost-check: the ghost races (heavy push, pass) analysed and listed, not counted
    j = json.loads(run("--date", "2027-01-15", "--results", results, "--json", "--ghost-check"))
    gc = j["ghost_check"]
    assert gc["races"] == 2 and len(gc["hits"]) == 1 and gc["hits"][0]["race"] == r_heavy, gc
    assert gc["hits"][0]["heavy"] and gc["unexplained"] == 0 and j["settings"]["ghost_check"], gc
    assert len(j["hits"]) == 3 and j["race_modes"]["contact"] == 4, j
    t = run("--date", "2027-01-15", "--results", results, "--ghost-check")
    assert "ghost check: 2 ghost race(s), 1 hit(s) (should be about 0), 0 unexplained" in t, t
    assert f"ghost {r_heavy}" in t, t

    # 13. both days, flag at 3+ races: A gave 2 hits in 5 contact races (0.4), B 1 in 5 (0.2)
    j = json.loads(run("--results", results, "--json", "--flag-min-races", "3"))
    assert j["race_modes"] == {"contact": 5, "ghost": 2, "unknown": 1} and j["flagged"] == [], j
    assert j["given_per_race"] == {"members": 2, "median": 0.3, "p90": 0.4, "max": 0.4}, j["given_per_race"]
    t = run("--results", results, "--flag-min-races", "3", "--flag-rate", "0.4")
    assert "FLAG" in t and f"flagged: {A}" in t and "median 0.3, p90 0.4, max 0.4" in t, t

    # 14. no results file: every race unknown, nothing counted
    j = json.loads(run("--date", "2027-01-15", "--results", os.path.join(d, "none.jsonl"), "--json"))
    assert j["source"] == "none" and j["race_modes"] == {"contact": 0, "ghost": 0, "unknown": 7}, j
    assert j["members"] == [] and j["hits"] == [] and not j["results"]["found"], j
    assert "NOT FOUND" in run("--date", "2027-01-15", "--results", os.path.join(d, "none.jsonl"))

    # 15. --contact: every race counted, the results file not read: 5 hits (push, heavy, both, side, push2)
    j = json.loads(run("--from", "2027-01-15", "--to", "2027-01-16", "--contact", "--json",
                       "--flag-min-races", "3", "--results", os.path.join(d, "none.jsonl")))
    assert j["source"] == "forced" and j["races"] == 8 and j["race_modes"]["contact"] == 8, j
    assert len(j["hits"]) == 5 and j["unexplained"] == 1, j          # the lone push is unexplained
    ma, mb = (next(r for r in j["members"] if r["member"] == m) for m in (A, B))
    assert ma["races"] == 8 and ma["hits_given"] == 3 and ma["hits_taken"] == 2, ma
    assert mb["hits_given"] == 1 and mb["hits_taken"] == 4, mb
    assert ma["given_per_race"] == 0.375 and not ma["flag"], ma                      # under 0.5
    assert all(h["race"] and h["time"] for h in ma["hits"]), ma["hits"]

    # 16. an unreadable file is counted, not fatal
    with open(os.path.join(folder, "2027-01-15", "20270115-000000-99.rpl.gz"), "wb") as f:
        f.write(b"not gzip")
    j = json.loads(run("--date", "2027-01-15", "--results", results, "--json"))
    assert j["races"] == 7 and j["unreadable"] == 1 and j["race_modes"]["contact"] == 4, j
    print("rr3_omp_contact_report_test: all checks passed")


if __name__ == "__main__":
    main()
