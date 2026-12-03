#!/usr/bin/env python3
"""Checks that tools/rr3_cc_server.py v5.5 keeps Race Selector races
(event 18130) off the leaderboards (issue #153) with made-up requests
(no game, no HTTP):
- a 10451 upload with an 18130 result and a normal one stores only the
  normal one, and the reply still has status 1 (the game empties its queue);
- a 10694 link on 18130 answers 1 but keeps no ghost and no upload file;
- 18130 entries and ghosts already stored (before v5.5) are not sent:
  the leaderboard gets no rows (v5.30), 10476 gets "none";
- a normal event is answered as before.

Usage: python3 tools/tests/rr3_cc_selector_test.py
"""
import json
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change
from rr3_ghost_sample import make_ghost  # noqa: E402

SEL, EVENT, CAR = 18130, 65371, 483
A = "aaaaaaaaaaaaaaaa"


def request(*subs):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", A,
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


def history(*events):
    return 10451, blob.u32(len(events)) + b"".join(
        blob.RACE_RECORD.pack(7469, ev, blob.MODE_TIME_TRIAL, 0, 0, 0, 50000,
                              0, 0, CAR, 0, 50.0, 0, 0, 0, 0, 0) for ev in events)


def leaderboard(event):
    return 10477, blob.u32(0, 1, event, 1, 1, 0, 0)


def link(key, event):
    return 10694, (blob.u32(event) + blob.string(key) + blob.string("ab" * 16)
                   + blob.u32(50000, 7, CAR) + struct.pack("<4f", 1, 2, 3, 4))


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
player = server.private_player_key(key, "a", A)
# An 18130 entry stored before v5.5
with open(os.path.join(d, "times.json"), "w") as f:
    json.dump({str(SEL): {player: dict(name="old", time_ms=40000, car=CAR, pr=50.0,
                                       date="2026-10-19")}}, f)
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"))
ghosts = server.Ghosts(os.path.join(d, "ghosts"), None)

# 10451: only the normal event is stored; status 1 either way
reply, log = server.answer_for(request(history(SEL, EVENT)), times, ghosts)
assert payloads(reply) == [blob.u32(1, 0)], payloads(reply)
assert "dropped 1 Race Selector" in log and "stored 1 new" in log, log
assert player in times.data[str(EVENT)]
assert times.data[str(SEL)][player]["time_ms"] == 40000            # old entry untouched

# leaderboard: 18130 shows no rows (v5.30), the normal event the player
rows, me = times.rows(SEL, player)
assert rows == [] and me == -1
rows, me = times.rows(EVENT, player)
assert me == 0 and rows[0]["i88"] == 50000
reply, _ = server.answer_for(request(leaderboard(SEL)), times, ghosts)
assert reply is not None

# 10694 on 18130: accepted, nothing kept
member = times.member_id(player)
logs = []
for ev in (SEL, EVENT):
    k, _ = ghosts.new_slot(player, member, "127.0.0.1")
    assert ghosts.put(k, make_ghost(ev, CAR, 50000)) == 200
    reply, log = server.answer_for(request(link(k, ev)), times, ghosts)
    assert payloads(reply) == [blob.u32(1)], (ev, payloads(reply))
    logs.append(log)
assert "dropped (Race Selector)" in logs[0] and "kept" in logs[1], logs
assert f"{member}_{SEL}" not in ghosts.ghosts and f"{member}_{EVENT}" in ghosts.ghosts
assert not ghosts.slots
assert sorted(os.listdir(ghosts.dir)) == [f"{member}_{EVENT}.bin", "index.json"]

# an 18130 ghost stored before v5.5 is not sent
with open(os.path.join(ghosts.dir, f"{member}_{SEL}.bin"), "wb") as f:
    f.write(b"OLD")
ghosts.ghosts[f"{member}_{SEL}"] = dict(lap_ms=40000, car=CAR, ghost_id="x", date="2026-10-19")
assert ghosts.find(member, SEL, server.NO_CAR) is None
assert ghosts.find(member, EVENT, server.NO_CAR) == make_ghost(EVENT, CAR, 50000)
reply, log = server.answer_for(request((10476, blob.u32(0, SEL, server.NO_CAR, 1))), times, ghosts)
assert payloads(reply) == [blob.u32(0)], payloads(reply)
print("all checks passed")
