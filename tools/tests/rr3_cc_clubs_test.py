#!/usr/bin/env python3
"""Checks tools/rr3_clubs.py v1.11 and its use in tools/rr3_cc_server.py
v7.45 (issue #1269, clubs v1 core and the tracks / car groups follow-up)
with made-up data (no game, no network):
- the pure parts: classify (finished by time, running by laps then the
  last lap's time, dnf, dsq, dns), apply_penalties (time, dsq, a result
  set by hand; the stored rows untouched), round_points (full grid = the
  starters for P1, F1, custom, the fastest-lap bonus), standings (drop
  rounds from drops_from, a DSQ never dropped, countback, withdrawn
  drivers keep their points), result_rows (a quitter and a disconnected
  phone are DNF, a phone with laps but no finish is running, noshow and
  missing entrants DNS, left-out drivers DNS with the reason; v1.10: a
  "left" row with a cut_ms at or after the first finisher's time was cut
  off by the 30 s countdown: running, by laps, with a note; no time, an
  earlier time or no finisher: DNF), pay_league, start_grid (v1.11:
  standings, reverse top N, manual, random; seeded draws),
  the .ics feed (v1.2, #1362: its UIDs name CC's --site-host);
- hosts and clubs: only a host creates (at most 3), names checked (no
  links, length), request / approve (with its popup), invite / accept,
  admins can't remove admins, the owner can, leaving, transfer to a host;
  frozen clubs are read-only for club admins, staff rename / freeze /
  delete / restore;
- tracks (v1.1): tables/track-names.csv names every track id the game's
  schedule accepts (circuit, course, time of day), every such id has a
  grid row, ids marked online=no are left out (listed with why), options
  sorts them by circuit;
- car groups (v1.1): group_uptake per group (a list since the group
  shipped, racers who loaded one, blocking racers, iPhones / unseen
  racers don't block, nothing measured yet); the repo's ship-date table
  covers every PRR_ group of tools/rr3-omp-groups.json; --asset-uptake-
  report's "Car groups" lines; CC's hourly verdicts (clubs_group_verdicts);
  set_uptake keeps a passed group (shown to staff);
- car groups (v1.3, decision 19): shipped_lists; a PRR_ group is usable once shipped (a date and a list offered since),
  while the global check still fails; v1.4: no staff approval, a wide
  stock PR spread is noted in why but doesn't block, an EA group is never
  usable nor listed, admin/groups is gone (404), an approval left in an
  older data file is ignored; options lists the waiting groups with why;
  v1.5: no per-entrant uptake check: registering works with no
  --asset-uptake record of the member, the dashboard has no
  "group_loaded", entrants no "needs_update", the window serves the
  group to every entrant (the phone CC passes is ignored), room open
  leaves nobody out for the data update;
- v1.8 (Tom 2026-12-10): the Admin tab's groups (admin/clubs) have no
  "on_phones" / "on_phones_why"; a passing verdict is still kept in
  uptake_ready;
- car groups (v1.6, Tom 2026-12-08): an EA group is usable when balanced
  (every car has a stock PR, spread at most 0.5, no ship date), refused
  with the spread (or the cars without a PR) otherwise; options and the
  staff view list the balanced EA groups (with "name" and "ea") but not
  the others, sorted by name; a championship on the 2024 F1 group pays
  like its PR band; group_title: PRR_ prefix dropped, the name table
  ("F1 2024"), a make the cars share, else the key with spaces;
- championships: car groups ready, 5 running per club, entry cap,
  register needs a club member on b62+ (unknown build refused), withdraw;
  "Next season" duplicates;
- rounds: point 7's checks (1 h-90 days, laps, lead, track too small, 7 a
  week per club, 3 overlapping on the server, a clash inside the club);
  the room entry appears at T - 24 h (private, members, cars, round,
  overflow false, payout league), the entry list freezes at room open
  (an old build left out, min_players = half + 1); the 10536 car-list
  window serves the group in fields 4-6 and the payout league in field
  32 to entrants only; the two popups (reminder, room open) once each,
  change popups once; edits in the last 24 h use the one reschedule;
  cancel; not held below the minimum; reschedule once, then drop;
- the starting grid (v1.11, decision 20): round_grid checks, set in the
  last 24 h without a reschedule, frozen with the room (manual order, a
  left-out driver dropped, the rest a draw), refused after; the room
  entry's "grid", the round page's start_grid and the grid_frozen log
  line; standings and reverse after a held round; the championship
  default (checked, copied to the next season, a draw in its round 1);
  a new date clears the grid;
- settling through CC: StartMatch on a club room stores round_settle
  (10 min after the first finisher, else estimated length + 30 min), the
  settled record is copied into the round (finished, running by laps,
  DNS; CC v7.44: an own status-2 row with a time is stored as cut_ms and
  the car is running, cut off), standings follow, penalties change them, the 7-day lock (staff
  exempt);
- the API through web_answer: public clubs, club, championship, round,
  .ics (text/calendar bytes), options; logged in me/clubs, POST needs
  X-PRR; staff-only admin/clubs.

Usage: python3 tools/tests/rr3_cc_clubs_test.py
"""
import json
import os
import struct
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_clubs as clubs  # noqa: E402

CFG = {"week": 7, "seconds": 604800, "cars": "G1", "period": 300, "leagues": ["G1", "G2", "G3"],
       "races": [{"name": "Bathurst", "track": 24, "laps": 3}, {"name": "Laguna Seca", "track": 21, "laps": 3},
                 {"name": "Sebring", "track": 202, "laps": 3}]}
PR = {101: ("GT Car A", 60.1), 102: ("GT Car B", 60.4), 201: ("Fast A", 100.0), 202: ("Fast B", 98.0),
      301: ("Slow A", 30.0), 302: ("Slow B", 30.2), 303: ("Slow C", 31.0),
      401: ("2024 Mercedes-AMG F1 W15", 90.1), 402: ("2024 Ferrari SF-24", 90.5)}
# v1.6: EA_GROUP is unbalanced (spread 1.0), OMP_V1310_TOURNAMENT_006 balanced (0.4), EA_NO_PR has a car
# without a stock PR; G1-G3 (one car each, the OMP schedule's) are balanced EA groups too
GROUPS = {"PRR_GT3_TEST": [101, 102], "PRR_WIDE": [201, 202], "EA_GROUP": [301, 302, 303], "G1": [301], "G2": [101],
          "G3": [201], "OMP_V1310_TOURNAMENT_006": [401, 402], "EA_NO_PR": [401, 999]}
EA_OK = ["OMP_V1310_TOURNAMENT_006", "G1", "G2", "G3"]                 # v1.6: listed, by name ("F1 2024", "G1", ...)


def prr(gs):
    """The PRR_ keys of a group list, in its order."""
    return [g["key"] for g in gs if not g["key"].startswith("EA") and g["key"] not in EA_OK]


def row(m, st, t=None, laps=0, at=None, best=None):
    return {"member": m, "status": st, "time_ms": t, "laps": laps, "at_ms": at, "best_ms": best}


def check_tables():
    """v1.1: the repo's tables/track-names.csv and omp-group-shipped.csv."""
    import csv
    tables = os.path.join(HERE, "..", "..", "tables")
    names = clubs.load_track_names(os.path.join(tables, "track-names.csv"))
    grid = {int(r["track_id"]): r for r in csv.DictReader(open(os.path.join(tables, "track-grid-spots.csv")))}
    missing = sorted(t for t in clubs.TRACK_IDS if t not in names)
    assert not missing, f"track ids the schedule accepts with no name: {missing}"
    assert not [t for t in clubs.TRACK_IDS if t not in grid], "every schedule track has a grid row"
    for t, r in names.items():
        assert r["time"] in clubs.TIMES_OF_DAY and r["circuit"] and r["online"] in ("yes", "no"), (t, r)
        assert r["online"] == "yes" or r["why_not"], f"track {t}: online=no needs why_not"
        assert t not in grid or grid[t]["layout"] == r["layout"], f"track {t}: layout differs from the grid table"
    seen = {}
    for t, r in names.items():          # no two listed ids look the same on the site
        if r["online"] == "yes" and t in clubs.TRACK_IDS:
            k = (r["circuit"], r["course"], r["time"])
            assert k not in seen, f"tracks {seen.get(k)} and {t} have the same name {k}"
            seen[k] = t
    out = {}
    tr = clubs.load_tracks(os.path.join(tables, "track-grid-spots.csv"), {24: "Old name"},
                           table=os.path.join(tables, "track-names.csv"), out=out)
    assert tr[24]["name"] == "Bathurst (noon)" and tr[198]["name"] == "Bathurst (night)", "the table wins"
    assert tr[207] == {"name": "Sebring Johnson Club (morning)", "seats": 14, "circuit": "Sebring",
                       "course": "Johnson Club", "time": "morning"}, tr[207]
    assert set(out) == {29, 143} and 29 not in tr and "22" in out[29]["why"], out
    assert len(tr) == len([t for t in clubs.TRACK_IDS if int(grid[t]["seats"] or 0) >= 2]) - 2
    old = clubs.load_tracks(os.path.join(tables, "track-grid-spots.csv"), {24: "Bathurst"})
    assert old[24]["name"] == "Bathurst" and old[101]["name"] == "Bathurst Circuit (101)", "v1.0 without the table"
    shipped = clubs.load_group_shipped(os.path.join(tables, "omp-group-shipped.csv"))
    ours = [k for k in json.load(open(os.path.join(HERE, "..", "rr3-omp-groups.json"))) if k.startswith("PRR_")]
    # every PRR_ group has a ship date, except one added and not shipped yet: the deploy coordinator
    # adds its omp-group-shipped.csv row when it ships (PRR_GT3_2018_22, #1270 decision 5 update)
    assert set(shipped) <= set(ours), "a ship date for a group not in rr3-omp-groups.json"
    assert set(ours) - set(shipped) <= {"PRR_GT3_2018_22"}, "every PRR_ group in rr3-omp-groups.json has a ship date"
    assert shipped["PRR_GT3_2018_19"] == clubs.parse_start("2026-12-01T00:00Z")
    print("ok: track names, grid rows, left-out ids, group ship dates")


def check_uptake():
    """v1.1: group_uptake per group."""
    T, D = 1796083200, 86400
    up = {"since": T - 10 * D, "lists": {
        "old": {"offered": T - 5 * D, "members": {"1": {"pack": T - 5 * D, "restart": T - 5 * D},
                                                   "2": {"pack": T - 5 * D, "restart": T - 5 * D}}},
        "new": {"offered": T + 60, "members": {"1": {"offered": T + 60, "pack": T + 100, "restart": T + 200},
                                               "2": {"offered": T + 70, "pack": T + 90}}},
        "ios": {"offered": T + 300, "members": {"3": {"offered": T + 300, "pack": T + 400, "restart": T + 500}}}},
        "seen": {}}
    sh = {"OLD": T - 6 * D, "NEW": T, "LATER": T + 2 * D}
    v = clubs.group_uptake(up, {1, 2, 3, 4}, sh, T + D)
    assert v["OLD"][0] and "3 recent racer(s)" in v["OLD"][1], v       # 1, 2 (old list), 3 (ios list); 4 not seen
    assert not v["NEW"][0] and "1 recent racer(s) haven't" in v["NEW"][1], v     # 2: pack, no restart
    assert not v["LATER"][0] and "no list since" in v["LATER"][1], v
    up["lists"]["new"]["members"]["2"]["restart"] = T + 999
    assert clubs.group_uptake(up, {1, 2, 3, 4}, sh, T + D)["NEW"][0]
    up["since"] = T + 3 * D                                           # tracking began after: nothing counts
    assert not clubs.group_uptake(up, {1}, {"OLD": T - 6 * D}, T + 4 * D)["OLD"][0]
    print("ok: group_uptake per group")


def check_shipped_pure():
    """v1.3: shipped_lists; v1.5: a shipped group passes group_ready with no
    per-member record (no member_group / phone_state any more)."""
    T, D = 1796083200, 86400
    up = {"since": T - 10 * D, "seen": {}, "lists": {
        "old": {"offered": T - 5 * D, "members": {"1": {"pack": T - 5 * D, "restart": T - 5 * D}}},
        "new": {"offered": T + 60, "members": {}}}}
    assert [id(e) for e in clubs.shipped_lists(up, T)] == [id(up["lists"]["new"])]
    assert len(clubs.shipped_lists(up, T - 6 * D)) == 2 and clubs.shipped_lists(None, T) == []
    cc = clubs.Clubs(ctx=clubs.Ctx(groups=lambda: GROUPS, car_pr=PR, uptake=lambda: up))
    cc.set_uptake({}, T, {"PRR_GT3_TEST": T})
    assert cc.group_ready("PRR_GT3_TEST") == (True, "PRR_ group, shipped"), "nobody has loaded it: still usable"
    assert not hasattr(cc, "member_group") and not hasattr(clubs, "phone_state")
    print("ok: shipped groups usable by everyone (no per-entrant check)")


def check_ea_groups():
    """v1.6 (#1269, Tom 2026-12-08): ea_ready (balanced = every car has a
    stock PR and the spread is at most 0.5, the bound included) and
    group_title (PRR_ prefix dropped, the name table, a make the cars
    share, else the key)."""
    info = lambda cars, pr: clubs.group_info("EA_X", cars, pr)
    pr = {1: ("2023 Porsche 911 GT3 Cup", 70.0), 2: ("2023 Porsche 718 Cayman", 70.5),
          3: ("2021 Porsche 911 RSR", 70.2), 4: ("2023 BMW M4 GT4", 70.1), 5: ("Mystery car", 70.0)}
    assert clubs.ea_ready(info([1, 2], pr)) == (True, "EA group, balanced (stock PR spread 0.5)"), "0.5 is allowed"
    assert clubs.ea_ready(info([1, 2, 3], {**pr, 2: ("x", 70.51)}))[0] is False
    assert clubs.ea_ready(info([1, 9], pr)) == \
        (False, "EA group: no stock PR for car(s) 9 in car-pr.csv, so its balance can't be checked")
    assert clubs.ea_ready(info([], pr)) == (False, "EA group with no cars")
    title = lambda key, cars=(): clubs.group_info(key, list(cars), pr)["name"]
    assert title("PRR_F1_2020") == "F1 2020" and clubs.group_title("PRR_GT3_2018_19") == "GT3 2018 19"
    assert title("OMP_V1310_TOURNAMENT_006", [4]) == "F1 2024", "the table wins over the cars"
    assert title("EA_X", [1, 2]) == "2023 Porsche" and title("EA_X", [1, 3]) == "Porsche", "a shared make"
    assert title("EA_X", [1, 4]) == "EA X" and title("EA_X", [1, 5]) == "EA X" and title("EA_X") == "EA X"
    assert clubs.group_title(None) == "" and clubs.is_prr("PRR_A") and not clubs.is_prr("OMP_V1") \
        and not clubs.is_prr(None)
    print("ok: EA groups: balance rule and readable names")


def check_pure():
    cl = clubs.classify([row(1, "dnf"), row(2, "running", laps=10, at=900000), row(3, "finished", 1000000),
                         row(4, "running", laps=11, at=990000), row(5, "finished", 999000), row(6, "dns"),
                         row(7, "running", laps=10, at=890000), row(8, "dsq")])
    assert [r["member"] for r in cl] == [5, 3, 4, 7, 2, 1, 8, 6], cl
    assert [r["pos"] for r in cl] == [1, 2, 3, 4, 5, None, None, None]
    rows = [row(1, "finished", 600000, 5, best=110000), row(2, "finished", 601000, 5, best=109000),
            row(3, "dnf"), row(4, "dns")]
    p = clubs.apply_penalties(rows, [{"type": "time", "member": 1, "ms": 5000}])
    assert [r["member"] for r in p] == [2, 1, 3, 4] and p[1]["penalty_ms"] == 5000, p
    assert rows[0]["time_ms"] == 600000, "the stored rows are never changed"
    p = clubs.apply_penalties(rows, [{"type": "dsq", "member": 2}])
    assert [(r["member"], r["status"], r["pos"]) for r in p] == [(1, "finished", 1), (3, "dnf", None),
                                                                (2, "dsq", None), (4, "dns", None)], p
    p = clubs.apply_penalties(rows, [{"type": "result", "member": 3, "status": "finished", "time_ms": 599000,
                                      "laps": 5}])
    assert p[0]["member"] == 3 and p[0]["manual"], p
    full = clubs.round_points(clubs.classify(rows), {"points": "full_grid"})
    assert full == {1: 3, 2: 2, 3: 0, 4: 0}, full            # 3 starters (DNF included), DNS not
    assert clubs.round_points(clubs.classify(rows), {"points": "f1"}) == {1: 25, 2: 18, 3: 0, 4: 0}
    assert clubs.round_points(clubs.classify(rows), {"points": "custom", "custom": [5]}) == {1: 5, 2: 0, 3: 0, 4: 0}
    fl = clubs.round_points(clubs.classify(rows), {"points": "f1", "fl_bonus": True})
    assert fl[2] == 19 and fl[1] == 25, fl                  # member 2 has the best lap
    # standings: drops, DSQ not droppable, countback, withdrawn
    champ = {"points": "f1", "drops": 1, "drops_from": 3, "entrants": {"1": 0, "2": 0}, "withdrawn": {"3": 0}}
    rA = [row(1, "finished", 1), row(2, "finished", 2), row(3, "finished", 3)]
    rB = [row(2, "finished", 1), row(1, "finished", 2), row(3, "dnf")]
    rC = [row(1, "finished", 1), row(2, "finished", 2)]
    held = [({"id": n, "n": n}, clubs.classify(x)) for n, x in ((1, rA), (2, rB))]
    st = clubs.standings(champ, held, lambda m: f"P{m}")
    # same points, same countback (a win and a 2nd each): the better result in the latest round
    assert [(r["member"], r["points"]) for r in st] == [(2, 43), (1, 43), (3, 15)], st
    held3 = held + [({"id": 3, "n": 3}, clubs.apply_penalties(rC, [{"type": "dsq", "member": 2}]))]
    st = clubs.standings(champ, held3, lambda m: f"P{m}")
    by = {r["member"]: r for r in st}
    # 3 rounds held, drops_from 3: each driver's worst round is dropped, never a DSQ
    assert by[1]["points"] == 50 and by[1]["results"][1]["dropped"], by[1]          # 25 + (18) + 25
    assert by[2]["points"] == 25 and by[2]["results"][0]["dropped"], by[2]          # (18) + 25 + DSQ 0
    assert not by[2]["results"][2]["dropped"], "a DSQ round is never dropped"
    assert by[3]["withdrawn"] and by[3]["points"] == 15, by[3]
    # result_rows
    rec = {"id": 9, "laps": 5, "players": [
        {"member": 11, "status": "finished", "time_ms": 500000, "car": 101, "laps_ms": [100000] * 5,
         "best_lap_ms": 99000},
        {"member": 12, "status": "dnf", "code": 0, "car": 102, "laps_ms": [101000] * 4},
        {"member": 13, "status": "dnf", "code": 3, "car": 102, "laps_ms": [101000] * 4},
        {"member": 14, "status": "left", "code": 2, "car": 102, "laps_ms": [101000] * 2},
        {"member": 15, "status": "noshow", "car": 101},
        {"member": 16, "status": "dnf", "code": 0, "car": 101, "laps_ms": [102000] * 4},
        # v1.10: cut off by the game's 30 s countdown (own status-2 row with the winner's time + 30 s)
        {"member": 19, "status": "left", "code": 2, "car": 101, "laps_ms": [104000] * 4, "cut_ms": 530000},
        {"member": 20, "status": "left", "code": 2, "car": 101, "laps_ms": [104000] * 4, "cut_ms": 499000}]}
    rr = clubs.result_rows(rec, [11, 12, 13, 14, 15, 16, 17, 19, 20], {}, {"18": "left out: old build"})
    got = [(r["member"], r["status"], r["pos"]) for r in rr]
    assert got == [(11, "finished", 1), (12, "running", 2), (16, "running", 3), (19, "running", 4),
                   (13, "dnf", None), (14, "dnf", None), (20, "dnf", None), (15, "dns", None), (17, "dns", None),
                   (18, "dns", None)], got
    assert rr[1]["laps"] == 4 and rr[-1]["note"] == "left out: old build"
    assert rr[3]["laps"] == 4 and rr[3]["note"] == "cut off 30 s after the leader", rr[3]
    # a cut-off car with no lap rows is still running (0 laps, last of the running); no finisher: no cut-off
    rr = clubs.result_rows({"laps": 5, "players": [rec["players"][0], dict(rec["players"][6], laps_ms=[])]}, [], {}, {})
    assert [(r["member"], r["status"], r["laps"]) for r in rr] == [(11, "finished", 5), (19, "running", 0)], rr
    rr = clubs.result_rows({"laps": 5, "players": [rec["players"][6]]}, [], {}, {})
    assert rr[0]["status"] == "dnf", "a cut-off needs a finisher's time"
    assert clubs.pay_league([60.1, 60.4]) == 2 and clubs.pay_league([30]) == 1 and clubs.pay_league([100]) == 3
    assert clubs.clean_text("see www.x.com", 40)[1] == "name: no links"
    assert clubs.clean_text("x" * 41, 40)[1] == "name: at most 40 characters"
    assert clubs.week_of(1796688000 + 43200) == 1796601600      # Tue 2026-12-08 12:00 -> Mon 2026-12-07
    # v1.11 (decision 20, point 10): start_grid
    sg = clubs.start_grid
    drv, ranked = [1, 2, 3, 4, 5, 6, 7], [5, 3, 1, 7, 99]       # 99 isn't racing: ignored; 2, 4, 6 unranked
    rest = sg("standings", 0, drv, ranked, seed="r-1")[4:]
    assert sg("standings", 0, drv, ranked, seed="r-1")[:4] == [5, 3, 1, 7] and sorted(rest) == [2, 4, 6]
    assert sg("standings", 0, drv, ranked, seed="r-1") == sg("standings", 0, drv, ranked, seed="r-1"), "seeded"
    assert sg("reverse", 3, drv, ranked, seed="r-1") == [1, 3, 5, 7] + rest
    assert sg("reverse", 0, drv, ranked, seed="r-1") == [7, 1, 3, 5] + rest, "0 = all the ranked"
    assert sg("reverse", 9, drv, ranked, seed="r-1") == [7, 1, 3, 5] + rest, "N over the ranked = all"
    assert sg("manual", 0, drv, ranked, [6, 42, 1], seed="r-1") == [6, 1, 5, 3, 7] + [m for m in rest if m != 6]
    assert sg("manual", 0, drv, ranked, None, seed="r-1") == sg("standings", 0, drv, ranked, seed="r-1")
    rnd = sg("random", 0, drv, ranked, seed="r-1")
    assert sorted(rnd) == drv and rnd == sg("random", 0, drv, [], seed="r-1") and rnd != drv
    assert sorted(sg("standings", 0, drv, [], seed="r-2")) == drv, "round 1: a draw of everyone"
    assert sg("standings", 0, [], ranked) == []
    print("ok: classification, penalties, points, standings, result rows, start_grid")


def main():
    saved = (server.CUSTOM_ROOMS[0], server.CLUBS[0], server.OMP_STORE[0], server.OMP_GROUPS[0],
             server.OMP_LEAGUES[0], server.RR3_LINK_BUILD[0], dict(server.MEMBER_BUILDS), server.ASSETS_READY[0],
             server.OMP_LAPS[0], server.ASSET_UPTAKE[0])
    try:
        check_pure()
        check_tables()
        check_uptake()
        check_shipped_pure()
        check_ea_groups()
        with tempfile.TemporaryDirectory() as d:
            check_report(d)
        with tempfile.TemporaryDirectory() as d:
            check_flow(d)
    finally:
        (server.CUSTOM_ROOMS[0], server.CLUBS[0], server.OMP_STORE[0], server.OMP_GROUPS[0],
         server.OMP_LEAGUES[0], server.RR3_LINK_BUILD[0], builds, server.ASSETS_READY[0],
         server.OMP_LAPS[0], server.ASSET_UPTAKE[0]) = saved
        server.MEMBER_BUILDS.clear()
        server.MEMBER_BUILDS.update(builds)
    print("all checks passed")


def check_report(d):
    """v6.93: --asset-uptake-report's "Car groups" lines and CC's hourly
    verdicts (clubs_group_verdicts) from files."""
    T = 1796083200
    up, res, shp = (os.path.join(d, f) for f in ("uptake.json", "results.jsonl", "shipped.csv"))
    json.dump({"since": T - 86400, "seen": {}, "lists": {"x" * 32: {"offered": T + 60, "members": {
        str(server.FIRST_MEMBER): {"offered": T + 60, "pack": T + 70, "restart": T + 200}}}}}, open(up, "w"))
    with open(res, "w") as f:
        f.write(json.dumps({"id": 1, "settled": T + 3600, "players": [{"member": server.FIRST_MEMBER}]}) + "\n")
    with open(shp, "w") as f:
        f.write("group,shipped\nPRR_A,2026-12-01T00:00Z\nPRR_B,2026-12-05T00:00Z\n")
    sh = clubs.load_group_shipped(shp)
    text, ok = server.asset_uptake_report(up, res, now=T + 7200, shipped=sh)
    assert ok and "Car groups" in text and "PRR_A (shipped 2026-12-01 00:00 UTC): yes" in text, text
    assert "PRR_B (shipped 2026-12-05 00:00 UTC): no" in text, text
    assert "Car groups" not in server.asset_uptake_report(up, res, now=T + 7200)[0], "only when asked"
    a = types.SimpleNamespace(asset_uptake=up, omp_results=res, clubs_groups_shipped=shp)
    assert server.clubs_shipped(a) == sh, "v7.10: the ship dates for Clubs"
    ok, v = server.clubs_group_verdicts(a, T + 7200)
    assert ok and v["PRR_A"][0] and not v["PRR_B"][0], v
    a.asset_uptake = "off"
    assert server.clubs_group_verdicts(a, T + 7200) == (False, {})
    a.asset_uptake = os.path.join(d, "missing.json")
    ok, v = server.clubs_group_verdicts(a, T + 7200)
    assert not ok and not v["PRR_A"][0] and "could not be read" in v["PRR_A"][1], v
    print("ok: --asset-uptake-report car groups, hourly verdicts")


def check_flow(d):
    times = server.Times(os.path.join(d, "times.json"), None, "PRR", False,
                         server_key=server.load_server_key(os.path.join(d, "server.key")),
                         members_path=os.path.join(d, "members.json"),
                         usernames_path=os.path.join(d, "usernames.json"))
    friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
    keys = {n: f"{n:x}".rjust(16, "a") for n in range(1, 30)}
    M = {n: times.member_id(k) for n, k in keys.items()}
    K = {M[n]: keys[n] for n in keys}
    for n in keys:
        times.set_username(keys[n], f"Driver{n}")
        server.remember_member_build(M[n], "PRR b62-stable")
    staff, host, other = M[1], M[2], M[3]
    server.remember_member_build(M[9], "PRR b61-stable")              # an old build
    server.MEMBER_BUILDS.pop(M[10], None)                              # never seen since the start
    times.admins = frozenset({staff})
    server.RR3_LINK_BUILD[0] = 62
    server.OMP_GROUPS[0] = GROUPS
    server.OMP_LEAGUES[0] = server.OmpLeagues(log=lambda *_: None)
    server.OMP_STORE[0] = server.OmpStore(log=lambda *_: None)
    server.OMP_LAPS[0] = server.OmpLaps()
    server.ASSETS_READY[0] = False
    UP = {"since": int(time.time()) - 30 * 86400, "lists": {}, "seen": {}}     # v1.3: the --asset-uptake record
    server.ASSET_UPTAKE[0] = types.SimpleNamespace(data=UP)
    a = types.SimpleNamespace(clubs_car_pr=os.path.join(d, "none.csv"), clubs_tracks=os.path.join(d, "none.csv"))
    server.SITE_HOST[0] = "clubs.example.org"           # v7.01 (#1362): --site-host reaches the .ics
    ctx = server.clubs_ctx(a, times, lambda: {M[20]}, None, CFG)
    server.SITE_HOST[0] = "site.example.org"
    assert ctx.site_host == "clubs.example.org" and clubs.Ctx().site_host == "example.com"
    ctx.car_pr = PR
    assert ctx.tracks[24]["seats"] == 44 and ctx.tracks[207]["seats"] == 14, "the repo's grid table"
    assert ctx.tracks[24]["name"] == "Bathurst (noon)" and "Sebring Johnson" in ctx.tracks[207]["name"]
    assert 29 not in ctx.tracks and 29 in ctx.tracks_out, "track-names.csv: online=no left out"
    assert ctx.name(M[20]) == "Player" and ctx.name(M[4]) == "Driver4"
    assert ctx.find("driver4") == M[4]
    assert ctx.build_ok(M[9]) == (False, "club rounds need Android b62 or later (you have b61)")
    assert ctx.build_ok(M[10])[0] is False and ctx.build_ok(M[10], strict=False)[0] is True
    NOW = [int(time.time()) // 60 * 60]
    cc = clubs.Clubs(os.path.join(d, "clubs.json"), os.path.join(d, "clubs-log.jsonl"), ctx)
    server.CLUBS[0] = cc
    live, cars, roomsf = (os.path.join(d, f) for f in ("live.json", "cars.json", "rooms-clubs.json"))
    server.CUSTOM_ROOMS[0] = server.CustomRooms(None, live, cars, CFG, lambda *_: None, None,
                                                cc.source(lambda: NOW[0]))
    names = server.track_names(CFG)

    def web(method, what, m=None, body=None, hdr=True):
        h = {"X-PRR": "1"} if hdr else {}
        if m is not None:
            h["Cookie"] = f"prr_session={friends.new_session(K[m], NOW[0])}"
        raw = json.dumps(body).encode() if body is not None else b""
        code, extra, data, info = server.web_answer(method, "/prr/api/" + what, {}, h, raw, "9.9.9.9", times,
                                                    friends, now=NOW[0], store=server.OMP_STORE[0],
                                                    track_names=names)
        return code, data, extra

    def adm(m, cid, action, body):
        return web("POST", f"clubs/{cid}/admin/{action}", m, body)

    # --- hosts and clubs ---------------------------------------------------------------------------
    assert web("POST", "host/clubs", host, {"name": "Southern Cross"})[0] == 403, "not a host yet"
    assert web("POST", "admin/hosts", host, {"member": host, "grant": True})[0] == 403, "staff only"
    assert web("POST", "admin/hosts", staff, {"member": host, "grant": True}, hdr=False)[0] == 403, "X-PRR"
    assert web("POST", "admin/hosts", staff, {"member": host, "grant": True})[0] == 200
    code, data, _ = web("POST", "host/clubs", host, {"name": "Visit www.spam.com"})
    assert code == 400 and "no links" in data["error"], data
    code, data, _ = web("POST", "host/clubs", host, {"name": "Southern Cross", "desc": "GT racing\n<b>x</b>"})
    assert code == 200, data
    cid = data["id"]
    for i in range(2):
        assert web("POST", "host/clubs", host, {"name": f"Spare {i}"})[0] == 200
    code, data, _ = web("POST", "host/clubs", host, {"name": "Fourth"})
    assert code == 409 and "at most 3" in data["error"], data
    # members: request / approve (popup), invite / accept
    code, data, _ = web("POST", f"me/clubs/{cid}/request", M[4], {})
    assert code == 200 and data["state"] == "requested", data
    assert adm(M[4], cid, "approve", {"member": M[4]})[0] == 403, "not an admin"
    assert adm(host, cid, "approve", {"member": M[4]})[0] == 200
    items, note = cc.news_items(M[4], NOW[0], server.popup_item, lambda k, m: False)
    assert len(items) == 1 and b"Welcome to Southern Cross" in items[0] and "approved" in note, note
    assert cc.news_items(M[4], NOW[0], server.popup_item, lambda k, m: False)[0] == [], "once"
    for n in list(range(5, 19)) + [20]:
        assert adm(host, cid, "invite", {"name": f"Driver{n}"})[0] == 200, n
        assert web("POST", f"me/clubs/{cid}/accept", M[n], {})[0] == 200, n
    assert adm(host, cid, "admin_add", {"member": M[4]})[0] == 200
    assert adm(M[4], cid, "remove", {"member": M[5]})[0] == 200, "an admin removes a member"
    assert adm(M[4], cid, "invite", {"member": M[5]})[0] == 200
    assert web("POST", f"me/clubs/{cid}/accept", M[5], {})[0] == 200
    assert adm(host, cid, "admin_add", {"member": M[6]})[0] == 200
    assert adm(M[4], cid, "remove", {"member": M[6]})[0] == 403, "admins can't remove admins"
    assert adm(M[4], cid, "admin_remove", {"member": M[6]})[0] == 403, "only the owner"
    assert adm(host, cid, "admin_remove", {"member": M[6]})[0] == 200
    assert web("POST", f"me/clubs/{cid}/leave", host, {})[0] == 409, "the owner transfers first"
    print("ok: hosts, clubs, requests, invites, admins")

    # --- championships -----------------------------------------------------------------------------
    code, data, _ = adm(host, cid, "champ_create", {"name": "GT3 Sprint Cup", "cars": "PRR_GT3_TEST"})
    assert code == 400 and "no ship date" in data["error"], data
    server.ASSETS_READY[0] = True                                      # v1.1: the newest list no longer counts
    code, data, _ = adm(host, cid, "champ_create", {"name": "GT3 Sprint Cup", "cars": "PRR_GT3_TEST"})
    assert code == 400 and "no ship date" in data["error"], data
    SHIP = NOW[0] - 2 * 86400
    notes = cc.set_uptake({"PRR_GT3_TEST": (False, "not on every phone yet: 4077 recent racer(s) ..."),
                           "PRR_WIDE": (True, "on every phone: 5 recent racer(s) loaded it")}, NOW[0],
                          {"PRR_GT3_TEST": SHIP, "PRR_WIDE": SHIP})
    assert notes == ["car group PRR_WIDE is on every phone (on every phone: 5 recent racer(s) loaded it)"], notes
    code, data, _ = adm(host, cid, "champ_create", {"name": "GT3 Sprint Cup", "cars": "PRR_GT3_TEST"})
    assert code == 400 and "no asset update with it has been offered" in data["error"], data
    opts = web("GET", "clubs/options")[1]
    # v1.4: PRR_WIDE (kept on every phone) is ready although its spread is wide: a reference only
    assert prr(opts["groups"]) == ["PRR_WIDE"] and [g["key"] for g in opts["waiting"]] == ["PRR_GT3_TEST"], opts
    wide = next(g for g in opts["groups"] if g["key"] == "PRR_WIDE")
    assert "spread 2.0 (wider than the 0.5 reference)" in wide["why"] and "approv" not in json.dumps(opts), wide
    assert (wide["name"], wide["ea"]) == ("WIDE", False), wide
    # v1.6: balanced EA groups are listed (ready, by name), unbalanced ones and ones missing a stock PR are not
    assert '"EA_GROUP"' not in json.dumps(opts) and "EA_NO_PR" not in json.dumps(opts), "v1.6: not balanced: not listed"
    assert [g["key"] for g in opts["groups"]] == ["OMP_V1310_TOURNAMENT_006", "G1", "G2", "G3", "PRR_WIDE"], \
        [g["key"] for g in opts["groups"]]
    f1 = opts["groups"][0]
    assert (f1["name"], f1["ea"], f1["spread"], f1["why"]) == \
        ("F1 2024", True, 0.4, "EA group, balanced (stock PR spread 0.4)"), f1
    assert [t["track"] for t in opts["tracks"][:4]] == [102, 24, 101, 198], opts["tracks"][:4]   # circuit, time
    assert {"track": 29, "name": "Brands Hatch Indy (noon)"}.items() <= opts["tracks_out"][0].items(), opts["tracks_out"]
    assert all(t["track"] != 29 for t in opts["tracks"])
    # v1.3: a list offered since the group shipped; v1.5: nobody's record is looked at (none here)
    UP["lists"]["a" * 32] = {"offered": SHIP + 3600, "members": {}}
    assert cc.group_ready("PRR_GT3_TEST") == (True, "PRR_ group, shipped")
    assert "PRR_GT3_TEST" not in cc.data["uptake_ready"], "the global check still fails: not needed"
    sv = web("GET", "admin/clubs", staff)[1]
    g = next(x for x in sv["groups"] if x["key"] == "PRR_GT3_TEST")
    assert g["ready"] and g["shipped"] == SHIP, g
    assert "on_phones" not in g and "on_phones_why" not in g, "v1.8: no global verdict on the Admin tab"
    g = next(x for x in sv["groups"] if x["key"] == "OMP_V1310_TOURNAMENT_006")
    assert g["ready"] and g["ea"] and g["name"] == "F1 2024" and g["shipped"] is None, g    # v1.6: no ship date
    assert "EA_GROUP" not in [x["key"] for x in sv["groups"]], sv["groups"]
    opts = web("GET", "clubs/options")[1]
    assert prr(opts["groups"]) == ["PRR_GT3_TEST", "PRR_WIDE"], opts["groups"]
    assert "loaded" not in json.dumps(opts["groups"]), "no per-member data in the public options"
    cc.set_uptake({"PRR_GT3_TEST": (True, "on every phone: 9 recent racer(s) loaded it")}, NOW[0])
    cc.set_uptake({"PRR_GT3_TEST": (False, "not on every phone yet: a new player")}, NOW[0] + 60)
    assert "PRR_GT3_TEST" in cc.data["uptake_ready"], "the global verdict is kept once passed (staff)"
    assert cc.shipped == {"PRR_GT3_TEST": SHIP, "PRR_WIDE": SHIP}, "no ship dates given: kept"
    # v1.4: no staff approval; an unbalanced EA group (v1.6) is refused even with an approval left in an older file
    assert web("POST", "admin/groups", staff, {"key": "EA_GROUP", "approve": True})[0] == 404
    cc.data["groups"] = {"EA_GROUP": {"by": staff, "at": NOW[0]}}
    code, data, _ = adm(host, cid, "champ_create", {"name": "EA", "cars": "EA_GROUP"})
    assert code == 400 and data["error"] == ("car group: EA group: stock PR spread 1.0 is over 0.5 (EA groups need a "
                                             "balanced grid)"), data
    assert cc.data["groups"] == {"EA_GROUP": {"by": staff, "at": NOW[0]}}, "an old approval is left as it is"
    code, data, _ = adm(host, cid, "champ_create", {"name": "EA", "cars": "EA_NO_PR"})
    assert code == 400 and "no stock PR for car(s) 999" in data["error"], data
    assert cc.group_ready("NOT_A_GROUP") == (False, "not in the current asset set (the server's --omp-data)")
    # v1.6 (#1269, Tom 2026-12-08): a balanced EA group needs no ship date; its pay league is its PR band
    assert cc.group_ready("OMP_V1310_TOURNAMENT_006") == (True, "EA group, balanced (stock PR spread 0.4)")
    assert adm(host, cid, "champ_create", {"name": "Wide", "cars": "PRR_WIDE"})[0] == 200
    code, data, _ = adm(host, cid, "champ_create", {"name": "GT3 Sprint Cup", "cars": "PRR_GT3_TEST",
                                                     "points": "f1", "drops": 1, "drops_from": 3})
    assert code == 200, data
    hid = data["id"]
    code, data, _ = adm(host, cid, "champ_create", {"name": "F1 2024 Cup", "cars": "OMP_V1310_TOURNAMENT_006"})
    assert code == 200 and cc.pay("OMP_V1310_TOURNAMENT_006") == 3, data       # v1.6: stock PR 90.5: A League
    for i in range(2):
        assert adm(host, cid, "champ_create", {"name": f"C{i}", "cars": "PRR_GT3_TEST"})[0] == 200
    code, data, _ = adm(host, cid, "champ_create", {"name": "Sixth", "cars": "PRR_GT3_TEST"})
    assert code == 409 and "at most 5" in data["error"], data
    key = f"{cid}-{hid}"
    code, data, _ = web("GET", f"clubs/{cid}/admin", host)
    assert "group_loaded" not in data, "v1.5: no per-member uptake on the dashboard"
    code, data, _ = web("POST", f"me/championships/{key}/register", other, {})
    assert code == 403, "not a club member"
    code, data, _ = web("POST", f"me/championships/{key}/register", M[10], {})
    assert code == 409 and "open RR3 once" in data["error"], data
    code, data, _ = web("POST", f"me/championships/{key}/register", M[9], {})
    assert code == 409 and "b62" in data["error"], data
    server.remember_member_build(M[9], "PRR b62-stable")               # registers on b62, then plays on b61
    for n in [4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16]:
        assert web("POST", f"me/championships/{key}/register", M[n], {})[0] == 200, n
    server.remember_member_build(M[9], "PRR b61-stable")
    assert web("POST", f"me/championships/{key}/withdraw", M[16], {})[0] == 200
    print("ok: championships, car groups, registration")

    # --- rounds: point 7 ---------------------------------------------------------------------------
    S = NOW[0] // 3600 * 3600 + 3 * 86400                       # three days ahead, on the hour
    ctx.tracks[207] = dict(ctx.tracks[207], seats=10)            # a smaller grid than 11 entrants
    good = {"champ": hid, "track": 24, "laps": 12, "start": clubs.iso(S), "lead": 15, "contact": True}
    for change, words in ((dict(start=clubs.iso(NOW[0] + 600)), "1 hour to 90 days"), (dict(laps=100), "laps"),
                          (dict(lead=20), "15, 30 or 60"), (dict(track=9999), "pick a track"),
                          (dict(track=207), "this track seats 10; your championship has 11 entrants"),
                          (dict(contact="yes"), "contact"), (dict(start="tomorrow"), "UTC")):
        code, data, _ = adm(host, cid, "round_create", dict(good, **change))
        assert code == 400 and words in data["error"], (change, data)
    ctx.tracks[207] = dict(ctx.tracks[207], seats=14)
    code, data, _ = adm(host, cid, "round_create", good)
    assert code == 200, data
    rid = data["id"]
    rkey = data["key"]
    assert rkey == f"c-{cid}-{hid}-{rid}"
    code, data, _ = adm(host, cid, "round_create", dict(good, start=clubs.iso(S + 1800)))
    assert code == 400 and "same drivers" in data["error"], data
    # 3 overlapping on the server (other clubs count): two more clubs' rounds at S
    ch = [c for c in cc.data["clubs"].values() if c["name"].startswith("Spare")]
    for c in ch:
        for nm in ("X", "Y"):
            assert adm(host, c["id"], "champ_create", {"name": nm, "cars": "PRR_GT3_TEST"})[0] == 200
    spare = [(c["id"], h["id"]) for c in ch for h in c["champs"].values()]
    assert adm(host, spare[0][0], "round_create", dict(good, champ=spare[0][1]))[0] == 200
    assert adm(host, spare[2][0], "round_create", dict(good, champ=spare[2][1]))[0] == 200
    code, data, _ = adm(host, spare[1][0], "round_create", dict(good, champ=spare[1][1]))
    assert code == 400 and "3 club rounds already race" in data["error"], data
    # 7 a week per club (Monday to Sunday UTC)
    wk = clubs.week_of(S + 30 * 86400)
    for i in range(7):
        assert adm(host, spare[3][0], "round_create",
                   dict(good, champ=spare[3][1], start=clubs.iso(wk + i * 86400 + 3600)))[0] == 200, i
    code, data, _ = adm(host, spare[2][0], "round_create",
                        dict(good, champ=spare[2][1], start=clubs.iso(wk + 6 * 86400 + 7200)))
    assert code == 400 and "7 rounds per club per week" in data["error"], data
    print("ok: round checks (time, laps, lead, track, seats, clash, server load, week)")

    # --- the room entry, the window, the popups ----------------------------------------------------
    assert not [e for e in cc.room_entries(S - 86400 - 60) if e["id"] == rkey], "not before T - 24 h"
    NOW[0] = S - 86400 + 60
    cc.tick(NOW[0])
    note = cc.write_rooms(roomsf, NOW[0])
    assert "written" in note
    e = next(x for x in json.load(open(roomsf))["rooms"] if x["id"] == rkey)
    assert (e["private"], e["cars"], e["overflow"], e["league"], e["rated"], e["contact"], e["size"],
            e["round"]) == (True, "PRR_GT3_TEST", False, 2, False, True, 22,
                            {"club": cid, "champ": hid, "round": rid}), e
    assert e["min_players"] == 6 and M[9] in e["members"] and M[16] not in e["members"], e
    assert e["name"] == "GT3 Sprint Cup - R1" and e["open"] == clubs.iso(S - 900)
    server.CUSTOM_ROOMS[0].update_cars(NOW[0])
    assert json.load(open(cars))[rkey] == [101, 102], "MP's car check: the group's cars"
    # the reminder popup, once
    items, note = cc.news_items(M[5], NOW[0], server.popup_item, lambda k, m: False)
    assert len(items) == 1 and b"Bathurst (noon), 12 laps. Starts in 23 h 59 min" in items[0], items
    assert cc.news_items(M[5], NOW[0] + 60, server.popup_item, lambda k, m: False)[0] == []
    assert cc.news_items(other, NOW[0], server.popup_item, lambda k, m: False)[0] == [], "entrants only"
    assert cc.window(M[5], NOW[0]) is None, "the window opens 10 min before the room"
    # an edit in the last 24 h uses the one reschedule
    code, data, _ = adm(host, cid, "round_edit", {"champ": hid, "round": rid, "laps": 10})
    assert code == 200 and data["moved"] == 1, data
    code, data, _ = adm(host, cid, "round_edit", {"champ": hid, "round": rid, "laps": 11})
    assert code == 409 and "already rescheduled once" in data["error"], data
    items, _n = cc.news_items(M[5], NOW[0], server.popup_item, lambda k, m: False)
    assert any(b"Rescheduled" in x for x in items), "change popup"
    # v1.5: no per-entrant uptake fields on the pages
    assert all(set(x) == {"name"} for x in web("GET", f"championships/{key}")[1]["entrants"])
    dash = web("GET", f"clubs/{cid}/admin", host)[1]
    hv = next(x for x in dash["champs"] if x["id"] == hid)
    assert all("needs_update" not in e for e in hv["entrant_ids"]), hv["entrant_ids"]
    # v1.11 (decision 20): the round's grid, editable until the room opens, not a reschedule
    assert adm(host, cid, "round_grid", {"champ": hid, "round": rid, "grid_mode": "fastest"})[0] == 400
    code, data, _ = adm(host, cid, "round_grid", {"champ": hid, "round": rid, "grid_mode": "reverse", "grid_n": 1})
    assert code == 400 and data["field"] == "grid_n", data
    code, data, _ = adm(host, cid, "round_grid", {"champ": hid, "round": rid, "grid_mode": "manual",
                                                  "grid_manual": [M[5], other]})
    assert code == 400 and "only the championship's entrants" in data["error"], data
    code, data, _ = adm(host, cid, "round_grid", {"champ": hid, "round": rid, "grid_mode": "manual",
                                                  "grid_manual": [M[5], M[9], M[4]]})
    r = cc.data["clubs"][str(cid)]["champs"][str(hid)]["rounds"][str(rid)]
    assert code == 200 and data["grid_mode"] == "manual" and r["moved"] == 1, (data, r["moved"])
    assert web("GET", f"championships/{key}")[1]["calendar"][0]["grid_mode"] == "manual"
    dash = web("GET", f"clubs/{cid}/admin", host)[1]
    rv = next(x for x in dash["champs"] if x["id"] == hid)["rounds"][0]
    assert [x["member"] for x in rv["grid_manual"]] == [M[5], M[9], M[4]] and rv["grid_own"]["grid_mode"] == "manual"
    assert rv["start_grid"] is None, "no grid before the room opens"
    # room open: entry list freezes, only the old build is left out (v1.5: nobody for the data update)
    NOW[0] = S - 900
    assert cc.window(M[15], NOW[0] - 60) is not None, "v1.5: every entrant gets the group, no record needed"
    assert cc.window(M[5], NOW[0] - 60, M[17]) is not None, "v1.5: the phone CC passes is ignored"
    notes = cc.tick(NOW[0])
    assert any("entry list frozen, 10 driver(s), min 6, 1 left out" in n for n in notes), notes
    r = cc.data["clubs"][str(cid)]["champs"][str(hid)]["rounds"][str(rid)]
    assert r["left_out"] == {str(M[9]): "left out: club rounds need Android b62 or later (you have b61)"}, r
    # v1.11: the grid froze with the room: the manual order (M9 is left out), then the rest (no round held: a draw)
    assert r["order"][:2] == [M[5], M[4]] and sorted(r["order"]) == sorted(r["grid"]) and M[9] not in r["order"], r
    assert r["grid_label"] == "manual", r["grid_label"]
    code, data, _ = adm(host, cid, "round_grid", {"champ": hid, "round": rid, "grid_mode": "random"})
    assert code == 409 and "frozen" in data["error"], data
    cc.write_rooms(roomsf, NOW[0])
    assert next(x for x in json.load(open(roomsf))["rooms"] if x["id"] == rkey)["grid"] == r["order"]
    page = web("GET", f"rounds/{rkey[2:]}")[1]
    assert page["start_grid"][:2] == ["Driver5", "Driver4"] and page["grid_mode"] == "manual", page
    assert any(x["action"] == "grid_frozen" and x["by"] == "server" for x in page["changes"]), page["changes"]
    items, _n = cc.news_items(M[15], NOW[0], server.popup_item, lambda k, m: False)
    assert not any(b"data update" in x for x in items), items
    items, _n = cc.news_items(M[9], NOW[0], server.popup_item, lambda k, m: False)
    assert any(b"Update to b62" in x for x in items)
    items, _n = cc.news_items(M[5], NOW[0], server.popup_item, lambda k, m: False)
    assert len(items) == 1 and b"Round 1 is open" in items[0] and b"starts in 15 min" in items[0], items
    assert not [x for x in cc.news_items(M[6], NOW[0], server.popup_item, lambda k, m: True)[0]
                if b"is open" in x], "already in the room"
    win = cc.window(M[5], NOW[0])
    assert win == ("PRR_GT3_TEST", 2, rkey), win
    assert cc.window(M[9], NOW[0]) is None and cc.window(other, NOW[0]) is None
    out = server.schedule_reply(CFG, NOW[0], win[1], group=win[0])
    i = 12
    for _ in range(3):
        n = struct.unpack_from("<I", out, i)[0]
        assert out[i + 4:i + 4 + n] == b"PRR_GT3_TEST"
        i += 4 + n
    assert adm(host, cid, "round_cancel", {"champ": hid, "round": rid})[0] == 409, "the one move is used"
    print("ok: room entry at T - 24 h, freeze at open, the car-list window, popups, one reschedule, "
          "the manual grid (v1.11)")

    # --- racing and settling through CC ------------------------------------------------------------
    racers = [M[n] for n in (4, 5, 6, 7, 8, 11, 12, 13)]
    with open(live, "w") as f:
        json.dump({"host": "1.2.3.4", "port": 62001, "rooms": [
            {"entry": rkey, "room": 5, "link": 5, "key": 7, "state": "started", "members": racers,
             "ready": racers, "changed": S, "round": {"club": cid, "champ": hid, "round": rid}}]}, f)
    NOW[0] = S + 5
    rows = [(v, 101) for v in sorted(racers)]
    p = struct.pack("<7I", 7469, 0, 0, 7, 0, 0, 0) + struct.pack("<I", len(rows)) + \
        b"".join(struct.pack("<2I", v, c) for v, c in rows)
    reply, info = server.start_match_reply(CFG, p, NOW[0], member=None)
    assert f"custom room {rkey} (unrated)" in info and "track 24, laps 10" in info, info
    assert struct.unpack_from("<I", reply, 12)[0] == 2, "pay: the group's league in the lib's numbering (B = 2)"
    st = server.OMP_STORE[0]
    m = next(iter(st.open.values()))
    est = cc.est(r)
    assert m["round_settle"] == [600, S + 5 + est + 1800], (m["round_settle"], est)
    assert st.settle_at(m) == S + 5 + est + 1800
    m["first_report"] = S + 1200
    assert st.settle_at(m) == S + 1800, "10 min after the first finisher"
    cc.tick(S + 60)
    assert r["state"] == "racing"
    # the match settles: 3 finish, 2 running (laps; M8 cut off by the countdown), 1 quits, 1 disconnects,
    # 1 never loads
    fin = {M[4]: 900000, M[5]: 901000, M[6]: 905000}
    m["reports"] = {str(M[4]): [[v, 1, fin[v], 0] if v in fin else [v, 2 if v == M[11] else 3 if v == M[12] else 0,
                                                                       0xFFFFFFFF, 0] for v, _c in rows]}
    # CC v7.44 / clubs v1.10: M8's own phone was cut off by the 30 s countdown (status 2, winner + 30 s)
    m["reports"][str(M[8])] = [[v, 2, 930000, 0] if v == M[8] else list(x)
                               for x in m["reports"][str(M[4])] for v in [x[0]]]
    m["first_report"] = S + 1200
    server.OMP_LAPS[0].noshows = lambda *_a, **_k: {M[13]}
    server.OMP_LAPS[0].join = lambda mm, players, now=None: [
        q.update(laps_ms=[90000] * {M[7]: 9, M[8]: 8, M[12]: 6}.get(q["member"], 10)) for q in players] and 0
    note = st.settle(next(iter(st.open)), S + 1800, "timeout")
    assert "held, result of match" in note, note
    res = [(x["member"], x["status"], x["pos"]) for x in r["result"]["rows"]]
    assert res == [(M[4], "finished", 1), (M[5], "finished", 2), (M[6], "finished", 3), (M[7], "running", 4),
                   (M[8], "running", 5), (M[11], "dnf", None), (M[12], "dnf", None), (M[9], "dns", None),
                   (M[13], "dns", None), (M[14], "dns", None), (M[15], "dns", None)], res
    assert r["state"] == "held" and cc.data["clubs"][str(cid)]["champs"][str(hid)]["group_fixed"]
    rec = st.records[-1]
    assert rec["room"] == rkey and rec["private"] and rec.get("round") is True
    cut = {q["member"]: q.get("cut_ms") for q in rec["players"]}
    assert cut[M[8]] == 930000 and cut[M[11]] is None, "only the own status-2 row with a time is kept"
    assert next(q for q in rec["players"] if q["member"] == M[8])["status"] == "left", "the record keeps the status"
    assert next(x for x in r["result"]["rows"] if x["member"] == M[8])["note"] == "cut off 30 s after the leader"
    code, data, _ = web("GET", f"championships/{key}")
    assert code == 200 and [(x["name"], x["points"]) for x in data["standings"][:5]] == [
        ("Driver4", 25), ("Driver5", 18), ("Driver6", 15), ("Driver7", 12), ("Driver8", 10)], data["standings"]
    assert "Player" not in [x["name"] for x in data["entrants"]], "M20 isn't entered"
    # v1.11 (point 10): standings and reverse orders from the held round; a driver with no result last
    hh = cc.data["clubs"][str(cid)]["champs"][str(hid)]
    assert cc.ranked_members(hh)[:5] == [M[4], M[5], M[6], M[7], M[8]], cc.ranked_members(hh)
    g, label = cc.grid_for(hh, {}, r["grid"] + [M[25]], "k", NOW[0])
    assert g[:5] == [M[4], M[5], M[6], M[7], M[8]] and g[-1] == M[25] and label == "standings", (g, label)
    g, label = cc.grid_for(hh, {"grid_mode": "reverse", "grid_n": 3}, r["grid"] + [M[25]], "k", NOW[0])
    assert g[:5] == [M[6], M[5], M[4], M[7], M[8]] and g[-1] == M[25], g
    assert label == "reverse standings, top 3", label
    g, label = cc.grid_for(hh, {"grid_mode": "manual"}, r["grid"], "k", NOW[0])
    assert label == "manual (no order set): standings" and g[:2] == [M[4], M[5]], (g, label)
    # penalties: 10 s to the winner, a DSQ, then removed
    assert adm(host, cid, "penalty_add", {"champ": hid, "round": rid, "member": M[4], "type": "time",
                                          "ms": 10000, "why": "track limits"})[0] == 200
    code, data, _ = web("GET", f"rounds/{rkey[2:]}")
    assert code == 200 and [x["name"] for x in data["result"]["rows"][:3]] == ["Driver5", "Driver6", "Driver4"], data
    assert data["penalties"][0]["by"] == "Driver2" and data["penalties"][0]["why"] == "track limits"
    assert "member" not in data["result"]["rows"][0], "no member ids on public pages"
    assert any(x["action"] == "penalty_add" for x in data["changes"])
    assert adm(host, cid, "penalty_remove", {"champ": hid, "round": rid, "index": 0})[0] == 200
    assert adm(host, cid, "result_set", {"champ": hid, "round": rid, "member": M[14], "status": "finished",
                                         "time_ms": 899000})[0] == 200
    code, data, _ = web("GET", f"championships/{key}")
    assert data["standings"][0]["name"] == "Driver14", data["standings"][0]
    # the 7-day lock (the championship is finished: its only round is held), staff exempt
    NOW[0] = S + 1800 + clubs.LOCK_S + 60
    code, data, _ = adm(host, cid, "penalty_add", {"champ": hid, "round": rid, "member": M[5], "type": "dsq"})
    assert code == 409 and "locked" in data["error"], data
    assert adm(staff, cid, "penalty_add", {"champ": hid, "round": rid, "member": M[5], "type": "dsq"})[0] == 200
    print("ok: StartMatch round settle, the copied result, standings, penalties, the lock")

    # --- not held, reschedule once, drop; next season; .ics; API ------------------------------------
    NOW[0] = S + 2 * 86400
    code, data, _ = adm(host, cid, "champ_edit", {"champ": hid, "grid_mode": "reverse", "grid_n": 23})
    assert code == 400 and data["field"] == "grid_n", data
    assert adm(host, cid, "champ_edit", {"champ": hid, "grid_mode": "reverse", "grid_n": 4})[0] == 200
    assert web("GET", f"championships/{key}")[1]["grid_mode"] == "reverse"
    hid2 = adm(host, cid, "champ_next", {"champ": hid})[1]["id"]
    assert cc.data["clubs"][str(cid)]["champs"][str(hid2)]["season"] == 2
    h2 = cc.data["clubs"][str(cid)]["champs"][str(hid2)]
    assert (h2["grid_mode"], h2["grid_n"]) == ("reverse", 4), "v1.11: the next season keeps the grid"
    assert adm(host, cid, "champ_next", {"champ": hid})[0] == 409, "one next season"
    for n in (4, 5, 6):
        assert web("POST", f"me/championships/{cid}-{hid2}/register", M[n], {})[0] == 200
    S2 = NOW[0] + 2 * 86400
    code, data, _ = adm(host, cid, "round_create", dict(good, champ=hid2, start=clubs.iso(S2), grid_mode="pole"))
    assert code == 400 and data["field"] == "grid_mode", data
    rid2 = adm(host, cid, "round_create", dict(good, champ=hid2, start=clubs.iso(S2)))[1]["id"]
    r2 = cc.data["clubs"][str(cid)]["champs"][str(hid2)]["rounds"][str(rid2)]
    k2 = f"c-{cid}-{hid2}-{rid2}"
    cc.tick(S2 - 900)
    with open(live, "w") as f:
        json.dump({"rooms": [{"entry": k2, "state": "closed", "members": [], "changed": S2}]}, f)
    server.CUSTOM_ROOMS[0].mtime = None
    assert r2["grid_label"] == "reverse standings, top 4 (no round held yet: random draw)", r2["grid_label"]
    assert sorted(r2["order"]) == sorted([M[4], M[5], M[6]]), r2["order"]
    assert any("not held (below the minimum" in n for n in cc.tick(S2 + 30)), r2
    NOW[0] = S2 + 60
    code, data, _ = adm(host, cid, "round_reschedule", {"champ": hid2, "round": rid2,
                                                        "start": clubs.iso(S2 + 3 * 86400)})
    assert code == 200 and r2["state"] == "scheduled" and r2["moved"] == 1, data
    assert r2["order"] is None and r2["grid_label"] is None, "v1.11: a new date, a new grid"
    cc.tick(S2 + 3 * 86400 - 900)
    cc.tick(S2 + 3 * 86400 + 30)
    assert r2["state"] == "not_held"
    NOW[0] = S2 + 3 * 86400 + 120
    code, data, _ = adm(host, cid, "round_reschedule", {"champ": hid2, "round": rid2,
                                                        "start": clubs.iso(S2 + 6 * 86400)})
    assert code == 409 and "drop it instead" in data["error"], data
    assert adm(host, cid, "round_drop", {"champ": hid2, "round": rid2})[0] == 200
    code, data, extra = web("GET", f"championships/{key}.ics")
    assert code == 200 and extra["Content-Type"].startswith("text/calendar") and isinstance(data, bytes)
    assert b"BEGIN:VEVENT" in data and f"UID:{rkey}@clubs.example.org".encode() in data and b"\r\n" in data, data
    code, data, _ = web("GET", "clubs")
    assert code == 200 and [x["name"] for x in data["clubs"]][:1] and \
        any(x["name"] == "Southern Cross" for x in data["clubs"]), data
    code, data, _ = web("GET", f"clubs/{cid}")
    assert code == 200 and {"name": "Player", "role": "member"} in data["member_list"], data
    assert data["member_list"][0] == {"name": "Driver2", "role": "owner"} and "owner_member" not in data, data
    assert prr(web("GET", "clubs/options")[1]["groups"])[0] == "PRR_GT3_TEST"
    code, data, _ = web("GET", "me/clubs", M[5])
    assert code == 200 and data["clubs"][0]["role"] == "member" and data["can_race"], data
    assert web("GET", "me/clubs")[0] == 401
    assert web("GET", "admin/clubs", host)[0] == 403
    code, data, _ = web("GET", "admin/clubs", staff)
    assert code == 200 and data["hosts"][0]["member"] == host and \
        prr(data["groups"]) == ["PRR_GT3_TEST", "PRR_WIDE"] and "approved" not in data["groups"][0], data
    code, data, _ = web("GET", f"clubs/{cid}/admin", host)
    assert code == 200 and data["role"] == "owner" and any(x["member"] == M[4] for x in data["members"]), data
    assert web("GET", f"clubs/{cid}/admin", M[5])[0] == 403
    # staff: freeze (read-only for club admins), rename, delete / restore
    assert web("POST", "admin/clubs/freeze", staff, {"club": cid, "frozen": True})[0] == 200
    code, data, _ = adm(host, cid, "edit", {"desc": "new"})
    assert code == 409 and "frozen" in data["error"], data
    assert web("POST", "admin/clubs/rename", staff, {"club": cid, "name": "SCR"})[0] == 200
    assert web("POST", "admin/clubs/delete", staff, {"club": cid})[0] == 200
    assert web("GET", f"clubs/{cid}")[0] == 404, "hidden at once"
    assert web("POST", "admin/clubs/restore", staff, {"club": cid})[0] == 200
    assert web("GET", f"clubs/{cid}")[1]["name"] == "SCR"
    # the log and the file
    lines = [json.loads(x) for x in open(os.path.join(d, "clubs-log.jsonl"))]
    assert any(x["action"] == "staff_rename" and x["by"] == staff for x in lines)
    text, counts = cc.encode()
    assert json.loads(text)["clubs"][str(cid)]["name"] == "SCR" and counts[0] == 3
    again = clubs.Clubs(None, os.path.join(d, "clubs-log.jsonl"), ctx)
    assert again.changes[str(cid)], "the log is read back for the pages"
    print("ok: not held, reschedule once, drop, next season, .ics, API, staff tools, log")


if __name__ == "__main__":
    main()
