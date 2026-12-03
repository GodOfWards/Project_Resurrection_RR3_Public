#!/usr/bin/env python3
"""Checks the blocklist of tools/rr3_cc_server.py v5.37 (issue #332) with
made-up requests over HTTP on 127.0.0.1 (no game):
- with no blocklist file every request is served as before;
- a `member N` rule: that player's sync gets 403 and nothing it sends is
  stored (results, members); other players are still answered; their
  ghost upload (PUT /ghost/<key>) gets 403 and the file is not kept;
- an `ip` rule (single address or range): every request from it gets
  403, /time included, and a new player from it never gets a member id;
  behind the reverse proxy (a request from 127.0.0.1) the forwarded
  address (CF-Connecting-IP, then X-Forwarded-For) is the one checked;
- the file is re-read when it changes (no restart): deleting the line
  serves the player again;
- the friends site: a blocked member's login fails ("blocked") and their
  session gets 403 on the API; others are unchanged;
- every refusal is one log line naming the rule;
- MP-only rules (rr3_build_policy v1.5, #1310): `mp member N` and `mp ip`
  are ignored by CC (no 403 on sync, ghost upload, /time or the site, the
  result is stored) and don't trigger the v5.80 (#607) hiding
  (member_banned), which a plain `member` rule still does; a file mixing
  both reloads and only the plain rule refuses.
The parsing itself is checked in rr3_build_policy_test.py (v1.5).

Usage: python3 tools/tests/rr3_cc_blocklist_test.py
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
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_build_policy as policy  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
from rr3_ghost_sample import make_ghost  # noqa: E402

EVENT = 65371
A, B = "1111111111111111", "2222222222222222"


def request(android_id, results=()):
    """A sync with a 10451 upload of (car, pr, lap_ms) results and a 10477
    leaderboard request (as in rr3_cc_limits_test.py)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    subs = b""
    if results:
        p = blob.u32(len(results)) + b"".join(
            blob.RACE_RECORD.pack(7469, EVENT + i, blob.MODE_TIME_TRIAL, 0, 0, 0, ms,
                                  0, 0, car, 0, pr, 0, 0, 0, 0, 0)
            for i, (car, pr, ms) in enumerate(results))
        subs += blob.u32(10451, 4933, 0, len(p)) + p
    p = blob.u32(0, 1, EVENT, 1, 1, 0, 0)
    subs += blob.u32(10477, 3573, 0, len(p)) + p
    return blob.wrap(blob.wrap(h + subs, 1), 2)


def write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"))
ghosts = server.Ghosts(os.path.join(d, "ghosts"), None)
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
bpath = os.path.join(d, "blocklist.txt")
logs = []
bl = policy.Blocklist(bpath, refresh_s=0.1, log=logs.append)
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                        server.make_handler(None, 503, times, ghosts, friends=friends,
                                                            blocklist=bl))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]
out = io.StringIO()


def post(body, path="/CC_Sync.php", method="POST", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    with contextlib.redirect_stdout(out):
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        data = r.read()
    c.close()
    return r.status, data


def reload(text):
    write(bpath, text)
    time.sleep(0.15)                    # past refresh_s


def stored():
    """What a blocked request must not change: the times file and the members."""
    p = os.path.join(d, "times.json")
    return (open(p).read() if os.path.exists(p) else None), dict(times.members)


# no file: served as before
assert post(request(A, [(10, 500.0, 60000)]))[0] == 200
assert post(request(B))[0] == 200
ka = server.player_key(blob.unwrap(request(A))[0], key)
kb = server.player_key(blob.unwrap(request(B))[0], key)
ma, mb = times.members[ka], times.members[kb]
assert ma != mb

# member rule: 403, nothing stored; the other player is still answered
reload(f"member {ma}   # test\n")
before = stored()
assert post(request(A, [(10, 500.0, 50000)]))[0] == 403
assert stored() == before, "a blocked member's result was stored"
assert post(request(B))[0] == 200
assert f"blocked (member {ma}) -> 403" in out.getvalue(), out.getvalue()

# ghost upload from a blocked member's slot: 403, no file kept
gkey, _url = ghosts.new_slot(ka, ma, "localhost")
status, _ = post(make_ghost(), "/ghost/" + gkey, "PUT")
assert status == 403 and not ghosts.slots[gkey]["put"], status
assert not os.path.exists(ghosts.upload_path(gkey))
gkey_b, _url = ghosts.new_slot(kb, mb, "localhost")
assert post(make_ghost(), "/ghost/" + gkey_b, "PUT")[0] == 200, "other player's ghost"

# unblocked without a restart
reload("# nobody\n")
assert post(request(A))[0] == 200

# ip rule (everything from 127.0.0.1, /time included); no member for a new player
reload("ip 127.0.0.0/8\n")
before = stored()
assert post(request("3333333333333333", [(10, 500.0, 40000)]))[0] == 403
assert post(b"", "/time", "GET")[0] == 403
assert stored() == before, "a blocked address got a member or a time"
assert "blocked (ip 127.0.0.0/8) -> 403" in out.getvalue(), out.getvalue()

# behind the proxy: the forwarded address counts, not 127.0.0.1
reload("ip 203.0.113.0/24\n")
assert post(request(A), headers={"CF-Connecting-IP": "203.0.113.5"})[0] == 403
assert post(request(A), headers={"X-Forwarded-For": "203.0.113.9, 10.0.0.1"})[0] == 403
assert post(request(A), headers={"CF-Connecting-IP": "198.51.100.1"})[0] == 200
assert post(request(A))[0] == 200, "127.0.0.1 itself is not in the rule"

# friends site: login and API
reload(f"member {ma}\n")
now = time.time()
code, extra, _data, info = server.web_answer("GET", server.WEB_PREFIX + "login",
                                             {"m": [str(ma)], "c": ["x"]}, {}, b"", "9.9.9.9",
                                             times, friends, now, blocklist=bl)
assert code == 302 and "login=failed" in extra["Location"] and info.endswith("blocked"), info
token_a, token_b = friends.new_session(ka, now), friends.new_session(kb, now)
code, _e, data, info = server.web_answer("GET", server.WEB_PREFIX + "api/me", {},
                                         {"Cookie": f"{server.COOKIE}={token_a}"}, b"", "9.9.9.9",
                                         times, friends, now, blocklist=bl)
assert code == 403 and data == {"error": "blocked"}, (code, data)
code, _e, data, _i = server.web_answer("GET", server.WEB_PREFIX + "api/me", {},
                                       {"Cookie": f"{server.COOKIE}={token_b}"}, b"", "9.9.9.9",
                                       times, friends, now, blocklist=bl)
assert code == 200 and data["member"] == mb, (code, data)
code, _e, data, _i = server.web_answer("GET", server.WEB_PREFIX + "api/me", {},
                                       {"Cookie": f"{server.COOKIE}={token_a}"}, b"", "9.9.9.9",
                                       times, friends, now)
assert code == 200, "no blocklist: unchanged"

# v1.5 (#1310): MP-only rules are ignored by CC
times.blocklist = bl                    # as main() wires it (v5.80 hiding)
assert times.member_banned(ma) == "blocklist", "a plain member rule still hides (#607)"
reload(f"mp member {ma}   # MP only\nmp ip 127.0.0.0/8\n")
mark = len(out.getvalue())
assert post(request(A, [(11, 500.0, 45000)]))[0] == 200, "mp member: CC sync served"
assert "stored 1 new best time(s)" in out.getvalue()[mark:], "mp member: the result is stored"
assert post(b"", "/time", "GET")[0] == 200, "mp ip: CC /time served"
gkey, _url = ghosts.new_slot(ka, ma, "localhost")
assert post(make_ghost(), "/ghost/" + gkey, "PUT")[0] == 200, "mp member: ghost kept"
assert times.member_banned(ma) is None, "mp rules don't hide times or ghosts (#607)"
code, _e, data, _i = server.web_answer("GET", server.WEB_PREFIX + "api/me", {},
                                       {"Cookie": f"{server.COOKIE}={token_a}"}, b"", "9.9.9.9",
                                       times, friends, now, blocklist=bl)
assert code == 200, "mp member: the site is served"
assert f"blocked (mp member" not in out.getvalue() and "blocked (mp ip" not in out.getvalue()
assert any("0 member(s), 0 ip rule(s), 2 mp-only rule(s)" in m for m in logs), logs
# mixed file: only the plain rule refuses
reload(f"member {mb}\nmp member {ma}\n")
assert post(request(A))[0] == 200 and post(request(B))[0] == 403
assert times.member_banned(ma) is None and times.member_banned(mb) == "blocklist"
assert any("1 member(s), 0 ip rule(s), 1 mp-only rule(s)" in m for m in logs), logs
times.blocklist = None

httpd.shutdown()
assert json.dumps(logs)                 # the reloads were logged
assert any("reloaded blocklist" in m for m in logs), logs
print("rr3_cc_blocklist_test: all OK")
