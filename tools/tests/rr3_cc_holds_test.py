#!/usr/bin/env python3
"""Checks the held results of tools/rr3_cc_server.py v5.84 (issue #606,
docs/cheat-detection.md) with made-up data (no game, no HTTP):
- t2: a new best more than 7% under the fastest other visible time, on an
  event with 5+ visible entries, is held: the owner sees it, others see
  the owner's previous best (or nothing), no mail, band counts follow;
  with fewer entries, or a smaller gap, nothing is held;
- t2 release: when another player's new best brings the field within 7%,
  the held time is released (the "field caught up");
- t4: a WTT time without a ghost of that lap is held and released when
  the matching ghost is kept (Ghosts.link -> Times.ghost_arrived);
- t6: a WTT PR off the field's usual PR for the car is held;
- a banned member or a tester is never held (already hidden); a tester's
  rows: owner and friends only; no prize, withheld like a ban;
- WTT prize list: a held time's event is left out (not marked sent) and
  paid once approved;
- approve / reject: by `approve|reject member N event E time T` lines in
  --lb-banned (HiddenList actions; a line for another time does nothing),
  and by the admin API (POST /prr/api/admin/held, admins only; the line is
  written to the file); reject brings the previous best back and drops
  the ghost of the rejected time;
- --held-report: read-only, lists the held time with its lines;
- OMP: a forfeit win shows no time (O4); own time vs another phone's view
  by more than 1 s (O2) and a late finish report (O3) mark the record
  "disputed".
v5.86 (#606 phase 2):
- --lb-floors: a Time Trial time under its track's floor is held (t3); an
  OMP time under laps x the track's floor is DNF (O1), said in the settle
  log; the file is re-read when it changes, bad lines skipped;
- --floors-suggest: 0.9 x the fastest trusted lap per track with 5+
  trusted times (ghost-backed, not held, not banned; OMP: 2+ finishers,
  not disputed, no forfeit), written to its own file, stores unchanged;
- T5 (log only): ghost_path(), and a ghost whose line is more than 10%
  shorter than the event's median gets a "ghost speed" note.
v5.87: no t1 hold (a WTT time outside its week is shown, but gets no gold);
t4 accepts a stored ghost at least as fast; stored t1 / stuck t4 holds go
at start; no speed note; the admin page's "Open in game" mail, and admins
get hidden mail and ghosts; v5.88: and the Ghost Challenge rival row (10516);
v5.94: an admin's leaderboard (10477) has every stored time, hidden ones
marked "[held]", "[banned]"..., so the row opens Ghost Challenge.
v7.36 (#1653): Times.has_row(), the prize list's check, gives what rows()
gave for every key and event (held, tester, bad entry, event 18130).
v5.97: t7, a result sent without a PRR User-Agent is held (any event, no
automatic release); --no-hold-no-ua and --no-lb-holds turn it off; through
HTTP, a sync with the tag stores the time shown, one without it held.
v6.13: through the build gate, an iPhone sync with an allowed iOS label
(from 68 or the cache) and no tag is not held; an Android one without the
tag still is.
v6.14 (#771): t8, a new best whose car stats (10451 stats: top speed, 0-60,
braking, grip) differ from the usual stats for the car and PR (5+ other
trusted members agreeing) is held, the stats in the note, held_list and
--held-report; an honest record is not; too few trusted records, testers'
and banned members' records and held records don't make a usual value;
--no-hold-stats turns it off; a restart rebuilds the table from
--race-history. t9 (log only): a ghost whose sustained top speed is more
than 5% over the median of the same car's trusted ghosts gets a note.
v6.37 (#771): t9 holds: a ghost more than 2 s above 1.05 x the median top
speed of the car's trusted ghosts on the event (else the car's cap, its
highest event median) holds the time, whether the ghost comes before or
after it; a wall bounce is not held; an approved time is not held again;
--no-hold-ghost-top; --held-report and --ghost-top-report (read-only).
v6.21 (#771): t8 holds only better stats (one better, none worse; top
speed 2 %, the others 3 %): worse and mixed records are not held, records
like two players' modified-car records are; --stats-report has its totals first and last
and lists "would be held" apart from "differ, not held".
v6.21 (#771): t8 holds only better stats (one better, none worse; top
speed 2 %, the others 3 %): worse and mixed records are not held, records
like two players' modified-car records are; --stats-report has its totals first and last
and lists "would be held" apart from "differ, not held".
v7.30 (#1629 B): --ghost-top-report prints the same as v7.29 (kept here as a
reference) with no top_tops pass over the index per ghost.

Usage: python3 tools/tests/rr3_cc_holds_test.py
"""
import json
import os
import statistics
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change

EVENT, WTT, CAR, CAR2 = 3642, 74842, 194, 54
T0 = 1_800_000_000
LOG = []


class Clock:
    """A clock that moves 2 s per call, so the lists re-read at once."""
    t = 0.0

    def __call__(self):
        Clock.t += 2.0
        return Clock.t


def history(*races):
    """A 10451 payload: races = (event, time ms, car, PR)."""
    out = struct.pack("<I", len(races))
    for ev, ms, car, pr in races:
        out += blob.RACE_RECORD.pack(7469, ev, blob.MODE_TIME_TRIAL, 0, 0, 0, ms, 0, 0, car, 0, pr, 0, 0, 0, 0, 0)
    return out


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"),
                     mail=server.Mail(os.path.join(d, "mail.json")))
friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
keys = [f"h:{c * 64}" for c in "abcdefgh"]
kA, kB, kC, kD, kE, kF, kG, kH = keys
mA, mB, mC, mD, mE, mF, mG, mH = (times.add_member(k) for k in keys)
times.usernames.update({k: n for k, n in zip(keys, ["Ace", "Bee", "Cee", "Dee", "Eve", "Fay", "Gus", "Hal"])})
friends.pairs[frozenset((kA, kB))] = 0
lbfile, tfile, afile = (os.path.join(d, n) for n in ("lb-banned.txt", "lb-testers.txt", "lb-admins.txt"))
banned = server.HiddenList(lbfile, log=LOG.append, clock=Clock(), label="lb-banned", diff=True, actions=True)
testers = server.HiddenList(tfile, log=LOG.append, clock=Clock(), label="lb-testers", diff=True)
admins = server.HiddenList(afile, log=LOG.append, clock=Clock(), label="lb-admins", diff=True)
times.lb_banned, times.friends, times.testers, times.admins = banned, friends, testers, admins
ghosts = server.Ghosts(os.path.join(d, "ghosts"), "http://x")
times.ghosts = ghosts


def board(viewer, event=EVENT):
    rows, me = times.rows(event, viewer)
    return [(r["s1"], r["i88"]) for r in rows], me


# --- t2: a field of 5 around 51 s; A's previous 52 s --------------------------------
times.data[str(EVENT)] = {k: {"name": "", "time_ms": ms, "car": CAR, "pr": 29.6, "date": "2026-11-10"}
                          for k, ms in ((kA, 52000), (kB, 51491), (kC, 51800), (kD, 52500), (kE, 53000))}
assert times.add_history(history((EVENT, 29907, CAR, 29.6)), kA, now=T0) == 1
e = times.data[str(EVENT)][kA]
assert e["held"] == ["t2"] and e["prev"]["time_ms"] == 52000 and e["held_at"] == T0, e
assert any("held: 29907 ms (t2)" in n for n in times.notes), times.notes
assert board(kA)[0][0] == ("Ace", 29907)                       # the owner sees the held time
assert ("Ace", 52000) in board(kC)[0] and ("Ace", 29907) not in board(kC)[0]   # others: the previous best
assert ("Ace", 52000) in [(r["s1"], r["i88"]) for r in times.rows(EVENT, kB, friends_ok=True)[0]]   # friends too
assert times.hide_kind(kA, kC, EVENT) == "held" and times.hide_kind(kA, kA, EVENT) is None
gp = struct.pack("<III", mA, EVENT, server.NO_CAR)


class FakeGhosts:
    def find(self, member, event, car):
        return b"GHOST" if member == mA else None


assert server.ghost_reply(gp, mC, times, FakeGhosts())[1].endswith("none (hidden)")   # the held time's ghost
assert server.ghost_reply(gp, mA, times, FakeGhosts())[1].endswith("sent 5 bytes")
# a held new best mails nobody
assert times.mail.since(kB, 0) == [] and times.mail.since(kC, 0) == []
# a 6% gap or a small field: not held
times.data["9001"] = {k: {"name": "", "time_ms": 60000, "car": CAR, "pr": 30, "date": "x"} for k in (kB, kC, kD, kE)}
assert times.add_history(history((9001, 56500, CAR, 30)), kF, now=T0) == 1 and not times.held(kF, 9001)
times.data["9002"] = {k: {"name": "", "time_ms": 60000, "car": CAR, "pr": 30, "date": "x"} for k in (kB, kC, kD)}
assert times.add_history(history((9002, 40000, CAR, 30)), kF, now=T0) == 1 and not times.held(kF, 9002)
# a new event with no previous best: others see nothing at all
times.data["9003"] = {k: {"name": "", "time_ms": 60000, "car": CAR, "pr": 30, "date": "x"} for k in (kB, kC, kD, kE)}
times.add_history(history((9003, 40000, CAR, 30)), kF, now=T0)
assert times.held(kF, 9003) == ["t2"] and "Fay" not in [n for n, _t in board(kC, 9003)[0]]
grp = blob.u32(0, 1, 9003, 0xFFFFFFFF)
assert server.group_answer(grp, times, kC) == server.groups_reply(4)
assert server.group_answer(grp, times, kF) == server.groups_reply(5)

# --- t2 release: the field catches up -----------------------------------------------
times.add_history(history((9003, 42500, CAR, 30)), kG, now=T0 + 60)      # G is also 7% under the visible 60 s
assert times.held(kG, 9003) == ["t2"] and times.held(kF, 9003) == ["t2"]  # a held time doesn't release another
# an admin approves G (shown to all): F's field is now 42.5 s, and 40 s is within 7% of it
assert times.admin_act("approve", mG, 9003, 42500, "test") is None
assert not times.held(kG, 9003) and not times.held(kF, 9003)
assert any("released: 40000 ms (field caught up)" in n for n in times.notes), times.notes
assert any("released: 42500 ms (approved by test)" in n for n in times.notes), times.notes

# --- t4 / t6 on a WTT; v5.87: no t1 --------------------------------------------------------
times.wtt = lambda ev: (T0 - 86400, T0 + 5 * 86400) if ev == WTT else None
times.data[str(WTT)] = {k: {"name": "", "time_ms": ms, "car": CAR, "pr": 51.17, "date": "2026-11-10"}
                        for k, ms in ((kB, 69866), (kC, 70273), (kD, 71619), (kE, 71797))}
times.add_history(history((WTT, 70500, CAR, 51.17)), kG, now=T0)        # in the week, no ghost yet: t4
assert times.held(kG, WTT) == ["t4"], times.held(kG, WTT)
times.add_history(history((WTT, 70400, CAR, 51.17)), kH, now=T0 + 3600)
assert times.held(kH, WTT) == ["t4"], times.held(kH, WTT)
times.add_history(history((WTT, 69000, CAR, 72.09)), kF, now=T0)        # upgraded car: t6 (and t4)
assert times.held(kF, WTT) == ["t4", "t6"], times.held(kF, WTT)
# v5.87: after the WTT's end + 6 h, with a ghost already stored: not held at all (t1 is gone)
ghosts.ghosts[f"{mE}_{WTT}"] = {"lap_ms": 71000, "car": CAR}
times.add_history(history((WTT, 71000, CAR, 51.17)), kE, now=T0 + 6 * 86400 + 3600)
assert not times.held(kE, WTT) and times.data[str(WTT)][kE]["t"] == T0 + 6 * 86400 + 3600
# v5.87: a stored ghost at least as fast counts (CC keeps only the fastest ghost)
ghosts.ghosts[f"{mA}_{WTT}"] = {"lap_ms": 70000, "car": CAR}
times.add_history(history((WTT, 70450, CAR, 51.17)), kA, now=T0)
assert not times.held(kA, WTT)
# t4 release: the matching ghost is kept (10694); v5.87: or a faster one
times.notes = []
assert "released: 70500 ms (ghost arrived)" in times.ghost_arrived(mG, WTT, 70500)
assert not times.held(kG, WTT)
assert times.ghost_arrived(mH, WTT, 99999) == "" and times.held(kH, WTT) == ["t4"]       # a slower lap: no
# v5.87 start-up migration: a stored t1 goes; a t4 whose stored ghost is now as fast goes
times.data[str(WTT)][kD].update(held=["t1"], held_at=T0)
ghosts.ghosts[f"{mC}_{WTT}"] = {"lap_ms": 70273, "car": CAR}
times.data[str(WTT)][kC].update(held=["t4"], held_at=T0)
assert times.recheck_all() == 2 and not times.held(kD, WTT) and not times.held(kC, WTT)
assert times.held(kH, WTT) == ["t4"] and times.held(kF, WTT) == ["t4", "t6"]

# --- prize list: a held WTT time is left out until approved ------------------------
ecsv = os.path.join(d, "prize-events.csv")
write(ecsv, f"event_id,start,end\n{WTT},{T0 - 7 * 86400},{T0 - 3600}\n")
prizes = server.PrizeList(ecsv, os.path.join(d, "prize-sent.json"))
assert prizes.window(WTT) == (T0 - 7 * 86400, T0 - 3600) and prizes.window(1) is None
r, info = prizes.reply(mH, kH, times, T0)
assert r == blob.u32(0) and f"held [{WTT}]" in info, info
assert str(WTT) not in prizes.sent.get(str(mH), {})
# v5.87: a time set outside the week (+6 h) is shown but earns no gold, and isn't marked sent
r, info = prizes.reply(mE, kE, times, T0)
assert r == blob.u32(0) and f"set outside the week [{WTT}]" in info and str(WTT) not in prizes.sent.get(str(mE), {}), info
assert ("Eve", 71000) in board(kB, WTT)[0]                                  # shown to everyone
r, info = prizes.reply(mB, kB, times, T0)                                   # an entry from before v5.84 (no "t")
assert r == blob.u32(1, WTT), info

# --- approve / reject by lines in --lb-banned -----------------------------------------
write(lbfile, f"approve member {mH} event {WTT} time 11111   # another time: does nothing\n")
assert times.apply_actions() == 0 and times.held(kH, WTT) == ["t4"]
write(lbfile, f"approve member {mH} event {WTT} time 70400   # test\n")
assert times.apply_actions() == 1 and not times.held(kH, WTT)
assert any("1 approve/reject line(s)" in t for t in LOG), LOG
assert times.apply_actions() == 0                                         # the line stays, acts once
r, info = prizes.reply(mH, kH, times, T0)
assert r == blob.u32(1, WTT), info                                          # paid once approved
# reject: F's t4/t6 time on the WTT goes (no previous best there), its ghost too
os.makedirs(ghosts.dir, exist_ok=True)
ghosts.ghosts[f"{mF}_{WTT}"] = {"lap_ms": 69000, "car": CAR, "ghost_id": "g", "date": "x"}
write(os.path.join(ghosts.dir, f"{mF}_{WTT}.bin"), "x")
with open(lbfile, "a") as f:
    f.write(f"reject member {mF} event {WTT} time 69000\n")
assert times.apply_actions() == 1 and kF not in times.data[str(WTT)]
assert f"{mF}_{WTT}" not in ghosts.ghosts and not os.path.exists(os.path.join(ghosts.dir, f"{mF}_{WTT}.bin"))

# --- banned members and testers are never held; testers: owner and friends only, no prize -
write(tfile, f"member {mA}\n")
assert times.tester(kA) and times.hide_kind(kA, kC) == "tester" and times.hide_kind(kA, kA) is None
assert not times.hidden(kA, kB, friends_ok=True) and times.hidden(kA, kC, friends_ok=True)
times.add_history(history((WTT, 50000, CAR, 99.0)), kA, now=T0 + 30 * 86400)   # breaks every rule
assert not times.held(kA, WTT) and "Ace" not in [n for n, _t in board(kC, WTT)[0]]
assert times.prize_block(kA) == "tester"
r, info = prizes.reply(mA, kA, times, T0)
assert r == blob.u32(0) and "withheld" in info, info
# v7.36 (#1653): has_row() (the prize list's check) = rows()[1] >= 0 for every
# key on every event: held, tester, outside the week, a bad entry, event 18130
times.data.setdefault("18130", {})[kB] = dict(times.data[str(WTT)][kB])
times.data[str(WTT)]["h:bad"] = {"name": "", "time_ms": -5, "car": CAR, "pr": 30}
keys = {k for ev in times.data.values() for k in ev} | {"h:none"}
for ev in list(times.data) + ["424242"]:
    for k in keys:
        assert times.has_row(int(ev), k) == (times.rows(int(ev), k)[1] >= 0), (ev, k)
assert not times.has_row(18130, kB) and not times.has_row(WTT, "h:bad") and times.has_row(WTT, kA)
del times.data["18130"], times.data[str(WTT)]["h:bad"]
write(tfile, "")

# --- admin API ---------------------------------------------------------------------------
times.data["9004"] = {k: {"name": "", "time_ms": 60000, "car": CAR, "pr": 30, "date": "x"} for k in (kB, kC, kD, kE)}
times.data["9004"][kF] = {"name": "", "time_ms": 59000, "car": CAR, "pr": 30, "date": "x"}
times.add_history(history((9004, 30000, CAR, 30)), kF, now=T0)
assert times.held(kF, 9004) == ["t2"]
tA = friends.new_session(kA, T0)
tC = friends.new_session(kC, T0)


def api(method, what, token, body=None):
    hdr = {"Cookie": f"{server.COOKIE}={token}", "X-PRR": "1"}
    return server.web_answer(method, server.WEB_PREFIX + "api/" + what, {}, hdr,
                             json.dumps(body).encode() if body is not None else b"", "1.2.3.4", times, friends,
                             now=T0)


assert api("GET", "admin/held", tA)[0] == 403 and "admin" not in api("GET", "me", tA)[2]
write(afile, f"member {mA}\n")
assert api("GET", "me", tA)[2].get("admin") is True and "admin" not in api("GET", "me", tC)[2]
code, _h, data, info = api("GET", "admin/held", tA)
assert code == 200 and sorted((h["member"], h["event"], h["time_ms"]) for h in data["held"]) == [
    (mA, EVENT, 29907), (mF, 9004, 30000)], data
h = next(h for h in data["held"] if h["member"] == mF)
assert h["prev_ms"] == 59000 and h["field_best_ms"] == 60000 and h["field_n"] == 4 and h["reasons"], h
assert api("POST", "admin/held", tC, {"action": "approve", "member": mF, "event": 9004, "time_ms": 30000})[0] == 403
assert api("POST", "admin/held", tA, {"action": "approve", "member": mF, "event": 9004, "time_ms": 1})[0] == 404
code, _h, data, info = api("POST", "admin/held", tA, {"action": "reject", "member": mF, "event": 9004,
                                                      "time_ms": 30000})
assert code == 200, (code, data, info)
assert times.data["9004"][kF]["time_ms"] == 59000 and not times.held(kF, 9004)     # previous best back
assert f"reject member {mF} event 9004 time 30000   # by member {mA}" in open(lbfile).read()
code, _h, data, info = api("POST", "admin/held", tA, {"action": "ban", "member": mF, "event": 9004, "time_ms": 0})
assert code == 200 and times.member_banned(mF) == "lb-banned", (code, data)
assert f"member {mF}   # banned on the admin page" in open(lbfile).read()
# v5.87 "Open in game": a mail from the held member on that event to the admin's own game; admins
# get it although the sender is hidden (F is banned now), and the held / banned ghost too
times.data["9005"] = {k: {"name": "", "time_ms": 60000, "car": CAR, "pr": 30, "date": "x"} for k in (kB, kC, kD, kE)}
times.add_history(history((9005, 30000, CAR, 30)), kG, now=T0)
assert times.held(kG, 9005) == ["t2"]
assert api("POST", "admin/held", tC, {"action": "mail", "member": mG, "event": 9005, "time_ms": 30000})[0] == 403
assert api("POST", "admin/held", tA, {"action": "mail", "member": mG, "event": 9005, "time_ms": 1})[0] == 404
code, _h, data, info = api("POST", "admin/held", tA, {"action": "mail", "member": mG, "event": 9005, "time_ms": 30000})
assert code == 200, (code, data)
box = times.mail.since(kA, 0)
assert box[0]["event"] == 9005 and box[0]["sender"] == kG and box[0]["lap_ms"] == 30000, box
assert server.mail_reply(blob.u32(0), kA, times)[1].endswith(f"sent {len(box)}")
times.mail.add(kC, 9004, kF, 30000, CAR, now=T0)                       # a non-admin: a banned sender stays hidden
times.mail.add(kA, 9004, kF, 30000, CAR, now=T0)                       # the admin gets it
assert server.mail_reply(blob.u32(0), kC, times)[1].endswith("sent 0")
assert server.mail_reply(blob.u32(0), kA, times)[1].endswith(f"sent {len(times.mail.since(kA, 0))}")


class AnyGhost:
    def find(self, member, event, car):
        return b"GHOST"


gp9005 = struct.pack("<III", mG, 9005, server.NO_CAR)
assert server.ghost_reply(gp9005, mA, times, AnyGhost())[1].endswith("sent 5 bytes")      # admin
assert server.ghost_reply(gp9005, mC, times, AnyGhost())[1].endswith("none (hidden)")     # anyone else
# v5.88: the Ghost Challenge screen's 10516 rows: the admin gets the held rival's real time
mr = blob.u32(0, 1, 9005, 2, mA, mG)
body, info = server.member_rows_reply(mr, kA, times)
assert info.endswith("sent 1 (admin)") and struct.pack("<I", 30000) in body, info         # A has no time on 9005
mr = blob.u32(0, 1, 9005, 2, mC, mG)
assert server.member_rows_reply(mr, kC, times)[1].endswith("sent 1"), "non-admin: own row only"
mr = blob.u32(0, 1, 9004, 2, mA, mF)                                                # a banned rival
assert server.member_rows_reply(mr, kA, times)[1].endswith("sent 1 (admin)")
gpF = struct.pack("<III", mF, 9004, server.NO_CAR)
assert server.ghost_reply(gpF, mA, times, AnyGhost())[1].endswith("sent 5 bytes")         # banned F: admin too
# v5.94: the admin's leaderboard (10477) shows the held and the banned times, marked; others don't
rows, _me = server.leaderboard_rows(9005, kA, times)
held_row = next(r for r in rows if r["i18"] == mG)
assert held_row["s1"].endswith(" [held]") and held_row["i88"] == 30000 and held_row["i84"] == 0, held_row
assert all(not r["s1"].endswith("]") for r in rows if r["i18"] != mG), rows
rows, _me = server.leaderboard_rows(9005, kC, times)
assert mG not in [r["i18"] for r in rows] and not any("[" in r["s1"] for r in rows), rows
assert [r["s1"] for r in server.leaderboard_rows(9005, kC, times)[0]] == [r["s1"] for r in times.rows(9005, kC)[0]]
rows, _me = server.leaderboard_rows(9004, kA, times)
assert next(r for r in rows if r["i18"] == mF)["s1"].endswith(" [banned]"), rows
assert mF not in [r["i18"] for r in server.leaderboard_rows(9004, kC, times)[0]]

# --- --held-report (read-only) -----------------------------------------------------------
times.save()
times.save_members()
before = open(times.path).read()
times.save_usernames()
rep = server.held_report(times.path, times.members_path, times.usernames_path, ghosts.dir, banned=(mF,))
assert open(times.path).read() == before
assert rep.startswith("held report: 2 held time(s)"), rep            # A on 3642, G on 9005 (F rejected)
assert f"member {mA} Ace, event {EVENT}: 29.907 s" in rep and f"approve member {mA} event {EVENT} time 29907" in rep
assert "previous best 52.000 s" in rep and "fastest 51.491 s" in rep, rep

# --- OMP: forfeit (O4), disputes (O2, O3) ---------------------------------------------------
store = server.OmpStore(None, None, b"k" * 32, log=LOG.append)
store.started(7, [(mA, 1), (mB, 2)], 11, 24, 3, T0)
store.report(7, [(mA, 1, 95000, 0), (mB, 2, 0xFFFFFFFF, 0)], 11, 24, 3, T0 + 20, sender=mA)
store.report(7, [(mA, 1, 95000, 0), (mB, 2, 0xFFFFFFFF, 0)], 11, 24, 3, T0 + 31, sender=mB)
rec = store.records[-1]
assert server.omp_forfeit(rec) is rec["players"][0] and not rec.get("disputed"), rec
assert server.time_fields(rec, rec["players"][0]) == {"time_ms": None, "forfeit": True}
assert server.time_fields(rec, rec["players"][1]) == {"time_ms": None}
# O2: A says 300 s, B saw A at 310 s; O3: C's finish report came 200 s after start + its 302 s
store.started(7, [(mA, 1), (mB, 2), (mC, 3)], 12, 24, 3, T0 + 1000)
rows = [(mA, 1, 300000, 0), (mB, 1, 301000, 0), (mC, 1, 302000, 0)]
store.report(7, rows, 12, 24, 3, T0 + 1310, sender=mA)
store.report(7, [(mA, 1, 310000, 0)] + rows[1:], 12, 24, 3, T0 + 1311, sender=mB)
store.report(7, rows, 12, 24, 3, T0 + 1000 + 302 + 200, sender=mC)   # 502 s > 302 + 180
rec = store.records[-1]
d2 = {x["member"]: x["why"] for x in rec.get("disputed", [])}
assert set(d2) == {mA, mC} and "saw 310000 ms" in d2[mA] and "slow motion" in d2[mC], rec.get("disputed")
assert server.omp_forfeit(rec) is None
assert rec.get("ranked") is False and not rec["players"][0].get("rating_after")

# --- v5.86: floors (T3, O1) -----------------------------------------------------------------
from rr3_ghost_sample import make_ghost  # noqa: E402

eidx = os.path.join(d, "event-index.csv")
write(eidx, "event_id,series_id,series_key,series_name,tier_id,event_no,track,laps,type\n"
      f"9100,1,S,S,1,1,Laguna Seca,1,13\n9101,1,S,S,1,2,Laguna Seca,1,13\n9102,1,S,S,1,3,Spa,1,13\n")
ffile = os.path.join(d, "lb-floors.csv")
write(ffile, "kind,key,floor_ms\ntt,Laguna Seca,60000\nomp,24,80000\nomp,x,1\n")
server.FLOORS[0] = server.Floors(ffile, eidx, log=LOG.append, clock=Clock())
assert server.FLOORS[0].tt_floor(9101) == 60000 and server.FLOORS[0].tt_floor(9102) is None
assert server.FLOORS[0].omp_floor(24) == 80000 and any("line 4 not understood" in t for t in LOG), LOG
times.add_history(history((9101, 48640, CAR, 30)), kC, now=T0)          # an empty event: only t3 can catch it
assert times.held(kC, 9101) == ["t3"], times.held(kC, 9101)
times.add_history(history((9100, 61000, CAR, 30)), kC, now=T0)
assert not times.held(kC, 9100)
assert server.omp_time_ok(3 * 85000, 3, 24) and not server.omp_time_ok(3 * 75000, 3, 24)
assert server.omp_time_ok(3 * 75000, 3, 26) and server.omp_time_ok(3 * 75000, 3)    # other track / no track
store2 = server.OmpStore(None, None, b"k" * 32, log=LOG.append)
store2.started(8, [(mA, 1), (mB, 2)], 21, 24, 3, T0)
rows = [(mA, 1, 225000, 0), (mB, 1, 260000, 0)]                        # A: 75 s a lap on track 24
store2.report(8, rows, 21, 24, 3, T0 + 300, sender=mA)
note = store2.report(8, rows, 21, 24, 3, T0 + 301, sender=mB)
rec = store2.records[-1]
assert [(p["member"], p["status"]) for p in rec["players"]] == [(mB, "finished"), (mA, "dnf")], rec
assert "under the track minimum: 225000 ms" in note, note
write(ffile, "kind,key,floor_ms\n")                                    # emptied: re-read, no floors
assert server.FLOORS[0].tt_floor(9101) is None and server.omp_time_ok(3 * 75000, 3, 24)
server.FLOORS[0] = None

# --- v5.86: --floors-suggest (read-only on the stores) ---------------------------------------
fs = os.path.join(d, "fs")
os.makedirs(os.path.join(fs, "ghosts"))
fdata = {"9100": {}, "9102": {}}
fmembers = {}
fg = {}
for i in range(6):
    k, m, t = f"h:{i}", 2000 + i, 80000 + 1000 * i
    fmembers[k] = m
    fdata["9100"][k] = {"name": "", "time_ms": t, "car": CAR, "pr": 30, "date": "x"}
    fg[f"{m}_9100"] = {"lap_ms": t, "car": CAR}
fdata["9100"]["h:5"]["held"] = ["t2"]                                    # held: left out
fdata["9100"]["h:9"] = {"name": "", "time_ms": 40000, "car": CAR, "pr": 30, "date": "x"}   # no ghost: left out
fmembers["h:9"] = 2009
fdata["9102"]["h:0"] = {"name": "", "time_ms": 90000, "car": CAR, "pr": 30, "date": "x"}  # one time only
fg["2000_9102"] = {"lap_ms": 90000, "car": CAR}
for name, obj in (("times.json", fdata), ("members.json", {"members": fmembers}),
                  ("ghosts/index.json", {"ghosts": fg})):
    write(os.path.join(fs, name), json.dumps(obj))
res = os.path.join(fs, "results.jsonl")
recs = [dict(id=i, track=24, laps=3, players=[dict(member=2000, status="finished", time_ms=270000 + i),
                                               dict(member=2001, status="finished", time_ms=280000)])
        for i in range(3)]
recs.append(dict(id=9, track=24, laps=3, players=[dict(member=2002, status="finished", time_ms=100000),
                                                   dict(member=2003, status="left")]))     # a forfeit: left out
write(res, "\n".join(json.dumps(r) for r in recs) + "\n")
before = open(os.path.join(fs, "times.json")).read()
out = os.path.join(fs, "floors.csv")
line = server.floors_suggest(os.path.join(fs, "times.json"), os.path.join(fs, "members.json"),
                             os.path.join(fs, "ghosts"), eidx, res, out, left_out={2004})
assert open(os.path.join(fs, "times.json")).read() == before
got = list(server.csv.DictReader(open(out)))
assert [(r["kind"], r["key"], r["floor_ms"], r["fastest_member"], r["times"]) for r in got] == [
    ("omp", "24", "81000", "2000", "6")], (got, line)          # Laguna Seca: only 4 trusted times, Spa 1
assert "1 OMP track(s)" in line and "2 track(s) with fewer than 5" in line, line
# with min_times 4 Laguna Seca qualifies (2000..2003; 2004 left out, 2005 held, 2009 no ghost)
server.floors_suggest(os.path.join(fs, "times.json"), os.path.join(fs, "members.json"), os.path.join(fs, "ghosts"),
                      eidx, res, out, left_out={2004}, min_times=4)
got = {(r["kind"], r["key"]): r for r in server.csv.DictReader(open(out))}
assert got[("tt", "Laguna Seca")]["floor_ms"] == "72000" and got[("tt", "Laguna Seca")]["times"] == "4", got
assert got[("omp", "24")]["floor_ms"] == "81000" and ("tt", "Spa") not in got, got        # 270000 / 3 x 0.9

# --- v5.86: T5 ghost speed (log only) --------------------------------------------------------------
g5 = server.Ghosts(os.path.join(d, "g5"), "http://x")
for i in range(3):
    body = make_ghost(event=9200, lap_ms=60000, samples=280)
    write(os.path.join(g5.dir, f"{3000 + i}_9200.bin"), "")
    with open(os.path.join(g5.dir, f"{3000 + i}_9200.bin"), "wb") as f:
        f.write(body)
    g5.ghosts[f"{3000 + i}_9200"] = {"lap_ms": 60000, "car": CAR}
p = server.ghost_path(make_ghost(event=9200, lap_ms=60000, samples=280))
assert abs(p - 279 * 2 ** 0.5) < 1e-3, p
with open(os.path.join(g5.dir, "3009_9200.bin"), "wb") as f:
    f.write(make_ghost(event=9200, lap_ms=48000, samples=280))           # the same line driven in 48 s
g5.ghosts["3009_9200"] = {"lap_ms": 48000, "car": CAR}
n5 = g5.speed_note("3009_9200", 9200, 48000)
assert n5 == "", n5                                                      # v5.87: no speed note (lap time only)
assert g5.speed_note("3000_9200", 9200, 60000) == ""                     # a normal one: nothing
assert g5.ghosts["3001_9200"]["path"] == round(p, 1)                     # kept in the index
with open(os.path.join(g5.dir, "3010_9200.bin"), "wb") as f:
    f.write(make_ghost(event=9200, lap_ms=60000, samples=200))           # a cut track: 199 / 279 = 29% shorter
g5.ghosts["3010_9200"] = {"lap_ms": 60000, "car": CAR}
n5 = g5.speed_note("3010_9200", 9200, 60000)
assert "ghost path 29% shorter" in n5 and "speed" not in n5, n5

# --- v5.97: t7, a result sent without a PRR User-Agent -------------------------------------
import contextlib, http.client, http.server, io, threading  # noqa: E401,E402
kI, kJ = "h:" + "i" * 64, "h:" + "j" * 64
mI, mJ = times.add_member(kI), times.add_member(kJ)
assert times.add_history(history((9300, 60000, CAR, 30)), kI, now=T0, client_ok=False) == 1
assert times.held(kI, 9300) == ["t7"], times.held(kI, 9300)
assert any("held: 60000 ms (t7)" in n for n in times.notes), times.notes
assert [ms for _n, ms in board(kI, 9300)[0]] == [60000]                    # the owner sees it
assert board(kJ, 9300)[0] == []                                          # others: nothing (no previous best)
times.recheck(9300)
assert times.held(kI, 9300) == ["t7"]                                    # no automatic release
assert times.add_history(history((9301, 60000, CAR, 30)), kI, now=T0) == 1 and not times.held(kI, 9301)
times.hold_no_ua = False                                                 # --no-hold-no-ua
assert times.add_history(history((9302, 60000, CAR, 30)), kI, now=T0, client_ok=False) == 1
assert not times.held(kI, 9302)
times.hold_no_ua, times.holds = True, False                              # --no-lb-holds
assert times.add_history(history((9303, 60000, CAR, 30)), kI, now=T0, client_ok=False) == 1
assert not times.held(kI, 9303)
times.holds = True
assert server.HOLD_REASONS["t7"].startswith("sent without a PRR User-Agent")
rep7 = server.held_report(times.path, times.members_path, times.usernames_path, ghosts.dir)
assert f"member {mI}" in rep7 and "sent without a PRR User-Agent" in rep7, rep7


def sync(android_id, event, ms):
    """A sync with one 10451 Time Trial result."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    p = history((event, ms, CAR, 30))
    return blob.wrap(blob.wrap(h + blob.u32(10451, 4933, 0, len(p)) + p, 1), 2)


d7 = tempfile.mkdtemp()
t7 = server.Times(os.path.join(d7, "times.json"), None, "PRR", False, server_key=key,
                  members_path=os.path.join(d7, "members.json"))
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, t7))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
out7 = io.StringIO()


def post(body, ua):
    c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
    with contextlib.redirect_stdout(out7):
        c.request("POST", "/CC_Sync.php", body, {"User-Agent": ua} if ua else {})
        r = c.getresponse()
        r.read()
    c.close()
    return r.status


UA = "RealRacing3/14.0.1 [PRR b55-stable] Dalvik/2.1.0 (Linux; U; Android 14)"
assert post(sync("1111111111111111", 9400, 61000), UA) == 200
assert post(sync("2222222222222222", 9400, 62000), None) == 200                    # no User-Agent
assert post(sync("3333333333333333", 9400, 63000), "Dalvik/2.1.0 (Linux; U; Android 14)") == 200   # no PRR tag
httpd.shutdown()
k1, k2, k3 = (server.private_player_key(key, "a", a) for a in ("1111111111111111", "2222222222222222",
                                                              "3333333333333333"))
ev = t7.data["9400"]
assert "held" not in ev[k1], ev[k1]
assert ev[k2]["held"] == ["t7"] and ev[k3]["held"] == ["t7"], ev
assert "(t7)" in out7.getvalue(), out7.getvalue()

# --- v6.13: t7 doesn't hold a sync that passed the build gate with an iOS label --------------
import zlib  # noqa: E402
import rr3_build_policy as policy  # noqa: E402
assert tuple(map(int, server.VERSION.split("."))) >= (6, 13), server.VERSION
assert server.t7_client_ok(UA, None, False)                              # the PRR tag, gate or not
assert server.t7_client_ok(None, "PRR i13-beta", True)                   # allowed iOS label
assert not server.t7_client_ok(None, "PRR i13-beta", False)              # no gate: nothing was checked
assert not server.t7_client_ok(None, "PRR b55-stable", True)             # Android label, no tag
assert not server.t7_client_ok("Dalvik/2.1.0", None, True)
assert not server.t7_client_ok(None, "PRR i13-test", True)               # not an iOS label


def stats68(label):
    """A type-68 payload with a build label (as in rr3_cc_stats_test.py)."""
    line = f"RealRacing3/14.0.1 [{label}]".encode()
    return struct.pack("<I", 400) + zlib.compress(line + struct.pack("<II", 1793440052, 1793440122) + b"\0" * 300)


def sync_a(android_id, event, ms, label):
    """An Android sync: subsync 68 with label, then one 10451 Time Trial result."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    p, s68 = history((event, ms, CAR, 30)), stats68(label)
    return blob.wrap(blob.wrap(h + blob.u32(68, 0, 0, len(s68)) + s68 + blob.u32(10451, 4933, 0, len(p)) + p, 1), 2)


def sync_i(idfv, event, ms, label):
    """An iPhone sync (header as in rr3_cc_stats_test.py): 68 with label if any, one 10451 result."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.realracing3.inc")
    entries = [(1, idfv), (3, "00000000-0000-0000-0000-000000000000"), (6, ""), (5, ""), (4, "abc"), (2, "")]
    h += blob.u32(len(entries)) + b"".join(blob.u32(t) + blob.string(v) for t, v in entries)
    h += b"".join(blob.string(x) for x in ("iOS", "iPhone17,1", "26.0.1")) + blob.u32(0xFFFFFFFF)
    p = history((event, ms, CAR, 30))
    body = blob.u32(10451, 4933, 0, len(p)) + p
    if label:
        s68 = stats68(label)
        body = blob.u32(68, 0, 0, len(s68)) + s68 + body
    return blob.wrap(blob.wrap(h + body, 1), 2)


d13 = tempfile.mkdtemp()
allow13 = os.path.join(d13, "allow.txt")
write(allow13, "PRR b55-stable\nPRR i13-beta\n")
gate13 = policy.BuildGate(policy.BuildAllowlist(allow13, log=lambda m: None))
t13 = server.Times(os.path.join(d13, "times.json"), None, "PRR", False, server_key=key,
                   members_path=os.path.join(d13, "members.json"))
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, t13, build_policy=gate13))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
out7 = io.StringIO()
IOS_UA = "RealRacing3/1 CFNetwork/3826.500.111.2.2 Darwin/24.4.0"         # what the iPhone app sends
I1, I2 = "1e2d3c4b-0000-4000-8000-0123456789ab", "2e2d3c4b-0000-4000-8000-0123456789ab"
assert post(sync_i(I1, 9500, 61000, "PRR i13-beta"), IOS_UA) == 200            # iOS label from 68
assert post(sync_i(I1, 9501, 61000, None), IOS_UA) == 200                      # iOS label from the cache
assert post(sync_a("4444444444444444", 9500, 62000, "PRR b55-stable"), None) == 200   # Android, no UA tag
assert post(sync_a("5555555555555555", 9500, 63000, "PRR b55-stable"), UA) == 200     # Android with the tag
assert post(sync_i(I2, 9500, 64000, "PRR i12-beta"), IOS_UA) == 403            # not allowed: refused by the gate
httpd.shutdown()
log13 = out7.getvalue()
assert "build PRR i13-beta (68)" in log13 and "build PRR i13-beta (cached)" in log13, log13
kI1 = server.private_player_key(key, "i", I1.upper())
k4, k5 = (server.private_player_key(key, "a", a) for a in ("4444444444444444", "5555555555555555"))
assert kI1 in t13.data["9500"], (kI1, t13.data["9500"].keys())
assert "held" not in t13.data["9500"][kI1], t13.data["9500"][kI1]
assert "held" not in t13.data["9501"][kI1], t13.data["9501"][kI1]
assert t13.data["9500"][k4]["held"] == ["t7"], t13.data["9500"][k4]
assert "held" not in t13.data["9500"][k5], t13.data["9500"][k5]
assert len(t13.data["9500"]) == 3, t13.data["9500"].keys()

# --- v6.14 (#771): t8, modified car stats ---------------------------------------------------
HONEST, FAST = (0.0, 225.0, 3.1, 110.0, 1.2), (0.0, 316.4, 2.5, 110.0, 1.2)


def history8(*races):
    """A 10451 payload: races = (event, time ms, car, PR, stats (5 floats))."""
    out = struct.pack("<I", len(races))
    for ev, ms, car, pr, st in races:
        out += blob.RACE_RECORD.pack(7469, ev, blob.MODE_TIME_TRIAL, 0, 0, 0, ms, 0, 0, car, 0, pr, *st)
    return out


d8 = tempfile.mkdtemp()
rh8 = os.path.join(d8, "race-history.jsonl")


def times8():
    t = server.Times(os.path.join(d8, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d8, "members.json"))
    t.lb_banned = server.HiddenList(os.path.join(d8, "lb-banned.txt"), log=LOG.append, clock=Clock(),
                                    label="lb-banned", diff=True, actions=True)
    t.testers = server.HiddenList(os.path.join(d8, "lb-testers.txt"), log=LOG.append, clock=Clock(),
                                  label="lb-testers", diff=True)
    return t


write(os.path.join(d8, "lb-testers.txt"), "")
write(os.path.join(d8, "lb-banned.txt"), "")
t8 = times8()
rh = server.RaceHistory(rh8)
k8 = ["h:" + f"{i:064x}" for i in range(1, 36)]
m8 = [t8.add_member(k) for k in k8]


def send8(i, ev, ms, car, pr, st):
    p = history8((ev, ms, car, pr, st))
    rh.add(blob.race_history(p), m8[i], now=T0)
    return t8.add_history(p, k8[i], now=T0)


for i in range(5):                                      # 5 honest players: no usual yet for the 1st, never held
    assert send8(i, 9600, 60000 + i, CAR, 51.2, HONEST) == 1
    assert t8.held(k8[i], 9600) == [], t8.data["9600"][k8[i]]
assert t8.car_stats.usual(CAR, 51.2)[1] == 5
assert send8(5, 9600, 60500, CAR, 51.2, (0.0, 225.0004, 3.1, 110.0, 1.2)) == 1     # honest (rounding): not held
assert t8.held(k8[5], 9600) == []
assert send8(6, 9600, 59000, CAR, 51.2, FAST) == 1                                  # a speed cheat: held t8
e8 = t8.data["9600"][k8[6]]
assert e8["held"] == ["t8"] and e8["stats"] == [316.4, 2.5, 110.0, 1.2] and e8["stats_usual"] == [225.0, 3.1, 110.0, 1.2], e8
assert e8["stats_n"] == 6, e8
assert any("t8" in n and "top speed 316.4 (usual 225)" in n and "0-60 2.5 (usual 3.1)" in n
           and "braking" not in n for n in t8.notes), t8.notes
assert (FAST[1:] not in t8.car_stats.seen[(CAR, 51.2)]), t8.car_stats.seen          # a held record teaches nothing
assert send8(7, 9601, 70000, CAR, 51.2, (0.0, 229.0, 3.1, 110.0, 1.2)) == 1         # top speed +1.8 %: under 2 %
assert t8.held(k8[7], 9601) == []
assert send8(8, 9601, 70100, CAR, 51.2, (0.0, 225.0, 3.1, 110.0, 1.25)) == 1        # grip +4 %: held
assert t8.held(k8[8], 9601) == ["t8"]
h8 = [h for h in t8.held_list() if h["member"] == m8[6]][0]
assert h8["stats"] == [316.4, 2.5, 110.0, 1.2] and h8["stats_usual"][0] == 225.0 and h8["stats_n"] == 6, h8
# the same car at another PR, or another car: no usual value yet, not held
assert send8(9, 9600, 59100, CAR, 52.0, FAST) == 1 and t8.held(k8[9], 9600) == []
assert send8(10, 9600, 59101, CAR2, 51.2, FAST) == 1 and t8.held(k8[10], 9600) == []
# too few trusted records (4 at car 300 PR 40): not held
for i in range(11, 15):
    assert send8(i, 9602, 60000 + i, 300, 40.0, HONEST) == 1
assert send8(15, 9602, 59500, 300, 40.0, FAST) == 1 and t8.held(k8[15], 9602) == []
# testers and banned members don't train: 5 testers + 5 banned send FAST at car 301 PR 40,
# then 4 honest send HONEST: no usual value, so an honest player and a cheat are not held
write(os.path.join(d8, "lb-testers.txt"), "".join(f"member {m8[i]}\n" for i in range(16, 21)))
write(os.path.join(d8, "lb-banned.txt"), "".join(f"member {m8[i]}\n" for i in range(21, 26)))
t8.testers.refresh(), t8.lb_banned.refresh()
for i in range(16, 26):
    send8(i, 9603, 50000 + i, 301, 40.0, FAST)
assert len(t8.car_stats.seen[(301, 40.0)][FAST[1:]]) == 10                         # kept, left out when asked
assert t8.car_stats.usual(301, 40.0, t8.member_trusted) is None
assert send8(26, 9603, 60000, 301, 40.0, HONEST) == 1 and t8.held(k8[26], 9603) == []
assert send8(27, 9603, 50001, 301, 40.0, FAST) == 1 and t8.held(k8[27], 9603) == []
# a ban takes effect at once: ban 2 of the 6 honest members of car 194 PR 51.2 -> 4 trusted < 5
write(os.path.join(d8, "lb-banned.txt"), "".join(f"member {m8[i]}\n" for i in list(range(21, 26)) + [0, 1]))
t8.lb_banned.refresh()
assert t8.car_stats.usual(CAR, 51.2, t8.member_trusted, skip=m8[28]) is None
write(os.path.join(d8, "lb-banned.txt"), "".join(f"member {m8[i]}\n" for i in range(21, 26)))
t8.lb_banned.refresh()
# --no-hold-stats: off
t8.hold_stats = False
assert send8(28, 9604, 48000, CAR, 51.2, FAST) == 1 and t8.held(k8[28], 9604) == []
t8.hold_stats = True
# --held-report shows the stats
rep8 = server.held_report(os.path.join(d8, "times.json"), os.path.join(d8, "members.json"),
                          os.path.join(d8, "usernames.json"))
assert "car stats: top speed 316.4 (usual 225)" in rep8, rep8
# approve drops the stats from the entry
assert t8.admin_act("approve", m8[8], 9601, 70100, "test") is None
assert "stats" not in t8.data["9601"][k8[8]] and "held" not in t8.data["9601"][k8[8]]
# restart: the table comes back from --race-history (held and rejected records left out)
write(os.path.join(d8, "lb-banned.txt"), "".join(f"member {m8[i]}\n" for i in range(21, 26))
      + f"reject member {m8[9]} event 9600 time 59100\n")
t8b = times8()
t8b.lb_banned.refresh(), t8b.testers.refresh()
server.RaceHistory(rh8, each=t8b.learn_history)
assert t8b.car_stats.usual(CAR, 51.2, t8b.member_trusted)[0] == HONEST[1:], t8b.car_stats.seen
assert m8[6] not in t8b.car_stats.seen[(CAR, 51.2)].get(FAST[1:], ()), t8b.car_stats.seen   # held: left out
assert (CAR, 52.0) not in t8b.car_stats.seen, t8b.car_stats.seen                             # rejected: left out
assert m8[8] in t8b.car_stats.seen[(CAR, 51.2)][(225.0, 3.1, 110.0, 1.25)]                 # approved: learnt
assert t8b.add_history(history8((9605, 47000, CAR, 51.2, FAST)), k8[28], now=T0) == 1
assert t8b.held(k8[28], 9605) == ["t8"]
assert t8b.add_history(history8((9605, 61000, CAR, 51.2, HONEST)), k8[27], now=T0) == 1
assert t8b.held(k8[27], 9605) == []


def send8b(i, ev, ms, st):
    p = history8((ev, ms, CAR, 51.2, st))
    rh.add(blob.race_history(p), m8[i], now=T0)
    return t8b.add_history(p, k8[i], now=T0)


# v6.21: only better stats are held (usual: 225 mph, 0-60 3.1 s, braking 110 ft, grip 1.2 g)
assert send8b(29, 9606, 61000, (0.0, 200.0, 3.5, 120.0, 1.1)) == 1      # worse on every stat: not held
assert t8b.held(k8[29], 9606) == []
assert send8b(30, 9606, 61001, (0.0, 235.0, 3.1, 110.0, 1.1)) == 1      # mixed (top +4 %, grip -8 %): not held
assert t8b.held(k8[30], 9606) == []
assert send8b(31, 9606, 61002, (0.0, 225.0, 2.8, 110.0, 2.7)) == 1      # like the flagged stats: 0-60 and grip better
assert t8b.held(k8[31], 9606) == ["t8"]
assert send8b(32, 9606, 61003, (0.0, 225.0, 3.1, 31.8, 20.7)) == 1      # like player B: braking and grip better
assert t8b.held(k8[32], 9606) == ["t8"]
assert send8b(33, 9606, 61004, (0.0, 229.0, 3.03, 108.0, 1.22)) == 1    # all better but within the margins
assert t8b.held(k8[33], 9606) == []
assert server.stats_better((225, 3.1, 110, 1.2), (225, 3.0, 106, 1.2)) == [1, 2]     # 0-60 -3.2 %, braking -3.6 %
assert server.stats_worse((225, 3.1, 110, 1.2), (225, 3.2, 110, 1.2)) == [1]         # 0-60 +3.2 %

# --stats-report: read-only, what t8 would hold in --race-history
before = open(rh8).read()
sr = server.stats_report(rh8, os.path.join(d8, "times.json"), os.path.join(d8, "members.json"),
                         untrusted={m8[i] for i in range(16, 26)}, rejected={(m8[9], 9600, 59100)})
assert open(rh8).read() == before
assert f"member {m8[6]} event 9600: 59.000 s car 194 PR 51.2 (stored best now, held): top speed 316.4 (usual 225)" in sr, sr
assert f"member {m8[8]} event 9601" in sr and f"member {m8[28]} event 9604" in sr, sr      # approved / t8 off: listed
assert f"member {m8[7]} " not in sr and f"member {m8[27]} " not in sr, sr                  # within 2 % / no usual
assert sr.startswith("stats report: ") and sr.splitlines()[-1] == sr.splitlines()[0], sr     # totals first and last
assert "5 would be held (t8: better, none worse), 5 of them the member's stored best now; 2 differ, not held" \
    in sr, sr
held_part, other_part = sr.split("\ndiffer, not held (worse or mixed):")
assert f"member {m8[31]} event 9606" in held_part and f"member {m8[32]} event 9606" in held_part, sr
assert f"member {m8[29]} event 9606" in other_part and f"member {m8[30]} event 9606" in other_part, sr

# --- v6.14 (#771): t9, ghost top speed; v6.37 holds ------------------------------------------
top = server.ghost_top_speed(make_ghost(event=9700, lap_ms=60000, samples=280))
assert abs(top - 2 ** 0.5 * 1000 / 208) < 1e-3, top                                   # 6.8 m/s
g9 = server.Ghosts(os.path.join(d8, "g9"), "http://x")
for i in range(9):
    with open(os.path.join(g9.dir, f"{4000 + i}_9700.bin"), "wb") as f:
        f.write(make_ghost(event=9700, car=CAR, lap_ms=60000 + i, samples=280))
    g9.ghosts[f"{4000 + i}_9700"] = {"lap_ms": 60000 + i, "car": CAR}
with open(os.path.join(g9.dir, "4100_9700.bin"), "wb") as f:
    f.write(make_ghost(event=9700, car=CAR, lap_ms=50000, samples=280, scale=1.2))    # +20 %
g9.ghosts["4100_9700"] = {"lap_ms": 50000, "car": CAR}
n9 = g9.top_note("4100_9700", 9700, CAR)
assert ("ghost top speed 8.2 m/s (29 km/h), +20.0% over the 90th percentile 6.8 of 9 trusted ghosts of car 194 "
        "on the event, 57.") in n9 and n9.endswith(" s above 7.1 m/s, t9)"), n9
assert g9.last_top["above_s"] > 50 and g9.last_top["scope"] == "event", g9.last_top
assert g9.top_note("4000_9700", 9700, CAR) == ""                                      # an honest one
assert g9.ghosts["4001_9700"]["top"] == round(top, 2)                                 # kept in the index
g9.trusted = lambda m, ev, lap: m >= 4002     # 7 trusted left, no other event of the car: no cap, no check
assert g9.top_note("4100_9700", 9700, CAR) == "" and g9.last_top is None
assert g9.top_note("4100_9700", 9700, CAR2) == ""                                     # another car: none
g9.trusted = t8.ghost_trusted                                                          # Times decides
assert "+20.0%" in g9.top_note("4100_9700", 9700, CAR)
write(os.path.join(d8, "lb-banned.txt"), "member 4000\nmember 4001\n")                 # 2 banned: 7 left
t8.lb_banned.refresh()
assert g9.top_note("4100_9700", 9700, CAR) == ""

# v6.37: seconds above the limit, not one number
lim = 1.05 * top
assert server.ghost_time_above(make_ghost(event=9700, lap_ms=60000, samples=280), lim) == 0
spike = make_ghost(event=9700, lap_ms=60000, samples=280, fast=(100, 103, 1.5))      # 0.6 s at +50 %: a bounce
assert 0 < server.ghost_time_above(spike, lim) <= 1.2, server.ghost_time_above(spike, lim)
assert abs(server.ghost_top_speed(spike) - top) < 1e-3                                # p98: not even logged
hack = dict(fast=(40, 160, 1.09))                                                      # 25 s at +9 % (like player A)
a_h = server.ghost_time_above(make_ghost(event=9700, lap_ms=60000, samples=280, **hack), lim)
assert 24 < a_h < 25.5, a_h

d9 = tempfile.mkdtemp()
write(os.path.join(d9, "lb-banned.txt"), "")
write(os.path.join(d9, "lb-testers.txt"), "")
t9 = server.Times(os.path.join(d9, "times.json"), None, "PRR", False, server_key=key,
                  members_path=os.path.join(d9, "members.json"))
t9.lb_banned = server.HiddenList(os.path.join(d9, "lb-banned.txt"), log=LOG.append, clock=Clock(),
                                 label="lb-banned", diff=True, actions=True)
t9.testers = server.HiddenList(os.path.join(d9, "lb-testers.txt"), log=LOG.append, clock=Clock(),
                               label="lb-testers", diff=True)
gh = server.Ghosts(os.path.join(d9, "ghosts"), "http://x")
t9.ghosts, gh.trusted = gh, t9.ghost_trusted
k9 = ["h:" + f"{i:064x}" for i in range(100, 160)]
HONEST = list(range(9)) + list(range(14, 45))           # v6.96: 40, so 4 kept cheats stay under 10 %
m9 = [t9.add_member(k) for k in k9]
EV = 9800


def ghost9(i, lap, ev=EV, car=CAR, **kw):
    name = f"{m9[i]}_{ev}"
    with open(os.path.join(gh.dir, name + ".bin"), "wb") as f:
        f.write(make_ghost(event=ev, car=car, lap_ms=lap, samples=280, **kw))
    gh.ghosts[name] = {"lap_ms": lap, "car": car, "date": "2026-11-20"}
    return name


def send9(i, ms, ev=EV, car=CAR):
    return t9.add_history(history((ev, ms, car, 30)), k9[i], now=T0)


for i in HONEST:                                        # 40 honest players, ghost first
    ghost9(i, 60000 + i)
    assert send9(i, 60000 + i) == 1 and t9.held(k9[i], EV) == []
ghost9(9, 59000, **dict(fast=(100, 103, 1.5)))           # a wall bounce: shown
assert send9(9, 59000) == 1 and t9.held(k9[9], EV) == []
ghost9(10, 58000, **hack)                               # ghost, then the time: held t9
assert gh.top_note(f"{m9[10]}_{EV}", EV, CAR) != ""
assert send9(10, 58000) == 1 and t9.held(k9[10], EV) == ["t9"], t9.data[str(EV)][k9[10]]
e9 = t9.data[str(EV)][k9[10]]
assert 24 < e9["ghost_top"]["above_s"] < 25.5 and e9["ghost_top"]["n"] == 41, e9   # 40 honest + the bounce
assert any("held: 58000 ms (t9)" in n and "km/h" in n and "s above" in n for n in t9.notes), t9.notes
h9 = [h for h in t9.held_list() if h["member"] == m9[10]][0]
assert h9["ghost_top"]["scope"] == "event" and server.HOLD_REASONS["t9"].startswith("ghost more than 2 s"), h9
assert send9(11, 57900) == 1 and t9.held(k9[11], EV) == []      # the time, then the ghost
n = ghost9(11, 57900, **hack)
gh.top_note(n, EV, CAR)
assert gh.last_top["n"] == 42, gh.last_top              # v6.96: 10's ghost (held t9 alone) is in the pool
note = t9.ghost_top_arrived(m9[11], EV, 57900, gh.last_top)
assert "held: 57900 ms (t9, ghost arrived after the time; no previous best kept)" in note, note
assert t9.held(k9[11], EV) == ["t9"] and 57900 not in [t for t, _c, _p in t9.visible_field(EV)]
assert t9.ghost_top_arrived(m9[11], EV, 57900, gh.last_top) == ""                     # already held
assert t9.admin_act("approve", m9[11], EV, 57900, "test") is None and t9.held(k9[11], EV) == []
assert "ghost_top" not in t9.data[str(EV)][k9[11]] and t9.data[str(EV)][k9[11]]["approved"]
assert t9.ghost_top_arrived(m9[11], EV, 57900, gh.last_top) == ""                     # approved: not again
t9.hold_ghost_top = gh.hold_top = False                 # --no-hold-ghost-top
ghost9(12, 57800, **hack)
gh.top_note(f"{m9[12]}_{EV}", EV, CAR)
assert send9(12, 57800) == 1 and t9.held(k9[12], EV) == []
assert t9.ghost_top_arrived(m9[12], EV, 57800, gh.last_top) == ""
t9.hold_ghost_top = gh.hold_top = True
assert send9(13, 59500) == 1                            # a faster ghost before its time: the old time stays
ghost9(13, 57000, **hack)
gh.top_note(f"{m9[13]}_{EV}", EV, CAR)
assert t9.ghost_top_arrived(m9[13], EV, 57000, gh.last_top) == "" and t9.held(k9[13], EV) == []
assert send9(13, 57000) == 1 and t9.held(k9[13], EV) == ["t9"]
assert t9.data[str(EV)][k9[13]]["prev"]["time_ms"] == 59500
assert t9.admin_act("reject", m9[10], EV, 58000, "test") is None and k9[10] not in t9.data[str(EV)]
# fewer than 8 trusted ghosts on the event: the car's cap (its highest event median, here 9800)
gh.cap_cache = {}
for i in (0, 1):
    ghost9(i, 70000, ev=9801)
    assert send9(i, 70000, ev=9801) == 1
ghost9(2, 69000, ev=9801, **hack)
c = gh.top_check(f"{m9[2]}_9801", 9801, CAR)
assert c["scope"] == "car 9800" and c["above_s"] > 24, c
assert "(the car's cap)" in server.Ghosts.top_text(c)
assert send9(2, 69000, ev=9801) == 1 and t9.held(k9[2], 9801) == ["t9"]
ghost9(3, 69000, ev=9801, car=CAR2, **hack)             # another car with no event of 8: no check
assert gh.top_check(f"{m9[3]}_9801", 9801, CAR2) is None
assert send9(3, 69000, ev=9801, car=CAR2) == 1 and t9.held(k9[3], 9801) == []
# --held-report and --ghost-top-report (read-only)
gh.save()
hr = server.held_report(os.path.join(d9, "times.json"), os.path.join(d9, "members.json"),
                        os.path.join(d9, "usernames.json"), gh.dir)
assert "ghost more than 2 s above" in hr and "ghost top speed" in hr and "s above" in hr, hr
before = open(os.path.join(gh.dir, "index.json")).read()
gr = server.ghost_top_report(gh.dir, os.path.join(d9, "times.json"), os.path.join(d9, "members.json"),
                             os.path.join(d9, "usernames.json"), set(), EV)
assert open(os.path.join(gh.dir, "index.json")).read() == before, "report wrote the index"
assert f"member {m9[12]} " in gr and "t9 would hold; stored time 57.800 s shown" in gr, gr
assert f"member {m9[9]} " not in gr and f"event {EV} car {CAR}: " in gr, gr
assert "90th percentile top speed 6.80 m/s" in gr and "v6.37's baseline (median, held left out): 6.80 m/s" in gr, gr
assert "hold threshold -> ghosts held" in gr and "stored time held t9" in gr, gr
gr_all = server.ghost_top_report(gh.dir, os.path.join(d9, "times.json"), os.path.join(d9, "members.json"),
                                 os.path.join(d9, "usernames.json"), {m9[12]})
assert f"member {m9[2]} " in gr_all and "the car's cap: 90th percentile" in gr_all and "[untrusted]" in gr_all, gr_all

# --- v6.96 (#1341 C90): the pool keeps t9-only holds, the 90th percentile, the start re-check ---
assert server.GHOST_TOP_PCT == 0.90
assert server.ghost_top_base(range(1, 11)) == 9 and server.ghost_top_base([5]) == 5   # sorted[int(0.9*9+0.5)]
assert server.ghost_top_base(range(20)) == 17 and server.ghost_top_base([3, 1, 2]) == 3
assert server.Ghosts.top_bases({1: [1] * 7, 2: list(range(1, 11))}) == {2: (9, 10)}
e13 = t9.data[str(EV)][k9[13]]
assert e13["held"] == ["t9"] and t9.ghost_trusted(m9[13], EV, 57000)         # t9 alone: in the pool
e13["held"] = ["t9", "t2"]
assert not t9.ghost_trusted(m9[13], EV, 57000)                                 # t9 + another code: out
e13["held"] = ["t2"]
assert not t9.ghost_trusted(m9[13], EV, 57000)
e13["held"] = ["t9"]
assert t9.ghost_trusted(m9[0], EV, 60000)
# the cap is the 90th percentile too: 9801's check against 9800's pool
assert c["base"] == round(server.ghost_top_base(gh.top_tops(CAR, EV)[EV]), 2), c
# fast honest drivers (+6 %) on 9802 (8 normal): the first two are held t9 when they come (the
# pool's 90th percentile is still a normal driver's), the next two are not
EV2, CAR3 = 9802, 300                                          # another car: CAR's cap stays 9800's
for i in range(45, 53):
    ghost9(i, 61000 + i, ev=EV2, car=CAR3)
    assert send9(i, 61000 + i, ev=EV2, car=CAR3) == 1 and t9.held(k9[i], EV2) == []
for i in range(53, 57):
    ghost9(i, 59000 + i, ev=EV2, car=CAR3, scale=1.06)
    assert send9(i, 59000 + i, ev=EV2, car=CAR3) == 1
assert [t9.held(k9[i], EV2) for i in range(53, 57)] == [["t9"], ["t9"], [], []]
tops2 = gh.top_tops(CAR3, EV2)[EV2]
assert statistics.median(tops2) < 6.9 < server.ghost_top_base(tops2), tops2     # v6.37's median would hold all 4
t9.data[str(EV2)][k9[54]]["held"] = ["t9", "t2"]                 # t9 and another code: loses t9, stays held
e13r = t9.data[str(EV)][k9[13]]                                  # the cheat held t9 on 9800: kept, check updated
e13r["ghost_top"] = {"old": 1}
e11 = t9.data[str(EV)][k9[11]]                                  # approved: left alone even if marked t9
e11["held"] = ["t9"]
t9.save()
gh.save()
gr2 = server.ghost_top_report(gh.dir, os.path.join(d9, "times.json"), os.path.join(d9, "members.json"),
                              os.path.join(d9, "usernames.json"), set())
assert f"held t9 times the start re-check (v{server.VERSION}) would check: 4: 1 released, 1 lose t9 (held for another code " \
       "too), 2 keep t9" in gr2, gr2                            # 53; 54; 13 and 2 (9801, the cap)


# v7.30 (#1629 B): --ghost-top-report builds the pools once (Ghosts.top_groups), not one
# top_tops pass over the index per ghost; the output is v7.29's, line for line
def ghost_top_report_v729(ghosts_dir, times_path, members_path, usernames_path, untrusted=(), event=None):
    """v7.29's ghost_top_report (one top_tops pass over the index per ghost), kept to
    check that v7.30 (#1629 B) prints the same."""
    def load(path, default):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError, TypeError):
            return default
    members = load(members_path, {}).get("members", {})
    usernames = load(usernames_path, {})
    data = load(times_path, {})
    index = load(os.path.join(ghosts_dir, "index.json"), {}).get("ghosts", {})
    if not index:
        return f"ghost top report: no ghosts in {ghosts_dir}"
    names, stored = {}, {}
    for ev, rows in (data.items() if isinstance(data, dict) else ()):
        for k, e in (rows.items() if isinstance(rows, dict) else ()):
            m = members.get(k)
            if m and isinstance(e, dict):
                names[m] = usernames.get(k) or "(no username)"
                stored[(m, str(ev))] = e
    bad = set(untrusted)

    def trusted(m, ev, _lap):           # v6.96: as Times.ghost_trusted, a t9-only hold stays in
        e = stored.get((m, str(ev)))
        return m not in bad and not any(c != "t9" for c in ((e or {}).get("held") or ()))

    def trusted_v637(m, ev, _lap):      # v6.37 .. v6.95: every held time left out
        e = stored.get((m, str(ev)))
        return m not in bad and not (e and e.get("held"))
    g = server.Ghosts.__new__(server.Ghosts)          # the measuring methods only: no folder check, no save
    g.dir, g.ghosts, g.trusted, g.cap_cache, g.last_top = ghosts_dir, {k: dict(v) for k, v in index.items()}, \
        trusted, {}, None
    want = [k for k, v in g.ghosts.items() if isinstance(v, dict) and v.get("lap_ms")
            and (event is None or k.rpartition("_")[2] == str(event))]
    groups, flagged, measured, aboves = {}, [], 0, []
    t9 = dict(checked=0, released=0, cleared=0, kept=0)     # v6.96: the start re-check, read-only
    for k in sorted(want):
        v = g.ghosts[k]
        m, _, ev = k.rpartition("_")
        if not (m.isdigit() and ev.isdigit()):
            continue
        c = g.top_check(k, int(ev), v.get("car"))
        if c is None:
            continue
        measured += 1
        groups.setdefault((int(ev), v.get("car")), c)
        e = stored.get((int(m), ev))
        if (e and "t9" in (e.get("held") or ()) and not e.get("approved") and int(m) not in bad
                and isinstance(e.get("time_ms"), int) and v["lap_ms"] <= e["time_ms"]):
            t9["checked"] += 1
            t9["kept" if c["above_s"] > server.GHOST_TOP_HOLD_S else "released" if e["held"] == ["t9"] else "cleared"] += 1
        if c["top"] > c["limit"] or c["above_s"] > server.GHOST_TOP_HOLD_S:
            flagged.append((int(m), int(ev), v, c))
            if int(m) not in bad:
                aboves.append(c["above_s"])
    lines = [f"ghost top report (v{server.VERSION}, t9): {measured} ghost(s) measured"
             + (f" on event {event}" if event is not None else "")
             + f", {len(flagged)} over the limit (98th percentile) or more than {server.GHOST_TOP_HOLD_S:g} s above it, "
             f"{sum(1 for *_x, c in flagged if c['above_s'] > server.GHOST_TOP_HOLD_S)} t9 would hold "
             f"(limit {server.GHOST_TOP_OVER:g} x the {server.GHOST_TOP_PCT * 100:.0f}th percentile of the car's trusted "
             f"ghosts on the event, t9-held kept in, {server.GHOST_TOP_MIN}+ needed, else the car's cap)",
             f"held t9 times the start re-check (v{server.VERSION}) would check: {t9['checked']}: {t9['released']} released, "
             f"{t9['cleared']} lose t9 (held for another code too), {t9['kept']} keep t9"]
    shown = sorted({(ev, car) for _m, ev, v, _c in flagged for car in [v.get("car")]}
                   | (set(groups) if event is not None else set()))
    for ev, car in shown:
        c = groups.get((ev, car))
        if c is None:
            continue
        g.trusted = trusted_v637
        old = g.top_tops(car, ev).get(ev, [])
        g.trusted = trusted
        was = (f"v6.37's baseline (median, held left out): {statistics.median(old):.2f} m/s of {len(old)}, "
               f"limit {server.GHOST_TOP_OVER * statistics.median(old):.2f}" if len(old) >= server.GHOST_TOP_MIN
               else f"v6.37's baseline (median, held left out): fewer than {server.GHOST_TOP_MIN} on the event")
        if c["scope"] == "event":
            tops = g.top_tops(car, ev).get(ev, [])
            b = server.ghost_top_base(tops)
            lines.append(f"event {ev} car {car}: {len(tops)} trusted ghost(s), {server.GHOST_TOP_PCT * 100:.0f}th "
                         f"percentile top speed {b:.2f} m/s ({b * 3.6:.0f} km/h), limit "
                         f"{server.GHOST_TOP_OVER * b:.2f}; {was}")
        else:
            lines.append(f"event {ev} car {car}: fewer than {server.GHOST_TOP_MIN} trusted ghosts, the car's cap: "
                         f"{server.GHOST_TOP_PCT * 100:.0f}th percentile {c['base']:.2f} m/s of {c['n']} on event "
                         f"{c['scope'].split()[1]}, limit {c['limit']:.2f}; {was}")
    for m, ev, v, c in sorted(flagged, key=lambda x: (-x[3]["above_s"], x[1], x[0])):
        e = stored.get((m, str(ev)))
        state = ("no stored time" if not e else "stored time held " + ",".join(e["held"]) if e.get("held")
                 else "stored time approved" if e.get("approved") else f"stored time {e['time_ms'] / 1000:.3f} s shown")
        lines.append(f"member {m} {names.get(m, '(no username)')}{' [untrusted]' if m in bad else ''}, event {ev}, "
                     f"car {v.get('car')}: ghost {v['lap_ms'] / 1000:.3f} s kept {v.get('date', '?')}: "
                     f"{server.Ghosts.top_text(c)}: "
                     f"{'t9 would hold' if c['above_s'] > server.GHOST_TOP_HOLD_S else 'log only'}; {state}")
    if aboves:
        lines.append("hold threshold -> ghosts held (of the listed, untrusted members left out): "
                     + ", ".join(f"{s} s: {sum(1 for a in aboves if a > s)}" for s in (1, 2, 3, 5, 10)))
    return "\n".join(lines)


args9 = (gh.dir, os.path.join(d9, "times.json"), os.path.join(d9, "members.json"), os.path.join(d9, "usernames.json"))
passes = [0]
top_tops_v729 = server.Ghosts.top_tops


def top_tops_counted(self, *a, **kw):
    passes[0] += 1
    return top_tops_v729(self, *a, **kw)


server.Ghosts.top_tops = top_tops_counted
for unt, ev in ((set(), None), (set(), EV), (set(), 9801), ({m9[12]}, None), ({m9[12]}, EV), (set(), 4242)):
    passes[0] = 0
    new = server.ghost_top_report(*args9, unt, ev)
    assert passes[0] == 0, (ev, passes[0])                 # no pass per ghost (or per group)
    old = ghost_top_report_v729(*args9, unt, ev)
    assert passes[0] > 0 or ev == 4242, ev               # v7.29: one pass per ghost (none on an empty event)
    assert new == old, (ev, unt, new, old)
server.Ghosts.top_tops = top_tops_v729
assert "0 ghost(s) measured on event 4242, 0 over the limit" in new, new      # an event with no ghost
assert gr2 == server.ghost_top_report(*args9, set())
r9 = t9.recheck_t9()
assert r9["checked"] == 4 and (r9["released"], r9["cleared"], r9["kept"]) == (1, 1, 2), r9
assert t9.held(k9[53], EV2) == [] and "ghost_top" not in t9.data[str(EV2)][k9[53]]
assert any(f"member {m9[53]} event {EV2} released: " in n and f"t9 baseline changed (v{server.VERSION})" in n for n in t9.notes)
assert t9.held(k9[54], EV2) == ["t2"] and "ghost_top" not in t9.data[str(EV2)][k9[54]]
assert t9.held(k9[13], EV) == ["t9"] and e13r["ghost_top"]["above_s"] > 24 and e13r["ghost_top"]["n"] == 43, e13r
assert t9.held(k9[2], 9801) == ["t9"]
assert e11["held"] == ["t9"] and e11["approved"]                # approved: not re-checked
assert server.Times(os.path.join(d9, "times.json"), None, "PRR", False, server_key=key,
                    members_path=os.path.join(d9, "members.json")).data[str(EV2)][k9[53]].get("held") is None
del e11["held"]
t9.ghosts = None
assert t9.recheck_t9() is None                                  # no ghost store
t9.ghosts = gh


# v6.95 (#1332): held_list builds each event's field once, not once per held time on it;
# the answer is the same as v6.94's (visible_field per held time)
def held_list_v694(t):
    out = []
    for ev, rows in t.data.items():
        for k, e in rows.items():
            if not e.get("held"):
                continue
            field = t.visible_field(int(ev), k)
            prs = [p for _t, c, p in field if c == e["car"]]
            out.append((t.members.get(k, 0), int(ev), e["time_ms"], min((x for x, _c, _p in field), default=None),
                        len(field), [min(prs), max(prs)] if prs else None))
    return sorted(out)


def held_list_now(t):
    return sorted((h["member"], h["event"], h["time_ms"], h["field_best_ms"], h["field_n"], h["field_pr"])
                  for h in t.held_list())


for t in (t8, t9):
    assert t.held_list(), "no held times to compare"
    assert held_list_now(t) == held_list_v694(t), (held_list_now(t), held_list_v694(t))
# many held times on one event: entry checks grow with the event's entries, not held x entries
d94 = tempfile.mkdtemp()
t94 = server.Times(os.path.join(d94, "times.json"), None, "PRR", False, server_key=key,
                   members_path=os.path.join(d94, "members.json"))
EV94, N94 = 9700, 60
for i in range(N94):
    t94.data.setdefault(str(EV94), {})[f"h:{i + 9400:064x}"] = dict(
        name="x", time_ms=60000 + i, car=CAR, pr=51.2, date="2026-12-02", t=T0,
        **({"held": ["t2"], "held_at": T0} if i % 2 else {}))
    t94.add_member(f"h:{i + 9400:064x}")
calls = [0]
real_problem = t94.entry_problem
t94.entry_problem = lambda e: (calls.__setitem__(0, calls[0] + 1), real_problem(e))[1]
assert len(t94.held_list()) == N94 // 2
assert calls[0] == N94, calls[0]             # v6.94: (N94 // 2) x (N94 - 1) = 1,770
assert held_list_now(t94) == held_list_v694(t94)

print("rr3_cc_holds_test: all checks passed")
