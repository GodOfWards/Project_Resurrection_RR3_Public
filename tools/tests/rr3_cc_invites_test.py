#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v5.56 OMP invites (issue #427 phase 2) with
made-up requests (no game):
- parse_invite_request reads a 10455 laid out as serializer 0xcf1a28 writes
  it (invitee, 91184, link, text and number replacements); links without a
  numeric IP or six fields are refused;
- OmpInvites keeps an invite only when MP's private-rooms file has the
  room with this host and the two are PRR friends (else a "not kept"
  note); the file is mode 0600 and lists the invitees under "members" (what
  rr3_mp_server.py v0.24 --invites reads); pending() ends after 15 min;
- through answer_for: the host's 10455 is kept (never answered), the
  invitee's 10748 gets one popup item per invite (type 2, flag_a0 1, string
  4 the title), decoded as reader 0x118c94c reads it; a player with no
  invite gets no 10748 answer;
- GET /prr/api/me/invites gives the invitee the rr3:// link (as 0xf790ac
  parses it) and an intent:// link with deepLinkUrl and alert; others get
  an empty list;
- OmpStore: a match whose members are one invite group is settled with
  "private" true, counts for no league unlock, and the public head says
  private; another match is not private.
- v6.49 (#1072 A2): the popup comes again at the next 10748 under a new id
  (invite_news_id, k = 0 the old id, all ids below CODE_NEWS_BASE), not
  once the invitee is in MP's room, not when MP no longer lists the room,
  not after a cancel; (A1) GET /prr/api/me/invites/sent gives the host
  each invitee's state from MP's file (invited, in the room, ready) and
  the room's (open, cancelled, expired, ended); others get none; POST
  /prr/api/me/invites/cancel is host only (409 for others), writes
  "cancelled": true, and the invite leaves the invitee's list.
- v6.52 (#961, option B: the friend follows the host): OmpLeagues
  league_for / serve take an invite room's league when it is unlocked
  (not above the member's unlocks; a forced member keeps theirs);
  OmpInvites.follow gives the newest pending invite whose room MP lists
  with a league (None when MP drops the room, after a cancel or expiry);
  room_cars gives the room league's car ids from `leagues` + `ios_leagues`
  (None without groups, `leagues` or a known key); add() stores them as
  the room's "cars"; through answer_for, the invitee's 10536 serves the
  room's league in field 32 (lib numbering) with "(invite room N)" in the
  log, and their own league again once the room is gone; a locked league
  is not followed.
- v6.64 (#1109): the popup per build: no link and the site's Join via
  Chrome (plus "b62") for an older Android build; the rr3:// link and
  VIEW CONTENT, then CONFIRM for PRR b62 on (rrtv-link@v2), still a new
  id per offer; GET /prr/api/me/rooms gives "join" per the member's
  latest build (chrome before any sync and for b61, game for b62, ios
  for an iPhone label).
- v6.67 (#1109 §8.6): a --news-poll-build phone (news-poll@v1) keeps an
  invite's popup id for --news-poll-hold-s after an offer ("1 kept"; the
  count and time are saved in the invites file), a new id once the hold is
  over; an older build gets a new id at every 10748 as before; me/rooms
  says "close" for a news-poll build.
- v7.03 (threat model 3.3): an invite whose link names another host or
  port than MP's game server (--omp-game-addr, else "host"/"port" of MP's
  --custom-rooms-live) is refused without logging that address; no known
  address refuses every invite; a kept room carries MP's address.

Usage: python3 tools/tests/rr3_cc_invites_test.py
"""
import json
import os
import stat
import struct
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

NOW = 1794100000
LINK = "rr3://MultiplayerInvite/203.0.113.9:62001:123456:3000000000:6001:1"
GA = "203.0.113.9:62001"                     # v7.03: MP's game server (--omp-game-addr)


def req_10455(invitee, link, name="Tom2"):
    """As serializer 0xcf1a28 writes it."""
    return (blob.u32(invitee, 91184) + blob.string(link)
            + blob.u32(1) + blob.string("[szPlayerName]") + blob.string(name)     # text replacements
            + blob.u32(0))                                                        # number replacements


def request(android_id, *subs):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, t2, 0, len(p)) + p for t, t2, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    """The reply's subsync payloads (as rr3_cc_friends_test.py reads them)."""
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def read_news(p):
    i = 0

    def u32():
        nonlocal i
        v = struct.unpack_from("<I", p, i)[0]
        i += 4
        return v

    def string():
        nonlocal i
        n = u32()
        v = p[i:i + n].decode()
        i += n
        return v
    cats = [(string(), u32(), string()) for _ in range(u32())]
    items = []
    for _ in range(u32()):
        it = dict(id=u32(), type=u32(), flag=u32(), start=u32(), end=u32())
        it["strings"] = [string() for _ in range(5)]
        it.update(number=u32(), category=string(), flag_a0=u32(), flag_a1=u32(), link=string(), last=string())
        items.append(it)
    assert i == len(p), (i, len(p))
    return cats, items


# --- the request ---------------------------------------------------------------
inv, f = server.parse_invite_request(req_10455(1001, LINK))
assert inv == 1001 and f == dict(host="203.0.113.9", port=62001, room=123456, key=3000000000, event=6001, n=1,
                                 template=91184), f
assert server.invite_link(f) == LINK
for bad in ("rr3://MultiplayerInvite/servers.example.org:62001:1:1:6001:1", "rr3://MultiplayerInvite/1.2.3.4:1:2:3",
            "rr3://MultiplayerInvite/300.1.1.1:62001:1:1:6001:1", "rr3://STORE/"):
    assert server.parse_invite_request(req_10455(1001, bad))[0] is None, bad
assert server.parse_invite_request(b"\x01\x00")[0] is None

d = tempfile.mkdtemp()
ipath, rpath = os.path.join(d, "invites.json"), os.path.join(d, "private-rooms.json")
json.dump({"123456": {"kind": 3, "size": 2, "league": 1, "owner": 1000, "members": [1000], "created": NOW}},
          open(rpath, "w"))

# --- OmpInvites ---------------------------------------------------------------
oi = server.OmpInvites(ipath, rpath, GA)
assert "not a PRR friend" in oi.add(1000, 1001, f, NOW, friends_ok=False)
assert "belongs to member 1000" in oi.add(999, 1001, f, NOW)
assert "not an open MP private room" in oi.add(1000, 1001, dict(f, room=7), NOW)
assert "no member id" in oi.add(None, 1001, f, NOW)
assert oi.add(1000, 1001, f, NOW) == "invite: room 123456, member 1000 invited 1001"
assert oi.add(1000, 1001, f, NOW + 5).startswith("invite:")          # the same again: kept once
saved = json.load(open(ipath))
assert saved["123456"]["members"] == [1001] and saved["123456"]["key"] == 3000000000, saved
assert stat.S_IMODE(os.stat(ipath).st_mode) == 0o600
assert [r["room"] for r in oi.pending(1001, NOW + 60)] == [123456]
assert oi.pending(1001, NOW + server.INVITE_TTL_S) == [] and oi.pending(2001, NOW) == []
assert oi.is_private([1000, 1001], NOW + 600) and not oi.is_private([1000, 2001], NOW + 600)
assert not oi.is_private([1000], NOW) and not oi.is_private([1000, 1001], NOW + server.INVITE_GROUP_S + 1)
assert list(server.OmpInvites(ipath, rpath).rooms) == ["123456"]       # read back
assert "not an open MP private room" in server.OmpInvites(None, os.path.join(d, "none.json")).add(1000, 1001, f, NOW)

# --- v7.03: the address is MP's game server, never the sender's -----------------------
assert server.parse_game_addr(GA) == ("203.0.113.9", 62001)
for bad in ("servers.example.org:62001", "203.0.113.9", "203.0.113.9:0", "203.0.113.9:70000", "300.1.1.1:1"):
    try:
        server.parse_game_addr(bad)
        raise AssertionError(bad)
    except ValueError:
        pass
ip4 = os.path.join(d, "invites4.json")
for who, other in (("host", dict(f, host="198.51.100.7")), ("port", dict(f, port=62002))):
    note = server.OmpInvites(ip4, rpath, GA).add(1000, 1001, other, NOW)
    assert note == "invite not kept: room 123456: link address is not MP's game server", (who, note)
    assert "198.51.100.7" not in note and not os.path.exists(ip4)         # the sender's address is not logged
assert "MP's game address unknown" in server.OmpInvites(ip4, rpath).add(1000, 1001, f, NOW)
live = os.path.join(d, "custom-live.json")
json.dump({"version": "0.52", "host": "203.0.113.9", "port": 62001, "rooms": []}, open(live, "w"))
oi4 = server.OmpInvites(ip4, rpath, None, live)                            # from MP's live file
assert oi4.mp_addr() == ("203.0.113.9", 62001) and oi4.add(1000, 1001, f, NOW).startswith("invite:")
assert "not MP's game server" in oi4.add(1000, 2001, dict(f, host="198.51.100.7"), NOW)
json.dump({"host": None, "port": 62001, "rooms": []}, open(live, "w"))      # MP without --game-host
assert server.OmpInvites(None, rpath, None, live).mp_addr() is None
assert server.OmpInvites(None, rpath, "203.0.113.9:62001", live).mp_addr() == ("203.0.113.9", 62001)   # flag wins
stored = json.load(open(ip4))["123456"]
assert (stored["host"], stored["port"]) == ("203.0.113.9", 62001) and server.invite_link(stored) == LINK

# --- through answer_for and the site API ----------------------------------------
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"))
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
A, B, C = "aaaaaaaaaaaaaaa1", "bbbbbbbbbbbbbbb2", "ccccccccccccccc3"
for x in (A, B, C):
    server.answer_for(request(x, (10459, 1603, blob.u32(0))), times, friends=friends)
ka, kb, kc = (server.player_key(blob.unwrap(request(x))[0], key) for x in (A, B, C))
ma, mb, mc = times.members[ka], times.members[kb], times.members[kc]
friends.pairs[frozenset((ka, kb))] = NOW
json.dump({"777": {"kind": 3, "size": 3, "league": 1, "owner": ma, "members": [ma], "created": NOW}},
          open(rpath, "w"))
server.OMP_INVITES[0] = server.OmpInvites(os.path.join(d, "invites2.json"), rpath, GA)
try:
    link = LINK.replace("123456", "777")
    reply, info = server.answer_for(request(A, (10455, 4240, req_10455(mb, link)),
                                            (10455, 4240, req_10455(mc, link))), times, friends=friends)
    assert reply is None, info                                       # 10455 is never answered
    assert f"member {ma} invited {mb}" in info and f"member {mc} is not a PRR friend" in info, info
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends)
    assert reply is not None and "invite notice: 1 invite(s)" in info, info
    cats, items = read_news(payloads(reply)[0])
    assert cats == [("PRR", 0, "PRR")] and len(items) == 1, items
    it = items[0]
    assert it["type"] == 2 and it["flag_a0"] == 1 and it["flag_a1"] == 1 and it["id"] == server.INVITE_NEWS_BASE + 777
    assert it["strings"][3].endswith("invited you to race") and it["strings"][3], it
    assert it["end"] - it["start"] == server.INVITE_TTL_S, it
    reply, info = server.answer_for(request(C, (10748, 5646, b"")), times, friends=friends)
    assert reply is None and "invite" not in info, info              # nothing for C: no answer
    # v6.49 A2: B tapped CANCEL and restarts: the popup again, under a new id
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends)
    assert "invite notice: 1 invite(s), 1 again" in info, info
    it2 = read_news(payloads(reply)[0])[1][0]
    assert it2["id"] == server.invite_news_id(777, 1) != it["id"], (it2, it)
    assert it2["strings"][1] == "" and "Join via Chrome" in it2["strings"][4] and "b62" in it2["strings"][4], it2
    # v6.64 (#1109): B on b62 (rrtv-link@v2): the link, VIEW CONTENT then CONFIRM, the next new id
    def me_rooms(key):
        return server.web_answer("GET", "/prr/api/me/rooms", {}, {"Cookie": f"prr_session={friends.new_session(key)}"},
                                 b"", "9.9.9.9", times, friends)[2]
    server.MEMBER_BUILDS.pop(mb, None)
    assert me_rooms(kb)["join"] == "chrome" and me_rooms(kb)["build"] is None    # no build seen yet
    server.NEWS_POLL_BUILD[0] = 0                                    # rrtv-link@v2 without news-poll@v1
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends, build="PRR b62-alpha")
    assert "invite notice: 1 invite(s), 1 again" in info, info
    it3 = read_news(payloads(reply)[0])[1][0]
    assert it3["id"] == server.invite_news_id(777, 2) and it3["strings"][1] == link, it3
    assert "VIEW CONTENT" in it3["strings"][4] and "Chrome" not in it3["strings"][4], it3
    got = me_rooms(kb)
    assert got.pop("league", 1) in (1, 2, 3), got                   # v6.80: the served league (site hint)
    assert got == {"join": "game", "build": "b62", "queued": [], "game_build": 62,
                   "game_build_ios": 0, "close": False}, got
    # v6.67 (#1109 §8.6): with news-poll@v1 a 10748 comes after every browser close; an invite offered
    # less than --news-poll-hold-s ago keeps its id (the game shows it only if it hasn't yet)
    server.NEWS_POLL_BUILD[0] = 62
    assert me_rooms(kb)["close"] is True
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends, build="PRR b62-alpha")
    assert "invite notice: 1 invite(s), 1 kept" in info, info
    assert read_news(payloads(reply)[0])[1][0]["id"] == it3["id"]
    saved = json.load(open(os.path.join(d, "invites2.json")))["777"]
    assert saved["offers"][str(mb)] == 3 and isinstance(saved["offered_at"][str(mb)], int), saved
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends, build="PRR b61-stable")
    assert "invite notice: 1 invite(s), 1 again" in info, info      # b61: every 10748 is a start, as before
    assert read_news(payloads(reply)[0])[1][0]["id"] == server.invite_news_id(777, 3)
    old_hold, server.NEWS_POLL_HOLD_S[0] = server.NEWS_POLL_HOLD_S[0], 0     # the hold is over: a new id again
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends, build="PRR b62-alpha")
    assert "invite notice: 1 invite(s), 1 again" in info and read_news(payloads(reply)[0])[1][0]["id"] == \
        server.invite_news_id(777, 4), info
    server.NEWS_POLL_HOLD_S[0] = old_hold
    # a first offer kept: "1 kept", not "again" (the room's first id)
    oi2 = server.OmpInvites(os.path.join(d, "invites3.json"), rpath, GA)
    oi2.rooms["777"] = dict(server.OMP_INVITES[0].rooms["777"], offers={}, offered_at={})
    old_oi, server.OMP_INVITES[0] = server.OMP_INVITES[0], oi2
    try:
        tnow = server.time.time()
        items, info = server.invite_news_items(mb, lambda m: "A", tnow, "PRR b62-alpha")
        assert info == "invite notice: 1 invite(s)", info
        items2, info = server.invite_news_items(mb, lambda m: "A", tnow + 5, "PRR b62-alpha")
        assert info == "invite notice: 1 invite(s), 1 kept" and items2 == items, info
    finally:
        server.OMP_INVITES[0] = old_oi
    server.answer_for(request(B, (10459, 1603, blob.u32(0))), times, friends=friends, build="PRR b61-stable")
    assert me_rooms(kb)["join"] == "chrome" and me_rooms(kb)["build"] == "b61"
    server.answer_for(request(B, (10459, 1603, blob.u32(0))), times, friends=friends, build="PRR i09-stable")
    assert me_rooms(kb)["join"] == "ios"
    # v6.65: an iPhone build from --rr3-link-ios-build gets the link and joins in game, as b62
    old_ios = server.RR3_LINK_IOS_BUILD[0]
    try:
        server.RR3_LINK_IOS_BUILD[0] = 15
        items, info = server.invite_news_items(mb, lambda m: "A", server.time.time(), "PRR i15-beta", True)
        assert items and link.encode() in items[0] and b"VIEW CONTENT" in items[0], items
        items, info = server.invite_news_items(mb, lambda m: "A", server.time.time(), "PRR i14-stable", True)
        assert items and b"rr3://" not in items[0] and b"Join (15 min)" in items[0], items
        assert server.popup_url("rr3://x", "PRR i15-beta") == "rr3://x" and server.popup_url("rr3://x", "PRR i14-beta") == ""
        server.answer_for(request(B, (10459, 1603, blob.u32(0))), times, friends=friends, build="PRR i15-beta")
        assert me_rooms(kb)["join"] == "game" and me_rooms(kb)["game_build_ios"] == 15, me_rooms(kb)
    finally:
        server.RR3_LINK_IOS_BUILD[0] = old_ios
    for room in (777, 2 ** 31 - 2, 123456789):
        ids = {server.invite_news_id(room, k) for k in range(50)}
        assert len(ids) == 50 and all(server.INVITE_NEWS_BASE <= i < server.CODE_NEWS_BASE for i in ids), room
    # A1: the host's card: B invited, C refused (not a friend)
    def sent(tok):
        return server.web_answer("GET", "/prr/api/me/invites/sent", {}, {"Cookie": f"prr_session={tok}"}, b"",
                                 "9.9.9.9", times, friends)
    ta = friends.new_session(ka)
    st, _h, data, _i = sent(ta)
    assert st == 200 and len(data["invites"]) == 1, data
    s0 = data["invites"][0]
    assert s0["room"] == 777 and s0["state"] == "open", s0
    assert [(p["member"], p["state"]) for p in s0["invitees"]] == [(mb, "invited")], s0
    # B joins MP's room (no car yet), then picks one; no popup while B is in it
    json.dump({"777": {"kind": 3, "size": 3, "league": 1, "owner": ma, "members": [ma, mb], "ready": [ma],
                       "created": NOW, "expires": NOW + 900}}, open(rpath, "w"))
    assert sent(ta)[2]["invites"][0]["invitees"][0]["state"] == "in the room"
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends)
    assert reply is None and "invite" not in info, info
    json.dump({"777": {"kind": 3, "size": 3, "league": 1, "owner": ma, "members": [ma, mb], "ready": [ma, mb],
                       "created": NOW, "expires": NOW + 900}}, open(rpath, "w"))
    assert sent(ta)[2]["invites"][0]["invitees"][0]["state"] == "ready"
    tb2 = friends.new_session(kb)
    assert sent(tb2)[2] == {"invites": []}                           # B sent none
    # cancel: only the host; then it leaves B's list and popups
    cancel = lambda tok, body: server.web_answer("POST", "/prr/api/me/invites/cancel", {},
                                                 {"Cookie": f"prr_session={tok}", "X-PRR": "1"}, body,
                                                 "9.9.9.9", times, friends)
    assert cancel(tb2, b'{"room": 777}')[0] == 409
    assert cancel(ta, b'{"room": "777"}')[0] == 400
    assert cancel(ta, b'{"room": 778}')[0] == 409
    json.dump({"777": {"kind": 3, "size": 3, "league": 1, "owner": ma, "members": [ma], "ready": [ma],
                       "created": NOW, "expires": NOW + 900}}, open(rpath, "w"))     # B left the room again
    assert cancel(ta, b'{"room": 777}')[:3] == (200, {}, {"ok": True})
    assert json.load(open(os.path.join(d, "invites2.json")))["777"]["cancelled"] is True
    assert sent(ta)[2]["invites"][0]["state"] == "cancelled"
    assert sent(ta)[2]["invites"][0]["invitees"][0]["state"] is None
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends)
    assert reply is None and "invite" not in info, info
    st, _h, data, _i = server.web_answer("GET", "/prr/api/me/invites", {}, {"Cookie": f"prr_session={tb2}"}, b"",
                                         "9.9.9.9", times, friends)
    assert data == {"invites": []}, data
    del server.OMP_INVITES[0].rooms["777"]["cancelled"]                 # for the checks below
    # ended: MP no longer lists the room (started or closed)
    json.dump({}, open(rpath, "w"))
    assert sent(ta)[2]["invites"][0]["state"] == "ended"
    reply, info = server.answer_for(request(B, (10748, 5646, b"")), times, friends=friends)
    assert reply is None, info                                        # no popup for a room MP dropped
    # the site API
    tb = friends.new_session(kb)
    tc = friends.new_session(kc)
    st, _h, data, _i = server.web_answer("GET", "/prr/api/me/invites", {}, {"Cookie": f"prr_session={tb}"}, b"",
                                         "9.9.9.9", times, friends)
    assert st == 200 and len(data["invites"]) == 1, data
    j = data["invites"][0]
    assert j["link"] == link and j["from"]["member"] == ma and j["room"] == 777, j
    assert j["intent"].startswith("intent://MultiplayerInvite#Intent;scheme=rr3;package=com.ea.games.r3_row;")
    assert "S.deepLinkUrl=" + urllib.parse.quote(link, safe="") in j["intent"] and j["intent"].endswith(";end"), j
    st, _h, data, _i = server.web_answer("GET", "/prr/api/me/invites", {}, {"Cookie": f"prr_session={tc}"}, b"",
                                         "9.9.9.9", times, friends)
    assert st == 200 and data == {"invites": []}, data

    # --- private matches -----------------------------------------------------
    store = server.OmpStore()
    now = server.OMP_INVITES[0].rooms["777"]["created"] + 300
    store.started(2966, [(ma, 120), (mb, 121)], 555, 26, 3, now)
    store.report(2966, [(ma, 1, 90000, 0), (mb, 1, 91000, 0)], 555, 26, 3, now + 200, sender=ma)
    store.report(2966, [(ma, 1, 90000, 0), (mb, 1, 91000, 0)], 555, 26, 3, now + 201, sender=mb)
    rec = store.records[-1]
    assert rec.get("private") is True, rec
    assert store.races_finished(ma) == 0 and store.races_finished(mb) == 0
    assert server.race_head(rec, {})["private"] is True
    store.started(2966, [(ma, 120), (mc, 122)], 556, 26, 3, now)           # mc was never invited: public
    store.report(2966, [(ma, 1, 90000, 0), (mc, 1, 91000, 0)], 556, 26, 3, now + 200, sender=ma)
    store.report(2966, [(ma, 1, 90000, 0), (mc, 1, 91000, 0)], 556, 26, 3, now + 201, sender=mc)
    rec2 = store.records[-1]
    assert not rec2.get("private") and store.races_finished(ma) == 1, rec2
    assert server.race_head(rec2, {})["private"] is False
finally:
    server.OMP_INVITES[0] = server.OmpInvites()

# --- v6.52 (#961): the friend follows the host's league ----------------------------
lg = server.OmpLeagues()
assert lg.league_for(5, 25) == 3 and lg.league_for(5, 25, follow=1) == 1 and lg.league_for(5, 25, follow=2) == 2
assert lg.league_for(5, 12, follow=3) == 2                              # A locked for them: not followed
assert lg.league_for(5, 12, follow=0) == lg.league_for(5, 12, follow=9) == 2
lg.data["6"] = {"force": 2}
assert lg.league_for(6, 25, follow=3) == 2                              # forced keeps theirs
assert lg.serve(5, 25, NOW, follow=1) == 1 and lg.served(5) == 1 and lg.serve(5, 25, NOW) == 3

groups = {"G_C": [1, 2], "G_B": [3, 4], "G_A": [5, 6], "I_A": [7]}
cfg = dict(week=1, leagues=["G_C", "G_B", "G_A"], races=[{"track": 24}] * 3)
assert server.room_cars(cfg, 3, NOW, groups) == [5, 6] and server.room_cars(cfg, 1, NOW, groups) == [1, 2]
assert server.room_cars(dict(cfg, ios_leagues=["G_C", "G_B", "I_A"]), 3, NOW, groups) == [5, 6, 7]
assert server.room_cars(cfg, 3, NOW, {}) is None and server.room_cars(dict(week=1), 3, NOW, groups) is None
assert server.room_cars(dict(cfg, leagues=["G_C", "G_B", "NOPE"]), 3, NOW, groups) is None
assert server.room_cars(cfg, 0, NOW, groups) is None and server.room_cars(None, 1, NOW, groups) is None

d2 = tempfile.mkdtemp()
rp2, ip2 = os.path.join(d2, "rooms.json"), os.path.join(d2, "invites.json")
json.dump({"900": {"kind": 3, "size": 2, "league": 2, "owner": 1000, "members": [1000], "created": NOW}},
          open(rp2, "w"))
oi2 = server.OmpInvites(ip2, rp2, GA)
assert oi2.add(1000, 1001, dict(f, room=900), NOW, cars_for=lambda L: [3, 4] if L == 2 else None).startswith("invite:")
assert json.load(open(ip2))["900"]["cars"] == [3, 4]
assert oi2.follow(1001, NOW + 10) == (2, 900) and oi2.follow(2001, NOW) is None
assert oi2.follow(1001, NOW + server.INVITE_TTL_S) is None                 # expired
json.dump({}, open(rp2, "w"))
assert oi2.follow(1001, NOW + 10) is None                                  # MP closed the room
json.dump({"900": {"kind": 3, "size": 2, "league": 2, "owner": 1000, "members": [1000], "created": NOW}},
          open(rp2, "w"))
oi2.rooms["900"]["cancelled"] = True
assert oi2.follow(1001, NOW + 10) is None                                  # cancelled
del oi2.rooms["900"]["cancelled"]

# through answer_for: the invitee's 10536 serves the room's league
sched = dict(week=1, seconds=604800, reward=2000, cars="LEAGUE_A_GTE_2016",
             races=[{"name": "a", "track": 24}, {"name": "b", "track": 21}, {"name": "c", "track": 216}])
spath = os.path.join(d2, "omp.json")
json.dump(sched, open(spath, "w"))
sched = server.load_schedule(spath)
times2 = server.Times(os.path.join(d2, "times.json"), None, "PRR", False, server_key=key,
                      members_path=os.path.join(d2, "members.json"))
F = "fffffffffffffff6"
server.answer_for(request(F, (10459, 1603, blob.u32(0))), times2)
mf = times2.members[server.player_key(blob.unwrap(request(F))[0], key)]
old = server.OMP_LEAGUES[0], server.OMP_STORE[0], server.OMP_INVITES[0]
try:
    server.OMP_LEAGUES[0], server.OMP_STORE[0] = server.OmpLeagues(), server.OmpStore()
    server.OMP_STORE[0].races_finished = lambda m: 25                      # every league open
    oi3 = server.OMP_INVITES[0] = server.OmpInvites(os.path.join(d2, "inv3.json"), rp2, GA)
    oi3.rooms["900"] = dict(owner=1000, members=[mf], host="1.2.3.4", port=1, room=900, key=1, event=6001,
                            n=1, created=NOW, expires=int(server.time.time()) + 600, league=2)

    def field32(reply):
        p = payloads(reply)[-1]
        i = 12
        for _ in range(3):
            n = struct.unpack_from("<I", p, i)[0]
            i += 4 + n
        i += 4 * 11
        n = struct.unpack_from("<I", p, i)[0]
        i += 4 + n + 4 + 4 * 12
        return struct.unpack_from("<I", p, i)[0]

    reply, info = server.answer_for(request(F, (10536, 4103, b"")), times2, schedule=sched)
    assert field32(reply) == 2 and "invite room 900" in info and "league 2" in info, info   # ours 2 = lib 2
    assert server.OMP_LEAGUES[0].served(mf) == 2
    json.dump({}, open(rp2, "w"))                                          # MP closed the room
    reply, info = server.answer_for(request(F, (10536, 4103, b"")), times2, schedule=sched)
    assert field32(reply) == 1 and "invite room" not in info, info         # back to A (ours 3 = lib 1)
    json.dump({"900": {"kind": 3, "size": 2, "league": 2, "owner": 1000, "members": [1000], "created": NOW}},
              open(rp2, "w"))
    server.OMP_STORE[0].races_finished = lambda m: 3                       # only C open: B not followed
    reply, info = server.answer_for(request(F, (10536, 4103, b"")), times2, schedule=sched)
    assert field32(reply) == 3 and "invite room" not in info, info
finally:
    server.OMP_LEAGUES[0], server.OMP_STORE[0], server.OMP_INVITES[0] = old

print("all checks passed")
