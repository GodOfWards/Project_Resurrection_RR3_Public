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
  start-less entry says "waits for N players" (v7.33, #1227: was "when
  full"); text parts printable ASCII without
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
- rr3_cc_server.py v7.20 (#1269): a balanced EA group (stock PR spread
  at most 0.5) is kept like a shipped PRR_ group, named "F1 2024" from
  the clubs table, with its payout league; a wide one and one with a car
  without a stock PR are skipped, the log line giving why.
- rr3_custom_rooms v1.6, rr3_cc_server.py v7.19, rr3_mp_server.py v0.58
  (#1532): check_entry refuses tracks 29 and 143 (also in "races"), a
  size over 22 or over the track's grid seats (sebring-johnson 14; the
  smallest grid of "races"), "cars" with "race_now"; "league" is filled
  with 1 when "cars" is set; MP's GRID_SEATS is the module's. CC keeps an
  entry with "cars" only for a shipped PRR_ group (clubs' group_ready; an
  unshipped or EA group, or --clubs off: skipped, logged once, no cars
  list, not listed), with the group's payout league; /prr/api/rooms gives
  "cars" and "group_name"; the ROOMS panel shows the group and no "pick
  X first"; follow() gives (payout league, entry, group) for site Join,
  private rooms and players in the room (v7.35, #1651: also MP v0.68's
  "seats", a seat CC never saw in "members"; v7.34, #1227: and, after MP took
  them out, the room MP last seated them in, unless a site Join came after
  that seat; not once that room started); through answer_for, 10536 serves
  the group in fields 4-6 and the payout league in field 32, the served
  league left as it was; the site Join of a group room is refused for an
  older build; MP refuses a join to a "cars" entry without a list (47),
  and a car outside the group is refused naming the group.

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
        assert full[0] == "Full/room?" and full[1].endswith(" - waits for 8 players"), full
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
        # v7.27 (#1585): --news-poll-ios-build for iPhones (0 = none)
        mi = 999015
        server.MEMBER_BUILDS[mi] = ("i", 15)
        assert not server.member_news_poll(mi)
        server.NEWS_POLL_IOS_BUILD[0] = 15
        assert server.member_news_poll(mi) and server.news_poll_build("PRR i15-beta")
        assert not server.news_poll_build("PRR i14-beta") and not server.news_poll_build("PRR b61-beta")
        server.MEMBER_BUILDS[mi] = ("i", 14)
        assert not server.member_news_poll(mi)
        server.NEWS_POLL_IOS_BUILD[0] = 0
        del server.MEMBER_BUILDS[mi]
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
                      ({"races": [{"track": 9999, "laps": 3}]}, "known online track id"),
                      ({"races": [{"track": 92, "laps": 3, "name": "x"}]}, "known online track id")):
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

# --- v1.6 / CC v7.19 / MP v0.58 (#1532): any track, any shipped car group ------------------
import rr3_cc_blob as blob  # noqa: E402
import rr3_clubs  # noqa: E402

assert mp.GRID_SEATS is cr.GRID_SEATS, "MP uses the module's grid seats"
g = dict(good, cars="PRR_F1_2020")
del g["league"]
e, why = cr.check_entry(g)
assert why is None and e["league"] == 1, ("league filled with 1 when cars is set", why)
assert "league" in cr.check_entry(dict(good, league=None))[1], "no cars: league still needed"
for change, words in ((dict(track=29), "not an online race layout"), (dict(track=143), "not an online race layout"),
                      (dict(size=23), "size: 2-22"), (dict(track=208, size=15), "size: 2-14 (the track's grid seats)"),
                      (dict(track=213, size=21), "size: 2-20"), (dict(race_now=True), "race_now: not with cars")):
    x, w = cr.check_entry(dict(g, **change))
    assert x is None and words in w, (change, w)
assert cr.check_entry(dict(g, track=208, size=14))[1] is None
r6 = dict(rep, size=22, races=[{"track": 92, "laps": 3}, {"track": 209, "laps": 3}])
assert "smallest grid of races" in cr.check_entry(r6)[1] and cr.check_entry(dict(r6, size=14))[1] is None
assert "online track" in cr.check_entry(dict(rep, races=[{"track": 143, "laps": 3}]))[1]
assert "size: 2-22" in cr.check_entry(dict(good, size=43))[1], "every custom room: 22 at most"
print("v1.6 entry checks ok")

GROUPS6 = {"PRR_F1_2020": [700, 701], "PRR_NOT_SHIPPED": [800], "LEAGUE_A_GT3": [900], "G1": [100, 101],
           "OMP_V1310_TOURNAMENT_006": [710, 711], "EA_WIDE": [700, 800]}   # v7.20: a balanced and a wide EA group
here = os.path.join(HERE, "..", "..", "tables")
clubs = rr3_clubs.Clubs(ctx=rr3_clubs.Ctx(
    groups=lambda: GROUPS6, car_pr={700: ("F1 a", 90.0), 701: ("F1 b", 91.0), 800: ("X", 40.0),
                                    710: ("2024 Mercedes-AMG F1 W15", 90.1), 711: ("2024 Ferrari SF-24", 90.5)},
    tracks=rr3_clubs.load_tracks(os.path.join(here, "track-grid-spots.csv"), {},
                                 table=os.path.join(here, "track-names.csv"))))
clubs.shipped = {"PRR_F1_2020": 1}
clubs.data["uptake_ready"]["PRR_F1_2020"] = {"at": 1, "why": "test"}
PAY = clubs.pay("PRR_F1_2020")
assert PAY == 3, PAY                                    # stock PR 91: A League's payout
saved6 = (server.CLUBS[0], server.OMP_GROUPS[0], server.CUSTOM_ROOMS[0], server.OMP_LEAGUES[0], server.OMP_STORE[0],
          server.RR3_LINK_BUILD[0], dict(server.MEMBER_BUILDS))
try:
    server.CLUBS[0], server.OMP_GROUPS[0] = clubs, GROUPS6
    server.RR3_LINK_BUILD[0] = 62
    with tempfile.TemporaryDirectory() as d:
        admin, live, cars = (os.path.join(d, f) for f in ("rooms.json", "live.json", "cars.json"))
        rooms6 = [dict(good, id="f1", name="F1 night", cars="PRR_F1_2020", track=208, size=12, start=None),
                  dict(good, id="nope", name="Not shipped", cars="PRR_NOT_SHIPPED"),
                  dict(good, id="ea", name="EA group", cars="LEAGUE_A_GT3"),
                  dict(good, id="ea_f1", name="F1 2024 night", cars="OMP_V1310_TOURNAMENT_006"),   # v7.20
                  dict(good, id="ea_wide", name="Wide EA", cars="EA_WIDE"),
                  dict(good, id="priv", name="Private F1", cars="PRR_F1_2020", private=True, members=[4001],
                       open=iso(T + 300), start=iso(T + 900))]
        json.dump({"rooms": rooms6}, open(admin, "w"))
        logs = []
        cc = server.CustomRooms(admin, live, cars, CFG, logs.append)
        server.CUSTOM_ROOMS[0] = cc
        assert [x["id"] for x in cc.entries()] == ["f1", "ea_f1", "priv"], cc.entries()
        assert cc.entries()[0]["league"] == PAY and cc.admin.get("f1")["league"] == PAY, "the group's payout league"
        skipped = [x for x in logs if "not a shipped group" in x]
        assert len(skipped) == 3 and "custom rooms: nope: cars PRR_NOT_SHIPPED not a shipped group, skipped" \
            in skipped[0] and "ea: cars LEAGUE_A_GT3" in skipped[1] and "no stock PR for car(s) 900" in skipped[1] \
            and "ea_wide: cars EA_WIDE" in skipped[2] and "stock PR spread 50.0 is over 0.5" in skipped[2], logs
        cc.entries()
        assert len([x for x in logs if "not a shipped group" in x]) == 3, "logged once"
        assert next(x for x in cc.entries() if x["id"] == "ea_f1")["league"] == 3, "v7.20: a balanced EA group's payout league (PR 90.5: A)"
        cc.update_cars(T)
        written = json.load(open(cars))
        assert written.get("f1") == [700, 701] and "nope" not in written and "ea" not in written, written
        assert written.get("ea_f1") == [710, 711] and "ea_wide" not in written, written
        data, _i = cc.api(T, {208: "Sebring Johnson"})
        f1 = next(x for x in data["rooms"] if x["id"] == "f1")
        assert (f1["cars"], f1["group_name"], f1["class"], f1["league"]) == ("PRR_F1_2020", "F1 2020", "F1 2020", 3), f1
        assert {x["id"] for x in data["rooms"]} == {"f1", "ea_f1"}, "skipped and private entries are not listed"
        ea = next(x for x in data["rooms"] if x["id"] == "ea_f1")
        assert (ea["cars"], ea["group_name"], ea["class"]) == ("OMP_V1310_TOURNAMENT_006", "F1 2024", "F1 2024"), ea
        assert server.group_title("OMP_V1310_TOURNAMENT_006") == "F1 2024" and server.group_title("G1") == "G1"
        rows = cc.panel_rooms(4002, T + 1, 1)
        f1row = next(r for r in rows if r[0] == "F1 night")
        assert "F1 2020" in f1row[1] and "first" not in f1row[1], f1row
        # follow: site Join, a private room that lists them, MP has them in the room
        cc.queued[("f1", 4002)] = T
        assert cc.follow(4002, T + 1) == (PAY, "f1", "PRR_F1_2020")
        assert cc.follow(4001, T + 1) == (PAY, "priv", "PRR_F1_2020"), "private, 10 min before it opens"
        cc.queued.clear()
        json.dump({"host": "203.0.113.9", "port": 62001, "rooms": [
            {"entry": "f1", "state": "open", "members": [4003], "changed": T, "link": 9, "key": 9, "size": 12}]},
            open(live, "w"))
        os.utime(live, (T + 2, T + 2))
        assert cc.follow(4003, T + 2) == (PAY, "f1", "PRR_F1_2020")
        # v7.34 (#1227): made f1, tapped Join on ea_f1, then seated in f1 and taken out: f1 stays
        cc.queued[("f1", 4004)] = T
        cc.queued_seq[("f1", 4004)] = cc.next_seq()
        cc.queued[("ea_f1", 4004)] = T + 1
        cc.queued_seq[("ea_f1", 4004)] = cc.next_seq()

        def live_f1(members, t, state="open"):
            json.dump({"host": "203.0.113.9", "port": 62001, "rooms": [
                {"entry": "f1", "state": state, "members": members, "changed": t, "link": 9, "key": 9, "size": 12},
                {"entry": "ea_f1", "state": "open", "members": [], "changed": t, "link": 8, "key": 8, "size": 12}]},
                open(live, "w"))
            os.utime(live, (t, t))

        assert cc.follow(4004, T + 2) == (3, "ea_f1", "OMP_V1310_TOURNAMENT_006"), "not seated: the newest Join"
        live_f1([4003, 4004], T + 3)
        assert cc.follow(4004, T + 3) == (PAY, "f1", "PRR_F1_2020"), "seated in f1"
        live_f1([4003], T + 4)                                       # taken out (47)
        assert cc.follow(4004, T + 4) == (PAY, "f1", "PRR_F1_2020"), "taken out: still f1, not the older Join"
        cc.queued[("ea_f1", 4004)] = T + 5                           # Join again on the site: a new choice
        cc.queued_seq[("ea_f1", 4004)] = cc.next_seq()
        assert cc.follow(4004, T + 5) == (3, "ea_f1", "OMP_V1310_TOURNAMENT_006"), "a Join after the seat wins"
        live_f1([4004], T + 6)                                       # seated in f1 again
        assert cc.follow(4004, T + 6) == (PAY, "f1", "PRR_F1_2020")
        live_f1([], T + 7)
        assert cc.follow(4004, T + 7) == (PAY, "f1", "PRR_F1_2020")
        live_f1([], T + 8, state="started")                          # f1 started without them: the Join
        assert cc.follow(4004, T + 8) == (3, "ea_f1", "OMP_V1310_TOURNAMENT_006"), "a started room isn't held"
        cc.queued.clear()
        cc.queued_seq.clear()
        assert cc.follow(4004, T + 8) is None
        # v7.35 (#1651): seats CC never saw in "members" (seated and taken out between two reads)
        cc.queued[("ea_f1", 4005)] = T                               # a Join before the seat
        cc.queued_seq[("ea_f1", 4005)] = cc.next_seq()
        cc.queued[("ea_f1", 4006)] = T + 9                           # a Join after the seat
        cc.queued_seq[("ea_f1", 4006)] = cc.next_seq()
        json.dump({"host": "203.0.113.9", "port": 62001, "rooms": [
            {"entry": "f1", "state": "open", "members": [4003], "changed": T, "link": 9, "key": 9, "size": 12,
             "seats": [[4003, T + 1], [4005, T + 8.25], [4006, T + 8.5]]},
            {"entry": "ea_f1", "state": "open", "members": [], "changed": T, "link": 8, "key": 8, "size": 12,
             "seats": [[4005, T + 1.5], "bad", [4007]]}]}, open(live, "w"))
        os.utime(live, (T + 8.75, T + 8.75))
        assert cc.follow(4005, T + 9) == (PAY, "f1", "PRR_F1_2020"), "a missed seat: f1, its newest seat"
        assert cc.follow(4006, T + 9) == (3, "ea_f1", "OMP_V1310_TOURNAMENT_006"), "a Join after the seat wins"
        assert cc.follow(4003, T + 9) == (PAY, "f1", "PRR_F1_2020"), "in members as before"
        seq = cc.held[4005][1]
        os.utime(live, (T + 8.8, T + 8.8))                           # read again, same seats: no new seq
        cc.follow(4005, T + 9)
        assert cc.held[4005][1] == seq, cc.held
        cc.queued.clear()
        cc.queued_seq.clear()
        cc.held.pop(4005)
        cc.held.pop(4006)
        live_f1([4003], T + 9)
        # through answer_for: 10536 serves the group (fields 4-6) and the payout league (field 32)
        key = server.load_server_key(os.path.join(d, "server.key"))
        times6 = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                              members_path=os.path.join(d, "members.json"))

        def request(android_id, *subs):
            h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
            h += b"".join(blob.string(x) for x in ("02:00:00:00:00:00", android_id,
                                                   "11111111-2222-3333-4444-555555555555",
                                                   "1234567890123", "Android", "Phone", "14"))
            h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
            h += blob.u32(0xFFFFFFFF)
            body = b"".join(blob.u32(t, t2, 0, len(pl)) + pl for t, t2, pl in subs)
            return blob.wrap(blob.wrap(h + body, 1), 2)

        def last_payload(reply):
            plain, _ = blob.unwrap(reply)
            i, out = 28, []
            while i < len(plain):
                n = struct.unpack_from("<I", plain, i)[0]
                out.append(plain[i + 4:i + 4 + n])
                i += 4 + n
            return out[-1]

        def groups_and_league(reply):
            pl = last_payload(reply)
            i, got = 12, []
            for _ in range(3):
                n = struct.unpack_from("<I", pl, i)[0]
                got.append(pl[i + 4:i + 4 + n].decode())
                i += 4 + n
            i += 4 * 11
            n = struct.unpack_from("<I", pl, i)[0]
            i += 4 + n + 4 + 4 * 12
            return got, struct.unpack_from("<I", pl, i)[0]

        sched_path = os.path.join(d, "omp.json")
        json.dump(dict(week=1, seconds=604800, reward=2000, cars="G1",
                       races=[{"name": "a", "track": 24}, {"name": "b", "track": 21}, {"name": "c", "track": 216}]),
                  open(sched_path, "w"))
        sched = server.load_schedule(sched_path)
        F = "fffffffffffffff7"
        server.answer_for(request(F, (10459, 1603, blob.u32(0))), times6)
        mf = times6.members[server.player_key(blob.unwrap(request(F))[0], key)]
        server.OMP_LEAGUES[0], server.OMP_STORE[0] = server.OmpLeagues(), server.OmpStore()
        server.OMP_STORE[0].races_finished = lambda m: 0             # League C only
        reply, info = server.answer_for(request(F, (10536, 4103, b"")), times6, schedule=sched)
        g0, lg0 = groups_and_league(reply)
        assert "PRR_F1_2020" not in g0 and "custom room" not in info, (g0, info)
        json.dump({"host": "203.0.113.9", "port": 62001, "rooms": [
            {"entry": "f1", "state": "open", "members": [mf], "changed": T, "link": 9, "key": 9, "size": 12}]},
            open(live, "w"))
        os.utime(live, (T + 3, T + 3))
        reply, info = server.answer_for(request(F, (10536, 4103, b"")), times6, schedule=sched)
        g1, lg1 = groups_and_league(reply)
        assert g1 == ["PRR_F1_2020"] * 3 and lg1 == 4 - PAY, (g1, lg1, info)    # field 32: lib 1 = our A
        assert "custom room f1: group PRR_F1_2020 served, pay league 3" in info, info
        assert server.OMP_LEAGUES[0].served(mf) == 1, "the served league is left as it was"
        # the site Join of a group room: refused for an older build
        json.dump({"host": "203.0.113.9", "port": 62001, "rooms": []}, open(live, "w"))
        os.utime(live, (T + 4, T + 4))
        times = server.Times(os.path.join(d, "t2.json"), None, "PRR", False, server_key=key,
                             members_path=os.path.join(d, "m2.json"), usernames_path=os.path.join(d, "u2.json"))
        friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
        k62, k61 = "a" * 15 + "5", "b" * 15 + "6"
        m62, m61 = times.member_id(k62), times.member_id(k61)
        server.remember_member_build(m62, "PRR b62-alpha")
        server.remember_member_build(m61, "PRR b61-stable")

        def web(what, k, body):
            h = {"Cookie": f"prr_session={friends.new_session(k)}", "X-PRR": "1"}
            return server.web_answer("POST", "/prr/api/" + what, {}, h, body, "9.9.9.9", times, friends, now=T + 4)
        r62 = web("me/rooms/join", k62, b'{"id": "f1"}')
        assert r62[0] == 200, r62
        code, _h, d61, _i = web("me/rooms/join", k61, b'{"id": "f1"}')
        assert code == 409 and "b62" in d61["error"], d61
        assert web("me/rooms/join", k62, b'{"id": "nope"}')[0] == 404, "a skipped entry is no room"
        # --clubs off: no group is usable
        server.CLUBS[0] = None
        cc2 = server.CustomRooms(admin, None, None, CFG, logs.append)
        assert [x["id"] for x in cc2.entries()] == [], cc2.entries()
        assert any("f1: cars PRR_F1_2020 not a shipped group, skipped (car groups need clubs" in x for x in logs)
        server.CLUBS[0] = clubs
        print("CC v7.19 group rooms ok")

        # --- MP v0.58: a "cars" entry without a list is refused; the group named in refusals -------
        json.dump({"f1": [700, 701]}, open(cars, "w"))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            srv = mp.Server("game", start_delay=0, game_host="203.0.113.9", game_port=62001,
                            custom_live=live, custom_cars=mp.CustomCars(cars),
                            custom_rooms=cr.CustomRoomsFile(admin, lambda t: None))
            srv.tick(unix=T + 5)
        assert {"f1", "nope", "ea"} <= set(srv.custom), (srv.custom, out.getvalue())
        assert "car group PRR_F1_2020" in out.getvalue(), out.getvalue()

        def phone(port, member, car):
            addr = ("10.0.0.9", port)
            with contextlib.redirect_stdout(io.StringIO()):
                srv.answer(struct.pack("<BII", 0, 2, port), addr)
            c = srv.conns[addr]
            c.member, c.name, c.car = member, f"P{port}", car
            return addr, c
        RU = bytes([mp.MSG_ROOM_UNAVAILABLE])
        a1, c1 = phone(7001, 5001, None)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            got = srv.join_custom(a1, c1, srv.custom["nope"]["link"], srv.custom["nope"]["key"])
        assert any(d[10:] == RU for d in got) and c1.room is None, got
        assert "its car group PRR_NOT_SHIPPED is not served (not a shipped group)" in out.getvalue(), out.getvalue()
        a2, c2 = phone(7002, 5002, None)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            srv.join_custom(a2, c2, srv.custom["f1"]["link"], srv.custom["f1"]["key"])
        assert c2.room is not None and c2.room.custom == "f1", out.getvalue()
        c2.car = 100                                    # a League C car, not in the group
        assert srv.car_refused(a2, c2) == "car 100 is not in the custom room's car group PRR_F1_2020"
        c2.car = 701                                    # the group's car, whatever the player's league
        assert srv.car_refused(a2, c2) is None
        assert srv.custom_cars_label("f1", 3) == "car group PRR_F1_2020"
        assert srv.custom_cars_label("sat", 2) == "league 2 cars"
        with contextlib.redirect_stdout(io.StringIO()):     # no --custom-rooms-cars: nothing changes
            srv0 = mp.Server("game", start_delay=0, custom_rooms=cr.CustomRoomsFile(admin, lambda t: None))
            srv0.tick(unix=T + 5)
        srv = srv0
        a3, c3 = phone(7003, 5003, None)
        with contextlib.redirect_stdout(io.StringIO()):
            srv0.join_custom(a3, c3, srv0.custom["nope"]["link"], srv0.custom["nope"]["key"])
        assert c3.room is not None, "without the cars file MP can't tell: as before"
finally:
    (server.CLUBS[0], server.OMP_GROUPS[0], server.CUSTOM_ROOMS[0], server.OMP_LEAGUES[0], server.OMP_STORE[0],
     server.RR3_LINK_BUILD[0], builds6) = saved6
    server.MEMBER_BUILDS.clear()
    server.MEMBER_BUILDS.update(builds6)
print("MP v0.58 group rooms ok")
print("all checks passed")
