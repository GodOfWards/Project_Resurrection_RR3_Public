#!/usr/bin/env python3
"""Checks the leaderboard answers of tools/rr3_cc_server.py v5.30 (issue
#200) with made-up requests (no game, no HTTP):
- an event with no stored time gets a 10477 answer with 0 rows (no fake
  rivals) and player row -1;
- a request with two 10477 (events A and B) and two 10484 gets four
  answers, each for its own event: A's rows for A, B's rows for B, and
  each 10484 one band ALL at TOP 100% with that event's entry count + 1;
- a competition 10484 (first word 5, WTT; v5.76, #193) gets the 8 bands
  of ttc_rewards_primary_640, TOP 0.1% ... TOP 100%, best first: rank
  cutoff ceil(percent x entries / 100), at least 1, and the lap time at
  that rank (the last one with fewer entries); checked for 0, 1, 2, 10 and
  2000 entries; a normal Time Trial 10484 keeps the one ALL band;
- --rivals is accepted and changes nothing;
- 10781 (prize-winner list, v5.39 --prize-test, #193): not answered
  without the option or for another member; for the listed member the
  reply is u32 count + the event ids; `all` answers every member, a
  member's own entry wins over `all`; bad --prize-test values are refused;
- 10781 from the prize table (v5.76 --prize-events, #193): lists only the
  WTTs that ended within --prize-days and that the player has a time in,
  each once per member (a second start gets an empty list; the record is
  kept in --prize-sent and read back after a restart); a WTT not ended,
  ended too long ago or not raced is not listed; no member = no answer;
  --prize-test still wins for its member; a changed table is read again;
  a missing table stops the server at start;
- v5.45 (issue #143 item 5): with a car list, a 10451 result with a car
  not in it, a time of 0 or over 30 min, or a NaN/infinite PR is refused
  (and logged); rows from such entries are not served in 10477, 10516,
  10419 or 10486 and mail no one; at start the times file's bad entries
  (also missing fields or wrong types) move to <times>.rejected.json,
  after a backup of the file, and good ones stay; --cars is read at start
  (missing file = warning, bad file = exit).
- v6.19 (#811): the sync log line lists each 10477 / 10484 with its
  event id, "comp" for a competition, a 10477's two ignored words and the
  rows or bands sent; a payload too short is logged with its size.
It does not show the boards in game; #259 holds those checks.

Usage: python3 tools/tests/rr3_cc_leaderboard_test.py
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change
EV_A, EV_B, EMPTY = 82870, 82877, 29242


CAR = 483
A = "aaaaaaaaaaaaaaaa"


def request(*subs):
    """A made-up sync request (as tests/rr3_cc_selector_test.py)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", A,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def history(*events, car=CAR, time_ms=50000, pr=50.0):
    return 10451, blob.u32(len(events)) + b"".join(
        blob.RACE_RECORD.pack(7469, ev, blob.MODE_TIME_TRIAL, 0, 0, 0, time_ms,
                              0, 0, car, 0, pr, 0, 0, 0, 0, 0) for ev in events)


def check_client_values():
    """v5.45: car list, time cap, PR, stored entries at start."""
    import json
    d = tempfile.mkdtemp()
    key = server.load_server_key(os.path.join(d, "server.key"))
    cars = frozenset([CAR, 2])
    path = os.path.join(d, "times.json")
    good = dict(name="g", time_ms=51000, car=CAR, pr=50.0, date="2026-11-03")
    stored = {str(EV_A): {"h:good": good,
                          "h:car": dict(good, car=999),          # not in the car list
                          "h:neg": dict(good, car=-1),
                          "h:nan": dict(good, pr=float("nan")),
                          "h:long": dict(good, time_ms=server.TIME_MAX_MS + 1),
                          "h:zero": dict(good, time_ms=0),
                          "h:str": dict(good, car="483"),         # wrong type
                          "h:miss": {"name": "m", "car": CAR}},   # fields missing
              str(EV_B): "junk"}
    with open(path, "w") as f:
        json.dump(stored, f)
    original = open(path).read()
    times = server.Times(path, None, "PRR", True, server_key=key,
                         members_path=os.path.join(d, "members.json"), cars=cars)
    assert times.data == {str(EV_A): {"h:good": good}}, times.data
    assert open(path + ".bak-v" + server.VERSION).read() == original
    rejected = json.load(open(path + ".rejected.json"))
    assert sorted(r["key"] or "-" for r in rejected) == ["-", "h:car", "h:long", "h:miss", "h:nan",
                                                          "h:neg", "h:str", "h:zero"], rejected
    assert json.load(open(path)) == times.data            # file rewritten without them
    # a second start finds nothing: no new backup, nothing added
    os.remove(path + ".bak-v" + server.VERSION)
    server.Times(path, None, "PRR", True, server_key=key, cars=cars)
    assert not os.path.exists(path + ".bak-v" + server.VERSION)
    assert len(json.load(open(path + ".rejected.json"))) == 8

    # new results: refused when bad, stored when good
    for kw, why in ((dict(car=999), "not in the car list"), (dict(time_ms=0), "time 0"),
                    (dict(time_ms=server.TIME_MAX_MS + 1), "time"), (dict(pr=float("inf")), "PR"),
                    (dict(pr=float("nan")), "PR")):
        _, log = server.answer_for(request(history(EV_B, **kw)), times)
        assert "refused 1 result(s)" in log and why in log and "stored" not in log, (kw, log)
        assert str(EV_B) not in times.data, (kw, times.data)
    _, log = server.answer_for(request(history(EV_B, car=2, time_ms=server.TIME_MAX_MS)), times)
    assert "stored 1 new best" in log and "refused" not in log, log

    # an entry that turns bad while running (car list changed) is not served
    times.data[str(EV_A)]["h:late"] = dict(good, car=999, time_ms=40000)
    reply, _ = server.answer_for(request(leaderboard(EV_A)), times)
    assert "Racer h:late" not in rows_of(payloads(reply)[0])[2]
    # 10516, 10419 and 10486 build their rows from Times.rows, as 10477 does
    assert [r["key"] for r in times.rows(EV_A, None)[0]] == ["h:good"]

    # without a car list (as before v5.45) any car >= 0 passes; times still checked
    assert server.valid_result(999, 50.0, 1000) and not server.valid_result(999, 50.0, 1000, cars)
    assert not server.valid_result(CAR, 50.0, 0) and not server.valid_result(CAR, 50.0, True)
    assert not server.valid_result(True, 50.0) and not server.valid_result(CAR, float("-inf"))

    # load_cars and the command line
    csv_path = os.path.join(d, "cars.csv")
    with open(csv_path, "w") as f:
        f.write("car_id,name\n2,a\n483,b\n")
    assert server.load_cars(csv_path) == cars
    with open(os.path.join(d, "bad.csv"), "w") as f:
        f.write("id,name\n2,a\n")
    r = subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_cc_server.py"), "--answer",
                        "--cars", os.path.join(d, "bad.csv"), "--port", "0"],
                       capture_output=True, text=True, timeout=20)
    assert r.returncode != 0 and "--cars" in r.stderr, r.stderr
    real = server.load_cars(os.path.join(HERE, "..", "..", "tables", "car-index.csv"))
    assert len(real) == 540 and CAR in real, len(real)


def leaderboard(event):
    return 10477, blob.u32(0, 1, event, 1, 1, 0, 0)


def groups(event, first=0):
    return 10484, blob.u32(first, 1, event, 0xFFFFFFFF)


def rows_of(payload):
    """(player row, total, names) of a 10477 answer."""
    me, _best, total, n = struct.unpack_from("<iIII", payload, 0)
    i, names = 16, []
    for _ in range(n):
        ln = struct.unpack_from("<I", payload, i)[0]
        names.append(payload[i + 4:i + 4 + ln].decode())
        # skip the rest of the row: u32 i18, s2, s3, u32 0, s4, s5, u32 car, f32, s6, u32 i84, i88, 0, i80
        i += 4 + ln + 4
        for k in range(2):
            i += 4 + struct.unpack_from("<I", payload, i)[0]
        i += 4
        for k in range(2):
            i += 4 + struct.unpack_from("<I", payload, i)[0]
        i += 8
        i += 4 + struct.unpack_from("<I", payload, i)[0]
        i += 16
    assert i == len(payload), (i, len(payload))
    return me, total, names


def band_of(payload):
    a, b, n = struct.unpack_from("<3I", payload, 0)
    ln = struct.unpack_from("<I", payload, 12)[0]
    name = payload[16:16 + ln].decode()
    pct, cut, cut2 = struct.unpack_from("<fII", payload, 16 + ln)
    assert (a, b, n) == (0, 0, 1) and 16 + ln + 12 == len(payload)
    return name, pct, cut, cut2


def bands_of(payload):
    """[(name, percent, rank cutoff, lap cutoff)] of a competition 10484 answer."""
    a, b, n = struct.unpack_from("<3I", payload, 0)
    assert (a, b) == (0, 0)
    i, out = 12, []
    for _ in range(n):
        ln = struct.unpack_from("<I", payload, i)[0]
        name = payload[i + 4:i + 4 + ln].decode()
        pct, cut, cut2 = struct.unpack_from("<fII", payload, i + 4 + ln)
        out.append((name, round(pct, 1), cut, cut2))
        i += 4 + ln + 12
    assert i == len(payload), (i, len(payload))
    return out


NAMES = ["TOP 0.1%", "TOP 1.5%", "TOP 5%", "TOP 10%", "TOP 25%", "TOP 50%", "TOP 75%", "TOP 100%"]


def check_bands():
    pcts = [0.1, 1.5, 5.0, 10.0, 25.0, 50.0, 75.0, 100.0]
    b = server.competition_bands([])
    assert [x[0] for x in b] == NAMES and [round(x[1], 1) for x in b] == pcts, b
    assert [x[2:] for x in b] == [(1, 0)] * 8, b
    assert [x[2:] for x in server.competition_bands([50000])] == [(1, 50000)] * 8
    two = server.competition_bands([50000, 51000])
    assert [x[2] for x in two] == [1, 1, 1, 1, 1, 1, 2, 2] and [x[3] for x in two][-2:] == [51000, 51000], two
    ten = server.competition_bands([50000 + i for i in range(10)])
    assert [x[2] for x in ten] == [1, 1, 1, 1, 3, 5, 8, 10], ten
    assert [x[3] for x in ten] == [50000, 50000, 50000, 50000, 50002, 50004, 50007, 50009], ten
    big = server.competition_bands(list(range(2000)))
    assert [x[2] for x in big] == [2, 30, 100, 200, 500, 1000, 1500, 2000], big


def check_prize_table(times, me, d):
    import csv
    import time as _t
    now = int(_t.time())
    table = os.path.join(d, "prize-events.csv")

    def write(rows):
        with open(table, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["event_id", "start", "end", "start_utc", "end_utc", "lts_index"])
            for ev, end in rows:
                w.writerow([ev, end - 7 * 86400, end, "", "", 1])
    # v5.87 (#606): only a time set during the WTT's week earns its gold: mine on A was set 3 days ago
    for k, e in times.data.get(str(EV_A), {}).items():
        e["t"] = now - 3 * 86400
    # A (raced, ended 1 day ago), B (not raced by me, ended), EMPTY (raced by no one), C not ended
    write([(EV_A, now - 86400), (EV_B, now - 3600), (EMPTY, now - 86400), (12345, now + 86400)])
    sent = os.path.join(d, "prize-sent.json")
    server.PRIZES[0] = server.PrizeList(table, sent, 14)
    prize = (10781, b"")
    reply, log = server.answer_for(request(prize), times)
    assert payloads(reply) == [blob.u32(1, EV_A)], (payloads(reply), log)
    reply, log = server.answer_for(request(prize), times)            # once per member
    assert payloads(reply) == [blob.u32(0)] and "already sent" in log, (payloads(reply), log)
    server.PRIZES[0] = server.PrizeList(table, sent, 14)             # after a restart
    reply, _ = server.answer_for(request(prize), times)
    assert payloads(reply) == [blob.u32(0)], payloads(reply)
    # ended too long ago: not listed (fresh record)
    os.remove(sent)
    write([(EV_A, now - 15 * 86400)])
    os.utime(table, (now + 5, now + 5))
    server.PRIZES[0] = server.PrizeList(table, sent, 14)
    reply, _ = server.answer_for(request(prize), times)
    assert payloads(reply) == [blob.u32(0)], payloads(reply)
    # a changed table is read again (ended 2 days ago now)
    write([(EV_A, now - 2 * 86400)])
    os.utime(table, (now + 10, now + 10))
    reply, log = server.answer_for(request(prize), times)
    assert payloads(reply) == [blob.u32(1, EV_A)] and "prize table" in log, (payloads(reply), log)
    # no member: not answered
    r, info = server.PRIZES[0].reply(0, None, times, now)
    assert r is None and "no member" in info, info
    # --prize-test still wins for its member
    server.PRIZE_TEST.update({me: [7]})
    reply, _ = server.answer_for(request(prize), times)
    assert payloads(reply) == [blob.u32(1, 7)], payloads(reply)
    server.PRIZE_TEST.clear()
    server.PRIZES[0] = None
    # a missing table stops the server at start
    r = subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_cc_server.py"),
                        "--times", os.path.join(d, "t2.json"), "--prize-events", os.path.join(d, "nope.csv")],
                       capture_output=True, text=True, timeout=20)
    assert r.returncode != 0 and "--prize-events" in (r.stderr + r.stdout), r.stderr


def main():
    check_bands()
    d = tempfile.mkdtemp()
    key = server.load_server_key(os.path.join(d, "server.key"))
    times = server.Times(os.path.join(d, "times.json"), None, "PRR", True, server_key=key,
                         members_path=os.path.join(d, "members.json"))
    assert not hasattr(server, "TEST_ROWS") and not hasattr(server, "TEST_GROUPS")

    # empty event: 0 rows
    reply, _ = server.answer_for(request(leaderboard(EMPTY), groups(EMPTY)), times)
    lb, gr = payloads(reply)
    assert rows_of(lb) == (-1, 0, []), rows_of(lb)
    assert band_of(gr) == ("ALL", 100.0, 1, 0), band_of(gr)

    # one player's result on A, then two more players on A and one on B
    server.answer_for(request(history(EV_A)), times)
    times.data.setdefault(str(EV_A), {})["h:x"] = dict(name="x", time_ms=51000, car=CAR, pr=50.0, date="2026-11-03")
    times.data[str(EV_A)]["h:y"] = dict(name="y", time_ms=52000, car=CAR, pr=50.0, date="2026-11-03")
    times.data.setdefault(str(EV_B), {})["h:z"] = dict(name="z", time_ms=60000, car=CAR, pr=50.0, date="2026-11-03")

    reply, log = server.answer_for(request(leaderboard(EV_A), leaderboard(EV_B),
                                           groups(EV_A), groups(EV_B, first=5)), times)
    a, b, ga, gb = payloads(reply)
    me_a, total_a, names_a = rows_of(a)
    me_b, total_b, names_b = rows_of(b)
    assert (me_a, total_a, len(names_a)) == (0, 3, 3), rows_of(a)
    assert names_a[1:] == ["Racer h:x", "Racer h:y"], names_a       # sorted by time
    assert (me_b, total_b, names_b) == (-1, 1, ["Racer h:z"]), rows_of(b)
    assert band_of(ga) == ("ALL", 100.0, 4, 0), band_of(ga)
    assert bands_of(gb) == [(n, p, 1, 60000) for n, p in zip(NAMES, [0.1, 1.5, 5.0, 10.0, 25.0, 50.0, 75.0, 100.0])], \
        bands_of(gb)                                                # competition (v5.76): 8 bands
    assert not any("Driver" in n for n in names_a + names_b)
    # v6.19 (#811): the log line names each board's event, comp flag, a/b and what was sent
    assert (f"(boards: 10477 {EV_A} 1/1: 3 of 3 row(s); 10477 {EV_B} 1/1: 1 of 1 row(s); "
            f"10484 {EV_A}: 1 band(s); 10484 {EV_B} comp: 8 band(s))") in log, log
    _, log = server.answer_for(request((10477, blob.u32(5, 1, EMPTY, 21, 0, 0, 0))), times)
    assert f"(boards: 10477 {EMPTY} comp 21/0: 0 of 0 row(s))" in log, log
    assert server.board_note(10477, b"\x05\x00", "x") == "10477 ? (2 bytes): x"

    # 10781: prize-winner list only with --prize-test, only for that member
    prize = (10781, b"")
    reply, log = server.answer_for(request(prize), times)
    assert reply is None and "10781" in log, log
    me = times.members[next(k for k in times.data[str(EV_A)] if not k.startswith("h:x") and k not in ("h:y",))]
    server.PRIZE_TEST.update({me + 1: [99]})
    reply, log = server.answer_for(request(prize), times)
    assert reply is None and "not answered" in log, log
    server.PRIZE_TEST.update({me: [82870, 82877]})
    reply, log = server.answer_for(request(prize), times)
    assert payloads(reply) == [blob.u32(2, 82870, 82877)], payloads(reply)
    server.PRIZE_TEST.clear()
    server.PRIZE_TEST.update({"all": [82870]})
    reply, _ = server.answer_for(request(prize), times)
    assert payloads(reply) == [blob.u32(1, 82870)], payloads(reply)
    server.PRIZE_TEST.update({me: []})                     # own entry wins over all
    reply, _ = server.answer_for(request(prize), times)
    assert payloads(reply) == [blob.u32(0)], payloads(reply)
    server.PRIZE_TEST.clear()
    check_prize_table(times, me, d)
    assert server.parse_prize_test(["1001:82870", "1000:1,2", "ALL:5"]) == {1001: [82870], 1000: [1, 2], "all": [5]}
    for bad in (["1001"], ["x:1"], ["1001:a"]):
        r = subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_cc_server.py"), "--prize-test", bad[0]],
                           capture_output=True, text=True, timeout=20)
        assert r.returncode != 0 and "--prize-test" in (r.stderr + r.stdout), (bad, r.stderr)

    # --rivals is still accepted by the command line
    r = subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_cc_server.py"), "--rivals", "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--rivals" in r.stdout and "ignored" in r.stdout, r.stderr
    check_client_values()
    print("all checks passed")


if __name__ == "__main__":
    main()
