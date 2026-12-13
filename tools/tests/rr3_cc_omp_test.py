#!/usr/bin/env python3
"""Checks the OMP schedule reply of tools/rr3_cc_server.py --omp (issue #86,
step 2) with made-up data (no game, no network):
- a request with 10536 gets the 44-field record: version 4, week, length,
  the event's car-group key three times (v5.15: one list per league),
  rewards, field 19 = `period` (0 when not set), then each race's track
  id and laps;
- a request without 10536 gets no schedule;
- the schedule file is checked: 3 races, track ids from ttk.dat, the
  event's car-group key from onlinemp.dat (when given), `period` >= 1;
  `cars` in a race and for the event is refused; a v5.14 file (`cars` per
  race only) loads with race 1's group;
- `offset` (v5.75, #574): 432000 starts 7-day windows on Tuesday 00:00
  UTC (fields 3 and 44 count to the next Tuesday); switching from no
  offset to 432000 between Tuesday and Thursday 00:00 keeps the window
  number and event, from Thursday to Tuesday it goes back one; an offset
  below 0, at least `seconds`, or not a whole number is refused;
- omp_groups() reads the groups of a decrypted onlinemp.dat;
- the example schedule loads against the phone's onlinemp.dat (game/data/);
- StartMatch (10626, v5.2): the reply carries a non-zero match id, the
  current race's track and laps (race (1 + time / 300) % 3), the week the
  request sent, and no players; two phones of one match get the same match
  id; a short request is not answered; without --omp it is not answered;
- v5.4: the event length sent (fields 3 and 44) runs to the end of one
  window shared by every reply (windows start at multiples of the length);
- v5.15: with `period` the StartMatch race is (1 + time / period) % 3;
- a schedule with seconds below 900 is refused;
- v5.19 FinishedMatch (10532, issue #233): the reply is the StartMatch
  head (match id, track and laps of that match, the request's field 3,
  its week, 3 x 0), then one row per player; v5.67 (#521): key, place,
  status, time ms, rating before, rating after (1000 / 1000); then flag
  0. A request row is (value, status (1 finished, 2 left, 3
  disconnected, 0 nothing yet), time ms (0xFFFFFFFF = none), flag); the
  place ranks finished players (status 1, good time) by time, then the
  rest; status 0 = empty time, 2 / 3 as sent (DNF row), a bad time with
  status 1 = 0xFFFFFFFE (DNF); a player's own kept report fills their row
  on another phone's reply; the log names the sender's slot and each
  player's status, time and flag, and StartMatch's log the player
  values; --omp-rating-test sends before / after 1217/1234, 996/987,
  others 1000/1000 + index; a FinishedMatch with
  no StartMatch kept gets the current race and a non-zero match id; a
  short request is not answered; without --omp it is not answered; a
  request with only 10532 now gets a reply;
- v5.48 `leagues` / `league_rewards` (#264): 10536 sends the asking
  member's league's group (fields 4-6) and reward (field 7); bad lists
  are refused; a file without them answers as before; OmpLeagues: league 2
  at 10 finished races, 3 at 20; pick 0 = highest unlocked, a lower pick
  holds, a locked pick is refused, a stale one falls back; `served` written
  only on change; a bad file = league 1 for all; StartMatch keeps the
  served league on the open match; v5.50: an admin "force" (file edited
  while running, read again) sets the league whatever the unlocks;
- v5.52 PendingMatches (10785): the reply names every id the request
  lists (u32 n + ids), so the phone empties its pending list; n is clamped
  to the ids present; a short request or no --omp: no answer;
- v5.18 `events`: window n (now // seconds) answers event n % count, with
  the window number as week id unless the event sets one; events take the
  file's other keys as defaults; StartMatch and the log follow the current
  event; bad event lists are refused; the events example loads against the
  phone's onlinemp.dat.
- the league rotation example (#266, #705), merged into the schedule example
  with offset 432000, loads with our groups: 6 events, 3 different tracks
  each, 18 in all, 3 laps; window 2967 (Tue 2026-11-17) is Week 4 (45, 38,
  59), the next three weeks follow with their own League 1 group and
  tracks; an EA League 1 group is the iPhones' group too.
- v5.66 iPhones (no asset update, so none of our PRR_ groups): an event
  using a PRR_ group (cars or a league) without `ios_cars` / `ios_leagues`
  is refused, as is a PRR_ or unknown iOS group or a bad list; an
  iPhone's 10536 (IDFV header, or a PRR iNN label) gets `ios_leagues`'
  group for its league, else `ios_cars`, and the log says "ios"; an
  Android phone gets the event's group; without iOS keys iPhones get
  everyone's group; file-wide `ios_cars` is every event's default.
- v6.73 --omp-groups-ios-build (omp_groups_ios): flag on (15), an i15
  iPhone (IDFV + PRR i15-beta, or the label alone) gets the event's own
  groups (`leagues` / `cars`, PRR_ ones) like Android, also on the league
  card; i14, an IDFV without a label and a b-label don't count; flag off
  (0) every iPhone keeps `ios_leagues` / `ios_cars`; the log says "ios" or
  "ios groups as Android"; an invite room's cars hold the i15 group; the
  start-up check refuses the flag without --asset-update-ios or before
  --asset-update-ios-build.
- v6.33 the OMP card (#927): 10536 field 32 = 0, field 33 = the rating
  given, 34-36 = the racing count given (defaults 0 = as before);
  schedule_card: with ratings on, a rated member's stored rating, an
  unrated member or a guest 1000; with ratings off 0; racing = players in
  open rooms with a StartMatch (the /prr/api/live number), 0 with none;
  v6.35 (#961): field 32 = the league in the lib's numbering (3 / 2 / 1 for
  our 1 / 2 / 3, clamped); each race's three lap words = laps, or the
  race's `settings` when given;
  StartMatch field 4 = the lib's league for the asker's served league
  (our 1 / 2 / 3 -> 3 / 2 / 1; no member or a guest 3), and the
  FinishedMatch reply echoes the request's field 3 into its field 4.
- v6.36 the league card (#961 stage 2): --omp-card-build (0 = none)
  picks the builds; for them 10536 fields 4-6 = the A / B / C groups (a
  locked league the served group until v6.46, its own since v6.47), 34-36 = players racing per league
  (rooms by `league`; Race Selector and rooms without a StartMatch not
  counted), field 41 = lock bits (bit n-1 per locked league n; forced
  members: all but the forced one); without a card, without `leagues` or
  for older builds as v6.35; MemberStatus 10548 (flag 0, league 1..3 in
  the lib's numbering) from a card build sets an unlocked pick and the
  served league, refuses a locked one, keeps a forced one, and is ignored
  from older builds, guests, flag 1 or other values; with 10536 in the
  same request the answer already has the new league;
- v6.46: a third card item {2: n, 3: n} goes to field 41 bytes 1 / 2
  (capped 0..255) next to the lock bits; races_left = OMP_UNLOCK_AT minus
  finished races, capped, 0 when open or forced; in a request, a member
  with 3 races gets B 7, A 17, with 12 races B 0, A 8.
- v7.26 (#1302): track_names() falls back to tables/track-names.csv
  (TRACK_TABLE, load_track_table: "Red Bull Ring GP (morning)") for ids
  the schedule doesn't name, a race without "name" included; the
  schedule's own name still wins; unnamed_tracks() lists the schedule's
  tracks left without a name; an empty table changes nothing.

Usage: python3 tools/tests/rr3_cc_omp_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("data/decrypted/onlinemp.dat")
import json
import os
import struct
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rr3_cc_stats_test import IDFV, ios_request  # noqa: E402

GROUPS = {"OMP_V1370_TOURNAMENT_001": [184, 182], "LEAGUE_A_GTE_2016": [473], "OMP_GT4": [201]}
SCHEDULE = {"week": 7, "seconds": 604800, "reward": 2000, "cars": "LEAGUE_A_GTE_2016",
            "races": [{"name": "a", "track": 24, "laps": 5},
                      {"name": "b", "track": 21, "laps": 3},
                      {"name": "c", "track": 216, "laps": 2}]}
OLD = dict((k, v) for k, v in SCHEDULE.items() if k != "cars")    # v5.14 format: cars per race
OLD["races"] = [dict(r, cars=c) for r, c in zip(SCHEDULE["races"],
                                                ("OMP_V1370_TOURNAMENT_001", "LEAGUE_A_GTE_2016", "OMP_GT4"))]


def request(android_id, *subs):
    """A made-up request (header as in rr3_cc_ghosts_test.py)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    """Reply payloads, one per subsync of the request."""
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def onlinemp(groups):
    out = b"RRCE" + blob.u32(5, len(groups))
    for k, cars in groups.items():
        out += blob.string(k) + blob.u32(len(cars), *cars)
    return out + blob.u32(0)                # settings: none


def parse(p):
    """The 10536 reply as a list of 44 fields (strings as str)."""
    fields, i = [], 0
    for n in range(1, 45):
        if n in (4, 5, 6, 18):
            s, i = server.read_string(p, i)
            fields.append(s)
        else:
            fields.append(struct.unpack_from("<I", p, i)[0])
            i += 4
    assert i == len(p), f"{len(p) - i} bytes left over"
    return fields


def write(folder, name, data):
    path = os.path.join(folder, name)
    with open(path, "wb" if isinstance(data, bytes) else "w") as f:
        if isinstance(data, bytes):
            f.write(data)
        else:
            json.dump(data, f)
    return path


def bad(path, groups, words):
    try:
        server.load_schedule(path, groups)
    except ValueError as e:
        assert words in str(e), e
        return
    raise AssertionError(f"{path}: accepted, expected '{words}'")


def events(d, groups):
    """v5.18: a list of events, one per window."""
    day = 86400
    ev = {"seconds": day, "reward": 1500, "races": SCHEDULE["races"],
          "events": [{"name": "GTE", "cars": "LEAGUE_A_GTE_2016"},
                     {"name": "GT4", "cars": "OMP_GT4", "week": 99, "period": 600,
                      "races": [dict(r, track=t, name=n)          # v6.27: a name stays with its id
                                for r, t, n in zip(SCHEDULE["races"], (26, 72, 24), ("d", "e", "a"))]},
                     {"cars": "OMP_V1370_TOURNAMENT_001", "reward": 0}]}
    own = server.load_schedule(write(d, "evr.json", dict(ev, cars="OMP_GT4", events=[{"races": ev["events"][1]["races"]}])),
                               groups)
    assert own["_events"][0]["cars"] == "OMP_GT4", own["_events"]       # own races, the default cars
    cfg = server.load_schedule(write(d, "ev.json", ev), groups)
    n0 = 20751 * 3                                 # a window number that is a multiple of 3: event 1
    for k, (cars, week, reward, period, tracks) in enumerate((
            ("LEAGUE_A_GTE_2016", n0, 1500, 0, [24, 21, 216]),
            ("OMP_GT4", 99, 1500, 600, [26, 72, 24]),
            ("OMP_V1370_TOURNAMENT_001", n0 + 2, 0, 0, [24, 21, 216]),
            ("LEAGUE_A_GTE_2016", n0 + 3, 1500, 0, [24, 21, 216]))):
        now = (n0 + k) * day + 5000
        f = parse(server.schedule_reply(cfg, now))
        assert f[1] == week and f[3:6] == [cars] * 3 and f[16] == reward and f[18] == period, (k, f[:19])
        assert [f[19], f[23], f[27]] == tracks and f[2] == day - 5000, (k, f)
        assert f"event {k % 3 + 1} of 3" in server.omp_event_label(cfg, now), server.omp_event_label(cfg, now)
    sm = struct.pack("<8I", 7469, 0, 0, 99, 0, 1, 0, 2) + struct.pack("<4I", 22, 483, 11, 483) + bytes(24)
    now = (n0 + 1) * day                           # event 2: period 600, its own tracks
    r, info = server.start_match_reply(cfg, sm, now)
    assert struct.unpack("<9I", r)[1] == [26, 72, 24][(1 + now // 600) % 3] and "of 600" in info, (r, info)
    assert server.omp_current_race(cfg, now) == (1 + now // 600) % 3
    times = server.Times(os.path.join(d, "te.json"), None, "PRR", False,
                         server_key=b"k" * 32, members_path=os.path.join(d, "me.json"))
    _, info = server.answer_for(request("0123456789abcdef", (10536, b"")), times, schedule=cfg)
    assert "OMP schedule week" in info and "of 3" in info, info
    server.load_schedule(write(d, "ev14.json", dict(ev, events=[{"races": OLD["races"]}])), groups)
    bad(write(d, "e1.json", dict(ev, events=[])), groups, "at least one event")
    bad(write(d, "e2.json", dict(ev, events=[{"cars": "OMP_GT4", "seconds": 900}])), groups, "seconds can't be set")
    bad(write(d, "e3.json", dict(ev, events=[{"cars": "NOPE"}])), groups, "event 1")
    bad(write(d, "e4.json", dict(ev, events=["OMP_GT4"])), groups, "must be an object")
    bad(write(d, "e5.json", dict(ev, events=[{"cars": "OMP_GT4", "week": -1}])), groups, "week")


def main():
    with tempfile.TemporaryDirectory() as d:
        groups = server.omp_groups(write(d, "onlinemp.dat", onlinemp(GROUPS)))
        assert groups == GROUPS, groups
        cfg = server.load_schedule(write(d, "s.json", SCHEDULE), groups)
        times = server.Times(os.path.join(d, "t.json"), None, "PRR", False,
                             server_key=b"k" * 32, members_path=os.path.join(d, "m.json"))

        reply, info = server.answer_for(request("0123456789abcdef", (10536, b"")), times, schedule=cfg)
        f = parse(payloads(reply)[0])
        left = 604800 - int(time.time()) % 604800                      # v5.4: to the end of the shared week
        assert f[:2] == [4, 7] and abs(f[2] - left) <= 2, f[:3]
        assert f[3:6] == ["LEAGUE_A_GTE_2016"] * 3, f[3:6]
        assert f[16] == 2000 and f[37] == 0 and f[18] == 0, (f[16], f[37], f[18])
        assert [f[19], f[20], f[23], f[24], f[27], f[28]] == [24, 5, 21, 3, 216, 2], f[19:31]
        assert f[43] == f[2], (f[43], f[2])
        # the same window for every reply: start + length at any moment of the week
        t0 = 604800 * 2964 + 1000                      # 1000 s into a week
        for now in (t0, t0 + 1, t0 + 5000):
            g = parse(server.schedule_reply(cfg, now))
            assert now + g[2] == t0 - t0 % 604800 + 604800 and g[43] == g[2], (now, g[2])
        assert parse(server.schedule_reply(cfg, 604800 * 2930))[2] == 604800   # right on the boundary
        assert "OMP schedule week 7" in info, info

        reply, _ = server.answer_for(request("0123456789abcdef", (10536, b"")), times)
        assert reply is None, "answered 10536 without --omp"

        f = parse(server.schedule_reply(dict(SCHEDULE, reward=0)))
        assert f[16] == 0 and f[37] == 1, "reward 0 needs field 38 set"

        f = parse(server.schedule_reply(server.load_schedule(write(d, "old.json", OLD), groups)))
        assert f[3:6] == ["OMP_V1370_TOURNAMENT_001"] * 3, f[3:6]          # v5.14 file: race 1's group
        assert parse(server.schedule_reply(dict(cfg, period=1800)))[18] == 1800

        bad(write(d, "b1.json", dict(SCHEDULE, races=SCHEDULE["races"][:2])), groups, "exactly 3")
        bad(write(d, "b7.json", dict(OLD, cars="OMP_GT4")), groups, "belongs to the event")
        bad(write(d, "b8.json", dict(SCHEDULE, period=0)), groups, "period")
        bad(write(d, "b9.json", dict(SCHEDULE, period="600")), groups, "period")
        bad(write(d, "b6.json", dict(SCHEDULE, seconds=60)), groups, "at least 900")
        r = [dict(SCHEDULE["races"][0], track=23)] + SCHEDULE["races"][1:]
        bad(write(d, "b2.json", dict(SCHEDULE, races=r)), groups, "track 23")
        r = [dict(SCHEDULE["races"][0], track=None)] + SCHEDULE["races"][1:]
        bad(write(d, "b3.json", dict(SCHEDULE, races=r)), groups, "track None")
        bad(write(d, "b4.json", dict(SCHEDULE, cars="NOPE")), groups, "NOPE")
        server.load_schedule(write(d, "b4.json", dict(SCHEDULE, cars="NOPE")), None)  # no data file: not checked
        bad(write(d, "b5.json", dict(SCHEDULE, cars=None)), None, "car-group key")
        r = [dict(OLD["races"][0], cars=None)] + OLD["races"][1:]
        bad(write(d, "b5.json", dict(OLD, races=r)), None, "car-group key")
        # StartMatch: week 7, flag 1, slot 0, 2 players (values 11, 22; car 483).
        sm = struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 0, 2) + struct.pack("<4I", 22, 483, 11, 483) + bytes(24)
        for now, race in ((0, 1), (299, 1), (300, 2), (600, 0), (900, 1)):
            r, info = server.start_match_reply(cfg, sm, now)
            f = struct.unpack("<9I", r)
            want = SCHEDULE["races"][race]
            assert f[0] != 0 and f[1:3] == (want["track"], want["laps"]) and f[4] == 7 and f[8] == 0, (now, f)
            assert f"track {want['track']}" in info, info
            assert f"second {now % 300} of 300, race {race} track {want['track']}" in info, info   # v5.3 log
        slow = dict(cfg, period=1800)
        for now, race in ((0, 1), (1799, 1), (1800, 2), (3600, 0)):
            r, info = server.start_match_reply(slow, sm, now)
            assert struct.unpack("<9I", r)[1] == SCHEDULE["races"][race]["track"], (now, race)
            assert f"second {now % 1800} of 1800, race {race}" in info, info
        other = struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 1, 2) + struct.pack("<4I", 11, 483, 22, 483) + bytes(24)
        assert server.start_match_reply(cfg, other, 10)[0][:4] == server.start_match_reply(cfg, sm, 20)[0][:4], \
            "two phones of one match got different match ids"
        assert server.start_match_reply(cfg, sm[:20], 0)[0] is None
        reply, info = server.answer_for(request("0123456789abcdef", (10626, sm)), times, schedule=cfg)
        f = struct.unpack("<9I", payloads(reply)[0])
        assert f[4] == 7 and f[1] in (24, 21, 216), f
        assert "OMP StartMatch: match" in info, info
        reply, _ = server.answer_for(request("0123456789abcdef", (10626, sm)), times)
        assert reply is None, "answered 10626 without --omp"

        # FinishedMatch (v5.19): after the StartMatch above (week 7, players 11 and 22).
        def finished(week, ids, f3=0, results=None, slot=0):
            results = results or {i: (1, 60000 + i, 0) for i in ids}      # value -> (status, time ms, flag)
            rows = b"".join(struct.pack("<4I", i, *results[i]) for i in ids)
            return (struct.pack("<8I", 7469, 0, f3, week, 0, 1, slot, 483) + struct.pack("<4f", 1, 2, 3, 4)
                    + struct.pack("<I", len(ids)) + rows + struct.pack("<2I", 0, 0))
        server.OMP_STORE[0] = server.OmpStore()        # v5.47: memory only
        sm_r, sm_info = server.start_match_reply(cfg, sm, 600)
        assert "2 players 11, 22," in sm_info, sm_info
        m_id, track, laps = struct.unpack_from("<3I", sm_r)
        res = {22: (1, 70000, 0), 11: (1, 65000, 0)}
        r, info = server.finished_match_reply(cfg, finished(7, [22, 11], f3=5, results=res, slot=1), 900)
        f = struct.unpack("<22I", r)
        assert f[:9] == (m_id, track, laps, 5, 7, 0, 0, 0, 2) and f[21] == 0, f
        # v5.67 (#521) row byte order: key, place, status, time ms, rating before, rating after (1000 / 1000)
        assert f[9:15] == (22, 2, 1, 70000, 1000, 1000) and f[15:21] == (11, 1, 1, 65000, 1000, 1000), f
        assert r[36:60] == struct.pack("<6I", 22, 2, 1, 70000, 1000, 1000), r[36:60].hex()
        assert "its StartMatch" in info and "from slot 1 = 11" in info, info
        assert "11: 1 (status 1, 65000 ms, flag 0)" in info and "phone" not in info, info
        # the live log's case (#262): a report sent before the opponent finished: empty time (status 0)
        NO, DNF = server.OMP_NO_TIME, server.OMP_DNF_TIME
        server.OMP_STORE[0] = server.OmpStore()
        res = {1001: (1, 341662, 0), 1000: (0, NO, 0)}
        r, info = server.finished_match_reply(cfg, finished(7, [1001, 1000], results=res), 900)
        f = struct.unpack("<22I", r)
        assert f[9:15] == (1001, 1, 1, 341662, 1000, 1000) and f[15:21] == (1000, 2, 0, NO, 1000, 1000), f
        assert "1000: 2 (status 0, - ms, flag 0)" in info, info
        # a quitter (Tom's races of 2026-11-03): status 2 = the screen's DNF row, after the finisher;
        # the finisher's own report (kept) gives his row on the quitter's phone (the quitter saw status 0)
        server.OMP_STORE[0] = server.OmpStore()
        res = {1001: (2, 22942, 0), 1000: (0, NO, 0)}
        r0, _ = server.finished_match_reply(cfg, finished(7, [1001, 1000], results=res, slot=0), 904)
        res = {1001: (2, 22942, 0), 1000: (1, 23151, 0)}
        server.finished_match_reply(cfg, finished(7, [1001, 1000], results=res, slot=1), 905)   # settles (all)
        res = {1001: (2, 22942, 0), 1000: (0, NO, 0)}
        r, info = server.finished_match_reply(cfg, finished(7, [1001, 1000], results=res, slot=0), 906)
        f = struct.unpack("<22I", r)
        assert f[9:15] == (1001, 2, 2, 22942, 1000, 1000) and f[15:21] == (1000, 1, 1, 23151, 1000, 1000), f
        assert "1000: 1 (status 0, - ms, flag 0; sent status 1, 23151 from 1000's report)" in info, info
        assert "late report" in info, info                     # its 2nd send, after settle: kept reports still used
        assert struct.unpack_from("<6I", r0, 36) == (1001, 1, 2, 22942, 1000, 1000), r0.hex()   # 1st send: no report

        # status 3 (disconnected) as sent; a bad time (#143) with status 1 is sent as DNF (0xFFFFFFFE)
        server.OMP_STORE[0] = server.OmpStore()
        res = {1: (0, NO, 0), 2: (1, 90000, 0), 3: (1, 80000, 0), 4: (3, 85000, 1), 5: (1, 0, 0)}
        f = struct.unpack("<40I", server.finished_match_reply(cfg, finished(7, [1, 2, 3, 4, 5], results=res), 900)[0])
        got = {f[9 + 6 * i]: f[10 + 6 * i:13 + 6 * i] for i in range(5)}
        # finished by time, then the rest by time; places 1..n, each once, never 0
        assert got == {3: (1, 1, 80000), 2: (2, 1, 90000), 4: (3, 3, 85000), 5: (4, 1, DNF), 1: (5, 0, NO)}, got
        # ratings: before == after, change 0 (v5.20-v5.66 sent 0 / 1000: shown as +1000)
        f = struct.unpack("<28I", server.finished_match_reply(cfg, finished(7, [1, 2, 3]), 900)[0])
        assert all(f[13 + 6 * i:15 + 6 * i] == (1000, 1000) for i in range(3)), f
        # --omp-rating-test: made-up before / after
        server.OMP_RATING_TEST[0] = True
        try:
            r, info = server.finished_match_reply(cfg, finished(7, [1, 2, 3]), 900)
        finally:
            server.OMP_RATING_TEST[0] = False
        f = struct.unpack("<28I", r)
        assert [f[13 + 6 * i:15 + 6 * i] for i in range(3)] == [(1217, 1234), (996, 987), (1000, 1000 + 2)], f
        assert "rating test" in info, info
        r, info = server.finished_match_reply(cfg, finished(8, [33, 44]), 0)            # never started here
        f = struct.unpack("<22I", r)
        assert f[0] != 0 and f[1:3] == (SCHEDULE["races"][1]["track"], SCHEDULE["races"][1]["laps"]), f
        assert f[4] == 8 and "current race" in info, (f, info)
        assert server.finished_match_reply(cfg, finished(7, [11])[:40], 0)[0] is None
        reply, info = server.answer_for(request("0123456789abcdef", (10532, finished(7, [11, 22]))), times,
                                        schedule=cfg)
        assert reply is not None and len(payloads(reply)[0]) == 40 + 2 * 24, "10532 alone not answered"
        assert "OMP FinishedMatch: match" in info, info
        reply, _ = server.answer_for(request("0123456789abcdef", (10532, finished(7, [11, 22]))), times)
        assert reply is None, "answered 10532 without --omp"

        # v5.52: 10785 pending matches, every id dropped; a short request isn't answered
        r, info = server.pending_matches_reply(struct.pack("<3I", 2, 0, 586176931))
        assert r == struct.pack("<3I", 2, 0, 586176931) and "2 dropped (0, 586176931)" in info, (r, info)
        assert server.pending_matches_reply(struct.pack("<I", 0))[0] == struct.pack("<I", 0)
        assert server.pending_matches_reply(struct.pack("<2I", 5, 9))[0] == struct.pack("<2I", 1, 9)  # n clamped
        assert server.pending_matches_reply(b"\x01")[0] is None
        reply, info = server.answer_for(request("0123456789abcdef", (10785, struct.pack("<2I", 1, 0))), times,
                                        schedule=cfg)
        assert reply is not None and payloads(reply)[0] == struct.pack("<2I", 1, 0), "10785 not answered"
        assert "OMP PendingMatches: 1 dropped (0)" in info, info
        reply, _ = server.answer_for(request("0123456789abcdef", (10785, struct.pack("<2I", 1, 0))), times)
        assert reply is None, "answered 10785 without --omp"

        # the example schedule is valid against the phone's onlinemp.dat in game/data/
        tools = os.path.dirname(os.path.abspath(server.__file__))
        real = server.omp_groups(os.path.join(tools, "..", "game", "data", "decrypted", "onlinemp.dat"))
        assert len(real) == 395, len(real)
        ex = server.load_schedule(os.path.join(tools, "rr3-omp-schedule.example.json"), real)
        assert [r["track"] for r in ex["races"]] == [24, 26, 72], ex["races"]
        assert ex["cars"] == "OMP_V1070_TOURNAMENT_005", ex["cars"]
        ex = server.load_schedule(os.path.join(tools, "rr3-omp-events.example.json"), real)
        assert [e["cars"] for e in ex["_events"]] == ["OMP_V1010_TOURNAMENT_005", "OMP_V1070_TOURNAMENT_005",
                                                       "OMP_V800_TOURNAMENT_003"], ex["_events"]
        # the league rotation example (#266, #705; the box since 2026-11-17), merged into the schedule
        # example as docs/server-box.md "Leagues schedule" does: each event has its own 3 tracks and
        # League 1 group, so the week changes them with no hand edit
        ours = {k: v for k, v in json.load(open(os.path.join(tools, "rr3-omp-groups.json"))).items()
                if k.startswith("PRR_")}
        lg = json.load(open(os.path.join(tools, "rr3-omp-leagues.example.json")))
        merged = dict(json.load(open(os.path.join(tools, "rr3-omp-schedule.example.json"))),
                      events=lg["events"], league_rewards=lg["league_rewards"], offset=432000)
        mp = os.path.join(d, "rotation.json")
        json.dump(merged, open(mp, "w"))
        ex = server.load_schedule(mp, dict(real, **ours))
        assert len(ex["_events"]) == 6, len(ex["_events"])
        tracks = [[r["track"] for r in e["races"]] for e in ex["_events"]]
        assert all(len(set(t)) == 3 for t in tracks) and len({x for t in tracks for x in t}) == 18, tracks
        assert all(r["laps"] == 3 for e in ex["_events"] for r in e["races"])
        tue = 1794873600                    # Tue 2026-11-17 00:00 UTC: window 2967, Week 4
        for w, (name, l1, t) in enumerate([("Week 4", "PRR_L1_MODERN_MUSCLE", [45, 38, 59]),
                                           ("Week 5", "OMP_V900_TOURNAMENT_002", [41, 55, 127]),
                                           ("Week 6", "OMP_V1000_TOURNAMENT_006", [199, 32, 160]),
                                           ("Week 1", "OMP_V900_TOURNAMENT_007", [111, 139, 30])]):
            ev = server.omp_event(ex, tue + w * 604800 + 3600)
            assert ev["week"] == 2967 + w and ev["name"].startswith(name), (w, ev["week"], ev["name"])
            assert ev["leagues"][0] == l1 and [r["track"] for r in ev["races"]] == t, (w, ev["leagues"], ev["races"])
            race = ev["races"][server.omp_current_race(ev, tue + w * 604800 + 3600)]
            assert race["track"] in t, race
        for e in ex["_events"]:             # an EA League 1 group is the iPhones' group too
            if not e["leagues"][0].startswith("PRR_"):
                assert e["ios_leagues"][0] == e["leagues"][0], e["name"]
        assert server.track_names(ex)[45] == "Silverstone GP" and server.track_names(ex)[24] == "Bathurst"
        # v6.27 (#266): names and ids must agree, or the site shows the wrong track. The 2026-11-16
        # hand edit: Week 4's races kept "Bathurst", "Spa", "Nurburgring GP" with ids 45, 38, 59
        w4 = merged["events"][3]
        for races, why in (
                ([dict(r, name=n) for r, n in zip(w4["races"], ("Bathurst", "Spa", "Nurburgring GP"))],
                 "the name 'Bathurst' is also track 24"),
                ([dict(w4["races"][0], name="Silverstone GP")] + w4["races"][1:], None),     # bare name: fine
                ([dict(w4["races"][0], name="Monza")] + w4["races"][1:], "track 59"),         # Monza twice
                ([dict(w4["races"][0], name="silverstone (bathurst-circuit-noon-24)")] + w4["races"][1:],
                 "file part names track 24, not 45"),
                ([dict(w4["races"][0], name="Silverstone GP (silverstone-gp-noon-45.bin.nct)")] + w4["races"][1:],
                 None),
                ([dict(w4["races"][0], name="Old Silverstone")] + w4["races"][1:],
                 "track 45 is also named 'Silverstone GP'")):
            wrong = json.loads(json.dumps(merged))
            wrong["events"][3]["races"] = races
            if why == "track 45 is also named 'Silverstone GP'":    # a second race with id 45 elsewhere
                wrong["events"][0]["races"][0] = dict(w4["races"][0])
            json.dump(wrong, open(mp, "w"))
            try:
                server.load_schedule(mp, dict(real, **ours))
                assert why is None, f"accepted: {races}"
            except ValueError as e:
                assert why is not None and why in str(e), (why, e)
        wrong = dict(json.load(open(os.path.join(tools, "rr3-omp-schedule.example.json"))))   # no events
        wrong["races"] = [wrong["races"][0], dict(wrong["races"][1], name="Bathurst"), wrong["races"][2]]
        json.dump(wrong, open(mp, "w"))
        try:
            server.load_schedule(mp, real)
            raise AssertionError("a schedule without events took one name for two ids")
        except ValueError as e:
            assert "is also track 24" in str(e), e
        events(d, groups)
        tuesday(d, groups)
        leagues(d, groups)
        iphones(d)
    print("ok")


def tuesday(d, groups):
    """v5.75 (#574): `offset` 432000 = weeks from Tuesday 00:00 UTC."""
    import datetime as dt
    week = 604800

    def t(s):
        return int(dt.datetime.fromisoformat(s + "+00:00").timestamp())
    ev = {"seconds": week, "reward": 1500, "races": SCHEDULE["races"],
          "events": [{"name": f"E{i}", "cars": c} for i, c in
                     enumerate(("LEAGUE_A_GTE_2016", "OMP_GT4", "OMP_V1370_TOURNAMENT_001"))]}
    thu = server.load_schedule(write(d, "thu.json", ev), groups)
    tue = server.load_schedule(write(d, "tue.json", dict(ev, offset=432000)), groups)
    # a Tuesday-window start is a Tuesday 00:00 UTC
    now = t("2026-11-11T15:00")
    start = server.omp_event_start(server.omp_event(tue, now), now)
    assert start == t("2026-11-10T00:00"), start
    f = parse(server.schedule_reply(tue, now))
    assert f[2] == t("2026-11-17T00:00") - now and f[43] == f[2], (f[2], f[43])
    assert parse(server.schedule_reply(thu, now))[2] == t("2026-11-12T00:00") - now
    # switch between Tue and Thu 00:00: same window number and event, ends on Tuesday
    for when in ("2026-11-10T00:00", "2026-11-11T12:00", "2026-11-11T23:59"):
        now = t(when)
        a, b = server.omp_event(thu, now), server.omp_event(tue, now)
        assert (a["week"], a["_index"]) == (b["week"], b["_index"]), (when, a["week"], b["week"])
    # switch between Thu and Tue: the window number goes back one (don't deploy then)
    now = t("2026-11-13T12:00")
    assert server.omp_event(tue, now)["week"] == server.omp_event(thu, now)["week"] - 1
    # bad offsets
    for off in (-1, week, 1.5, True, "5"):
        bad(write(d, "off.json", dict(ev, offset=off)), groups, "offset")
    one = server.load_schedule(write(d, "one.json", dict(SCHEDULE, offset=432000)), groups)
    now = t("2026-11-16T23:00")
    assert parse(server.schedule_reply(one, now))[2] == 3600         # a single-event file too


def iphones(d):
    """v5.66: iPhones never get our groups file, so a PRR_ week needs an iOS group."""
    groups = dict(GROUPS, PRR_L3_HYPERCAR=[559, 563], PRR_NASCAR_NEXTGEN=[524, 525])
    prr = dict(SCHEDULE, cars="PRR_NASCAR_NEXTGEN")
    lg = dict(SCHEDULE, leagues=["OMP_GT4", "LEAGUE_A_GTE_2016", "PRR_L3_HYPERCAR"])
    lg.pop("cars")
    for bad, why in ((prr, "PRR_NASCAR_NEXTGEN needs ios_cars or ios_leagues"),
                     (lg, "PRR_L3_HYPERCAR needs ios_cars"),
                     (dict(prr, ios_cars="PRR_L3_HYPERCAR"), "ios_cars PRR_L3_HYPERCAR is one of our PRR_"),
                     (dict(prr, ios_cars="NOPE"), "ios_cars car group NOPE"),
                     (dict(prr, ios_cars=""), "ios_cars must be"),
                     (dict(lg, ios_leagues=["OMP_GT4"] * 2), "ios_leagues must be a list of 3"),
                     (dict(lg, ios_leagues=["OMP_GT4", "OMP_GT4", "PRR_L3_HYPERCAR"]),
                      "ios_leagues league 3 PRR_L3_HYPERCAR"),
                     (dict(SCHEDULE, events=[{"name": "A"}, {"name": "B", "cars": "PRR_NASCAR_NEXTGEN"}]),
                      "event 2 (B): PRR_NASCAR_NEXTGEN needs")):
        try:
            server.load_schedule(write(d, "ios-bad.json", bad), groups)
            raise AssertionError(f"accepted: {why}")
        except ValueError as e:
            assert why in str(e), e
    # v6.81: with --omp-groups-ios-build iPhones load our groups: no iOS group needed, PRR_ allowed there
    old = server.OMP_GROUPS_IOS_BUILD[0]
    try:
        server.OMP_GROUPS_IOS_BUILD[0] = 15
        server.load_schedule(write(d, "ios-ours.json", prr), groups)
        server.load_schedule(write(d, "ios-ours2.json", lg), groups)
        server.load_schedule(write(d, "ios-ours3.json", dict(prr, ios_cars="PRR_L3_HYPERCAR")), groups)
        try:
            server.load_schedule(write(d, "ios-ours4.json", dict(prr, ios_cars="NOPE")), groups)
            raise AssertionError("accepted: an unknown iOS group")
        except ValueError as e:
            assert "ios_cars car group NOPE" in str(e), e
    finally:
        server.OMP_GROUPS_IOS_BUILD[0] = old

    times = server.Times(os.path.join(d, "ti.json"), None, "PRR", False,
                         server_key=b"k" * 32, members_path=os.path.join(d, "mi.json"))
    ask = (10536, b"")
    cfg = server.load_schedule(write(d, "ios1.json", dict(prr, ios_cars="OMP_GT4")), groups)
    reply, info = server.answer_for(ios_request(IDFV, ask), times, schedule=cfg)
    assert parse(payloads(reply)[0])[3:6] == ["OMP_GT4"] * 3 and "; ios;" in info, info
    assert IDFV.lower() not in info.lower(), info
    reply, info = server.answer_for(request("0123456789abcdef", ask), times, schedule=cfg)
    assert parse(payloads(reply)[0])[3:6] == ["PRR_NASCAR_NEXTGEN"] * 3 and "ios" not in info, info
    # an iOS build label alone counts (the gate's label, passed as build)
    reply, info = server.answer_for(request("0123456789abcdef", ask), times, schedule=cfg,
                                    build="PRR i06-alpha")
    assert parse(payloads(reply)[0])[3:6] == ["OMP_GT4"] * 3 and "; ios;" in info, info
    # ios_leagues: the iPhone's league picks its group
    cfg = server.load_schedule(write(d, "ios2.json", dict(
        lg, ios_leagues=["OMP_GT4", "LEAGUE_A_GTE_2016", "OMP_V1370_TOURNAMENT_001"], ios_cars="OMP_GT4")), groups)
    for league, cars, ios_cars in ((1, "OMP_GT4", "OMP_GT4"), (3, "PRR_L3_HYPERCAR", "OMP_V1370_TOURNAMENT_001")):
        assert parse(server.schedule_reply(cfg, 10 ** 6, league))[3] == cars
        assert parse(server.schedule_reply(cfg, 10 ** 6, league, True))[3:6] == [ios_cars] * 3
    # no iOS keys and no PRR_ group: iPhones get everyone's group
    plain = server.load_schedule(write(d, "ios3.json", SCHEDULE), groups)
    assert parse(server.schedule_reply(plain, 10 ** 6, 1, True))[3] == SCHEDULE["cars"]
    # file-wide ios_cars is every event's default
    evs = server.load_schedule(write(d, "ios4.json", dict(
        SCHEDULE, ios_cars="OMP_GT4", events=[{"name": "A"}, {"name": "B", "cars": "PRR_NASCAR_NEXTGEN"}])), groups)
    assert all(e["ios_cars"] == "OMP_GT4" for e in evs["_events"]), evs["_events"]
    assert parse(server.schedule_reply(evs, 604800 * 1 + 5, 1, True))[3] == "OMP_GT4"
    assert parse(server.schedule_reply(evs, 604800 * 1 + 5, 1))[3] == "PRR_NASCAR_NEXTGEN"


def leagues(d, groups):
    """v5.48 (#264): per-league car groups and rewards, unlocks, picks."""
    ev = dict(SCHEDULE, leagues=["OMP_GT4", "LEAGUE_A_GTE_2016", "OMP_V1370_TOURNAMENT_001"],
              league_rewards=[1000, 1500, 2000])
    ev.pop("cars", None)
    cfg = server.load_schedule(write(d, "lg.json", ev), groups)
    for league, cars, reward in ((1, "OMP_GT4", 1000), (2, "LEAGUE_A_GTE_2016", 1500),
                                 (3, "OMP_V1370_TOURNAMENT_001", 2000), (9, "OMP_V1370_TOURNAMENT_001", 2000)):
        f = parse(server.schedule_reply(cfg, 10 ** 6, league))
        assert f[3:6] == [cars] * 3 and f[16] == reward and f[37] == 0, (league, f[:17])
    f = parse(server.schedule_reply(dict(SCHEDULE), 10 ** 6, 3))           # no `leagues`: as before
    assert f[3:6] == [SCHEDULE["cars"]] * 3 and f[16] == SCHEDULE["reward"], f[:17]
    for bad, why in ((dict(ev, leagues=["OMP_GT4", "OMP_GT4"]), "list of 3"),
                     (dict(ev, leagues=["OMP_GT4", "OMP_GT4", "NOPE"]), "league 3 car group NOPE"),
                     (dict(ev, league_rewards=[1, 2, -3]), "league_rewards")):
        try:
            server.load_schedule(write(d, "bad.json", bad), groups)
            raise AssertionError(f"accepted: {why}")
        except ValueError as e:
            assert why in str(e), e
    evs = dict(SCHEDULE, events=[{"name": "A", "leagues": ["OMP_GT4"] * 3}, {"name": "B"}])
    cfg2 = server.load_schedule(write(d, "lge.json", evs), groups)
    assert parse(server.schedule_reply(cfg2, 0, 2))[3] == "OMP_GT4"

    U = server.OmpLeagues
    assert [U.unlocked(n) for n in (0, 9, 10, 19, 20, 500)] == [1, 1, 2, 2, 3, 3]
    path = os.path.join(d, "leagues.json")
    lg = U(path)
    assert lg.league_for(1000, 0) == 1 and lg.served(1000) == 1 and lg.pick(1000) == 0
    assert lg.serve(1000, 10, 50) == 2 and json.load(open(path))["1000"]["served"] == 2
    t = os.path.getmtime(path)
    os.utime(path, (t - 100, t - 100))
    assert lg.serve(1000, 12, 60) == 2 and os.path.getmtime(path) == t - 100, "rewritten without a change"
    assert lg.set_pick(1000, 3, 19, 70) == "league 3 is locked"
    assert lg.set_pick(1000, 1, 19, 70) is None and lg.serve(1000, 25, 80) == 1    # a lower pick holds
    assert lg.set_pick(1000, 0, 25, 90) is None and lg.serve(1000, 25, 95) == 3    # automatic: highest
    assert lg.set_pick(1000, 4, 25, 90) and lg.set_pick(1000, -1, 25, 90)
    lg.data["1000"]["pick"] = 3                    # a stored pick that is no longer unlocked
    assert lg.league_for(1000, 5) == 1
    info = U(path).info(1000, 25)                  # reloaded from the file
    assert (info["unlocked"], info["next_unlock_at"], info["served"]) == (3, None, 3), info
    # v5.50: an admin "force" in the file (edited while running) wins over unlocks; reloaded on change
    lg2 = U(path)
    d2 = json.load(open(path))
    d2["1000"]["force"] = 3
    d2["2000"] = {"force": 2}
    json.dump(d2, open(path, "w"))
    lg2.checked = 0
    assert lg2.league_for(1000, 0) == 3 and lg2.league_for(2000, 0) == 2 and lg2.info(2000, 0)["forced"] == 2
    assert lg2.serve(2000, 0, 99) == 2 and json.load(open(path))["2000"]["force"] == 2, "force lost on save"
    d2["1000"]["force"] = 9                        # not 1-3: ignored
    json.dump(d2, open(path, "w"))
    lg2.checked = 0
    assert lg2.league_for(1000, 0) == 1
    open(path, "w").write("{broken")              # a bad edit while running keeps the last good copy
    lg2.checked = 0
    assert lg2.league_for(2000, 0) == 2
    open(path, "w").write("[1, 2]")
    assert U(path, log=lambda *_: None).data == {}
    open(path, "w").write("{garbled")
    assert U(path, log=lambda *_: None).league_for(1000, 30) == 3

    # 10536 for a member: served league written, its group sent; StartMatch keeps the league
    old_l, old_s = server.OMP_LEAGUES[0], server.OMP_STORE[0]
    try:
        server.OMP_LEAGUES[0] = U(os.path.join(d, "l2.json"))
        server.OMP_STORE[0] = server.OmpStore()
        times = server.Times(os.path.join(d, "tl.json"), None, "PRR", False,
                             server_key=b"k" * 32, members_path=os.path.join(d, "ml.json"))
        reply, info = server.answer_for(request("0123456789abcdef", (10536, b"")), times, schedule=cfg)
        assert "league 1" in info and parse(payloads(reply)[0])[3] == "OMP_GT4", info
        member = times.members[next(iter(times.members))]
        assert server.OMP_LEAGUES[0].served(member) == 1 and str(member) in server.OMP_LEAGUES[0].data
        server.OMP_LEAGUES[0].data[str(member)]["served"] = 2
        sm = struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 0, 2) + struct.pack("<4I", member, 483, 0x80000002, 483)
        server.start_match_reply(cfg, sm + bytes(24), 10 ** 6)
        assert [m["league"] for m in server.OMP_STORE[0].open.values()] == [2]
    finally:
        server.OMP_LEAGUES[0], server.OMP_STORE[0] = old_l, old_s


def floor_checks():
    """v5.82 (#360): a finished time below laps x MIN_LAP_MS (30 s; 15 s since v6.90) goes out as DNF,
    like one above laps x 10 min."""
    with tempfile.TemporaryDirectory() as d:
        cfg = server.load_schedule(write(d, "s.json", SCHEDULE), server.omp_groups(write(d, "o.dat", onlinemp(GROUPS))))
        old = server.OMP_STORE[0]
        try:
            server.OMP_STORE[0] = server.OmpStore()
            sm = struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 0, 2) + struct.pack("<4I", 22, 483, 11, 483) + bytes(24)
            _, track, laps = struct.unpack_from("<3I", server.start_match_reply(cfg, sm, 600)[0])
            ok = laps * server.MIN_LAP_MS
            rows = struct.pack("<4I", 22, 1, ok - 1, 0) + struct.pack("<4I", 11, 1, ok, 0)
            req = (struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 0, 483) + struct.pack("<4f", 1, 2, 3, 4)
                   + struct.pack("<I", 2) + rows + struct.pack("<2I", 0, 0))
            f = struct.unpack("<22I", server.finished_match_reply(cfg, req, 900)[0])
            got = {f[9 + 6 * i]: f[10 + 6 * i:13 + 6 * i] for i in range(2)}
            assert got == {11: (1, 1, ok), 22: (2, 1, server.OMP_DNF_TIME)}, (laps, got)
        finally:
            server.OMP_STORE[0] = old


def min_lap_checks():
    """v6.90 (#1284): MIN_LAP_MS is 15 s, so a Richmond (track 87) race at about 22 s a lap is a
    finish; below laps x 15 s is still DNF; a track's --lb-floors minimum above 15 s still wins."""
    assert server.MIN_LAP_MS == 15 * 1000, server.MIN_LAP_MS
    laps = 25
    assert server.omp_time_ok(laps * 22000, laps, 87)                        # Richmond, ~22 s a lap
    assert server.omp_time_ok(laps * 15000, laps, 87)                        # exactly the floor
    assert not server.omp_time_ok(laps * 15000 - 1, laps, 87)                # below laps x 15 s
    assert not server.omp_time_ok(laps * 14000, laps)                        # no track: same floor
    assert server.omp_row_status(server.OMP_ST_FINISHED, laps * 22000, 0, laps, 87) == ("finished", laps * 22000)
    assert server.omp_row_status(server.OMP_ST_FINISHED, laps * 14000, 0, laps, 87) == ("dnf", None)
    old = server.FLOORS[0]
    with tempfile.TemporaryDirectory() as d:
        try:
            path = os.path.join(d, "f.csv")
            with open(path, "w") as f:
                f.write("kind,key,floor_ms\nomp,24,80000\nomp,87,10000\n")
            server.FLOORS[0] = server.Floors(path, log=lambda *_: None)
            assert not server.omp_time_ok(3 * 75000, 3, 24)                  # track floor 80 s > 15 s wins
            assert server.omp_time_ok(3 * 85000, 3, 24)
            assert server.omp_time_ok(3 * 20000, 3, 26)                      # no entry: the global 15 s
            assert not server.omp_time_ok(3 * 12000, 3, 87)                  # floor below 15 s: 15 s wins
            assert server.omp_time_ok(3 * 15000, 3, 87)
        finally:
            server.FLOORS[0] = old


def card_fields():
    """v6.33 (#927): fields 33-36 of 10536 and schedule_card."""
    with tempfile.TemporaryDirectory() as d:
        cfg = server.load_schedule(write(d, "s.json", SCHEDULE), server.omp_groups(write(d, "o.dat", onlinemp(GROUPS))))
        f = parse(server.schedule_reply(cfg, 10 ** 6))
        assert f[31:36] == [3, 0, 0, 0, 0], f[31:36]               # v6.35: 32 = lib league (our 1 -> 3)
        f = parse(server.schedule_reply(cfg, 10 ** 6, 2, False, 1234, 5))
        assert f[31:36] == [2, 1234, 5, 5, 5] and f[36] == 0, f[31:37]
        assert parse(server.schedule_reply(cfg, 10 ** 6, 3))[31] == 1         # A
        assert parse(server.schedule_reply(cfg, 10 ** 6, 9))[31] == 1         # clamped to 3 (A)
        for k in range(3):                                                    # v6.35: laps in all three words
            laps = cfg["races"][k].get("laps", 3)
            assert f[20 + 4 * k:23 + 4 * k] == [laps] * 3, (k, f[19:31])
        own = dict(cfg, races=[dict(r, settings=[7, 8]) for r in cfg["races"]])
        g = parse(server.schedule_reply(own, 10 ** 6))
        assert g[21:23] == [7, 8], g[19:31]                                   # `settings` kept
        assert len(f) == 44, len(f)
        old = server.OMP_STORE[0]
        try:
            server.OMP_STORE[0] = server.OmpStore(ratings=server.OmpRatings(mode="on"))
            now = 600
            assert server.schedule_card(1000, now) == (server.RATING_START, 0)
            server.OMP_STORE[0].ratings.tables["on"][1000] = {"rating": 1234}
            assert server.schedule_card(1000, now) == (1234, 0)
            assert server.schedule_card(server.NO_MEMBER, now) == (server.RATING_START, 0)
            assert server.schedule_card(None, now) == (server.RATING_START, 0)
            sm = struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 0, 2) + struct.pack("<4I", 22, 483, 11, 483) + bytes(24)
            assert server.start_match_reply(cfg, sm, now)[0] is not None
            assert server.schedule_card(1000, now) == (1234, 2), server.schedule_card(1000, now)
            server.OMP_STORE[0] = server.OmpStore(ratings=server.OmpRatings(mode="off"))
            assert server.schedule_card(1000, now) == (0, 0)
        finally:
            server.OMP_STORE[0] = old
        old_st, old_lg = server.OMP_STORE[0], server.OMP_LEAGUES[0]
        try:
            server.OMP_STORE[0] = server.OmpStore()
            lg = server.OmpLeagues(os.path.join(d, "lg.json"))
            server.OMP_LEAGUES[0] = lg
            lg.serve(1000, 0, 50)                     # league 1 (C)
            lg.serve(1001, 10, 50)                    # league 2 (B)
            lg.serve(900002, 25, 50)                    # league 3 (A)
            for member, want in ((1000, 3), (1001, 2), (900002, 1), (None, 3), (server.NO_MEMBER, 3), (4242, 3)):
                assert server.lib_league(member) == want, (member, server.lib_league(member))
            sm = struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 0, 2) + struct.pack("<4I", 900002, 483, 900003, 483) + bytes(24)
            r, info = server.start_match_reply(cfg, sm, 600, member=900002)
            assert struct.unpack_from("<5I", r)[3] == 1 and "pay league 1" in info, (struct.unpack_from("<5I", r), info)
            r, _ = server.start_match_reply(cfg, sm, 600, member=1000)
            assert struct.unpack_from("<5I", r)[3] == 3
        finally:
            server.OMP_STORE[0], server.OMP_LEAGUES[0] = old_st, old_lg


def league_card(d, groups):
    """v6.36 (#961 stage 2): the C / B / A league card's server half: per
    league groups, players and lock bits in 10536 for a league-card build,
    and MemberStatus 10548 as the card's pick."""
    S = server
    ev = dict(SCHEDULE, leagues=["OMP_GT4", "LEAGUE_A_GTE_2016", "OMP_V1370_TOURNAMENT_001"])
    ev.pop("cars", None)
    cfg = S.load_schedule(write(d, "card.json", ev), groups)
    C, B, A = ev["leagues"]
    old_b = S.OMP_CARD_BUILD[0]
    try:
        S.OMP_CARD_BUILD[0] = 0
        assert not S.omp_card_build("PRR b60-beta")                       # 0 = no build has it
        S.OMP_CARD_BUILD[0] = 60
        assert S.omp_card_build("PRR b60-beta") and S.omp_card_build("x PRR b61-stable")
        assert not any(S.omp_card_build(b) for b in ("PRR b59-beta", "PRR i60-beta", "", None, "b60"))

        # schedule_reply: lib order A, B, C; v6.47: each league its own group, locked or not
        f = parse(S.schedule_reply(cfg, 10 ** 6, 3, card=(set(), {1: 4, 2: 0, 3: 2})))
        assert f[3:6] == [A, B, C] and f[31] == 1 and f[33:36] == [2, 0, 4] and f[40] == 0, (f[3:6], f[31:41])
        f = parse(S.schedule_reply(cfg, 10 ** 6, 1, card=({2, 3}, {1: 1})))
        assert f[3:6] == [A, B, C] and f[33:36] == [0, 0, 1] and f[40] == 6, (f[3:6], f[33:41])
        f = parse(S.schedule_reply(cfg, 10 ** 6, 2, card=({3}, {})))
        assert f[3:6] == [A, B, C] and f[40] == 4, f[3:6]
        f = parse(S.schedule_reply(cfg, 10 ** 6, 1, card=({2, 3}, {}, {2: 7, 3: 17})))      # v6.46
        assert f[40] == 6 | 7 << 8 | 17 << 16, hex(f[40])
        f = parse(S.schedule_reply(cfg, 10 ** 6, 1, card=({2, 3}, {}, {2: 999, 3: -4})))
        assert f[40] == 6 | 255 << 8, hex(f[40])
        f = parse(S.schedule_reply(cfg, 10 ** 6, 2, False, 0, 7))            # no card: as v6.35
        assert f[3:6] == [B] * 3 and f[33:36] == [7] * 3 and f[40] == 0
        f = parse(S.schedule_reply(dict(SCHEDULE), 10 ** 6, 1, card=({2, 3}, {})))   # no `leagues`
        assert f[3:6] == [SCHEDULE["cars"]] * 3 and f[40] == 6
        assert len(parse(S.schedule_reply(cfg, 10 ** 6, 1, card=({2, 3}, {})))) == 44

        lg = S.OmpLeagues(os.path.join(d, "card-lg.json"))
        assert [lg.locked(1000, n) for n in (0, 10, 25)] == [{2, 3}, {3}, set()]
        lg.data["1001"] = {"force": 2}
        assert lg.locked(1001, 0) == lg.locked(1001, 25) == {1, 3}
        assert lg.locked(None, 0) == {2, 3}
        assert [lg.races_left(1000, n) for n in (0, 3, 12, 25)] == [
            {2: 10, 3: 20}, {2: 7, 3: 17}, {2: 0, 3: 8}, {2: 0, 3: 0}]
        assert lg.races_left(1001, 3) == {2: 0, 3: 0}                       # forced

        old_l, old_s = S.OMP_LEAGUES[0], S.OMP_STORE[0]
        try:
            S.OMP_LEAGUES[0], S.OMP_STORE[0] = lg, S.OmpStore()
            st = S.OMP_STORE[0]
            # racing_by_league: rooms by their league, Race Selector and no-StartMatch rooms not counted
            st.open = {"a": {"starters": [[1, 483], [2, 483]], "league": 3},
                       "b": {"starters": [[3, 483], [4, None], [5, 483]], "league": 1},
                       "c": {"starters": [[6, 483]], "league": 2, "selector": True},
                       "d": {"starters": [[7, None]], "league": 2},
                       "e": {"starters": [[8, 483]], "league": None}}
            assert S.racing_by_league(st) == {1: 4, 2: 0, 3: 2}, S.racing_by_league(st)
            st.open = {}
            races = {1000: 0, 900002: 12, 900003: 30}
            st.races_finished = lambda m: races.get(m, 0)
            pick = lambda m, lib, flag=0, build="PRR b60-beta": S.omp_card_pick(
                S.blob.u32(lib, flag) + bytes(12), m, build, 500)
            # not a card build, guest, short, flag 1, out of range: nothing read
            assert pick(900003, 1, build="PRR b59-beta") == "" and lg.pick(900003) == 0
            assert pick(S.GUEST_VALUE + 1, 1) == pick(S.NO_MEMBER, 1) == pick(None, 1) == ""
            assert S.omp_card_pick(S.blob.u32(1), 900003, "PRR b60-beta", 500) == ""
            assert pick(900003, 1, 1) == pick(900003, 0) == pick(900003, 4) == "" and lg.pick(900003) == 0
            # unlocked: pick and served
            assert pick(900003, 1) == "card pick league 3; served 3" and lg.pick(900003) == 3
            assert json.load(open(lg.path))["900003"]["served"] == 3
            assert pick(900003, 1) == "card pick league 3 (as before)"
            assert pick(900003, 3) == "card pick league 1; served 1" and lg.served(900003) == 1
            lg.data["1004"] = {"pick": 0, "served": 1}
            assert pick(1004, 3) == "card pick league 1 (as before)" and lg.pick(1004) == 0   # automatic kept
            # locked: refused, served stays
            assert pick(900002, 2) == "card pick league 2; served 2"
            note = pick(900002, 1)
            assert note == "card pick league 3 refused (league 3 is locked); served 2", note
            assert lg.pick(900002) == 2 and lg.served(900002) == 2
            assert pick(1001, 1) == "card pick league 3: forced league 2 kept" and lg.pick(1001) == 0

            # one request: 10548 then 10536; the pick is served in the same answer
            times = S.Times(os.path.join(d, "tc.json"), None, "PRR", False,
                            server_key=b"k" * 32, members_path=os.path.join(d, "mc.json"))
            req = request("fedcba9876543210", (10548, S.blob.u32(2, 0) + bytes(12)), (10536, b""))
            reply, info = S.answer_for(req, times, schedule=cfg, build="PRR b60-beta")
            member = times.members[next(iter(times.members))]
            assert lg.served(member) == 1 and "card pick league 2 refused" in info, info   # 0 races: B locked
            f = parse(payloads(reply)[-1])       # [0]: 10548, unanswered (empty)
            assert f[3:6] == [A, B, C] and f[31] == 3 and f[40] == 6 | 10 << 8 | 20 << 16, hex(f[40])
            assert "league card, locked [2, 3], races left B 10 A 20" in info, info
            races[member] = 12
            reply, info = S.answer_for(req, times, schedule=cfg, build="PRR b60-beta")
            f = parse(payloads(reply)[-1])
            assert lg.served(member) == 2 and "card pick league 2; served 2" in info, info
            assert f[3:6] == [A, B, C] and f[31] == 2 and f[40] == 4 | 8 << 16 and "league 2" in info, (f[3:6], info)
            # an older build: 10548 ignored, the served group in all three (as v6.35)
            req1 = request("fedcba9876543210", (10548, S.blob.u32(3, 0) + bytes(12)), (10536, b""))
            reply, info = S.answer_for(req1, times, schedule=cfg, build="PRR b58-stable")
            f = parse(payloads(reply)[-1])
            assert lg.served(member) == 2 and f[3:6] == [B] * 3 and f[40] == 0 and "card pick" not in info, info
            # no 10536 in the request: the pick is still taken (Race Now sends 10548 alone)
            reply, info = S.answer_for(request("fedcba9876543210", (10548, S.blob.u32(3, 0) + bytes(12))),
                                       times, schedule=cfg, build="PRR b60-beta")
            assert lg.served(member) == 1 and "card pick league 1; served 1" in info, info
            league_card_tracks(d, groups, cfg, req, times, member)       # v6.48
        finally:
            S.OMP_LEAGUES[0], S.OMP_STORE[0] = old_l, old_s
    finally:
        S.OMP_CARD_BUILD[0] = old_b


def league_card_tracks(d, groups, cfg, req, times, member):
    """v6.48 (#961): titles in field 18 and the three leagues' tracks in
    fields 41-43 for omp-leaguecard@v6 builds (--omp-card-tracks-build)."""
    S = server
    ev = dict(SCHEDULE, leagues=["OMP_GT4", "LEAGUE_A_GTE_2016", "OMP_V1370_TOURNAMENT_001"],
              league_titles=["NASCAR 2023", None, "LMP3 / GT4"],
              league_races=[[{"track": 40}, {"track": 41}, {"track": 42}], None,
                            [{"track": 200}, {"track": 201}, {"track": 202}]])
    ev.pop("cars", None)
    tc = S.load_schedule(write(d, "card-tracks.json", ev), groups)
    # C (ours 1) 40 41 42, B (ours 2) = the event's 24 21 216, A (ours 3) 200 201 202
    assert S.card_tracks(tc) == (40 << 24, 200 | 201 << 8 | 202 << 16 | 41 << 24,
                                 24 | 21 << 8 | 216 << 16 | 42 << 24), S.card_tracks(tc)
    f = parse(S.schedule_reply(tc, 10 ** 6, 1, card=({2, 3}, {}, {2: 7, 3: 17}), tracks=True))
    assert len(f) == 44 and f[17] == "NASCAR 2023||LMP3 / GT4", f[17]
    assert f[40] == 6 | 7 << 8 | 17 << 16 | 40 << 24, hex(f[40])
    assert f[41] == 200 | 201 << 8 | 202 << 16 | 41 << 24 and f[42] == 24 | 21 << 8 | 216 << 16 | 42 << 24
    assert f[19] == 40                                                  # 20-31: still the asked league's races
    for kw in (dict(card=({2, 3}, {})), dict(tracks=True)):
        f = parse(S.schedule_reply(tc, 10 ** 6, 1, **kw))               # no v6 card: as v6.47
        assert f[17] == "" and f[40] >> 24 == 0 and f[41] == f[42] == 0, (kw, f[17], f[40:43])
    f = parse(S.schedule_reply(cfg, 10 ** 6, 1, card=({2, 3}, {}), tracks=True))    # no titles
    assert f[17] == "||" and f[41] == 24 | 21 << 8 | 216 << 16 | 21 << 24, (f[17], hex(f[41]))
    for bad in (["a"] * 2, ["a|b", None, None], ["x" * 41, None, None], [1, None, None], ["a\nb", None, None]):
        try:
            S.load_schedule(write(d, "card-bad.json", dict(ev, league_titles=bad)), groups)
        except ValueError as e:
            assert "league_titles" in str(e), e
        else:
            raise AssertionError(f"league_titles {bad!r} accepted")
    S.load_schedule(write(d, "card-ok.json", dict(ev, league_titles=None)), groups)    # null = none

    old_t = S.OMP_CARD_TRACKS_BUILD[0]
    try:
        S.OMP_CARD_TRACKS_BUILD[0] = 0
        assert not S.omp_card_tracks_build("PRR b62-beta")
        S.OMP_CARD_TRACKS_BUILD[0] = 62
        assert S.omp_card_tracks_build("PRR b62-beta") and S.omp_card_tracks_build("PRR b63-stable")
        assert not any(S.omp_card_tracks_build(b) for b in ("PRR b61-stable", "PRR i62-beta", "", None))
        S.OMP_CARD_BUILD[0] = 63                        # v6 needs a league-card build too
        assert not S.omp_card_tracks_build("PRR b62-beta")
        S.OMP_CARD_BUILD[0] = 60
        reply, info = S.answer_for(req, times, schedule=tc, build="PRR b62-beta")
        f = parse(payloads(reply)[-1])
        assert f[17] == "NASCAR 2023||LMP3 / GT4" and f[41] & 0xffffff == 200 | 201 << 8 | 202 << 16, f[17]
        assert "titles and tracks" in info, info
        reply, info = S.answer_for(req, times, schedule=tc, build="PRR b61-stable")
        f = parse(payloads(reply)[-1])
        assert f[17] == "" and f[41] == 0 and "titles and tracks" not in info, info
        # v6.70 (#1109 D1): an omp-leaguecard@v9 build (--omp-rooms-build) gets the rooms after the titles
        class Rooms:
            def follow(self, member, now):              # v6.80: no room league to follow
                return None

            def panel_rooms(self, member, now, league=None):
                self.asked = member
                return [("Sat", "Spa - 3 laps - B League - in 5 min", "2/8", "rr3://MultiplayerInvite/x")]
        old_r, old_c = S.OMP_ROOMS_BUILD[0], S.CUSTOM_ROOMS[0]
        try:
            S.OMP_ROOMS_BUILD[0], S.CUSTOM_ROOMS[0] = 63, None
            reply, info = S.answer_for(req, times, schedule=tc, build="PRR b63-alpha")
            assert parse(payloads(reply)[-1])[17] == "NASCAR 2023||LMP3 / GT4" and "0 rooms" in info, info
            S.CUSTOM_ROOMS[0] = rooms = Rooms()
            reply, info = S.answer_for(req, times, schedule=tc, build="PRR b63-alpha")
            assert parse(payloads(reply)[-1])[17] == ("NASCAR 2023||LMP3 / GT4|Sat|Spa - 3 laps - B League - in 5 min"
                                                      "|2/8|rr3://MultiplayerInvite/x"), info
            assert "1 room)" in info and rooms.asked, info
            for b in ("PRR b62-beta", "PRR b61-stable"):                  # older builds: titles (v6-v8) or none
                reply, info = S.answer_for(req, times, schedule=tc, build=b)
                assert "room" not in parse(payloads(reply)[-1])[17] and " room" not in info, (b, info)
        finally:
            S.OMP_ROOMS_BUILD[0], S.CUSTOM_ROOMS[0] = old_r, old_c
    finally:
        S.OMP_CARD_TRACKS_BUILD[0] = old_t


def omp_groups_ios(d, groups):
    """v6.73: --omp-groups-ios-build: i15 iPhones (our asset update, so our
    PRR_ groups) get the event's own groups like Android; older ones keep
    the iOS groups."""
    S = server
    IOS = ["OMP_GT4", "LEAGUE_A_GTE_2016", "OMP_V1370_TOURNAMENT_001"]
    LG = ["OMP_GT4", "PRR_L2_GT3", "PRR_L3_HYPERCAR"]
    ev = dict(SCHEDULE, leagues=LG, ios_leagues=IOS)
    ev.pop("cars", None)
    cfg = S.load_schedule(write(d, "groups-ios.json", ev), groups)
    one = S.load_schedule(write(d, "groups-ios1.json", dict(SCHEDULE, cars="PRR_L3_HYPERCAR",
                                                            ios_cars="OMP_GT4")), groups)
    times = S.Times(os.path.join(d, "tg.json"), None, "PRR", False,
                    server_key=b"k" * 32, members_path=os.path.join(d, "mg.json"))
    ask = (10536, b"")
    old = S.OMP_GROUPS_IOS_BUILD[0], S.OMP_CARD_BUILD[0], S.OMP_CARD_IOS_BUILD[0], S.OMP_CARD_TRACKS_BUILD[0]
    try:
        S.OMP_CARD_BUILD[0] = S.OMP_CARD_IOS_BUILD[0] = S.OMP_CARD_TRACKS_BUILD[0] = 0
        h_ios = {"idfv": "x"}
        for first in (0, 15):
            S.OMP_GROUPS_IOS_BUILD[0] = first
            for build, iphone, want_ios in (
                    ("PRR i15-beta", True, first == 0), ("PRR i16-stable", True, first == 0),
                    ("PRR i14-stable", True, True), ("", True, True),          # unlabelled iPhone
                    ("PRR b62-beta", False, False), ("PRR b15-beta", False, False)):
                h = h_ios if iphone else {"idfv": ""}
                assert S.omp_ios_groups(h, build) == want_ios, (first, build)
                # through answer_for: an IDFV request with the label (or none)
                if iphone:
                    reply, info = S.answer_for(ios_request(IDFV, ask), times, schedule=cfg, build=build or None)
                else:
                    reply, info = S.answer_for(request("0123456789abcdef", ask), times, schedule=cfg, build=build)
                f = parse(payloads(reply)[0])
                assert f[3:6] == ([IOS[0]] if want_ios else [LG[0]]) * 3, (first, build, f[3:6])
                tag = "; ios;" if want_ios else "; ios groups as Android;" if iphone else None
                assert (tag in info) if tag else ("ios" not in info), (first, build, info)
                if iphone:                  # `cars` / `ios_cars` too
                    reply, info = S.answer_for(ios_request(IDFV, ask), times, schedule=one, build=build or None)
                    assert parse(payloads(reply)[0])[3:6] == (["OMP_GT4"] if want_ios
                                                              else ["PRR_L3_HYPERCAR"]) * 3, (first, build)
            # the label alone (no IDFV) counts as an iPhone
            reply, info = S.answer_for(request("0123456789abcdef", ask), times, schedule=cfg, build="PRR i15-beta")
            assert parse(payloads(reply)[0])[3] == (IOS[0] if first == 0 else LG[0]), (first, info)
        # league card on an i15 card build: its fields 4-6 are Android's groups (lib order)
        S.OMP_CARD_IOS_BUILD[0] = 15
        S.OMP_GROUPS_IOS_BUILD[0] = 15
        req = request("fedcba9876543212", ask)
        reply, info = S.answer_for(req, times, schedule=cfg, build="PRR i15-beta")
        assert parse(payloads(reply)[-1])[3:6] == LG[::-1] and "league card" in info, info
        reply, info = S.answer_for(req, times, schedule=cfg, build="PRR i14-stable")
        assert parse(payloads(reply)[0])[3:6] == [IOS[0]] * 3, info
        S.OMP_GROUPS_IOS_BUILD[0] = 0
        reply, info = S.answer_for(req, times, schedule=cfg, build="PRR i15-beta")
        assert parse(payloads(reply)[-1])[3:6] == IOS[::-1], info
        # MP's lobby check: an invite room's cars hold both platforms' groups
        cars = S.room_cars(cfg, 3, 10 ** 6, groups)
        assert set(groups["PRR_L3_HYPERCAR"]) <= set(cars) and set(groups[IOS[2]]) <= set(cars), cars
        # start-up check
        R = S.omp_groups_ios_refused
        assert R(0, False, 0) == "" and R(15, True, 15) == "" and R(15, "assets-ios", 0) == ""
        assert R(16, True, 15) == "" and "0 or a build" in R(-1, True, 0)
        assert "needs --asset-update-ios" in R(15, False, 0)
        assert "before --asset-update-ios-build 15" in R(14, True, 15)
    finally:
        (S.OMP_GROUPS_IOS_BUILD[0], S.OMP_CARD_BUILD[0], S.OMP_CARD_IOS_BUILD[0],
         S.OMP_CARD_TRACKS_BUILD[0]) = old


def league_card_ios(d, groups):
    """v6.65: the iOS port of omp-leaguecard@v6 (i15) from
    --omp-card-ios-build: the card's fields, 4-6 from `ios_leagues`."""
    S = server
    IOS = ["OMP_GT4", "LEAGUE_A_GTE_2016", "OMP_V1370_TOURNAMENT_001"]
    ev = dict(SCHEDULE, leagues=["OMP_GT4", "PRR_L2_GT3", "PRR_L3_HYPERCAR"], ios_leagues=IOS,
              league_titles=["C cars", "B cars", "A cars"])
    ev.pop("cars", None)
    cfg = S.load_schedule(write(d, "card-ios.json", ev), groups)
    old = S.OMP_CARD_BUILD[0], S.OMP_CARD_TRACKS_BUILD[0], S.OMP_CARD_IOS_BUILD[0], S.OMP_LEAGUES[0], S.OMP_STORE[0]
    try:
        S.OMP_CARD_BUILD[0], S.OMP_CARD_TRACKS_BUILD[0], S.OMP_CARD_IOS_BUILD[0] = 60, 62, 0
        assert not S.omp_card_build("PRR i15-beta") and not S.omp_card_tracks_build("PRR i15-beta")  # 0 = off
        S.OMP_CARD_IOS_BUILD[0] = 15
        assert S.omp_card_build("PRR i15-beta") and S.omp_card_build("PRR i16-stable")
        assert not S.omp_card_build("PRR i14-stable") and not S.omp_card_build("PRR b15-beta")
        assert S.omp_card_tracks_build("PRR i15-beta")              # the iOS port is v6 only
        S.OMP_CARD_TRACKS_BUILD[0] = 0
        assert S.omp_card_tracks_build("PRR i15-beta") and not S.omp_card_tracks_build("PRR b62-beta")
        S.OMP_CARD_TRACKS_BUILD[0] = 62
        # schedule_reply: the iPhone's own groups in lib order (A, B, C), titles, tracks, locks
        f = parse(S.schedule_reply(cfg, 10 ** 6, 1, True, card=({2, 3}, {1: 2}, {2: 7, 3: 17}), tracks=True))
        assert f[3:6] == IOS[::-1] and f[17] == "C cars|B cars|A cars", (f[3:6], f[17])
        assert f[33:36] == [0, 0, 2] and f[40] & 0xffffff == 6 | 7 << 8 | 17 << 16 and f[41] != 0, f[33:43]
        f = parse(S.schedule_reply(cfg, 10 ** 6, 1, card=({2, 3}, {})))          # Android: its own groups
        assert f[3:6] == ["PRR_L3_HYPERCAR", "PRR_L2_GT3", "OMP_GT4"], f[3:6]
        ic = S.load_schedule(write(d, "card-ios2.json", dict(
            {k: v for k, v in ev.items() if k != "ios_leagues"}, ios_cars="OMP_GT4")), groups)
        f = parse(S.schedule_reply(ic, 10 ** 6, 1, True, card=({2, 3}, {})))     # ios_cars: one group
        assert f[3:6] == ["OMP_GT4"] * 3 and f[40] == 6, f[3:6]
        # through answer_for: the label decides; 10548 picks from an iOS card build
        S.OMP_LEAGUES[0] = lg = S.OmpLeagues(os.path.join(d, "card-ios-lg.json"))
        S.OMP_STORE[0] = S.OmpStore()
        times = S.Times(os.path.join(d, "ti.json"), None, "PRR", False,
                        server_key=b"k" * 32, members_path=os.path.join(d, "mi.json"))
        req = request("fedcba9876543211", (10548, S.blob.u32(2, 0) + bytes(12)), (10536, b""))
        reply, info = S.answer_for(req, times, schedule=cfg, build="PRR i15-beta")
        member = times.members[next(iter(times.members))]
        f = parse(payloads(reply)[-1])
        assert f[3:6] == IOS[::-1] and "league card" in info and "titles and tracks" in info, info
        assert "card pick league 2 refused" in info and lg.served(member) == 1, info     # read, B locked
        reply, info = S.answer_for(req, times, schedule=cfg, build="PRR i14-stable")
        f = parse(payloads(reply)[-1])
        assert f[3:6] == ["OMP_GT4"] * 3 and f[40] == 0 and "card" not in info.split("card rating")[1], info
    finally:
        (S.OMP_CARD_BUILD[0], S.OMP_CARD_TRACKS_BUILD[0], S.OMP_CARD_IOS_BUILD[0],
         S.OMP_LEAGUES[0], S.OMP_STORE[0]) = old


def track_table_checks():
    """v7.26 (#1302): names from tables/track-names.csv for tracks the
    schedule doesn't name."""
    table = server.load_track_table(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                                 "tables", "track-names.csv"))
    assert table[113] == "Red Bull Ring GP (morning)" and table[190].startswith("Lime Rock"), (table[113], table[190])
    cfg = {"races": [{"name": "Bathurst (bathurst-24)", "track": 24}, {"track": 190}, {"track": 99999}]}
    old = server.TRACK_TABLE[0]
    try:
        server.TRACK_TABLE[0] = {}
        assert server.track_names(cfg) == {24: "Bathurst"} and server.unnamed_tracks(cfg) == [190, 99999]
        server.TRACK_TABLE[0] = table
        names = server.track_names(cfg)
        assert names[24] == "Bathurst", "the schedule's name wins"
        assert names[190] == table[190] and names[113] == "Red Bull Ring GP (morning)", "the table fills the rest"
        assert server.unnamed_tracks(cfg) == [99999], server.unnamed_tracks(cfg)
        assert server.track_names(None)[113] == "Red Bull Ring GP (morning)", "no schedule: the table alone"
        assert server.unnamed_tracks(None) == [] and server.unnamed_tracks({}) == [], "v7.28 (#1607): no schedule"
    finally:
        server.TRACK_TABLE[0] = old
    assert server.load_track_table("/nonexistent/track-names.csv") == {}


if __name__ == "__main__":
    floor, server.MIN_LAP_MS = server.MIN_LAP_MS, 0     # v5.82: main()'s cases use short made-up times
    try:
        main()
    finally:
        server.MIN_LAP_MS = floor
    floor_checks()
    min_lap_checks()
    print("floor checks passed")
    card_fields()
    print("card fields passed")
    with tempfile.TemporaryDirectory() as d:
        league_card(d, server.omp_groups(write(d, "o.dat", onlinemp(GROUPS))))
    print("league card passed")
    with tempfile.TemporaryDirectory() as d:
        league_card_ios(d, server.omp_groups(write(d, "o.dat", onlinemp(
            dict(GROUPS, PRR_L2_GT3=[530], PRR_L3_HYPERCAR=[559, 563])))))
    print("league card ios passed")
    with tempfile.TemporaryDirectory() as d:
        omp_groups_ios(d, server.omp_groups(write(d, "o.dat", onlinemp(
            dict(GROUPS, PRR_L2_GT3=[530], PRR_L3_HYPERCAR=[559, 563])))))
    print("omp groups ios passed")
    track_table_checks()
    print("track name table passed (v7.26, #1302)")
