#!/usr/bin/env python3
"""Checks the in-game username handling of tools/rr3_cc_server.py --answer
with made-up requests (no game, no network):
- rr3_cc_blob.header() reads "rrname:<name>" and ignores invalid names
  (rr3_username.py v3 rules: 3..16 of A-Z a-z 0-9 _ - . ! ? ~ + * #);
- a Time Trial result stored by a player with a username shows that name;
- a later request without the string (name cleared) goes back to Racer NNNN;
- a --names entry (player key or Android id) still wins over the username;
- the usernames file keeps the names by player key;
- v5.74 (#178): one name per member. The first member holds it; case
  doesn't count; others are shown as "Name (2)", "(3)"; a rename or a
  cleared name frees it; --names values are reserved; a member move keeps
  the claim; the claims are built from --usernames when missing (lowest
  member id first) and kept across restarts; name_taken() for the site.

Usage: python3 tools/tests/rr3_cc_username_test.py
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

ANDROID_ID = "0123456789abcdef"
EVENT = 65371


def request(username=None, lap_ms=None, android_id=ANDROID_ID):
    """A plain request like the game's: header (device strings, optional
    rrname string, auth block, -1), then subsyncs."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    if username is not None:
        h += blob.string("rrname:" + username)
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


def shown_names(times):
    rows, _ = times.rows(EVENT, None)
    return [r["s1"] for r in rows]


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
names = os.path.join(d, "names.json")
users = os.path.join(d, "data", "usernames.json")
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, names_path=names,
                     server_key=key, usernames_path=users)
pkey = server.private_player_key(key, "a", ANDROID_ID)

plain, _ = blob.unwrap(request("Tom_99"))
assert blob.header(plain)["username"] == "Tom_99"
assert blob.header(plain)["android_id"] == ANDROID_ID
for good in ("Tom!", "a!b?c~d+e*f#", "Racer.One-2", "x" * 16):
    assert blob.header(blob.unwrap(request(good))[0])["username"] == good, good
for bad in ("ab", "x" * 17, "To m", "Tom@", "Tom:", "a,b", "<b>", "Tom%", "Tom/", "Tom'", 'Tom"', "Tom=",
            "Tom;", "a&b", "Tom$", "Tom\\"):
    assert blob.header(blob.unwrap(request(bad))[0])["username"] == "", bad
assert blob.header(blob.unwrap(request())[0])["username"] == ""

reply, info = server.answer_for(request("Tom_99", 219716), times)
assert reply and "stored 1" in info, info
assert shown_names(times) == ["Tom_99"]
assert json.load(open(users)) == {pkey: "Tom_99"}

server.answer_for(request("New.Name"), times)
assert shown_names(times) == ["New.Name"]

server.answer_for(request(), times)             # cleared, or an unpatched lib
assert shown_names(times) == ["Racer " + pkey[-4:]]
assert json.load(open(users)) == {}

server.answer_for(request("Tom_99"), times)
json.dump({pkey: "Admin set"}, open(names, "w"))
assert shown_names(times) == ["Admin set"]      # --names wins
json.dump({ANDROID_ID: "By Android id"}, open(names, "w"))
assert shown_names(times) == ["By Android id"]  # --names keyed by Android id
json.dump({}, open(names, "w"))

times2 = server.Times(os.path.join(d, "times.json"), None, "PRR", False,
                      server_key=key, usernames_path=users)
assert shown_names(times2) == ["Tom_99"]        # kept across restarts

# v5.74 (#178): duplicate names
B, C, X = "1111111111111111", "2222222222222222", "3333333333333333"
claims = os.path.join(d, "claims.json")
users3 = os.path.join(d, "users3.json")
t = server.Times(os.path.join(d, "t3.json"), None, "PRR", False, names_path=names,
                 server_key=key, usernames_path=users3, claims_path=claims)
kb, kc, kx = (server.private_player_key(key, "a", i) for i in (B, C, X))


def send(name, aid):
    _, info = server.answer_for(request(name, android_id=aid), t)
    return info


assert "taken" not in send("Tom_99", ANDROID_ID)
assert "name tom_99 taken" in send("tom_99", B)                 # case doesn't count
send("TOM_99", C)
assert t.usernames == {pkey: "Tom_99", kb: "tom_99 (2)", kc: "TOM_99 (3)"}, t.usernames
assert json.load(open(users3)) == t.usernames
assert t.name_taken(kb) == "tom_99" and t.name_taken(pkey) is None
send("tom_99", B)                                               # again: same suffix, no change
assert t.usernames[kb] == "tom_99 (2)"
send("Other1", ANDROID_ID)                                      # the holder renames: freed at once
assert t.usernames[pkey] == "Other1"
send("tom_99", B)
assert t.usernames[kb] == "tom_99" and t.name_taken(kb) is None
send("TOM_99", C)
assert t.usernames[kc] == "TOM_99 (3)"                          # keeps its suffix while still unique
send(None, B)                                                   # cleared: freed too
send("TOM_99", C)
assert t.usernames[kc] == "TOM_99" and kb not in t.usernames

json.dump({X: "Boss"}, open(names, "w"))                        # --names values are reserved
assert "taken" in send("boss", B)
assert t.usernames[kb] == "boss (2)"
assert "taken" not in send("Boss", X)                           # but not for their own player
json.dump({}, open(names, "w"))
send("boss", B)
assert t.usernames[kb] == "boss (2)"                            # X also holds it as a username now

t4 = server.Times(os.path.join(d, "t3.json"), None, "PRR", False, server_key=key,
                  usernames_path=users3, claims_path=claims)    # kept across restarts
t4.members.update(t.members)
t4.by_member.update(t.by_member)
assert t4.set_username(kc, "boss") == "name boss taken"
assert t4.usernames[kc] == "boss (3)"                            # B is already "boss (2)"

m = t4.members.pop(kx)                                          # a member move of the holder: new key, same id
knew = server.private_player_key(key, "a", "4444444444444444")
t4.members[knew], t4.by_member[m] = m, knew
assert t4.set_username(knew, "Boss") == ""
assert t4.usernames[knew] == "Boss"

# built from --usernames when the claims file is missing: lowest member id keeps it
users5, members5 = os.path.join(d, "users5.json"), os.path.join(d, "members5.json")
json.dump({kb: "Dup", kc: "dup", kx: "Solo", pkey: "DUP"}, open(users5, "w"))
json.dump({"next": 1004, "members": {kc: 1000, pkey: 1001, kb: 2001, kx: 2002}}, open(members5, "w"))
t5 = server.Times(os.path.join(d, "t5.json"), None, "PRR", False, server_key=key, usernames_path=users5,
                  members_path=members5, claims_path=os.path.join(d, "claims5.json"))
assert t5.usernames == {kc: "dup", pkey: "DUP (2)", kb: "Dup (3)", kx: "Solo"}, t5.usernames
assert json.load(open(users5)) == t5.usernames
c5 = json.load(open(os.path.join(d, "claims5.json")))
assert {n: c["member"] for n, c in c5["claims"].items()} == {"dup": 1000, "solo": 2002}
assert c5["taken"] == {"1001": "DUP", "2001": "Dup"}
print("all checks passed")
