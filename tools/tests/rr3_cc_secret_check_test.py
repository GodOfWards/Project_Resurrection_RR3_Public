#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v7.02 --secret-check (issue #1385 R1) with
made-up requests (no game), end to end over HTTP:
- secret_verdict(): "" for the kept secret, for a player with no kept
  secret (with or without rrsecret:), for the "unknown" key and without
  Friends; "secret differs" and "no secret" otherwise;
- log (the default): a sync with another secret, or none while one is
  kept, is answered as before; its line says "(secret check: would
  refuse, secret differs|no secret)"; the kept secret stays;
- enforce: the same syncs get 403 ("secret refused (...)"), counted as
  refusal "secret"; the newer secret is noted as the candidate (the login
  page's reset request needs it); the kept secret is answered; a new
  player keeps the first secret sent (trust on first use); a new player
  without rrsecret: is answered;
- enforce: an admin reset (--secret-resets) listed before a refused sync
  is applied by it, so that sync is answered and its secret kept;
- enforce with --news-refused: a refused sync that carries 10748 gets the
  news-only answer;
- off: no check, no note.

Usage: python3 tools/tests/rr3_cc_secret_check_test.py
"""
import contextlib
import http.client
import http.server
import io
import json
import os
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

S1, S2, S3 = "a1" * 32, "b2" * 32, "c3" * 32


def request(android_id, secret, *types):
    """A made-up Android sync (header as in rr3_cc_news_refused_test.py) with rrsecret: when secret."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14")
                  + (("rrsecret:" + secret,) if secret else ()))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, 4) + blob.u32(0) for t in (types or (68,)))
    return blob.wrap(blob.wrap(h + body, 1), 2)


def main():
    assert tuple(map(int, server.VERSION.split("."))) >= (7, 2), server.VERSION
    saved = server.SECRET_CHECK[0], server.NEWS[0], server.NEWS_REFUSED[0]
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as d:
        times = server.Times(os.path.join(d, "t.json"), None, "PRR", False,
                             server_key=b"k" * 32, members_path=os.path.join(d, "m.json"))
        resets = os.path.join(d, "resets.txt")
        friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"), resets,
                                 reset_requests_path=os.path.join(d, "requests.json"))
        times.friends = friends
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                                server.make_handler(None, 503, times, friends=friends, plugins=[]))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()

        def post(body):
            c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
            with contextlib.redirect_stdout(out):
                c.request("POST", "/CC_Sync.php", body, {"User-Agent": "RealRacing3/14.0.1"})
                r = c.getresponse()
                data = r.read()
            c.close()
            return r.status, data

        def last():
            return [x for x in out.getvalue().splitlines() if "CC_Sync" in x][-1]

        def key(aid):
            return server.player_key(blob.unwrap(request(aid, ""))[0], times.server_key)

        try:
            # secret_verdict()
            ka = key("aaaaaaaaaaaaaaaa")
            assert server.secret_verdict(None, ka, S1) == ""
            assert server.secret_verdict(friends, ka, S1) == "" and server.secret_verdict(friends, ka, "") == ""
            assert server.secret_verdict(friends, "unknown", S1) == ""

            # log (the default)
            assert server.SECRET_CHECK[0] == "log"
            assert post(request("aaaaaaaaaaaaaaaa", S1))[0] == 200
            assert "(player secret kept)" in last() and "secret check" not in last(), last()
            assert friends.secrets[ka] == S1
            assert server.secret_verdict(friends, ka, S1) == ""
            assert server.secret_verdict(friends, ka, S2) == "secret differs"
            assert server.secret_verdict(friends, ka, "") == "no secret"
            status, reply = post(request("aaaaaaaaaaaaaaaa", S2))
            assert status == 200 and reply, status
            assert "(secret check: would refuse, secret differs)" in last() and "-> ANSWERED" in last(), last()
            assert post(request("aaaaaaaaaaaaaaaa", ""))[0] == 200
            assert "(secret check: would refuse, no secret)" in last(), last()
            assert post(request("aaaaaaaaaaaaaaaa", S1))[0] == 200 and "secret check" not in last(), last()
            assert friends.secrets[ka] == S1, "log only: the kept secret stays"

            # enforce
            server.SECRET_CHECK[0] = "enforce"
            before = server.METRICS[0].day_counts.get("refused.secret", 0)
            assert post(request("aaaaaaaaaaaaaaaa", S2))[0] == 403
            assert ": secret refused (secret differs)" in last() and last().endswith("-> 403"), last()
            assert server.METRICS[0].day_counts.get("refused.secret", 0) == before + 1
            assert friends.candidates[ka][0] == S2, "the newer secret is the reset request's candidate"
            assert friends.secrets[ka] == S1
            assert post(request("aaaaaaaaaaaaaaaa", ""))[0] == 403
            assert "secret refused (no secret)" in last(), last()
            assert post(request("aaaaaaaaaaaaaaaa", S1))[0] == 200 and "-> ANSWERED" in last(), last()
            kb = key("bbbbbbbbbbbbbbbb")
            assert post(request("bbbbbbbbbbbbbbbb", S3))[0] == 200, "a new player: trust on first use"
            assert friends.secrets[kb] == S3
            assert post(request("bbbbbbbbbbbbbbbb", S1))[0] == 403, "and then only that secret"
            assert post(request("cccccccccccccccc", ""))[0] == 200, "no kept secret, none sent: answered"
            assert key("cccccccccccccccc") not in friends.secrets

            # enforce: an admin reset is applied by the refused sync, which is then answered
            member = times.members[kb]
            open(resets, "w").write(f"{member}\n")
            assert post(request("bbbbbbbbbbbbbbbb", S2))[0] == 200, last()
            assert f"secret reset for member(s) {member}" in last() and "-> ANSWERED" in last(), last()
            assert friends.secrets[kb] == S2, "the next secret sent after a reset is kept"

            # enforce + --news-refused: news only for a refused sync with 10748
            news = os.path.join(d, "news.json")
            json.dump({"messages": [{"id": 7, "title": "Hello", "text": "x", "targets": {}}]}, open(news, "w"))
            server.NEWS[0] = server.NewsBroadcast(news, log=lambda m: None)
            server.NEWS_REFUSED[0] = True
            status, reply = post(request("aaaaaaaaaaaaaaaa", S3, 68, 10748))
            assert status == 200 and reply, status
            assert "secret refused (secret differs)" in last() and last().endswith("-> 200 news only"), last()
            server.NEWS[0], server.NEWS_REFUSED[0] = None, False

            # off
            server.SECRET_CHECK[0] = "off"
            assert post(request("aaaaaaaaaaaaaaaa", S3))[0] == 200 and "secret" not in last().split("subsyncs")[0], \
                last()
        finally:
            server.SECRET_CHECK[0], server.NEWS[0], server.NEWS_REFUSED[0] = saved
            httpd.shutdown()
    print("rr3_cc_secret_check_test: all OK")


if __name__ == "__main__":
    main()
