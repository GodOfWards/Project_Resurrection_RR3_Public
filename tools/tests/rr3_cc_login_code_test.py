#!/usr/bin/env python3
"""Checks the site login with a one-time code in tools/rr3_cc_server.py
v5.96 (issue #345 B; v6.91, #1316) with made-up requests (no game):
- POST /prr/api/login-code/request {"member"}: needs POST and X-PRR: 1; a bad
  member is 400; every other request (known, unknown, blocked, over a
  limit) gets the same 200 answer;
- the code: CODE_LEN signs of CODE_ALPHABET (no look-alikes), shown
  XXXX-XXXX; the check compares a keyed hash;
- the popup: the member's 10748 carries it (id 0x60000000+, type 2,
  flag_a0 1, title "PRR login code: XXXX-XXXX", text with the member id
  and "until HH:MM UTC", start = request, end = expiry); v6.91: every later
  10748 offers it again under the same id (log "(again)") until the code
  is used, dropped or expires; other members get nothing; it merges with
  the OMP invite popups; never after expiry;
- POST /prr/api/login-code/check {"member", "code"}: right code (any case,
  with or without the dash) = 200, a 30-day cookie with Max-Age; it works
  once; after 15 min it is refused; a code for another member is refused;
- limits: one pending code per member (a second request makes none, but
  v6.91 gives the same code's popup a new id, "popup re-armed"; a request
  over the member limit doesn't); 3
  requests per member per 24 h; 5 per IP per hour (across members);
- wrong codes: 5 from one IP lock that IP for 15 min (429, even with the
  right code), other IPs still work; 5 wrong tries from many IPs drop the
  member's pending code; the code is never in the log line;
- sessions (v5.96): kept as sha256 of the token in --web-sessions (mode
  0600, the token itself never written); a new Friends reads them back (a
  restart keeps the login); the in-game login stays 12 h, a code login
  30 days; logout-all ends both; broken or ended entries are dropped;
- the cap (v6.83, #1279): past SESSIONS_PER_PLAYER the oldest in-game
  login ends first, a code login only when no in-game one is left.

Usage: python3 tools/tests/rr3_cc_login_code_test.py
"""
import json
import os
import stat
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_server as server  # noqa: E402

T0 = 1_800_000_000.0
KA, KB, KC = "a" * 16, "b" * 16, "c" * 16
MA, MB, MC = 1000, 1001, 2001
fails = 0


def check(what, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + what)
    fails += not ok


class StubTimes:
    def __init__(self):
        self.by_member = {MA: KA, MB: KB, MC: KC}
        self.members = {v: k for k, v in self.by_member.items()}

    def display_name(self, key):
        return "Player " + key[:1]

    def name_taken(self, key):
        return None

    def data_key(self, key):            # CC v6.56 (#1098): no link groups here
        return key

    def data_member(self, member):
        return member


class StubBlocklist:
    def member(self, m):
        return m == MC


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


tmp = tempfile.mkdtemp()
SESS = os.path.join(tmp, "data", "sessions.json")
times = StubTimes()
friends = server.Friends(sessions_path=SESS)
server.OMP_INVITES[0] = server.OmpInvites()


def web(method, path, body=None, now=T0, ip="9.9.9.9", xprr=True, cookie=None):
    h = {}
    if xprr:
        h["X-PRR"] = "1"
    if cookie:
        h["Cookie"] = f"{server.COOKIE}={cookie}"
    raw = json.dumps(body).encode() if body is not None else b""
    return server.web_answer(method, path, {}, h, raw, ip, times, friends, now, blocklist=StubBlocklist())


def req(member, now=T0, ip="9.9.9.9"):
    return web("POST", "/prr/api/login-code/request", {"member": member}, now, ip)


def chk(member, code, now=T0, ip="9.9.9.9"):
    return web("POST", "/prr/api/login-code/check", {"member": member, "code": code}, now, ip)


def popup(member, now):
    """The member's 10748 answer -> (code or None, item or None)."""
    r, info = server.news_room_reply(member, 0, False, friends, lambda m: "x", now)
    if r is None:
        return None, None, info
    _cats, items = read_news(r)
    its = [it for it in items if it["id"] >= server.CODE_NEWS_BASE]
    if not its:
        return None, None, info
    title = its[0]["strings"][3]
    return title.split(": ", 1)[1].replace("-", ""), its[0], info


def reset():
    friends.codes = server.LoginCodes()


# --- request answers ------------------------------------------------------------
same = server.CODE_REQUEST_ANSWER
st, _h, d, info = req(MA)
check("request: known member 200, the common answer", st == 200 and d == same)
st2, _h, d2, _i = req(4242, ip="8.8.8.8")
check("request: unknown member gets the same answer", st2 == 200 and d2 == same)
st3, _h, d3, _i = req(MC, ip="8.8.8.8")
check("request: blocked member gets the same answer, no code", st3 == 200 and d3 == same
      and MC not in friends.codes.pending)
check("request: GET is 405", web("GET", "/prr/api/login-code/request")[0] == 405)
check("request: no X-PRR is 403", web("POST", "/prr/api/login-code/request", {"member": MA}, xprr=False)[0] == 403)
check("request: bad member is 400", req("abc")[0] == 400 and req(True)[0] == 400 and req(-1)[0] == 400)
check("request: member as a digit string works", req(str(MB), ip="7.7.7.7")[0] == 200
      and MB in friends.codes.pending)

# --- popup: once, right member, layout ---------------------------------------------
code, it, info = popup(MA, T0 + 5)
check("popup: code has CODE_LEN signs from the alphabet",
      code is not None and len(code) == server.CODE_LEN and all(c in server.CODE_ALPHABET for c in code))
check("popup: alphabet has no look-alikes", not set("IL01O") & set(server.CODE_ALPHABET)
      and len(server.CODE_ALPHABET) == 31)
check("popup: layout (type 2, flag_a0 1, id base+, start/end)",
      it["type"] == 2 and it["flag_a0"] == 1 and it["id"] > server.CODE_NEWS_BASE
      and it["start"] == int(T0) and it["end"] == int(T0) + server.CODE_TTL_S)
check("popup: title shows XXXX-XXXX", it["strings"][3] == f"PRR login code: {code[:4]}-{code[4:]}")
check("popup: text has member id, expiry, host",
      it["strings"][4].startswith(f"Member ID {MA}. Valid until ") and " UTC, once." in it["strings"][4]
      and server.SITE_HOST[0] in it["strings"][4])
check("popup: info has no code", code not in info and code[:4] not in info)
check("popup: first offer logs 'login code popup'", info == "login code popup")
code2, it2, info2 = popup(MA, T0 + 10)
check("popup: offered again at the next 10748, same code and id (v6.91)",
      code2 == code and it2["id"] == it["id"] and it2["strings"] == it["strings"])
check("popup: a later offer logs '(again)', no code", info2 == "login code popup (again)"
      and code not in info2 and code[:4] not in info2)
check("popup: still offered near the end", popup(MA, T0 + server.CODE_TTL_S - 1)[1]["id"] == it["id"])
check("popup: other member gets none", popup(MB + 50, T0 + 10)[0] is None)
check("popup: no member gets none", popup(None, T0 + 10)[0] is None)

# --- check: once, case, dash, cookie -------------------------------------------------
st, hdr, d, info = chk(MA, f"{code[:4].lower()}-{code[4:].lower()}", T0 + 60)
cookie = hdr.get("Set-Cookie", "")
check("check: right code (lower case, dash) = 200 ok", st == 200 and d == {"ok": True})
check("check: cookie lasts 30 days", f"Max-Age={30 * 86400}" in cookie and "HttpOnly" in cookie
      and "Secure" in cookie and "SameSite=Lax" in cookie)
check("check: the code is not in the log line", code not in info)
token = cookie.split(";")[0].split("=", 1)[1]
check("check: the cookie logs in", web("GET", "/prr/api/me", cookie=token, now=T0 + 61)[0] == 200)
check("check: works once", chk(MA, code, T0 + 62)[0] == 401)
check("check: no popup once the code is used (v6.91)", popup(MA, T0 + 63)[0] is None
      and MA not in friends.codes.pending)
check("check: 30 days later still logged in", web("GET", "/prr/api/me", cookie=token,
                                                    now=T0 + 30 * 86400 + 50)[0] == 200)
check("check: after 30 days logged out", web("GET", "/prr/api/me", cookie=token,
                                               now=T0 + 30 * 86400 + 70)[0] == 401)

# --- expiry ------------------------------------------------------------------------
reset()
req(MA, T0)
code, _it, _ = popup(MA, T0 + 1)
check("expiry: refused after 15 min", chk(MA, code, T0 + server.CODE_TTL_S + 1)[0] == 401)
reset()
req(MA, T0)
check("expiry: no popup after the code ended", popup(MA, T0 + server.CODE_TTL_S)[0] is None)
reset()
req(MA, T0)
code, _it, _ = popup(MA, T0 + 1)
check("check: code for another member refused", chk(MB, code, T0 + 2)[0] == 401)
check("check: then still right for its member", chk(MA, code, T0 + 3)[0] == 200)

# --- request limits -------------------------------------------------------------------
reset()
req(MA, T0, "1.0.0.1")
first = friends.codes.pending[MA]["hash"]
code, it, _ = popup(MA, T0 + 5)
st, _h, d, info = req(MA, T0 + 10, "1.0.0.2")
check("limit: 1 pending, a second request makes no new code", friends.codes.pending[MA]["hash"] == first)
check("re-arm: same answer, log says re-armed (v6.91)", st == 200 and d == same
      and "already pending (popup re-armed)" in info and code not in info)
code2, it2, info2 = popup(MA, T0 + 11)
check("re-arm: the same code under a new id", code2 == code and it2["id"] != it["id"]
      and it2["id"] > server.CODE_NEWS_BASE and info2 == "login code popup")
check("re-arm: then that id stays", popup(MA, T0 + 12)[1]["id"] == it2["id"])
req(MA, T0 + 20, "1.0.0.3")                          # the member's 3rd request today: re-arms
it3 = popup(MA, T0 + 21)[1]
st, _h, d, info = req(MA, T0 + 30, "1.0.0.4")       # the 4th: over the limit, no re-arm
check("re-arm: not past the member limit", "member limit" in info and d == same
      and popup(MA, T0 + 31)[1]["id"] == it3["id"])
check("re-arm: the code still works once", chk(MA, code, T0 + 40, "1.0.0.5")[0] == 200
      and chk(MA, code, T0 + 41, "1.0.0.5")[0] == 401)
reset()
for i in range(3):          # three requests a day, each after the last one ended
    req(MA, T0 + i * 1000, f"1.0.1.{i}")
    check(f"limit: member request {i + 1} of 3 makes a code", MA in friends.codes.pending)
    friends.codes.pending.pop(MA)
st, _h, d, info = req(MA, T0 + 3000, "1.0.1.9")
check("limit: 4th request in 24 h makes none, same answer", MA not in friends.codes.pending
      and st == 200 and d == same and "member limit" in info)
req(MA, T0 + 86400 + 1, "1.0.1.10")
check("limit: a day later a request works again", MA in friends.codes.pending)
reset()
times.by_member.update({m: f"k{m}" for m in range(2000, 2010)})
for i in range(5):
    req(2000 + i, T0 + i, "5.5.5.5")
st, _h, d, info = req(2005, T0 + 10, "5.5.5.5")
check("limit: 6th request from one IP in an hour makes none, same answer",
      2005 not in friends.codes.pending and st == 200 and d == same and "ip limit" in info)
req(2006, T0 + 10, "5.5.5.6")
check("limit: another IP still works", 2006 in friends.codes.pending)
req(2007, T0 + 3601, "5.5.5.5")
check("limit: an hour later the IP works again", 2007 in friends.codes.pending)

# --- wrong codes ------------------------------------------------------------------------
reset()
req(MA, T0)
code, _it, _ = popup(MA, T0 + 1)
for i in range(server.CODE_IP_FAILS_MAX):
    chk(MB, "AAAA-AAAA", T0 + 2 + i, "6.6.6.6")     # wrong tries against another member, one IP
check("lock: 5 wrong from one IP -> 429 even with the right code", chk(MA, code, T0 + 10, "6.6.6.6")[0] == 429)
check("lock: another IP still works", chk(MA, code, T0 + 11, "6.6.6.7")[0] == 200)
check("lock: ends after 15 min", friends.codes.locked("6.6.6.6", T0 + 6 + server.CODE_IP_LOCK_S) is False)
reset()
req(MA, T0)
code, _it, _ = popup(MA, T0 + 1)
for i in range(server.CODE_MEMBER_FAILS_MAX):
    st, _h, _d, info = chk(MA, "AAAA-AAAA", T0 + 2 + i, f"7.0.0.{i}")
check("member: 5 wrong tries from many IPs drop the pending code", MA not in friends.codes.pending
      and "dropped" in info)
check("member: the right code is refused afterwards", chk(MA, code, T0 + 20, "7.0.0.99")[0] == 401)
check("member: no popup once the code is dropped (v6.91)", popup(MA, T0 + 21)[0] is None)
check("check: garbage code is 401", chk(MA, "x" * 40)[0] == 401)

# --- the popup merges with OMP invites -------------------------------------------------------
reset()
server.OMP_INVITES[0] = type("Inv", (), {"pending": lambda self, m, now: [
    {"room": 7, "owner": MB, "created": int(T0), "expires": int(T0) + 900}] if m == MA else [],
    "offers": lambda self, m, now, poll=False: [(r, 0) for r in self.pending(m, now)]})()     # CC v6.49: first offer
req(MA, T0)
r, info = server.news_room_reply(MA, 0, False, friends, lambda m: "x", T0 + 1)
_cats, items = read_news(r)
check("merge: invite and login code in one 10748", len(items) == 2
      and items[0]["id"] == server.INVITE_NEWS_BASE + 7 and items[1]["id"] > server.CODE_NEWS_BASE)
server.OMP_INVITES[0] = server.OmpInvites()

# --- sessions as hashes, kept over a restart -------------------------------------------
check("sessions: file is private (0600)", stat.S_IMODE(os.stat(SESS).st_mode) == 0o600)
f2 = server.Friends(sessions_path=SESS)
t_game = f2.new_session(KB, T0)
t_code = f2.new_session(KB, T0, server.CODE_SESSION_S)
raw = open(SESS).read()
check("sessions: tokens are not in the file", t_game not in raw and t_code not in raw)
check("sessions: hashes are", server.Friends.token_hash(t_code) in raw)
f3 = server.Friends(sessions_path=SESS)          # a restart
check("sessions: restart keeps the login", f3.session(t_code, T0 + 100) == KB
      and f3.session(t_game, T0 + 100) == KB)
check("sessions: in-game login still 12 h", f3.session(t_game, T0 + server.SESSION_S + 1) is None)
check("sessions: code login 30 days", f3.session(t_code, T0 + 29 * 86400) == KB)
f3.end_sessions(KB)
check("sessions: logout-all ends every session, also in the file",
      f3.session(t_code, T0 + 100) is None
      and all(v[0] != KB for v in server.Friends(sessions_path=SESS).sessions.values()))

# --- the cap: in-game logins go before code logins (v6.83, #1279) ----------------------
f4 = server.Friends(sessions_path=SESS)
t_pc = f4.new_session(KB, T0, server.CODE_SESSION_S)            # oldest: phone browser / PC
games = [f4.new_session(KB, T0 + 1 + i) for i in range(server.SESSIONS_PER_PLAYER + 1)]
mine = [h for h, v in f4.sessions.items() if v[0] == KB]
check("cap: never more than SESSIONS_PER_PLAYER", len(mine) == server.SESSIONS_PER_PLAYER)
check("cap: 11 in-game logins leave the code login", f4.session(t_pc, T0 + 100) == KB)
check("cap: the oldest in-game logins ended", f4.session(games[0], T0 + 100) is None
      and f4.session(games[1], T0 + 100) is None and f4.session(games[-1], T0 + 100) == KB)
f4.end_sessions(KB)
codes = [f4.new_session(KB, T0 + i, server.CODE_SESSION_S) for i in range(server.SESSIONS_PER_PLAYER)]
g = f4.new_session(KB, T0 + 50)
check("cap: only code logins left, the oldest one ends", f4.session(codes[0], T0 + 100) is None
      and f4.session(codes[1], T0 + 100) == KB and f4.session(g, T0 + 100) == KB)
f4.end_sessions(KB)

json.dump({"zz": ["k", 1, 2], "a" * 64: ["k", T0, 10], "b" * 64: "x", "c" * 64: ["k", T0, 100]},
          open(SESS, "w"))
check("sessions: broken and ended entries dropped on load",
      list(server.Friends.load_sessions(SESS, T0 + 50)) == ["c" * 64])

print("FAIL" if fails else "all ok")
sys.exit(1 if fails else 0)
