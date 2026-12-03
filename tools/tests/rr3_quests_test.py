#!/usr/bin/env python3
"""Checks tools/rr3_quests.py on Tom's jobs.bin.nct (game/data, md5
857b634fa8bba36e97d97d40e23db948; design #306 C):
- the 182 quests read, 14 Featured, with EA's dates as in
  analysis/quest-schedule.csv (fields 7, 8, 9);
- `schedule` (v2, default --first 2026-12-01) gives every Featured quest a
  window: groups in EA's order, quests of a group on the same window,
  EA's lengths rounded to whole weeks (1, 2, 1, 1, 1, 1, 1 weeks), the
  first group on Tue 2026-12-01 00:00 UTC, every start and end a Tuesday
  00:00 UTC, starts two weeks apart, no two groups overlapping, the last
  ending Tue 2027-03-02; a --first that isn't a Tuesday is refused;
- `--version 1` writes v1's plan: EA's lengths (undated ones 7 days),
  starts at 00:00 UTC at least two weeks apart, the last ending 2027-03-06;
- only fields 8 and 9 of those 14 quests change (decrypted diff), the file
  keeps its size and stays encrypted; leads and every other quest are
  unchanged;
- `set` moves one quest (end defaults to start + 7 days);
- a decrypted input is written back decrypted;
- a bad date, an unknown quest and an end before the start are refused.
It does not show a quest in the game; only a test in game does.

Usage: python3 tools/tests/rr3_quests_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "data/jobs.bin.nct")  # #1350: every game/ file it reads
import csv
import datetime
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_nct  # noqa: E402
import rr3_quests as Q  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_quests.py")
FILE = os.path.join(HERE, "..", "..", "game", "data", "jobs.bin.nct")
CSV = os.path.join(HERE, "..", "..", "analysis", "quest-schedule.csv")


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def utc(s):
    return int(datetime.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=datetime.timezone.utc).timestamp())


def main():
    key = rr3_nct.read_lib(Q.LIB)
    raw = open(FILE, "rb").read()
    d = bytearray(rr3_nct.crypt(raw, key))
    qs = Q.quests(d)
    assert len(qs) == 182
    rows = {r["quest_id"]: r for r in csv.DictReader(open(CSV, newline=""))}
    for q in qs:
        r = rows[q["id"]]
        assert q["type"] == r["career_type"] and q["lead"] == int(r["field7"]), q["id"]
        assert (q["start"] and Q.fmt(q["start"])) == (r["date8_utc"] or 0), q["id"]
        assert (q["end"] and Q.fmt(q["end"])) == (r["date9_utc"] or 0), q["id"]
    featured = [q["id"] for q in qs if q["type"] == "Featured"]
    assert sorted(featured) == sorted(x for g in Q.GROUPS for x in g), featured

    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "j.nct")
        run("schedule", FILE, out)
        new_raw = open(out, "rb").read()
        assert len(new_raw) == len(raw)
        n = bytearray(rr3_nct.crypt(new_raw, key))
        nq = {q["id"]: q for q in Q.quests(n)}
        old = {q["id"]: q for q in qs}
        allowed = set()
        for x in featured:
            allowed |= set(range(old[x]["at"] + 4, old[x]["at"] + 12))
        diff = {i for i in range(len(d)) if d[i] != n[i]}
        assert diff <= allowed, sorted(diff - allowed)[:5]
        for x, q in nq.items():
            assert q["lead"] == old[x]["lead"]
            if x not in featured:
                assert (q["start"], q["end"]) == (old[x]["start"], old[x]["end"]), x
        # The plan (v2): whole weeks from Tuesdays.
        windows = []
        for g in Q.GROUPS:
            w = {(nq[x]["start"], nq[x]["end"]) for x in g}
            assert len(w) == 1, g
            s, e = w.pop()
            for t_ in (s, e):
                day = datetime.datetime.fromtimestamp(t_, datetime.timezone.utc)
                assert day.weekday() == 1 and t_ % Q.DAY == 0, (g, Q.fmt(t_))
            windows.append((s, e))
        assert [(e - s) // (7 * Q.DAY) for s, e in windows] == [1, 2, 1, 1, 1, 1, 1], windows
        assert windows[0][0] == utc("2026-12-01 00:00")
        for (s1, e1), (s2, e2) in zip(windows, windows[1:]):
            assert s2 == s1 + 14 * Q.DAY and s2 >= e1, (Q.fmt(s1), Q.fmt(s2))
        assert windows[-1][1] == utc("2027-03-02 00:00"), Q.fmt(windows[-1][1])
        run("schedule", FILE, os.path.join(t, "w.nct"), "--first", "2026-12-02", ok=False)

        # v1 (--version 1): EA's lengths
        o1 = os.path.join(t, "v1.nct")
        run("schedule", FILE, o1, "--version", "1")
        v1 = {q["id"]: q for q in Q.quests(bytearray(rr3_nct.crypt(open(o1, "rb").read(), key)))}
        windows = []
        for g in Q.GROUPS:
            s, e = v1[g[0]]["start"], v1[g[0]]["end"]
            o = old[g[0]]
            assert e - s == (o["end"] - o["start"] if o["start"] else 7 * Q.DAY), g
            assert s % Q.DAY == 0, g
            windows.append((s, e))
        assert windows[0][0] == utc("2026-12-01 00:00")
        for (s1, e1), (s2, e2) in zip(windows, windows[1:]):
            assert s2 >= s1 + 14 * Q.DAY and s2 >= e1, (Q.fmt(s1), Q.fmt(s2))
        assert windows[-1][1] == utc("2027-03-06 00:00"), Q.fmt(windows[-1][1])

        # set
        o2 = os.path.join(t, "s.nct")
        run("set", FILE, o2, "Fearless", "--start", "2027-05-01 00:00")
        f = {q["id"]: q for q in Q.quests(bytearray(rr3_nct.crypt(open(o2, "rb").read(), key)))}["Fearless"]
        assert (f["start"], f["end"]) == (utc("2027-05-01 00:00"), utc("2027-05-08 00:00"))

        # decrypted in, decrypted out
        dec = os.path.join(t, "j.bin")
        open(dec, "wb").write(bytes(d))
        o3 = os.path.join(t, "j2.bin")
        run("schedule", dec, o3)
        assert open(o3, "rb").read() == bytes(n)

        # refused
        run("schedule", FILE, o3, "--first", "1-12-2026", ok=False)
        run("set", FILE, o3, "NoSuchQuest", "--start", "2027-05-01 00:00", ok=False)
        run("set", FILE, o3, "Fearless", "--start", "2027-05-01 00:00", "--end", "2027-04-01 00:00", ok=False)
    print("ok: rr3_quests.py")


if __name__ == "__main__":
    main()
