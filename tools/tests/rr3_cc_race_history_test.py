#!/usr/bin/env python3
"""Checks --race-history of tools/rr3_cc_server.py v5.93 (issue #638 S2)
with made-up data (no game, no network):
- every 10451 record is written, every mode (not only Time Trial), with
  its arrival time, member id, n / i (place in the upload) and all fields
  (pr rounded to 2, stats to 3 decimals); records the Time Trial filters
  drop (Race Selector event 18130, a car not in the list) are kept too;
- no player key or phone id in a line;
- a record already kept for that member (event, mode, time, car, f7, f8)
  is a re-send: not written again, the log says "re-sent"; another
  member's equal record is written;
- --skip-queued: the skipped upload is written with "skipped": true;
- a phone without a member (no ids) writes nothing;
- restart: the file reloads, a bad line is skipped (v6.18, #833: logged
  with its first bytes), re-sends are still caught; path None (off)
  writes nothing. Start timing, whole-line writes and the ghost check:
  tests/rr3_cc_start_test.py;
- v7.04: at most day_max (--race-history-day-max) lines per member per
  UTC day: the rest are not written ("N past today's cap of M"), another
  member and the next day are not affected; 0 = no cap.

Usage: python3 tools/tests/rr3_cc_race_history_test.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

EV, CAR = 82870, 483
LOG = []


def request(android_id, *subs):
    """A made-up sync request (as tests/rr3_cc_leaderboard_test.py)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id, "", "", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def upload(*recs):
    """10451 with records (event, mode, time ms, car, f7, f8)."""
    return 10451, blob.u32(len(recs)) + b"".join(
        blob.RACE_RECORD.pack(7469, ev, mode, 64, 90, 0, ms, f7, f8, car, 90, 512.3456, 0, 1.23456, 2, 3, 4)
        for ev, mode, ms, car, f7, f8 in recs)


def lines(path):
    with open(path) as f:
        return [json.loads(x) for x in f if x.strip()]


def main():
    d = tempfile.mkdtemp()
    path = os.path.join(d, "history.jsonl")
    key = server.load_server_key(os.path.join(d, "server.key"))
    times = server.Times(os.path.join(d, "times.json"), None, "PRR", True, server_key=key,
                         members_path=os.path.join(d, "members.json"), cars=frozenset([CAR]))
    server.RACE_HISTORY[0] = hist = server.RaceHistory(path, LOG.append)
    a, b = "a" * 16, "b" * 16

    # every mode, the filters' drops too
    recs = [(EV, blob.MODE_TIME_TRIAL, 50000, CAR, 82, 100), (EV, 5, 123456, CAR, 82, 3),
            (18130, blob.MODE_TIME_TRIAL, 40000, CAR, 0, 0),
            (EV, blob.MODE_TIME_TRIAL, 45000, 999, 0, 0)]
    _, log = server.answer_for(request(a, upload(*recs)), times)
    assert "(history 4)" in log, log
    got = lines(path)
    member = times.member_id(server.player_key(blob.unwrap(request(a))[0], key))
    assert [(x["event"], x["mode"], x["time_ms"], x["car"], x["i"], x["n"], x["member"]) for x in got] == [
        (r[0], r[1], r[2], r[3], i, 4, member) for i, r in enumerate(recs)], got
    x = got[0]
    assert set(x) == {"t", "member", "n", "i", "build", "event", "mode", "f3", "f4", "f5", "time_ms", "f7", "f8",
                      "car", "f10", "pr", "stats"}, x
    assert (x["build"], x["f3"], x["f4"], x["f5"], x["f7"], x["f8"], x["f10"], x["pr"]) == \
        (7469, 64, 90, 0, 82, 100, 90, 512.35), x
    assert x["stats"] == [0.0, 1.235, 2.0, 3.0, 4.0] and abs(x["t"] - time.time()) < 60, x
    assert a not in open(path).read() and "a:" not in open(path).read()       # no phone id, no player key

    # a re-send is not written again; another member's equal record is
    _, log = server.answer_for(request(a, upload(recs[0], (EV, 5, 120000, CAR, 82, 3))), times)
    assert "(history 1, 1 re-sent)" in log and len(lines(path)) == 5, log
    _, log = server.answer_for(request(b, upload(recs[0])), times)
    assert "(history 1)" in log and len(lines(path)) == 6, log

    # --skip-queued: kept, marked
    times.skip_queued = True
    c = "c" * 16
    _, log = server.answer_for(request(c, upload((EV, 13, 60000, CAR, 0, 0), (EV, 13, 59000, CAR, 0, 0))), times)
    assert "skipped 2 queued" in log and "(history 2)" in log, log
    assert [x.get("skipped") for x in lines(path)[-2:]] == [True, True]
    times.skip_queued = False

    # no member (no ids): nothing
    n = len(lines(path))
    server.answer_for(request("", upload((EV, 13, 1000, CAR, 0, 0))), times)
    assert len(lines(path)) == n

    # restart: reload, a bad line skipped, re-sends still caught
    with open(path, "a") as f:
        f.write("not json\n")
    server.RACE_HISTORY[0] = again = server.RaceHistory(path, LOG.append)
    assert again.lines == n and any("line" in m and "skipped" in m and "'not json'" in m for m in LOG), LOG
    _, log = server.answer_for(request(a, upload(recs[1])), times)
    assert "1 re-sent" in log and "(history 0" in log, log
    assert hist.recent[member] == again.recent[member]

    # off
    server.RACE_HISTORY[0] = off = server.RaceHistory(None)
    assert off.add([blob.race_history(upload(recs[0])[1])[0]], member) == (0, 0, 0)
    _, log = server.answer_for(request(a, upload((EV, 13, 1, CAR, 0, 0))), times)
    assert "history" not in log, log

    # v7.04: the per-member day cap
    capped = os.path.join(d, "capped.jsonl")
    server.RACE_HISTORY[0] = cap = server.RaceHistory(capped, LOG.append, day_max=3)
    five = [blob.race_history(upload((EV, 13, 70000 + i, CAR, 0, 0))[1])[0] for i in range(5)]
    day0 = 20000 * 86400 + 3600
    assert cap.add(five[:2], 7, now=day0) == (2, 0, 0)
    assert cap.add(five[2:], 7, now=day0 + 60) == (1, 0, 2), "3 a day: one more, two past it"
    assert cap.add(five[:1], 7, now=day0 + 120) == (0, 1, 0), "a re-send is still a re-send"
    assert cap.add(five[3:], 8, now=day0 + 120) == (2, 0, 0), "another member has its own count"
    assert cap.add(five[3:], 7, now=day0 + 86400) == (2, 0, 0), "the next UTC day starts again"
    assert len(lines(capped)) == 7
    _, log = server.answer_for(request("e" * 16, upload(*[(EV, 13, 80000 + i, CAR, 0, 0) for i in range(4)])), times)
    assert "(history 3, 1 past today's cap of 3)" in log, log
    nocap = server.RaceHistory(os.path.join(d, "nocap.jsonl"), LOG.append, day_max=0)
    assert nocap.add(five, 7, now=day0) == (5, 0, 0)
    assert server.RaceHistory(None).day_max == server.RACE_HISTORY_DAY_MAX == 500
    print("rr3_cc_race_history_test: all checks passed")


if __name__ == "__main__":
    main()
