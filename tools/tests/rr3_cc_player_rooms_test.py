#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.78, rr3_custom_rooms.py v1.3 and
rr3_mp_server.py v0.49 (#1227): players create custom rooms on the site.
- GET /prr/api/me/rooms: "create" (the unlocked leagues with their three
  tracks this week, the limits, allowed only on Android b62+), "own",
  "invited", "friends", "admin";
- POST me/rooms/create: refused for an older build, a locked league, a
  track not in the league's three, laps outside 1-20, size outside 2-22, a
  start under 2 min or over 2 h ahead, a private room with no friend or a
  non-friend; made: written to --custom-rooms-players (owner, generated
  name, unrated, contact null), the creator's popup queued, listed by
  /prr/api/rooms with "player"; one waiting room per player, 30 open at
  once, 10 a day;
- MP reads the players file with the admin file (CustomRoomsSet) and
  opens the room; the creator's Close room removes it and MP closes it;
  another member can't close it; after a room started only an admin can
  delete it (admin/rooms/delete, --lb-admins);
- v7.19 (#1532, rr3_custom_rooms v1.6): "create" lists every online race
  layout (track-names.csv, not 29 or 143; size = 22 or the track's grid
  seats) and every shipped PRR_ group (key, name, cars, payout league),
  no leagues; create takes "cars" (refused: missing, not shipped, an EA
  group), any online track (refused: 29), size up to the track's grid
  (sebring-johnson 14); the entry carries "cars" and the group's payout
  league, its cars list is written at once; follow() gives (payout
  league, entry, group);
- a private room: only for the creator's friends, not on /prr/api/rooms,
  in the friend's "invited", joinable by the site's Join for its members
  only;
- ended player rooms leave the file an hour after their end.

Usage: python3 tools/tests/rr3_cc_player_rooms_test.py
"""
import contextlib
import io
import json
import os
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_custom_rooms as cr  # noqa: E402
import rr3_mp_server as mp  # noqa: E402
import rr3_clubs  # noqa: E402

CFG = {"week": 7, "seconds": 604800, "cars": "G1", "period": 300, "leagues": ["G1", "G2", "G3"],
       "races": [{"name": "Bathurst", "track": 24, "laps": 3}, {"name": "Laguna Seca", "track": 21, "laps": 3},
                 {"name": "Sebring", "track": 202, "laps": 3}]}
T = int(time.time()) // 60 * 60
GROUPS = {"PRR_F1_2020": [700, 701], "PRR_NOT_SHIPPED": [800], "LEAGUE_A_GT3": [900]}
TABLES = os.path.join(HERE, "..", "..", "tables")


def main():
    saved = (server.CUSTOM_ROOMS[0], server.OMP_LEAGUES[0], server.OMP_STORE[0], server.RR3_LINK_BUILD[0],
             server.NEWS_POLL_BUILD[0], dict(server.MEMBER_BUILDS), server.PLAYER_ROOMS_OPEN_MAX, server.CLUBS[0],
             server.OMP_GROUPS[0])
    try:
        with tempfile.TemporaryDirectory() as d:
            checks(d)
    finally:
        (server.CUSTOM_ROOMS[0], server.OMP_LEAGUES[0], server.OMP_STORE[0], server.RR3_LINK_BUILD[0],
         server.NEWS_POLL_BUILD[0], builds, server.PLAYER_ROOMS_OPEN_MAX, server.CLUBS[0],
         server.OMP_GROUPS[0]) = saved
        server.MEMBER_BUILDS.clear()
        server.MEMBER_BUILDS.update(builds)
    print("all checks passed")


def checks(d):
    admin, players, live, cars = (os.path.join(d, f) for f in ("rooms.json", "players.json", "live.json",
                                                                "cars.json"))
    times = server.Times(os.path.join(d, "times.json"), None, "PRR", False,
                         server_key=server.load_server_key(os.path.join(d, "server.key")),
                         members_path=os.path.join(d, "members.json"),
                         usernames_path=os.path.join(d, "usernames.json"))
    friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
    ka, kf, ko, k61 = "a" * 15 + "1", "f" * 15 + "2", "e" * 15 + "3", "b" * 15 + "4"
    ma, mf, mo, m61 = (times.member_id(k) for k in (ka, kf, ko, k61))
    times.set_username(ka, "Tom")
    for m in (ma, mf, mo):
        server.remember_member_build(m, "PRR b62-stable")
    server.remember_member_build(m61, "PRR b61-stable")
    friends.pairs[frozenset((ka, kf))] = T
    times.admins = frozenset({mo})
    server.RR3_LINK_BUILD[0], server.NEWS_POLL_BUILD[0] = 62, 62
    server.OMP_LEAGUES[0] = server.OmpLeagues(log=lambda *_: None)
    server.OMP_STORE[0] = server.OmpStore(log=lambda *_: None)
    clubs = rr3_clubs.Clubs(ctx=rr3_clubs.Ctx(
        groups=lambda: GROUPS, car_pr={700: ("F1 a", 90.0), 701: ("F1 b", 91.0), 800: ("X", 40.0)},
        tracks=rr3_clubs.load_tracks(os.path.join(TABLES, "track-grid-spots.csv"), {},
                                     table=os.path.join(TABLES, "track-names.csv"))))
    clubs.shipped = {"PRR_F1_2020": 1}
    clubs.data["uptake_ready"]["PRR_F1_2020"] = {"at": 1, "why": "test"}
    server.CLUBS[0], server.OMP_GROUPS[0] = clubs, GROUPS
    pay = clubs.pay("PRR_F1_2020")
    logs = []
    cc = server.CustomRooms(admin, live, cars, CFG, logs.append, players)
    server.CUSTOM_ROOMS[0] = cc
    names = server.track_names(CFG)

    def web(method, what, key, body=None, now=T):
        h = {"Cookie": f"prr_session={friends.new_session(key)}", "X-PRR": "1"}
        raw = json.dumps(body).encode() if body is not None else b""
        return server.web_answer(method, "/prr/api/" + what, {}, h, raw, "9.9.9.9", times, friends, now=now,
                                 track_names=names)

    # --- what the site offers --------------------------------------------------------------------
    code, _h, me, _i = web("GET", "me/rooms", ka)
    assert code == 200 and me["own"] is None and me["invited"] == [] and me["admin"] is False, me
    c = me["create"]
    assert c["allowed"] is True and c["laps"] == [1, 20] and c["size"] == [2, 22, 8] and c["start"] == [120, 7200], c
    assert "leagues" not in c, "v7.19: no league picker"
    assert c["groups"] == [{"key": "PRR_F1_2020", "name": "F1 2020", "cars": 2, "league": pay}], c["groups"]
    tracks = {t["track"]: t for t in c["tracks"]}
    assert 29 not in tracks and 143 not in tracks and 48 not in tracks, "online race layouts only"
    assert tracks[208]["size"] == 14 and tracks[213]["size"] == 20 and tracks[202]["size"] == 22, tracks[208]
    assert len(tracks) > 100 and all(t in cr.TRACK_IDS for t in tracks), len(tracks)
    assert me["friends"] == [{"member": mf, "name": times.display_name(kf)}], me["friends"]
    assert web("GET", "me/rooms", k61)[2]["create"]["allowed"] is False
    print("ok: me/rooms offers every online track, every shipped group and the limits (v7.19)")

    # --- refused creations -----------------------------------------------------------------------
    good = {"cars": "PRR_F1_2020", "track": 202, "laps": 8}
    nocars = {k: v for k, v in good.items() if k != "cars"}
    for who, body, words in ((k61, good, "needs build b62"), (ka, nocars, "cars?"),
                             (ka, dict(good, cars="PRR_NOT_SHIPPED"), "shipped car groups"),
                             (ka, dict(good, cars="LEAGUE_A_GT3"), "shipped car groups"),
                             (ka, dict(good, track=29), "online tracks"), (ka, dict(good, track=9999), "online tracks"),
                             (ka, dict(good, track=208, size=15), "2 to 14"), (ka, dict(good, laps=21), "laps"),
                             (ka, dict(good, laps=0), "laps"), (ka, dict(good, size=23), "players"),
                             (ka, dict(good, start=T + 60), "2 minutes to 2 hours"),
                             (ka, dict(good, start=T + 7300), "2 minutes to 2 hours"),
                             (ka, dict(good, private=True), "PRR friends"),
                             (ka, dict(good, private=True, members=[mo]), "PRR friends"),
                             (ka, dict(good, laps="8"), "laps?")):
        code, _h, data, info = web("POST", "me/rooms/create", who, body)
        assert code in (400, 409) and words in data["error"], (body, code, data)
    assert not os.path.exists(players), "nothing written"
    print("ok: bad creations are refused with a reason")

    # --- made ------------------------------------------------------------------------------------
    code, _h, data, info = web("POST", "me/rooms/create", ka, good)
    assert code == 200 and data["ok"] and data["close"] is True, (code, data)
    eid = data["id"]
    e = json.load(open(players))["rooms"][0]
    assert (e["id"], e["name"], e["owner"], e["track"], e["laps"], e["league"], e["cars"], e["size"], e["start"],
            e["rated"], e["contact"], e["private"]) == (eid, "Tom's room", ma, 202, 8, pay, "PRR_F1_2020", 8, None,
                                                        False, None, False), e
    assert json.load(open(cars)).get(eid) == [700, 701], "the group's cars written for MP at once"
    assert cc.queued.get((eid, ma)) == T, "the creator's popup is queued"
    code, _h, data, _i = web("POST", "me/rooms/create", ka, good)
    assert code == 409 and data["id"] == eid, "one waiting room per player"
    rooms = server.web_answer("GET", "/prr/api/rooms", {}, {}, b"", "1.2.3.4", None, None, now=T,
                              store=server.OmpStore(), track_names=names)[2]["rooms"]
    mine = next(x for x in rooms if x["id"] == eid)
    assert mine["player"] is True and mine["track_name"] == "Sebring" and mine["state"] in ("opening", "open"), mine
    assert (mine["cars"], mine["group_name"], mine["class"]) == ("PRR_F1_2020", "F1 2020", "F1 2020"), mine
    print("ok: a room is made, written for MP, queued for its creator and listed as a player room")

    # --- MP opens it from the players file; Close room ------------------------------------------
    with contextlib.redirect_stdout(io.StringIO()) as log:
        srv = mp.Server("game", start_delay=0, game_host="203.0.113.9", game_port=62001, custom_live=live,
                        custom_rooms=cr.CustomRoomsSet(cr.CustomRoomsFile(admin, lambda t: None),
                                                       cr.CustomRoomsFile(players, lambda t: None,
                                                                          limit=cr.PLAYER_ENTRIES_MAX)))
        srv.tick(unix=T + 1)
    assert eid in srv.custom, (srv.custom, log.getvalue())
    me = web("GET", "me/rooms", ka, now=T + 2)[2]
    assert me["own"]["id"] == eid and me["own"]["state"] == "open" and me["own"]["track_name"] == "Sebring", me
    assert web("POST", "me/rooms/close", kf, {"id": eid})[0] == 404, "not your room"
    code, _h, data, _i = web("POST", "me/rooms/close", ka, {"id": eid}, now=T + 3)
    assert code == 200 and json.load(open(players))["rooms"] == [] and (eid, ma) not in cc.queued
    time.sleep(1.1)                         # the reader looks at the file at most once a second
    with contextlib.redirect_stdout(io.StringIO()) as log:
        srv.tick(unix=T + 4)
    assert "closed: its entry was removed" in log.getvalue(), log.getvalue()
    assert web("GET", "me/rooms", ka, now=T + 5)[2]["own"] is None
    print("ok: MP opens the room from the players file; Close room removes it and MP closes it")

    # --- private room for a friend; started rooms; admin delete ---------------------------------
    code, _h, data, _i = web("POST", "me/rooms/create", ka, dict(good, private=True, members=[mf], start=T + 600),
                             now=T + 10)
    assert code == 200, data
    pid = data["id"]
    assert json.load(open(players))["rooms"][0]["members"] == sorted([ma, mf])
    rooms = server.web_answer("GET", "/prr/api/rooms", {}, {}, b"", "1.2.3.4", None, None, now=T + 11,
                              store=server.OmpStore(), track_names=names)[2]["rooms"]
    assert pid not in [x["id"] for x in rooms], "private: not listed"
    assert [x["id"] for x in web("GET", "me/rooms", kf, now=T + 11)[2]["invited"]] == [pid]
    assert web("POST", "me/rooms/join", kf, {"id": pid}, now=T + 12)[0] == 200, "a member joins by the site"
    assert web("POST", "me/rooms/join", ko, {"id": pid}, now=T + 12)[0] == 404, "not a member"
    json.dump({"host": "203.0.113.9", "port": 62001, "rooms": [
        {"entry": pid, "state": "started", "members": [ma, mf], "changed": T + 20, "link": 5, "key": 6}]},
        open(live, "w"))
    os.utime(live, (T + 20, T + 20))
    assert web("POST", "me/rooms/close", ka, {"id": pid}, now=T + 21)[0] == 409, "started: the creator can't"
    assert web("GET", "me/rooms", ka, now=T + 21)[2]["own"] is None, "started: they may make another"
    assert web("POST", "admin/rooms/delete", ka, {"id": pid}, now=T + 22)[0] == 403, "not an admin"
    assert web("POST", "admin/rooms/delete", ko, {"id": pid}, now=T + 22)[0] == 200
    assert json.load(open(players))["rooms"] == []
    print("ok: private rooms for friends; a started room only an admin can delete")

    # --- v6.80 (#1109): the room's league for players headed for it -----------------------------
    pid = web("POST", "me/rooms/create", ka, dict(good, private=True, members=[mf], start=T + 600), now=T + 23)[2]["id"]
    assert cc.follow(mf, T + 24) == (pay, pid, "PRR_F1_2020"), "a private room that lists them"
    assert cc.follow(mo, T + 24) is None, "not on the list"
    assert cc.follow(ma, T + 24) == (pay, pid, "PRR_F1_2020"), "its creator too"
    cc.queued.pop((pid, ma), None)
    with open(admin, "w") as f:                 # an admin room of League B, public, open now
        json.dump({"rooms": [{"id": "b-room", "name": "B room", "open": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                   time.gmtime(T)), "start": None, "track": 24, "laps": 3, "league": 2}]}, f)
    cc.admin.admin.checked, cc.admin.admin.mtime = 0, None
    assert cc.follow(mo, T + 25) is None, "a public room alone: unknown in advance"
    cc.queued[("b-room", mo)] = T + 25                         # the site's Join
    assert cc.follow(mo, T + 26) == (2, "b-room", None), "their site Join"
    cc.queued.clear()
    json.dump({"host": "203.0.113.9", "port": 62001, "rooms": [
        {"entry": "b-room", "state": "open", "members": [mo], "changed": T + 27, "link": 9, "key": 9, "size": 8}]},
        open(live, "w"))
    os.utime(live, (T + 27, T + 27))
    assert cc.follow(mo, T + 28) == (2, "b-room", None), "MP has them in the room"
    rows = cc.panel_rooms(mo, T + 28, 1)
    assert any(r[0] == "B room" and r[1].endswith("pick B League first") for r in rows), rows
    rows = cc.panel_rooms(mo, T + 28, 2)
    assert not any(r[1].endswith("first") for r in rows), "their league: no hint"
    assert web("GET", "me/rooms", mo, now=T + 28)[2]["league"] in (1, 2, 3)
    web("POST", "admin/rooms/delete", ko, {"id": pid}, now=T + 29)
    json.dump({"rooms": []}, open(admin, "w"))
    cc.admin.admin.checked, cc.admin.admin.mtime = 0, None
    json.dump({"host": "203.0.113.9", "port": 62001, "rooms": []}, open(live, "w"))
    os.utime(live, (T + 29, T + 29))
    print("ok: the room's league is followed for site Join, private rooms and players in a room (v6.80)")

    # --- limits and pruning ----------------------------------------------------------------------
    server.PLAYER_ROOMS_OPEN_MAX = 1
    assert web("POST", "me/rooms/create", ka, good, now=T + 30)[0] == 200
    code, _h, data, _i = web("POST", "me/rooms/create", kf, good, now=T + 31)
    assert code == 503 and "too many" in data["error"], data
    server.PLAYER_ROOMS_OPEN_MAX = 30
    cc.players.made[mf] = [T + 31] * server.PLAYER_ROOMS_DAY_MAX
    code, _h, data, _i = web("POST", "me/rooms/create", kf, good, now=T + 32)
    assert code == 429, data
    json.dump({"host": "203.0.113.9", "port": 62001, "rooms": []}, open(live, "w"))
    os.utime(live, (T + 40, T + 40))
    cc.update_cars(T + server.CUSTOM_TTL_S + server.PLAYER_ROOM_KEEP_S + 60)
    assert json.load(open(players))["rooms"] == [], "ended an hour ago: removed"
    print("ok: 30 open at once, 10 a day; ended rooms leave the file")

    # --- the reader: owner key, the players file limit, admin wins on an id clash ------------------
    e, why = cr.check_entry({"id": "x", "name": "X", "open": "2026-12-01T00:00:00Z", "track": 24, "laps": 3,
                             "league": 1, "owner": 0})
    assert e is None and "owner" in why
    a = {"id": "same", "name": "Admin", "open": "2026-12-01T00:00:00Z", "track": 24, "laps": 3, "league": 1}
    json.dump({"rooms": [a]}, open(admin, "w"))
    json.dump({"rooms": [dict(a, name="Player", owner=5)]}, open(players, "w"))
    both = cr.CustomRoomsSet(cr.CustomRoomsFile(admin, lambda t: None),
                             cr.CustomRoomsFile(players, lambda t: None, limit=cr.PLAYER_ENTRIES_MAX))
    assert [x["name"] for x in both.entries()] == ["Admin"], "an admin entry wins"
    many = [dict(a, id=f"p{i}", owner=5) for i in range(cr.ENTRIES_MAX + 10)]
    assert len(cr.check_rooms({"rooms": many}, limit=cr.PLAYER_ENTRIES_MAX)[0]) == cr.ENTRIES_MAX + 10
    print("ok: the reader joins both files")


if __name__ == "__main__":
    main()
