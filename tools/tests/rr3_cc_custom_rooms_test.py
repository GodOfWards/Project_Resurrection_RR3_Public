#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v6.60 custom rooms and scheduled sessions
(issue #1109 option A) with made-up data (no game, no network):
- rr3_custom_rooms.check_rooms: defaults filled (size 8, min_players 2,
  unrated, public, start null); bad entries skipped with a reason
  (unknown track, open not before start, size, min_players, league,
  times not in UTC, members, unknown keys, a repeated id); a file that
  isn't {"rooms": [...]} has no entries; CustomRoomsFile logs each skip
  and reads the file again when it changes;
- CustomRooms.update_cars writes each entry's league group this week
  (room_cars) for MP, and only when it changes;
- the MP side for real (rr3_mp_server v0.43): two phones join a scheduled
  entry by link and pick cars; at "start" MP starts the room and writes
  --custom-rooms-live; start_match_reply then answers both phones with
  the entry's track and laps (not the rotation's), field 4 the entry
  league's payout, the same match id, logs "custom room sat (unrated)"
  and opens the match tagged "room" / "room_name", private (unrated);
  the settled record keeps the tag; other players get the rotation;
  a "rated" entry's match is not private;
- GET /prr/api/rooms (no login): public entries only (a private one never),
  "upcoming" before "open" with no link, "open" with the rr3:// link
  (and intent://) and players / ready per room while MP holds a room
  open, no member ids;
- the room popup (10748), v6.64 (#1109: an invite popup): only inside
  the entry's window; a private entry only to its "members"; again at
  each game start under a new id until the member is in one of the
  entry's MP rooms (none for a member already in); title the room's
  name, text its track, laps and start time, the notice, then the way to
  join per build: an older Android build no link and Join via Chrome
  plus "b62", PRR b62 on (rrtv-link@v2) the room's rr3:// link and VIEW
  CONTENT (and nothing while MP hasn't opened the room), an iPhone no
  link and the site's Join; the news room answers with it;
- the site's Join (POST /prr/api/me/rooms/join, login): queues one popup
  for a b62+ member (again: still one), also for an entry without a
  notice; 409 for an older build, a member already in the room, a
  closed room; 404 for a private or unknown entry, 400 for a bad body;
  GET /prr/api/me/rooms lists the queued entry ids and "join" (game,
  chrome); GET /prr/api/rooms gives "game_build".
- v6.67 (#1109 §8.6): for a --news-poll-build phone (news-poll@v1, b62)
  the queued room's popup comes first; an entry offered less than
  --news-poll-hold-s ago keeps its id ("kept"), unless the member tapped
  Join after that offer (a new id at once); a new id once the hold is
  over; the Join answer and me/rooms say "close" (and the text) for a
  news-poll build, not for an older one.
- v6.68 (#1109 D3; rr3_custom_rooms v1.1, MP v0.44): "race_now" defaults
  to false, must be true or false, and is refused on a private entry;
  /prr/api/rooms gives each entry "race_now"; two phones that tap Race
  Now with different event ids (5000, 5001) share the "race_now" entry's
  MP room, and StartMatch answers them with the entry's track and laps,
  tagged with the room.
- v6.70 (#1109 D1, the ROOMS panel of omp-leaguecard@v9): panel_rooms
  lists, for a member, the open entries first (with the rr3:// link, the
  open MP room's players / size and "Track - laps - class - in N min"),
  then the upcoming ones ("opens in N min", no link, 0 players); private
  entries only for their "members"; at most 5; closed windows dropped; a
  start-less entry says "when full"; text parts printable ASCII without
  "|", at most 55 characters; a link over 127 characters is dropped. 10536
  field 18 (schedule_reply): "C|B|A" + 4 parts per room for a rooms build
  (0, 3 and 5 rooms), titles only otherwise; the field stays at most 1000
  bytes; omp_rooms_build: PRR bNN >= --omp-rooms-build only (0 = off, no
  iPhones); the 10536 handler answers a b-rooms build with the rooms and
  an older card build with the titles alone.
- rr3_custom_rooms v1.5 (#1269, clubs v1): "cars" (null or a group key),
  "round" ({club, champ, round}, numbers above 0; not with "every") and
  "overflow" (default true, a bool) are checked; CustomRoomsSet joins a
  third source (the clubs file) after the admin and players files, an
  earlier source winning on an id clash.

Usage: python3 tools/tests/rr3_cc_custom_rooms_test.py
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

CFG = {"week": 7, "seconds": 604800, "cars": "G1", "period": 300, "leagues": ["G1", "G2", "G3"],
       "races": [{"track": 24, "laps": 3}, {"track": 21, "laps": 3}, {"track": 216, "laps": 3}]}
GROUPS = {"G1": [100, 101], "G2": [200, 201], "G3": [300]}


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def start_match(members, week=7):
    rows = b"".join(struct.pack("<2I", m, 200) for m in members)
    return struct.pack("<8I", 7469, 0, 0, week, 0, 1, 0, len(members)) + rows + bytes(24)


def finished(members, slot, week=7):
    rows = b"".join(struct.pack("<4I", m, 1, 90000 + 1000 * i, 0) for i, m in enumerate(members))
    return (struct.pack("<6I", 0, 0, 0, week, 0, 0) + struct.pack("<I", slot) + struct.pack("<I4f", 200, 0, 0, 0, 0)
            + struct.pack("<I", len(members)) + rows)


def field18_of(reply):
    """10536 field 18 of a schedule reply (after fields 1-3, the three car
    strings 4-6 and the u32 fields 7-17)."""
    at = 12
    for _ in range(3):
        at += 4 + struct.unpack_from("<I", reply, at)[0]
    at += 11 * 4
    n = struct.unpack_from("<I", reply, at)[0]
    return reply[at + 4:at + 4 + n].decode()


def check_panel(cc, sat_link, rt):
    now = T + 1
    rows = cc.panel_rooms(1001, now)
    names = [r[0] for r in rows]
    assert names == ["Rated one", "Race Now night", "Saturday", "Later"], rows    # open by start, id; upcoming
    rated, _rn, sat_row, later = rows
    assert sat_row == ("Saturday", "Track 26 - 5 laps - B League - in 10 min", "2/8", sat_link), sat_row
    assert rated[2] == "2/8" and rated[3].startswith("rr3://MultiplayerInvite/") and rated[1].endswith(" - in 10 min")
    assert later[1] == "Track 26 - 1 lap - A League - opens in 1 h" and later[2:] == ("0/8", ""), later
    assert [r[0] for r in cc.panel_rooms(900005, now)] == ["Private", "Rated one", "Race Now night", "Saturday",
                                                         "Later"], \
        "a private entry for its member"
    assert [r[0] for r in cc.panel_rooms(None, now)] == names
    assert [r[0] for r in cc.panel_rooms(1001, T + 600)] == ["Later"], "windows over at start"
    for r in rows:
        assert all("|" not in p and len(p) <= 55 for p in r[:3]) and len(r[3]) <= 127, r
    titles = "C League|B League|A League"
    for count in (0, 3, 5):
        many = [(f"R{n}", f"i{n}", f"{n}/8", f"rr3://x/{n}") for n in range(count)]
        f = server.rooms_field18(titles, many)
        assert f.split("|") == titles.split("|") + [p for r in many for p in r], f
    six = [("N" * 55, "I" * 55, "16/16", "rr3://" + "x" * 121)] * 6
    f = server.rooms_field18(titles, six)
    assert len(f.encode()) <= 1000 and (len(f.split("|")) - 3) % 4 == 0 and len(f.split("|")) - 3 < 6 * 4, len(f)
    assert server.rooms_field18("", [])  == "||"
    assert server.rooms_text("a|b\u00e9" + "z" * 80) == ("a/b?" + "z" * 80)[:55]
    old_e, old_build = list(cc.entries()), server.OMP_ROOMS_BUILD[0]
    try:                                                                 # start-less, odd text, long link
        cc.admin.admin.rooms = old_e + [dict(old_e[0], id="full", name="Full|room\u00e9", start=None)]
        full = [r for r in cc.panel_rooms(1001, now) if r[0].startswith("Full")][0]
        assert full[0] == "Full/room?" and full[1].endswith(" - when full"), full
        cfg = dict(CFG, league_titles=["C League", "B League", "A League"])
        rep = server.schedule_reply(cfg, now, 1, card=(set(), {}, {2: 0, 3: 0}), tracks=True, rooms=rows)
        assert field18_of(rep) == server.rooms_field18(titles, rows), field18_of(rep)
        rep = server.schedule_reply(cfg, now, 1, card=(set(), {}, {2: 0, 3: 0}), tracks=True, rooms=[])
        assert field18_of(rep) == titles
        rep = server.schedule_reply(cfg, now, 1, card=(set(), {}, {2: 0, 3: 0}), tracks=True)
        assert field18_of(rep) == titles, "no rooms build: titles only (v6-v8)"
        rep = server.schedule_reply(cfg, now, 1, card=(set(), {}, {2: 0, 3: 0}), tracks=False, rooms=rows)
        assert field18_of(rep) == "", "not a titles build: empty, as before"
        server.OMP_ROOMS_BUILD[0] = 0
        assert not server.omp_rooms_build("PRR b63-alpha")
        server.OMP_ROOMS_BUILD[0] = 63
        assert server.omp_rooms_build("PRR b63-alpha") and server.omp_rooms_build("PRR b64-stable")
        assert not server.omp_rooms_build("PRR b62-stable") and not server.omp_rooms_build("PRR i63-beta")
        assert not server.omp_rooms_build(None) and not server.omp_rooms_build("RR3 14.0.1")
    finally:
        cc.admin.admin.rooms = old_e
        server.OMP_ROOMS_BUILD[0] = old_build
    print("rooms panel ok")


# --- validation ---------------------------------------------------------------------------
T = int(time.time()) // 60 * 60 + 120
good = {"id": "sat", "name": "Saturday", "open": iso(T), "start": iso(T + 600), "track": 26, "laps": 5, "league": 2}
rooms, bad = cr.check_rooms({"rooms": [good]})
assert bad == [] and len(rooms) == 1, bad
r = rooms[0]
assert (r["size"], r["min_players"], r["rated"], r["private"], r["members"], r["contact"], r["notice"]) == \
    (8, 2, False, False, None, None, None), r
assert (r["open"], r["start"]) == (T, T + 600)
assert cr.check_entry(dict(good, start=None))[0]["start"] is None
assert r["race_now"] is False and cr.check_entry(dict(good, race_now=True))[0]["race_now"] is True   # v1.1
for change, why in ((dict(track=9999), "not a known track"), (dict(start=iso(T)), "open must be before start"),
                    (dict(size=1), "size"), (dict(size=44), "size"), (dict(min_players=9), "min_players"),
                    (dict(league=4), "league"), (dict(open="2026-11-28T23:50:00"), "UTC time"),
                    (dict(open="2026-02-30T10:00:00Z"), "no such date"), (dict(members=[]), "members"),
                    (dict(members=["x"]), "members"), (dict(colour="red"), "unknown key"), (dict(laps=0), "laps"),
                    (dict(id="a b"), "id"), (dict(rated="yes"), "rated"), (dict(contact=1), "contact"),
                    (dict(race_now="yes"), "race_now: true or false"),
                    (dict(race_now=True, private=True), "race_now: only for a public entry")):
    e, w = cr.check_entry(dict(good, **change))
    assert e is None and why in w, (change, w)
assert cr.check_entry(dict(good, _comment="ok"))[0] is not None, "_ keys are comments"
rooms, bad = cr.check_rooms({"rooms": [good, good, dict(good, id="x", track=1), 5]})
assert [x["id"] for x in rooms] == ["sat"] and [b[0] for b in bad] == ["sat", "x", "#4"], bad
assert cr.check_rooms([good]) == ([], [("file", 'not {"rooms": [...]}')])

with tempfile.TemporaryDirectory() as d:
    admin, live, cars = (os.path.join(d, f) for f in ("rooms.json", "live.json", "cars.json"))
    lines = []
    f = cr.CustomRoomsFile(admin, lines.append)
    assert f.entries() == [] and lines == [], "missing file: no rooms, quiet"
    entries = [good,
               {"id": "rated", "name": "Rated one", "open": iso(T), "start": iso(T + 600), "track": 24, "laps": 2,
                "league": 1, "rated": True},
               {"id": "priv", "name": "Private", "open": iso(T), "start": iso(T + 600), "track": 26, "laps": 1,
                "league": 1, "private": True, "members": [900005], "notice": "Private race"},
               {"id": "later", "name": "Later", "open": iso(T + 3600), "start": iso(T + 4000), "track": 26,
                "laps": 1, "league": 3, "notice": "Later race"},
               {"id": "rn", "name": "Race Now night", "open": iso(T), "start": iso(T + 600), "track": 26,
                "laps": 4, "league": 1, "race_now": True},
               {"id": "bad", "name": "Bad", "open": iso(T), "track": 9999, "laps": 1, "league": 1}]
    entries[0] = dict(good, notice="Saturday race at 21:00 (UTC-3)")
    json.dump({"rooms": entries}, open(admin, "w"))
    f.checked = 0
    assert [e["id"] for e in f.entries(force=True)] == ["sat", "rated", "priv", "later", "rn"]
    assert any("entry bad skipped: track 9999" in x for x in lines), lines

    # --- cars for MP --------------------------------------------------------------------------
    old_groups = server.OMP_GROUPS[0]
    old = (server.CUSTOM_ROOMS[0], server.OMP_STORE[0], server.OMP_SELECTOR[0])
    try:
        server.OMP_GROUPS[0] = GROUPS
        logs = []
        cc = server.CustomRooms(admin, live, cars, CFG, logs.append)
        cc.update_cars(T)
        assert json.load(open(cars)) == {"sat": [200, 201], "rated": [100, 101], "priv": [100, 101],
                                         "later": [300], "rn": [100, 101]}, json.load(open(cars))
        m = os.path.getmtime(cars)
        os.utime(cars, (m - 100, m - 100))
        cc.update_cars(T + 1)
        assert os.path.getmtime(cars) == m - 100, "unchanged: not written again"

        # --- MP makes the rooms; API before and while open ----------------------------------------
        server.CUSTOM_ROOMS[0] = cc
        code, hdrs, data, info = server.web_answer("GET", "/prr/api/rooms", {}, {}, b"", "1.2.3.4", None, None,
                                                   now=T - 60, store=server.OmpStore(), track_names={26: "Spa"})
        assert code == 200 and hdrs.get("Cache-Control") == "max-age=15", (code, hdrs)
        assert [x["id"] for x in data["rooms"]] == ["rated", "rn", "sat", "later"], data      # never "priv"
        assert {x["id"]: x["race_now"] for x in data["rooms"]} == \
            {"rated": False, "rn": True, "sat": False, "later": False}, data            # v6.68
        assert all(x["state"] == "upcoming" and x["link"] is None for x in data["rooms"]), data
        sat = next(x for x in data["rooms"] if x["id"] == "sat")
        assert (sat["name"], sat["track_name"], sat["laps"], sat["class"], sat["size"], sat["start"]) == \
            ("Saturday", "Spa", 5, "B League", 8, T + 600), sat

        init = lambda i: struct.pack("<BII", 0, 2, i)                                   # noqa: E731
        dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay           # noqa: E731
        with contextlib.redirect_stdout(io.StringIO()):
            srv = mp.Server("game", start_delay=0, game_host="203.0.113.9", game_port=62001,
                            custom_rooms=cr.CustomRoomsFile(admin, lambda t: None), custom_live=live,
                            custom_cars=mp.CustomCars(cars))
            srv.tick(unix=T)
            phones = {}
            for k, member in enumerate((1001, 900002, 900003, 1004), 1):
                addr = ("10.12.0.%d" % k, k)
                phones[member] = addr
                srv.answer(init(0xA00 + k), addr)
                srv.answer(dat(0xA00 + k, 0, struct.pack("<BI", mp.MSG_MEMBER_ID, member)), addr)
            st = srv.custom["sat"]
            for k, member in enumerate((1001, 900002), 1):
                srv.answer(dat(0xA00 + k, 1, struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, st["link"], st["key"])),
                           phones[member])
                srv.answer(dat(0xA00 + k, 2, struct.pack("<Bhh", mp.MSG_CAR, 200, 0)), phones[member])
            rt = srv.custom["rated"]
            for k, member in enumerate((900003, 1004), 3):
                srv.answer(dat(0xA00 + k, 1, struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rt["link"], rt["key"])),
                           phones[member])
                srv.answer(dat(0xA00 + k, 2, struct.pack("<Bhh", mp.MSG_CAR, 100, 0)), phones[member])
            # v6.68 / MP v0.44 (#1109 D3): two phones tap Race Now, with different event ids
            for k, (member, event) in enumerate(((1020, 5000), (1021, 5001)), 20):
                addr = ("10.12.0.%d" % k, k)
                srv.answer(init(0xA00 + k), addr)
                srv.answer(dat(0xA00 + k, 0, struct.pack("<BI", mp.MSG_MEMBER_ID, member)), addr)
                srv.answer(dat(0xA00 + k, 1, struct.pack("<Bhh", mp.MSG_CAR, 101, 0)), addr)
                srv.answer(dat(0xA00 + k, 2, struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 1, -1, event)), addr)
            assert [srv.conns[a].member for a in srv.custom["rn"]["rooms"][0].players] == [1020, 1021]
            srv.tick(unix=T + 1)
        code, hdrs, data, info = server.web_answer("GET", "/prr/api/rooms", {}, {}, b"", "1.2.3.4", None, None,
                                                   now=T + 1, store=server.OmpStore(), track_names={26: "Spa"})
        sat = next(x for x in data["rooms"] if x["id"] == "sat")
        assert sat["state"] == "open" and sat["rooms"] == [{"players": 2, "ready": 2, "state": "open"}], sat
        # v6.77: the link's event is (schedule week % 10) * 1000 + 1 (CFG's week 7 -> 7001); the game
        # drops a link of another week's digit (the fixed 6001 of v6.60-v6.76 worked only in a "6" week)
        # v6.79: the last field is the room's size (8 here); 1 made a lone joiner fail in car select
        assert sat["link"] == f"rr3://MultiplayerInvite/203.0.113.9:62001:{st['link']}:{st['key']}:7001:8", sat
        assert server.custom_link_event(dict(CFG, week=2968), T) == 8001
        assert server.custom_link_event(dict(CFG, week=2970), T) == 1
        assert server.custom_link_event(None, T) == 6001, "no schedule: the old fixed event"
        assert sat["intent"].startswith("intent://MultiplayerInvite#Intent;scheme=rr3;"), sat
        assert server.parse_invite_request(struct.pack("<III", 1, 91184, len(sat["link"])) + sat["link"].encode()
                                           )[1]["room"] == st["link"], "the link reads like an invite link"
        # the links carry a random room id and pass key, which can contain "1001" (a flaky failure
        # about 1 run in 80): checked exactly above, left out of the member id check
        shown = json.dumps({**data, "rooms": [{k: v for k, v in x.items() if k not in ("link", "intent")}
                                              for x in data["rooms"]]})
        assert "1001" not in shown and "priv" not in shown, "no member ids, no private entries"

        # --- room popups (v6.64): per build, again at each start until in the room -----------------
        assert data["game_build"] == 62 and data["game_build_ios"] == 0, data
        assert cc.news_items(1001, T + 1) == ([], ""), "1001 is in the sat room: no popup"
        items, info = cc.news_items(900005, T + 1)                        # no build: the site's way
        assert info == "room notice: sat, priv", info
        txt = items[0]
        assert b"Saturday" in txt and b"Track 26, 5 laps, starts " in txt and b" UTC." in txt, txt
        assert b"Saturday race at 21:00 (UTC-3)" in txt and b"Join via Chrome" in txt and b"b62" in txt, txt
        assert b"rr3://" not in txt, "no rr3:// for an older build (#918)"
        items2, info = cc.news_items(900005, T + 2, "PRR b61-stable")
        assert info == "room notice: sat, priv, 2 again", info
        id1, id2 = (struct.unpack_from("<I", x)[0] for x in (items[0], items2[0]))
        assert id1 != id2 and server.CUSTOM_NEWS_BASE <= min(id1, id2), (id1, id2)
        items, info = cc.news_items(1006, T + 1, "PRR b62-alpha")       # rrtv-link@v2: the link, in game
        assert info == "room notice: sat" and sat["link"].encode() in items[0], info
        assert b"VIEW CONTENT" in items[0] and b"Chrome" not in items[0], items[0]
        items, info = cc.news_items(900012, T + 1, "PRR i09-stable", True)    # iPhone: the site's Join
        assert info == "room notice: sat" and b"rr3://" not in items[0] and b"Chrome" not in items[0], items[0]
        old_ios = server.RR3_LINK_IOS_BUILD[0]
        try:                                                            # v6.65: an iPhone from --rr3-link-ios-build
            server.RR3_LINK_IOS_BUILD[0] = 15
            items, info = cc.news_items(1014, T + 1, "PRR i15-beta", True)
            assert info == "room notice: sat" and sat["link"].encode() in items[0], items[0]
            assert b"VIEW CONTENT" in items[0], items[0]
            items, info = cc.news_items(1015, T + 1, "PRR i14-stable", True)    # older iPhone: the site's Join
            assert b"rr3://" not in items[0] and b"Chrome" not in items[0], items[0]
            assert server.member_join(1016) == ("chrome", None)
            server.MEMBER_BUILDS[1016] = ("i", 15)
            assert server.member_join(1016) == ("game", "i15")
            server.MEMBER_BUILDS[1016] = ("i", 14)
            assert server.member_join(1016) == ("ios", "i14")
            server.RR3_LINK_IOS_BUILD[0] = 0
            assert server.member_join(1016) == ("ios", "i14")
            assert not server.rr3_link_build("PRR i15-beta")
        finally:
            server.RR3_LINK_IOS_BUILD[0] = old_ios
            server.MEMBER_BUILDS.pop(1016, None)
        assert cc.news_items(1006, T - 10) == ([], ""), "before open: nothing"
        assert cc.news_items(1007, T + 600) == ([], ""), "from start: nothing"
        assert cc.news_items(1008, T + 3700)[1] == "room notice: later"
        assert cc.news_items(1013, T + 3700, "PRR b62-alpha") == ([], ""), "b62: no room open yet, no popup"
        r, info = server.news_room_reply(900009, "PRR b61-stable", False, None, lambda m: "", now=T + 5)
        assert r is not None and "room notice: sat" in info, info

        # --- v6.70: the ROOMS panel's rooms in 10536 field 18 ------------------------------------------
        check_panel(cc, sat["link"], rt)

        # --- the site's Join: queues the popup for a b62+ member ---------------------------------------
        times = server.Times(os.path.join(d, "times.json"), None, "PRR", False,
                             server_key=server.load_server_key(os.path.join(d, "server.key")),
                             members_path=os.path.join(d, "members.json"),
                             usernames_path=os.path.join(d, "usernames.json"))
        friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
        k62, k61, kin = "a" * 15 + "1", "b" * 15 + "2", "c" * 15 + "3"
        m62, m61, m_in = (times.member_id(k) for k in (k62, k61, kin))
        server.remember_member_build(m62, "PRR b62-alpha")
        server.remember_member_build(m61, "PRR b61-stable")
        server.remember_member_build(m_in, "PRR b62-alpha")

        def web(method, what, key, body=b""):
            h = {"Cookie": f"prr_session={friends.new_session(key)}", "X-PRR": "1"}
            return server.web_answer(method, "/prr/api/" + what, {}, h, body, "9.9.9.9", times, friends, now=T + 2)

        server.NEWS_POLL_BUILD[0] = 0                                # rrtv-link@v2 without news-poll@v1
        assert cc.news_items(m62, T + 2, "PRR b62-alpha")[1] == "room notice: sat", "rated has no notice: not yet"
        got = dict(web("GET", "me/rooms", k62)[2])
        assert got.pop("league", 1) in (1, 2, 3), got           # v6.80: the served league (site hint)
        assert got == {"join": "game", "build": "b62", "queued": [], "game_build": 62,
                       "game_build_ios": 0, "close": False}, got
        code, _h, d1, info = web("POST", "me/rooms/join", k62, b'{"id": "rated"}')
        assert code == 200 and d1 == {"ok": True, "queued": "rated", "text": "Open or restart RR3 to join",
                                      "close": False}, d1
        assert "popup queued" in info, info
        code, _h, _d, info = web("POST", "me/rooms/join", k62, b'{"id": "rated"}')
        assert code == 200 and "already queued" in info, info
        assert web("GET", "me/rooms", k62)[2]["queued"] == ["rated"]
        items, info = cc.news_items(m62, T + 3, "PRR b62-alpha")
        assert info == "room notice: sat, rated, 1 again" and len(items) == 2, info    # rated: one offer
        assert cc.link("rated").encode() in items[1] and b"Rated one" in items[1]
        items4, info = cc.news_items(m62, T + 4, "PRR b62-alpha")
        assert info == "room notice: sat, rated, 2 again", info
        # v6.67 (#1109 §8.6): news-poll@v1 (b62) sends 10748 after each browser close: the queued room
        # first; an offer less than --news-poll-hold-s old keeps its id; a Join after it offers it again
        server.NEWS_POLL_BUILD[0] = 62
        assert web("GET", "me/rooms", k62)[2]["close"] is True
        assert not server.member_news_poll(m61) and server.member_news_poll(m62)
        items, info = cc.news_items(m62, T + 5, "PRR b62-alpha", poll=True)
        assert info == "room notice: rated, sat, 2 kept", info
        ids = [struct.unpack_from("<I", x)[0] for x in items]
        assert b"Rated one" in items[0] and ids == [struct.unpack_from("<I", x)[0] for x in items4[::-1]], ids
        items_k, info = cc.news_items(m62, T + 6, "PRR b62-alpha", poll=True)
        assert [struct.unpack_from("<I", x)[0] for x in items_k] == ids, info      # same ids: no new popup
        code, d4, info = cc.queue(m62, "rated", T + 7)                  # Join again on the site
        assert code == 200 and d4["close"] is True and d4["text"] == server.ROOM_QUEUED_TEXT_POLL, d4
        assert "already queued (again)" in info, info
        items, info = cc.news_items(m62, T + 8, "PRR b62-alpha", poll=True)
        assert info == "room notice: rated, sat, 1 again, 1 kept", info
        assert struct.unpack_from("<I", items[0])[0] != ids[0] and struct.unpack_from("<I", items[1])[0] == ids[1]
        items, info = cc.news_items(m62, T + 8 + server.NEWS_POLL_HOLD_S[0], "PRR b62-alpha", poll=True)
        assert info == "room notice: rated, sat, 2 again", info         # the hold is over
        r, info = server.news_room_reply(m62, "PRR b62-alpha", False, None, lambda m: "",
                                         now=T + 9 + server.NEWS_POLL_HOLD_S[0])
        assert info == "room notice: rated, sat, 2 kept", info          # the news room answer: poll by label
        code, _h, d2, info = web("POST", "me/rooms/join", k61, b'{"id": "rated"}')
        assert code == 409 and "b62" in d2["error"] and d2["join"] == "chrome", (code, d2)
        assert web("GET", "me/rooms", k61)[2]["join"] == "chrome"
        assert web("POST", "me/rooms/join", k62, b'{"id": "priv"}')[0] == 404, "private: not by the site"
        assert web("POST", "me/rooms/join", k62, b'{"id": "nope"}')[0] == 404
        assert web("POST", "me/rooms/join", k62, b'{"id": 5}')[0] == 400
        assert web("POST", "me/rooms/join", k62, b'{"id": "rated"}')[0] == 200
        # a member already in the room (MP's live file): 409
        live_data = json.load(open(live))
        next(x for x in live_data["rooms"] if x["entry"] == "rated")["members"].append(m_in)
        json.dump(live_data, open(live, "w"))
        os.utime(live, (time.time() + 5, time.time() + 5))
        code, _h, d3, _i = web("POST", "me/rooms/join", kin, b'{"id": "rated"}')
        assert code == 409 and "already in" in d3["error"], d3
        assert cc.queue(m62, "rated", T + 600)[0] == 409, "closed at start"
        code, _h, _d, _i = server.web_answer("POST", "/prr/api/me/rooms/join", {}, {"X-PRR": "1"}, b'{"id": "rated"}',
                                             "9.9.9.9", times, friends, now=T + 2)
        assert code == 401, "login needed"

        # --- start: MP starts the rooms; StartMatch uses the entry -----------------------------------
        with contextlib.redirect_stdout(io.StringIO()):
            srv.tick(unix=T + 600)
        rows = {r["entry"]: r for r in json.load(open(live))["rooms"]}
        assert rows["sat"]["state"] == "started" and sorted(rows["sat"]["members"]) == [1001, 900002], rows
        server.OMP_STORE[0] = store = server.OmpStore()
        server.OMP_SELECTOR[0] = server.OmpSelectorRooms(None)
        now = int(time.time())
        r1, i1 = server.start_match_reply(CFG, start_match([1001, 900002]), now, member=1001)
        r2, i2 = server.start_match_reply(CFG, start_match([1001, 900002]), now + 1, member=900002)
        f1, f2 = struct.unpack("<9I", r1), struct.unpack("<9I", r2)
        assert f1[1:3] == (26, 5) and f1[0] == f2[0] and f1[3] == 2, (f1, f2)          # league 2 pays B (2)
        assert "track 26, laps 5" in i1 and "custom room sat (unrated)" in i1, i1
        m = next(iter(store.open.values()))
        assert m["room"] == "sat" and m["room_name"] == "Saturday" and m["private"] is True, m
        for sender, slot in ((1001, 0), (900002, 1)):
            server.finished_match_reply(CFG, finished([1001, 900002], slot), now + 200, member=sender)
        rec = store.records[-1]
        assert rec["room"] == "sat" and rec["private"] is True and rec["room_private"] is False, rec
        assert server.race_head(rec, {})["room"] == "Saturday"
        # v6.68 (#1109 D3): the Race Now room (event ids 5000 and 5001) gets the entry's track and laps
        r6, i6 = server.start_match_reply(CFG, start_match([1020, 1021]), now, member=1020)
        assert struct.unpack("<9I", r6)[1:3] == (26, 4) and "custom room rn (unrated)" in i6, i6
        assert any(x.get("room") == "rn" for x in store.open.values())
        # a rated entry: not private
        r3, i3 = server.start_match_reply(CFG, start_match([900003, 1004]), now, member=900003)
        assert struct.unpack("<9I", r3)[1:3] == (24, 2) and "custom room rated (rated)" in i3, i3
        m = [x for x in store.open.values() if x.get("room") == "rated"][0]
        assert m["private"] is False, m
        # other players: the rotation, no tag
        r4, i4 = server.start_match_reply(CFG, start_match([1010, 1011]), now, member=1010)
        rot = CFG["races"][server.omp_current_race(CFG, now)]
        assert struct.unpack("<9I", r4)[1:3] == (rot["track"], rot["laps"]) and "custom room" not in i4, i4
        assert not any(x.get("room") for x in store.open.values() if 1010 in [s[0] for s in x["starters"]])
        # long after the start the same players race OMP again: no tag
        r5, i5 = server.start_match_reply(CFG, start_match([1001, 900002]), now + server.SELECTOR_START_S + 60,
                                          member=1001)
        assert "custom room" not in i5, i5
    finally:
        server.OMP_GROUPS[0] = old_groups
        server.CUSTOM_ROOMS[0], server.OMP_STORE[0], server.OMP_SELECTOR[0] = old

# --- v1.2 (#1218): repeating entries ----------------------------------------------------------
R0 = 1796688000                              # 2026-12-08 00:00:00 UTC
rep = {"id": "nascar", "name": "NASCAR ovals", "open": iso(R0 - 300), "start": iso(R0), "every": 1200,
       "races": [{"track": 92, "laps": 8}, {"track": 31, "laps": 8}, {"track": 87, "laps": 16}],
       "league": 1, "size": 22, "contact": True}
e, why = cr.check_entry(rep)
assert why is None and e["every"] == 1200 and (e["track"], e["laps"]) == (92, 8) and e["until"] is None, why
for change, words in (({"every": 60}, "every: 300-86400"), ({"start": None}, "every needs a start"),
                      ({"open": iso(R0 - 1500)}, "lead time"), ({"id": "x" * 32}, "at most 31"),
                      ({"notice": "hi"}, "notice: not with every"), ({"until": iso(R0 - 60)}, "until must not be before"),
                      ({"track": 26}, "instead of track and laps"), ({"races": []}, "races: a list"),
                      ({"races": [{"track": 9999, "laps": 3}]}, "known track id"),
                      ({"races": [{"track": 92, "laps": 3, "name": "x"}]}, "known track id")):
    x, w = cr.check_entry(dict(rep, **change))
    assert x is None and words in w, (change, w)
plain = {k: v for k, v in rep.items() if k not in ("every", "races")}
assert "need every" in cr.check_entry(dict(plain, track=92, laps=8, until=iso(R0)))[1]
assert "need every" in cr.check_entry(dict(plain, track=92, laps=8, races=rep["races"]))[1]
one, why = cr.check_entry(dict(plain, track=92, laps=8, every=1800))        # one track, repeating
assert why is None and one["races"] is None

def starts(entries, now):
    return [(x["id"], x["open"], x["start"], x["track"], x["laps"]) for x in cr.expand(entries, now)]
assert starts([e], R0 - 3000) == [], "more than two periods before the first open: nothing yet"
got = starts([e], R0 - 200)                  # the first room is open: it and the next two starts
assert got == [("nascar-12080000", R0 - 300, R0, 92, 8), ("nascar-12080020", R0 + 900, R0 + 1200, 31, 8),
               ("nascar-12080040", R0 + 2100, R0 + 2400, 87, 16)], got
assert len(starts([e], R0 - 400)) == 2, "a start is listed two periods before its room opens"
got = starts([e], R0 + 3 * 1200 + 10)        # just after the 4th start (Daytona again); the 1st is over an hour old
assert [g[0] for g in got] == ["nascar-12080020", "nascar-12080040", "nascar-12080100", "nascar-12080120",
                               "nascar-12080140"], got
assert got[2][3:] == (92, 8) and got[3][3:] == (31, 8), got
assert all(x["repeat_of"] == "nascar" and x["every"] is None and x["size"] == 22 and x["contact"] is True
           for x in cr.expand([e], R0)), "a start is a plain entry with the entry's settings"
late = starts([e], R0 + 86400 + 5)           # a day later: only the starts near now (the first is 3600 s old)
assert len(late) == 5 and late[0][2] == R0 + 86400 - 2400 and late[-1][2] == R0 + 86400 + 2400, late
u, _w = cr.check_entry(dict(rep, until=iso(R0 + 1200)))
assert [g[2] for g in starts([u], R0 + 1300)] == [R0, R0 + 1200], "until is the last start"
assert starts([u], R0 + 1200 + 3601) == [], "over: nothing left"
assert starts([one], R0 + 10)[1][3:] == (92, 8)
assert cr.expand([cr.check_entry(good)[0]], R0) == [cr.check_entry(good)[0]], "a plain entry is not touched"
# v1.4 (#1238): the servers pass time.time(), a float; more than an hour after the first start
# v1.2-v1.3 raised TypeError ('float' object cannot be interpreted as an integer)
for t in (R0 + 3 * 1200 + 10, R0 + 86400 + 5, R0 + 3601):
    assert starts([e], t + 0.5) == starts([e], t), t
    assert isinstance(cr.expand([e], t + 0.5)[0]["start"], int), t

with tempfile.TemporaryDirectory() as d:
    admin, live, cars = (os.path.join(d, f) for f in ("rooms.json", "live.json", "cars.json"))
    json.dump({"rooms": [rep]}, open(admin, "w"))
    f = cr.CustomRoomsFile(admin, lambda t: None)
    f.clock = lambda: R0 + 10
    assert [x["id"] for x in f.entries()] == ["nascar-12080000", "nascar-12080020", "nascar-12080040"]
    assert [x["id"] for x in f.base()] == ["nascar"]
    assert f.get("nascar-12080020")["track"] == 31 and f.get("nascar") is None
    assert [x["id"] for x in f.entries(now=R0 + 1300)][-1] == "nascar-12080100"
    cc = server.CustomRooms(admin, live, cars, CFG, lambda t: None)
    cc.admin.clock = lambda: R0 + 10
    data, _info = cc.api(R0 + 10, {92: "Daytona Speedway", 31: "Indianapolis Speedway", 87: "Richmond"})
    listed = [(x["id"], x["track_name"], x["laps"], x["state"], x["start"]) for x in data["rooms"]]
    assert listed == [("nascar-12080000", "Daytona Speedway", 8, "closed", R0),
                      ("nascar-12080020", "Indianapolis Speedway", 8, "upcoming", R0 + 1200),
                      ("nascar-12080040", "Richmond", 16, "upcoming", R0 + 2400)], listed
    # v1.4 (#1238): CC's clock and timer pass floats; the entry is over an hour past its first start
    cc.admin.clock = lambda: R0 + 7200.5
    assert [x["id"] for x in cc.entries()][0] == "nascar-12080100", cc.entries()
    cc.update_cars(R0 + 7200.5)                 # CC's settle_timer: raised TypeError before v1.4
    assert os.path.exists(cars)
print("repeating entries ok")

# --- v1.5 (#1269): club rounds ------------------------------------------------------------
club = dict(good, id="c-1-2-3", private=True, members=[1001, 900002], cars="PRR_GT3_2018_19",
            round={"club": 1, "champ": 2, "round": 3}, overflow=False)
e, why = cr.check_entry(club)
assert why is None and e["cars"] == "PRR_GT3_2018_19" and e["round"] == {"club": 1, "champ": 2, "round": 3}, why
assert e["overflow"] is False and cr.check_entry(good)[0]["overflow"] is True
assert cr.check_entry(good)[0]["cars"] is None and cr.check_entry(good)[0]["round"] is None
for change, why in ((dict(cars="a b"), "cars"), (dict(cars=5), "cars"), (dict(round={"club": 1}), "round"),
                    (dict(round={"club": 1, "champ": 0, "round": 1}), "round"), (dict(overflow=0), "overflow"),
                    (dict(round={"club": 1, "champ": 2, "round": True}), "round")):
    x, w = cr.check_entry(dict(club, **change))
    assert x is None and why in w, (change, w)
with tempfile.TemporaryDirectory() as d:
    a, p_, c = (os.path.join(d, f) for f in ("a.json", "p.json", "c.json"))
    json.dump({"rooms": [dict(good, id="same")]}, open(a, "w"))
    json.dump({"rooms": [dict(good, id="p-1-1"), dict(good, id="same", name="player")]}, open(p_, "w"))
    json.dump({"rooms": [club, dict(good, id="p-1-1", name="club")]}, open(c, "w"))
    s3 = cr.CustomRoomsSet(cr.CustomRoomsFile(a, lambda t: None), cr.CustomRoomsFile(p_, lambda t: None),
                           cr.CustomRoomsFile(c, lambda t: None, limit=cr.CLUB_ENTRIES_MAX))
    got = {x["id"]: x["name"] for x in s3.base()}
    assert got == {"same": "Saturday", "p-1-1": "Saturday", "c-1-2-3": "Saturday"}, got
    assert s3.get("c-1-2-3")["round"]["round"] == 3
    assert cr.CustomRoomsSet(None, None, cr.CustomRoomsFile(c, lambda t: None)).get("c-1-2-3") is not None
print("club rounds (v1.5) ok")
print("all checks passed")
