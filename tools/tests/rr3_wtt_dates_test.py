#!/usr/bin/env python3
"""Checks tools/rr3_wtt_dates.py on a made-up events.dat (the real one is
not in the repo): RRCE header, filler, an LTS block in the layout of
analysis/weekly-time-trial.md section 1.1 (150 records: WTTs at LTS index
337 and 1520, other sub type 2 records, plain LTS), more filler.
- `list` finds the block and shows only the two WTTs (event 29242, 82870);
- `now --event 82870` on the encrypted file changes only the 8 bytes of
  that record's start and end, the window covers now, the file keeps its
  size and is still encrypted;
- `set --lts-index 337 --start ...` writes those times (end = start + 7 d);
- a decrypted input is written back decrypted;
- `shift --start 2026-11-17` moves both WTTs by 430 weeks (the one
  already after the cutoff is kept) and leaves the other records alone;
- an unknown event, a non-WTT LTS index and a file without RRCE are refused;
- on the real game/data/events.dat.nct (md5 0a21c68a...): the block at
  0xd9b58e with 805 records and 384 WTTs, and `shift` puts EA's week 1
  (event 29242) on 2026-11-17 00:00 UTC and the last week's end on
  2034-03-13 20:00 UTC;
- `plan` (v3) on the real file with a two-row plan: 384 clean weeks from
  2026-11-17, each WTT once, the pinned events on their weeks, the others
  in EA's order; a plan row on a Wednesday, an unknown event or a week
  planned twice is refused;
- `lts --lts-version 1` (v4, #311) after `plan` on the real file: 295 plain LTS/TTC move by
  3904 days (EA's first on 2026-11-17), 115 Seasons LTS by 2141 days, the
  384 WTTs and the 11 kept records don't move (the rules of rr3_wtt.py v2);
  a second `lts` moves nothing; bad dates are refused;
- `prizes` (v6, #193): the made-up file gives two rows, 29242 and 82870,
  in start order, with their LTS index, Unix and readable start and end;
- `lts` (v7, #574) after `plan`: the same 410 records move, and each start
  and end is then the nearest Tuesday 00:00 UTC to v4's (at most 3.5 days
  away), each lasting whole weeks (at least one) unless start = end; the
  WTTs and kept records don't move; a second `lts` moves nothing;
  nearest_tuesday / tuesday_window on made-up times;
- `cars` (v5) on the real file: event 82870 gets the five OMP GTE cars
  (299,350,351,349,332), flags 7,3,3,3,3, the file grows by 10 bytes and
  every tier and the LTS block still parse; 3 cars keep the size.
- `open` (v8, #651) on the made-up file: every sub type 0 record gets field 5
  = 1 and 2026-11-10 -> 2037-12-29, 9 bytes each; sub type 1 and 2 records
  don't change; a second `open` changes nothing; --from on a Wednesday,
  --until before --from or after 2038 are refused;
- `close` (v9, #544) on the real file after `open`: the 171 LTS of
  ios/tables/ios-lts-no-art.csv get EA's start, end and field 5 back (170
  changed, the community LTS already as EA's), every other record stays as
  `open` left it, 9 bytes per record at most; a second `close` changes
  nothing; a table with an LTS index not in the file is refused;
- `open` on the real file after `plan` + `lts` (the served sequence): 183
  plain and 115 Seasons LTS opened, the 10 F1 2023 records (field 5 already
  set, end 0) kept byte for byte, every TTC/WTT/community record unchanged,
  at most 9 bytes per opened record differ, a second `open` changes nothing
  and `lts` afterwards moves nothing.
It does not show that the game loads an edited file; only test 2 in game does.

Usage: python3 tools/tests/rr3_wtt_dates_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "data/events.dat.nct")  # #1350: every game/ file it reads
import datetime
import os
import random
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_nct  # noqa: E402
import rr3_wtt_dates as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_wtt_dates.py")
LIB = rr3_nct.read_lib(T.LIB)


def s(text):
    b = text.encode()
    return struct.pack("<I", len(b)) + b


def record(key, sub, wtt, start, end):
    return (struct.pack("<III", key, sub, start) + struct.pack("<I", end) + b"\0" + struct.pack("<I", 0)
            + s("limited_time_series/x" if not wtt else "") + s("") + s("") + struct.pack("<I", 0xFFFFFFFF)
            + bytes([wtt, 0, 0]) + s("ttc_rewards_primary_640" if wtt else "") + s("") * 5)


def make():
    rnd = random.Random(1)
    recs = []
    t0 = 1534809600                               # 2018-08-21 00:00 UTC
    for i in range(150):
        key, sub, wtt = 100 + i, i % 3, 0
        if i == 10:
            key, sub, wtt = 337, 2, 1
        if i == 20:
            key, sub, wtt = 1520, 2, 1
        recs.append(record(key, sub, wtt, t0 + i * 604800, t0 + (i + 1) * 604800))
    block = struct.pack("<I", len(recs)) + b"".join(recs)
    filler = bytes(rnd.randrange(256) for _ in range(20000))
    return T.MAGIC + filler + block + filler


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r.stdout


def main():
    plain = make()
    with tempfile.TemporaryDirectory() as t:
        enc = os.path.join(t, "events.dat.nct")
        open(enc, "wb").write(rr3_nct.crypt(plain, LIB))
        out = run("list", enc)
        assert "150 records, 2 WTTs" in out, out
        assert "event 29242" in out and "event 82870" in out and out.count("wtt 1") == 2, out

        new = os.path.join(t, "new.nct")
        before = time.time()
        print(run("now", enc, new, "--event", "82870").strip())
        got = rr3_nct.crypt(open(new, "rb").read(), LIB)
        assert len(got) == len(plain)
        diff = [i for i in range(len(plain)) if got[i] != plain[i]]
        assert diff and diff[-1] - diff[0] < 8, diff
        r = [r for r in T.parse_records(bytearray(got), len(T.MAGIC) + 20000) if r["key"] == 1520][0]
        assert r["at"] <= diff[0] and diff[-1] < r["at"] + 8, (r, diff)
        start, end = r["start"], r["end"]
        assert start < before < end and end - before > 5.9 * 86400, (start, end)

        run("set", enc, new, "--lts-index", "337", "--start", "2026-11-17 00:00")
        recs = T.parse_records(bytearray(rr3_nct.crypt(open(new, "rb").read(), LIB)),
                               len(T.MAGIC) + 20000)
        r = [r for r in recs if r["key"] == 337][0]
        assert (r["start"], r["end"]) == (1794873600, 1794873600 + 7 * 86400), r

        dec = os.path.join(t, "events.dat")
        open(dec, "wb").write(plain)
        run("set", dec, new, "--event", "29242", "--start", "2026-11-17 00:00", "--end", "2026-11-24 00:00")
        assert open(new, "rb").read()[:4] == T.MAGIC

        # shift: 430 weeks for old WTTs; a WTT after the cutoff (set above) is kept
        late = os.path.join(t, "late.nct")
        run("set", enc, late, "--lts-index", "337", "--start", "2026-11-17 00:00")
        run("shift", late, new)
        got = T.parse_records(bytearray(rr3_nct.crypt(open(new, "rb").read(), LIB)), len(T.MAGIC) + 20000)
        orig = T.parse_records(bytearray(plain), len(T.MAGIC) + 20000)
        for g, o in zip(got, orig):
            if g["key"] == 1520:
                assert g["start"] == o["start"] + 430 * 604800, (g, o)
            elif g["key"] == 337:
                assert g["start"] == 1794873600, g                  # kept: after the cutoff
            else:
                assert (g["start"], g["end"]) == (o["start"], o["end"]), g
        run("shift", enc, new, "--start", "2026-11-18", ok=False)

        # prizes (v6, #193): one row per WTT with its event id, by start
        csvp = os.path.join(t, "prize-events.csv")
        run("prizes", enc, csvp)
        import csv
        rows = list(csv.DictReader(open(csvp, newline="")))
        assert [r["event_id"] for r in rows] == ["29242", "82870"], rows
        assert rows[0]["start"] == str(1534809600 + 10 * 604800), rows[0]
        assert rows[1]["end"] == str(1534809600 + 21 * 604800) and rows[1]["lts_index"] == "1520", rows[1]
        assert rows[0]["start_utc"] == "2018-10-30 00:00", rows[0]

        # open (v8, #651): sub type 0 records live for good
        opened = os.path.join(t, "open.nct")
        assert "50 plain LTS and 0 Seasons LTS open 2026-11-10 00:00 -> 2037-12-29 00:00" in run("open", enc, opened)
        got = rr3_nct.crypt(open(opened, "rb").read(), LIB)
        assert len(got) == len(plain)
        orig = T.parse_records(bytearray(plain), len(T.MAGIC) + 20000)
        after = T.parse_records(bytearray(got), len(T.MAGIC) + 20000)
        for o, g in zip(orig, after):
            if o["sub"] == 0:
                assert (g["start"], g["end"], g["always"]) == (1794268800, 2145657600, 1), g
            else:
                assert (g["start"], g["end"], g["always"]) == (o["start"], o["end"], o["always"]), g
        changed = [i for i in range(len(plain)) if got[i] != plain[i]]
        spots = [r["at"] for r in orig if r["sub"] == 0]
        assert all(any(a <= i < a + 9 for a in spots) for i in changed), changed[:5]
        again = os.path.join(t, "again.nct")
        assert "0 plain LTS and 0 Seasons LTS open" in run("open", opened, again)
        assert open(again, "rb").read() == open(opened, "rb").read()
        for bad in (["--from", "2026-11-11"], ["--from", "2027-01-05", "--until", "2026-12-29"],
                    ["--until", "2038-01-26"]):
            run("open", enc, new, *bad, ok=False)

        run("now", enc, new, "--event", "1", ok=False)
        run("now", enc, new, "--lts-index", "100", ok=False)
        bad = os.path.join(t, "bad.nct")
        open(bad, "wb").write(b"\0" * 1000)
        run("list", bad, ok=False)
    assert datetime.datetime.fromtimestamp(1794873600, T.UTC).strftime("%Y-%m-%d") == "2026-11-17"

    # the real file in game/data
    real = os.path.join(HERE, "..", "..", "game", "data", "events.dat.nct")
    with tempfile.TemporaryDirectory() as t:
        out = run("list", real)
        assert "LTS block at 0xd9b58e: 805 records, 384 WTTs" in out, out[:200]
        new = os.path.join(t, "new.nct")
        run("shift", real, new)
        out = run("list", new)
        lines = [l for l in out.splitlines() if " wtt 1 " in l]
        assert len(lines) == 384 and "2026-11-17 00:00" in lines[0] and "event 29242" in lines[0], lines[0]
        assert max(l.split("-> ")[1][:16] for l in lines) == "2034-03-13 20:00", lines[-1]

        # plan
        plan = os.path.join(t, "plan.csv")
        def write_plan(*rows):
            with open(plan, "w") as f:
                f.write("week,event_id,race,note\n" + "".join(f"{w},{e},x,\n" for w, e in rows))
        write_plan(("2027-06-08", "78216"), ("2027-01-26", "34434"))
        run("plan", real, new, "--plan", plan)
        got = T.parse_records(bytearray(rr3_nct.crypt(open(new, "rb").read(), LIB)), 0xD9B58E)
        w = sorted((r["start"], r["end"], r["key"]) for r in got if r["sub"] == 2 and r["wtt"])
        start = 1794873600                                   # 2026-11-17 00:00 UTC
        assert [s for s, _e, _k in w] == [start + i * 604800 for i in range(384)]
        assert all(e - s == 604800 for s, e, _k in w) and len({k for *_x, k in w}) == 384
        sched = T.schedule()
        ev = {sched[k]["event_id"]: s for s, _e, k in w}
        utc = lambda day: int(datetime.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=T.UTC).timestamp())  # noqa: E731
        assert ev["78216"] == utc("2027-06-08") and ev["34434"] == utc("2027-01-26"), (ev["78216"], ev["34434"])
        assert ev["29242"] == start and ev["29243"] == start + 604800       # EA's order around the pins
        # cars
        run("cars", real, new, "--event", "82870", "--cars", "299,350,351,349,332")
        dn = bytearray(rr3_nct.crypt(open(new, "rb").read(), LIB))
        _at, pairs = T.tier_cars(dn, 82870)
        assert pairs == [(299, 7), (350, 3), (351, 3), (349, 3), (332, 3)], pairs
        assert len(dn) == 14461497 + 10 and T.find_block(dn)[0] == 0xD9B58E + 10
        run("cars", real, new, "--event", "82870", "--cars", "299,350,351")
        assert len(open(new, "rb").read()) == 14461497
        run("cars", real, new, "--event", "82870", "--cars", "299,299", ok=False)
        run("cars", real, new, "--event", "1", "--cars", "299", ok=False)

        for bad in ((("2027-06-09", "78216"),), (("2027-06-08", "1"),),
                    (("2027-06-08", "78216"), ("2027-06-08", "34434"))):
            write_plan(*bad)
            run("plan", real, new, "--plan", plan, ok=False)

        # lts (v4, #311): after `plan`, the other LTS move as rr3_wtt.py v2 moves them.
        planned = os.path.join(t, "planned.nct")
        write_plan()
        run("plan", real, planned, "--plan", plan)
        both = os.path.join(t, "both.nct")
        assert "295 plain LTS/TTC moved by 3904 days, 115 Seasons LTS by 2141 days" in run(
            "lts", planned, both, "--lts-version", "1")
        before = T.parse_records(bytearray(rr3_nct.crypt(open(planned, "rb").read(), LIB)), 0xD9B58E)
        after = T.parse_records(bytearray(rr3_nct.crypt(open(both, "rb").read(), LIB)), 0xD9B58E)
        import rr3_wtt as W
        kinds = {}
        for b, a in zip(before, after):
            if (b["sub"] == 2 and b["wtt"]) or b["sub"] == 1 or b["end"] == 0 or b["end"] > W.CUTOFF_LTS:
                want = 0
            elif b["sub"] == 0 and b["round"]:
                want = 2141 * 86400
            else:
                want = 3904 * 86400
            assert (a["start"] - b["start"], a["end"] - b["end"]) == (want, want), (b["key"], a["start"] - b["start"])
            kinds[want] = kinds.get(want, 0) + 1
        assert kinds == {0: 384 + 11, 3904 * 86400: 295, 2141 * 86400: 115}, kinds
        first = min(a["start"] for a, b in zip(after, before) if a["start"] - b["start"] == 3904 * 86400)
        assert first == utc("2026-11-17"), first
        assert "0 plain LTS/TTC moved" in run("lts", both, new)            # already moved: nothing twice
        a_bytes = rr3_nct.crypt(open(planned, "rb").read(), LIB)
        b_bytes = rr3_nct.crypt(open(both, "rb").read(), LIB)
        assert len(a_bytes) == len(b_bytes)
        assert sum(x != y for x, y in zip(a_bytes, b_bytes)) <= 8 * 410
        for bad in (["--lts-start", "2025-12-01"], ["--round-start", "2026-01-01"], ["--lts-start", "x"]):
            run("lts", planned, new, *bad, ok=False)

        # lts v7 (#574): whole weeks on Tuesdays 00:00 UTC
        week = 7 * 86400
        tue = utc("2026-11-17")
        assert T.nearest_tuesday(tue) == tue and T.nearest_tuesday(tue + 3 * 86400) == tue
        assert T.nearest_tuesday(tue + int(3.5 * 86400)) == tue + week         # half a week rounds up
        assert T.nearest_tuesday(tue - 3 * 86400) == tue
        assert T.tuesday_window(tue + 86400, tue + 2 * 86400) == (tue, tue + week)       # at least a week
        assert T.tuesday_window(tue + 4 * 86400, tue + 4 * 86400) == (tue + week, tue + week)  # a point stays one
        assert T.tuesday_window(tue - 86400, tue + 9 * 86400) == (tue, tue + week)          # Thu: back 2 days
        assert T.tuesday_window(tue - 86400, tue + 11 * 86400) == (tue, tue + 2 * week)     # Sat: on 3 days
        tues = os.path.join(t, "tues.nct")
        assert "then to Tuesdays" in run("lts", planned, tues)
        v7 = T.parse_records(bytearray(rr3_nct.crypt(open(tues, "rb").read(), LIB)), 0xD9B58E)
        n_moved = 0
        for b, v4, a in zip(before, after, v7):
            if (v4["start"], v4["end"]) == (b["start"], b["end"]):
                assert (a["start"], a["end"]) == (b["start"], b["end"]), b["key"]   # not moved in v4: same
                continue
            n_moved += 1
            assert (a["start"], a["end"]) == T.tuesday_window(v4["start"], v4["end"]), b["key"]
            for x in (a["start"], a["end"]):
                assert (x - T.TUESDAY0) % week == 0, b["key"]
            assert abs(a["start"] - v4["start"]) <= week // 2, b["key"]
            assert a["end"] == a["start"] if v4["end"] == v4["start"] else a["end"] - a["start"] >= week
        assert n_moved == 410, n_moved
        assert "0 plain LTS/TTC moved" in run("lts", tues, new)

        # open (v8, #651) on the served sequence (plan + lts v7)
        opened = os.path.join(t, "opened.nct")
        out = run("open", tues, opened)
        assert "183 plain LTS and 115 Seasons LTS open 2026-11-10 00:00 -> 2037-12-29 00:00" in out, out
        assert "10 already always live (F1 2023 group) kept" in out, out
        tb = rr3_nct.crypt(open(tues, "rb").read(), LIB)
        ob = rr3_nct.crypt(open(opened, "rb").read(), LIB)
        assert len(tb) == len(ob)
        pre = T.parse_records(bytearray(tb), 0xD9B58E)
        post = T.parse_records(bytearray(ob), 0xD9B58E)
        n_open = 0
        for b, a in zip(pre, post):
            if b["sub"] == 0 and b["always"] and b["end"] == 0:
                assert a == b, b["key"]                                     # F1 2023 group kept
            elif b["sub"] == 0:
                assert (a["start"], a["end"], a["always"]) == (utc("2026-11-10"), utc("2037-12-29"), 1), b["key"]
                n_open += 1
            else:
                assert a == b, b["key"]                                     # TTC, WTT, community
        assert n_open == 298, n_open
        assert sum(x != y for x, y in zip(tb, ob)) <= 9 * 298
        assert "0 plain LTS and 0 Seasons LTS open" in run("open", opened, new)
        assert open(new, "rb").read() == open(opened, "rb").read()
        assert "0 plain LTS/TTC moved by 3904 days, 0 Seasons LTS" in run("lts", opened, new)

        # close (v9, #544): the iOS file, series with no iOS art back on EA's dates
        closed = os.path.join(t, "closed.nct")
        out = run("close", opened, closed, "--orig", real)
        assert "170 LTS put back on EA's dates (closed), 1 already as EA's; 171 listed" in out, out
        keys = T.read_index_table(T.NO_ART)
        assert len(keys) == 171
        ea = {r["key"]: r for r in T.parse_records(bytearray(rr3_nct.crypt(open(real, "rb").read(), LIB)), 0xD9B58E)}
        cb = rr3_nct.crypt(open(closed, "rb").read(), LIB)
        assert len(cb) == len(ob) and sum(x != y for x, y in zip(ob, cb)) <= 9 * 171
        for b, a in zip(post, T.parse_records(bytearray(cb), 0xD9B58E)):
            if b["key"] in keys:
                e = ea[b["key"]]
                assert (a["start"], a["end"], a["always"]) == (e["start"], e["end"], e["always"]), b["key"]
            else:
                assert a == b, b["key"]
        assert "0 LTS put back on EA's dates (closed), 171 already as EA's" in run("close", closed, new, "--orig", real)
        assert open(new, "rb").read() == open(closed, "rb").read()
        bad = os.path.join(t, "bad.csv")
        open(bad, "w").write("# x\nlts_index\n114\n99999\n")
        run("close", opened, new, "--orig", real, "--table", bad, ok=False)
    print("ok: rr3_wtt_dates.py")


if __name__ == "__main__":
    main()
