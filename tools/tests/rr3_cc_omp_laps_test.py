#!/usr/bin/env python3
"""Checks the OMP lap times of tools/rr3_cc_server.py v5.95 (issue #638
S1) with made-up data (no game, no network): MP's --laps-file lines
(rr3_mp_server.py v0.31) joined to a settled match.
- OmpLaps.laps(): a 54 with a best lap ends a lap; first lap and a lower
  best = "best" (exact), an equal or higher best = "gap" (time between two
  54s at MP); the race start 54 (best 0) and repeated lap counts are
  skipped; the own 14's race time adds a missing last lap or replaces the
  one estimated lap ("total"); at most the race's laps; best_lap_ms = the
  14's best (else the last 54's); nothing usable = None;
- poll(): reads only what was appended (a half-written line waits), from
  the start again when the file got shorter; a bad line is counted and
  skipped; rooms older than 3 h are dropped;
- find(): the room with exactly the match's member ids and the launch
  nearest after its start, within 2 min before / 30 min after;
- settle: the record's player rows get best_lap_ms, laps_ms, laps_how;
  a guest or a player MP has no lines for gets none; the log line says
  "laps for N player(s)"; a wrong roster or launch window joins nothing;
  --mp-laps off (path None) joins nothing; the public API shows none of it.

Usage: python3 tools/tests/rr3_cc_omp_laps_test.py
"""
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402

T0 = 1_800_000_000
NONE = server.OMP_LAPS_NONE
L = server.OmpLaps.laps


def r54(t, laps, best):
    return {"msg": 54, "t": t, "laps": laps, "best_ms": best}


def r14(t, race, best):
    return {"msg": 14, "t": t, "race_ms": race, "best_ms": best}


def line(room, launch, members, member, x):
    return json.dumps(dict(room=room, launch=launch, members=members, member=member, slot=0, **x)) + "\n"


def start(week, rows, slot=0):
    return struct.pack("<8I", 7469, 0, 0, week, 0, 1, slot, len(rows)) + b"".join(
        struct.pack("<2I", v, c) for v, c in rows)


def finished(week, results, slot=0):
    rows = b"".join(struct.pack("<4I", *r) for r in results)
    return (struct.pack("<8I", 7469, 0, 0, week, 0, 1, slot, 483) + struct.pack("<4f", 1, 2, 3, 4)
            + struct.pack("<I", len(results)) + rows + struct.pack("<2I", 0, 0))


def laps_checks():
    # 3 laps: lap 1 exact, lap 2 slower (gap), lap 3 a new best (exact); the 14 replaces the one gap
    rows = [r54(1000, -1, 0), r54(61000, 0, 60000), r54(61050, 0, 60000),      # resent count skipped
            r54(123000, 1, 60000), r54(181500, 2, 58400), r14(181600, 180300, 58400)]
    assert L(rows, 3) == {"best_lap_ms": 58400, "laps_ms": [60000, 61900, 58400],
                          "laps_how": ["best", "total", "best"]}, L(rows, 3)
    # without the 14: the gap stays an estimate
    assert L(rows[:5], 3) == {"best_lap_ms": 58400, "laps_ms": [60000, 62000, 58400],
                              "laps_how": ["best", "gap", "best"]}, L(rows[:5], 3)
    # the last 54 missing: the 14 adds the last lap from the total
    got = L([r54(61000, 0, 60000), r14(125000, 123500, 60000)], 2)
    assert got == {"best_lap_ms": 60000, "laps_ms": [60000, 63500], "laps_how": ["best", "total"]}, got
    # two gaps: the total can't tell them apart, both stay estimates; more 54s than laps: cut
    rows = [r54(60000, 0, 60000), r54(121000, 1, 60000), r54(182500, 2, 60000), r54(240000, 3, 57000)]
    got = L(rows + [r14(182600, 182000, 60000)], 3)
    assert got["laps_ms"] == [60000, 61000, 61500] and got["laps_how"] == ["best", "gap", "gap"], got
    # a quitter (14 with no time) and nothing else: None; only a best lap: kept
    assert L([r54(0, -1, 0), r14(5, NONE, NONE)], 3) is None
    assert L([r14(5, 200000, 61000)], 3) == {"best_lap_ms": 61000, "laps_ms": [], "laps_how": []}


def noshow_checks(d, cfg, log):
    """v6.30 (#891): a member with an MP "noshow" line (rr3_mp_server.py v0.37 grid timeout) is settled as
    "noshow", placed last, whatever the phones said (left); its line has no launch, the others' do; a room
    with noshow lines only is still found (by its first line's time)."""
    A, B, C = 1000, 1001, 2001
    path = os.path.join(d, "noshow.jsonl")
    t1 = T0 + 9000
    launch = (t1 + 45) * 1000
    with open(path, "w") as f:
        f.write(line("n1", None, [A, B, C], C, {"msg": "noshow", "why": "not loaded after 30 s", "t": launch - 10}))
        f.write(line("n1", launch, [A, B, C], A, r54(launch + 61000, 0, 60000)))
    server.OMP_LAPS[0] = server.OmpLaps(path, log.append)
    store = server.OmpStore(None, None, b"k" * 32, log=log.append)
    server.start_match_reply(cfg, start(9, [(A, 201), (B, 202), (C, 203)]), t1, store=store, member=A)
    rows = [(A, 1, 180300, 0), (B, 2, NONE, 0), (C, 2, NONE, 0)]     # B quit; C as the phones see it: left
    server.finished_match_reply(cfg, finished(9, rows), t1 + 230, store=store, member=A)
    _o, info = server.finished_match_reply(cfg, finished(9, rows, slot=1), t1 + 231, store=store, member=B)
    store.settle_due(t1 + 900)
    rec = store.records[-1]
    assert [(p["member"], p["status"]) for p in rec["players"]] == [(A, "finished"), (B, "left"), (C, "noshow")], rec
    assert server.omp_starters(rec) == rec["players"][:2] and server.omp_forfeit(rec) is rec["players"][0]
    assert any("2001 3 noshow (never loaded, dropped by MP)" in x for x in log), log[-3:]
    # only a noshow line (no launch yet): still found
    ol = server.OmpLaps(path)
    with open(path, "w") as f:
        f.write(line("n2", None, [A, B], B, {"msg": "noshow", "why": "dropped before the launch", "t": (t1 + 50) * 1000}))
    ol.poll(t1)
    assert ol.noshows({"started": t1}, [{"member": A}, {"member": B}], t1) == {B}
    assert server.OmpLaps(None).noshows({"started": t1}, [{"member": A}], t1) == set()


def main():
    laps_checks()
    d = tempfile.mkdtemp()
    path = os.path.join(d, "mp-laps.jsonl")
    log = []
    ol = server.OmpLaps(path, log.append)
    A, B, C = 1000, 1001, 2001

    # poll: appended lines only; half a line waits; bad lines counted; a shorter file restarts
    launch = (T0 + 40) * 1000
    with open(path, "w") as f:
        f.write(line("r1", launch, [A, B], A, r54(launch + 61000, 0, 60000)) + "not json\n")
        f.write(line("r1", launch, [A, B], A, r54(launch + 123000, 1, 60000))[:20])
    ol.poll(T0)
    assert len(ol.rooms["r1"]["players"][A]) == 1 and ol.bad == 1, (ol.rooms, ol.bad)
    with open(path, "a") as f:
        f.write(line("r1", launch, [A, B], A, r54(launch + 123000, 1, 60000))[20:])
        f.write(line("r1", launch, [A, B], A, r14(launch + 181700, 180300, 58400)))
        f.write(line("r1", launch, [A, B], A, r54(launch + 181500, 2, 58400)))
        f.write(line("r1", launch, [A, B], B, r54(launch + 65000, 0, 64000)))
        f.write(line("old", (T0 - 4 * 3600) * 1000, [A, B], A, r54(0, 0, 1)))
        f.write(line("other", launch, [A, C], A, r54(launch + 1, 0, 1)))
    ol.poll(T0)
    assert len(ol.rooms["r1"]["players"][A]) == 4 and "old" not in ol.rooms, ol.rooms
    shorter = server.OmpLaps(path)
    shorter.pos = 10 ** 9
    shorter.poll(T0)
    assert "r1" in shorter.rooms

    # find: exact roster, launch window
    assert ol.find([B, A], T0) is ol.rooms["r1"]
    assert ol.find([A], T0) is None and ol.find([A, B], T0 + 40 + 121) is None
    assert ol.find([A, B], T0 + 40 - 1801) is None

    # settle joins: A gets 3 laps, B 1 lap (no 14), a guest nothing
    cfg = {"races": [{"track": 24, "laps": 3}] * 3, "seconds": 604800, "period": 300}
    server.OMP_LAPS[0] = ol
    store = server.OmpStore(None, None, b"k" * 32, log=log.append)
    guest = server.GUEST_VALUE + 1
    server.start_match_reply(cfg, start(7, [(A, 201), (B, 202), (guest, 203)]), T0, store=store, member=A)
    m = next(iter(store.open.values()))
    m["laps"] = 3
    server.finished_match_reply(cfg, finished(7, [(A, 1, 180300, 0), (B, 0, NONE, 0), (guest, 0, NONE, 0)]),
                                T0 + 200, store=store, member=A)
    server.finished_match_reply(cfg, finished(7, [(A, 1, 180300, 0), (B, 1, 190000, 0), (guest, 0, NONE, 0)],
                                              slot=1), T0 + 210, store=store, member=B)
    _out, info = server.finished_match_reply(cfg, finished(7, [(A, 1, 180300, 0), (B, 1, 190000, 0),
                                                               (guest, 1, 200000, 0)], slot=2),
                                             T0 + 220, store=store, member=None)
    assert "laps for 2 player(s)" in info, info
    rec = store.records[-1]
    by = {p["member"]: p for p in rec["players"]}
    assert (by[A]["best_lap_ms"], by[A]["laps_ms"], by[A]["laps_how"]) == (
        58400, [60000, 61900, 58400], ["best", "total", "best"]), by[A]
    assert by[B]["laps_ms"] == [64000] and by[B]["best_lap_ms"] == 64000, by[B]
    assert "laps_ms" not in by[0], by[0]
    # public API: no lap fields yet
    friends = server.Friends(os.path.join(d, "s.json"), os.path.join(d, "f.json"))
    times = server.Times(os.path.join(d, "t.json"), None, "PRR", True, server_key=b"k" * 32,
                         members_path=os.path.join(d, "m.json"))
    st, _h, race, _i = server.web_answer("GET", f"/prr/api/match/{rec['id']}", {}, {}, b"", "9.9.9.9", times,
                                         friends, T0 + 300, store=store)
    assert st == 200 and not {"best_lap_ms", "laps_ms", "laps_how"} & set().union(*race["players"]), race

    # no join: another roster's room, or off
    for laps_obj in (ol, server.OmpLaps(None)):
        server.OMP_LAPS[0] = laps_obj
        server.start_match_reply(cfg, start(8, [(A, 201), (C, 202)]), T0 + 5000, store=store, member=A)
        _o, info = server.finished_match_reply(cfg, finished(8, [(A, 1, 1, 0), (C, 1, 2, 0)]), T0 + 5100,
                                               store=store, member=A)
        _o, info = server.finished_match_reply(cfg, finished(8, [(A, 1, 1, 0), (C, 1, 2, 0)], slot=1),
                                               T0 + 5101, store=store, member=C)
        assert "laps for" not in info and "laps_ms" not in str(store.records[-1]), info
    noshow_checks(d, cfg, log)
    print("rr3_cc_omp_laps_test: all checks passed")


if __name__ == "__main__":
    main()
