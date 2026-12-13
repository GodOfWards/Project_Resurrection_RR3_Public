#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v5.55 --news-test (issue #427 R1) and v5.85
--news (issue #644, popup broadcast) with made-up requests (no game):
- the 10748 reply built from tools/rr3-news-test.example.json reads back with
  the layout of reader 0x118c94c (analysis/online-multiplayer.md): category
  count, categories (str, u32, str), item count, per item 5 u32, 5 str, u32,
  str, 2 u32, str link, str; start/end 0 become now-60 / now+1 day; flags are
  0/1; the 4th string is not empty in the example;
- a member not in the file, a missing file, bad JSON or an item with a missing
  key gets no answer (as without the option);
- through answer_for: a listed member's sync with 10748 is answered, others
  are not, and without --news-test nothing changes;
- --news (v5.85): tools/rr3-news.example.json parses; bad files are refused
  whole and the last good one is kept; targets (build_below, builds,
  not_builds, members, not_members, platform) and the start/end window;
  items are one-time popups (type 2, flag_a0 1, id 0x20000000 + id, title
  string 4, text string 5); one 10748 answer merges --news, --news-test and
  the OMP invite popups; status() counts members sent per id;
- v6.32 (#918, #888): a message's optional url (http, https, rr3) goes to
  string 2 (bad ones refuse the file); no url keeps string 2 empty; an OMP
  invite popup carries its rr3://MultiplayerInvite/... link in string 2 and
  the text naming VIEW CONTENT and the site; v6.53: no link (string 2
  empty) and the text names only the site's Invites card (Join via Chrome);
  a --news rr3:// url is still accepted but sent as "" (http/https as
  before); v6.64 (#1109): per build, a PRR bNN label with NN >=
  --rr3-link-build (62, rrtv-link@v2) gets the rr3:// links and the text
  "VIEW CONTENT, then CONFIRM"; older builds and iPhones none (the iPhone
  text names the site's Join); --rr3-link-build 0 = no build; v6.67
  (#1109 §8.6): a --news-poll-build phone (news-poll@v1, b62) gets the
  invite popup before the --news items, older builds the old order.

Usage: python3 tools/tests/rr3_cc_news_test.py
"""
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

EXAMPLE = os.path.join(HERE, "..", "rr3-news-test.example.json")
NOW = 1794000000


def read_news(p):
    """Read a 10748 reply as the lib does."""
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


ex = json.load(open(EXAMPLE))
member = ex["members"][0]
r, info = server.news_reply(member, EXAMPLE, now=NOW)
assert r is not None and info == "news test: 2 item(s)", info
cats, items = read_news(r)
assert cats == [("PRR", 0, "PRR")], cats
assert [it["id"] for it in items] == [900001, 900002]
for it, src in zip(items, ex["items"]):
    assert it["start"] == NOW - 60 and it["end"] == NOW + 86400, it
    assert it["flag"] in (0, 1) and it["flag_a0"] in (0, 1) and it["flag_a1"] in (0, 1), it
    assert it["strings"] == src["strings"] and it["strings"][3], it
    assert it["link"] == src["link"] and it["link"].startswith("rr3://MULTIPLAYERINVITE/"), it
    assert it["category"] == "PRR" and it["last"] == src["last"], it

# explicit times are kept
d = tempfile.mkdtemp()
f = os.path.join(d, "news.json")
ex2 = json.loads(json.dumps(ex))
ex2["items"][0].update(start=111, end=222)
json.dump(ex2, open(f, "w"))
assert read_news(server.news_reply(member, f, now=NOW)[0])[1][0]["start"] == 111

# no answer: another member, no file, bad JSON, missing key
assert server.news_reply(member + 1, EXAMPLE, now=NOW) == (None, "news not answered")
assert server.news_reply(member, os.path.join(d, "none.json"))[0] is None
open(f, "w").write("{")
assert server.news_reply(member, f)[0] is None
del ex2["items"][0]["link"]
json.dump(ex2, open(f, "w"))
r, info = server.news_reply(member, f)
assert r is None and "missing" in info, info

# through answer_for
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"))


def request(android_id, *subs):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, t2, 0, len(p)) + p for t, t2, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


A = "aaaaaaaaaaaaaaa1"
server.answer_for(request(A, (10459, 1603, blob.u32(0))), times)     # gets a member id
ma = times.members[server.player_key(blob.unwrap(request(A))[0], key)]
ex3 = json.loads(json.dumps(ex))
ex3["members"] = [ma]
json.dump(ex3, open(f, "w"))
sync = request(A, (10748, 5646, b""))
reply, info = server.answer_for(sync, times)
assert reply is None and "news" not in info, info                 # option off: as before
server.NEWS_TEST[0] = f
try:
    reply, info = server.answer_for(sync, times)
    assert reply is not None and "news test: 2 item(s)" in info, info
    ex3["members"] = [ma + 1]
    json.dump(ex3, open(f, "w"))
    reply, info = server.answer_for(sync, times)                    # read again: no longer listed
    assert reply is None and "news not answered" in info, info
finally:
    server.NEWS_TEST[0] = None

# --- --news (v5.85, #644) ----------------------------------------------------
NEWS_EXAMPLE = os.path.join(HERE, "..", "rr3-news.example.json")
msgs = server.news_parse(json.load(open(NEWS_EXAMPLE)))
assert msgs and all(m["title"] and "site.example.org/getting_started" in m["text"] for m in msgs), msgs


def bad(d, word):
    try:
        server.news_parse(d)
    except ValueError as e:
        assert word in str(e), (word, e)
    else:
        raise AssertionError(f"accepted: {d}")


bad([], "messages")
bad({"messages": [{"id": 0, "title": "t"}]}, "id")
bad({"messages": [{"id": 1 << 28, "title": "t"}]}, "id")
bad({"messages": [{"id": True, "title": "t"}]}, "id")
bad({"messages": [{"id": 1, "title": "t"}, {"id": 1, "title": "u"}]}, "twice")
bad({"messages": [{"id": 1, "title": " "}]}, "title")
bad({"messages": [{"id": 1, "title": "t" * 501}]}, "longer")
bad({"messages": [{"id": 1, "title": "t", "colour": 1}]}, "unknown")
bad({"messages": [{"id": 1, "title": "t", "targets": {"build": 56}}]}, "targets")
bad({"messages": [{"id": 1, "title": "t", "targets": {"build_below": "56"}}]}, "build_below")
bad({"messages": [{"id": 1, "title": "t", "targets": {"members": ["1000"]}}]}, "members")
bad({"messages": [{"id": 1, "title": "t", "targets": {"platform": "pc"}}]}, "platform")
bad({"messages": [{"id": 1, "title": "t", "start": 20, "end": 10}]}, "end")
bad({"messages": [{"id": 1, "title": "t", "url": "site.example.org"}]}, "url")          # no scheme
bad({"messages": [{"id": 1, "title": "t", "url": "intent://x#Intent;end"}]}, "url")    # Uri.parse can't run it
bad({"messages": [{"id": 1, "title": "t", "url": "https://a b"}]}, "url")
bad({"messages": [{"id": 1, "title": "t", "url": "https://x/\n"}]}, "url")
bad({"messages": [{"id": 1, "title": "t", "url": 5}]}, "url")
bad({"messages": [{"id": 1, "title": "t", "url": "https://" + "a" * 2000}]}, "url")
ok = server.news_parse({"messages": [{"id": 1, "title": "t", "url": "https://site.example.org/x"},
                                     {"id": 2, "title": "t", "url": "rr3://STORE/"},
                                     {"id": 3, "title": "t"}]})
assert [m["url"] for m in ok] == ["https://site.example.org/x", "rr3://STORE/", ""], ok
# v6.53 (#918): rr3:// links are kept in the file but sent as "" (their road crashes the game)
assert [server.popup_url(m["url"]) for m in ok] == ["https://site.example.org/x", "", ""]
assert server.popup_url("RR3://STORE/") == "" and server.popup_url("http://x/") == "http://x/"
# v6.64 (#1109): rr3:// only for a build with rrtv-link@v2 (PRR b62 on, Android)
assert server.popup_url("rr3://STORE/", "PRR b62-alpha") == "rr3://STORE/"
assert server.popup_url("rr3://STORE/", "PRR b63-stable") == "rr3://STORE/"
assert server.popup_url("rr3://STORE/", "PRR b61-stable") == ""
assert server.popup_url("rr3://STORE/", "PRR i62-stable") == ""
assert server.popup_url("rr3://STORE/", "14.0.1") == "" and server.popup_url("rr3://STORE/", None) == ""
server.RR3_LINK_BUILD[0] = 0
assert server.popup_url("rr3://STORE/", "PRR b62-alpha") == "", "0 = no build"
server.RR3_LINK_BUILD[0] = 62
assert server.news_time("2026-11-12T00:00Z", "x") == 1794441600
assert server.news_time("2026-11-12T01:00+01:00", "x") == 1794441600
assert server.news_time("2026-11-12T00:00", "x") == 1794441600     # no zone = UTC
assert server.news_time(5, "x") == 5 and server.news_time(None, "x") is None

T = server.news_targets
B54, B56, B57, IOS = "PRR b54-beta", "PRR b56-stable", "PRR b57-alpha", "PRR i01-beta"
assert T({}, None, "", False) and T({}, 5, IOS, True)
below = {"build_below": 56}
assert T(below, 1, B54, False) and not T(below, 1, B56, False) and not T(below, 1, B57, False)
assert T(below, 1, "", False) and T(below, 1, None, False)       # no label = below
assert not T(below, 1, IOS, True)                                 # iOS label never below
assert T({"builds": [B54]}, 1, B54, False) and not T({"builds": [B54]}, 1, B56, False)
assert not T({"not_builds": [B56]}, 1, B56, False) and T({"not_builds": [B56]}, 1, B57, False)
mem = {"members": frozenset([1000, 900002])}
assert T(mem, 1000, B54, False) and not T(mem, 1001, B54, False) and not T(mem, None, B54, False)
assert not T({"not_members": frozenset([1000])}, 1000, B54, False) and T({"not_members": [1000]}, None, "", 0)
assert T({"platform": "android"}, 1, B54, False) and not T({"platform": "android"}, 1, IOS, True)
assert T({"platform": "ios"}, 1, IOS, True) and T({"platform": "all"}, 1, IOS, True)
assert not T({"build_below": 56, "members": frozenset([1000])}, 1000, B56, False)   # every key must match

# NewsBroadcast: reload on change, keep the last good file, window, items
logs = []
clock = [100.0]
nf = os.path.join(d, "rr3-news.json")
nb = server.NewsBroadcast(nf, log=logs.append, clock=lambda: clock[0])
assert nb.items(1000, B54, False, NOW) == ([], "") and "no file" in logs[-1]
json.dump({"messages": [
    {"id": 7, "title": "Hello", "text": "Line", "targets": {"members": [1000, 900002]}},
    {"id": 8, "title": "Later", "start": NOW + 10, "end": NOW + 20},
    {"id": 9, "title": "Gone", "end": NOW},
    {"id": 10, "title": "Link", "url": "https://example.org/a?b=1", "targets": {"members": [900003]}}]}, open(nf, "w"))
clock[0] += 2
its, info = nb.items(1000, B54, False, NOW)
assert info == "news: 7" and len(its) == 1, info
cats, got = read_news(server.news_payload(server.NEWS_CATEGORIES, its))
assert cats == [("PRR", 0, "PRR")]
it = got[0]
assert it["id"] == 0x20000000 + 7 and it["type"] == 2 and it["flag"] == 1, it
assert it["flag_a0"] == 1 and it["flag_a1"] == 1 and it["link"] == "" and it["category"] == "PRR", it
assert it["strings"] == ["", "", "", "Hello", "Line"] and it["start"] == NOW - 60 and it["end"] == NOW + 86400
assert nb.items(1001, B54, False, NOW)[1] == ""                     # not targeted
assert nb.items(1001, B54, False, NOW + 15)[1] == "news: 8"         # inside id 8's window
assert nb.items(900002, B54, False, NOW)[1] == "news: 7"
its, info = nb.items(900003, B54, False, NOW)                          # v6.32: url -> string 2
it = read_news(server.news_payload(server.NEWS_CATEGORIES, its))[1][0]
assert info == "news: 10" and it["strings"] == ["", "https://example.org/a?b=1", "", "Link", ""], it
assert it["type"] == 2 and it["flag_a1"] == 1 and it["link"] == "", it   # what rrtv-link@v1 needs
assert nb.status() == [{"id": 7, "sent": 2}, {"id": 8, "sent": 1}, {"id": 9, "sent": 0},
                       {"id": 10, "sent": 1}], nb.status()
open(nf, "w").write("{bad")
clock[0] += 2
assert nb.items(1000, B54, False, NOW)[1] == "news: 7" and "keeping the last good" in logs[-1], logs
os.remove(nf)
clock[0] += 2
assert nb.items(1000, B54, False, NOW) == ([], "") and "missing" in logs[-1], logs

# answer_for: one 10748 answer merges --news, --news-test and the invites
reply, info = server.answer_for(sync, times)
assert reply is None, info                                           # nothing configured
json.dump({"messages": [{"id": 1, "title": "Update", "text": "site.example.org/getting_started",
                         "targets": {"members": [ma]}}]}, open(nf, "w"))
server.NEWS[0] = server.NewsBroadcast(nf, log=logs.append)
try:
    reply, info = server.answer_for(sync, times)
    assert reply is not None and "news: 1" in info, info

    class Live:
        since = NOW

        def online(self, now, s=300):
            return 0

        def players_today(self, now):
            return 0

    class Store:
        def settled_on(self, day):
            return 0
    st = server.status_answer(Store(), Live(), NOW)[0]
    assert st["news"] == [{"id": 1, "sent": 1}], st
    json.dump(dict(ex, members=[ma]), open(f, "w"))
    server.NEWS_TEST[0] = f
    cats, its = server.news_test_parts(ma, f, NOW)[:2]
    r, info = server.news_room_reply(ma, B54, False, None, str, NOW)
    cats2, got = read_news(r)
    assert [g["id"] for g in got] == [0x20000001, 900001, 900002] and cats2 == [("PRR", 0, "PRR")], (got, cats2)
    assert info == "news: 1; news test: 2 item(s)", info

    class Invites:
        def pending(self, member, now):
            return [{"owner": 5, "room": 3, "created": NOW - 5, "expires": NOW + 900, "host": "192.0.2.1",
                     "port": 62001, "room": 3, "key": 77, "event": 6001, "n": 1}] if member == ma else []

        def offers(self, member, now, poll=False):                              # CC v6.49 (#1072): first offer, k = 0
            return [(r, 0) for r in self.pending(member, now)]
    old_inv = server.OMP_INVITES[0]
    server.OMP_INVITES[0] = Invites()
    try:
        server.NEWS_TEST[0] = None
        r, info = server.news_room_reply(ma, B54, False, object(), lambda m: "Tom2", NOW)
        got = read_news(r)[1]
        assert [g["id"] for g in got] == [0x20000001, server.INVITE_NEWS_BASE + 3], got
        assert got[1]["strings"][3] == "Tom2 invited you to race", got
        # v6.53 (#918): no link in the popup (rrtv-link@v1's road crashed the game); the text names the site
        assert got[1]["strings"][1] == "", got
        assert "VIEW CONTENT" not in got[1]["strings"][4] and "Invites" in got[1]["strings"][4], got
        assert "Join via Chrome" in got[1]["strings"][4], got
        assert "b62" in got[1]["strings"][4], got                        # v6.64: older builds: update to b62
        # v6.64 (#1109): a b62 phone (rrtv-link@v2) gets the link and VIEW CONTENT, then CONFIRM
        server.NEWS_POLL_BUILD[0] = 0                                    # rrtv-link@v2 without news-poll@v1
        r2, _i = server.news_room_reply(ma, "PRR b62-alpha", False, object(), lambda m: "Tom2", NOW)
        it2 = read_news(r2)[1][1]
        assert it2["strings"][1] == "rr3://MultiplayerInvite/192.0.2.1:62001:3:77:6001:1", it2
        assert "VIEW CONTENT" in it2["strings"][4] and "Chrome" not in it2["strings"][4], it2
        # v6.67 (#1109 §8.6): a news-poll@v1 build gets the invite first, the broadcast after it
        server.NEWS_POLL_BUILD[0] = 62
        r2, i2 = server.news_room_reply(ma, "PRR b62-alpha", False, object(), lambda m: "Tom2", NOW)
        g2 = read_news(r2)[1]
        assert [g["id"] for g in g2] == [server.INVITE_NEWS_BASE + 3, 0x20000001], g2
        assert i2 == "invite notice: 1 invite(s); news: 1", i2
        r2, i2 = server.news_room_reply(ma, "PRR b61-beta", False, object(), lambda m: "Tom2", NOW)
        assert [g["id"] for g in read_news(r2)[1]] == [0x20000001, server.INVITE_NEWS_BASE + 3]    # b61: as before
        # v7.27 (#1585): --news-poll-ios-build: an iPhone with the iOS port gets the same order
        poll_order, old_order = [server.INVITE_NEWS_BASE + 3, 0x20000001], [0x20000001, server.INVITE_NEWS_BASE + 3]
        for first, label, want in ((0, "PRR i15-beta", old_order), (15, "PRR i15-beta", poll_order),
                                   (15, "PRR i14-beta", old_order), (15, "PRR b61-beta", old_order)):
            server.NEWS_POLL_IOS_BUILD[0] = first
            r2, _i = server.news_room_reply(ma, label, True, object(), lambda m: "Tom2", NOW)
            assert [g["id"] for g in read_news(r2)[1]] == want, (first, label)
        server.NEWS_POLL_IOS_BUILD[0] = 0
        # an iPhone: no link, the site's Join (no Chrome)
        r3, _i = server.news_room_reply(ma, "PRR i09-stable", True, object(), lambda m: "Tom2", NOW)
        it3 = read_news(r3)[1][1]
        assert it3["strings"][1] == "" and "Chrome" not in it3["strings"][4] and "Join" in it3["strings"][4], it3
        assert got[1]["type"] == 2 and got[1]["flag_a1"] == 1, got
        assert got[0]["strings"][1] == "", got                               # no url: as before
        assert info == "news: 1; invite notice: 1 invite(s)", info
        r, info = server.invite_news_reply(ma, lambda m: "Tom2", NOW)      # unchanged bytes for invites alone
        assert read_news(r)[1][0]["strings"][3] == "Tom2 invited you to race"
        server.NEWS[0] = None
        assert server.news_room_reply(ma + 1, B54, False, object(), str, NOW) == (None, "")
    finally:
        server.OMP_INVITES[0] = old_inv
finally:
    server.NEWS[0] = None
    server.NEWS_TEST[0] = None
st = server.status_answer(Store(), Live(), NOW)[0]
assert "news" not in st, st                                         # without --news: as before

print("all checks passed")
