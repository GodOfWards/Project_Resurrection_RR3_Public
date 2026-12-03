#!/usr/bin/env python3
"""Checks tools/rr3_championships.py on Tom's championships.bin.nct
(game/data, md5 56784fac71b7bbb1fb9349e8959968e6; design #306 B):
- `list` reads 39 rounds, 2021_ROUND_1 on 2021-01-06, the last ending
  2026-01-26 20:00 UTC;
- `shift --version 1` (default --round-start 2026-11-17) moves every round start and
  every set f9 by 2141 days, the same shift rr3_wtt.py v2 writes for the
  Seasons LTS by default; nothing else in the decrypted file changes, the
  file keeps its size and stays encrypted;
- durations and stream counts are unchanged, so the rounds stay back to
  back; 2021_ROUND_1 starts 2026-11-17 00:00 UTC;
- every round named by a Seasons LTS in analysis/lts-schedule.csv is in
  the file, and its LTS start falls inside the moved round (give or take a
  day: EA's LTS 1383 starts 20 h before 2024_ROUND_01) once both are moved
  (rr3_wtt.py SHIFT_ROUND);
- `shift` (v2, #574): every round starts and ends on a Tuesday 00:00 UTC
  (the nearest one after the v1 shift), lasts whole weeks, the rounds stay
  back to back (the two rookie rounds overlap as in EA's file), f9 moves
  with the start, only start, duration and f9 bytes change; every Seasons
  LTS of analysis/lts-schedule.csv, moved by rr3_wtt_dates.py v7's rule,
  starts inside its round;
- `open` (v3, #797): every round starts 2026-11-01 00:00 UTC and ends
  2037-01-01 00:00 UTC (f5 rewritten), f9 = 2037-01-01 where set (33
  rounds), the 6 rounds without f9 keep none; only start, duration and f9
  bytes change, size kept, still encrypted; `open` on a shifted file gives
  the same bytes; --from/--until are honoured; bad or reversed dates and an
  end past 2038 are refused;
- a decrypted input is written back decrypted;
- shifting an already moved file, a start before EA's last round end and a
  bad date are refused.
It does not show a round in the game; only a test in game does.

Usage: python3 tools/tests/rr3_championships_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "data/championships.bin.nct")  # #1350: every game/ file it reads
import csv
import datetime
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_championships as C  # noqa: E402
import rr3_nct  # noqa: E402
import rr3_wtt as W  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_championships.py")
FILE = os.path.join(HERE, "..", "..", "game", "data", "championships.bin.nct")
LTS_CSV = os.path.join(HERE, "..", "..", "analysis", "lts-schedule.csv")
SHIFT_ROUND = 2141 * 86400


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def utc(s):
    return int(datetime.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=datetime.timezone.utc).timestamp())


def main():
    key = rr3_nct.read_lib(C.LIB)
    raw = open(FILE, "rb").read()
    d = bytearray(rr3_nct.crypt(raw, key))
    rs = C.rounds(d)
    assert len(rs) == 39, len(rs)
    assert rs[0]["id"] == "2021_ROUND_1" and rs[0]["start"] == utc("2021-01-06 00:00")
    assert max(r["start"] + r["duration"] for r in rs) == C.LAST_ROUND_END == utc("2026-01-26 20:00")
    assert C.shift_for(C.DEFAULT_START) == SHIFT_ROUND
    # Same default as the lib patch's Seasons shift.
    assert W.day_shift_for(W.DEFAULT_START, W.FIRST_ROUND, W.LAST_ROUND_END, "x") == SHIFT_ROUND
    assert len(run("list", FILE).stdout.splitlines()) == 39

    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "c.nct")
        assert "first round starts 2026-11-17 00:00" in run("shift", FILE, out, "--version", "1").stdout
        new_raw = open(out, "rb").read()
        assert len(new_raw) == len(raw) and new_raw != raw
        n = bytearray(rr3_nct.crypt(new_raw, key))
        assert n[4:8] == b"chmp"
        allowed = set()
        for r in rs:
            allowed |= set(range(r["start_at"], r["start_at"] + 8))
            if r["date2_at"] is not None and r["date2"]:
                allowed |= set(range(r["date2_at"], r["date2_at"] + 8))
        diff = {i for i in range(len(d)) if d[i] != n[i]}
        assert diff <= allowed, sorted(diff - allowed)[:5]
        ns = C.rounds(n)
        for a, b in zip(rs, ns):
            assert (a["id"], a["duration"], a["streams"]) == (b["id"], b["duration"], b["streams"])
            assert b["start"] - a["start"] == SHIFT_ROUND
            assert b["date2"] - a["date2"] == (SHIFT_ROUND if a["date2"] else 0)
        assert ns[0]["start"] == utc("2026-11-17 00:00")

        # Seasons LTS: round in the file, LTS start inside its moved round.
        by_id = {r["id"]: r for r in ns}
        seasons = [r for r in csv.DictReader(open(LTS_CSV, newline=""))
                   if r["sub_type"] == "0" and r["round"] and not r["end_utc"].startswith("1970")]
        assert len(seasons) == 115, len(seasons)
        missing = [r["round"] for r in seasons if r["round"] not in by_id]
        assert not missing, missing
        for r in seasons:
            rd = by_id[r["round"]]
            s = utc(r["start_utc"]) + SHIFT_ROUND
            assert rd["start"] - 86400 <= s < rd["start"] + rd["duration"] + 86400, (r["lts_index"], r["round"])

        # Decrypted in, decrypted out.
        dec = os.path.join(t, "c.bin")
        open(dec, "wb").write(bytes(d))
        out2 = os.path.join(t, "c2.bin")
        run("shift", dec, out2, "--version", "1")
        assert open(out2, "rb").read() == bytes(n)

        # v2 (#574): Tuesdays, whole weeks.
        import datetime as dt
        import rr3_wtt_dates as WD
        o2 = os.path.join(t, "c-v2.nct")
        assert "first round starts 2026-11-17 00:00" in run("shift", FILE, o2).stdout
        m = bytearray(rr3_nct.crypt(open(o2, "rb").read(), key))
        allowed2 = set(allowed)
        for r in rs:
            allowed2 |= set(range(r["duration_at"], r["duration_at"] + 4))
        diff = {i for i in range(len(d)) if d[i] != m[i]}
        assert diff <= allowed2, sorted(diff - allowed2)[:5]
        ms = C.rounds(m)
        for a, b, c in zip(rs, ns, ms):
            for x in (c["start"], c["start"] + c["duration"]):
                assert x % 86400 == 0 and dt.datetime.fromtimestamp(x, dt.timezone.utc).weekday() == 1, c["id"]
            assert c["duration"] % (7 * 86400) == 0 and c["duration"] >= 7 * 86400, c["id"]
            assert abs(c["start"] - b["start"]) <= 3.5 * 86400, c["id"]
            assert c["date2"] - a["date2"] == (c["start"] - a["start"] if a["date2"] else 0), c["id"]
        main_rounds = [c for c in ms if "ROOKIE" not in c["id"]]
        for x, y in zip(main_rounds, main_rounds[1:]):
            assert x["start"] + x["duration"] == y["start"], (x["id"], y["id"])
        by2 = {r["id"]: r for r in ms}
        for r in seasons:
            rd = by2[r["round"]]
            s0 = utc(r["start_utc"]) + SHIFT_ROUND
            e0 = utc(r["end_utc"]) + SHIFT_ROUND
            s, _e = WD.tuesday_window(s0, e0)
            assert rd["start"] <= s < rd["start"] + rd["duration"], (r["lts_index"], r["round"])

        # Refused.
        run("shift", out, os.path.join(t, "x"), ok=False)                 # already moved
        for bad in ("2026-01-20", "17-11-2026"):
            run("shift", FILE, os.path.join(t, "x"), "--round-start", bad, ok=False)

        # v3 open (#797).
        op = os.path.join(t, "open.nct")
        run("open", FILE, op)
        raw_o = open(op, "rb").read()
        assert len(raw_o) == len(raw) and raw_o[4:8] != C.FILE_ID
        o = rr3_nct.crypt(raw_o, key)
        os_ = C.rounds(o)
        start, end = utc("2026-11-01 00:00"), utc("2037-01-01 00:00")
        allowed3 = set()
        for a, c in zip(rs, os_):
            assert (c["start"], c["start"] + c["duration"]) == (start, end), c["id"]
            assert c["date2"] == (end if a["date2"] else 0), c["id"]
            assert c["streams"] == a["streams"]
            allowed3 |= set(range(a["start_at"], a["start_at"] + 8)) | set(range(a["duration_at"], a["duration_at"] + 4))
            if a["date2_at"] is not None:
                allowed3 |= set(range(a["date2_at"], a["date2_at"] + 8))
        assert sum(1 for c in os_ if c["date2"]) == 33
        diff = {i for i in range(len(d)) if d[i] != o[i]}
        assert diff <= allowed3, sorted(diff - allowed3)[:5]
        op2 = os.path.join(t, "open2.nct")
        run("open", out, op2)                                             # on a shifted file
        assert open(op2, "rb").read() == raw_o
        run("open", FILE, op2, "--from", "2026-12-01", "--until", "2030-01-01")
        r0 = C.rounds(rr3_nct.crypt(open(op2, "rb").read(), key))[0]
        assert (r0["start"], r0["start"] + r0["duration"]) == (utc("2026-12-01 00:00"), utc("2030-01-01 00:00"))
        for args in (("--from", "2026-01-01"), ("--until", "2026-10-01"), ("--until", "2038-02-01"),
                     ("--from", "1-11-2026")):
            run("open", FILE, os.path.join(t, "x"), *args, ok=False)
    print("ok: rr3_championships.py")


if __name__ == "__main__":
    main()
