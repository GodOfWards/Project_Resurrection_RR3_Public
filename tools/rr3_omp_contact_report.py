#!/usr/bin/env python3
"""rr3_omp_contact_report.py: likely griefers in OMP, from MP's race replays.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

v1.0 (issue #1309, route 1; research analysis/omp-collision-count.md).
v1.1 (#1309, first live run 2026-12-01): each replay is matched to its
settled race in CC's --results (data/rr3-omp-results.jsonl), as CC's
replay page does, and only races with "contact": true are counted and
flagged; ghost and unmatched ("unknown") races are only totalled.
Reads the race files rr3_mp_server.py (v0.33 and later) writes in
--replays (YYYY-MM-DD/<race id>.rpl.gz) and, per member id, counts close
approaches between cars and probable hits, with who hit whom when the
geometry says so. Members whose hits given per race reach a threshold
are flagged. The tool only flags: it never penalises, and it changes no
file. Standard library only: install = copy this file, uninstall =
delete it. Guide: docs/omp-contact-report.md (every rule and threshold:
docs/details/omp-contact-report-details.md).

Per race:
- each car's track is its GAME_POS_UPDATE (12) samples, on the phone's
  synchronized clock, brought to one 50 ms grid: interpolated between two
  samples, and across a missing sample extrapolated with the velocity for
  at most --extrapolate ms from each side, never further;
- close approach: two cars' boxes (--car-length along each car's
  heading, --car-width across, each grown by --margin on every side)
  overlap;
- probable hit (v1.1; v1.2's test is below): a close approach, and
  during it or up to 600 ms after it, a change in one of the two cars'
  velocity that its own trend doesn't explain: sideways at least 3 m/s,
  or a speed drop of at least 4 m/s with the brake bit off;
- kind (v1.1 geometry, kept in v1.2 for staff reading): nose to tail
  "rear-end" if the car behind was closing; side by side "side" if one car
  moved sideways (across the road's direction at that spline node, from
  every car's samples) into the other; else "contact".

Contact or ghost: the replay doesn't say whether a race had contact on;
CC's settled record does ("contact": true, v6.04). A replay matches the
record with the same member ids, its launch from 120 s before the
record's "started" to 1800 s after it, the closest if several (CC's
ReplayIndex.record_for). Matched with "contact": true: a contact race,
counted. Matched without it: a ghost race (cars drive through each
other, a "hit" there is a kerb, a wall or lag), left out. Not matched
(no record yet, a guests-only race, no results file): unknown, left out.
--contact counts every race read as a contact race instead.

v1.2 (#1309 spec, decided 2026-12-13; labelling in
analysis/omp-collision-count.md section 6): v1.1's hit test (an overlap
plus a sideways change or a speed drop) counted about four times too
many hits: near-misses made by the 0.5 m margin, overlaps that are only
the delay between phones, and corners. A real hit is a reaction of one
car (often the struck one only, as each phone simulates its own car):
- reaction, from one car's own samples (two in a row 100-260 ms apart,
  above 11 m/s, from 2 s after the launch; resets and lag left out):
  push = speed gain >= --push-dv; knock = speed drop >= --knock-dv with
  the brake off; jolt = the yaw rate changing by >= --jolt deg/s (a change
  of turning, not a steady turn; >= 720 deg/s is a reset);
- near car: the gap between the two true-size boxes (how far each would
  have to grow on every side to touch; side by side or nose to tail, half
  the distance between them) from 400 ms before the reaction to 100 ms
  after it: <= --near for a push, <= --touch for a knock or a jolt (alone
  they also come from kerbs, walls and lifts); the closest car if
  several; no car near: "unexplained", counted only;
- one hit: the reactions of one pair within --merge ms; size = its largest
  push or knock; heavy at >= --heavy-dv or a jolt >= 120 deg/s;
- blame, from relative speeds 100 ms before (positions along the road
  are moved by the delay between phones): a pushed car was hit by the
  other if that one was >= 0.5 m/s faster; a knocked car ran into the
  other if it was >= 0.5 m/s faster; a jolted car was hit by the other if
  that one moved sideways into it at >= 0.5 m/s; else unblamed; both
  reacted: both struck, nobody given;
- approaches (overlaps) are still counted, at true size (--margin 0), but
  are no longer hits;
- --ghost-check runs the hit test on ghost races too and prints their
  hits (should stay near 0: a false-positive alarm after any tuning).

Usage:
  python3 tools/rr3_omp_contact_report.py                     # every day in data/replays
  python3 tools/rr3_omp_contact_report.py --date 2026-12-01
  python3 tools/rr3_omp_contact_report.py --from 2026-11-25 --to 2026-12-01 --results /path/rr3-omp-results.jsonl
  python3 tools/rr3_omp_contact_report.py data/replays/2026-12-01/X.rpl.gz --json
  python3 tools/rr3_omp_contact_report.py --date 2026-12-08 --ghost-check

Output: member ids, race ids and replay times only (no names; replays
hold no addresses).
"""
VERSION = "1.2"

import argparse
import datetime
import gzip
import json
import math
import os
import re
import statistics
import struct
import sys
import zlib

POS = struct.Struct("<iihhhhhhhBQ")     # msg 12's body (analysis/omp-replays.md 1.3, section 8)
REC = struct.Struct("<BBI")             # kind, slot, ms since MP's start (rr3_mp_server.py Replays)
RAW_MAX = 32 * 1024 * 1024              # a replay unpacks to at most this (as rr3_cc_server.py)
DAY_RE = re.compile(r"\d{4}-\d\d-\d\d")
K_POS, K_LAUNCH = 12, 61
BRAKE = 1                               # flags bit 0 (bit 1 is throttle)

# Defaults (each one an option; why: docs/details/omp-contact-report-details.md)
STEP_MS = 50                # the common clock's step
MAX_GAP_MS = 300            # two samples further apart than this are not interpolated (normal: 208-224)
EXTRAPOLATE_MS = 250        # across a hole, a car moves on its velocity this long from each side, no more
CAR_LENGTH = 4.5            # m, along the heading (the car size isn't in the replay)
CAR_WIDTH = 2.0             # m, across
MARGIN = 0.0                # m added on every side of each box for an approach (v1.1: 0.5; v1.2: approaches
                            # at true size, they are no longer hits)
MERGE_MS = 1000             # overlaps of one pair closer than this in time are one approach; reactions of
                            # one pair closer than this are one hit
# v1.2 hit test (#1309 spec; calibration on 20 ghost and 23 contact races: analysis/omp-collision-count.md 6)
PUSH_DV = 2.8               # m/s (10 km/h) speed gain between two samples: ghost races never reach it (max 8 km/h)
KNOCK_DV = 3.3              # m/s (12 km/h) speed drop between two samples, brake off on both
JOLT_DEG_S = 60.0           # deg/s change of yaw rate between two sample intervals
JOLT_RESET_DEG_S = 720.0    # deg/s: a yaw rate change this large is a reset, not a jolt
NEAR_M = 1.0                # m: gap to the other car for a push (the delay between phones moves cars apart)
TOUCH_M = 0.3               # m: gap to the other car for a knock or a jolt
HEAVY_DV = 4.2              # m/s (15 km/h): a hit's size from this is heavy (Safety Rating, #1323)
HEAVY_JOLT_DEG_S = 120.0    # deg/s: a jolt from this makes the hit heavy
REACT_MIN_SPEED = 11.0      # m/s (40 km/h): slower cars are not checked
REACT_FROM_MS = 2000        # ms after the launch: the start's own jostle and launch jumps are left out
REACT_DT_MIN, REACT_DT_MAX = 100, 260   # ms between the two samples (normal 208-224; a lost sample: no)
NEAR_BEFORE_MS, NEAR_AFTER_MS = 400, 100    # the near car is looked for from 400 ms before the reaction to 100 after
JUMP_DV = 40.0              # m/s: a velocity change this large between two samples is a reset or lag
TELEPORT = 150.0            # m/s between two samples: a reset, not interpolated
ALIGN_DEG = 45.0            # headings further apart than this: kind "contact"
REAR_CLOSE = 0.5            # m/s: relative speed that decides who did it (who_did_it), and a rear-end
SIDE_CLOSE = 1.0            # m/s: sideways speed into the other (and more than the other's) for kind "side"
FLAG_RATE = 0.5             # hits given per race to be flagged
FLAG_MIN_RACES = 5          # races a member needs before a flag
HEADING_MIN_SPEED = 5.0     # m/s: samples used to find a car's heading convention
HEADING_MIN_N = 5
HEADING_MIN_R = 0.8         # how well heading and direction of travel agree (0..1) to use the heading
ROAD_NODES = 3              # the road's direction at a node: samples within this many nodes of it
ROAD_MIN_SPEED = 5.0        # m/s
ROAD_MIN_N = 3
MATCH_BEFORE_S = 120        # a replay's launch may come this long before its record's "started" ...
MATCH_AFTER_S = 1800        # ... or this long after it (CC's OMP_LAPS_BEFORE_S / _AFTER_S)


# ---------------------------------------------------------------- reading

def read_replay(path):
    """(header dict, [(kind, slot, ms, body)]) of one .rpl.gz (or a
    .rpl.part, plain): the layout of rr3_mp_server.py's Replays, read as
    rr3_cc_server.py's ReplayIndex.read does."""
    opener = open if path.endswith(".part") else gzip.open
    with opener(path, "rb") as f:
        raw = f.read(RAW_MAX + 1)
    if len(raw) > RAW_MAX:
        raise ValueError("too large")
    head, _, body = raw.partition(b"\n")
    h = json.loads(head)
    if h.get("format") != 1:
        raise ValueError("not a format 1 replay")
    sizes = {int(k): int(v) for k, v in (h.get("sizes") or {}).items()}
    recs, i = [], 0
    while i + REC.size <= len(body):
        kind, slot, ms = REC.unpack_from(body, i)
        n = sizes.get(kind)
        if n is None or i + REC.size + n > len(body):
            break                           # unknown kind or a cut-off end: stop there
        recs.append((kind, slot, ms, body[i + REC.size:i + REC.size + n]))
        i += REC.size + n
    return h, recs


def launch_ms(h, recs):
    """The clock of the launch (61), else MP's start (Unix ms)."""
    launch = next((struct.unpack_from("<Q", b, 1)[0] for k, _s, _ms, b in recs
                   if k == K_LAUNCH and len(b) >= 9), None)
    return launch or int(h.get("start") or 0)


def race_tracks(h, recs):
    """{slot: [(t ms after the launch, x m, y m, vx m/s, vy m/s, heading
    deg, flags, spline node)]} sorted by the phone's clock, one sample per clock value;
    and the clock of the launch (61, else MP's start)."""
    t0 = launch_ms(h, recs)
    tracks = {}
    for kind, slot, _ms, b in recs:
        if kind == K_POS and len(b) == POS.size:
            x, y, node, vx, vy, hd, _a, _b, _c, fl, clk = POS.unpack(b)
            tracks.setdefault(slot, {})[clk - t0] = (clk - t0, x / 256, y / 256, vx / 256, vy / 256, hd, fl, node)
    return {s: [d[t] for t in sorted(d)] for s, d in tracks.items()}, t0


def wrap(a):
    """An angle in radians to -pi..pi."""
    return (a + math.pi) % (2 * math.pi) - math.pi


def heading_convention(samples):
    """(sign, offset rad) so that direction = offset + sign x heading,
    learnt from the samples where the car moves (the heading is in whole
    degrees, unwrapped, sign and zero not traced); None when heading and
    the direction of travel don't agree well enough."""
    best = None
    for sign in (1, -1):
        c = s = n = 0
        for _t, _x, _y, vx, vy, hd, _f, _n in samples:
            if math.hypot(vx, vy) >= HEADING_MIN_SPEED:
                a = math.atan2(vy, vx) - sign * math.radians(hd)
                c, s, n = c + math.cos(a), s + math.sin(a), n + 1
        if n >= HEADING_MIN_N:
            r = math.hypot(c, s) / n
            if best is None or r > best[0]:
                best = (r, sign, math.atan2(s, c))
    return (best[1], best[2]) if best and best[0] >= HEADING_MIN_R else None


def with_angles(samples):
    """Samples as (t, x, y, vx, vy, angle rad, flags, node): the heading through
    the car's convention, else the direction of travel (else the last)."""
    conv = heading_convention(samples)
    out, last = [], 0.0
    for t, x, y, vx, vy, hd, fl, node in samples:
        if conv:
            a = conv[1] + conv[0] * math.radians(hd)
        elif math.hypot(vx, vy) >= 1.0:
            a = math.atan2(vy, vx)
        else:
            a = last
        last = a
        out.append((t, x, y, vx, vy, a, fl, node))
    return out


def road_directions(cars):
    """{spline node: direction of the road, rad}: the median direction of
    travel of every sample of every car within ROAD_NODES nodes of it (at
    ROAD_MIN_SPEED or more; at least ROAD_MIN_N). A median, so one car
    swerving doesn't move it. The reference for "who moved sideways"."""
    by = {}
    for samples in cars.values():
        for s in samples:
            if math.hypot(s[3], s[4]) >= ROAD_MIN_SPEED:
                by.setdefault(s[7], []).append(math.atan2(s[4], s[3]))
    out = {}
    for n in by:
        dirs = [a for m in range(n - ROAD_NODES, n + ROAD_NODES + 1) for a in by.get(m, ())]
        if len(dirs) < ROAD_MIN_N:
            continue
        c = math.atan2(sum(math.sin(a) for a in dirs), sum(math.cos(a) for a in dirs))
        dev = sorted(wrap(a - c) for a in dirs)
        out[n] = wrap(c + dev[len(dev) // 2])
    return out


# ---------------------------------------------------------------- the common clock

def state(x, y, vx, vy, a, fl, node):
    return (x, y, vx, vy, a, fl, math.cos(a), math.sin(a), node)


def resample(samples, cfg):
    """{step k: state} of one car on the grid t = k x step (t >= 0)."""
    out, n = {}, len(samples)
    if not n:
        return out
    step, gap, ext = cfg.step, cfg.max_gap, cfg.extrapolate
    k0 = max(0, math.ceil(samples[0][0] / step))
    k1 = math.floor((samples[-1][0] + ext) / step)
    i = 0
    for k in range(k0, k1 + 1):
        t = k * step
        while i + 1 < n and samples[i + 1][0] <= t:
            i += 1
        a = samples[i]
        if t < a[0]:
            continue
        if i + 1 < n:
            b = samples[i + 1]
            dt = b[0] - a[0]
            if dt <= gap and math.hypot(b[1] - a[1], b[2] - a[2]) <= TELEPORT * dt / 1000:
                f = (t - a[0]) / dt
                out[k] = state(a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f,
                               a[3] + (b[3] - a[3]) * f, a[4] + (b[4] - a[4]) * f,
                               a[5] + wrap(b[5] - a[5]) * f, a[6], a[7])
                continue
            if t - a[0] <= ext:             # a hole: on from the sample before ...
                out[k] = extrapolate(a, t - a[0])
            elif b[0] - t <= ext:           # ... or back from the one after
                out[k] = extrapolate(b, t - b[0])
            continue
        if t - a[0] <= ext:                 # after the last sample
            out[k] = extrapolate(a, t - a[0])
    return out


def extrapolate(s, dt_ms):
    d = dt_ms / 1000
    return state(s[1] + s[3] * d, s[2] + s[4] * d, s[3], s[4], s[5], s[6], s[7])


def overlap(p, q, hl, hw):
    """Two oriented boxes (half length hl along each car's heading, half
    width hw across) overlap: separating axis test."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    if dx * dx + dy * dy > 4 * (hl * hl + hw * hw):
        return False
    for c, s in ((p[6], p[7]), (q[6], q[7])):
        for ax, ay in ((c, s), (-s, c)):
            ra = hl * abs(p[6] * ax + p[7] * ay) + hw * abs(-p[7] * ax + p[6] * ay)
            rb = hl * abs(q[6] * ax + q[7] * ay) + hw * abs(-q[7] * ax + q[6] * ay)
            if abs(dx * ax + dy * ay) > ra + rb:
                return False
    return True


# ---------------------------------------------------------------- hits (v1.2) and their kind

def box_gap(p, q, hl, hw):
    """How far two boxes (states p, q; half length hl along each car's
    angle, half width hw across) would each have to grow on every side to
    touch, in m; negative when they overlap. Side by side or nose to tail
    that is half the distance between them. Exact for this definition:
    on each separating axis the gap shrinks linearly as both boxes grow,
    and the boxes touch when the last axis closes. So box_gap <= m is
    the same as overlap(p, q, hl + m, hw + m)."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    best = None
    for c, s in ((p[6], p[7]), (q[6], q[7])):
        for ax, ay in ((c, s), (-s, c)):
            pa, pb = abs(p[6] * ax + p[7] * ay), abs(-p[7] * ax + p[6] * ay)
            qa, qb = abs(q[6] * ax + q[7] * ay), abs(-q[7] * ax + q[6] * ay)
            g = (abs(dx * ax + dy * ay) - hl * (pa + qa) - hw * (pb + qb)) / (pa + pb + qa + qb)
            if best is None or g > best:
                best = g
    return best


def reactions(samples, cfg):
    """[(t ms, "push" | "knock" | "jolt", value)] of one car (samples from
    with_angles): from each two samples in a row REACT_DT_MIN..REACT_DT_MAX
    ms apart, the first at REACT_FROM_MS or later and above REACT_MIN_SPEED,
    neither a reset (TELEPORT) nor lag (a velocity change over JUMP_DV):
    - push: speed gain >= cfg.push_dv (m/s);
    - knock: speed drop >= cfg.knock_dv (m/s), the brake bit off on both;
    - jolt: with the sample before them also in step, the yaw rate (deg/s)
      changes by >= cfg.jolt between the two intervals, under
      JOLT_RESET_DEG_S (a reset). A steady turn keeps its yaw rate.
    The time is the first sample's: the reaction happened after it."""
    out = []

    def step_ok(a, b):
        dt = b[0] - a[0]
        return (REACT_DT_MIN <= dt <= REACT_DT_MAX
                and math.hypot(b[1] - a[1], b[2] - a[2]) <= TELEPORT * dt / 1000
                and math.hypot(b[3] - a[3], b[4] - a[4]) <= JUMP_DV)
    for i in range(len(samples) - 1):
        a, b = samples[i], samples[i + 1]
        if a[0] < REACT_FROM_MS or math.hypot(a[3], a[4]) < REACT_MIN_SPEED or not step_ok(a, b):
            continue
        g = math.hypot(b[3], b[4]) - math.hypot(a[3], a[4])
        if g >= cfg.push_dv:
            out.append((a[0], "push", g))
        elif -g >= cfg.knock_dv and not (a[6] & BRAKE or b[6] & BRAKE):
            out.append((a[0], "knock", -g))
        if i >= 1 and step_ok(samples[i - 1], a):
            z = samples[i - 1]
            r1 = math.degrees(wrap(a[5] - z[5])) / ((a[0] - z[0]) / 1000)
            r2 = math.degrees(wrap(b[5] - a[5])) / ((b[0] - a[0]) / 1000)
            if cfg.jolt <= abs(r2 - r1) < JOLT_RESET_DEG_S:
                out.append((a[0], "jolt", abs(r2 - r1)))
    return out


def geometry(p, q, vp, vq, cfg, road=None):
    """("rear-end" | "side" | "contact", 0 = p, 1 = q or None): the
    geometry at the hit (p, q) and the velocities just before it (vp, vq:
    states); v1.1's blame, kept in v1.2 for the hit's kind only. Side by
    side, sideways speeds are measured across the road's direction at p's
    node (road_directions); without one, no side."""
    if abs(wrap(p[4] - q[4])) > math.radians(cfg.align):
        return "contact", None
    m = math.atan2(p[7] + q[7], p[6] + q[6])
    hx, hy = math.cos(m), math.sin(m)
    dx, dy = q[0] - p[0], q[1] - p[1]
    lon, lat = dx * hx + dy * hy, -dx * hy + dy * hx
    if abs(lon) / cfg.car_length >= abs(lat) / cfg.car_width:
        back, front = (0, 1) if lon > 0 else (1, 0)      # lon > 0: q is ahead of p
        v = (vp, vq)
        close = (v[back][2] * hx + v[back][3] * hy) - (v[front][2] * hx + v[front][3] * hy)
        return ("rear-end", back) if close >= REAR_CLOSE else ("contact", None)
    r = (road or {}).get(p[8])
    if r is None:
        return "contact", None
    hx, hy = math.cos(r), math.sin(r)
    s = 1 if -dx * hy + dy * hx > 0 else -1              # q on p's left (+) or right (-) of the road
    up = s * (-vp[2] * hy + vp[3] * hx)                  # p's sideways speed towards q
    uq = -s * (-vq[2] * hy + vq[3] * hx)                 # q's towards p
    if up >= SIDE_CLOSE and up - uq >= SIDE_CLOSE:
        return "side", 0
    if uq >= SIDE_CLOSE and uq - up >= SIDE_CLOSE:
        return "side", 1
    return "contact", None


def who_did_it(what, struck, other):
    """"other", "struck" or None: who caused a hit whose one reacting car
    (state struck, 100 ms before) shows reaction `what`, the other car
    (state other) near it. Positions along the road can't be used: each
    phone reports its own car and sees the other a little late, so in the
    replay the pushing car often already shows ahead of the car it pushed
    (analysis/omp-collision-count.md 6). Relative speeds in the struck
    car's frame are used instead (Tom, 2026-12-13):
    - push: the other car did it if it was at least REAR_CLOSE faster along
      the struck car's heading (it pushed it from behind);
    - knock: the knocked car did it if it was at least REAR_CLOSE faster
      than the other (it ran into it);
    - jolt: the other car did it if it was moving sideways into the struck
      car at REAR_CLOSE or more (sideways offsets are not moved by the
      delay, which shifts cars along the road)."""
    hx, hy = struck[6], struck[7]
    rel = (other[2] - struck[2]) * hx + (other[3] - struck[3]) * hy
    if what == "push":
        return "other" if rel >= REAR_CLOSE else None
    if what == "knock":
        return "struck" if rel <= -REAR_CLOSE else None
    side = -(other[0] - struck[0]) * hy + (other[1] - struck[1]) * hx     # other on the struck car's left: +
    lat = -(other[2] - struck[2]) * hy + (other[3] - struck[3]) * hx      # its sideways speed, left +
    return "other" if (side > 0 and lat <= -REAR_CLOSE) or (side < 0 and lat >= REAR_CLOSE) else None


def analyse_race(h, recs, cfg):
    """{"id", "players": {slot: member or None}, "driven": slots with
    samples, "approaches": [...], "hits": [...], "unexplained": n} of one
    race."""
    raw, _t0 = race_tracks(h, recs)
    players = {p.get("slot"): (p.get("member") if isinstance(p.get("member"), int) else None)
               for p in h.get("players") or []}
    cars = {s: with_angles(v) for s, v in raw.items() if v}
    grid = {s: resample(v, cfg) for s, v in cars.items()}
    road = road_directions(cars)
    hl, hw = cfg.car_length / 2, cfg.car_width / 2
    merge = max(1, cfg.merge // cfg.step)
    back = max(1, round(100 / cfg.step))                 # velocities 100 ms before the hit
    slots = sorted(grid)

    # approaches: true-size boxes (+ --margin) overlapping, merged per pair
    approaches = []
    for i, a in enumerate(slots):
        for b in slots[i + 1:]:
            ga, gb = grid[a], grid[b]
            if not ga or not gb:
                continue
            lo, hi = max(min(ga), min(gb)), min(max(ga), max(gb))
            runs, last = [], None
            for k in range(lo, hi + 1):
                p, q = ga.get(k), gb.get(k)
                if p is None or q is None or not overlap(p, q, hl + cfg.margin, hw + cfg.margin):
                    continue
                if last is None or k - last > merge:
                    runs.append([k, k])
                runs[-1][1] = last = k
            for k0, k1 in runs:
                approaches.append({"race": h.get("id"), "t_ms": k0 * cfg.step, "slots": [a, b],
                                   "members": [players.get(a), players.get(b)], "ms": (k1 - k0) * cfg.step + cfg.step})

    # reactions, each with its near car (the smallest gap in the window), else unexplained
    found, lone = [], {}
    for s in slots:
        for t, what, val in reactions(cars[s], cfg):
            limit = cfg.near if what == "push" else cfg.touch
            k_lo, k_hi = math.ceil((t - NEAR_BEFORE_MS) / cfg.step), math.floor((t + NEAR_AFTER_MS) / cfg.step)
            best = None
            for o in slots:
                if o == s:
                    continue
                for k in range(k_lo, k_hi + 1):
                    p, q = grid[s].get(k), grid[o].get(k)
                    if p is not None and q is not None:
                        g = box_gap(p, q, hl, hw)
                        if best is None or g < best[0]:
                            best = (g, o)
            if best is not None and best[0] <= limit:
                found.append((t, s, best[1], what, val, best[0]))
            else:
                lone.setdefault(s, []).append(t)
    unexplained = 0
    for ts in lone.values():                             # one per car and burst (merge ms)
        last = None
        for t in sorted(ts):
            if last is None or t - last > cfg.merge:
                unexplained += 1
            last = t

    # one hit per pair and burst of reactions (either car's) within --merge ms
    groups, open_ = [], {}
    for t, s, o, what, val, gap in sorted(found):
        pair = (min(s, o), max(s, o))
        g = open_.get(pair)
        if g is None or t - g["last"] > cfg.merge:
            g = open_[pair] = {"pair": pair, "t": t, "last": t, "r": []}
            groups.append(g)
        g["last"] = t
        g["r"].append((t, s, what, val, gap))
    hits = []
    for g in groups:
        a, b = g["pair"]
        t = g["t"]
        struck = sorted({x[1] for x in g["r"]})
        sizes = [x[3] for x in g["r"] if x[2] != "jolt"]
        size = max(sizes) if sizes else 0.0
        heavy = size >= cfg.heavy_dv or any(x[2] == "jolt" and x[3] >= HEAVY_JOLT_DEG_S for x in g["r"])
        k = round(t / cfg.step)
        by, taken = None, None
        if len(struck) == 1:
            s = struck[0]
            o = b if s == a else a
            taken = s
            types = {x[2] for x in g["r"]}
            what = "push" if "push" in types else "knock" if "knock" in types else "jolt"
            ps, po = grid[s].get(k - back, grid[s].get(k)), grid[o].get(k - back, grid[o].get(k))
            did = who_did_it(what, ps, po) if ps is not None and po is not None else None
            if did == "other":
                by = o
            elif did == "struck":
                by, taken = s, o            # it ran into the other car: the other was hit
        p, q = grid[a].get(k), grid[b].get(k)
        kind = "contact"
        if p is not None and q is not None:
            kind = geometry(p, q, grid[a].get(k - back, p), grid[b].get(k - back, q), cfg, road)[0]
        ma, mb = players.get(a), players.get(b)
        hits.append({"race": h.get("id"), "t_ms": t, "slots": [a, b], "members": [ma, mb], "kind": kind,
                     "struck": struck, "given": None if by is None else players.get(by),
                     "taken": None if taken is None else players.get(taken), "by": by, "hit": taken, "size_ms": round(size, 1), "heavy": heavy,
                     "jolt": not sizes,
                     "reaction": [{"slot": s, "type": what, "t_ms": tr,
                                   "value": round(val, 1) if what != "jolt" else round(val),
                                   "gap_m": round(gap, 2)} for tr, s, what, val, gap in g["r"]]})
    return {"id": h.get("id"), "players": players, "driven": sorted(cars), "approaches": approaches,
            "hits": hits, "unexplained": unexplained}


# ---------------------------------------------------------------- CC's race records

class Results:
    """CC's settled OMP races (--results, rr3-omp-results.jsonl: one JSON
    record per line, appended, never rewritten), read once and indexed by
    the sorted member ids of their players (guests, member 0, left out)."""

    def __init__(self, path):
        self.path, self.found, self.records, self.bad = path, False, 0, 0
        self.by_members = {}
        try:
            f = open(path, "rb")
        except OSError:
            return
        self.found = True
        with f:
            for line in f:
                try:
                    rec = json.loads(line)
                    started = rec["started"]
                    members = tuple(sorted(p["member"] for p in rec["players"]
                                           if isinstance(p.get("member"), int) and p["member"]))
                    if not isinstance(started, (int, float)):
                        raise ValueError
                except (ValueError, KeyError, TypeError, AttributeError):
                    self.bad += 1 if line.strip() else 0
                    continue
                if not members:
                    continue                # guests only: no replay can match it
                self.records += 1
                self.by_members.setdefault(members, []).append(
                    (started, rec.get("contact") is True, str(rec.get("id"))))

    def match(self, h, recs):
        """(record id or None, "contact" | "ghost" | "unknown") of one
        replay: the record with the same member ids, the replay's launch
        from MATCH_BEFORE_S before its "started" to MATCH_AFTER_S after
        it, the closest if several (as CC's ReplayIndex.record_for)."""
        members = tuple(sorted(p.get("member") for p in h.get("players") or []
                               if isinstance(p.get("member"), int) and p.get("member")))
        t = launch_ms(h, recs) / 1000
        best = None
        for started, contact, rid in self.by_members.get(members, ()) if members else ():
            d = t - started
            if -MATCH_BEFORE_S <= d <= MATCH_AFTER_S and (best is None or abs(d) < best[0]):
                best = (abs(d), rid, contact)
        if best is None:
            return None, "unknown"
        return best[1], "contact" if best[2] else "ghost"


# ---------------------------------------------------------------- the report

def find_files(folder, day_from=None, day_to=None):
    """Every closed race file (.rpl.gz) in folder's day folders within
    day_from..day_to (YYYY-MM-DD, inclusive), oldest first."""
    try:
        days = sorted(d for d in os.listdir(folder) if DAY_RE.fullmatch(d)
                      and os.path.isdir(os.path.join(folder, d)))
    except OSError:
        return []
    out = []
    for d in days:
        if (day_from and d < day_from) or (day_to and d > day_to):
            continue
        out.extend(os.path.join(folder, d, n) for n in sorted(os.listdir(os.path.join(folder, d)))
                   if n.endswith(".rpl.gz"))
    return out


def clock(ms):
    return f"{ms // 60000}:{ms % 60000 / 1000:04.1f}"


def spread(values):
    """{"members", "median", "p90", "max"} of a list of numbers (None when empty)."""
    v = sorted(values)
    if not v:
        return {"members": 0, "median": None, "p90": None, "max": None}
    return {"members": len(v), "median": round(statistics.median(v), 3),
            "p90": round(v[min(len(v) - 1, int(0.9 * len(v)))], 3), "max": round(v[-1], 3)}


def report(paths, cfg, results=None):
    """The report as a dict (the --json output). results: a Results, or
    None; with cfg.contact every race read counts as a contact race."""
    members, hits, bad, guests, unexplained = {}, [], 0, 0, 0
    modes = {"contact": 0, "ghost": 0, "unknown": 0}
    unknown = []
    ghost = {"races": 0, "hits": [], "unexplained": 0} if cfg.ghost_check else None
    keep = ("race", "t_ms", "kind", "slots", "members", "struck", "given", "taken", "by", "hit", "size_ms",
            "heavy", "jolt", "reaction")

    def row(m):
        return members.setdefault(m, {"member": m, "races": 0, "approaches": 0, "hits_given": 0,
                                      "hits_taken": 0, "unblamed": 0, "hits_heavy": 0, "hits_light": 0,
                                      "hits": []})
    for path in paths:
        try:
            h, recs = read_replay(path)
            if cfg.contact:
                rec, mode = None, "contact"
            elif results is not None:
                rec, mode = results.match(h, recs)
            else:
                rec, mode = None, "unknown"
            r = analyse_race(h, recs, cfg) if mode == "contact" or (mode == "ghost" and ghost) else None
        except (OSError, ValueError, EOFError, KeyError, TypeError, AttributeError, struct.error, zlib.error):
            bad += 1
            continue
        modes[mode] += 1
        if mode == "unknown":
            unknown.append(str(h.get("id")))
        if r is not None and mode == "ghost":   # --ghost-check: the hit test on a ghost race, not counted
            ghost["races"] += 1
            ghost["unexplained"] += r["unexplained"]
            for x in r["hits"]:
                x = {k: x[k] for k in keep}
                x["record"], x["time"] = rec, clock(x["t_ms"])
                ghost["hits"].append(x)
            continue
        if r is None:
            continue                        # ghost or unknown: totalled only
        unexplained += r["unexplained"]
        for s in r["driven"]:
            m = r["players"].get(s)
            if m is None:
                guests += 1
            else:
                row(m)["races"] += 1
        for ap in r["approaches"]:
            for m in ap["members"]:
                if m is not None:
                    row(m)["approaches"] += 1
        for x in r["hits"]:
            x = {k: x[k] for k in keep}
            x["record"] = rec
            x["time"] = clock(x["t_ms"])
            hits.append(x)
            for j, m in enumerate(x["members"]):
                if m is None:
                    continue
                slot = x["slots"][j]
                if len(x["struck"]) == 2:
                    role = "taken"                  # both reacted: both struck
                elif slot == x["by"]:
                    role = "given"
                elif slot == x["hit"]:
                    role = "taken"
                else:
                    role = "unblamed"
                rm = row(m)
                rm["hits_" + role if role != "unblamed" else "unblamed"] += 1
                rm["hits_heavy" if x["heavy"] else "hits_light"] += 1
                rm["hits"].append({"race": x["race"], "record": rec, "t_ms": x["t_ms"], "time": x["time"],
                                   "kind": x["kind"], "role": role, "heavy": x["heavy"],
                                   "other": x["members"][1 - j]})
    rows = []
    for m in sorted(members):
        r = members[m]
        r["given_per_race"] = round(r["hits_given"] / r["races"], 3) if r["races"] else None
        r["flag"] = bool(r["races"] >= cfg.flag_min_races and r["hits_given"] > 0
                         and r["hits_given"] / r["races"] >= cfg.flag_rate)
        rows.append(r)
    if cfg.contact:
        source = "forced"
        note = "--contact: every race read is counted as a contact race, whatever CC's records say"
    elif results is None or not results.found:
        source = "none"
        note = "no results file: no race could be matched, so every race is unknown and nothing is counted"
    else:
        source = "results"
        note = ("contact races only (CC's record has \"contact\": true); ghost and unknown races are left out. "
                "A flag is a lead, to be checked in the replay")
    return {
        "tool": "rr3_omp_contact_report", "version": VERSION,
        "source": source, "note": note,
        "results": None if results is None else {"file": os.path.basename(results.path), "found": results.found,
                                                  "records": results.records, "unreadable_lines": results.bad},
        "settings": {"step_ms": cfg.step, "max_gap_ms": cfg.max_gap, "extrapolate_ms": cfg.extrapolate,
                     "car_length_m": cfg.car_length, "car_width_m": cfg.car_width,
                     "margin_m": cfg.margin, "merge_ms": cfg.merge,
                     "push_dv_ms": cfg.push_dv, "knock_dv_ms": cfg.knock_dv, "jolt_deg_s": cfg.jolt,
                     "near_m": cfg.near, "touch_m": cfg.touch, "heavy_dv_ms": cfg.heavy_dv,
                     "heavy_jolt_deg_s": HEAVY_JOLT_DEG_S, "ghost_check": bool(cfg.ghost_check),
                     "align_deg": cfg.align, "flag_rate": cfg.flag_rate, "flag_min_races": cfg.flag_min_races,
                     "match_before_s": MATCH_BEFORE_S, "match_after_s": MATCH_AFTER_S},
        "races": sum(modes.values()), "race_modes": modes, "unknown_races": unknown,
        "unreadable": bad, "guest_slots": guests, "unexplained": unexplained, "ghost_check": ghost,
        "given_per_race": spread([r["given_per_race"] for r in rows if r["races"] >= cfg.flag_min_races]),
        "members": rows, "flagged": [r["member"] for r in rows if r["flag"]], "hits": hits,
    }


def text(rep):
    who = (lambda m: "guest" if m is None else f"member {m}")
    md = rep["race_modes"]
    out = [f"omp contact report v{rep['version']}: {rep['races']} race(s) read: {md['contact']} contact, "
           f"{md['ghost']} ghost and {md['unknown']} unknown (left out); {rep['unreadable']} unreadable",
           f"{len(rep['members'])} member(s) in contact races, {rep['guest_slots']} guest slot(s) left out",
           "note: " + rep["note"]]
    res = rep["results"]
    if rep["source"] != "forced" and res is not None:
        out.append(f"results: {res['file']}: "
                   + (f"{res['records']} record(s), {res['unreadable_lines']} unreadable line(s)"
                      if res["found"] else "NOT FOUND (--results)"))
    st = rep["settings"]
    out.append(f"settings: car {st['car_length_m']:g} x {st['car_width_m']:g} m (approaches + {st['margin_m']:g} m), "
               f"step {st['step_ms']} ms; hit = push {st['push_dv_ms']:g} m/s within {st['near_m']:g} m, "
               f"knock {st['knock_dv_ms']:g} m/s or jolt {st['jolt_deg_s']:g} deg/s within {st['touch_m']:g} m; "
               f"heavy from {st['heavy_dv_ms']:g} m/s or {st['heavy_jolt_deg_s']:g} deg/s; "
               f"flag at {st['flag_rate']:g} given/race over {st['flag_min_races']}+ races")
    out.append(f"unexplained reactions in contact races (no car near: walls, kerbs, lag): {rep['unexplained']}")
    gc = rep["ghost_check"]
    if gc is not None:
        out.append(f"ghost check: {gc['races']} ghost race(s), {len(gc['hits'])} hit(s) (should be about 0), "
                   f"{gc['unexplained']} unexplained")
        for x in gc["hits"]:
            out.append(f"  ghost {x['race']} {x['time']} slots {x['slots'][0]}/{x['slots'][1]} "
                       + ", ".join(f"{y['type']} {y['value']:g}" for y in x["reaction"]))
    sp = rep["given_per_race"]
    out.append(f"given/race of the {sp['members']} member(s) with {st['flag_min_races']}+ contact races: "
               + ("-" if sp["median"] is None else f"median {sp['median']:g}, p90 {sp['p90']:g}, max {sp['max']:g}"))
    head = ("member", "races", "approaches", "given", "taken", "unblamed", "heavy", "light", "given/race", "flag")
    table = [head] + [(str(r["member"]), str(r["races"]), str(r["approaches"]), str(r["hits_given"]),
                       str(r["hits_taken"]), str(r["unblamed"]), str(r["hits_heavy"]), str(r["hits_light"]),
                       "-" if r["given_per_race"] is None else f"{r['given_per_race']:.2f}",
                       "FLAG" if r["flag"] else "")
                      for r in sorted(rep["members"], key=lambda r: (-(r["given_per_race"] or 0), r["member"]))]
    widths = [max(len(t[i]) for t in table) for i in range(len(head))]
    out += ["  ".join(c.rjust(w) if i else c.ljust(w) for i, (c, w) in enumerate(zip(t, widths))).rstrip()
            for t in table]
    out.append("flagged: " + (", ".join(str(m) for m in rep["flagged"]) or "none"))
    out.append(f"hits in contact races ({len(rep['hits'])}; race id, time after the launch):")
    for x in rep["hits"]:
        a, b = x["members"]
        if len(x["struck"]) == 2:
            what = f"{x['kind']}, {who(a)} and {who(b)} both struck"
        elif x["by"] is None:
            what = f"{x['kind']}, {who(x['taken'])} hit, no blame"
        else:
            what = f"{x['kind']}: {who(x['given'])} -> {who(x['taken'])}"
        react = ", ".join(f"slot {y['slot']} {y['type']} {y['value']:g}{' deg/s' if y['type'] == 'jolt' else ' m/s'}"
                          for y in x["reaction"])
        out.append(f"  {x['race']} {x['time']} {what}, {'heavy' if x['heavy'] else 'light'} ({react}; "
                   f"slots {x['slots'][0]}/{x['slots'][1]})")
    return "\n".join(out) + "\n"


def day(s):
    if not DAY_RE.fullmatch(s):
        raise argparse.ArgumentTypeError("a day is YYYY-MM-DD")
    datetime.date.fromisoformat(s)
    return s


def positive(kind):
    def f(s):
        v = kind(s)
        if v <= 0:
            raise argparse.ArgumentTypeError("must be above 0")
        return v
    return f


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))     # as rr3_mp_server.py: data/replays next to it
    ap = argparse.ArgumentParser(description="Likely griefers in OMP from MP's race replays (read-only, #1309).")
    ap.add_argument("files", nargs="*", help="race files (.rpl.gz); none = the --replays folder by day")
    ap.add_argument("--replays", default=os.path.join(here, "data", "replays"), metavar="DIR",
                    help="MP's replay folder (default data/replays next to this script, as MP's)")
    ap.add_argument("--date", type=day, help="one day, YYYY-MM-DD (UTC, the day folder)")
    ap.add_argument("--from", dest="day_from", type=day, help="first day, YYYY-MM-DD")
    ap.add_argument("--to", dest="day_to", type=day, help="last day, YYYY-MM-DD")
    ap.add_argument("--results", default=os.path.join(here, "data", "rr3-omp-results.jsonl"), metavar="FILE",
                    help="CC's settled OMP races, to tell contact races from ghost ones "
                         "(default data/rr3-omp-results.jsonl next to this script, as CC's)")
    ap.add_argument("--contact", action="store_true",
                    help="count every race read as a contact race, whatever --results says")
    ap.add_argument("--json", action="store_true", help="JSON instead of the text table")
    ap.add_argument("--car-length", type=positive(float), default=CAR_LENGTH, help=f"m (default {CAR_LENGTH})")
    ap.add_argument("--car-width", type=positive(float), default=CAR_WIDTH, help=f"m (default {CAR_WIDTH})")
    ap.add_argument("--margin", type=float, default=MARGIN,
                    help=f"m added on every side of each car's box for an approach (default {MARGIN})")
    ap.add_argument("--step", type=positive(int), default=STEP_MS, help=f"ms (default {STEP_MS})")
    ap.add_argument("--max-gap", type=positive(int), default=MAX_GAP_MS,
                    help=f"ms between two samples still interpolated (default {MAX_GAP_MS})")
    ap.add_argument("--extrapolate", type=int, default=EXTRAPOLATE_MS,
                    help=f"ms a car moves on its velocity across a hole, from each side (default {EXTRAPOLATE_MS})")
    ap.add_argument("--merge", type=positive(int), default=MERGE_MS,
                    help=f"ms: overlaps, or reactions, of one pair closer than this are one approach, "
                         f"or one hit (default {MERGE_MS})")
    ap.add_argument("--push-dv", type=positive(float), default=PUSH_DV,
                    help=f"m/s of speed gained between two samples: a push (default {PUSH_DV})")
    ap.add_argument("--knock-dv", type=positive(float), default=KNOCK_DV,
                    help=f"m/s of speed lost between two samples, brake off: a knock (default {KNOCK_DV})")
    ap.add_argument("--jolt", type=positive(float), default=JOLT_DEG_S,
                    help=f"deg/s change of yaw rate between two sample intervals: a jolt (default {JOLT_DEG_S:g})")
    ap.add_argument("--near", type=float, default=NEAR_M,
                    help=f"m: gap to the other car for a push to be a hit (default {NEAR_M})")
    ap.add_argument("--touch", type=float, default=TOUCH_M,
                    help=f"m: gap to the other car for a knock or a jolt to be a hit (default {TOUCH_M})")
    ap.add_argument("--heavy-dv", type=positive(float), default=HEAVY_DV,
                    help=f"m/s: a hit's size from this is heavy (default {HEAVY_DV}, 15 km/h)")
    ap.add_argument("--ghost-check", action="store_true",
                    help="also run the hit test on ghost races and print their hits (should be about 0)")
    ap.add_argument("--align", type=positive(float), default=ALIGN_DEG,
                    help=f"degrees: headings further apart are kind 'contact' (default {ALIGN_DEG:g})")
    ap.add_argument("--flag-rate", type=positive(float), default=FLAG_RATE,
                    help=f"hits given per race to be flagged (default {FLAG_RATE})")
    ap.add_argument("--flag-min-races", type=positive(int), default=FLAG_MIN_RACES,
                    help=f"races a member needs before a flag (default {FLAG_MIN_RACES})")
    ap.add_argument("--version", action="version", version=f"rr3_omp_contact_report.py {VERSION}")
    a = ap.parse_args(argv)
    if a.date and (a.day_from or a.day_to):
        ap.error("--date or --from/--to, not both")
    if a.extrapolate < 0:
        ap.error("--extrapolate must be 0 or more")
    if a.margin < 0:
        ap.error("--margin must be 0 or more")
    if a.files and (a.date or a.day_from or a.day_to):
        ap.error("files or a day, not both")
    paths = a.files or find_files(a.replays, a.date or a.day_from, a.date or a.day_to)
    rep = report(paths, a, None if a.contact else Results(a.results))
    sys.stdout.write(json.dumps(rep, indent=1) + "\n" if a.json else text(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
