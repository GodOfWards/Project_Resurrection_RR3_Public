#!/usr/bin/env python3
"""Car group balance: stock stats and lap times per car in one group.

Issue #1433 (Tom, 2026-12-03: "PR values may not be indicative of proper
balance"; layers 0 and 1, GT3 first). Read-only: writes nothing, changes
nothing on the server.

stats (layer 0, in the repo): each car's stock and fully upgraded stats
from its car file (vehicles/data/<id>_*.bin.nct, decrypted with the lib's
.nct key): mass (lb), top speed (mph), 0-60 (s), braking (ft), grip (g),
drivetrain, gear count, upgrade plan, and each stock stat's gap to the
group's median. The game's physics is tuned from these stats plus the mass
(analysis/car-physics-data.md, #1274); stock PR is a separate number in the
same file (rr3_car_pr.py, #719), not computed from them.

laps (layer 1, on the box, beside rr3_cc_server.py): best laps per car from
CC's own files, three sources kept apart (their tracks are named
differently and their laps are not alike):
  omp       OMP races (--omp-results, players' best_lap_ms, CC v5.95+).
            Cars race stock (omp=...+stock). Disputed races are left out.
  tt        Time Trial records in --race-history (mode 13), track from
            --event-index.
  selector  Race Selector Time Trial (event 18130, every track), from the
            same file; the track is the record's f3 (#725), named from
            --track-names.
Time Trial records count only when stock: PR within PR_TOL of the car's
stock PR (--car-pr), and car stats equal to the car's most common stats at
that PR (a modified car is left out). Members in --lb-banned,
--lb-testers and --blocklist are left out; --members keeps only the given
members (a tester run, #1433 layer 2).

Per source and track, for each car:
  top       median of the fastest TOP members' best laps (each member's
            own best with the car), with MIN_MEMBERS+ members; "gap" is
            that against the median of the cars' tops.
  paired    only members who set a best with 2+ cars of the group on the
            track: each best against the member's own median over their
            cars, then the median per car over those members. A driver's
            skill cancels out, so this is the fairer figure; it needs
            members who drove several cars.
Then per source the paired figure over all tracks. Member counts only: no
member ids, names, keys or IPs.

Usage:
  rr3_balance_report.py stats GROUP [--extra ID,...] [--groups JSON] [--data DIR] [--lib LIB]
  rr3_balance_report.py laps GROUP [--omp-results F|off] [--race-history F|off]
        [--lb-banned F] [--lb-testers F] [--blocklist F] [--members N,...]
        [--event-index F] [--track-names F] [--car-pr F] [--cars F]
        [--top 5] [--min-members 3] [--since YYYY-MM-DD]
GROUP is a key of --groups (default tools/rr3-omp-groups.json, e.g.
PRR_GT3_2018_19) or car ids "319,320,...". Data files default to data/
beside this script (as CC's), falling back to the repo's tables/.
"""
import argparse
import csv
import datetime
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

VERSION = "1"
ROOT = os.path.normpath(os.path.join(HERE, ".."))
GROUPS = os.path.join(HERE, "rr3-omp-groups.json")
SELECTOR_EVENT = 18130          # every Debug Race Selector race (#725)
MODE_TIME_TRIAL = 13
PR_TOL = 0.05                   # a TT record's PR this close to the stock PR counts as stock (as CC's t6)
LAP_NONE = 0xFFFFFFFF           # MP's "no time"
LAP_MAX_MS = 30 * 60 * 1000     # as CC's TIME_MAX_MS
TOP = 5
MIN_MEMBERS = 3
STAT_KEYS = (("top", "top mph"), ("z60", "0-60 s"), ("brake", "brake ft"), ("grip", "grip g"), ("mass", "mass lb"))


def data_file(name, table=None):
    """data/NAME beside this script (as on the box), else the repo's tables/TABLE."""
    p = os.path.join(HERE, "data", name)
    if os.path.exists(p) or table is None:
        return p
    return os.path.join(ROOT, "tables", table)


def group_cars(spec, groups_path=GROUPS):
    """(label, [car ids]) for a group key of groups_path or "id,id,..."."""
    if all(x.strip().isdigit() for x in spec.split(",")):
        return spec, [int(x) for x in spec.split(",")]
    with open(groups_path, encoding="utf-8") as f:
        groups = json.load(f)
    if spec not in groups or not isinstance(groups[spec], list):
        raise SystemExit(f"{spec}: not a group in {groups_path}")
    return spec, [int(x) for x in groups[spec]]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pct(v):
    return "-" if v is None else f"{v * 100:+.2f} %"


# ---------------------------------------------------------------- stats (layer 0)

def car_stats(b):
    """The stock/max stats of one decrypted car file (format 0x47), read in
    CarDesc::load's order (analysis/hidden-cars.md, car-physics-data.md §2)."""
    import rr3_car_pr as cp
    d = cp.parse(b)                     # checks the format and the whole layout
    r = cp.Reader(b)
    r.u32(), r.u32(), r.string(), r.string(), r.string(), r.u32(), r.string()
    _perf, _x74, mass, top, top_max, _x368, _x36c = [r.u32() for _ in range(7)]
    z60, z60_max, brake, brake_max, grip, grip_max = [r.f32() for _ in range(6)]
    drive = r.string()
    for n, kind in ((3, "s"), (4, "u"), (2, "s"), (3, "u"), (6, "s"), (12, "u"), (2, "s"), (4, "u")):
        for _ in range(n):
            r.string() if kind == "s" else r.u32()
    for _ in range(2):
        for _ in range(2 * r.u32()):
            r.string()
    r.u32(), r.string(), r.string()
    gears = [r.u32() for _ in range(12)][0]
    if not 1 <= gears <= 10:
        raise ValueError(f"gear count {gears}")
    [r.f32() for _ in range(gears)]
    r.f32()
    plan = r.string()
    return dict(car_id=d["car_id"], name=f"{d['year']} {d['make']} {d['model']}", pr=d["stock_pr"],
                max_pr=d["max_pr"], mass=mass, top=top, top_max=top_max, z60=z60, z60_max=z60_max,
                brake=brake, brake_max=brake_max, grip=grip, grip_max=grip_max, drive=drive,
                gears=gears, plan=plan)


def stats_table(label, cars, extra, data_dir, lib_path):
    import rr3_car_pr as cp
    import rr3_nct
    lib = rr3_nct.read_lib(lib_path)
    files = cp.car_files(data_dir)
    missing = [c for c in cars + extra if c not in files]
    if missing:
        raise SystemExit(f"no car file for {', '.join(map(str, missing))} in {data_dir}")
    rows = []
    for c in cars + extra:
        b = open(files[c], "rb").read()
        if b[:4] != cp.struct.pack("<I", cp.FORMAT):
            b = rr3_nct.crypt(b, lib)
        rows.append(car_stats(b))
    grp = rows[:len(cars)]
    med = {k: statistics.median(r[k] for r in grp) for k, _ in STAT_KEYS}
    out = [f"stats: {label}, {len(cars)} car(s)" + (f" + {len(extra)} for comparison (*)" if extra else "")
           + "; gap = stock stat against the group's median (top speed, grip: + is better; "
             "0-60, braking, mass: - is better)", "",
           "| Car (id) | Stock PR | " + " | ".join(h for _, h in STAT_KEYS) + " | Drive | Gears | Upgrade plan |",
           "|---" * (len(STAT_KEYS) + 5) + "|"]
    for i, r in enumerate(rows):
        cells = []
        for k, _ in STAT_KEYS:
            v = r[k]
            s = f"{v:.2f}" if isinstance(v, float) else str(v)
            cells.append(f"{s} ({(v / med[k] - 1) * 100:+.1f} %)" if med[k] else s)
        star = " *" if i >= len(cars) else ""
        out.append(f"| {r['name']} ({r['car_id']}){star} | {r['pr']:.2f} | " + " | ".join(cells)
                   + f" | {r['drive']} | {r['gears']} | {r['plan']} |")
    out.append("")
    out.append("group spread: " + ", ".join(
        f"{h} {(max(r[k] for r in grp) / min(r[k] for r in grp) - 1) * 100:.1f} %" for k, h in STAT_KEYS)
        + f", stock PR {max(r['pr'] for r in grp) - min(r['pr'] for r in grp):.2f}")
    return "\n".join(out)


# ---------------------------------------------------------------- laps (layer 1)

def load_members(path, kind):
    """Member ids of a CC list file (lb-banned / lb-testers: `member N`;
    blocklist: rr3_build_policy.Blocklist). A missing file lists nobody."""
    if not path or path == "off" or not os.path.exists(path):
        return set()
    if kind == "blocklist":
        from rr3_build_policy import Blocklist
        return set(Blocklist(path, log=lambda *_: None)._members)
    out = set()
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            rule = line.split("#", 1)[0].split()
            if len(rule) == 2 and rule[0].lower() == "member" and rule[1].isdigit():
                out.add(int(rule[1]))
    return out


def jsonl(path):
    if not path or path == "off":
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict):
                yield r


def track_labels(path):
    """{track id: "Circuit Course (time)"} from track-names.csv; {} without it."""
    if not path or not os.path.exists(path):
        return {}
    out = {}
    for r in read_csv(path):
        try:
            name = " ".join(x for x in (r.get("circuit"), r.get("course")) if x)
            out[int(r["track_id"])] = name + (f" ({r['time']})" if r.get("time") else "")
        except (KeyError, ValueError):
            continue
    return out


def collect(cars, a, keep, since):
    """[(source, track, car, member, ms)] and the counts of what was left out."""
    cars = set(cars)
    laps, skip = [], {}

    def drop(why):
        skip[why] = skip.get(why, 0) + 1

    for rec in jsonl(a.omp_results):
        if since and (rec.get("started") or 0) < since:
            continue
        for p in rec.get("players", []) if isinstance(rec.get("players"), list) else ():
            if not isinstance(p, dict) or p.get("car") not in cars:
                continue
            b, m = p.get("best_lap_ms"), p.get("member")
            if rec.get("disputed"):
                drop("omp: disputed race")
            elif not isinstance(b, int) or not 0 < b < LAP_NONE:
                drop("omp: no best lap")
            elif not keep(m):
                drop("omp: guest, untrusted or not in --members")
            else:
                laps.append(("omp", rec.get("track"), p["car"], m, b))

    stock = {}
    for r in read_csv(a.car_pr):
        try:
            stock[int(r["car_id"])] = float(r["stock_pr"])
        except (KeyError, ValueError):
            continue
    ev_track = {}
    if a.event_index and os.path.exists(a.event_index):
        ev_track = {int(r["event_id"]): r["track"] for r in read_csv(a.event_index) if r.get("track")}
    tts = []
    for r in jsonl(a.race_history):
        try:
            if r["mode"] != MODE_TIME_TRIAL or r["car"] not in cars:
                continue
            if since and (r.get("t") or 0) < since:
                continue
            ms, pr, m, ev = int(r["time_ms"]), float(r.get("pr") or 0), r["member"], int(r["event"])
        except (KeyError, TypeError, ValueError):
            continue
        src = "selector" if ev == SELECTOR_EVENT else "tt"
        if not 0 < ms <= LAP_MAX_MS:
            drop(f"{src}: no lap time")
        elif not keep(m):
            drop(f"{src}: untrusted or not in --members")
        elif r["car"] not in stock or abs(pr - stock[r["car"]]) > PR_TOL:
            drop(f"{src}: not stock (PR) or PR unknown")
        elif src == "selector" and not isinstance(r.get("f3"), int):
            drop("selector: no track (f3)")
        elif src == "tt" and ev not in ev_track:
            drop("tt: event not in --event-index")
        else:
            st = r.get("stats")
            st = tuple(round(float(x), 3) for x in st[1:5]) if isinstance(st, list) and len(st) >= 5 else None
            tts.append((src, r["f3"] if src == "selector" else ev_track[ev], r["car"], m, ms, st))
    usual = {}                          # car -> its most common stats at stock PR
    for car in cars:
        seen = {}
        for x in tts:
            if x[2] == car and x[5] is not None:
                seen[x[5]] = seen.get(x[5], 0) + 1
        if seen:
            usual[car] = max(seen.items(), key=lambda kv: (kv[1], kv[0]))[0]
    for src, track, car, m, ms, st in tts:
        if st is not None and car in usual and st != usual[car]:
            drop(f"{src}: car stats off the car's usual (modified car?)")
        else:
            laps.append((src, track, car, m, ms))
    return laps, skip


def summarise(laps, cars, top=TOP, min_members=MIN_MEMBERS):
    """{source: {track: {car: {"members", "best", "top", "gap", "paired", "paired_n"}}}},
    {source: {car: (paired median, n)}}."""
    best = {}                           # (source, track) -> car -> member -> best ms
    for src, track, car, m, ms in laps:
        d = best.setdefault((src, track), {}).setdefault(car, {})
        d[m] = min(ms, d.get(m, ms))
    out, overall = {}, {}
    for (src, track), by_car in best.items():
        rows = {}
        for car in cars:
            mb = sorted(by_car.get(car, {}).values())
            rows[car] = dict(members=len(mb), best=mb[0] if mb else None,
                             top=statistics.median(mb[:top]) if len(mb) >= min_members else None,
                             gap=None, paired=None, paired_n=0)
        tops = [r["top"] for r in rows.values() if r["top"] is not None]
        if len(tops) >= 2:
            mid = statistics.median(tops)
            for r in rows.values():
                if r["top"] is not None:
                    r["gap"] = r["top"] / mid - 1
        rel = {}                        # car -> [member's best / member's own median - 1]
        members = {m for d in by_car.values() for m in d}
        for m in members:
            own = {car: by_car[car][m] for car in cars if m in by_car.get(car, {})}
            if len(own) < 2:
                continue
            mid = statistics.median(own.values())
            for car, ms in own.items():
                rel.setdefault(car, []).append(ms / mid - 1)
                overall.setdefault(src, {}).setdefault(car, []).append(ms / mid - 1)
        for car, xs in rel.items():
            rows[car]["paired"], rows[car]["paired_n"] = statistics.median(xs), len(xs)
        out.setdefault(src, {})[track] = rows
    return out, {s: {c: (statistics.median(xs), len(xs)) for c, xs in d.items()} for s, d in overall.items()}


def fmt_ms(ms):
    if ms is None:
        return "-"
    ms = int(round(ms))
    return f"{ms // 60000}:{ms % 60000 / 1000:06.3f}"


def laps_report(label, cars, laps, skip, names, tracks, top=TOP, min_members=MIN_MEMBERS, members_only=False):
    per, overall = summarise(laps, cars, top, min_members)
    total = (f"balance laps: {label}, {len(cars)} car(s); {len(laps)} lap(s) used "
             + "(" + ", ".join(f"{s} {sum(x[0] == s for x in laps)}" for s in ("omp", "tt", "selector")) + ")"
             + (", --members only" if members_only else ", untrusted members left out")
             + f"; top = median of the {top} fastest members' bests ({min_members}+ members), "
               "paired = against the same members' own other cars (- is faster)")
    out = [total]
    if skip:
        out.append("left out: " + ", ".join(f"{k} {v}" for k, v in sorted(skip.items())))
    for src in ("omp", "tt", "selector"):
        if src not in per:
            continue
        out.append("")
        out.append(f"== {src}: paired over every track (each member-track counts once)")
        for car in cars:
            v = overall.get(src, {}).get(car)
            out.append(f"  {car} {names.get(car, '')}: " + (f"{pct(v[0])} ({v[1]} member-track(s))" if v else "-"))
        for track in sorted(per[src], key=lambda t: (-sum(r["members"] for r in per[src][t].values()), str(t))):
            rows = per[src][track]
            tname = tracks.get(track, "") if src != "tt" else ""
            out.append("")
            out.append(f"-- {src} track {track}" + (f" {tname}" if tname else "")
                       + f": {sum(r['members'] for r in rows.values())} member-car best(s)")
            out.append("  | Car | Members | Best | Top | Gap | Paired (n) |")
            for car in cars:
                r = rows[car]
                if not r["members"]:
                    continue
                out.append(f"  | {car} {names.get(car, '')} | {r['members']} | {fmt_ms(r['best'])} | "
                           f"{fmt_ms(r['top'])} | {pct(r['gap'])} | "
                           + (f"{pct(r['paired'])} ({r['paired_n']})" if r["paired_n"] else "-") + " |")
    out.append("")
    out.append(total)
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--version", action="version", version=f"rr3_balance_report.py v{VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stats", help="layer 0: stock stats from the car files")
    s.add_argument("group")
    s.add_argument("--extra", default="", help="car ids shown for comparison, not part of the median")
    s.add_argument("--groups", default=GROUPS)
    s.add_argument("--data", default=os.path.join(ROOT, "game", "vehicles", "data"))
    s.add_argument("--lib", default=os.path.join(ROOT, "game", "develified-libRealRacing3.so.gz"))
    l = sub.add_parser("laps", help="layer 1: best laps per car from CC's files")
    l.add_argument("group")
    l.add_argument("--groups", default=GROUPS)
    l.add_argument("--omp-results", default=data_file("rr3-omp-results.jsonl"))
    l.add_argument("--race-history", default=data_file("rr3-race-history.jsonl"))
    l.add_argument("--lb-banned", default=data_file("lb-banned.txt"))
    l.add_argument("--lb-testers", default=data_file("lb-testers.txt"))
    l.add_argument("--blocklist", default=data_file("blocklist.txt"))
    l.add_argument("--members", default="", help="only these member ids (a tester run); untrusted lists ignored")
    l.add_argument("--event-index", default=data_file("event-index.csv", "event-index.csv"))
    l.add_argument("--track-names", default=data_file("track-names.csv", "track-names.csv"))
    l.add_argument("--car-pr", default=data_file("car-pr.csv", "car-pr.csv"))
    l.add_argument("--cars", default=data_file("car-index.csv", "car-index.csv"))
    l.add_argument("--top", type=int, default=TOP)
    l.add_argument("--min-members", type=int, default=MIN_MEMBERS)
    l.add_argument("--since", default="", help="YYYY-MM-DD (UTC): only races and records from then on")
    a = ap.parse_args(argv)
    label, cars = group_cars(a.group, a.groups)
    if a.cmd == "stats":
        extra = [int(x) for x in a.extra.split(",") if x.strip()]
        print(stats_table(label, cars, extra, a.data, a.lib))
        return 0
    since = 0
    if a.since:
        since = int(datetime.datetime.strptime(a.since, "%Y-%m-%d")
                    .replace(tzinfo=datetime.timezone.utc).timestamp())
    if a.members:
        only = {int(x) for x in a.members.split(",") if x.strip()}
        keep = lambda m: m in only          # noqa: E731
    else:
        bad = (load_members(a.lb_banned, "list") | load_members(a.lb_testers, "list")
               | load_members(a.blocklist, "blocklist"))
        keep = lambda m: isinstance(m, int) and m > 0 and m not in bad     # noqa: E731
    for p in (a.omp_results, a.race_history):
        if p != "off" and not os.path.exists(p):
            raise SystemExit(f"{p}: not found (give the path, or off)")
    names = {}
    if os.path.exists(a.cars):
        names = {int(r["car_id"]): r["name"] for r in read_csv(a.cars) if r.get("name")}
    laps, skip = collect(cars, a, keep, since)
    print(laps_report(label, cars, laps, skip, names, track_labels(a.track_names), a.top, a.min_members,
                      bool(a.members)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
