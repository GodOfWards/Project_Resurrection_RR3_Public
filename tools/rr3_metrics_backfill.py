#!/usr/bin/env python3
"""Rebuilds past daily numbers for /prr/api/stats (issue #739) from the
files CC already keeps. Read only on its inputs; writes one file.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Inputs (never changed):
  --omp-results   data/rr3-omp-results.jsonl (settled OMP races, CC v5.47+)
  --race-history  data/rr3-race-history.jsonl (10451 records, CC v5.93+)
Output (--out, default data/metrics/backfill.jsonl; '-' = print only):
  one JSON line per UTC day before --until (default: today, which is
  still running): {"day", "races", "racers", "results", "uploaders",
  "backfill": true}. Counts only, no member ids. The file is replaced as
  a whole (temp file + rename), so running it again is safe.
  - races   = OMP races settled that day; racers = distinct members in them
  - results = race-history lines that day; uploaders = distinct members
    who sent one. The game only uploads a result that beats the phone's
    previous one, so uploaders is a lower bound on the players that day,
    not "daily active players".
Not rebuilt: players online, refusals, new members. cc.log lines carry
only a local HH:MM:SS time and no date (docs/metrics.md).

CC (rr3_cc_server.py v6.05+, --metrics) reads backfill.jsonl at start
and uses a day from it only when daily.jsonl has no line for that day.
Restart CC after running this, or wait for the next start.

Usage: python3 tools/rr3_metrics_backfill.py [--out FILE | --out -]
"""
import argparse
import collections
import datetime
import json
import os
import sys

VERSION = "1"
HERE = os.path.dirname(os.path.abspath(__file__))


def utc_date(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d")


def rows(path, log):
    """The JSON objects of a .jsonl file; blank and unreadable lines skipped (counted in log)."""
    bad = 0
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    d = None
                if isinstance(d, dict):
                    yield d
                else:
                    bad += 1
    except FileNotFoundError:
        log.append(f"{path}: missing, skipped")
        return
    log.append(f"{path}: {bad} unreadable line(s) skipped")


def backfill(omp_results, race_history, until, log):
    """{day: line} for the days before until ("YYYY-MM-DD")."""
    days = collections.defaultdict(lambda: {"races": 0, "racers": set(), "results": 0, "uploaders": set()})
    for r in rows(omp_results, log):
        t = r.get("settled") or r.get("started")
        if not isinstance(t, (int, float)):
            continue
        d = days[utc_date(t)]
        d["races"] += 1
        d["racers"] |= {p.get("member") for p in r.get("players") or [] if isinstance(p, dict) and p.get("member")}
    for r in rows(race_history, log):
        if not isinstance(r.get("t"), (int, float)):
            continue
        d = days[utc_date(r["t"])]
        d["results"] += 1
        if r.get("member"):
            d["uploaders"].add(r["member"])
    out = {}
    for day in sorted(days):
        if day >= until:
            continue
        d = days[day]
        out[day] = {"day": day, "races": d["races"], "racers": len(d["racers"]), "results": d["results"],
                    "uploaders": len(d["uploaders"]), "backfill": True}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--omp-results", default=os.path.join(HERE, "data", "rr3-omp-results.jsonl"))
    ap.add_argument("--race-history", default=os.path.join(HERE, "data", "rr3-race-history.jsonl"))
    ap.add_argument("--out", default=os.path.join(HERE, "data", "metrics", "backfill.jsonl"),
                    help="output file (default data/metrics/backfill.jsonl next to this script; '-' = print only)")
    ap.add_argument("--until", default=None, metavar="YYYY-MM-DD",
                    help="first day left out (default: today UTC)")
    ap.add_argument("--version", action="version", version=f"rr3_metrics_backfill v{VERSION}")
    a = ap.parse_args(argv)
    until = a.until or utc_date(datetime.datetime.now(datetime.timezone.utc).timestamp())
    log = []
    out = backfill(a.omp_results, a.race_history, until, log)
    for x in log:
        print(x, file=sys.stderr)
    print("UTC day     races  racers  results  uploaders", file=sys.stderr)
    for d in out.values():
        print(f"{d['day']}  {d['races']:5}  {d['racers']:6}  {d['results']:7}  {d['uploaders']:9}", file=sys.stderr)
    text = "".join(json.dumps(d, separators=(",", ":"), sort_keys=True) + "\n" for d in out.values())
    if a.out == "-":
        sys.stdout.write(text)
        return 0
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    tmp = a.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, a.out)
    print(f"wrote {len(out)} day(s) to {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
