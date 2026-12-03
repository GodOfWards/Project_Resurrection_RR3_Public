#!/usr/bin/env python3
"""Checks the member ids of tools/rr3_cc_server.py --answer (issue #95)
with made-up requests (no game, no network):
- players already in the times file get ids from 1000, oldest first;
  entries keyed by name get none;
- a new player gets the next id on first contact, sent in the reply auth
  block and as i18 in their leaderboard row;
- a request without a player key gets member 1;
- ids are kept across restarts and never reused after a removal.

Usage: python3 tools/tests/rr3_cc_members_test.py
"""
import json
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

EVENT = 65371


def request(android_id, lap_ms=None):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "" if not android_id else "1234567890123",
                                           "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    subs = b""
    if lap_ms:
        rec = blob.RACE_RECORD.pack(7469, EVENT, blob.MODE_TIME_TRIAL, 0, 0, 0, lap_ms,
                                    0, 0, 483, 0, 66.9, 0, 0, 0, 0, 0)
        p = blob.u32(1) + rec
        subs += blob.u32(10451, 4933, 0, len(p)) + p
    p = blob.u32(0, 1, EVENT, 1, 1, 0, 0)
    subs += blob.u32(10477, 3573, 0, len(p)) + p
    return blob.wrap(blob.wrap(h + subs, 1), 2)


def reply_member(reply):
    """Member id in the reply auth block (third u32)."""
    plain, _ = blob.unwrap(reply)
    return struct.unpack_from("<I", plain, 8)[0]


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
pk = lambda a: server.private_player_key(key, "a", a)
A, B, C = "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb", "cccccccccccccccc"
times_path, members = os.path.join(d, "times.json"), os.path.join(d, "data", "members.json")
row = lambda ms, date: dict(name="x", time_ms=ms, car=201, pr=84.0, date=date)
json.dump({"1": {pk(A): row(230000, "2026-10-17"), "OldName": row(229000, "2026-10-01")},
           "2": {pk(B): row(231000, "2026-10-15"), pk(A): row(232000, "2026-10-18")}},
          open(times_path, "w"))

times = server.Times(times_path, None, "PRR", False, server_key=key, members_path=members)
assert json.load(open(members)) == {"next": server.FIRST_MEMBER + 2, "members": {pk(B): 1000, pk(A): 1001}}

reply, info = server.answer_for(request(C, 228000), times)
assert reply_member(reply) == server.FIRST_MEMBER + 2 and f"member {server.FIRST_MEMBER + 2}" in info, info
rows, me = times.rows(EVENT, pk(C))
assert rows[me]["i18"] == server.FIRST_MEMBER + 2
reply, _ = server.answer_for(request(A), times)
assert reply_member(reply) == 1001
reply, info = server.answer_for(request(""), times)    # no Android id, no Synergy id
assert reply_member(reply) == server.NO_MEMBER and "unknown" in info, info
assert times.by_member[server.FIRST_MEMBER + 2] == pk(C)

m = json.load(open(members))                            # remove C by hand
del m["members"][pk(C)]
json.dump(m, open(members, "w"))
times2 = server.Times(times_path, None, "PRR", False, server_key=key, members_path=members)
assert times2.members[pk(A)] == 1001                    # kept across restarts
reply, _ = server.answer_for(request(C), times2)
assert reply_member(reply) == server.FIRST_MEMBER + 3      # the third id never reused
print("all checks passed")
