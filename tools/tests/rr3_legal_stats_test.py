#!/usr/bin/env python3
"""Checks tools/rr3_legal_stats.py v1 and rule t11 of tools/rr3_cc_server.py
v7.17 (issue #1498, proposal D1; analysis/legal-car-stats.md) on the
develified game data in game/vehicles/data/ (read by path, no game run):
- the car file reader gives the same stats, PRs and plan as
  rr3_balance_report.car_stats and rr3_car_pr.parse on all 540 cars;
  465 Legacy, 75 Power2, 27,129,338 level combinations in all;
- car 194 stock: (225, 3.9, 99, 1.3) at PR 51.17 is legal and the only
  tuple at that PR; 100,800 combinations, 1,742 PR groups (the note's
  numbers); car 61 fully upgraded: (179, 4.5, 100, 1.07) at PR 29.6, the
  only tuple there;
- one-stat edits never match: 0-60 -0.05 s or -0.01 s, top speed +1 mph,
  braking -1 ft, grip +0.01 g are "better"; top speed -1 mph is "worse"
  (a legal tuple is as good on every stat: wear); ±0.001 per stat and
  ±0.01 PR still match (rounding); a PR the car can't have is "no_pr";
  a Power2 car is "power2"; an unknown car "no_car";
- `decrypt` writes the files CC's box uses; LegalStats on them (no lib)
  gives the same answers;
- CC: legal_line / LegalStatsLog (sync) log "t11 (log only) ..." for a
  non-legal record only; Times.add_history submits every new Time Trial
  best (not a slower time) and holds nothing for t11;
  legal_stats_report counts legal / better / worse / no PR / Power2 with
  its totals first and last.

Usage: python3 tools/tests/rr3_legal_stats_test.py
"""
import json
import math
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_balance_report  # noqa: E402
import rr3_car_pr  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
import rr3_legal_stats as L  # noqa: E402
import rr3_nct  # noqa: E402

server.WRITE_AT_ONCE[0] = True

lib = rr3_nct.read_lib(L.LIB)
ls = L.LegalStats(L.DATA)

# --- car file reader against the other two tools, every car -----------------------------------
perf, combos = {}, 0
for cid, path in sorted(rr3_car_pr.car_files(L.DATA).items()):
    b = rr3_nct.crypt(open(path, "rb").read(), lib)
    d, e, q = L.car_desc(b), rr3_balance_report.car_stats(b), rr3_car_pr.parse(b)
    for k in ("top", "top_max", "z60", "z60_max", "brake", "brake_max", "grip", "grip_max", "plan"):
        assert d[k] == e[k], (cid, k, d[k], e[k])
    assert (d["pr"], d["max_pr"], d["perf"], d["car_id"]) == (q["stock_pr"], q["max_pr"], q["perf"], cid), cid
    assert d["perf"] != "Legacy" or d["plan"] in ls.upg["plans"], (cid, d["plan"])
    perf[d["perf"]] = perf.get(d["perf"], 0) + 1
    if d["perf"] == "Legacy":
        combos += math.prod(p["n"] + 1 for p in ls.upg["plans"][d["plan"]])
assert perf == {"Legacy": 465, "Power2": 75}, perf
assert combos == 27_129_338, combos
assert len(ls.upg["plans"]) == 329 and ls.upg["w5"] == 5.0, (len(ls.upg["plans"]), ls.upg["w5"])

# --- the two known cases -------------------------------------------------------------------------
sets, n = L.legal_set(ls.desc(194), ls.upg)
assert n == 100_800 and len(sets) == 1742, (n, len(sets))
assert sets[5117] == {(225000, 3900, 99000, 1300)}, sets[5117]
sets61, n61 = L.legal_set(ls.desc(61), ls.upg)
assert n61 == 400 and sets61[2960] == {(179000, 4500, 100000, 1070)}, (n61, sets61.get(2960))

STOCK194, PR194 = (225.0, 3.9, 99.0, 1.3), 51.17
MAX61, PR61 = (179.0, 4.5, 100.0, 1.07), 29.6
assert ls.check(194, PR194, STOCK194)["result"] == "legal"
assert ls.check(61, PR61, MAX61)["result"] == "legal"
assert ls.check(194, 51.18, (225.001, 3.899, 99.001, 1.3))["result"] == "legal"     # rounding slack


def edit(t, i, dv):
    t = list(t)
    t[i] = round(t[i] + dv, 3)
    return t


for base, pr in ((STOCK194, PR194), (MAX61, PR61)):
    for i, dv in ((1, -0.05), (1, -0.01), (0, 1), (2, -1), (3, 0.01)):
        r = ls.check(194 if base is STOCK194 else 61, pr, edit(base, i, dv))
        assert r["result"] == "better", (base, i, dv, r)
        assert r["near"] == list(base), r
    r = ls.check(194 if base is STOCK194 else 61, pr, edit(base, 0, -1))
    assert r["result"] == "worse", (base, r)
assert ls.check(194, 10.0, STOCK194)["result"] == "no_pr"
assert ls.check(380, 50.0, STOCK194)["result"] == "power2"
assert ls.check(99999, 50.0, STOCK194)["result"] == "no_car"
assert ls.check(194, "x", STOCK194)["result"] == "bad"

# --- decrypt: the box's folder, read without the lib --------------------------------------------
src, dst = tempfile.mkdtemp(), tempfile.mkdtemp()
for name in os.listdir(L.DATA):
    if name.startswith(("194_", "61_", "380_", L.UPGRADES)):
        shutil.copy(os.path.join(L.DATA, name), src)
assert L.main(["decrypt", src, dst]) == 0
assert sorted(os.listdir(dst)) == sorted(n[:-4] for n in os.listdir(src)), os.listdir(dst)
box = L.LegalStats(dst, lib=None)
assert box.upgrades_md5 == ls.upgrades_md5 and len(box.files) == 3
assert box.check(194, PR194, STOCK194)["result"] == "legal"
assert box.check(61, PR61, edit(MAX61, 1, -0.05))["result"] == "better"
assert box.check(380, 50.0, STOCK194)["result"] == "power2"
try:
    L.LegalStats(src, lib=None)             # still encrypted, no lib: refused
    raise AssertionError("encrypted files read without a lib")
except ValueError as e:
    assert "decrypt" in str(e), e

# --- CC: rule t11 (log only) --------------------------------------------------------------------
LOG = []
lg = server.LegalStatsLog(box, log=LOG.append, sync=True)
assert lg.submit(7, 3642, 60000, 194, PR194, (0.0,) + STOCK194) is None and not LOG
line = lg.submit(7, 3642, 59000, 194, PR194, (0.0,) + tuple(edit(STOCK194, 1, -0.05)))
assert LOG == ["t11 (log only) " + line] and "better than every legal tuple" in line \
    and "closest legal: 225 3.9 99 1.3" in line and line.startswith("member 7 event 3642 59.000 s car 194"), LOG
assert lg.submit(7, 3642, 59000, 380, 50.0, (0.0,) + STOCK194) is None            # Power2: not covered
assert "worse than a legal tuple" in lg.submit(7, 3642, 59000, 61, PR61, (0.0,) + tuple(edit(MAX61, 0, -1)))
assert "no legal tuple at this PR" in lg.submit(7, 3642, 59000, 194, 10.0, (0.0,) + STOCK194)
assert lg.submit(7, 3642, 59000, 194, PR194, (0.0, 0.0, 0.0, 0.0, 0.0)) is None   # no stats
assert lg.checked == 6 and lg.flagged == 3, (lg.checked, lg.flagged)


def history(*races):
    """A 10451 payload: races = (event, time ms, car, PR, stats (5 floats))."""
    out = struct.pack("<I", len(races))
    for ev, ms, car, pr, st in races:
        out += blob.RACE_RECORD.pack(7469, ev, blob.MODE_TIME_TRIAL, 0, 0, 0, ms, 0, 0, car, 0, pr, *st)
    return out


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"))
for n_, t in (("lb-banned.txt", "actions"), ("lb-testers.txt", None)):
    open(os.path.join(d, n_), "w").close()
times.lb_banned = server.HiddenList(os.path.join(d, "lb-banned.txt"), log=print, label="lb-banned",
                                    diff=True, actions=True)
times.testers = server.HiddenList(os.path.join(d, "lb-testers.txt"), log=print, label="lb-testers", diff=True)
k = "h:" + "1" * 64
m = times.add_member(k)
LOG.clear()
server.LEGAL_STATS[0] = server.LegalStatsLog(box, log=LOG.append, sync=True)
try:
    bad = (0.0,) + tuple(edit(STOCK194, 1, -0.05))
    assert times.add_history(history((3642, 60000, 194, PR194, bad)), k, now=1_800_000_000) == 1
    assert len(LOG) == 1 and LOG[0].startswith(f"t11 (log only) member {m} event 3642 60.000 s car 194"), LOG
    assert not times.data["3642"][k].get("held"), times.data["3642"][k]      # log only, no hold
    assert times.add_history(history((3642, 61000, 194, PR194, bad)), k, now=1_800_000_000) == 0
    assert len(LOG) == 1, LOG                                                 # not a new best: not checked
    assert times.add_history(history((3642, 59000, 194, PR194, (0.0,) + STOCK194)), k, now=1_800_000_000) == 1
    assert len(LOG) == 1 and server.LEGAL_STATS[0].checked == 2, LOG          # legal: checked, no line
finally:
    server.LEGAL_STATS[0] = None

# --- --legal-stats-report ------------------------------------------------------------------------
rh = os.path.join(d, "race-history.jsonl")
recs = [(1, 194, PR194, STOCK194), (2, 194, PR194, edit(STOCK194, 0, 1)), (3, 61, PR61, edit(MAX61, 0, -1)),
        (4, 194, 10.0, STOCK194), (5, 380, 50.0, STOCK194), (6, 61, PR61, MAX61)]
with open(rh, "w") as f:
    for mem, car, pr, st in recs:
        f.write(json.dumps(dict(member=mem, event=3642, mode=blob.MODE_TIME_TRIAL, time_ms=60000 + mem, car=car,
                                pr=pr, stats=[0.0] + list(st))) + "\n")
    f.write(json.dumps(dict(member=9, event=3642, mode=blob.MODE_TIME_TRIAL, time_ms=1, car=194, pr=PR194,
                            stats=[0, 0, 0, 0, 0])) + "\n")           # no stats: not counted
    f.write("not json\n")
rep = server.legal_stats_report(rh, box, untrusted={2})
lines = rep.split("\n")
total = ("6 Time Trial record(s) with stats; Legacy: 5 on 2 car(s), 2 legal, 3 not: 1 better than every legal "
         "tuple, 1 worse than a legal tuple (possible wear), 1 no legal tuple at their PR; Power2 (not covered): 1; "
         "no car file: 0")
assert total in lines[0] and lines[0] == lines[-1], rep
assert "member 2 (banned or tester) event 3642: 60.002 s car 194 PR 51.17 stats 226 3.9 99 1.3 " \
       "(closest legal: 225 3.9 99 1.3)" in rep, rep
assert lines.index("worse than a legal tuple at the PR (wear or servicing?):") + 1 == \
    [i for i, x in enumerate(lines) if "member 3 " in x][0], rep
assert "no legal tuple at the PR:\n  member 4 event 3642" in rep, rep
assert server.legal_stats_report(os.path.join(d, "missing.jsonl"), box).startswith("legal stats report: "), rep

print("rr3_legal_stats_test: all checks passed")
