#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v6.07 --news-refused (issue #762) with
made-up requests (no game), end to end over HTTP:
- without the flag a refused sync is a 403, as before;
- with it, a sync refused by the build gate that carries 10748 gets a 200
  whose reply holds the --news items that target the phone's build in 10748
  and 0 bytes for every other subsync (68, 10451, 10781), member id 1 for an
  unknown player and the member's own id for a known one; no member is
  created; --news-test items are not added;
- the same player again within 10 min, a refused sync without 10748, a
  player no message targets all stay 403;
- the attestation gate (CC v6.99, #1353: the rr3_attest plugin's
  sync_check hook; only when rr3_attest.py is here): an unattested player
  on an allowed build gets the news-only answer the same way (log `att
  none denied … -> 200 news only`);
- an accepted sync is answered as before;
- refused_news(): the 10-minute window, the key cap, and nothing without
  --news.

Usage: python3 tools/tests/rr3_cc_news_refused_test.py
"""
import contextlib
import http.client
import http.server
import io
import json
import os
import struct
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_build_policy as policy  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
try:
    import rr3_attest  # noqa: E402  (v6.99, #1353: an optional CC plugin)
except ImportError:
    rr3_attest = None

UA = "RealRacing3/14.0.1 [{}] Dalvik/2.1.0"


def request(android_id, *types):
    """A made-up request (header as in rr3_cc_stats_test.py), one empty-ish payload per type."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, 4) + blob.u32(0) for t in types)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def parse(reply):
    """(member id, [payload per subsync]) of a reply."""
    plain, _ = blob.unwrap(reply)
    member = struct.unpack_from("<I", plain, 8)[0]
    i, out = 28, []
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    assert i == len(plain), (i, len(plain))
    return member, out


def news_ids(payload):
    """Item ids of a 10748 payload (categories, then items; layout in rr3_cc_news_test.py)."""
    i = 0

    def u32():
        nonlocal i
        v = struct.unpack_from("<I", payload, i)[0]
        i += 4
        return v

    def string():
        nonlocal i
        n = u32()
        i += n
    for _ in range(u32()):
        string(), u32(), string()
    ids = []
    for _ in range(u32()):
        ids.append(u32())
        u32(), u32(), u32(), u32()
        for _ in range(5):
            string()
        u32(), string(), u32(), u32(), string(), string()
    assert i == len(payload), (i, len(payload))
    return ids


class NoProof:
    """Attestation stub: nobody is attested."""

    def attested(self, key):
        return False

    def label(self, key):
        return "none"


def serve(times, gate, **kw):
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                            server.make_handler(None, 503, times, build_policy=gate, **kw))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def post(body, label):
        c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
        c.request("POST", "/CC_Sync.php", body, {"User-Agent": UA.format(label)})
        r = c.getresponse()
        return r.status, r.read()
    return httpd, post


def main():
    assert tuple(map(int, server.VERSION.split("."))) >= (6, 7), server.VERSION
    saved = server.NEWS[0], server.NEWS_REFUSED[0], server.NEWS_TEST[0]
    with tempfile.TemporaryDirectory() as d:
        news = os.path.join(d, "news.json")
        json.dump({"messages": [
            {"id": 3, "title": "PRR b57 is out", "text": "Download it: site.example.org",
             "targets": {"build_below": 57}},
            {"id": 4, "title": "Only b56", "text": "x", "targets": {"builds": ["PRR b56-beta"]}},
        ]}, open(news, "w"))
        test_file = os.path.join(d, "news-test.json")
        json.dump({"members": [1000], "categories": [["PRR", 0, "PRR"]], "items": []}, open(test_file, "w"))
        server.NEWS[0] = server.NewsBroadcast(news, log=lambda m: None)
        server.NEWS_TEST[0] = test_file
        allow = os.path.join(d, "allow.txt")
        open(allow, "w").write("PRR b57-stable\n")
        gate = policy.BuildGate(policy.BuildAllowlist(allow, log=lambda m: None))
        times = server.Times(os.path.join(d, "t.json"), None, "PRR", False,
                             server_key=b"k" * 32, members_path=os.path.join(d, "m.json"))
        httpd, post = serve(times, gate)

        with contextlib.redirect_stdout(io.StringIO()) as log:
            # an accepted b57 sync makes member 1000 (known player)
            st, _ = post(request("1000000000000000", 68, 10748), "PRR b57-stable")
            assert st == 200, st
            known = times.members[server.player_key(blob.unwrap(request("1000000000000000"))[0],
                                                    times.server_key)]
            # flag off: refused as before
            server.NEWS_REFUSED[0] = False
            assert post(request("2222222222222222", 68, 10748, 10451), "PRR b55-beta")[0] == 403
            server.NEWS_REFUSED[0] = True
            members_before = dict(times.members)
            st, body = post(request("2222222222222222", 68, 10748, 10451, 10781), "PRR b55-beta")
            assert st == 200, st
            member, pls = parse(body)
            assert member == server.NO_MEMBER, member
            assert pls[0] == b"" and pls[2] == b"" and pls[3] == b"", pls
            assert news_ids(pls[1]) == [server.NEWS_ID_BASE + 3], news_ids(pls[1])
            assert times.members == members_before, "no member created"
            # again within 10 min: 403
            assert post(request("2222222222222222", 10748), "PRR b55-beta")[0] == 403
            # no 10748 in the sync: 403
            assert post(request("3333333333333333", 68, 10451), "PRR b55-beta")[0] == 403
            # no message targets b58-x... (not below 57, not b56-beta): 403
            assert post(request("4444444444444444", 10748), "PRR b58-alpha")[0] == 403
            # b56-beta: both messages
            st, body = post(request("5555555555555555", 10748), "PRR b56-beta")
            assert st == 200 and news_ids(parse(body)[1][0]) == [server.NEWS_ID_BASE + 3, server.NEWS_ID_BASE + 4]
            # a known member on a refused build gets their own id back
            st, body = post(request("1000000000000000", 10748, 68), "PRR b55-beta")
            assert st == 200, st
            member, pls = parse(body)
            assert member == known and pls[1] == b"" and news_ids(pls[0]) == [server.NEWS_ID_BASE + 3], (member, pls)
        httpd.shutdown()
        text = log.getvalue()
        assert "build PRR b55-beta (ua) denied (news: 3) -> 200 news only" in text, text
        assert "build PRR b55-beta (ua) denied (news: answered < 10 min ago)" in text, text
        assert "build PRR b58-alpha (ua) denied\n" in text, text
        assert "2222222222222222" not in text, "no id value in the log"

        # the attestation gate (allowed build, no proof): the plugin's, when it is here
        gate2 = policy.BuildGate(policy.BuildAllowlist(allow, log=lambda m: None))
        if rr3_attest is None:
            print("rr3_cc_news_refused_test: no rr3_attest.py, its gate's cases left out")
            open(news, "w").write(json.dumps({"messages": [        # the news file the cases below read
                {"id": 5, "title": "Update", "text": "b58", "targets": {"build_below": 58}}]}))
            server.NEWS[0].next_check = 0
            os.utime(news, (1, 1))
        else:
            httpd, post = serve(times, gate2, plugins=[rr3_attest.CCAttest(server, NoProof(), attest_enforce=True)])
            with contextlib.redirect_stdout(io.StringIO()) as log:
                st, body = post(request("6666666666666666", 68, 10748), "PRR b57-stable")
                assert st == 403, "b57 is not below 57: no message, 403"
                open(news, "w").write(json.dumps({"messages": [
                    {"id": 5, "title": "Update", "text": "b58", "targets": {"build_below": 58}}]}))
                server.NEWS[0].next_check = 0
                os.utime(news, (1, 1))
                st, body = post(request("7777777777777777", 68, 10748), "PRR b57-stable")
                assert st == 200, st
                member, pls = parse(body)
                assert pls[0] == b"" and news_ids(pls[1]) == [server.NEWS_ID_BASE + 5], pls
                server.NEWS_REFUSED[0] = False
                assert post(request("8888888888888888", 10748), "PRR b57-stable")[0] == 403, "flag off"
                server.NEWS_REFUSED[0] = True
            httpd.shutdown()
            text = log.getvalue()
            assert "member 0: att none denied build PRR b57-stable (ua) (news: 5) -> 200 news only" in text, text
            assert "member 0: att none denied build PRR b57-stable (ua)\n" in text, text

        # refused_news() directly: window, cap, no --news
        last = {}
        subs = [(10748, 0, 0, b"")]
        p, note = server.refused_news(subs, "k1", None, "PRR b50-beta", False, last, 1000.0)
        assert p is not None and note == " (news: 5)", note
        assert server.refused_news(subs, "k1", None, "PRR b50-beta", False, last, 1599.0)[0] is None
        assert server.refused_news(subs, "k1", None, "PRR b50-beta", False, last, 1600.0)[0] is not None
        old = server.NEWS_REFUSED_KEYS_MAX
        server.NEWS_REFUSED_KEYS_MAX = 3
        for k in range(5):
            server.refused_news(subs, f"x{k}", None, "", False, last, 5000.0)
        assert list(last) == ["x2", "x3", "x4"], list(last)
        server.NEWS_REFUSED_KEYS_MAX = old
        server.NEWS[0] = None
        assert server.refused_news(subs, "k2", None, "", False, {}, 9000.0) == (None, "")
    server.NEWS[0], server.NEWS_REFUSED[0], server.NEWS_TEST[0] = saved
    print("rr3_cc_news_refused_test: all checks passed")


if __name__ == "__main__":
    main()
