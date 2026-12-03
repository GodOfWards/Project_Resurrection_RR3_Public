#!/usr/bin/env python3
"""Checks the friends part of tools/rr3_cc_server.py v5.16-v6.63 (issues #163,
#218, #278, #423, #759, #1132; analysis/friends.md, analysis/social-login.md) with made-up
requests (no game), plus the 10472 Tom's b52 phone really sent:
- 10419 (friends' results per event): the request Tom's phones sent on
  2026-10-22 gets u32 1, event 18130, 0 rows (the layout the reader
  0x1353138 reads); several events get one entry each, in order; a request
  too short to read gets a count of 0; since v5.16 each event carries the
  asking player's friends' stored times (rank +0x84, lap ms +0x88), never a
  non-friend's;
- 10556 (social friends): u32 1, then each friend's member id with one
  social id "prr:<member>";
- 10472 (friends' details, v5.53, #278): a player's own request (ids,
  26 stats since v5.54, cars, second list) is kept and sent to their friends
  only: name, member, "prr:<member>", seconds since, 27 stats (words 1-24,
  the friend's number of friends, words 25-26; v5.54), lists; the real b52
  request is read; the old 27-stat layout is refused; a
  friend with nothing stored (or shadowed) without stats; no friends = an
  empty list; malformed requests (short, left over bytes, too many or too
  long ids, too many cars, a list length that doesn't match) are not
  stored but still answered; unknown car ids dropped; bad entries are
  dropped when the file is read;
- v6.10 (#759): the details file is not written on a change but by
  save_details, at most every DETAILS_WRITE_S and only after a change;
  force (the stop) writes at once; compact JSON, same structure, mode
  0644, read back by a new Friends (a clean restart loses nothing); the
  copy is taken under the lock and the write runs outside it; a failed
  write keeps the details marked; SIGTERM ends serve_forever as Ctrl+C
  does; the writer thread saves on its own;
- the player secret ("rrsecret:" + 64 hex in the header): the first one is
  kept, a different or malformed one later is ignored, the file is mode 0600;
- v5.54 (#423): a different secret later is remembered and logged once
  per run; a login code made with it is "wrong code (phone's secret
  changed ...)", redirects with &reason=secret-changed and files a reset
  request (private file); approving it with --secret-resets keeps that
  secret at once; without a request the reset works as before;
- v6.01 (#710): the Admin tab's reset list (GET /prr/api/admin/resets, admins
  only): name, first seen, asked, whether the phone still sends the new
  secret, the latest proof of it, when the kept secret last came in, and
  warnings; never the IP or a secret. POST approve keeps the requested
  secret (as --secret-resets does), reject drops the request; X-PRR,
  admins only, bad bodies 400, no request 409;
- v6.74 (#1210): POST approve with "members" approves every listed request
  without a warning and skips the rest (warning, no request, member moved);
  no bulk reject;
- v6.63 (#1132 D): a login with no secret on the server redirects with
  &reason=no-secret; the reset list warns when the new secret's proof
  passed except for the unlocked bootloader;
- v6.67 (#1109 §8.4): /prr/login's &next=rooms (prr-login@v5) redirects to
  /prr/#rooms (a good login, the same tap while logged in) or
  /prr/?login=failed#rooms; any other next is ignored;
- the login code: HMAC-SHA256(secret, b"login" + u32 member + u64 period)[:16]
  as hex; the current minute and one on each side work, two away don't; a
  code works once; 5 wrong codes lock the player for 15 minutes; 20 per IP;
- the website API (/prr/login, /prr/api/...): cookie, redirects, X-PRR on
  POST, request / accept / reject / cancel / remove, search, the daily
  request cap and the friends cap, logout and logout-all, 12 h sessions;
- one real HTTP round trip: the login redirect and cookie, the security
  headers, and nothing under /prr/ saved with --save;
- v5.44 (#359): every /prr/ response (login, API, a 404, a refused body)
  has frame-ancestors 'none' and X-Frame-Options DENY; /time has neither.

Usage: python3 tools/tests/rr3_cc_friends_test.py
"""
import hashlib
import hmac
import http.client
import json
import os
import stat
import struct
import sys
import tempfile
import threading
import time as _time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

A, B, C = "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb", "cccccccccccccccc"
SA, SB = "11" * 32, "22" * 32
# 10419/3654 payload as both phones sent it (2026-10-22, b34, no social log-in)
TOM = bytes.fromhex("01000000 d2460000 00000000 00000000 00000000 00000000 00000000 01000000")
T0 = 1_800_000_000.0                    # a fixed "now"


def request(android_id, *subs, secret=None, name=None):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    if name:
        h += blob.string("rrname:" + name)
    if secret:
        h += blob.string("rrsecret:" + secret)
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, t2, 0, len(p)) + p for t, t2, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def read_string(p, i):
    n = struct.unpack_from("<I", p, i)[0]
    return p[i + 4:i + 4 + n].decode(), i + 4 + n


def read_10419(p):
    """As 0x1353138 reads it: u32 n, per event u32 id, u32 rows, rows in the
    mail row layout. Returns {event: [(name, member, rank, lap_ms)]}."""
    n = struct.unpack_from("<I", p)[0]
    out, i = {}, 4
    for _ in range(n):
        ev, m = struct.unpack_from("<II", p, i)
        i += 8
        rows = []
        for _ in range(m):
            name, i = read_string(p, i)
            member = struct.unpack_from("<I", p, i)[0]
            i += 4
            _s2, i = read_string(p, i)
            _s3, i = read_string(p, i)
            skip = struct.unpack_from("<I", p, i)[0]
            i += 4 + skip
            _s4, i = read_string(p, i)
            ints = struct.unpack_from("<7I", p, i)
            i += 28 + 16                    # 7 u32, 4 f32
            assert struct.unpack_from("<I", p, i)[0] in (0, 1)
            i += 4
            rows.append((name, member, ints[5], ints[6]))
        out[ev] = rows
    assert i == len(p), (i, len(p))
    return out


def read_10556(p):
    ok = struct.unpack_from("<I", p)[0]
    assert ok == 1
    i, out = 4, []
    while i < len(p):
        member, n = struct.unpack_from("<II", p, i)
        i += 8
        ids = []
        for _ in range(n):
            t = struct.unpack_from("<I", p, i)[0]
            s, i = read_string(p, i + 4)
            ids.append((t, s))
        out.append((member, ids))
    return out


def code(secret, member, t):
    msg = b"login" + struct.pack("<IQ", member, int(t // 60))
    return hmac.new(bytes.fromhex(secret), msg, hashlib.sha256).digest()[:16].hex()


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"))
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))

# --- 10419 without friends (as v5.7) -------------------------------------
assert read_10419(server.friends_reply(TOM)[0]) == {18130: []}
many = blob.u32(3, 3639, 0, 3702, 0, 65351, 0) + blob.u32(0, 0, 0, 0, 1)
assert list(read_10419(server.friends_reply(many)[0])) == [3639, 3702, 65351]
r, info = server.friends_reply(b"\x01\x00")
assert r == blob.u32(0) and "not read" in info, (r, info)

# --- secrets from the header ---------------------------------------------
reply, info = server.answer_for(request(A, (10419, 3654, TOM), (10459, 1603, blob.u32(0)),
                                        secret=SA, name="Alice"), times, friends=friends)
assert "player secret kept" in info, info
ka = server.player_key(blob.unwrap(request(A))[0], key)
assert friends.secrets[ka] == SA
assert stat.S_IMODE(os.stat(os.path.join(d, "secrets.json")).st_mode) == 0o600
server.answer_for(request(A, (10459, 1603, blob.u32(0)), secret="33" * 32, name="Alice"), times,
                  friends=friends)
assert friends.secrets[ka] == SA                    # first one wins
assert blob.header(blob.unwrap(request(A, secret="XY" * 32))[0])["secret"] == ""
p = payloads(reply)
assert read_10419(p[0]) == {18130: []}, p[0].hex()
assert p[1] == blob.u32(0), p[1].hex()                     # no mail
server.answer_for(request(B, (10459, 1603, blob.u32(0)), secret=SB, name="Bob"), times, friends=friends)
server.answer_for(request(C, (10459, 1603, blob.u32(0)), name="Carol"), times, friends=friends)   # no secret
kb = server.player_key(blob.unwrap(request(B))[0], key)
kc = server.player_key(blob.unwrap(request(C))[0], key)
ma, mb, mc = times.members[ka], times.members[kb], times.members[kc]

# --- the login code --------------------------------------------------------
assert server.login_code(SA, ma, int(T0 // 60)) == code(SA, ma, T0)
assert friends.check_login(ka, ma, code(SA, ma, T0), "1.1.1.1", T0) == (True, "")
assert friends.check_login(ka, ma, code(SA, ma, T0), "1.1.1.1", T0) == (False, "used code")
for _ in range(server.LOGIN_FAILS_MAX + 1):       # v5.17: a used code is no failed try
    assert friends.check_login(ka, ma, code(SA, ma, T0), "1.1.1.1", T0) == (False, "used code")
assert ka not in friends.fails and "1.1.1.1" not in friends.ip_fails
assert friends.check_login(ka, ma, code(SA, ma, T0 - 60), "1.1.1.1", T0)[0]
assert friends.check_login(ka, ma, code(SA, ma, T0 + 60).upper(), "1.1.1.1", T0)[0]
assert not friends.check_login(ka, ma, code(SA, ma, T0 - 120), "1.1.1.1", T0)[0]
assert not friends.check_login(kb, mb, code(SA, mb, T0), "1.1.1.1", T0)[0]      # A's secret, B's member id
assert friends.check_login(kc, mc, "0" * 32, "1.1.1.1", T0) == (False, "no secret")
friends.fails.clear()
friends.ip_fails.clear()
for _ in range(server.LOGIN_FAILS_MAX):
    assert friends.check_login(kb, mb, "0" * 32, "2.2.2.2", T0)[1] == "wrong code"
assert friends.check_login(kb, mb, code(SB, mb, T0), "2.2.2.2", T0) == (False, "locked")
assert friends.check_login(kb, mb, code(SB, mb, T0 + server.LOGIN_LOCK_S), "2.2.2.2",
                           T0 + server.LOGIN_LOCK_S)[0]                          # lock over
friends.fails.clear()
friends.ip_fails.clear()
for i in range(server.LOGIN_IP_FAILS_MAX):       # one wrong code each for many players, one IP
    friends.check_login(f"h:x{i}", 5000 + i, "0" * 32, "3.3.3.3", T0 + i * 100)
assert friends.check_login(kb, mb, code(SB, mb, T0 + 2000), "3.3.3.3",
                           T0 + 2000)[1] == "too many tries from this address"
friends.fails.clear()
friends.ip_fails.clear()


# --- the website API ---------------------------------------------------------
def web(method, path, cookie=None, body=b"", xprr=True, now=T0, ip="9.9.9.9"):
    u = path.split("?")
    q = {k: [v] for k, v in (kv.split("=", 1) for kv in u[1].split("&"))} if len(u) > 1 else {}
    h = {}
    if cookie:
        h["Cookie"] = f"prr_session={cookie}"
    if xprr:
        h["X-PRR"] = "1"
    return server.web_answer(method, u[0], q, h, body, ip, times, friends, now)


def login(secret, member, now=T0):
    st, hdr, _d, info = web("GET", f"/prr/login?v=1&m={member}&c={code(secret, member, now)}", now=now)
    assert st == 302 and hdr["Location"] == "/prr/", (st, hdr, info)
    c = hdr["Set-Cookie"]
    assert "Path=/prr/" in c and "Secure" in c and "HttpOnly" in c and "SameSite=Lax" in c, c
    return c.split(";")[0].split("=", 1)[1]


st, hdr, _d, _i = web("GET", f"/prr/login?v=1&m={ma}&c={'0' * 32}")
assert st == 302 and hdr["Location"] == "/prr/?login=failed" and "Set-Cookie" not in hdr
st, hdr, _d, _i = web("GET", "/prr/login?v=1&m=999999&c=" + "0" * 32)
assert st == 302 and hdr["Location"] == "/prr/?login=failed"
friends.fails.clear()
friends.ip_fails.clear()
assert web("GET", "/prr/api/me")[0] == 401
ca = login(SA, ma, T0 + 600)
# v5.17: the same tap again (same code) while logged in goes to /prr/, no cookie,
# no failed try; without the cookie, or with another player's, the failed page
again = f"/prr/login?v=1&m={ma}&c={code(SA, ma, T0 + 600)}"
st, hdr, _d, info = web("GET", again, cookie=ca, now=T0 + 610)
assert st == 302 and hdr["Location"] == "/prr/" and "Set-Cookie" not in hdr, (st, hdr, info)
assert "already logged in" in info
assert web("GET", again, now=T0 + 610)[1]["Location"] == "/prr/?login=failed"
assert ka not in friends.fails
cb = login(SB, mb, T0 + 600)
assert web("GET", again, cookie=cb, now=T0 + 610)[1]["Location"] == "/prr/?login=failed"
# v6.67 (#1109 §8.4): prr-login@v5's &next=rooms adds #rooms to each redirect; any other next is ignored
st, hdr, _d, info = web("GET", again + "&next=rooms", cookie=ca, now=T0 + 610)
assert st == 302 and hdr["Location"] == "/prr/#rooms" and "already logged in" in info, (hdr, info)
assert web("GET", again + "&next=rooms", cookie=cb, now=T0 + 610)[1]["Location"] == "/prr/?login=failed#rooms"
assert web("GET", again + "&next=https://evil.example/", cookie=ca, now=T0 + 610)[1]["Location"] == "/prr/"
assert web("GET", again + "&next=friends", cookie=ca, now=T0 + 610)[1]["Location"] == "/prr/"
friends.fails.clear()
friends.ip_fails.clear()
st, hdr, _d, info = web("GET", f"/prr/login?v=1&m={mb}&c={code(SB, mb, T0 + 780)}&next=rooms", now=T0 + 780)
assert st == 302 and hdr["Location"] == "/prr/#rooms" and "Set-Cookie" in hdr, (hdr, info)
assert web("GET", "/prr/api/me", ca, now=T0 + 600)[2] == {"member": ma, "name": "Alice"}
bob_name = times.usernames.get(kb, "")                 # v5.74 (#178): a held name shows name_taken
times.set_username(kb, "alice")
assert web("GET", "/prr/api/me", cb, now=T0 + 600)[2] == {"member": mb, "name": "alice (2)", "name_taken": "alice"}
times.set_username(kb, bob_name)
assert web("GET", "/prr/api/search?q=b", ca, now=T0 + 600)[2] == {"results": []}       # too short
assert web("GET", "/prr/api/search?q=BO", ca, now=T0 + 600)[2] == {"results": [{"member": mb, "name": "Bob"}]}
assert web("POST", "/prr/api/request", ca, json.dumps({"member": mb}).encode(), xprr=False,
           now=T0 + 600)[0] == 403
assert web("POST", "/prr/api/request", ca, json.dumps({"member": ma}).encode(), now=T0 + 600)[0] == 409
assert web("POST", "/prr/api/request", ca, b"nonsense", now=T0 + 600)[0] == 400
assert web("POST", "/prr/api/request", ca, json.dumps({"member": mb}).encode(), now=T0 + 600)[0] == 200
assert web("POST", "/prr/api/request", ca, json.dumps({"member": mb}).encode(), now=T0 + 600)[2] == {
    "error": "already sent"}
fb = web("GET", "/prr/api/friends", cb, now=T0 + 600)[2]
assert [c["member"] for c in fb["incoming"]] == [ma] and fb["outgoing"] == [] and fb["friends"] == []
assert web("POST", "/prr/api/reject", cb, json.dumps({"member": ma}).encode(), now=T0 + 600)[0] == 200
assert web("GET", "/prr/api/friends", ca, now=T0 + 600)[2]["outgoing"] == []
web("POST", "/prr/api/request", ca, json.dumps({"member": mb}).encode(), now=T0 + 600)
assert web("POST", "/prr/api/cancel", ca, json.dumps({"member": mb}).encode(), now=T0 + 600)[0] == 200
web("POST", "/prr/api/request", ca, json.dumps({"member": mb}).encode(), now=T0 + 600)
# B asking A back accepts A's request
assert web("POST", "/prr/api/request", cb, json.dumps({"member": ma}).encode(), now=T0 + 600)[0] == 200
assert friends.are_friends(ka, kb) and not friends.requests
assert [c["name"] for c in web("GET", "/prr/api/friends", ca, now=T0 + 600)[2]["friends"]] == ["Bob"]
assert web("GET", "/prr/api/search?q=bo", ca, now=T0 + 600)[2] == {"results": []}       # friends not listed
saved = json.load(open(os.path.join(d, "friends.json")))
assert len(saved["friends"]) == 1 and saved["requests"] == []

# --- 10419 rows and 10556 for friends -----------------------------------------
for k, ms in ((ka, 61000), (kb, 60000), (kc, 59000)):
    times.data.setdefault("3639", {})[k] = dict(name="", time_ms=ms, car=201, pr=80.0, date="2026-10-28")
reply, info = server.answer_for(request(B, (10419, 3654, blob.u32(1, 3639, 0) + blob.u32(0, 0, 0, 0, 1)),
                                        (10556, 4776, blob.u32(0)), name="Bob"), times, friends=friends)
p = payloads(reply)
assert read_10419(p[0]) == {3639: [("Alice", ma, 0, 61000)]}, read_10419(p[0])   # Carol is no friend
assert read_10556(p[1]) == [(ma, [(0, f"prr:{ma}")])], read_10556(p[1])
reply, _ = server.answer_for(request(C, (10556, 4776, blob.u32(0)), name="Carol"), times, friends=friends)
assert read_10556(payloads(reply)[0]) == []

# --- 10486 friends tab (v5.26): layout of reader 0xce2510 ---------------------------
def read_10486(p):
    n, i, rows = struct.unpack_from("<I", p)[0], 4, []
    for _ in range(n):
        name, i = read_string(p, i)
        member = struct.unpack_from("<I", p, i)[0]
        s2, i = read_string(p, i + 4)
        s3, i = read_string(p, i)
        skip = struct.unpack_from("<I", p, i)[0]
        s4, i = read_string(p, i + 4 + skip)
        rank, ms, car = struct.unpack_from("<3I", p, i)
        pr = struct.unpack_from("<f", p, i + 12)[0]
        s6, i = read_string(p, i + 16)
        i80 = struct.unpack_from("<I", p, i)[0]
        tag, i = read_string(p, i + 4)
        rows.append((name, member, rank, ms, car, round(pr, 1), tag))
    assert i == len(p), (i, len(p))
    return rows


board = blob.u32(0, 1, 3639) + blob.u32(0, 0, 0, 0, 1)
reply, info = server.answer_for(request(B, (10486, 5040, board), name="Bob"), times, friends=friends)
assert "friends board on event 3639: sent 1" in info, info
assert read_10486(payloads(reply)[0]) == [("Alice", ma, 0, 61000, 201, 80.0, "PRR")]   # not Bob, not Carol
reply, info = server.answer_for(request(C, (10486, 5040, board), name="Carol"), times, friends=friends)
assert payloads(reply)[0] == blob.u32(0), info                                        # no friends
reply, info = server.answer_for(request(B, (10486, 5040, blob.u32(0, 0)), name="Bob"), times, friends=friends)
assert payloads(reply)[0] == blob.u32(0), info                                        # no event

# --- 10472 friends' details (v5.53, #278): layout of callback 0x1354694 -----------
def ids_list(ids):
    return blob.u32(len(ids)) + b"".join(blob.string(i) for i in ids)


def req_10472(stats, cars, list2=(), gc=(), fb=(), gp=(), cars0=0, list2_0=0, page=0, extra=b""):
    """As writer 0x1350ca4 builds it (analysis/social-login.md 9.2)."""
    cb_ = blob.u32(cars0, len(cars), *cars)
    l2 = blob.u32(list2_0, len(list2), *list2)
    inner = (ids_list(gc) + ids_list(fb) + blob.u32(0) + ids_list(gp) + blob.u32(*stats)
             + blob.u32(len(cb_)) + cb_ + blob.u32(len(l2)) + l2 + extra)
    return blob.u32(page, len(inner)) + inner


def read_10472(p):
    first, more, n = struct.unpack_from("<3I", p)
    assert first == 0 and more == 0
    i, out = 12, []
    for _ in range(n):
        name, i = read_string(p, i)
        member = struct.unpack_from("<I", p, i)[0]
        gc, i = read_string(p, i + 4)
        fb, i = read_string(p, i)
        skip = struct.unpack_from("<I", p, i)[0]
        assert skip == 0
        gp, i = read_string(p, i + 4)
        team = struct.unpack_from("<I", p, i)[0]
        s70, i = read_string(p, i + 4)
        s88, i = read_string(p, i)
        sa0, i = read_string(p, i)
        b8, ok = struct.unpack_from("<2I", p, i)
        i += 8
        assert (gc, gp, team, s70, s88, sa0, b8) == ("", "", 0, "", "", "", 0)
        assert fb == f"prr:{member}" and ok in (0, 1)
        rec = dict(name=name, member=member)
        if ok:
            ago = struct.unpack_from("<I", p, i)[0]
            stats = list(struct.unpack_from("<27I", p, i + 4))
            i += 4 + 27 * 4
            lists = []
            for _ in range(2):
                m, head, k = struct.unpack_from("<3I", p, i)
                assert m == 8 + 4 * k
                lists.append((head, list(struct.unpack_from(f"<{k}I", p, i + 12))))
                i += 4 + m
            rec.update(ago=ago, stats=stats, cars=lists[0], list2=lists[1])
        out.append(rec)
    assert i == len(p), (i, len(p))
    return out


SA_STATS, SB_STATS = list(range(1, 27)), [7] * 26


def sent_stats(stats, friends_count):
    """The reply's 27 stats from a request's 26 (v5.54, analysis/social-login.md 9.9)."""
    return stats[:24] + [friends_count] + stats[24:]


# the 10472 Tom's b52 phone sent on 2026-11-06 (member 1000; no ids in it)
B52 = bytes.fromhex("""
00 00 00 00 98 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 6d 8f 0e 00 00 00 00 00
00 00 00 00 00 00 00 00 03 00 00 00 00 00 00 00
39 6c 00 00 dc 05 00 00 00 00 00 00 60 01 00 00
60 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00
e8 03 00 00 b9 86 06 00 03 00 00 00 01 00 00 00
0f 00 00 00 03 00 00 00 00 00 00 00 0b 00 00 00
6b 20 00 00 01 00 00 00 00 00 00 00 11 c1 1e 00
0c 00 00 00 00 00 00 00 01 00 00 00 60 01 00 00
0c 00 00 00 00 00 00 00 01 00 00 00 6e 02 00 00""")
assert len(B52) == 160
dd, why = server.details_request(B52)
assert why is None, why
assert dd["stats"] == [954221, 0, 0, 0, 3, 0, 27705, 1500, 0, 352, 352, 0, 0, 0, 1000, 427705, 3, 1, 15,
                       3, 0, 11, 8299, 1, 0, 2015505], dd
assert (dd["cars0"], dd["cars"], dd["list2_0"], dd["list2"]) == (0, [352], 0, [622]), dd
assert friends.are_friends(ka, kb) and not friends.are_friends(ka, kc)
friends.details.clear()
# Carol: no friends -> an empty list (the phone clears its records); her values are kept
reply, info = server.answer_for(request(C, (10472, 6146, req_10472([3] * 26, [5])), name="Carol"),
                                times, friends=friends)
assert payloads(reply)[0] == blob.u32(0, 0, 0) and "sent 0" in info, info
assert friends.details[kc]["cars"] == [5]
# Bob before Alice sent anything: Alice without stats
reply, info = server.answer_for(request(B, (10472, 6146, req_10472(SB_STATS, [201])), name="Bob"),
                                times, friends=friends)
assert read_10472(payloads(reply)[0]) == [dict(name="Alice", member=ma)], info
assert "sent 1 (0 with stats)" in info, info
# Alice (with three Facebook-style ids, as a real Facebook phone would send) gets Bob's values
r = req_10472(SA_STATS, [201, 202, 201], list2=[9, 8], fb=["prr:1", "x" * 128], gp=["g"], cars0=0, list2_0=3)
real = server.time.time
server.time.time = lambda: T0 + 1000
try:
    reply, info = server.answer_for(request(A, (10472, 6146, r), name="Alice"), times, friends=friends)
finally:
    server.time.time = real
assert friends.details[ka]["t"] == int(T0 + 1000)
got = read_10472(payloads(reply)[0])
nb = len(friends.friends_of(kb))
assert nb >= 1
assert [g["name"] for g in got] == ["Bob"] and got[0]["stats"] == sent_stats(SB_STATS, nb), got
assert got[0]["stats"][24] == nb and got[0]["stats"][26] == 7, got
assert got[0]["cars"] == (0, [201]) and got[0]["list2"] == (0, []), got
# Bob now gets Alice's values; Carol (not a friend) is never sent
_r, info = server.friend_details_reply(req_10472(SB_STATS, [201]), kb, times, friends, now=T0 + 1060)
got = read_10472(_r)
assert got == [dict(name="Alice", member=ma, ago=60, stats=sent_stats(SA_STATS, len(friends.friends_of(ka))),
                    cars=(0, [201, 202]), list2=(3, [9, 8]))], got
assert "sent 1 (1 with stats)" in info, info
_r, _ = server.friend_details_reply(req_10472(SB_STATS, [201]), kb, times, friends, now=T0)
assert read_10472(_r)[0]["ago"] == 0                    # a clock step back: never negative
# requests that are not stored (#143 item 5): the reply still goes out, Alice's values stay
before = json.dumps(friends.details[ka], sort_keys=True)
good = req_10472(SA_STATS, [201])
for bad, why in ((good[:-4], "short"), (good + b"\0", "outer length"),
                 (good[:4] + blob.u32(len(good) - 4) + good[8:] + b"\0", "byte left over"),
                 (req_10472(SA_STATS, [201], extra=blob.u32(0)), "left over"),
                 (req_10472(SA_STATS, [201], fb=["x"] * 65), "too many ids"),
                 (req_10472(SA_STATS, [201], fb=["x" * 129]), "id too long"),
                 (req_10472(SA_STATS, list(range(1025))), "too many cars"),
                 (req_10472(SA_STATS[:25], [201]), "25 stats"),
                 (req_10472(SA_STATS + [27], [201]), "27 stats (the v5.53 layout)"),
                 (blob.u32(0), "too short")):
    r, info = server.friend_details_reply(bad, ka, times, friends, now=T0 + 2000)
    assert "request not read" in info and read_10472(r)[0]["name"] == "Bob", (why, info)
    assert json.dumps(friends.details[ka], sort_keys=True) == before, why
# a list whose length does not match its count
bad = bytearray(good)
bad[-12:-8] = struct.pack("<I", 12)
assert server.details_request(bytes(bad))[0] is None
# car ids not in the game's list are dropped
dd, why = server.details_request(req_10472(SA_STATS, [201, 99999, 202]), cars=frozenset({201, 202}))
assert dd["cars"] == [201, 202], (dd, why)
# a shadowed friend is sent without stats
times.shadow_other, times.shadowed = True, {ka}
_r, _ = server.friend_details_reply(good, kb, times, friends, now=T0 + 1060)
assert read_10472(_r) == [dict(name="Alice", member=ma)]
times.shadow_other, times.shadowed = False, set()
# no answer without --friends; an unknown player gets an empty list and is not stored
reply, info = server.answer_for(request(A, (10472, 6146, good), name="Alice"), times, friends=None)
assert reply is None, info
_r, info = server.friend_details_reply(good, "unknown", times, friends)
assert _r == blob.u32(0, 0, 0) and "unknown" not in friends.details
# the file (v6.10, #759): not written on a change, but by save_details at most
# every DETAILS_WRITE_S, and at once with force (the stop); read back; bad
# entries are dropped at start
fd = os.path.join(d, "details.json")
f2 = server.Friends(friends_path=os.path.join(d, "friends.json"), details_path=fd)
f2.details_saved = T0
assert f2.save_details(now=T0 + 1000) is None and not os.path.exists(fd)    # nothing changed: no file
f2.set_details(ka, friends.details[ka] | {}, now=T0)
assert not os.path.exists(fd) and f2.details_dirty     # not written on the change
assert f2.save_details(now=T0 + server.DETAILS_WRITE_S - 1) is None and not os.path.exists(fd)   # too soon
n, size, _secs = f2.save_details(now=T0 + server.DETAILS_WRITE_S)
assert n == 1 and size == os.path.getsize(fd) and not f2.details_dirty
assert stat.S_IMODE(os.stat(fd).st_mode) == 0o644 and not os.path.exists(fd + ".tmp")
text = open(fd).read()
assert "\n" not in text and ", " not in text and json.loads(text) == f2.details    # compact, same structure
mtime = os.stat(fd).st_mtime_ns
vals = {k: v for k, v in f2.details[ka].items() if k != "t"}
f2.set_details(ka, vals, now=T0 + 600)                  # same values: not marked, not rewritten
assert not f2.details_dirty and f2.details[ka]["t"] == int(T0 + 600)
assert f2.save_details(now=T0 + 10_000, force=True) is None and os.stat(fd).st_mtime_ns == mtime
# many changes in one interval: one write, with the newest values
t_last = T0 + server.DETAILS_WRITE_S
for i in range(50):
    f2.set_details(f"k{i}", dict(vals, cars=[201 + i % 2]), now=t_last + 1)
assert f2.save_details(now=t_last + 5) is None and len(json.load(open(fd))) == 1
assert f2.save_details(now=t_last + server.DETAILS_WRITE_S)[0] == 51
# the stop (force) writes at once, even right after a save; a new Friends
# (a clean restart) reads every value back
f2.set_details(ka, dict(vals, cars=[202]), now=t_last + 31)
assert f2.save_details(now=t_last + 31) is None
assert f2.save_details(now=t_last + 31, force=True)[0] == 51
f4 = server.Friends(details_path=fd)
assert f4.details == f2.details and f4.details[ka]["cars"] == [202]
# the copy is taken under the lock, the encode and write run outside it
class SpyLock:
    held = False
    def __enter__(self):
        SpyLock.held = True
    def __exit__(self, *exc):
        SpyLock.held = False
real_write = server.Friends.write
seen = []
server.Friends.write = staticmethod(lambda *a, **k: seen.append(SpyLock.held) or real_write(*a, **k))
f2.set_details(ka, dict(vals, cars=[201]), now=t_last + 40)
assert f2.save_details(SpyLock(), force=True) and seen == [False]
server.Friends.write = staticmethod(real_write)
# a failed write keeps the details marked (tried again), and the file as it was
f2.set_details(ka, dict(vals, cars=[202]), now=t_last + 50)
f2.details_path = os.path.join(d, "no-dir-file", "x")
open(os.path.join(d, "no-dir-file"), "w").close()      # a file where the folder should be
try:
    f2.save_details(force=True)
    raise AssertionError("no OSError")
except OSError:
    pass
assert f2.details_dirty
logged = []
assert server.save_details_logged(f2, None, logged.append, force=True) is None
assert "save failed" in logged[0], logged
f2.details_path = fd
assert server.save_details_logged(f2, None, logged.append, force=True)[0] == 51
assert logged[1].startswith("friend details: saved 51 players (") and logged[1].endswith(" ms (stop)"), logged
assert json.load(open(fd))[ka]["cars"] == [202]
# the writer thread saves on its own (a short interval for the test)
old_s = server.DETAILS_WRITE_S
server.DETAILS_WRITE_S = 0.3
f2.set_details(ka, dict(vals, cars=[201]), now=t_last + 60)
server.start_details_writer(f2, threading.Lock(), logged.append)
for _ in range(100):
    if not f2.details_dirty and json.load(open(fd))[ka]["cars"] == [201]:
        break
    _time.sleep(0.05)
assert json.load(open(fd))[ka]["cars"] == [201] and "saved 51 players" in logged[-1], logged
server.DETAILS_WRITE_S = old_s
# SIGTERM (systemctl stop) ends like Ctrl+C, so main's finally saves
import signal  # noqa: E402
old_h = signal.signal(signal.SIGTERM, server.stop_signal)
try:
    os.kill(os.getpid(), signal.SIGTERM)
    _time.sleep(1)
    raise AssertionError("SIGTERM did not stop")
except KeyboardInterrupt:
    pass
signal.signal(signal.SIGTERM, old_h)
raw = json.load(open(fd))
raw["bad"] = dict(raw[ka], stats=[1] * 27)       # v5.53's count: dropped
raw["worse"] = "x"
json.dump(raw, open(fd, "w"))
f3 = server.Friends(details_path=fd)
assert set(f3.details) == set(f2.details) and "bad" not in f3.details and "worse" not in f3.details

assert web("POST", "/prr/api/remove", cb, json.dumps({"member": ma}).encode(), now=T0 + 600)[0] == 200
assert not friends.are_friends(ka, kb)

# --- caps ---------------------------------------------------------------------
friends.sent.clear()                # A's earlier requests to Bob also counted (anti-spam)
others = []
for i in range(server.REQUESTS_PER_DAY + 1):
    k = f"h:{i:064x}"
    others.append(times.member_id(k))
results = [web("POST", "/prr/api/request", ca, json.dumps({"member": m}).encode(), now=T0 + 700)[0]
           for m in others]
assert results.count(200) == server.REQUESTS_PER_DAY and results[-1] == 409, results
for (a, b) in list(friends.requests):
    friends.requests.pop((a, b))
friends.sent.clear()
for i in range(server.FRIENDS_MAX):
    friends.pairs[frozenset((ka, f"h:f{i:063x}"))] = 0
assert web("POST", "/prr/api/request", ca, json.dumps({"member": mb}).encode(),
           now=T0 + 800)[2]["error"].startswith("at most")
friends.pairs.clear()

# --- sessions -------------------------------------------------------------------
assert web("GET", "/prr/api/me", ca, now=T0 + 600 + server.SESSION_S)[0] == 401      # 12 h over
ca = login(SA, ma, T0 + 900)
ca2 = login(SA, ma, T0 + 960)
assert web("POST", "/prr/api/logout", ca, now=T0 + 1000)[0] == 200
assert web("GET", "/prr/api/me", ca, now=T0 + 1000)[0] == 401
assert web("GET", "/prr/api/me", ca2, now=T0 + 1000)[0] == 200
assert web("POST", "/prr/api/logout-all", ca2, now=T0 + 1000)[0] == 200
assert web("GET", "/prr/api/me", ca2, now=T0 + 1000)[0] == 401

# --- secret reset (v5.25) -----------------------------------------------------------
rpath = os.path.join(d, "resets.txt")
friends.resets_path = rpath
assert friends.apply_resets(times.by_member) == ""                 # no file
open(rpath, "w").close()
assert friends.apply_resets(times.by_member) == ""                 # empty file
cr = login(SA, ma, now=T0 + 2000)
assert web("GET", "/prr/api/me", cr, now=T0 + 2000)[0] == 200
ka = times.by_member[ma]
open(rpath, "w").write(f"# reinstalled\n{ma}\n99999\nabc\n")
info = friends.apply_resets(times.by_member)
assert info == f"secret reset for member(s) {ma}; secret reset: unknown member(s) 99999, abc", info
assert ka not in friends.secrets and ka not in json.load(open(os.path.join(d, "secrets.json")))
assert os.path.getsize(rpath) == 0                                  # file emptied
assert web("GET", "/prr/api/me", cr, now=T0 + 2000)[0] == 401       # sessions ended
assert friends.set_secret(ka, "ab" * 32)                            # new secret kept
assert friends.set_secret(ka, SA) is False                          # and the first one wins again
friends.secrets[ka] = SA                                            # restore for the checks below
friends.resets_path = None

# --- a changed phone secret, reset requests (v5.54, #423 parts 1 and 3) -----------------
NEW = "5e" * 32
qpath = os.path.join(d, "reset-requests.json")
friends.reset_requests_path = qpath
friends.fails.clear()
friends.ip_fails.clear()
friends.candidates.clear()
friends.differs_logged.clear()
assert friends.note_secret(ka, SA) == ""                            # the kept one: nothing
assert friends.note_secret(ka, NEW, now=T0) == "secret differs from the kept one (kept the first)"
assert friends.note_secret(ka, NEW, now=T0 + 5) == ""               # logged once per run
assert friends.candidates[ka] == (NEW, int(T0)) and friends.secrets[ka] == SA
assert friends.note_secret("unknown", NEW) == "" and friends.note_secret(kc, NEW) == ""   # no kept secret
# in a sync: Bob's phone with a new secret is logged, his kept secret stays
_r, info = server.answer_for(request(B, (10459, 1603, blob.u32(0)), secret="6f" * 32, name="Bob"),
                             times, friends=friends)
assert "secret differs from the kept one" in info and friends.secrets[kb] == SB, info
_r, info = server.answer_for(request(B, (10459, 1603, blob.u32(0)), secret=SB, name="Bob"), times, friends=friends)
assert kb not in friends.candidates and "differs" not in info, info   # the kept one again: forgotten
# a random wrong code stays a plain wrong code and files nothing
assert friends.check_login(ka, ma, "0" * 32, "4.4.4.4", T0 + 60) == (False, "wrong code")
assert friends.reset_requests == {}
# a code made with the newer secret: wrong code, says why, files a request
ok, why = friends.check_login(ka, ma, code(NEW, ma, T0 + 60), "4.4.4.4", T0 + 60)
assert not ok and why.startswith("wrong code (phone's secret changed ") and why.endswith("; reset requested)"), why
assert len(friends.fails[ka]) == 2                                  # still counted
req = friends.reset_requests[str(ma)]
assert req == dict(key=ka, secret=NEW, seen=int(T0), asked=int(T0 + 60), ip="4.4.4.4"), req
assert stat.S_IMODE(os.stat(qpath).st_mode) == 0o600 and json.load(open(qpath)) == {str(ma): req}
# through the site: the redirect carries the reason; a later try renews the request
st, hdr, _d, info = web("GET", f"/prr/login?v=1&m={ma}&c={code(NEW, ma, T0 + 120)}", now=T0 + 120, ip="5.5.5.5")
assert st == 302 and hdr["Location"] == "/prr/?login=failed&reason=secret-changed", (hdr, info)
assert "phone's secret changed" in info and "Set-Cookie" not in hdr, info
# v6.63 (#1132 D): no secret on the server yet (Carol) says so in the redirect too
st, hdr, _d, info = web("GET", f"/prr/login?v=1&m={mc}&c={'0' * 32}", now=T0 + 120, ip="5.5.5.6")
assert st == 302 and hdr["Location"] == "/prr/?login=failed&reason=no-secret", (hdr, info)
assert info.endswith(": no secret") and "Set-Cookie" not in hdr, info
assert friends.reset_requests[str(ma)]["asked"] == int(T0 + 120) and friends.reset_requests[str(ma)]["ip"] == "5.5.5.5"
# the file is read back; bad entries are dropped
raw = json.load(open(qpath))
raw["12"] = dict(raw[str(ma)], secret="xyz")
raw["abc"] = raw[str(ma)]
json.dump(raw, open(qpath, "w"))
assert list(server.Friends(reset_requests_path=qpath).reset_requests) == [str(ma)]
json.dump({str(ma): friends.reset_requests[str(ma)]}, open(qpath, "w"))
# the admin approves: the requested secret is kept at once (no race), the request is gone
friends.resets_path = rpath
cr = login(SA, ma, now=T0 + 3000)
open(rpath, "w").write(f"{ma}\n")
info = friends.apply_resets(times.by_member)
assert info == f"secret reset for member(s) {ma} (requested secret kept)", info
assert friends.secrets[ka] == NEW and json.load(open(os.path.join(d, "secrets.json")))[ka] == NEW
assert friends.reset_requests == {} and json.load(open(qpath)) == {}
assert ka not in friends.candidates and ka not in friends.fails
assert web("GET", "/prr/api/me", cr, now=T0 + 3000)[0] == 401       # sessions ended
assert friends.set_secret(ka, "77" * 32) is False and friends.secrets[ka] == NEW   # another phone can't race in
login(NEW, ma, now=T0 + 3100)                                       # the player logs in with the new secret
# without a request the reset works as before (secret dropped, the next one kept)
open(rpath, "w").write(f"{ma}\n")
assert friends.apply_resets(times.by_member) == f"secret reset for member(s) {ma}"
assert ka not in friends.secrets
friends.secrets[ka] = SA                                            # restore for the checks below
friends.resets_path = friends.reset_requests_path = None
friends.fails.clear()
friends.ip_fails.clear()

# --- reset requests on the Admin tab (v6.01, #710) ------------------------------------------
# v6.99 (#1353): the proofs of a newer secret are a plugin's (Friends.reset_proofs): the
# attestation plugin's NewerProofs when rr3_attest.py is here, else a stand-in with its API.
try:
    from rr3_attest import NewerProofs  # noqa: E402
except ImportError:
    class NewerProofs:
        def __init__(self):
            self.newer_proofs = {}

        def note(self, key, ok, reason, now=None):
            self.newer_proofs[key] = dict(t=int(now), ok=bool(ok), reason=reason or "")

        def get(self, key):
            return self.newer_proofs.get(key)

        def forget(self, key):
            self.newer_proofs.pop(key, None)
assert friends.reset_proofs is None
friends.reset_proofs = proofs = NewerProofs()
friends.reset_requests_path = qpath
for dct in (friends.candidates, friends.reset_requests, proofs.newer_proofs, friends.kept_seen):
    dct.clear()
friends.differs_logged.clear()
times.admins = {mb}
ca, cb = login(SA, ma, now=T0 + 4000), login(SB, mb, now=T0 + 4000)
assert friends.note_secret(ka, SA, now=T0 + 4000) == "" and friends.kept_seen[ka] == int(T0 + 4000)
friends.note_secret(ka, NEW, now=T0 + 4100)
assert not friends.check_login(ka, ma, code(NEW, ma, T0 + 4160), "4.4.4.4", T0 + 4160)[0]
assert str(ma) in friends.reset_requests
assert web("GET", "/prr/api/admin/resets", ca, now=T0 + 4200)[0] == 403              # not an admin
st, _h, data, info = web("GET", "/prr/api/admin/resets", cb, now=T0 + 4200)
assert st == 200 and info.endswith("1 reset request(s)"), info
q, = data["requests"]
assert q == dict(member=ma, name="Alice", seen=int(T0 + 4100), asked=int(T0 + 4160), current=True, proof=None,
                 kept_last=int(T0 + 4000), since=friends.started,
                 warn=["no proof of the new secret since CC started"]), q
assert "4.4.4.4" not in json.dumps(data) and NEW not in json.dumps(data) and SA not in json.dumps(data)
# the old secret comes in again: the candidate is forgotten, and the admin is warned
friends.note_secret(ka, SA, now=T0 + 4300)
q, = web("GET", "/prr/api/admin/resets", cb, now=T0 + 4300)[2]["requests"]
assert q["current"] is False and q["kept_last"] == int(T0 + 4300) and q["proof"] is None
assert q["warn"][0].startswith("the old phone (kept secret) still syncs"), q["warn"]
# the new phone again, with a passing proof (from /prr/attest's "newer" match)
friends.note_secret(ka, NEW, now=T0 + 4400)
proofs.note(ka, True, "devel (tee, locked)", now=T0 + 4410)
q, = web("GET", "/prr/api/admin/resets", cb, now=T0 + 4420)[2]["requests"]
assert q["current"] and q["proof"] == dict(t=int(T0 + 4410), ok=True, reason="devel (tee, locked)"), q
assert len(q["warn"]) == 1 and "old phone" in q["warn"][0], q["warn"]
proofs.note(ka, False, "signed by 1f650ec4..", now=T0 + 4420)
q, = web("GET", "/prr/api/admin/resets", cb, now=T0 + 4430)[2]["requests"]
assert q["warn"][1] == "the proof of the new secret failed (signed by 1f650ec4..)", q["warn"]
# v6.63 (#1132 D): passed except for the unlocked bootloader: genuine APK and hardware, id not trusted
proofs.note(ka, True, "devel (tee, unlocked)", now=T0 + 4425)
q, = web("GET", "/prr/api/admin/resets", cb, now=T0 + 4430)[2]["requests"]
assert q["warn"][1] == ("the proof of the new secret passed, except the bootloader is unlocked: the APK and "
                        "hardware are genuine, the Android id can't be trusted"), q["warn"]
proofs.note(ka, False, "signed by 1f650ec4..", now=T0 + 4420)
# POST: X-PRR, admins only, a well-formed body, an open request
ok = json.dumps({"action": "approve", "member": ma}).encode()
assert web("POST", "/prr/api/admin/resets", cb, ok, xprr=False, now=T0 + 4500)[0] == 403
assert web("POST", "/prr/api/admin/resets", ca, ok, now=T0 + 4500)[0] == 403
for bad in (b"{", b'{"action": "ban", "member": 1}', b'{"action": "approve", "member": "1"}',
            b'{"action": "approve", "member": true}'):
    assert web("POST", "/prr/api/admin/resets", cb, bad, now=T0 + 4500)[0] == 400, bad
st, _h, data, info = web("POST", "/prr/api/admin/resets", cb, json.dumps({"action": "approve", "member": mb}).encode(),
                         now=T0 + 4500)
assert st == 409 and data == {"error": "no such request"}, (st, data)
# approve: the requested secret is kept at once, like a --secret-resets line
st, _h, data, info = web("POST", "/prr/api/admin/resets", cb, ok, now=T0 + 4500)
assert st == 200 and info.endswith(f"secret reset (requested secret kept) for member {ma}"), info
assert friends.secrets[ka] == NEW and json.load(open(os.path.join(d, "secrets.json")))[ka] == NEW
assert friends.reset_requests == {} and json.load(open(qpath)) == {}
assert ka not in friends.candidates and ka not in proofs.newer_proofs and ka not in friends.kept_seen
assert web("GET", "/prr/api/me", ca, now=T0 + 4500)[0] == 401       # Alice's sessions ended
assert web("GET", "/prr/api/admin/resets", cb, now=T0 + 4500)[2] == {"requests": []}
assert web("POST", "/prr/api/admin/resets", cb, ok, now=T0 + 4510)[0] == 409       # already done
# reject: the request goes, the kept secret stays
NEW2 = "6a" * 32
friends.note_secret(ka, NEW2, now=T0 + 4600)
assert not friends.check_login(ka, ma, code(NEW2, ma, T0 + 4660), "4.4.4.4", T0 + 4660)[0]
st, _h, _d, info = web("POST", "/prr/api/admin/resets", cb, json.dumps({"action": "reject", "member": ma}).encode(),
                       now=T0 + 4700)
assert st == 200 and info.endswith(f"reset request rejected for member {ma}"), info
assert friends.reset_requests == {} and json.load(open(qpath)) == {} and friends.secrets[ka] == NEW
# a request whose member now names another player key is not listed and can't be approved
friends.note_secret(ka, NEW2, now=T0 + 4800)
assert not friends.check_login(ka, ma, code(NEW2, ma, T0 + 4860), "4.4.4.4", T0 + 4860)[0]
friends.reset_requests[str(ma)]["key"] = "k:other"
assert web("GET", "/prr/api/admin/resets", cb, now=T0 + 4900)[2] == {"requests": []}
assert friends.decide_reset(ma, True, times.by_member).startswith("the request is for another player key")
friends.reset_requests.clear()
# v6.74 (#1210): approve every listed request without a warning at once
friends.secrets[ka] = SA
for dct in (friends.candidates, proofs.newer_proofs, friends.kept_seen):
    dct.clear()
assert times.by_member[mb] == kb and friends.secrets[kb] == SB
NEWB = "7b" * 32
friends.fails.clear()
ca = login(SA, ma, now=T0 + 4950)                                   # her sessions ended at the approve above
friends.note_secret(ka, NEW2, now=T0 + 5000)
friends.note_secret(kb, NEWB, now=T0 + 5000)
assert not friends.check_login(ka, ma, code(NEW2, ma, T0 + 5060), "4.4.4.4", T0 + 5060)[0]
assert not friends.check_login(kb, mb, code(NEWB, mb, T0 + 5060), "4.4.4.4", T0 + 5060)[0]
proofs.note(ka, True, "devel (tee, locked)", now=T0 + 5070)       # Alice: clean; Bob: no proof
both = lambda *m: json.dumps({"action": "approve", "members": list(m)}).encode()
for bad in (b'{"action": "reject", "members": [1]}', b'{"action": "approve", "members": []}',
            b'{"action": "approve", "members": ["1"]}', b'{"action": "approve", "members": [true]}',
            b'{"action": "approve", "members": 1}', b'{"action": "approve", "member": 1, "members": [1]}'):
    assert web("POST", "/prr/api/admin/resets", cb, bad, now=T0 + 5100)[0] == 400, bad
assert web("POST", "/prr/api/admin/resets", ca, both(ma), now=T0 + 5100)[0] == 403
st, _h, data, info = web("POST", "/prr/api/admin/resets", cb, both(ma, mb, ma, 999999), now=T0 + 5100)
assert st == 200 and data == {"ok": True, "approved": [ma], "skipped": {
    str(mb): "no proof of the new secret since CC started", "999999": "no such request"}}, data
assert f"for member(s) {ma}; skipped {mb} (no proof" in info, info
assert friends.secrets[ka] == NEW2 and friends.secrets[kb] == SB
assert list(friends.reset_requests) == [str(mb)] and list(json.load(open(qpath))) == [str(mb)]
assert json.load(open(os.path.join(d, "secrets.json")))[ka] == NEW2
# nothing approvable: nothing written, the request stays; a moved member is skipped
st, _h, data, info = web("POST", "/prr/api/admin/resets", cb, both(mb), now=T0 + 5200)
assert st == 200 and data["approved"] == [] and "member(s) none" in info, (data, info)
proofs.note(kb, True, "devel (tee, locked)", now=T0 + 5210)
friends.reset_requests[str(mb)]["key"] = "k:other"
assert web("POST", "/prr/api/admin/resets", cb, both(mb), now=T0 + 5220)[2]["skipped"] == {
    str(mb): "the request is for another player key (member moved?)"}
friends.reset_requests[str(mb)]["key"] = kb
assert web("POST", "/prr/api/admin/resets", cb, both(mb), now=T0 + 5230)[2] == {"ok": True, "approved": [mb], "skipped": {}}
assert friends.secrets[kb] == NEWB and friends.reset_requests == {}
# v6.99 (#1353): without a plugin's proofs, a request has no "proof" and no proof warning
friends.secrets[kb] = SB
friends.reset_proofs = None
cb = login(SB, mb, now=T0 + 5240)                                   # his sessions ended at his approve
friends.kept_seen.clear()
friends.note_secret(kb, NEWB, now=T0 + 5300)
assert not friends.check_login(kb, mb, code(NEWB, mb, T0 + 5360), "4.4.4.4", T0 + 5360)[0]
q, = web("GET", "/prr/api/admin/resets", cb, now=T0 + 5370)[2]["requests"]
assert "proof" not in q and q["warn"] == [] and q["current"], q
assert web("POST", "/prr/api/admin/resets", cb, both(mb), now=T0 + 5380)[2] == {"ok": True, "approved": [mb],
                                                                                 "skipped": {}}
friends.secrets[kb] = SB
for dct in (proofs.newer_proofs, friends.kept_seen):
    dct.clear()
friends.secrets[ka] = SA                                            # restore for the checks below
friends.candidates.clear()
times.admins = ()
friends.resets_path = friends.reset_requests_path = None
friends.fails.clear()
friends.ip_fails.clear()

# --- one real HTTP round trip ---------------------------------------------------------
out = os.path.join(d, "logs")
os.makedirs(out)
srv = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(out, 503, times, None, None,
                                                                     frozenset(), friends))
threading.Thread(target=srv.serve_forever, daemon=True).start()
import time as _t  # noqa: E402
now = _t.time()
conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
conn.request("GET", f"/prr/login?v=1&m={ma}&c={code(SA, ma, now)}",
             headers={"CF-Connecting-IP": "5.6.7.8"})
r = conn.getresponse()
r.read()
assert r.status == 302 and r.getheader("Location") == "/prr/", r.status
assert r.getheader("Referrer-Policy") == "no-referrer" and r.getheader("Cache-Control") == "no-store"
cookie = r.getheader("Set-Cookie").split(";")[0]
conn.request("GET", "/prr/api/me", headers={"Cookie": cookie})
r = conn.getresponse()
assert r.status == 200 and json.loads(r.read()) == {"member": ma, "name": "Alice"}
assert r.getheader("Content-Type") == "application/json"


def no_frame(r):
    return (r.getheader("Content-Security-Policy") == "frame-ancestors 'none'"
            and r.getheader("X-Frame-Options") == "DENY")


assert no_frame(r)                                     # v5.44 (#359): API
conn.request("GET", f"/prr/login?v=1&m={ma}&c=0000")
r = conn.getresponse()
r.read()
assert r.status == 302 and no_frame(r)                 # login (failed)
conn.request("GET", "/prr/api/nothing", headers={"Cookie": cookie})
r = conn.getresponse()
r.read()
assert r.status >= 400 and no_frame(r), r.status       # an error
c2 = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
c2.request("POST", "/prr/api/me", body=b"x" * (server.MAX_BODY + 1))
r = c2.getresponse()
r.read()
assert r.status == 413 and no_frame(r), r.status       # refused before anything else
c2.close()
assert os.listdir(out) == [], os.listdir(out)          # nothing under /prr/ saved
conn.request("GET", "/time")
r = conn.getresponse()
r.read()
assert r.getheader("Content-Security-Policy") is None and r.getheader("X-Frame-Options") is None
srv.shutdown()
assert server.web_client_ip("127.0.0.1", {"CF-Connecting-IP": "5.6.7.8"}) == "5.6.7.8"
assert server.web_client_ip("127.0.0.1", {"X-Forwarded-For": "7.7.7.7, 10.0.0.1"}) == "7.7.7.7"
assert server.web_client_ip("4.4.4.4", {"CF-Connecting-IP": "5.6.7.8"}) == "4.4.4.4"   # not trusted
print("all checks passed")
