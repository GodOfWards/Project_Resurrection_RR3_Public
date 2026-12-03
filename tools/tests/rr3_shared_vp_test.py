#!/usr/bin/env python3
"""Checks tools/rr3_shared_vp.py (v1) on the develified game data:
- SHARED (quest -> its rounds) is what the data says: every series in more
  than one round (analysis/championship-rounds.csv, from championships.bin)
  whose quest has VP rewards in jobs.bin's reward table, with the rounds
  oldest first; no shared quest is missing, none is extra;
- in develified, every VP token of those quests names the quest's newest
  round (EA's tagging, analysis/reused-series-vp.md);
- `patch` into an empty folder: the reward table still parses (1229
  records), 222 reward strings change, each of their VP tokens now pays
  every round of its quest with the amount and type it had; every other
  record is byte for byte the same; each round of a quest gets the VP the
  newest round had; `check` says patched;
- a second `patch` changes nothing; `--restore` gives develified back byte
  for byte;
- on top of rr3_economy.py (`quests,rewards`): the x3 amounts are kept,
  `rr3_economy.py check` still reads "quest VP (x3)", and rr3_economy.py
  `patch` refuses the expanded file (the order in the docs: this tool last).
It does not show the Round Hub in game; only a test in game does
(docs/shared-quest-vp.md).

Usage: python3 tools/tests/rr3_shared_vp_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "data/jobs.bin.nct",
          "data/events.dat.nct")  # #1350: every game/ file it reads
import collections
import csv
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_nct  # noqa: E402
import rr3_shared_vp as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_shared_vp.py")
ECONOMY = os.path.join(HERE, "..", "rr3_economy.py")
ROOT = os.path.join(HERE, "..", "..")
ROUNDS_CSV = os.path.join(ROOT, "analysis", "championship-rounds.csv")


def run(tool, *args, ok=True):
    r = subprocess.run([sys.executable, tool, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r.stdout


lib = rr3_nct.read_lib(T.LIB)
develified_nct = open(T.JOBS, "rb").read()
dev = rr3_nct.crypt(develified_nct, lib)
recs, _ = T.records(dev)
assert len(recs) == T.TABLE_COUNT
assert sum(r.count(b"vp:") for _, _, r in recs) == len(re.findall(rb"vp:\d+:", dev)) == 694

# --- SHARED from the data ---
by, key = collections.defaultdict(set), {}
for row in csv.DictReader(open(ROUNDS_CSV)):
    if row["series_id"]:
        by[row["series_id"]].add(row["round_id"])
        key[row["series_id"]] = row["series_key"]
has_vp = {T.quest_of(n) for n, _, r in recs if b"vp:" in r}
derived = {}
for sid, rounds in by.items():
    if len(rounds) < 2:
        continue
    k = key[sid]
    q = "stage:" + k[len("SERIES_TITLE_"):].lower() if k.startswith("SERIES_TITLE_") else k.replace("_SERIES_TITLE", "")
    if q in has_vp:
        derived[q] = tuple(sorted(rounds, key=lambda r: (r[:4], int(r.rsplit("_", 1)[1]))))
assert derived == T.SHARED, set(derived) ^ set(T.SHARED)
assert len(T.SHARED) == 32

# --- develified: EA names the newest round only ---
for name, _, reward in recs:
    q = T.quest_of(name)
    if q in T.SHARED:
        for t in T.VP.finditer(reward):
            assert t.group(2).decode() == T.SHARED[q][-1], (name, reward)
before = T.per_round(dev)

# --- patch, check, re-run, restore ---
d = tempfile.mkdtemp()
out = os.path.join(d, "assets")
assert "222 reward strings changed" in run(TOOL, "patch", out)
new_nct = open(os.path.join(out, "data", "jobs.bin.nct"), "rb").read()
new = rr3_nct.crypt(new_nct, lib)
nrecs, _ = T.records(new)
assert len(nrecs) == T.TABLE_COUNT
changed = 0
for (n0, _, r0), (n1, _, r1) in zip(recs, nrecs):
    assert n0 == n1
    q = T.quest_of(n0)
    if q in T.SHARED and b"vp:" in r0:
        changed += 1
        rounds = T.SHARED[q]
        old = [m.groups() for m in T.VP.finditer(r0)]
        got = [m.groups() for m in T.VP.finditer(r1)]
        assert got == [(a, r.encode(), t) for a, _, t in old for r in rounds], (n0, r0, r1)
        assert re.sub(rb"vp:[^;]*", b"#", r1).replace(b"#;" * (len(rounds) - 1), b"") == re.sub(rb"vp:[^;]*", b"#", r0)
    else:
        assert r0 == r1, n0
assert changed == 222
after = T.per_round(new)
for q, rounds in T.SHARED.items():
    assert set(after[q]) == set(rounds) and all(after[q][r] == before[q][rounds[-1]] for r in rounds), q
assert "patched v1" in run(TOOL, "check", out)
assert "0 reward strings changed" in run(TOOL, "patch", out)
assert open(os.path.join(out, "data", "jobs.bin.nct"), "rb").read() == new_nct
run(TOOL, "patch", out, "--restore")
assert open(os.path.join(out, "data", "jobs.bin.nct"), "rb").read() == develified_nct
assert "develified" in run(TOOL, "check", out)

# --- on top of rr3_economy.py ---
eco = os.path.join(d, "eco")
run(ECONOMY, "patch", eco, "--parts", "quests,rewards")
x3 = T.per_round(rr3_nct.crypt(open(os.path.join(eco, "data", "jobs.bin.nct"), "rb").read(), lib))
run(TOOL, "patch", eco)
both = T.per_round(rr3_nct.crypt(open(os.path.join(eco, "data", "jobs.bin.nct"), "rb").read(), lib))
for q, rounds in T.SHARED.items():
    assert all(both[q][r] == x3[q][rounds[-1]] == 3 * before[q][rounds[-1]] for r in rounds), q
assert "quest VP (x3)" in run(ECONOMY, "check", eco)
run(ECONOMY, "patch", eco, "--parts", "rewards", ok=False)
print("rr3_shared_vp_test: ok")
