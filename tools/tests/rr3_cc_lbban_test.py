#!/usr/bin/env python3
"""Checks the leaderboard ban of tools/rr3_cc_server.py v5.80 (issue #607,
docs/lb-ban.md; findable on the site since v6.06, #757) with made-up data (no game, no HTTP):
- --lb-banned (`member N` lines) is re-read when it changes, and its log
  line names who was added and removed (+N, -N);
- a banned member's rows: the member sees their own row and true rank;
  everyone else's 10477 rows leave them out and the places below move up;
  the 10484 band count (number of rows) shrinks for others;
- friends' views (Tom, #607): a PRR friend still gets the banned member's
  row in 10486 / 10419 / 10516, their ghost (10476) and their mail; a
  non-friend gets none of them; a shadowed player stays hidden from
  friends;
- a banned member's new best mails nobody;
- WTT prize list (10781): a banned member gets an empty list, the due
  WTT is kept as withheld (minus the time) and is never paid, even after
  an unban; another member still gets it;
- site (v6.06, #757): name and pid like anyone, found by players?q=,
  public player page with races as normal, named in race results, rooms
  (card_names) and replays; left out of /prr/api/top and the ratings
  board (places move up, total without them); still findable in the
  friend search (hide_kind is "ban", not "shadow"); --public-hidden,
  shadowed and --lb-testers players stay "Player" with no pid, no page
  and are not found;
- a `member N` in --blocklist hides the same way;
- unban (line removed): everything is back, nothing stored was changed;
- --lb-banned-report: read-only summary from the files.

Usage: python3 tools/tests/rr3_cc_lbban_test.py
"""
import json
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_build_policy as policy  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change

EVENT, CAR = 65371, 483
T0 = 1_800_000_000
LOG = []


class Clock:
    """A clock that moves 2 s per call, so the lists re-read at once."""
    t = 0.0

    def __call__(self):
        Clock.t += 2.0
        return Clock.t


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"),
                     mail=server.Mail(os.path.join(d, "mail.json")))
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
kA, kB, kC, kD = (f"h:{c * 64}" for c in "abcd")       # A banned, B A's friend, C anyone, D blocked
mA, mB, mC, mD = (times.add_member(k) for k in (kA, kB, kC, kD))
times.usernames.update({kA: "Moe", kB: "Bee", kC: "Cee", kD: "Dee"})
times.data[str(EVENT)] = {k: {"name": "", "time_ms": ms, "car": CAR, "pr": 51.2, "date": "2026-11-10"}
                          for k, ms in ((kA, 48640), (kB, 70273), (kC, 72494), (kD, 60000))}
times.save()
friends.pairs[frozenset((kA, kB))] = 0

lbfile, blfile = os.path.join(d, "lb-banned.txt"), os.path.join(d, "blocklist.txt")
banned = server.HiddenList(lbfile, log=LOG.append, clock=Clock(), label="lb-banned", diff=True)
blocklist = policy.Blocklist(blfile, refresh_s=0.1, clock=Clock(), log=LOG.append)
times.lb_banned, times.blocklist, times.friends = banned, blocklist, friends


def names(viewer, friends_ok=False):
    rows, me = times.rows(EVENT, viewer, friends_ok)
    return [r["s1"] for r in rows], me


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


# --- nobody banned: everyone sees everyone ----------------------------------
assert names(kC) == (["Moe", "Dee", "Bee", "Cee"], 3), names(kC)
assert times.hide_kind(kA, kC) is None and not times.member_banned(mA)

# --- ban A -------------------------------------------------------------------
write(lbfile, f"member {mA}   # 0:48 on a 1:10 track, test\nmember nobody\n")
assert banned.__contains__(mA) and times.member_banned(mA) == "lb-banned"
assert any("line 2 not understood" in t for t in LOG), LOG
assert any(t.endswith(f"1 member(s) (+{mA})") for t in LOG), LOG

# 10477: others don't see A, places move up; A sees everyone, own true rank
assert names(kC) == (["Dee", "Bee", "Cee"], 2), names(kC)
assert names(kB) == (["Dee", "Bee", "Cee"], 1), names(kB)         # global tab: not even a friend
assert names(kA) == (["Moe", "Dee", "Bee", "Cee"], 0), names(kA)
# 10484: the band count is the number of rows
grp = blob.u32(0, 1, EVENT, 0xFFFFFFFF)
assert server.group_answer(grp, times, kC) == server.groups_reply(3)
assert server.group_answer(grp, times, kA) == server.groups_reply(4)
# friends' views keep A for B (a friend), not for C
assert names(kB, True)[0] == ["Moe", "Dee", "Bee", "Cee"]
assert names(kC, True)[0] == ["Dee", "Bee", "Cee"]
fb = blob.u32(0, 1, EVENT)
assert server.friends_board_reply(fb, kB, times, friends)[1].endswith("sent 1")
assert server.friends_board_reply(fb, kC, times, friends)[1].endswith("sent 0")
mr = blob.u32(0, 1, EVENT, 1, mA)
assert server.member_rows_reply(mr, kB, times)[1].endswith("sent 1")
assert server.member_rows_reply(mr, kC, times)[1].endswith("sent 0")
f10419 = blob.u32(1, EVENT, 0)
assert b"Moe" in server.friends_reply(f10419, kB, times, friends)[0]


# 10476 ghost: B (friend) and A (owner) get it, C doesn't
class FakeGhosts:
    def find(self, member, event, car):
        return b"GHOST" if member == mA else None


gp = struct.pack("<III", mA, EVENT, server.NO_CAR)
assert server.ghost_reply(gp, mB, times, FakeGhosts())[1].endswith("sent 5 bytes")
assert server.ghost_reply(gp, mA, times, FakeGhosts())[1].endswith("sent 5 bytes")
assert server.ghost_reply(gp, mC, times, FakeGhosts())[1].endswith("none (hidden)")
# a shadowed player stays hidden from friends (only the ban has the friends exception)
times.shadow_other, times.shadowed = True, {kA}
assert times.hide_kind(kA, kB) == "shadow" and times.hidden(kA, kB, friends_ok=True)
times.shadow_other, times.shadowed = False, set()

# mail: a banned new best mails nobody; mail A sent before the ban reaches friends only
ev = times.data[str(EVENT)]
assert times.mail_passed(ev, kA, None, {"time_ms": 40000, "event": EVENT, "car": CAR}) == 0
times.mail.add(kB, EVENT, kA, 48640, CAR, now=T0)
times.mail.add(kC, EVENT, kA, 48640, CAR, now=T0)
assert server.mail_reply(blob.u32(0), kB, times)[1].endswith("sent 1")
assert server.mail_reply(blob.u32(0), kC, times)[1].endswith("sent 0")

# --- WTT prize list -----------------------------------------------------------
ecsv = os.path.join(d, "prize-events.csv")
write(ecsv, f"event_id,start,end\n{EVENT},{T0 - 7 * 86400},{T0 - 3600}\n")
sent = os.path.join(d, "prize-sent.json")
prizes = server.PrizeList(ecsv, sent)
r, info = prizes.reply(mA, kA, times, T0)
assert r == blob.u32(0) and "withheld" in info and "lb-banned" in info, info
assert json.load(open(sent))[str(mA)][str(EVENT)] == -T0
r, info = prizes.reply(mC, kC, times, T0)
assert r == blob.u32(1, EVENT), info

# --- site ----------------------------------------------------------------------
store = server.OmpStore(None, None, b"k" * 32, log=LOG.append)
# v6.06 (#757): a banned player is findable: name, pid, player page, players?q=, race results, rooms
assert server.public_person(mA, times, store, ()) == {"name": "Moe", "pid": store.pid(mA)}
assert server.public_person(mC, times, store, ())["name"] == "Cee"
store.append(dict(id=1, week=7, track=24, laps=3, league=1, started=T0, settled=T0 + 300, settled_by="all",
                  ranked=False, players=[dict(member=m, car=1, position=i + 1, status="finished",
                                              time_ms=100000 + i, reports=1, rating_before=None,
                                              rating_after=None) for i, m in enumerate((mA, mB, mC))]))


def public(what, **q):
    return server.public_answer(what, {k: [v] for k, v in q.items()}, times, store, hidden, {}, {})


hidden = ()
st, body, _ = public("players", q="moe")
assert st == 200 and body["players"] == [{"name": "Moe", "pid": store.pid(mA)}], body
st, body, _ = public("player/" + store.pid(mA))
assert st == 200 and body["name"] == "Moe" and len(body["matches"]) == 1, body
assert body["matches"][0]["position"] == 1 and body["matches"][0]["time_ms"] == 100000, body   # no mark
assert "banned" not in json.dumps(body), body
st, body, _ = public("match/1")
assert [p["name"] for p in body["players"]] == ["Moe", "Bee", "Cee"], body
assert public("matches")[1]["matches"][0]["winner"]["name"] == "Moe"
assert server.card_names([mA, mC], 3, times, store, ()) == ["Moe", "Cee", "Guest"]
assert server.replay_person({"member": mA}, times, store, ())["pid"] == store.pid(mA)
# blocklist members (also "ban") are findable the same way
write(blfile, f"member {mD}   # test\n")
assert times.member_banned(mD) == "blocklist"
assert server.public_person(mD, times, store, ()) == {"name": "Dee", "pid": store.pid(mD)}
write(blfile, "")
# unchanged: hidden on request, shadowed and testers stay "Player" with no pid, no page, not found
hidden = {mC}
assert server.public_person(mC, times, store, hidden) == {"name": server.NAME_HIDDEN, "pid": None}
assert public("players", q="cee")[1]["players"] == []
assert public("player/" + store.pid(mC))[0] == 404
assert server.card_names([mA, mC], 2, times, store, hidden) == ["Moe", "Player 2"]
hidden = ()
times.shadow_other, times.shadowed = True, {kB}
assert server.public_person(mB, times, store, ()) == {"name": server.NAME_HIDDEN, "pid": None}
assert public("players", q="bee")[1]["players"] == [] and public("player/" + store.pid(mB))[0] == 404
times.shadow_other, times.shadowed = False, set()
times.testers = frozenset({mB})
assert server.public_person(mB, times, store, ()) == {"name": server.NAME_HIDDEN, "pid": None}
assert public("players", q="bee")[1]["players"] == []
times.testers = frozenset()
assert public("players", q="bee")[1]["players"] == [{"name": "Bee", "pid": store.pid(mB)}]
# still banned from the boards: others' event rows (10477) and friends boards leave A out
assert names(kC) == (["Dee", "Bee", "Cee"], 2), names(kC)
assert server.friends_board_reply(fb, kC, times, friends)[1].endswith("sent 0")
store = server.OmpStore(None, None, b"k" * 32, log=LOG.append)     # top counts below without race 1
store.top_counts["wins"] = {mA: [9, 0], mC: [5, 1], mB: [2, 2]}
store.top_cache = None
top, _ = server.top_answer(store, times, ())
assert [(r["pos"], r["name"]) for r in top["wins"]] == [(1, "Cee"), (2, "Bee")], top["wins"]
assert store.top()["wins"][0] == (mA, 9)        # the stored counts are unchanged
ratings = server.OmpRatings(mode="on")
ratings.tables["on"] = {mA: {"rating": 1500, "races": 9, "finished": 9},
                        mC: {"rating": 1200, "races": 5, "finished": 5}}
ratings.board = None
data, _ = server.ratings_answer(ratings, {}, times, store, (), T0)
assert [p["name"] for p in data["players"]] == ["Cee"] and data["total"] == 1, data
# friend search: a banned player is still findable (shadow only hides there)
assert times.hide_kind(kA, kC) == "ban"

# --- blocklist members are hidden too -----------------------------------------
write(blfile, f"member {mD}   # test\n")
assert times.member_banned(mD) == "blocklist"
assert names(kC) == (["Bee", "Cee"], 1), names(kC)
assert names(kD) == (["Dee", "Bee", "Cee"], 0), names(kD)     # D sees own row (A is still banned)
write(blfile, "")

# --- unban: everything back, nothing changed ---------------------------------
write(lbfile, "# nobody\n")
assert not times.member_banned(mA)
assert any(t.endswith(f"0 member(s) (-{mA})") for t in LOG), LOG
assert names(kC) == (["Moe", "Dee", "Bee", "Cee"], 3), names(kC)
assert server.ghost_reply(gp, mC, times, FakeGhosts())[1].endswith("sent 5 bytes")
assert server.mail_reply(blob.u32(0), kC, times)[1].endswith("sent 0")    # v6.0 (#703): C is not A's friend
times.mail_all = True                                                       # --mail-all: as before v6.0
assert server.mail_reply(blob.u32(0), kC, times)[1].endswith("sent 1")
times.mail_all = False
assert server.public_person(mA, times, store, ())["name"] == "Moe"
assert [r["name"] for r in server.top_answer(store, times, ())[0]["wins"]] == ["Moe", "Cee", "Bee"]
# the WTT withheld while banned stays unpaid
r, info = prizes.reply(mA, kA, times, T0 + 60)
assert r == blob.u32(0) and "already sent" in info, info
assert json.load(open(os.path.join(d, "times.json")))[str(EVENT)][kA]["time_ms"] == 48640
os.remove(lbfile)
assert not times.member_banned(mA) and any("removed: nobody banned" in t for t in LOG), LOG

# --- report (read-only) -------------------------------------------------------
before = {n: open(os.path.join(d, n), "rb").read() for n in os.listdir(d) if os.path.isfile(os.path.join(d, n))}
text = server.lb_banned_report([(mA, "lb-banned"), (mD, "blocklist"), (99999, "lb-banned")],
                               os.path.join(d, "members.json"), os.path.join(d, "usernames.json"),
                               os.path.join(d, "times.json"), None, None, sent)
assert f"member {mA} (lb-banned): " in text and f"1 stored time(s) [{EVENT}]" in text, text
assert f"withheld [{EVENT}]" in text and "member 99999 (lb-banned): unknown member" in text, text
assert "h:" not in text, text                    # no player keys
after = {n: open(os.path.join(d, n), "rb").read() for n in os.listdir(d) if os.path.isfile(os.path.join(d, n))}
assert before == after, "the report wrote a file"
assert server.lb_banned_report([], "x", "x", "x") == "lb-banned report: nobody banned"
print("rr3_cc_lbban_test: all checks passed")
