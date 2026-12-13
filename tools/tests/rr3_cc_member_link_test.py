#!/usr/bin/env python3
"""Checks linked members in tools/rr3_cc_server.py v6.56 (#1098, #979)
with made-up data (no game; HTTP only on 127.0.0.1). Phones A (1001), B
(900025), C (1000), D (900030), E (1031):
- MemberLinks: refusals (same, already-linked, linked-elsewhere,
  group-full at 3), add, remove (a group of one is dropped), the file is
  read back, bad groups are skipped;
- unlinked, data_key / data_member return their input;
- POST /prr/api/member/link: wrong key 401, bad body 400; a dry run
  changes nothing; refused (409, nothing written) for an unknown id, a
  member in an OMP room unless "force", already-linked, linked-elsewhere,
  group-full; apply: B's times, username, claim, mail, friends and ghosts
  join A's record (A = the lowest id), both keys, ids and secrets stay,
  the links file holds the group, a backup folder and a log row ("link");
  when the joining id is lower than the group's primary, the record moves
  to it;
- a sync from B: the reply's member id stays 900025; mail, Ghost Challenge
  rows, friends' results, social friends and ghosts get A's key / id; the
  10516 row for an asked 900025 comes back as 900025;
- D15: B repeating the name it sent before changes nothing; a new name
  from B renames the group (claim under 1001); A repeating its old name
  then doesn't flip it back;
- D5 / D17: a blocklist or lb-banned line on 900025 bans 1001 too (and
  rr3_build_policy.Blocklist.group); a shadowed B hides A's rows;
  v6.59: --lb-testers stays per phone (a secondary tester hides nothing,
  the primary as tester hides the group's record);
- the site, logged in as B: me = 900025 with the group's name, me/times are
  A's, search shows the group once, a friend request to 900025 goes to A;
- v7.13 (#1413 F8): MemberLinks' index member -> group matches the
  groups after load, add, remove and a reload; group() and primary() never
  walk the groups (a counted list of 5,000 synthetic groups, 20,000 board
  rows' lookups in well under a second); member_banned() asks the
  blocklist once per member with the group hook, with the same answers
  as asking for each group member;
- v7.06 (#1413 F5): link, unlink and move on a scoped state (only the
  members involved) leave the data exactly as the full copy did; the
  scoped state holds no bystander's times, mail, friends or ghosts;
- POST /prr/api/member/unlink: not linked 409; a secondary leaves with
  nothing moved; the primary leaving moves the record to the next id and
  starts empty; a group of one is dissolved;
- D10: a move onto a linked secondary keeps it in the group and FROM's
  data joins the group's record; a linked FROM is refused (from-linked).
- v6.57 (C2) cloud saves (D4, D2, D16): the 47 offers the group's newest
  version; from another phone with SAVE_META_OTHER (newer than the asker's
  own newest), the phone's own with an empty meta; GET sends the
  uploader's file and pins it in the uploader's folder; one opted-in phone
  opts the group in and an opt-out covers the group; preset picks count on
  the primary; a link where both sides have a career needs "keep" (409
  keep-career), the kept one becomes the newest, the other is copied to
  link-kept-<UTC>/;
- v6.57 (C2) OMP: races_finished, member_records, own_row, ratings (read
  and stored under the primary) and the top counts cover the group.
- v6.58 (part D) the site, through the handler: me/links (no ids), a link
  code (X-PRR needed, one use, 5 a day), this phone's own code refused, a
  wrong code counted (10 an hour, then 429 even for the right one), the
  dry run (name, times, friends, careers) changes nothing, join links and
  uses the code up, the phones' models from the User-Agent, me/unlink;
  ua_model.
- v7.38 (#1661): CC v7.37, loaded from git (commit of PR #1658, md5
  checked), and this CC run the same site link steps on identical copies
  of a 400-member state: me/link/check and me/link/join with keep this /
  other / none, the refusals (group full, unknown, linked elsewhere,
  already linked, in an OMP lobby or race), a hand edit of the leagues
  file, me/unlink, admin moves and an admin link; after each step the
  answers, every file on disk (bytes) and CC's tables are equal. Also: the
  leagues file is parsed by state() only when it changed; a scoped state
  holds only its members' leagues and claims. Then old vs new timings on
  30,000 members (information only; --no-timing skips them).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_member_link_test.py
"""
import base64
import http.client
import http.server
import json
import os
import struct
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
from rr3_build_policy import Blocklist  # noqa: E402
server.WRITE_AT_ONCE[0] = True

ADMIN = b"k" * 32
SKEY = b"s" * 32
AID = {"A": "aaaaaaaaaaaaaaaa", "B": "bbbbbbbbbbbbbbbb", "C": "cccccccccccccccc",
       "D": "dddddddddddddddd", "E": "eeeeeeeeeeeeeeee"}
ID = {"A": 1001, "B": 900025, "C": 1000, "D": 900030, "E": 1031}


def request(phone, *subs, name=None):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    strs = ["02:00:00:00:00:00", AID[phone], "11111111-2222-3333-4444-555555555555", "1234567890123"]
    if name is not None:
        strs.append("rrname:" + name)
    h += b"".join(blob.string(s) for s in strs + ["Android", "Phone", "14"])
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def key_of(phone):
    plain, _ = blob.unwrap(request(phone))
    return server.player_key(plain, SKEY)


K = {p: key_of(p) for p in AID}


def entry(t):
    return {"car": 1, "pr": 100, "time_ms": t, "name": "n", "date": "2026-11-01"}


def setup(d):
    def w(p, x):
        os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True)
        json.dump(x, open(os.path.join(d, p), "w"))
    w("rr3-members.json", {"next": 1032, "members": {K[p]: ID[p] for p in AID}})
    w("rr3-leaderboard.json", {"1": {K["A"]: entry(100), K["B"]: entry(90)}, "2": {K["A"]: entry(50)},
                               "3": {K["B"]: entry(70)}, "4": {K["C"]: entry(5)}, "5": {K["E"]: entry(40)}})
    w("rr3-usernames.json", {K["A"]: "Tom2", K["B"]: "other", K["C"]: "Xena", K["E"]: "Newbie"})
    w("rr3-username-claims.json", {"claims": {
        "tom2": {"member": 1001, "name": "Tom2", "since": "2026-11-01"},
        "other": {"member": 900025, "name": "other", "since": "2026-11-09"},
        "xena": {"member": 1000, "name": "Xena", "since": "2026-11-01"},
        "newbie": {"member": 1031, "name": "Newbie", "since": "2026-11-20"}}, "taken": {}})
    w("rr3-mail.json", {K["B"]: [{"time": 5, "event": 1, "sender": K["C"], "time_ms": 1, "car": 1}]})
    w("rr3-friends.json", {"friends": [[K["B"], K["C"], 2]], "requests": []})
    w("rr3-secrets.json", {K["A"]: "a" * 64, K["B"]: "b" * 64, K["C"]: "c" * 64})
    w("rr3-shadowed.json", [])
    w("rr3-omp-leagues.json", {})
    w("rr3-omp-matches.json", {})
    w("rr3-omp-invites.json", {})
    w("mp-status.json", {"updated": time.time(), "room_list": []})
    os.makedirs(os.path.join(d, "saves"), exist_ok=True)


def build(d, server=server):
    """The CC objects on folder d; server = the module (v7.38: also v7.37's)."""
    p = lambda x: os.path.join(d, x)
    times = server.Times(p("rr3-leaderboard.json"), None, "PRR", 0, False, None, SKEY,
                         p("rr3-usernames.json"), p("rr3-members.json"), server.Mail(p("rr3-mail.json")),
                         None, 0, p("rr3-shadowed.json"), True, None, p("rr3-username-claims.json"))
    times.links = server.MemberLinks(p("rr3-member-links.json"))
    server.LINKS[0] = times                 # v6.57 (C2): OMP and cloud saves per group
    ghosts = server.Ghosts(p("ghosts"), "http://x")
    ghosts.ghosts = {"900025_1": {"lap_ms": 5, "car": 2}, "1001_1": {"lap_ms": 9, "car": 2}, "900025_3": {"lap_ms": 7, "car": 2}}
    for f in ghosts.ghosts:
        open(p(f"ghosts/{f}.bin"), "w").write(f)
    ghosts.save()
    friends = server.Friends(p("rr3-secrets.json"), p("rr3-friends.json"))
    saves = server.CloudSaves(p("saves"), "http://x")
    store = server.OmpStore(p("rr3-omp-matches.json"), p("rr3-omp-results.jsonl"), SKEY, log=lambda *_: None)
    leagues = server.OmpLeagues(p("rr3-omp-leagues.json"))
    invites = server.OmpInvites(p("rr3-omp-invites.json"))
    mp = server.MpStatus(p("mp-status.json"), clock=iter(range(0, 10 ** 6, 2)).__next__)
    mm = server.MemberMove(times, ghosts, friends, saves, store, leagues, invites, mp,
                           p("member-moves"), p("rr3-member-moves.jsonl"))
    return dict(times=times, ghosts=ghosts, friends=friends, saves=saves, store=store, mm=mm, mp=mp)


def serve(o):
    h = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(
        None, 503, o["times"], o["ghosts"], friends=o["friends"], admin_key=ADMIN, saves=o["saves"],
        results=o["store"], member_move=o["mm"]))
    threading.Thread(target=h.serve_forever, daemon=True).start()
    return h


def post(h, path, body, admin=ADMIN):
    c = http.client.HTTPConnection("127.0.0.1", h.server_address[1])
    hd = {"Content-Type": "application/json"}
    if admin is not None:
        hd["X-PRR-Admin"] = base64.b64encode(admin).decode()
    c.request("POST", path, body if isinstance(body, bytes) else json.dumps(body).encode(), hd)
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


def links_unit(d):
    L = server.MemberLinks(os.path.join(d, "links-unit.json"))
    assert L.group(1001) == [1001] and L.primary(1001) == 1001
    assert L.refusal(1001, 1001) == "same" and L.refusal(900025, 1001) is None
    assert L.add(900025, 1001, "2026-11-25") == [1001, 900025]
    assert L.refusal(900025, 1001) == "already-linked" and L.refusal(1001, 900025) == "already-linked"
    assert L.refusal(900025, 1000) == "linked-elsewhere"
    L.add(900030, 900025)
    assert L.group(900030) == [1001, 900025, 900030] and L.primary(900030) == 1001
    assert L.refusal(1031, 1001) == "group-full"
    L.sent["900025"] = "x"
    L.save()
    L2 = server.MemberLinks(L.path)
    assert L2.groups == [[1001, 900025, 900030]] and L2.linked["900030"] and L2.sent == {"900025": "x"}
    assert L.remove(1001) == [900025, 900030] and L.group(900025) == [900025, 900030]
    assert L.remove(900025) == [] and L.groups == [] and "900030" not in L.linked
    json.dump({"groups": [[1001], [900002, 900003], [900003, 900004], ["x", 900005, 900006]]}, open(L.path, "w"))
    assert server.MemberLinks(L.path).groups == [[900002, 900003], [900005, 900006]]


class CountingList(list):
    """A list that counts how often it is walked (v7.13, #1413 F8)."""
    walks = 0

    def __iter__(self):
        CountingList.walks += 1
        return super().__iter__()

    def __contains__(self, x):
        CountingList.walks += 1
        return super().__contains__(x)


def index_ok(L):
    """v7.13: the index is exactly the groups."""
    assert L._of == {m: g for g in L.groups for m in g}, (L._of, L.groups)
    for g in L.groups:
        for m in g:
            assert L.group(m) == g and L.group(m) is not g and L.primary(m) == g[0]


def index_unit(d):
    """v7.13 (#1413 F8): the member -> group index."""
    L = server.MemberLinks(os.path.join(d, "links-index.json"))
    index_ok(L)
    L.add(900025, 1001, "2026-12-04")
    index_ok(L)
    L.add(900030, 900025)
    L.add(900041, 1040)
    index_ok(L)
    assert L.group(900030) == [1001, 900025, 900030] and L.group(1040) == [1040, 900041]
    L.group(1001).append(5)                     # a copy: the index is untouched
    index_ok(L)
    assert L.remove(1001) == [900025, 900030] and L.primary(900030) == 900025
    assert L.group(1001) == [1001] and L.primary(1001) == 1001
    index_ok(L)
    assert L.remove(900041) == [] and L.group(1040) == [1040] and L.primary(900041) == 900041
    index_ok(L)
    index_ok(server.MemberLinks(L.path))        # a reload
    assert L.of == {900025: [900025, 900030], 900030: [900025, 900030]}
    L.of.clear()                                # of is a copy
    index_ok(L)

    # 5,000 groups: loading is linear (v7.12 rebuilt a map per group read),
    # lookups never walk the groups
    n = 5000
    json.dump({"groups": [[1000 + 2 * i, 1001 + 2 * i] for i in range(n)]}, open(L.path, "w"))
    t0 = time.monotonic()
    big = server.MemberLinks(L.path)
    load_s = time.monotonic() - t0
    assert len(big.groups) == n and load_s < 2, load_s
    index_ok(big)
    big.groups = CountingList(big.groups)
    CountingList.walks = 0
    t0 = time.monotonic()
    for row in range(20000):                    # ~4 lookups per board row
        m = 1000 + (row * 7) % (2 * n + 50)
        big.group(m), big.primary(m), big.group(m), big.group(m)
    look_s = time.monotonic() - t0
    assert CountingList.walks == 0, CountingList.walks
    assert look_s < 1, look_s
    assert big.group(1000 + 2 * n + 10) == [1000 + 2 * n + 10]
    assert big.group(1001 + 2 * 4321) == [1000 + 2 * 4321, 1001 + 2 * 4321]


def c2_saves(d):
    """v6.57: cloud saves of a link group."""
    q = os.path.join(d, "c2")
    setup(q)
    o = build(q)
    t, sv = o["times"], o["saves"]
    real_check = server.save_check
    server.save_check = lambda body, name: None           # made-up bytes pass the checks
    try:
        def put(m, stamp, body):
            folder = sv.member_dir(m)
            os.makedirs(folder, exist_ok=True)
            import hashlib
            name = f"{stamp}000000Z-{hashlib.md5(body).hexdigest()}.bin"
            open(os.path.join(folder, name), "wb").write(body)
            return name
        a1 = put(1001, "20261120T100000", b"career A")
        b1 = put(900025, "20261121T100000", b"career B")
        h = serve(o)
        # both have a career: "keep" is needed; a bad keep is refused
        code, a = post(h, server.MEMBER_LINK_PATH, {"from": 900025, "to": 1001})
        assert code == 200 and set(a["careers"]) == {"from", "to"} and a["careers"]["to"]["member"] == 1001, a
        code, a = post(h, server.MEMBER_LINK_PATH, {"from": 900025, "to": 1001, "apply": True})
        assert code == 409 and a["reason"] == "keep-career" and t.links.groups == [], a
        assert post(h, server.MEMBER_LINK_PATH, {"from": 900025, "to": 1001, "keep": "x"})[1]["reason"] == "keep-career"
        code, a = post(h, server.MEMBER_LINK_PATH, {"from": 900025, "to": 1001, "apply": True, "keep": "to"})
        assert code == 200 and t.links.groups == [[1001, 900025]], a
        kept = [x for x in os.listdir(sv.member_dir(900025)) if x.startswith("link-kept-")]
        assert len(kept) == 1 and os.listdir(os.path.join(sv.member_dir(900025), kept[0])) == [b1]
        newest = sv.stored(sv.member_dir(1001))[-1]
        assert newest != a1 and newest.endswith(a1[-36:]), "A's career is the group's newest again"
        # 47: the group's newest is A's own -> empty meta for A, offered (high EventComp) to B
        sv.restore_all = True
        r, info = sv.list_reply(1001, "h")
        assert r is not None and server.SAVE_META_OTHER.encode() not in r and "from" not in info, info
        r, info = sv.list_reply(900025, "h")
        assert server.SAVE_META_OTHER.encode() in r and "(from 1001: offered)" in info, info
        key = [k for k, v in sv.restores.items() if v["member"] == 900025][-1]
        assert sv.restores[key]["src"] == 1001
        code, body, _i, pin = sv.get(key)
        assert code == 200 and body == b"career A" and pin == (1001, newest)
        sv.pin(*pin)
        assert sv.pinned(1001) == newest and sv.pinned(900025) is None
        # B uploads the restored career as its own newer version: no prompt for anyone
        put(900025, "20991231T000000", b"career A")
        r, info = sv.list_reply(900025, "h")
        assert server.SAVE_META_OTHER.encode() not in r, info
        r, info = sv.list_reply(1001, "h")
        assert server.SAVE_META_OTHER.encode() in r and "(from 900025: offered)" in info, info
        # opt-in per group; picks on the primary
        sv.restore_all = False
        sv.site = {"900025": {"optin": True}}
        assert sv.may_restore(1001) and sv.may_restore(900025) and not sv.may_restore(1000)
        sv.site_optout(1001)
        assert not sv.may_restore(900025)
        sv.site = {"1001": {"picks": [time.time()] * server.SAVE_PRESET_PICKS}}
        assert sv.site_info(900025, time.time())["picks_left"] == 0
        h.shutdown()
    finally:
        server.save_check = real_check


def c2_omp(d):
    """v6.57: OMP of a link group."""
    q = os.path.join(d, "c3")
    setup(q)
    o = build(q)
    t, store = o["times"], o["store"]
    t.links.add(900025, 1001)
    recs = [{"id": 1, "players": [{"member": 1001, "status": "finished", "position": 1, "time_ms": 90000},
                                  {"member": 1000, "status": "finished", "position": 2, "time_ms": 91000}]},
            {"id": 2, "players": [{"member": 900025, "status": "finished", "position": 1, "time_ms": 90000},
                                  {"member": 1000, "status": "finished", "position": 2, "time_ms": 91000}]}]
    for r in recs:
        r.update(laps=1, track=None, started=1, settled=2)
        store.index(r)
    real_ok = server.omp_time_ok
    server.omp_time_ok = lambda *a: True
    try:
        assert store.races_finished(900025) == store.races_finished(1001) == 2 and store.races_finished(1000) == 2
        assert store.member_records(900025) == [0, 1] and store.by_member[900025] == [1]
        assert server.own_row(recs[1], 1001)["member"] == 900025
        top = store.top()
        assert dict(top["wins"]) == {1001: 2} and dict(top["races"]) == {1001: 2, 1000: 2}, top
        t.links.remove(900025)
        assert dict(store.top()["wins"]) == {1001: 1, 900025: 1}, "the top lists follow an unlink"
        t.links.add(900025, 1001)
    finally:
        server.omp_time_ok = real_ok
    ratings = server.OmpRatings(mode="on")
    ratings.tables["on"][1001] = {"rating": 1200, "races": 3, "finished": 3, "updated": 1}
    assert ratings.rating(900025, "on") == 1200 and ratings.rating(1000, "on") == server.RATING_START
    rec = {"id": 3, "settled": 5, "players": [{"member": 900025, "status": "finished", "position": 1},
                                              {"member": 1000, "status": "finished", "position": 2}]}
    ratings.rate(rec, ratings.snapshot([900025, 1000], 5), 5)
    assert 900025 not in ratings.tables["on"] and ratings.tables["on"][1001]["races"] == 4, ratings.tables["on"]


UA = "Mozilla/5.0 (Linux; Android 14; {} Build/UP1A.231005.007; wv) AppleWebKit/537.36 Chrome/120.0 Mobile"


def d_site(d):
    """v6.58: the site's linking."""
    assert server.ua_model(UA.format("SM-A325F")) == "SM-A325F"
    assert server.ua_model("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit") is None
    assert server.ua_model("Mozilla/5.0 (Linux; U; Android 4.4; en-us; Nexus 5 Build/KRT16M)") == "Nexus 5"
    assert server.ua_model("RealRacing3/14.0.1") is None
    q = os.path.join(d, "site")
    setup(q)
    o = build(q)
    t, h = o["times"], serve(o)
    server.LINK_CODES[0] = server.LinkCodes()
    tok = {x: o["friends"].new_session(K[x], time.time()) for x in ("A", "B", "C")}
    model = {"A": "Pixel 7", "B": "SM-A325F", "C": "moto g"}

    def web(who, method, what, body=None, xprr=True):
        c = http.client.HTTPConnection("127.0.0.1", h.server_address[1])
        hd = {"Cookie": f"{server.COOKIE}={tok[who]}", "User-Agent": UA.format(model[who])}
        if xprr:
            hd["X-PRR"] = "1"
        c.request(method, server.WEB_PREFIX + "api/" + what, json.dumps(body or {}).encode() if method == "POST"
                  else None, hd)
        r = c.getresponse()
        raw = r.read()
        assert b"1001" not in raw and b"900025" not in raw, raw       # no member ids
        return r.status, json.loads(raw or b"{}")

    code, a = web("A", "GET", "me/links")
    assert code == 200 and a == {"phones": [], "max": 3, "code_expires": None}, a
    assert web("A", "POST", "me/link/code", xprr=False)[0] == 403
    code, a = web("A", "POST", "me/link/code")
    assert code == 200 and len(a["code"]) == 9 and a["code"][4] == "-", a
    the_code = a["code"]
    assert web("A", "GET", "me/links")[1]["code_expires"] == a["expires"]
    code, a = web("A", "POST", "me/link/check", {"code": the_code})
    assert code == 409 and "own code" in a["error"], a
    code, a = web("B", "POST", "me/link/check", {"code": "ABCD-EFGH"})
    assert code == 409 and "wrong" in a["error"], a
    code, a = web("B", "POST", "me/link/check", {"code": the_code.lower().replace("-", " ")})
    assert code == 200 and a["name"] == "Tom2" and a["times"] == 3 and a["phones"] == 2, a
    assert a["careers"] == {"this": None, "other": None}
    assert t.links.groups == []                                     # a dry run
    assert web("B", "POST", "me/link/join", {"code": the_code, "keep": "x"})[0] == 400
    code, a = web("B", "POST", "me/link/join", {"code": the_code})
    assert code == 200 and a == {"ok": True, "phones": 2}, a
    assert t.links.groups == [[1001, 900025]] and t.data_key(K["B"]) == K["A"]
    assert web("C", "POST", "me/link/join", {"code": the_code})[1]["error"] == "wrong or expired code"
    code, a = web("B", "GET", "me/links")
    assert [(p["model"], p["this"]) for p in a["phones"]] == [("Pixel 7", False), ("SM-A325F", True)], a
    assert all(p["linked"] and p["seen"] for p in a["phones"])
    # C can't join a group through a code of a phone already linked elsewhere ... B is linked: refused
    code, a = web("A", "POST", "me/link/code")
    code, a = web("B", "POST", "me/link/check", {"code": a["code"]})
    assert code == 409 and "already linked" in a["error"], a
    # unlink this phone
    assert web("C", "POST", "me/unlink")[1]["error"] == "this phone is not linked"
    code, a = web("B", "POST", "me/unlink")
    assert code == 200 and t.links.groups == [], a
    # limits: 5 codes a day; 10 wrong codes an hour
    for _ in range(3):
        assert web("A", "POST", "me/link/code")[0] == 200
    code, a = web("A", "POST", "me/link/code")
    assert code == 429 and "too many" in a["error"], a
    good = server.LINK_CODES[0]
    good.made.clear()
    real = web("A", "POST", "me/link/code")[1]["code"]
    for _ in range(server.LINK_TRIES - 1):
        assert web("C", "POST", "me/link/check", {"code": "ZZZZ-ZZZZ"})[0] == 409
    code, a = web("C", "POST", "me/link/check", {"code": real})
    assert code == 429 and "too many tries" in a["error"], a
    h.shutdown()


def scope_unit():
    """v7.06 (#1413 F5): a link, an unlink and a move on a scoped state
    (only the members involved) leave CC's times, mail, friends, ghosts,
    usernames, claims and members exactly as the full copy did; the scoped
    state holds none of a bystander's entries."""
    import copy
    mm_mod = server.rr3_member_move

    def extra(d):
        def w(name, x):
            json.dump(x, open(os.path.join(d, name), "w"))
        lb = json.load(open(os.path.join(d, "rr3-leaderboard.json")))
        lb["1"][K["E"]] = entry(95)
        lb["6"] = {K["D"]: entry(30), K["E"]: entry(31)}            # bystanders only
        w("rr3-leaderboard.json", lb)
        w("rr3-mail.json", {K["B"]: [{"time": 5, "event": 1, "sender": K["C"], "time_ms": 1, "car": 1}],
                            K["E"]: [{"time": 6, "event": 2, "sender": K["B"], "time_ms": 1, "car": 1},
                                     {"time": 7, "event": 3, "sender": K["D"], "time_ms": 1, "car": 1}],
                            K["D"]: [{"time": 8, "event": 4, "sender": K["E"], "time_ms": 1, "car": 1}]})
        w("rr3-friends.json", {"friends": [[K["B"], K["C"], 2], [K["A"], K["C"], 1], [K["D"], K["E"], 3],
                                           [K["A"], K["B"], 4]],
                               "requests": [[K["B"], K["E"], 5], [K["D"], K["C"], 6]]})

    def fixture():
        d = tempfile.mkdtemp()
        setup(d)
        extra(d)
        o = build(d)
        g = o["ghosts"]
        g.ghosts.update({"10010_1": {"lap_ms": 1, "car": 2}, "1031_1": {"lap_ms": 3, "car": 2}})
        g.slots.update({"s1": {"player": K["B"], "member": 900025, "time": 1, "put": False},
                        "s2": {"player": K["E"], "member": 1031, "time": 1, "put": False}})
        return o

    def snap(o):
        t, f, g = o["times"], o["friends"], o["ghosts"]
        return json.loads(json.dumps({
            "times": t.data, "mail": t.mail.data, "usernames": t.usernames, "claims": t.claims,
            "members": t.members, "pairs": sorted([sorted(p), ts] for p, ts in f.pairs.items()),
            "requests": sorted([a, b, ts] for (a, b), ts in f.requests.items()),
            "ghosts": g.ghosts, "slots": g.slots}, sort_keys=True))

    def full(o, src, dst, link):
        """The pre-v7.06 path: a full copy, merged, put back whole."""
        m = o["mm"]
        st = m.state()
        before = copy.deepcopy(st)
        mm_mod.merge(st, src, dst, None, None, link=link)
        changed = [k for k in st if k != "saves" and st[k] != before[k]]
        m.put_back(st, changed)

    # scoped state: only the members' share
    o = fixture()
    st = o["mm"].state([1001, 900025])
    assert "6" not in st["times"] and set(st["times"]["1"]) == {K["A"], K["B"]}, st["times"]
    assert set(st["mail"]) == {K["B"], K["E"]}, st["mail"]               # E's box: a message B sent
    assert [K["D"], K["E"], 3] not in st["friends"]["friends"] and len(st["friends"]["requests"]) == 1
    assert set(st["ghosts"]["ghosts"]) == {"900025_1", "1001_1", "900025_3"}      # not 10010_1
    assert set(st["ghosts"]["slots"]) == {"s1"}

    # link (B into A), then unlink of the primary: same as the full copy
    a, b = fixture(), fixture()
    assert a["mm"].link(900025, 1001, apply=True, force=True)[0] == 200
    full(b, 900025, 1001, True)
    assert snap(a) == snap(b), "link: scoped and full differ"
    assert a["times"].links.group(1001) == [1001, 900025]
    assert a["mm"].unlink(1001, apply=True, force=True)[0] == 200
    full(b, 1001, 900025, True)
    assert snap(a) == snap(b), "unlink: scoped and full differ"

    # move (B onto E, both unlinked): same as the full copy
    a, b = fixture(), fixture()
    assert a["mm"].run(900025, 1031, apply=True, force=True)[0] == 200
    full(b, 900025, 1031, False)
    assert snap(a) == snap(b), "move: scoped and full differ"


# ---- v7.38 (#1661): the site's link check / join against v7.37 -------------

V737_COMMIT = "41a84b7938cd7b7254bcaad2072091696ce5b15f"     # PR #1658's merge: CC v7.37
V737_MD5 = "1b1e0e52839973f78aadc500f3c1719d"


def load_v737():
    """CC v7.37 from git, as module rr3_cc_server_v737 (rr3_cc_blob and
    rr3_member_move are shared with the new one)."""
    import hashlib
    import importlib.util
    import subprocess
    src = subprocess.run(["git", "-C", HERE, "show", f"{V737_COMMIT}:tools/rr3_cc_server.py"],
                         capture_output=True, check=True).stdout
    assert hashlib.md5(src).hexdigest() == V737_MD5, "not v7.37"
    path = os.path.join(tempfile.mkdtemp(), "rr3_cc_server_v737.py")
    open(path, "wb").write(src)
    spec = importlib.util.spec_from_file_location("rr3_cc_server_v737", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    assert mod.VERSION == "7.37"
    return mod


def big_data(n, seed=1661, events=40, per_event=None):
    """Made-up CC data shaped like the box's: n members (ids from 1000),
    times, usernames, claims (and some taken names), mail, friends,
    secrets, OMP leagues (some forced), ghosts. -> (files {name: object},
    ghosts {name: entry}, keys {member: key})."""
    import random
    r = random.Random(seed)
    ids = list(range(1000, 1000 + n))
    key = {m: server.private_player_key(SKEY, "a", f"{m:016x}") for m in ids}
    per_event = per_event or max(10, n // 3)
    lb = {}
    for ev in range(1, events + 1):
        lb[str(ev)] = {key[m]: entry(r.randint(30000, 90000)) for m in r.sample(ids, min(n, per_event))}
    names = {key[m]: f"Racer{m}" for m in ids if r.random() < 0.9}
    claims = {nm.lower(): {"member": m, "name": nm, "since": "2026-11-01"}
              for m in ids for nm in [names.get(key[m])] if nm and r.random() < 0.8}
    taken = {str(m): f"Racer{m}" for m in ids if r.random() < 0.05}
    mail = {}
    for m in r.sample(ids, n // 4):
        mail[key[m]] = [{"time": r.randint(1, 10 ** 6), "event": r.randint(1, events),
                         "sender": key[r.choice(ids)], "time_ms": r.randint(1, 9), "car": 1}
                        for _ in range(r.randint(1, 4))]
    pairs = {tuple(sorted((key[a], key[b]))) for a, b in (r.sample(ids, 2) for _ in range(n))}
    friends = {"friends": [[a, b, i] for i, (a, b) in enumerate(sorted(pairs))],
               "requests": [[key[a], key[b], i] for i, (a, b) in enumerate(r.sample(ids, 2) for _ in range(n // 10))]}
    secrets = {key[m]: f"{m:064x}" for m in ids}
    leagues = {}
    for m in ids:
        if r.random() < 0.85:
            e = {"pick": r.randint(0, 3), "served": r.randint(1, 3), "at": r.randint(1, 10 ** 6)}
            if r.random() < 0.02:
                e["force"] = r.randint(1, 3)
            leagues[str(m)] = e
    ghosts = {f"{m}_{ev}": {"lap_ms": r.randint(30000, 90000), "car": 2}
              for m in r.sample(ids, n // 2) for ev in r.sample(range(1, events + 1), 3)}
    files = {"rr3-members.json": {"next": 1000 + n, "members": {key[m]: m for m in ids}},
             "rr3-leaderboard.json": lb, "rr3-usernames.json": names,
             "rr3-username-claims.json": {"claims": claims, "taken": taken},
             "rr3-mail.json": mail, "rr3-friends.json": friends, "rr3-secrets.json": secrets,
             "rr3-shadowed.json": [key[m] for m in r.sample(ids, 3)],
             "rr3-omp-leagues.json": leagues, "rr3-omp-matches.json": {}, "rr3-omp-invites.json": {},
             "mp-status.json": {"updated": 0, "room_list": []}}
    return files, ghosts, key


def world(base, files, ghosts, mod, now):
    """One CC (module mod) on a copy of files in base; every global the
    linking reads set the same way in both."""
    os.makedirs(os.path.join(base, "saves"), exist_ok=True)
    for name, x in files.items():
        with open(os.path.join(base, name), "w") as f:
            json.dump(x, f, indent=1, sort_keys=True)
    mod.WRITE_AT_ONCE[0] = True
    mod.RACE_HISTORY[0] = None
    mod.LIVERIES[0] = None
    mod.save_check = lambda body, name: None           # made-up saves pass
    o = build(base, mod)
    o["ghosts"].ghosts = json.loads(json.dumps(ghosts))
    for g in o["ghosts"].ghosts:
        open(os.path.join(base, "ghosts", f"{g}.bin"), "w").write(g)
    o["ghosts"].save()
    o["mod"], o["dir"], o["now"] = mod, base, now
    o["codes"] = mod.LinkCodes()
    o["leagues"] = o["mm"].leagues
    return o


def tables(o):
    """CC's tables after a step, as plain data (dict order kept where CC's
    files or answers could depend on it)."""
    t, f, g, sv, mm = o["times"], o["friends"], o["ghosts"], o["saves"], o["mm"]
    L = t.links
    return {
        "members": [t.next_member, list(t.members.items()), sorted(t.by_member.items())],
        "times": [(ev, list(d.items())) for ev, d in t.data.items()],
        "usernames": list(t.usernames.items()),
        "claims": list(t.claims.items()), "taken": list(t.taken.items()),
        "claimed_by": sorted(t.claimed_by.items()),
        "mail": list(t.mail.data.items()),
        "pairs": sorted((sorted(p), ts) for p, ts in f.pairs.items()),
        "requests": sorted(f.requests.items()), "secrets": list(f.secrets.items()),
        "shadowed": sorted(t.shadowed),
        "ghosts": list(g.ghosts.items()), "slots": list(g.slots.items()),
        "pins": sv.pins, "site": sv.site, "saves_slots": sv.slots, "restores": sv.restores,
        "leagues": sorted(mm.leagues.data.items()),     # order not kept: the file is sort_keys, see below
        "omp_open": mm.store.open, "invites": mm.invites.rooms,
        "links": [L.groups, L.sent, L.seen, L.linked],
    }


def disk(o):
    """Every file under the world's folder: {relative path: bytes}, the
    folder's own path replaced (backup folders and log rows hold it)."""
    out, base = {}, o["dir"]
    for root, _dirs, names in os.walk(base):
        for n in names:
            path = os.path.join(root, n)
            out[os.path.relpath(path, base)] = open(path, "rb").read().replace(base.encode(), b"<DIR>")
    return out


def same(old, new, what):
    """old and new worlds after the same step: tables and files equal."""
    a, b = tables(old), tables(new)
    for k in a:
        assert a[k] == b[k], f"{what}: {k} differs"
    da, db = disk(old), disk(new)
    assert sorted(da) == sorted(db), f"{what}: files {sorted(set(da) ^ set(db))}"
    for k in da:
        assert da[k] == db[k], f"{what}: {k} differs on disk"


def both(worlds, fn, what):
    """Run fn(world) in the old and the new world; equal answers, tables and
    files. -> the answer."""
    old, new = worlds
    import datetime
    import types
    at = new["now"]

    class Frozen(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.datetime.fromtimestamp(at, tz)
    clock = types.SimpleNamespace(**{k: getattr(datetime, k) for k in dir(datetime) if not k.startswith("__")})
    clock.datetime = Frozen
    real = time.time
    time.time = lambda: at                  # keep_career and CloudSaves.store stamp with the clock
    for w in worlds:
        w["mod"].datetime = clock
    try:
        a, b = fn(old), fn(new)
    finally:
        time.time = real
        for w in worlds:
            w["mod"].datetime = datetime
    norm = lambda x, w: json.loads(json.dumps(x).replace(w["dir"], "<DIR>"))    # an admin move names its backup
    assert norm(a, old) == norm(b, new), f"{what}: answers differ\n v7.37 {a}\n now   {b}"
    same(old, new, what)
    return b


def site(o, member, what, body=None):
    """The site's link call (link_answer), as the handler makes it."""
    return o["mod"].link_answer(o["mm"], o["codes"], member, what,
                                json.dumps(body or {}).encode(), UA.format("SM-A325F"), now=o["now"], ip="10.0.0.1")


def code_for(o, owner, code="ABCDEFGH"):
    o["codes"].codes[o["codes"].digest(code)] = (owner, o["now"] + 600)
    return code[:4] + "-" + code[4:]


def career(o, m, stamp, body):
    import hashlib
    folder = o["saves"].member_dir(m)
    os.makedirs(folder, exist_ok=True)
    open(os.path.join(folder, f"{stamp}000000Z-{hashlib.md5(body).hexdigest()}.bin"), "wb").write(body)


def v738_equivalence(old_mod):
    """v7.38 (#1661): me/link/check, me/link/join (keep this / other /
    none), the refusals and me/unlink give the same answers, tables and
    files as v7.37 on identical copies of real-shaped data; also the admin
    move (also scoped) and an admin's hand edit of the leagues file."""
    files, ghosts, _key = big_data(400)
    now = 1_765_400_000.0
    root = tempfile.mkdtemp()
    W = (world(os.path.join(root, "v737"), files, ghosts, old_mod, now),
         world(os.path.join(root, "v738"), files, ghosts, server, now))
    each = lambda fn, what: both(W, fn, what)

    def link(src, dst, keep=None, join=False, code="ABCDEFGH"):
        def fn(o):
            c = code_for(o, dst, code)
            body = {"code": c} if keep is None else {"code": c, "keep": keep}
            return site(o, src, "me/link/join" if join else "me/link/check", body)
        return fn

    # check, then join with no careers (keep: none)
    a = each(link(1010, 1020), "check 1010 -> 1020")
    assert a[0] == 200 and a[1]["phones"] == 2, a
    a = each(link(1010, 1020, join=True), "join 1010 -> 1020")
    assert a[0] == 200 and a[1] == {"ok": True, "phones": 2}, a
    # a lower id joins: the record moves to it; group of 3 then full
    each(link(1061, 1020), "check 1061 -> group")
    a = each(link(1061, 1010, join=True), "join 1061 -> group")
    assert a[0] == 200 and a[1]["phones"] == 3, a
    a = each(link(1030, 1020), "check: group full")
    assert a[0] == 409 and a[1]["error"] == server.LINK_REFUSED["group-full"], a
    # careers on both sides: keep this / other; none refused (keep-career)
    for w in W:
        career(w, 1040, "20261120T100000", b"career 1040")
        career(w, 1050, "20261121T100000", b"career 1050")
        career(w, 1060, "20261122T100000", b"career 1060")
        career(w, 1070, "20261119T100000", b"career 1070")
    a = each(link(1040, 1050), "check with two careers")
    assert a[0] == 200 and a[1]["careers"]["this"] and a[1]["careers"]["other"], a
    a = each(link(1040, 1050, join=True), "join with two careers, keep none")
    assert a[0] == 409, a
    a = each(link(1040, 1050, keep="this", join=True), "join, keep this")
    assert a[0] == 200, a
    a = each(link(1070, 1060, keep="other", join=True), "join, keep other")
    assert a[0] == 200, a
    # refusals: unknown, linked elsewhere, already linked, in an OMP room (lobby, race)
    a = each(link(1100, 99999), "check: unknown")
    assert a[0] == 409 and a[1]["error"] == server.LINK_REFUSED["unknown"], a
    a = each(link(1050, 1060), "check: linked elsewhere")
    assert a[0] == 409 and a[1]["error"] == server.LINK_REFUSED["linked-elsewhere"], a
    a = each(link(1040, 1050), "check: already linked")
    assert a[0] == 409, a
    for w in W:
        json.dump({"updated": now, "room_list": [{"state": "lobby", "players": 1, "max": 8, "members": [1110]}]},
                  open(os.path.join(w["dir"], "mp-status.json"), "w"))
    a = each(link(1110, 1120), "check: in an OMP lobby")
    assert a[0] == 409 and a[1]["error"] == server.LINK_REFUSED["in-omp-room"], a
    a = each(link(1120, 1110, join=True), "join: in an OMP lobby")
    assert a[0] == 409, a
    for w in W:
        json.dump({"updated": now, "room_list": []}, open(os.path.join(w["dir"], "mp-status.json"), "w"))
        w["mm"].store.open["50:1130,1140"] = {"starters": [[1130], [1140]]}
    a = each(link(1130, 1150), "check: in an OMP race")
    assert a[0] == 409, a
    for w in W:
        w["mm"].store.open.clear()
    # members with a taken name, a forced league, no league, no claim
    t = W[1]["times"]
    lg = W[1]["leagues"].data
    tk = sorted(m for m in t.taken if 1200 <= m < 1300 and str(m) in lg)
    nolg = sorted(m for m in range(1200, 1400) if str(m) not in lg and m not in t.claimed_by)
    forced = sorted(int(m) for m, e in lg.items() if "force" in e and int(m) >= 1200)
    assert tk and nolg and forced, (tk, nolg, forced)
    a = each(link(tk[0], nolg[0], join=True), "join: taken name onto no league, no claim")
    assert a[0] == 200, a
    a = each(link(nolg[1], forced[0], join=True), "join: no league onto a forced league")
    assert a[0] == 200, a
    # an admin edits the leagues file by hand: the next join sees it
    for w in W:
        p = os.path.join(w["dir"], "rr3-omp-leagues.json")
        d = json.load(open(p))
        d["1300"], d["1301"] = {"pick": 2, "served": 2, "at": 1, "force": 3}, {"pick": 1, "served": 1, "at": 2}
        d.pop("1302", None)
        json.dump(d, open(p, "w"), indent=1, sort_keys=True)
    a = each(link(1301, 1300), "check after a hand edit")
    a = each(link(1301, 1300, join=True), "join after a hand edit")
    assert a[0] == 200 and W[1]["leagues"].data["1300"]["force"] == 3, a
    a = each(link(1302, 1303, join=True), "join after a hand edit (an entry removed)")
    assert a[0] == 200
    # unlink: a secondary, then a primary; a phone not linked
    a = each(lambda o: site(o, 1010, "me/unlink"), "unlink a secondary")
    assert a[0] == 200, a
    a = each(lambda o: site(o, 1061, "me/unlink"), "unlink the primary")
    assert a[0] == 200, a
    a = each(lambda o: site(o, 1061, "me/unlink"), "unlink: not linked")
    assert a[0] == 409, a
    a = each(lambda o: site(o, 1040, "me/unlink"), "unlink a primary of two")
    assert a[0] == 200, a
    # the admin move (scoped state too) and the admin link dry run
    a = each(lambda o: o["mm"].run(1390, 1395, apply=True, force=True, now=now), "admin move")
    assert a[0] == 200, a
    a = each(lambda o: o["mm"].run(1385, 1060, apply=True, force=True, now=now), "admin move onto a group")
    assert a[0] == 200, a
    a = each(lambda o: o["mm"].link(1380, 1381, now=now), "admin link dry run")
    assert a[0] == 200, a
    a = each(lambda o: o["mm"].link(1380, 1381, apply=True, now=now), "admin link")
    assert a[0] == 200, a
    # the leagues file: same bytes, and the order v7.37 left in memory
    # (re-read, sorted) is only the file's: nothing iterates leagues.data
    assert W[0]["leagues"].data == W[1]["leagues"].data


def v738_reload_unit():
    """v7.38 (#1661) fix 3: state() parses the leagues file only when it
    changed; a hand edit is seen at the next state() (no 1 s gate)."""
    d = tempfile.mkdtemp()
    setup(d)
    o = build(d)
    lg, mm = o["mm"].leagues, o["mm"]
    lg.data["1001"] = {"pick": 1, "served": 1, "at": 1}
    lg.save()
    reads = []
    real = json.load
    server.json.load = lambda f, *a, **k: (reads.append(getattr(f, "name", "")), real(f, *a, **k))[1]
    try:
        mm.state([1001])
        mm.state([1001])
        assert not [r for r in reads if r.endswith("rr3-omp-leagues.json")], reads   # CC wrote it: not read
        p = os.path.join(d, "rr3-omp-leagues.json")
        json.dump({"1001": {"pick": 3, "served": 3, "at": 9, "force": 2}}, open(p, "w"))
        st = mm.state([1001])
        assert st["omp_leagues"] == {"1001": {"pick": 3, "served": 3, "at": 9, "force": 2}}, st["omp_leagues"]
        assert len([r for r in reads if r.endswith("rr3-omp-leagues.json")]) == 1, reads
        mm.state([1001])
        assert len([r for r in reads if r.endswith("rr3-omp-leagues.json")]) == 1, reads
        logs = []
        lg.log = logs.append
        open(p, "w").write("{")
        mm.state([1001])
        assert lg.data["1001"]["pick"] == 3 and logs and "every member starts in league 1" in logs[0], logs
    finally:
        server.json.load = real
    # scoped copies: the members' leagues and claims only
    st = mm.state([1001, 900025])
    assert set(st["omp_leagues"]) <= {"1001", "900025"}
    assert {c["member"] for c in st["claims"]["claims"].values()} <= {1001, 900025}, st["claims"]
    full = mm.state()
    assert set(full["claims"]["claims"]) == set(o["times"].claims)


def v738_timing(old_mod, n=30000):
    """Old vs new time of a link check and a join on a large state (for
    the PR; information only)."""
    files, ghosts, _key = big_data(n, events=60, per_event=n // 4)
    now = 1_765_400_000.0
    root = tempfile.mkdtemp()
    out = {}
    for name, mod in (("v7.37", old_mod), (f"v{server.VERSION}", server)):
        o = world(os.path.join(root, name), files, ghosts, mod, now)
        checks = []
        for i in range(5):
            c = code_for(o, 2000 + i)
            t0 = time.perf_counter()
            a = site(o, 3000 + i, "me/link/check", {"code": c})
            checks.append(time.perf_counter() - t0)
            assert a[0] == 200, a
        c = code_for(o, 2100)
        t0 = time.perf_counter()
        assert site(o, 3100, "me/link/join", {"code": c})[0] == 200
        join = time.perf_counter() - t0
        out[name] = (sorted(checks)[2], join)
    print(f"v7.38 timing, {n} members, {len(files['rr3-omp-leagues.json'])} leagues, "
          f"{len(files['rr3-username-claims.json']['claims'])} claims (median of 5 checks; one join):")
    for name, (chk, join) in out.items():
        print(f"  {name}: me/link/check {chk * 1000:.0f} ms, me/link/join {join * 1000:.0f} ms")


def main():
    old = load_v737()                       # v7.38 (#1661): the reference
    v738_reload_unit()
    v738_equivalence(old)
    scope_unit()
    d = tempfile.mkdtemp()
    links_unit(d)
    index_unit(d)
    setup(d)
    o = build(d)
    t, h = o["times"], serve(o)
    p = lambda x: os.path.join(d, x)

    # unlinked: identity
    assert t.data_key(K["B"]) == K["B"] and t.data_member(900025) == 900025 and not t.secondary(K["B"])

    # HTTP checks and refusals
    L = server.MEMBER_LINK_PATH
    assert post(h, L, {"from": 900025, "to": 1001}, admin=b"x" * 32)[0] == 401
    assert post(h, L, b"{")[0] == 400
    assert post(h, L, {"from": 900025, "to": 999})[1]["reason"] == "unknown"
    assert post(h, L, {"from": 900025, "to": 900025})[1]["reason"] == "same"
    json.dump({"updated": time.time(), "room_list": [{"state": "lobby", "players": 1, "max": 8,
                                                     "members": [1001]}]}, open(p("mp-status.json"), "w"))
    code, a = post(h, L, {"from": 900025, "to": 1001, "apply": True})
    assert code == 409 and a["reason"] == "in-omp-room", a
    json.dump({"updated": time.time(), "room_list": []}, open(p("mp-status.json"), "w"))

    # dry run: nothing changes
    before = (json.dumps(t.data, sort_keys=True), dict(t.usernames))
    code, a = post(h, L, {"from": 900025, "to": 1001})
    assert code == 200 and not a["apply"] and a["group"] == [1001, 900025] and a["primary"] == 1001, a
    assert a["lines"][0] == "members: 900025 and 1001 both kept (link); shared data under 1001", a["lines"]
    assert (json.dumps(t.data, sort_keys=True), dict(t.usernames)) == before
    assert t.links.groups == [] and not os.path.exists(p("rr3-member-links.json"))

    # apply
    code, a = post(h, L, {"from": 900025, "to": 1001, "apply": True, "force": True})
    assert code == 200 and a["apply"], a
    assert t.links.groups == [[1001, 900025]]
    assert json.load(open(p("rr3-member-links.json")))["groups"] == [[1001, 900025]]
    assert t.links.sent == {"1001": "Tom2", "900025": "other"}, t.links.sent
    assert t.members[K["A"]] == 1001 and t.members[K["B"]] == 900025       # both ids kept
    assert o["friends"].secrets[K["B"]] == "b" * 64                       # identity kept
    assert {e: list(v) for e, v in t.data.items()} == {"1": [K["A"]], "2": [K["A"]], "3": [K["A"]],
                                                        "4": [K["C"]], "5": [K["E"]]}
    assert t.data["1"][K["A"]]["time_ms"] == 90
    assert t.usernames.get(K["A"]) == "Tom2" and K["B"] not in t.usernames
    assert "other" not in t.claims                                          # TO's claim kept, FROM's freed
    assert t.mail.data.get(K["A"]) and K["B"] not in t.mail.data
    assert o["friends"].are_friends(K["A"], K["C"]) and not o["friends"].are_friends(K["B"], K["C"])
    assert set(o["ghosts"].ghosts) == {"1001_1", "1001_3"} and os.path.exists(p("ghosts/1001_3.bin"))
    assert t.data_key(K["B"]) == K["A"] and t.data_member(900025) == 1001 and t.secondary(K["B"])
    assert t.display_name(K["B"]) == "Tom2"
    rows = [json.loads(x) for x in open(p("rr3-member-moves.jsonl"))]
    assert rows[-1]["how"] == "cc-link" and rows[-1]["counts"]["mode"] == "link", rows[-1]
    assert os.path.isdir(rows[-1]["backup"]) and rows[-1]["backup"].endswith("-900025-1001-link")
    assert post(h, L, {"from": 900025, "to": 1001})[1]["reason"] == "already-linked"
    assert post(h, L, {"from": 900025, "to": 1000})[1]["reason"] == "linked-elsewhere"

    # a sync from B
    seen = {}

    def rec(name, ret=b""):
        def f(*a, **k):
            seen[name] = a
            return ret, name
        return f
    real = {n: getattr(server, n) for n in ("mail_reply", "friends_reply", "social_friends_reply")}
    server.mail_reply, server.friends_reply = rec("mail"), rec("friends")
    server.social_friends_reply = rec("social")
    try:
        ghost_q = struct.pack("<III", 0, 1, 1)
        r, info = server.answer_for(request("B", (10459, b""), (10419, b""), (10476, ghost_q), name="other"),
                                    t, o["ghosts"], friends=o["friends"])
    finally:
        for n, f in real.items():
            setattr(server, n, f)
    plain, _ = blob.unwrap(r)
    assert struct.unpack_from("<I", plain, 8)[0] == 900025, "the reply keeps the phone's own member id"
    assert seen["mail"][1] == K["A"] and seen["friends"][1] == K["A"], seen
    assert "ghost of 1001 on 1" in info, info                               # want 0 = the group's
    assert t.usernames[K["A"]] == "Tom2", "B repeating its old name renames nothing (D15)"
    # 10516: the asked 900025 gets the group's row under 900025
    q = blob.u32(1, 1, 1, 2, 900025, 1000)      # a, events [1], ids [900025, 1000]
    out, note = server.member_rows_reply(q, K["B"], t)
    assert struct.unpack_from("<I", out)[0] == 1, note
    name, i = server.read_string(out, 4)
    assert name == "Tom2" and struct.unpack_from("<I", out, i)[0] == 900025, (name, note)

    # D15: B renames; A repeating its old name doesn't flip it back
    server.answer_for(request("B", name="Fresh"), t, o["ghosts"], friends=o["friends"])
    assert t.usernames[K["A"]] == "Fresh" and t.claims["fresh"]["member"] == 1001, t.usernames
    assert "tom2" not in t.claims and t.links.sent["900025"] == "Fresh"
    server.answer_for(request("A", name="Tom2"), t, o["ghosts"], friends=o["friends"])
    assert t.usernames[K["A"]] == "Fresh" and t.display_name(K["A"]) == "Fresh"
    server.answer_for(request("A", name="Racer9"), t, o["ghosts"], friends=o["friends"])
    assert t.usernames[K["A"]] == "Racer9" and t.display_name(K["B"]) == "Racer9"

    # D5 / D17: bans and shadowing cover the group
    bl = Blocklist(p("blocklist.txt"))
    open(p("blocklist.txt"), "w").write("member 900025\n")
    bl = Blocklist(p("blocklist.txt"), refresh_s=0)
    assert bl.member(1001) is None
    bl.group = t.group_members
    assert bl.member(1001) == "member 900025" and bl.member(1000) is None
    t.blocklist = bl
    assert t.member_banned(1001) == "blocklist" and t.banned(K["A"])
    # v7.13 (#1413 F8): one blocklist call per member, same answers as
    # asking for each group member (the v7.12 way, no group hook)
    calls, real = [], bl.member
    bl.member = lambda m: (calls.append(m), real(m))[1]
    hooked = {m: t.member_banned(m) for m in (1000, 1001, 900025, 900030, 1031)}
    assert calls == [1000, 1001, 900025, 900030, 1031], calls
    bl.member, bl.group = real, None
    assert {m: t.member_banned(m) for m in hooked} == hooked, hooked
    assert hooked[1001] == hooked[900025] == "blocklist" and hooked[1000] is None
    bl.group = t.group_members
    t.blocklist, t.lb_banned = None, frozenset({900025})
    assert t.member_banned(1001) == "lb-banned" and t.hide_kind(K["A"], K["C"]) == "ban"
    t.lb_banned = frozenset()
    t.testers = frozenset({900025})           # v6.59: testers stay per phone
    assert not t.tester(K["A"]) and t.hide_kind(K["A"], K["C"]) is None and t.tester(K["B"])
    t.testers = frozenset({1001})
    assert t.hide_kind(K["A"], K["C"]) == "tester" and t.prize_block(K["A"]) == "tester"
    t.testers = frozenset()
    t.shadowed = {K["B"]}
    assert t.hide_kind(K["A"], K["C"]) == "shadow" and t.hide_kind(K["A"], K["A"]) is None
    t.shadowed = set()

    # the site as B
    tok = o["friends"].new_session(K["B"], time.time())
    hd = {"Cookie": f"{server.COOKIE}={tok}", "X-PRR": "1"}
    web = lambda m, what, q=None, body=b"": server.web_answer(m, server.WEB_PREFIX + "api/" + what, q or {}, hd,
                                                            body, "127.0.0.1", t, o["friends"])
    code, _h, data, _i = web("GET", "me")
    assert code == 200 and data["member"] == 900025 and data["name"] == "Racer9", data
    server.TIME_CLEARS[0] = None
    code, _h, data, _i = web("GET", "me/times")
    assert code == 200 and sorted(x["event"] for x in data["times"]) == [1, 2, 3], data
    code, _h, data, _i = web("GET", "search", {"q": ["ra"]})
    assert not {1001, 900025} & {r["member"] for r in data["results"]}, data     # not the group itself
    tok_c = o["friends"].new_session(K["C"], time.time())
    hd = {"Cookie": f"{server.COOKIE}={tok_c}", "X-PRR": "1"}
    o["friends"].act("remove", K["C"], K["A"], time.time())
    code, _h, data, _i = web("GET", "search", {"q": ["racer"]})
    found = [r["member"] for r in data["results"]]
    assert 1001 in found and 900025 not in found, data                     # once, as the primary
    code, _h, data, _i = web("POST", "request", body=json.dumps({"member": 900025}).encode())
    assert code == 200 and (K["C"], K["A"]) in o["friends"].requests, (code, data)

    # a lower id joining moves the record to it: C (1000) joins A's group
    code, a = post(h, L, {"from": 1000, "to": 900025, "apply": True})
    assert code == 200 and a["primary"] == 1000 and t.links.group(1001) == [1000, 1001, 900025], a
    assert set(t.data["1"]) == {K["C"]} and t.data_key(K["A"]) == K["C"]
    assert t.links.sent["1000"] == "Xena" and t.usernames[K["C"]] == "Xena"
    assert post(h, L, {"from": 900030, "to": 1001})[1]["reason"] == "group-full"

    # unlink
    U = server.MEMBER_UNLINK_PATH
    assert post(h, U, {"member": 900030})[1]["reason"] == "not-linked"
    code, a = post(h, U, {"member": 900025, "apply": True})         # a secondary: nothing moves
    assert code == 200 and t.links.group(1000) == [1000, 1001] and t.data_key(K["B"]) == K["B"], a
    assert "900025" not in t.links.sent and not any(K["B"] in ev for ev in t.data.values())
    code, a = post(h, U, {"member": 1000, "apply": True})         # the primary: record -> 1001
    assert code == 200 and t.links.groups == [], a
    assert set(t.data["1"]) == {K["A"]} and t.usernames.get(K["A"]) == "Xena" and K["C"] not in t.usernames
    assert t.claims["xena"]["member"] == 1001
    assert json.load(open(p("rr3-member-links.json")))["groups"] == []
    assert [json.loads(x)["how"] for x in open(p("rr3-member-moves.jsonl"))][-2:] == ["cc-unlink"] * 2

    # D10: a move onto a linked secondary keeps it in the group
    assert post(h, L, {"from": 900025, "to": 1001, "apply": True})[0] == 200
    code, a = post(h, server.MEMBER_MOVE_PATH, {"from": 1031, "to": 900025, "apply": True})
    assert code == 200 and a["group"]["primary"] == 1001, a
    newkey = K["E"]
    assert t.members[newkey] == 900025 and K["B"] not in t.members and t.links.group(900025) == [1001, 900025]
    assert set(t.data["5"]) == {K["A"]}, "what FROM brought joins the group's record"
    assert t.links.sent["900025"] == "Newbie"
    assert post(h, L, {"from": 900030, "to": 1001, "apply": True})[0] == 200
    code, a = post(h, server.MEMBER_MOVE_PATH, {"from": 900030, "to": 1000})
    assert code == 409 and a["reason"] == "from-linked", a
    h.shutdown()
    c2_saves(d)
    c2_omp(d)
    d_site(d)
    if "--no-timing" not in sys.argv:
        v738_timing(old)
    print("rr3_cc_member_link_test: all checks passed")


if __name__ == "__main__":
    main()
