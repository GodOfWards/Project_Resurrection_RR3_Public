#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.45 `league_races` (Tom 2026-11-23: C league
NASCAR on road courses while A and B keep the week's tracks).
- load: league_races must be 3 entries, each null or 3 races with track
  ids from ttk.dat and laps >= 1; set per event or file-wide; races of
  league_races count for the name check and the site's track names;
- 10536: the asking member's league gets its own races (fields 20-31),
  the others the event's;
- StartMatch: the room's served league picks the races; starters in
  different leagues get the event's races; no league_races: as before;
- the rotation slot is the same for every league.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_league_races_test.py
"""
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402

NOW = 1795480000
WEEK_RACES = [{"name": "Yas Marina (yasmarina-gp-noon-139)", "track": 139, "laps": 3},
              {"name": "Laguna Seca (laguna-seca-noon-21)", "track": 21, "laps": 3},
              {"name": "Leipzig (leipzig-noon-81)", "track": 81, "laps": 3}]
NASCAR = [{"name": "Daytona road course (daytona-roadcourse-noon-95)", "track": 95, "laps": 3},
          {"name": "Indianapolis road course (indianapolis-roadcourse-noon-32)", "track": 32, "laps": 3},
          {"name": "Laguna Seca (laguna-seca-noon-21)", "track": 21, "laps": 3}]
CFG = {"week": 9, "seconds": 604800, "period": 300, "races": WEEK_RACES,
       "leagues": ["OMP_L1", "OMP_L2", "OMP_L3"], "league_races": [NASCAR, None, None]}
M = server.FIRST_MEMBER


def load(d, cfg, name="s.json"):
    p = os.path.join(d, name)
    json.dump(cfg, open(p, "w"))
    return server.load_schedule(p)


def tracks_10536(cfg, league):
    """Fields 20-31 of a 10536 reply: (track, laps, w, w) x 3."""
    r = server.schedule_reply(cfg, NOW, league=league)
    i = 12                                          # fields 1-3
    for _ in range(3):                              # fields 4-6: strings
        i += 4 + struct.unpack_from("<I", r, i)[0]
    i += 11 * 4                                     # 7-17
    i += 4 + struct.unpack_from("<I", r, i)[0]      # 18
    i += 4                                          # 19
    return [struct.unpack_from("<4I", r, i + 16 * k)[0] for k in range(3)]


def start_track(cfg, members):
    rows = b"".join(struct.pack("<2I", m, 556) for m in members)
    p = struct.pack("<8I", 7469, 0, 0, 9, 0, 1, 0, len(members)) + rows + bytes(24)
    r, info = server.start_match_reply(cfg, p, NOW, store=server.OmpStore(log=lambda *_: None))
    return struct.unpack("<9I", r)[1], info


def main():
    with tempfile.TemporaryDirectory() as d:
        cfg = load(d, CFG)
        for bad, why in (([NASCAR, None], "list of 3 entries"), ([NASCAR[:2], None, None], "exactly 3 races"),
                         ([[dict(NASCAR[0], track=1)] + NASCAR[1:], None, None], "not a track id"),
                         ([[dict(NASCAR[0], laps=0)] + NASCAR[1:], None, None], "laps must be 1")):
            try:
                load(d, dict(CFG, league_races=bad), "bad.json")
                raise AssertionError(f"accepted {why}")
            except ValueError as e:
                assert why in str(e), (why, e)
        try:
            load(d, dict(CFG, league_races=[[dict(NASCAR[0], name="Daytona road course (x-96)")]
                                            + NASCAR[1:], None, None]), "bad.json")
            raise AssertionError("name check skipped league_races")
        except ValueError as e:
            assert "names track 96" in str(e), e
        names = server.track_names(cfg)
        assert names[95] == "Daytona road course" and names[32] == "Indianapolis road course", names
        per = load(d, dict(CFG, league_races=None, events=[{"name": "W5", "league_races": [NASCAR, None, None]},
                                                           {"name": "W6"}]), "e.json")
        del CFG["league_races"]
        assert per["_events"][0]["league_races"][0] == NASCAR and per["_events"][1].get("league_races") is None
        print("ok: load and names")

        assert tracks_10536(cfg, 1) == [95, 32, 21], tracks_10536(cfg, 1)
        assert tracks_10536(cfg, 2) == [139, 21, 81] and tracks_10536(cfg, 3) == [139, 21, 81]
        print("ok: 10536 sends the league's own races")

        saved = server.OMP_LEAGUES[0]
        try:
            server.OMP_LEAGUES[0] = lg = server.OmpLeagues(log=lambda *_: None)
            lg.data = {str(M + 1): {"served": 1}, str(M + 2): {"served": 1}, str(M + 3): {"served": 3},
                       str(M + 4): {"served": 3}}
            slot = server.omp_current_race(cfg, NOW)
            t, info = start_track(cfg, [M + 1, M + 2])
            assert t == NASCAR[slot]["track"], (t, info)
            t, _ = start_track(cfg, [M + 3, M + 4])
            assert t == WEEK_RACES[slot]["track"], t
            t, _ = start_track(cfg, [M + 1, M + 3])                 # mixed: the event's
            assert t == WEEK_RACES[slot]["track"], t
            plain = load(d, dict(CFG), "p.json")
            t, _ = start_track(plain, [M + 1, M + 2])
            assert t == WEEK_RACES[slot]["track"], t
        finally:
            server.OMP_LEAGUES[0] = saved
        print("ok: StartMatch takes the room's league's races")
    print("all checks passed")


if __name__ == "__main__":
    main()
