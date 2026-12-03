#!/usr/bin/env python3
"""Recount of the OMP races lost to issue #1198 (offline, one-time).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

From 2026-11-18 (CC v6.33) until CC v6.72 / MP v0.45, a league B or C
player's matchmaking event ended in 2 or 3 (e.g. 8003). MP v0.32-v0.44
detached those rooms and wrote them to --selector-rooms as "isolated", and
CC answered their StartMatch as "detached room (MP, not an OMP event)" and
stored none of the FinishedMatch reports ("Race Selector room: not stored
(#689)"). This tool rebuilds those races from cc.log (and its gzipped
archives) through rr3_cc_server.OmpStore, the same code CC settles with.

- Only rooms whose StartMatch says "detached room" are recounted. A "Race
  Selector P2P room (MP)" (a real selector race) stays unstored (#689).
- With --mp-log (the default check), a room is recounted only when MP's
  log has a detached lock of exactly its members with an OMP league event
  (0 <= e < 10000, e % 100 in 0..3; rr3_mp_server.omp_event v0.45). The
  other detached rooms (selector-p2p@v2 leftovers such as x05) are
  skipped. --no-mp-check turns this off.
- The logs give the start time ("time N" of the StartMatch line), track,
  laps, players and each phone's rows (status code, ms). They don't give
  cars, the week, lap times or the phones' car figures: the records have
  car null and week null. Ratings are left alone: no record is rated
  (Tom decides; #1198). Each record carries "recount": 1198.
- Counted by substring (#1149: the box's cc.log glues lines sometimes).
- Never writes --omp-results. A dry run (the default) prints what it
  would add; --write OUT writes the new records as JSON lines to OUT (a
  new file), to be appended to --omp-results with CC stopped.

Usage:
  rr3_omp_recount.py [--results data/rr3-omp-results.jsonl]
                     [--leagues data/rr3-omp-leagues.json]
                     [--mp-log MPLOG [--mp-log MPLOG ...] | --no-mp-check]
                     [--since UNIX] [--write OUT] [--members]
                     LOG [LOG ...]
LOGs (and --mp-log files, one per flag) may be gzipped; give them oldest
first.
"""
import argparse
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_cc_server as cc  # noqa: E402

VERSION = "1.0"
RECOUNT_TAG = 1198
REPORT_PAD_S = 20               # a report's time: start + its slowest finished time + this

START_RE = re.compile(r"(?:member (\d+): request 10626 \()?OMP StartMatch: match (\d+), \d+ players ([\d, ]+), "
                      r"track (\d+), laps (\d+); detached room \(MP, not an OMP event\); time (\d+),")
FINISH_RE = re.compile(r"(?:member (\d+): request 10532 \()?OMP FinishedMatch: match (\d+), track \d+, laps \d+ "
                       r"\(Race Selector room, its StartMatch\); from slot \d+(?: = (\d+))?; (.*?); "
                       r"Race Selector room: not stored")
ROW_RE = re.compile(r"(\d+): \d+ \(status (\d+), (-|DNF|\d+) ms, flag (\d+)")
MP_LOCK_RE = re.compile(r"OMP selector room \(event (-?\d+)[,:][^)]*\) locked with \d+ player\(s\), members "
                        r"((?:\d+|None)(?:, (?:\d+|None))*)")


def open_text(path):
    return gzip.open(path, "rt", errors="replace") if path.endswith(".gz") else open(path, errors="replace")


def mp_rooms(paths):
    """{frozenset(members): set(events)} of MP's detached/selector locks."""
    out = {}
    for path in paths:
        with open_text(path) as f:
            for line in f:
                if "OMP selector room" not in line:
                    continue
                for m in MP_LOCK_RE.finditer(line):
                    ms = frozenset(int(x) for x in re.findall(r"\d+", m.group(2)))
                    out.setdefault(ms, set()).add(int(m.group(1)))
    return out


def members_of(ids):
    return frozenset(v for v in ids if 0 < v < cc.GUEST_VALUE)


def recount(logs, store, mp=None, since=0, log=None):
    """Replay logs into store (an OmpStore whose results_path is None).
    mp: mp_rooms() or None (no check). Returns counts and the new records."""
    seen, skipped, starts = set(), {"mp": 0, "since": 0}, {}
    n_reports = n_lines = 0
    n0 = len(store.records)
    for path in logs:
        with open_text(path) as f:
            for line in f:
                if "OMP StartMatch" not in line and "OMP FinishedMatch" not in line:
                    continue
                for m in START_RE.finditer(line):
                    n_lines += 1
                    match, t = int(m.group(2)), int(m.group(6))
                    ids = sorted(int(x) for x in m.group(3).split(", "))
                    if match in starts or match in seen:
                        continue        # the room's other phones
                    seen.add(match)
                    if t < since:
                        skipped["since"] += 1
                        continue
                    if mp is not None and not any(cc.omp_league_event(e) for e in mp.get(members_of(ids), ())):
                        skipped["mp"] += 1
                        continue
                    starts[match] = (t, ids)
                    store.started(0, [(v, None) for v in ids], match, int(m.group(4)), int(m.group(5)), t)
                for m in FINISH_RE.finditer(line):
                    match = int(m.group(2))
                    if match not in starts:
                        continue
                    t, ids = starts[match]
                    rows = []
                    for r in ROW_RE.finditer(m.group(4)):
                        ms = {"-": cc.OMP_NO_TIME, "DNF": cc.OMP_DNF_TIME}.get(r.group(3))
                        rows.append((int(r.group(1)), int(r.group(2)),
                                     int(r.group(3)) if ms is None else ms, int(r.group(4))))
                    if sorted(q[0] for q in rows) != ids or m.group(3) is None:
                        continue
                    done = [q[2] for q in rows if q[2] not in (cc.OMP_NO_TIME, cc.OMP_DNF_TIME)]
                    now = t + (max(done) // 1000 if done else 0) + REPORT_PAD_S
                    member = int(m.group(1)) if m.group(1) else None
                    store.report(0, rows, match, store_track(store, ids, match), store_laps(store, ids, match),
                                 now, int(m.group(3)), member)
                    n_reports += 1
    for k in list(store.open):             # what never got every report: settled as CC's timer would
        om = store.open[k]
        note = store.settle(k, om["started"] + cc.settle_cap(om.get("laps")), "timeout")
        if log:
            log("recount " + note)
    new = store.records[n0:]
    for rec in new:
        rec["recount"] = RECOUNT_TAG
        rec["week"] = None
    return {"start_lines": n_lines, "rooms": len(seen), "skipped_mp": skipped["mp"],
            "skipped_since": skipped["since"], "rebuilt": len(starts), "reports": n_reports,
            "records": len(new), "dropped": len(starts) - len(new)}, new


def store_track(store, ids, match):
    m = store.open.get(store.key(0, ids))
    return m["track"] if m and m["match"] == match else 0


def store_laps(store, ids, match):
    m = store.open.get(store.key(0, ids))
    return m["laps"] if m and m["match"] == match else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Recount the OMP races lost to #1198 (dry run unless --write).")
    ap.add_argument("logs", nargs="+", help="cc.log files, oldest first (.gz ok)")
    ap.add_argument("--results", help="CC's --omp-results (read only): ids, races_finished before")
    ap.add_argument("--leagues", help="CC's --omp-leagues (read only): the records' league")
    ap.add_argument("--mp-log", action="append", default=[], metavar="FILE",
                    help="an mp.log file (.gz ok) for the room check; once per file, oldest first")
    ap.add_argument("--no-mp-check", action="store_true", help="recount every detached room (no MP check)")
    ap.add_argument("--since", type=int, default=0, help="skip StartMatches before this Unix time")
    ap.add_argument("--write", metavar="OUT", help="write the new records to OUT (JSON lines; a new file)")
    ap.add_argument("--members", action="store_true", help="list every member's races_finished before/after")
    a = ap.parse_args(argv)
    if not a.mp_log and not a.no_mp_check:
        ap.error("give --mp-log (the room check) or --no-mp-check")
    if a.write and os.path.exists(a.write):
        ap.error(f"{a.write} exists; give a new file")
    quiet = lambda *_a, **_k: None
    if a.leagues:
        cc.OMP_LEAGUES[0] = cc.OmpLeagues(a.leagues, quiet)
    cc.OMP_RATINGS[0] = cc.OmpRatings()            # off: nothing rated
    store = cc.OmpStore(None, a.results, log=quiet, ratings=cc.OMP_RATINGS[0])
    store.results_path = None                      # never appended to
    before = {}
    mp = None if a.no_mp_check else mp_rooms(a.mp_log)
    counts, new = recount(a.logs, store, mp, a.since)
    members = sorted({p["member"] for r in new for p in r["players"] if p.get("member")})
    old = cc.OmpStore(None, a.results, log=quiet, ratings=cc.OMP_RATINGS[0]) if a.results else None
    for mem in members:
        before[mem] = old.races_finished(mem) if old else 0
    changed = {mem: (before[mem], store.races_finished(mem)) for mem in members}
    gain = {mem: b - x for mem, (x, b) in changed.items() if b > x}
    print(f"rr3_omp_recount.py v{VERSION} ({'write ' + a.write if a.write else 'dry run'})")
    print(f"detached StartMatch lines {counts['start_lines']}, rooms {counts['rooms']}; "
          f"skipped: not an OMP league event in MP's log {counts['skipped_mp']}, before --since "
          f"{counts['skipped_since']}")
    print(f"rebuilt rooms {counts['rebuilt']}, FinishedMatch reports used {counts['reports']}; "
          f"records {counts['records']} (rooms without a usable report: {counts['dropped']})")
    print(f"members in the records {len(members)}; members whose races_finished goes up {len(gain)} "
          f"(+{sum(gain.values())} races)")
    if a.members:
        for mem, (x, b) in sorted(changed.items()):
            print(f"  member {mem}: {x} -> {b}")
    if new:
        print(f"first record started {new[0]['started']}, last {new[-1]['started']}; ids "
              f"{min(r['id'] for r in new)}..{max(r['id'] for r in new)}")
    if a.write:
        with open(a.write, "x", encoding="utf-8") as f:
            for rec in new:
                f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        print(f"wrote {len(new)} record(s) to {a.write}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
