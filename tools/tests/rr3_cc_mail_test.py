#!/usr/bin/env python3
"""Checks the mail (10459) and Ghost Challenge rows (10516) of
tools/rr3_cc_server.py v5.6 (analysis/leaderboard-ghosts.md section 7) with
made-up requests (no game, no HTTP):
- a new best that passes another player's best mails that player, not
  the sender, and not a player who was already ahead;
- a time that was already ahead of the other player's best mails nobody;
- 10459 sends the mails newer than the phone's "since" time, with the
  sender's name and member id, in the layout 0x1357200/0xa71bf4 read;
- only real players get mail (no test rows since v5.30), Race Selector
  results (18130) send no mail;
- mail survives a restart and keeps one mail per event;
- 10516 sends one row per asked member id with a stored time, in the
  order asked, with rank, lap time and car; unknown ids are left out;
- v5.9 (issue #143, analysis/server-safety.md 8.1): a new best that passes
  3000 players mails only the 20 fastest of them, saves the mail file
  once, and takes well under a second (v5.8: one file write per mail,
  36 s for 3000).
- v6.0 (issue #703): with a friends list, a new best mails only the
  sender's PRR friends (a mutual pair; a pending request does not count),
  on TT, WTT and TTC alike (all mode 13); a player with no friends gets
  none; 10459 drops a stored mail from a non-friend (mail kept before
  v6.0, or a friend removed later) but an admin still gets it;
  --mail-all (Times.mail_all) mails everyone again; without a friends
  list (no --answer) everyone is mailed, as before.

Usage: python3 tools/tests/rr3_cc_mail_test.py
"""
import os
import struct
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

EVENT, OTHER, CAR = 65371, 65372, 483
A, B, C = "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb", "cccccccccccccccc"


def request(android_id, *subs):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def history(lap_ms, event=EVENT):
    return 10451, blob.u32(1) + blob.RACE_RECORD.pack(7469, event, blob.MODE_TIME_TRIAL, 0, 0, 0, lap_ms,
                                                      0, 0, CAR, 0, 50.0, 0, 0, 0, 0, 0)


def send(who, *subs):
    reply, _ = server.answer_for(request(who, *subs), times, ghosts)
    return payloads(reply)


def read_mail(p):
    """Mails of a 10459 reply as (time, event, name, member), checking
    every field the phone reads."""
    n, i, out = struct.unpack_from("<I", p)[0], 4, []
    for _ in range(n):
        unknown, t, ev = struct.unpack_from("<3I", p, i)
        assert unknown == 0
        name, i = server.read_string(p, i + 12)
        member = struct.unpack_from("<I", p, i)[0]
        s2, i = server.read_string(p, i + 4)
        s3, i = server.read_string(p, i)
        assert struct.unpack_from("<I", p, i)[0] == 0          # skipped block
        s4, i = server.read_string(p, i + 4)
        assert s2 == s3 == s4 == ""
        i += 7 * 4 + 4 * 4                                     # 7 u32, 4 f32
        assert struct.unpack_from("<I", p, i)[0] in (0, 1)     # UnpackBool
        i += 4
        out.append((t, ev, name, member))
    assert i == len(p), (i, len(p))
    return out


def mail(who, since=0):
    return read_mail(send(who, (10459, blob.u32(since)))[0])


def member_rows(who, ids, event=EVENT):
    p = send(who, (10516, blob.u32(1, 1, event, len(ids), *ids)))[0]
    n, i, out = struct.unpack_from("<I", p)[0], 4, []
    for _ in range(n):
        name, i = server.read_string(p, i)
        member = struct.unpack_from("<I", p, i)[0]
        _, i = server.read_string(p, i + 4)
        _, i = server.read_string(p, i)
        _, i = server.read_string(p, i + 4)
        rank, lap, car = struct.unpack_from("<3I", p, i)
        i += 12
        out.append((name, member, rank, lap, car))
    assert i == len(p)
    return out


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
mail_path = os.path.join(d, "mail.json")
times = server.Times(os.path.join(d, "times.json"), None, "PRR", True, server_key=key,
                     names_path=None, members_path=os.path.join(d, "members.json"),
                     mail=server.Mail(mail_path))
ghosts = server.Ghosts(os.path.join(d, "ghosts"), None)
pk = {x: server.private_player_key(key, "a", x) for x in (A, B, C)}

# B sets 60 s, C 70 s, A 65 s: A passes C only
send(B, history(60000))
send(C, history(70000))
assert mail(B) == mail(C) == []                 # B was alone; C was behind B already
send(A, history(65000))
m = mail(C)
assert [(ev, member) for _, ev, _, member in m] == [(EVENT, times.members[pk[A]])], m
assert m[0][2] == times.display_name(pk[A])
assert mail(B) == mail(A) == []                 # B still ahead; no mail to yourself

# A improves to 59 s: passes B now (C was already behind A: no second mail)
send(A, history(59000))
assert len(mail(B)) == 1 and len(mail(C)) == 1
# since = the phone's last check: nothing newer
assert mail(B, since=mail(B)[0][0]) == []
# a slower time than A's best mails nobody
send(A, history(64000))
assert len(mail(B)) == 1

# every mail comes from a real player (--rivals is on: ignored since v5.30)
assert not hasattr(server, "TEST_ROWS")
assert all(m[3] >= server.FIRST_MEMBER for who in (A, B, C) for m in mail(who))

# Race Selector results: no mail
send(B, history(1000, server.IGNORED_EVENTS and next(iter(server.IGNORED_EVENTS))))
assert len(mail(A)) == 0

# restart; C beats both on the same event: B keeps one mail for EVENT (C's)
times.mail = server.Mail(mail_path)
assert len(times.mail.data[pk[B]]) == 1
send(C, history(50000))
mb = mail(B)
assert [x[3] for x in mb] == [times.members[pk[C]]], mb
assert [x[3] for x in mail(A)] == [times.members[pk[C]]]

# 10516: you (A) then the rival (C), unknown id and test row left out
ma, mc = times.members[pk[A]], times.members[pk[C]]
rows = member_rows(A, [ma, mc, 4242, 101])
assert [(r[1], r[2], r[3], r[4]) for r in rows] == [(ma, 1, 59000, CAR), (mc, 0, 50000, CAR)], rows
assert rows[1][0] == times.display_name(pk[C])
assert member_rows(A, [mc], event=OTHER) == []  # no times on that event
assert payloads(server.answer_for(request(A, (10516, b"\x01")), times, ghosts)[0])[0] == blob.u32(0)
# v5.9: a new best passing 3000 players (8.1): 20 mails, the fastest passed
# players, one save of the mail file, quick
BIG = 65999
slow = {}
for n in range(3000):
    k = f"h:fake{n:04d}"
    times.member_id(k)
    slow[k] = 70000 + n
    times.data.setdefault(str(BIG), {})[k] = dict(name="x", time_ms=70000 + n, car=CAR, pr=50.0,
                                                  date="2026-10-27")
times.data[str(BIG)]["h:ahead"] = dict(name="y", time_ms=40000, car=CAR, pr=50.0, date="2026-10-27")
times.member_id("h:ahead")
saves = []
real_save = times.mail.save
times.mail.save = lambda: (saves.append(1), real_save())
t0 = time.monotonic()
send(A, history(60000, BIG))
took = time.monotonic() - t0
times.mail.save = real_save
got = sorted(k for k, box in times.mail.data.items() for m in box if m["event"] == BIG)
assert got == sorted(sorted(slow, key=slow.get)[:server.MAIL_PER_RESULT]), got[:5]
assert "h:ahead" not in got                     # faster than the new time: not passed
assert len(saves) == 1, saves
assert took < 2, took

# v6.0 (#703): friends only. Fresh event FR: B 60 s, C 61 s, then A 55 s
# passes both. A and B are friends; A has only a pending request to C.
FR, FR2, FR3 = 65380, 65381, 65382
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
times.friends = friends
assert friends.act("request", pk[A], pk[B], now=1) is None
assert friends.act("accept", pk[B], pk[A], now=2) is None
assert friends.act("request", pk[A], pk[C], now=3) is None       # pending: not a friend
assert friends.are_friends(pk[A], pk[B]) and not friends.are_friends(pk[A], pk[C])
send(B, history(60000, FR))
send(C, history(61000, FR))
send(A, history(55000, FR))
assert [m["sender"] for m in times.mail.data[pk[B]] if m["event"] == FR] == [pk[A]]
assert all(m["event"] != FR for m in times.mail.data.get(pk[C], []))    # pending request: no mail
assert [x[1] for x in mail(B)].count(FR) == 1
assert FR not in [x[1] for x in mail(C)]
# no friends at all: A and B set times on FR2, then C (friends with nobody)
# beats both on FR2: neither A nor B (not C's friends) is mailed
send(A, history(60000, FR2))
send(B, history(61000, FR2))
send(C, history(50000, FR2))
assert all(m["event"] != FR2 for who in (A, B) for m in times.mail.data.get(pk[who], []))
# a mail stored from a non-friend (before v6.0) is not sent; an admin gets it
times.mail.add(pk[B], FR3, pk[C], 40000, CAR)
assert FR3 not in [x[1] for x in mail(B)]
times.admins = frozenset([times.members[pk[B]]])
assert FR3 in [x[1] for x in mail(B)]
times.admins = frozenset()
# removing a friend stops their stored mail too
assert friends.act("remove", pk[A], pk[B], now=4) is None
assert FR not in [x[1] for x in mail(B)]
# --mail-all: everyone again (C, not a friend, is mailed when A passes them)
times.mail_all = True
assert FR3 in [x[1] for x in mail(B)]
send(C, history(52000, FR3))
send(A, history(51000, FR3))
assert any(m["event"] == FR3 and m["sender"] == pk[A] for m in times.mail.data[pk[C]])
times.mail_all = False
# no friends list (no --answer): everyone, as before v6.0
times.friends = None
assert FR3 in [x[1] for x in mail(B)]
print("all checks passed")
