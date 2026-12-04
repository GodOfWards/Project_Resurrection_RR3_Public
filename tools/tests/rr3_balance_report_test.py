#!/usr/bin/env python3
"""Checks tools/rr3_balance_report.py v1 (issue #1433) with made-up CC
files (no game, no network) and, when game/ is there, the GT3 stats.
- laps: OMP best laps per car and track; "top" = median of the fastest
  members' bests, gap against the cars' median; "paired" = a member's own
  cars against each other;
- left out: lb-banned, lb-testers and blocklisted members, guests,
  disputed races, upgraded Time Trial records (PR), records whose car
  stats differ from the car's usual ones;
- Race Selector records (event 18130) are their own source, track from f3;
- --members keeps only the given members; --since drops older ones;
- no member ids in the output;
- stats (game/ needed, else skipped): GT3 group stock stats match the car
  files (analysis/group-balance.md).

Usage: python3 tools/tests/rr3_balance_report_test.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_balance_report as br  # noqa: E402

T0 = 1_800_000_000
M = 7340000                     # member ids 7340001...; never printed
BANNED, TESTER, BLOCKED = 7349901, 7349902, 7349903
FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def write(d, name, text):
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def omp_race(track, rows, started=T0, **kw):
    return dict(id=1, track=track, laps=3, started=started, players=[
        dict(member=m, car=c, best_lap_ms=ms, status="finished") for m, c, ms in rows], **kw)


def tt(member, car, ms, event=5000, pr=50.0, stats=(0, 170.0, 3.1, 96.0, 1.6), f3=0, t=T0):
    return dict(t=t, member=member, event=event, mode=13, f3=f3, time_ms=ms, car=car, pr=pr, stats=list(stats))


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        br.main(argv)
    return out.getvalue()


def laps_tests():
    d = tempfile.mkdtemp()
    races = []
    # track 21: car 1 ~90.0 s, car 2 ~1 % slower, car 3 ~90.0 s; members 1-5 drive cars 1 and 2
    for i in range(1, 6):
        races.append(omp_race(21, [(M + i, 1, 90000 + i * 10), (M + 10 + i, 3, 90000 + i * 10)]))
        races.append(omp_race(21, [(M + i, 2, 90900 + i * 10)]))
    races.append(omp_race(21, [(BANNED, 3, 60000), (TESTER, 3, 60000), (BLOCKED, 3, 60000), (None, 3, 60000)]))
    races.append(omp_race(21, [(M + 30, 2, 50000)], disputed=["x"]))
    races.append(omp_race(21, [(M + 31, 2, 50000)], started=T0 - 10 * 86400))   # before --since
    write(d, "omp.jsonl", "".join(json.dumps(r) + "\n" for r in races))
    hist = [tt(M + i, 1, 80000 + i) for i in range(1, 4)] + [tt(M + i, 2, 81000 + i) for i in range(1, 4)]
    hist += [tt(M + 40, 2, 70000, pr=55.0),                                  # upgraded
             tt(M + 41, 2, 70000, stats=(0, 190.0, 3.1, 96.0, 1.6)),         # modified stats
             tt(M + 42, 1, 85000, event=18130, f3=21), tt(M + 43, 3, 86000, event=18130, f3=21),
             tt(M + 44, 3, 86000, event=999)]                                # event not in the index
    write(d, "hist.jsonl", "".join(json.dumps(r) + "\n" for r in hist))
    write(d, "banned.txt", f"member {BANNED}\n")
    write(d, "testers.txt", f"member {TESTER}  # test account\n")
    write(d, "block.txt", f"member {BLOCKED}\n")
    write(d, "car-pr.csv", "car_id,name,class,perf,stock_pr,max_pr,file\n"
          + "".join(f"{c},Car {c},Race,Legacy,50.0,60.0,x.bin\n" for c in (1, 2, 3)))
    write(d, "events.csv", "event_id,series_id,series_key,series_name,tier_id,event_no,track,laps,type\n"
          "5000,1,K,S,1,1,Test Track,2,13\n")
    write(d, "tracks.csv", "track_id,layout,time,circuit,course,online,why_not\n21,x,noon,Laguna Seca,,yes,\n")
    write(d, "cars.csv", "car_id,name\n1,Alpha GT\n2,Beta GT\n3,Gamma GT\n")
    base = ["laps", "1,2,3", "--omp-results", os.path.join(d, "omp.jsonl"),
            "--race-history", os.path.join(d, "hist.jsonl"), "--lb-banned", os.path.join(d, "banned.txt"),
            "--lb-testers", os.path.join(d, "testers.txt"), "--blocklist", os.path.join(d, "block.txt"),
            "--car-pr", os.path.join(d, "car-pr.csv"), "--event-index", os.path.join(d, "events.csv"),
            "--track-names", os.path.join(d, "tracks.csv"), "--cars", os.path.join(d, "cars.csv")]
    out = run(base)
    print(out)
    check("omp track 21 Laguna Seca (noon)" in out, "OMP track named from track-names")
    line2 = next((x for x in out.splitlines() if x.startswith("  | 2 Beta GT") and "1:30.9" in x), "")
    check("+1.0" in line2 or "+0.9" in line2, "car 2 top gap about +1 % on track 21")
    check("1:00.000" not in out, "banned, tester, blocked and guest laps left out")
    check("1:20.000" not in out.split("== tt")[0], "disputed race left out of OMP")
    check("tt: not stock (PR) or PR unknown 1" in out, "upgraded TT record counted and left out")
    check("tt: car stats off the car's usual (modified car?) 1" in out, "modified-stats TT record left out")
    check("tt: event not in --event-index 1" in out, "unknown event left out")
    check("== selector" in out and "selector track 21" in out, "Race Selector laps as their own source by f3")
    paired = out.split("== omp")[1].split("--")[0]
    check("2 Beta GT: +0.49 %" in paired or "2 Beta GT: +0.50 %" in paired,
          "paired: car 2 +0.5 % against the same members' median of cars 1 and 2")
    check(not any(str(M + i) in out for i in range(0, 50)) and str(BANNED) not in out, "no member ids printed")
    check("0:50.000" in out, "without --since the older race counts (T0 - 10 days)")
    since = run(base + ["--since", "2027-01-10"])          # T0 is 2027-01-15
    check("0:50.000" not in since and "omp 15" in since, "--since drops the older race only")
    later = run(base + ["--since", "2027-02-01"])
    check("lap(s) used (omp 0, tt 0, selector 0)" in later, "--since after every record drops them all")
    only = run(base + ["--members", f"{M + 1},{BANNED}"])
    check("--members only" in only and "1:00.000" in only and "omp 3" in only,
          "--members keeps only those members (lists ignored)")


def stats_tests():
    from needs_game import need_game
    need_game("develified-libRealRacing3.so.gz", "vehicles/data")
    out = run(["stats", "PRR_GT3_2018_19", "--extra", "483"])
    print(out)
    check("| 2019 McLaren 720S GT3 (377) | 65.40 | 176 (+2.3 %)" in out, "720S top speed 176 mph, +2.3 %")
    check("100.00 (+4.2 %) | 1.70 (+3.0 %)" in out, "Bentley braking 100 ft, grip 1.70 g")
    check("(483) *" in out, "the 2022 M4 GT3 shown for comparison")
    check("stock PR 0.20" in out, "group stock PR spread 0.20 (#1270)")


if __name__ == "__main__":
    laps_tests()
    stats_tests()
    print("FAILED: " + "; ".join(FAILS) if FAILS else "all checks passed")
    sys.exit(1 if FAILS else 0)
