#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.88 --omp-league-cars (issue #1271): each
league's car ids for rr3_mp_server.py v0.51 --league-cars.
- omp_league_cars: {"1", "2", "3"} = the window's `leagues` group (plus
  `ios_leagues`, or `ios_cars` in every league when the event has no
  `ios_leagues`), joined with the window of 20 min before (a phone's car
  list can be that old); no `leagues`, no groups or an unknown group: the
  league is left out (MP: any car);
- OmpLeagueCarsFile writes the file only when it changes, mode 0644, and
  nothing without a path ('off').

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_league_cars_test.py
"""
import json
import os
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402

GROUPS = {"NASCAR": [556, 557, 558], "GTE": [332, 349, 351], "F1": [576, 577, 579],
          "GT3": [600, 601], "OLD": [700], "IOS": [556, 332, 576, 800]}
RACES = [{"name": "Laguna Seca (laguna-seca-noon-21)", "track": 21, "laps": 3}] * 3
WEEK = 604800


def load(d, cfg, name="s.json"):
    p = os.path.join(d, name)
    json.dump(cfg, open(p, "w"))
    return server.load_schedule(p, GROUPS)


def main():
    with tempfile.TemporaryDirectory() as d:
        one = load(d, {"week": 1, "seconds": WEEK, "races": RACES, "cars": "NASCAR",
                       "leagues": ["NASCAR", "GTE", "F1"]}, "one.json")
        now = 1796000000
        got = server.omp_league_cars(one, now, GROUPS)
        assert got == {"1": [556, 557, 558], "2": [332, 349, 351], "3": [576, 577, 579]}, got
        # iPhones: ios_leagues joins each league's list; ios_cars (no ios_leagues) joins every league
        ios_l = load(d, {"week": 1, "seconds": WEEK, "races": RACES, "cars": "NASCAR",
                         "leagues": ["NASCAR", "GTE", "F1"], "ios_leagues": ["NASCAR", "GTE", "GT3"]}, "il.json")
        assert server.omp_league_cars(ios_l, now, GROUPS)["3"] == [576, 577, 579, 600, 601]
        ios_c = load(d, {"week": 1, "seconds": WEEK, "races": RACES, "cars": "NASCAR",
                         "leagues": ["NASCAR", "GTE", "F1"], "ios_cars": "IOS"}, "ic.json")
        got = server.omp_league_cars(ios_c, now, GROUPS)
        assert got["1"] == [332, 556, 557, 558, 576, 800] and 800 in got["2"] and 800 in got["3"], got
        # no leagues, no groups: nothing to check
        assert server.omp_league_cars(load(d, {"week": 1, "seconds": WEEK, "races": RACES, "cars": "NASCAR"},
                                           "nl.json"), now, GROUPS) == {}
        assert server.omp_league_cars(one, now, {}) == {}
        assert server.omp_league_cars(None, now, GROUPS) == {}
        # two windows: within 20 min of the change both weeks' cars count, then only the new
        two = load(d, {"seconds": WEEK, "races": RACES, "cars": "NASCAR", "events": [
            {"name": "a", "leagues": ["NASCAR", "GTE", "F1"]},
            {"name": "b", "leagues": ["OLD", "GTE", "GT3"]}]}, "two.json")
        start = (now // WEEK + 1) * WEEK            # a window change
        a = server.omp_event(two, start - 1)["name"]
        b = server.omp_event(two, start)["name"]
        assert a != b
        early = server.omp_league_cars(two, start + 60, GROUPS)
        later = server.omp_league_cars(two, start + server.OMP_LEAGUE_CARS_GRACE_S + 1, GROUPS)
        new = "OLD" if b == "b" else "NASCAR"
        old = "NASCAR" if b == "b" else "OLD"
        assert early["1"] == sorted(set(GROUPS[new]) | set(GROUPS[old])), early
        assert later["1"] == GROUPS[new], later
        assert early["2"] == later["2"] == GROUPS["GTE"]
        # the file: written once per change, 0644; 'off' writes nothing
        path = os.path.join(d, "data", "rr3-omp-league-cars.json")
        lines = []
        f = server.OmpLeagueCarsFile(path, lines.append)
        assert f.update(one, now, GROUPS) and json.load(open(path)) == server.omp_league_cars(one, now, GROUPS)
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o644
        assert not f.update(one, now + 15, GROUPS), "unchanged: not written again"
        assert f.update(ios_c, now, GROUPS) and 800 in json.load(open(path))["3"]
        assert len(lines) == 2 and "leagues 1, 2, 3" in lines[0], lines
        assert not server.OmpLeagueCarsFile(None).update(one, now, GROUPS)
    print("ok: --omp-league-cars: each league's cars, iPhone groups, 20 min overlap, written on change (v6.88, #1271)")


if __name__ == "__main__":
    main()
