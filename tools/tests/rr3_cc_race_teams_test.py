#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.61 Race Teams probe (#1115 B0) and v6.71
teams (--race-teams, #1115 A), with the v6.92 team type (0 public,
1 private) and the one-off flag fix.
- the example file loads; bad files are refused (unknown key, a member in
  both lists, a score type over 9, a bad date, end before start, a long
  name); a bad file keeps the last good copy;
- 10673 reads back as the 14.0.1 reader 0xfab7e0 reads it: u32 RT id,
  u32 N, then 15 u32 and the reward text;
- 10675 (own team, team id -1) reads back as the reader 0xfb0e00 reads
  status 1: RT id, 1, team id, type, 4 strings, 4 u32, a string, 5 u32,
  and nothing left over; another team's id is not answered; a "leave"
  member gets RT id, 0, 0 (cleared, no disband notice);
- 10676 adds the race's score to the member's total and answers RT id,
  total, total, goal id;
- through answer_for: without the option every Race Teams subsync is only
  named in the log (no reply, as before); with it, listed members get the
  three answers and other members none.
v6.71 teams (RaceTeams), each reply read back as the 14.0.1 reader reads
it (analysis/race-teams.md section 6):
- bad files are refused (unknown key, name used twice, a member in two
  teams, a leader who is not a member);
- 10725 name check, 10670 create (taken name 1, taken tag 2, already in a
  team 3, not a creator 3), 10669 list with search, 10671 join (full 2,
  private 8, already in a team 1), 10672 members, 10675 own / not in a
  team / viewing another team, 10682 edit (leader only), 10726, 10674 leave
  (the leader passes on, the last one out deletes the team);
- v7.15 (#1115 fixes, analysis 8.2, 10.1, 10.3): the 10675 status-1 tail,
  read field by field, carries the leader's id (the creator; the new
  leader after the leader leaves), private 1/0, rank -1, score 0, created,
  activity 2, personal 0, goal -1; 10670 and 10671 send the same tail;
  the view-team popup's 4-word 10675 (RT id, region, goal id, team id)
  answers the team in word 3 (rank and private as the reader 0xfb1c40
  reads them), the 3-word own request is unchanged (a goal id there is own
  state); 10672 rows read score, leader, level, pending with leader = 1 on
  the leader's row only; an edit that sends back the private bool keeps a
  private team private;
- the team type (v6.92): create with type 0 is public and joinable, type 1
  private; the list, create, join and team-info replies send the type;
  edit with type 1 makes the team private;
- a v6.71 file (no "flags_fixed") has every flag inverted once and gets
  "flags_fixed": true; reading it again changes nothing;
- the file is written and read back; a bad file refuses changes and is
  not overwritten;
- through answer_for: --race-teams answers 10669 and 10675; the probe
  still answers the members it lists.
v6.94 wall (--race-teams-wall) and word list (--race-teams-words),
analysis/race-teams.md section 6a:
- the example word list loads and carries the LDNOOBW attribution;
  matching is on whole words, case and accents folded ("ñ" kept), phrases
  across punctuation; the list is re-read when it changes;
- 10689 post: status 0 stored, 1 for a listed word or GAMETEXT_, 2 for
  blank, not in a team, 1 post per 10 s / 30 an hour, a bad wall file;
  the text is trimmed to 200 characters and goes to the member's own team
  whatever team id the request names; the post text is never logged;
- 10690 wall reads back as the reader 0xfbcf24 reads it: RT id, N, N x
  (time, author, text, author name, K = 0, colour ""), poll 300; not in a
  team: RT id, 0, 300; the last 50 posts are kept;
- a word hit: create result 4, edit not stored, name check errors;
- the wall goes with its team; a bad wall file is not overwritten;
- the admin API (admin/rtwall): list, view (newest first), delete a post,
  clear the wall, non-admins refused;
- through answer_for: 10689 is handled before the 10690 sent with it;
- --race-teams-wall / --race-teams-words need --race-teams.
It does not show what the game does with the answers; that is the
in-game test in #1115.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_race_teams_test.py
"""
import argparse
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402

EXAMPLE = os.path.join(HERE, "..", "rr3-race-teams-test.example.json")


class Reader:
    def __init__(self, b):
        self.b, self.i = b, 0

    def u32(self):
        v = struct.unpack_from("<I", self.b, self.i)[0]
        self.i += 4
        return v

    def str(self):
        n = self.u32()
        s = self.b[self.i:self.i + n].decode()
        self.i += n
        return s

    def done(self):
        assert self.i == len(self.b), (self.i, len(self.b))


def request(*subs):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", "aaaaaaaaaaaaaab3",
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, t2, 0, len(p)) + p for t, t2, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def cfg(**over):
    c = json.load(open(EXAMPLE))
    c.update(over)
    return c


def create_req(name, tag, motto="", desc="", kind=0):
    """kind: the team type, 0 public, 1 private (v6.92)."""
    return (blob.u32(0, 0, 0) + blob.string(name) + blob.string(tag) + blob.string(motto)
            + blob.string(desc) + blob.u32(kind, 1, 0))


def team_tail(x):
    """name, tag, motto, description as the readers read them."""
    return [x.str() for _ in range(4)]


NO = 0xFFFFFFFF


def status_tail(x):
    """v7.15: the 10675 status-1 tail after the 4 strings (also 10670 / 10671),
    as the readers 0xfb0e00 / 0xfafcac / 0xfb5954 read it (analysis/race-teams.md
    8.2): {leader, bool, rank, score, str, private, created, activity,
    personal, goal}. Bools are u32 on the wire."""
    keys = ("leader", "bool", "rank", "score")
    out = {k: x.u32() for k in keys}
    out["str"] = x.str()
    out.update({k: x.u32() for k in ("private", "created", "activity", "personal", "goal")})
    return out


def popup_tail(x):
    """v7.15: the same tail as the view-team popup's reader 0xfb1c40 uses it
    (analysis 10.3): u32 dropped, bool dropped, rank, u32 dropped, str,
    private, u32, u32 (the last two u32 of the tail are not read there)."""
    x.u32(), x.u32()
    rank = x.u32()
    x.u32(), x.str()
    private = x.u32()
    x.u32(), x.u32()
    x.u32(), x.u32()        # personal total, goal id: in the tail, unused by the popup
    return rank, private


def tail_for(leader, private, created):
    return {"leader": leader, "bool": 0, "rank": NO, "score": 0, "str": "", "private": private,
            "created": created, "activity": 2, "personal": 0, "goal": NO}


def teams_checks():
    ex = server.RaceTeams.parse(json.load(open(os.path.join(HERE, "..", "rr3-race-teams.example.json"))))
    assert ex["teams"] == {} and ex["next_team"] == 1000 and ex["max_members"] == 20 and ex["flags_fixed"]
    good = {"name": "A", "tag": "A", "members": [1001]}
    for bad, why in (({"x": 1}, "unknown key"), ({"teams": {"5": good, "6": dict(good, members=[900002])}},
                                                  "used twice"),
                     ({"teams": {"5": good, "6": {"name": "B", "tag": "B", "members": [1001]}}}, "in teams"),
                     ({"teams": {"5": dict(good, leader=2001)}}, "leader is not"),
                     ({"teams": {"5": dict(good, members=[])}}, "no members")):
        try:
            server.RaceTeams.parse(bad)
            raise AssertionError(f"accepted {bad}")
        except ValueError as e:
            assert why in str(e), (why, e)
    print("ok: teams file format")

    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "teams.json")
        logs = []
        rt = server.RaceTeams(f, log=logs.append, now=lambda: 1764201600)
        rt.refresh(force=True)
        assert "no file yet" in logs[-1], logs

        r, info = rt.answer(10725, blob.string("PRR Racers") + blob.string("PRR"), 1001)
        x = Reader(r)
        assert [x.u32(), x.u32(), x.str(), x.str()] == [0, 0, "PRR Racers", "PRR"]
        x.done()

        r, info = rt.answer(10670, create_req("PRR Racers", "PRR", "go", "desc"), 1001, "Tom")
        x = Reader(r)
        assert [x.u32() for _ in range(4)] == [1001, 0, 1000, 0], info
        assert team_tail(x) == ["PRR Racers", "PRR", "go", "desc"]
        assert status_tail(x) == tail_for(1001, 0, 1764201600)      # v7.15: leader = the creator
        x.done()
        saved = json.load(open(f))
        assert not os.path.exists(f + ".tmp") and saved["teams"]["1000"]["leader"] == 1001
        assert saved["teams"]["1000"]["public"] is True and saved["flags_fixed"] is True

        r, _ = rt.answer(10725, blob.string("prr racers") + blob.string("prr"), 2001)
        assert r[:8] == blob.u32(1, 1)
        assert rt.answer(10670, create_req("prr racers", "X"), 2001)[0] == blob.u32(2001, 1)
        assert rt.answer(10670, create_req("Other", "prr"), 2001)[0] == blob.u32(2001, 2)
        assert rt.answer(10670, create_req("Other", "OTH"), 1001)[0] == blob.u32(1001, 3)   # already in one
        r, info = rt.answer(10670, create_req("Shut", "SH", kind=1), 2002, "C")
        assert r[:16] == blob.u32(2002, 0, 1001, 1) and "(private)" in info, info      # type 1 = private
        assert rt.data["teams"]["1001"]["public"] is False
        x = Reader(r)
        [x.u32() for _ in range(4)], team_tail(x)
        assert status_tail(x) == tail_for(2002, 1, 1764201600)      # v7.15: private = 1
        x.done()
        print("ok: 10725 name check, 10670 create")

        req = blob.u32(0, 0, 0, 0, 0, 1, 0) + blob.string("racer")
        r, info = rt.answer(10669, req, 2001)
        x = Reader(r)
        assert [x.u32(), x.u32(), x.u32()] == [2001, 1, 1000], info
        assert [x.str() for _ in range(4)] == ["PRR Racers", "PRR", "desc", "go"]
        assert [x.u32() for _ in range(3)] == [0, 1, 20]          # type 0 = public
        x.done()
        r, info = rt.answer(10669, blob.u32(0, 0, 0, 0, 0, 1, 0) + blob.string(""), 2001)
        assert Reader(r).u32() == 2001 and r[4:8] == blob.u32(2) and "2 team(s)" in info, info
        x = Reader(r)
        x.u32(), x.u32()
        kinds = {}
        for _ in range(2):
            tid = x.u32()
            [x.str() for _ in range(4)]
            kinds[tid] = x.u32()
            x.u32(), x.u32()
        x.done()
        assert kinds == {1000: 0, 1001: 1}, kinds
        print("ok: 10669 list")

        r, info = rt.answer(10671, blob.u32(0, 0, 1000, 0), 2001, "Dev")
        x = Reader(r)
        assert [x.u32() for _ in range(4)] == [2001, 0, 1000, 0], info
        assert team_tail(x)[0] == "PRR Racers"
        assert status_tail(x) == tail_for(1001, 0, 1764201600)      # v7.15: the leader, not the joiner
        x.done()
        r, info = rt.answer(10671, blob.u32(0, 0, 1000, 0), 2001)              # already in it: same reply
        x = Reader(r)
        assert [x.u32() for _ in range(4)] == [2001, 0, 1000, 0] and "already in" in info, info
        team_tail(x)
        assert status_tail(x)["leader"] == 1001
        x.done()
        assert rt.answer(10671, blob.u32(0, 0, 1001, 0), 1004)[0] == blob.u32(1004, 8, 0)     # private
        assert rt.answer(10671, blob.u32(0, 0, 1001, 0), 2001)[0] == blob.u32(2001, 1, 0)     # in a team
        assert rt.answer(10671, blob.u32(0, 0, 77, 0), 1004)[0] == blob.u32(1004, 3, 0)
        rt.data["max_members"] = 2
        assert rt.answer(10671, blob.u32(0, 0, 1000, 0), 1004)[0] == blob.u32(1004, 2, 0)     # full
        rt.data["max_members"] = 20
        print("ok: 10671 join")

        r, info = rt.answer(10672, blob.u32(0, 0, 0xFFFFFFFF, 0), 2001)
        x = Reader(r)
        assert [x.u32(), x.u32(), x.u32()] == [2001, 1000, 2], info
        for m, n, lead in ((1001, "Tom", 1), (2001, "Dev", 0)):
            assert [x.u32(), x.u32(), x.str()] == [m, m, n]
            assert [x.str() for _ in range(4)] == [""] * 4
            # v7.15: wire tail score, leader, level, pending (analysis 10.1)
            assert [x.u32() for _ in range(4)] == [0, lead, 0, 0], (m, info)
        x.done()

        r, info = rt.answer(10675, blob.u32(0, 0, 0xFFFFFFFF), 2001)
        x = Reader(r)
        assert [x.u32() for _ in range(4)] == [2001, 1, 1000, 0], info              # type 0 = public
        assert team_tail(x)[1] == "PRR"
        t = status_tail(x)
        x.done()
        assert t == tail_for(1001, 0, 1764201600), t            # v7.15: leader 1001; 2001 is not the owner
        assert t["leader"] != 2001 and t["rank"] == NO           # rank -1 shows "-"
        r, info = rt.answer(10675, blob.u32(0, 0, 0xFFFFFFFF), 1001)
        x = Reader(r)
        assert [x.u32() for _ in range(4)] == [1001, 1, 1000, 0], info
        team_tail(x)
        assert status_tail(x)["leader"] == 1001                 # the leader's own RT id: IsRaceTeamOwner
        x.done()
        r, _ = rt.answer(10675, blob.u32(0, 0, 0xFFFFFFFF), 2002)
        assert r[:16] == blob.u32(2002, 1, 1001, 1)                                                     # private
        x = Reader(r)
        [x.u32() for _ in range(4)], team_tail(x)
        assert status_tail(x) == tail_for(2002, 1, 1764201600)  # v7.15: private = 1 (was 0)
        x.done()
        # v7.15: the view-team popup's 4 words (RT id, region, goal id, team id) answer team word 3
        for goal in (NO, 1000):                                 # no goal; a goal id equal to a team id
            r, info = rt.answer(10675, blob.u32(2001, 0, goal, 1001), 2001)
            x = Reader(r)
            assert [x.u32() for _ in range(4)] == [2001, 1, 1001, 1] and "viewing team 1001" in info, info
            assert team_tail(x)[0] == "Shut"
            assert popup_tail(x) == (NO, 1)                     # rank "-", private
            x.done()
        r, info = rt.answer(10675, blob.u32(2001, 0, NO, 1000), 2001)    # popup on the own team
        assert r[:12] == blob.u32(2001, 1, 1000) and "team 1000" in info, info
        r, info = rt.answer(10675, blob.u32(1004, 0, NO, 1000), 1004)    # popup, asker in no team
        assert r[:12] == blob.u32(1004, 1, 1000) and "viewing team 1000" in info, info
        r, info = rt.answer(10675, blob.u32(1004, 0, NO, NO), 1004)      # popup with no team id: own state
        assert r == blob.u32(1004, 0, 0), info
        # the 3-word own request is unchanged: word 2 = -1 or a goal id (post-race): own team
        assert rt.answer(10675, blob.u32(2001, 0, 1001), 2001)[0][:12] == blob.u32(2001, 1, 1001)  # 3 words: word 2
        assert rt.answer(10675, blob.u32(2001, 0, 1000001), 2001)[0][:12] == blob.u32(2001, 1, 1000)
        assert rt.answer(10675, blob.u32(0, 0, 0xFFFFFFFF), 1004)[0] == blob.u32(1004, 0, 0)
        assert rt.answer(10675, blob.u32(0, 0, 1000), 1004)[0][:12] == blob.u32(1004, 1, 1000)   # viewing
        assert rt.answer(10675, blob.u32(0, 0, 55), 1004)[0] == blob.u32(1004, 0, 0)            # unknown
        assert rt.answer(10675, blob.u32(0, 0, 55), 2001)[0][:12] == blob.u32(2001, 1, 1000)    # stale id
        assert rt.answer(10726, blob.u32(0, 0, 1000, 1), 2001)[0] == blob.u32(2001, 20, 20)
        print("ok: 10672 members, 10675 team info, 10726")

        edit = blob.u32(0, 0, 1000) + blob.string("new motto") + blob.string("new desc") + blob.u32(1)   # private
        assert rt.answer(10682, edit, 2001)[0] == blob.u32(2001)
        assert rt.data["teams"]["1000"]["motto"] == "go"                          # not the leader
        assert rt.answer(10682, edit, 1001)[0] == blob.u32(1001)
        t = json.load(open(f))["teams"]["1000"]
        assert (t["motto"], t["description"], t["public"]) == ("new motto", "new desc", False), t
        edit = blob.u32(0, 0, 1000) + blob.string("new motto") + blob.string("new desc") + blob.u32(0)
        assert rt.answer(10682, edit, 1001)[0] == blob.u32(1001)
        assert json.load(open(f))["teams"]["1000"]["public"] is True                 # type 0 = public again
        # v7.15: the edit page sends back the private bool it got in 10675 (#6), so a private team stays private
        r, _ = rt.answer(10675, blob.u32(0, 0, NO), 2002)
        x = Reader(r)
        [x.u32() for _ in range(4)], team_tail(x)
        sent = status_tail(x)["private"]
        edit = blob.u32(0, 0, 1001) + blob.string("quiet") + blob.string("d") + blob.u32(sent)
        assert rt.answer(10682, edit, 2002)[0] == blob.u32(2002)
        t = json.load(open(f))["teams"]["1001"]
        assert (t["motto"], t["public"]) == ("quiet", False), t
        print("ok: 10682 edit; a private team stays private")

        ok = blob.u32(0) + blob.string("") + blob.u32(0, 0)
        assert rt.answer(10674, blob.u32(0, 0), 1001)[0] == blob.u32(1001) + ok
        assert json.load(open(f))["teams"]["1000"]["leader"] == 2001
        r, _ = rt.answer(10675, blob.u32(0, 0, NO), 2001)          # v7.15: the new leader is sent
        x = Reader(r)
        [x.u32() for _ in range(4)], team_tail(x)
        assert status_tail(x)["leader"] == 2001
        assert rt.answer(10674, blob.u32(0, 0), 2001)[0] == blob.u32(2001) + ok
        assert "1000" not in json.load(open(f))["teams"]
        assert rt.answer(10674, blob.u32(0, 0), 2001)[0] == blob.u32(2001) + ok     # not in a team
        print("ok: 10674 leave")

        rt2 = server.RaceTeams(f, log=logs.append)
        rt2.refresh(force=True)
        assert rt2.data["teams"] == rt.data["teams"] and rt2.data["next_team"] == 1000 + 2   # two teams made
        open(f, "w").write("{bad")
        os.utime(f, ns=(5, 5 * 10**9))
        rt2.refresh(force=True)
        assert "changes refused" in logs[-1], logs[-1]
        assert rt2.answer(10670, create_req("New", "NEW"), 2003)[0] == blob.u32(2003, 3)
        assert open(f).read() == "{bad"
        assert rt2.answer(10675, blob.u32(0, 0, 0xFFFFFFFF), 2002)[0][:12] == blob.u32(2002, 1, 1001)
        print("ok: file written, read back; a bad file refuses changes")

        old = os.path.join(d, "v671.json")                  # v6.92: a v6.71 file has its flags turned round once
        json.dump({"teams": {"1000": {"name": "A", "tag": "A", "public": False, "members": [1001]},
                             "1001": {"name": "B", "tag": "B", "public": True, "members": [900002]}}}, open(old, "w"))
        logs.clear()
        rt3 = server.RaceTeams(old, log=logs.append)
        rt3.refresh(force=True)
        assert any("turned round (v6.92): 1 public, 1 private" in l for l in logs), logs
        saved = json.load(open(old))
        assert saved["flags_fixed"] is True
        assert (saved["teams"]["1000"]["public"], saved["teams"]["1001"]["public"]) == (True, False), saved
        assert rt3.answer(10671, blob.u32(0, 0, 1000, 0), 2002)[0][:8] == blob.u32(2002, 0)   # joinable now
        rt4 = server.RaceTeams(old, log=logs.append)
        rt4.refresh(force=True)
        assert rt4.data["teams"]["1000"]["public"] is True and rt4.data["teams"]["1001"]["public"] is False
        assert sum("turned round" in l for l in logs) == 1, logs
        for bad in ({"flags_fixed": 1},):
            try:
                server.RaceTeams.parse(bad)
                raise AssertionError(f"accepted {bad}")
            except ValueError as e:
                assert "flags_fixed" in str(e), e
        print("ok: v6.92 one-off flag fix")


WORDS = os.path.join(HERE, "..", "rr3-race-teams-words.example.txt")


def wall_req(text, team=0):
    return blob.u32(0, 0, team) + blob.string(text)


def read_wall(r):
    x = Reader(r)
    rt, n = x.u32(), x.u32()
    posts = []
    for _ in range(n):
        t, a, text, name, k, colour = x.u32(), x.u32(), x.str(), x.str(), x.u32(), None
        assert k == 0
        colour = x.str()
        assert colour == ""
        posts.append((t, a, text, name))
    poll = x.u32()
    x.done()
    return rt, posts, poll


def wall_checks():
    text = open(WORDS, encoding="utf-8").read()
    assert "LDNOOBW" in text and "CC-BY 4.0" in text and "# --- local" in text
    words = server.RaceTeamWords.parse(text)
    assert 100 < len(words) < 300 and "hijo de puta" in words and "cabron" in words and "coño" in words, len(words)
    assert "negro" not in words and "concha" not in words
    with tempfile.TemporaryDirectory() as d:
        wf = os.path.join(d, "words.txt")
        logs = []
        w = server.RaceTeamWords(wf, log=logs.append)
        w.refresh(force=True)
        assert not w.hit("fuck") and "nothing refused" in logs[-1], logs
        open(wf, "w", encoding="utf-8").write(text)
        w.refresh(force=True)
        for bad in ("FUCK this", "eres un Cabrón", "CABRON!", "hijo-de  puta", "x.shit.x", "Coño"):
            assert w.hit(bad), bad
        for ok in ("Scunthorpe", "shitake", "cono sur", "cocktail", "Negro", "class pass", "Puma", ""):
            assert not w.hit(ok), ok
        open(wf, "a", encoding="utf-8").write("badword  # added by an admin\nTwo  Words\n")
        os.utime(wf, ns=(7, 7 * 10**9))
        w.refresh(force=True)
        assert w.hit("a BADWORD") and w.hit("two-words") and not w.hit("two") and "word(s)" in logs[-1]
        print("ok: word list (example, folding, whole words, phrases, re-read)")

        tf, wl = os.path.join(d, "teams.json"), os.path.join(d, "wall.json")
        clock = [1764700000.0]
        wall = server.RaceTeamWall(wl, log=logs.append, now=lambda: clock[0])
        rt = server.RaceTeams(tf, log=logs.append, now=lambda: clock[0], wall=wall, words=w)
        rt.refresh(force=True)
        wall.refresh(force=True)

        def ans(t, p, m, name=""):
            return rt.answer(t, p, m, name)

        assert ans(10670, create_req("Team Fuck", "TF"), 1001)[0] == blob.u32(1001, 4)
        assert ans(10670, create_req("Good", "OK", motto="mierda"), 1001)[0] == blob.u32(1001, 4)
        r, info = ans(10725, blob.string("Puta Racing") + blob.string("OK"), 1001)
        assert r[:8] == blob.u32(1, 0) and "(word)" in info, info
        assert ans(10725, blob.string("Fine") + blob.string("cum"), 1001)[0][:8] == blob.u32(0, 1)
        assert ans(10670, create_req("Wall Team", "WT"), 1001, "Tom")[0][:8] == blob.u32(1001, 0)
        assert ans(10671, blob.u32(0, 0, 1000, 0), 2001, "Ana")[0][:8] == blob.u32(2001, 0)
        r, info = ans(10682, blob.u32(0, 0, 1000) + blob.string("shit") + blob.string("") + blob.u32(0), 1001)
        assert r == blob.u32(1001) and "not changed (word)" in info and rt.data["teams"]["1000"]["motto"] == ""
        print("ok: word list on create (4), name check and edit (not stored)")

        r, info = ans(10690, blob.u32(0, 0, 1000), 1001)
        assert read_wall(r) == (1001, [], 300) and info == "rt 10690 wall: team 1000, 0 posts", info
        assert ans(10690, blob.u32(0, 0, 0), 900009)[0] == blob.u32(900009, 0, 300)
        assert ans(10689, wall_req("hi"), 900009) == (blob.u32(900009, 2),
                                                    "rt 10689 wall post: member 900009 refused (not in a team)")
        r, info = ans(10689, wall_req("  Hello team!  ", team=4242), 1001)     # another team's id: own team
        assert r == blob.u32(1001, 0) and info == "rt 10689 wall post: team 1000 member 1001 ok (len 11)", info
        assert ans(10689, wall_req("again"), 1001) == (blob.u32(1001, 2),
                                                       "rt 10689 wall post: team 1000 member 1001 rate")
        clock[0] += 10
        r, info = ans(10689, wall_req("eres un cabrón"), 1001)
        assert r == blob.u32(1001, 1) and info.endswith("refused (word)") and "cabr" not in info, info
        assert ans(10689, wall_req("GAMETEXT_RACE_TEAMS_X"), 1001)[0] == blob.u32(1001, 1)
        assert ans(10689, wall_req(" \t "), 1001)[0] == blob.u32(1001, 2)
        assert ans(10689, wall_req("x" * 300), 2001)[0] == blob.u32(2001, 0)
        r, _ = ans(10690, blob.u32(0, 0, 1000), 2001)
        rtid, posts, poll = read_wall(r)
        assert rtid == 2001 and poll == 300 and posts == [
            (1764700000, 1001, "Hello team!", "Tom"), (1764700010, 2001, "x" * 200, "Ana")], posts
        assert not any("Hello team" in l for l in logs)
        print("ok: 10689 post (0, 1, 2; own team; 200 characters) and 10690 read back")

        for i in range(40):                         # 30 an hour, then the oldest go past 50
            clock[0] += 11
            want = 0 if i < 29 else 2
            assert ans(10689, wall_req(f"p{i}"), 1001)[0] == blob.u32(1001, want), i
        clock[0] += 3600
        for i in range(25):
            clock[0] += 11
            assert ans(10689, wall_req(f"q{i}"), 2001)[0] == blob.u32(2001, 0), i
        posts = wall.posts(1000)
        assert len(posts) == 50 and posts[-1]["text"] == "q24" and posts[0]["text"] == "p4", posts[0]   # 56 stored: Hello, x, p0-p28, q0-q24
        saved = json.load(open(wl))
        assert len(saved["walls"]["1000"]) == 50 and saved["next_id"] == 57, saved["next_id"]
        print("ok: rate limit (1 per 10 s, 30 an hour) and the last 50 kept")

        friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
        times = server.Times(os.path.join(d, "times.json"), None, "PRR", False,
                             server_key=server.load_server_key(os.path.join(d, "server.key")),
                             members_path=os.path.join(d, "members.json"),
                             usernames_path=os.path.join(d, "usernames.json"))
        ka, kb = "a" * 15 + "1", "b" * 15 + "2"
        ma, _mb = times.member_id(ka), times.member_id(kb)
        times.admins = frozenset({ma})

        def web(method, what, key, body=None, query=None):
            h = {"Cookie": f"prr_session={friends.new_session(key)}", "X-PRR": "1"}
            raw = json.dumps(body).encode() if body is not None else b""
            return server.web_answer(method, "/prr/api/" + what, query or {}, h, raw, "9.9.9.9", times, friends,
                                     now=clock[0])

        saved_rt = server.RACE_TEAMS[0]
        try:
            server.RACE_TEAMS[0] = rt
            assert web("GET", "admin/rtwall", kb)[0] == 403
            code, _h, data, _i = web("GET", "admin/rtwall", ka)
            assert code == 200 and data["walls"] == [{"team": 1000, "name": "Wall Team", "posts": 50,
                                                      "last": posts[-1]["time"]}], data
            code, _h, data, info = web("GET", "admin/rtwall", ka, query={"team": ["1000"]})
            assert code == 200 and data["name"] == "Wall Team" and len(data["posts"]) == 50, data
            assert data["posts"][0]["text"] == "q24" and data["posts"][0]["member"] is True     # newest first
            pid = data["posts"][0]["id"]
            assert web("POST", "admin/rtwall", kb, {"team": 1000, "action": "clear"})[0] == 403
            assert web("POST", "admin/rtwall", ka, {"team": 1000, "action": "delete"})[0] == 400
            code, _h, data, info = web("POST", "admin/rtwall", ka, {"team": 1000, "action": "delete", "post": pid})
            assert code == 200 and data["deleted"] == 1 and f"admin {ma}: team 1000 post {pid} deleted" in info
            assert "q24" not in info and len(wall.posts(1000)) == 49
            assert web("POST", "admin/rtwall", ka, {"team": 1000, "action": "delete", "post": pid})[0] == 404
            code, _h, data, info = web("POST", "admin/rtwall", ka, {"team": 1000, "action": "clear"})
            assert code == 200 and data["deleted"] == 49 and "wall cleared (49 post(s))" in info, info
            assert wall.posts(1000) == [] and json.load(open(wl))["walls"] == {}
            server.RACE_TEAMS[0] = server.RaceTeams(tf, log=logs.append)          # no wall: off
            assert web("GET", "admin/rtwall", ka)[0] == 404
        finally:
            server.RACE_TEAMS[0] = saved_rt
        print("ok: admin view, delete a post, clear the wall")

        clock[0] += 60
        assert ans(10689, wall_req("bye"), 1001)[0] == blob.u32(1001, 0)
        ans(10674, blob.u32(0, 0), 1001)
        r, info = ans(10674, blob.u32(0, 0), 2001)
        assert "team deleted, wall removed" in info and wall.posts(1000) == [], info
        assert json.load(open(wl))["walls"] == {}
        print("ok: the wall goes with its team")

        assert ans(10670, create_req("Again", "AG"), 1001)[0][:8] == blob.u32(1001, 0)
        clock[0] += 60
        assert ans(10689, wall_req("one"), 1001)[0] == blob.u32(1001, 0)
        open(wl, "w").write("{bad")
        os.utime(wl, ns=(9, 9 * 10**9))
        wall.refresh(force=True)
        assert "posts refused" in logs[-1], logs[-1]
        clock[0] += 60
        r, info = ans(10689, wall_req("two"), 1001)
        assert r == blob.u32(1001, 2) and "wall file is bad" in info, info
        r, _ = ans(10690, blob.u32(0, 0, 1001), 1001)
        assert [p[2] for p in read_wall(r)[1]] == ["one"]         # the last good copy still answers
        assert open(wl).read() == "{bad"
        for bad, why in (({"walls": {"x": []}}, "team id"), ({"walls": {"1": [{"id": 1}]}}, "time"),
                         ({"walls": {"1": [{"id": 1, "time": 1, "author": 5, "text": "y" * 201}]}}, "at most"),
                         ({"next": 1}, "unknown key")):
            try:
                server.RaceTeamWall.parse(bad)
                raise AssertionError(f"accepted {bad}")
            except ValueError as e:
                assert why in str(e), (why, e)
        print("ok: wall file format; a bad wall file refuses posts and is not overwritten")

        ns = argparse.Namespace(answer=True, ghosts="x", omp_results="x", race_teams=None,
                                race_teams_wall=wl, race_teams_words=None,
                                **{m: None for m in server.ANSWER_FLAGS if m != "race_teams"},
                                **{m: False for m in server.REPORT_MODES})
        assert "needs --race-teams" in server.start_refused(ns)
        ns.race_teams = tf
        assert server.start_refused(ns) is None
        print("ok: --race-teams-wall needs --race-teams")


def main():
    teams_checks()
    wall_checks()
    ex = server.RaceTeamsTest.parse(json.load(open(EXAMPLE)))
    assert ex["team"]["id"] == 900001 and ex["goal"]["score_type"] == 6 and ex["members"] == set()
    assert ex["goal"]["end"] - ex["goal"]["start"] == 7 * 86400
    g = json.load(open(EXAMPLE))["goal"]
    for bad, why in ((cfg(x=1), "unknown key"), (cfg(members=[1001], leave=[1001]), "in both"),
                     (cfg(members=["1001"]), "member ids"),
                     (cfg(goal=dict(g, score_type=10)), "score_type"),
                     (cfg(goal=dict(g, start="2026-11-25")), "YYYY-MM-DD"),
                     (cfg(goal=dict(g, end="2026-11-24 00:00")), "after start"),
                     (cfg(team={"id": 1, "name": "x" * 65, "tag": ""}), "at most 64"), ([], "JSON object")):
        try:
            server.RaceTeamsTest.parse(bad)
            raise AssertionError(f"accepted {str(bad)[:60]}")
        except ValueError as e:
            assert why in str(e), (why, e)
    print("ok: file format")

    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "rt.json")
        logs = []
        rt = server.RaceTeamsTest(f, log=logs.append)
        rt.refresh(force=True)
        assert rt.answer(10673, b"", 1001) == (None, "rt 10673 schedule: not answered"), logs
        json.dump(cfg(members=[1001], leave=[2001]), open(f, "w"))
        rt.refresh(force=True)
        assert "1 member(s), 1 leaving" in logs[-1], logs

        r, info = rt.answer(10673, blob.u32(0, 0), 1001)
        x = Reader(r)
        assert x.u32() == 1001 and x.u32() == 1
        rec = [x.u32() for _ in range(15)]
        assert rec[:6] == [1, 0, 1, ex["goal"]["start"], ex["goal"]["end"], 6] and rec[6:] == [0] * 9, rec
        assert x.str() == "TieredRewards:\n1,0,0,0\nTeamGoals:\n10,0,0,0\n"
        x.done()
        assert info == "rt 10673 schedule: goal 1 job 1", info

        r, info = rt.answer(10675, blob.u32(0, 0, 0xFFFFFFFF), 1001)
        x = Reader(r)
        assert [x.u32() for _ in range(4)] == [1001, 1, 900001, 0]
        assert [x.str() for _ in range(4)] == ["PRR Test Team", "PRRT", "", ""]
        assert [x.u32() for _ in range(4)] == [0, 0, 0, 0] and x.str() == ""
        assert [x.u32() for _ in range(5)] == [0] * 5
        x.done()
        assert rt.answer(10675, blob.u32(1001, 0, 900001), 1001)[0] is not None
        assert rt.answer(10675, blob.u32(1001, 0, 77), 1001)[0] is None
        assert rt.answer(10675, blob.u32(0, 0, 0xFFFFFFFF), 2001)[0] == blob.u32(2001, 0, 0)
        assert rt.answer(10673, b"", 2001)[0] is None
        assert rt.answer(10673, b"", 2002)[0] is None

        race = blob.u32(1001, 0, 1, 900001, 3, 0, 65371, 0, 0, 0, 0, 0, 0, 0)
        assert rt.answer(10676, race, 1001)[0] == blob.u32(1001, 3, 3, 1)
        r, info = rt.answer(10676, race, 1001)
        assert r == blob.u32(1001, 6, 6, 1) and "+3 = 6" in info, info
        print("ok: 10673, 10675, 10676 replies")

        open(f, "w").write("{bad")
        os.utime(f, ns=(1, 10**9))
        rt.refresh(force=True)
        assert "keeping the last good copy" in logs[-1] and rt.answer(10673, b"", 1001)[0] is not None
        print("ok: bad file keeps the last good copy")

        key = server.load_server_key(os.path.join(d, "server.key"))
        times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                             members_path=os.path.join(d, "members.json"),
                             usernames_path=os.path.join(d, "usernames.json"))
        server.answer_for(request((10459, 1603, blob.u32(0))), times)      # gets a member id
        sync = request((10673, 3645, blob.u32(0, 0)), (10675, 4465, blob.u32(0, 0, 0xFFFFFFFF)),
                       (10669, 3616, blob.u32(0)))
        saved = server.RACE_TEAMS_TEST[0]
        try:
            server.RACE_TEAMS_TEST[0] = None
            reply, info = server.answer_for(sync, times)
            assert reply is None, info                                  # option off: no reply, as before
            assert "rt 10673 schedule: not answered; rt 10675 team info: not answered; " \
                   "rt 10669 team list: not answered" in info, info
            m = times.member_id(server.player_key(blob.unwrap(sync)[0], times.server_key))
            json.dump(cfg(members=[m]), open(f, "w"))
            server.RACE_TEAMS_TEST[0] = server.RaceTeamsTest(f, log=logs.append)
            server.RACE_TEAMS_TEST[0].refresh(force=True)
            reply, info = server.answer_for(sync, times)
            p = payloads(reply)
            assert len(p) == 3 and p[0][:8] == blob.u32(m, 1) and p[1][:12] == blob.u32(m, 1, 900001) \
                and p[2] == b"", p
            assert "rt 10673 schedule: goal 1 job 1" in info and "rt 10669 team list: not answered" in info
            json.dump(cfg(members=[m + 1]), open(f, "w"))
            os.utime(f, ns=(2, 2 * 10**9))
            server.RACE_TEAMS_TEST[0].refresh(force=True)
            reply, info = server.answer_for(sync, times)
            assert reply is None, info                                  # not listed: nothing answered
        finally:
            server.RACE_TEAMS_TEST[0] = saved
        print("ok: answer_for answers listed members only")

        saved_teams = server.RACE_TEAMS[0]
        try:
            server.RACE_TEAMS[0] = server.RaceTeams(os.path.join(d, "teams.json"), log=logs.append)
            server.RACE_TEAMS[0].refresh(force=True)
            reply, info = server.answer_for(sync, times)                # probe off: teams answer
            p = payloads(reply)
            assert len(p) == 3 and p[0] == b"" and p[1] == blob.u32(m, 0, 0) and p[2] == blob.u32(m, 0), p
            assert "rt 10675 team info: not in a team" in info and "rt 10669 team list: 0 team(s)" in info, info
            json.dump(cfg(members=[m]), open(f, "w"))
            os.utime(f, ns=(3, 3 * 10**9))
            server.RACE_TEAMS_TEST[0] = server.RaceTeamsTest(f, log=logs.append)
            server.RACE_TEAMS_TEST[0].refresh(force=True)
            reply, info = server.answer_for(sync, times)                # listed: the probe's team
            p = payloads(reply)
            assert p[1][:12] == blob.u32(m, 1, 900001) and p[2] == blob.u32(m, 0), p

            wall = server.RaceTeamWall(os.path.join(d, "wall.json"), log=logs.append)   # v6.94: wall
            server.RACE_TEAMS[0] = server.RaceTeams(os.path.join(d, "teams.json"), log=logs.append, wall=wall)
            server.RACE_TEAMS[0].refresh(force=True)
            server.RACE_TEAMS_TEST[0] = saved
            server.answer_for(request((10670, 3600, create_req("Sync Team", "ST"))), times)
            both = request((10690, 3700, blob.u32(m, 0, 1000)), (10689, 3701, wall_req("first post", 1000)))
            reply, info = server.answer_for(both, times)
            p = payloads(reply)
            assert p[1] == blob.u32(m, 0), p                    # the post, in its own place
            _rt, posts, _poll = read_wall(p[0])
            assert [q[2] for q in posts] == ["first post"], posts     # handled before the read
            assert info.index("rt 10689 wall post") < info.index("rt 10690 wall: team 1000, 1 posts"), info
        finally:
            server.RACE_TEAMS[0] = saved_teams
            server.RACE_TEAMS_TEST[0] = saved
        print("ok: answer_for with --race-teams; 10689 before 10690")
    print("all checks passed")


if __name__ == "__main__":
    main()
