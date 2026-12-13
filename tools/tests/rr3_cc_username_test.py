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
- v7.14 (#1495): username history. A change of the shown name appends one
  line to --username-history (by member id; "chosen" when shown with a
  suffix; "" = cleared); the same name again writes nothing; the sync log
  line says "renamed A -> B"; a missing file is seeded from --usernames
  and the claims' "since"; a linked phone's rename goes to the group's
  data member; GET admin/names?member= / ?name= (admins only) and
  --username-history-report.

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
assert t4.set_username(kc, "boss") == "name boss taken, renamed TOM_99 -> boss (3)"
assert t4.usernames[kc] == "boss (3)"                            # B is already "boss (2)"

m = t4.members.pop(kx)                                          # a member move of the holder: new key, same id
knew = server.private_player_key(key, "a", "4444444444444444")
t4.members[knew], t4.by_member[m] = m, knew
assert "taken" not in t4.set_username(knew, "Boss")             # v7.14: "renamed (none) -> Boss" (bare key swap)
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

# v7.14 (#1495): username history
hist = os.path.join(d, "hist", "history.jsonl")
users6 = os.path.join(d, "users6.json")
json.dump({}, open(names, "w"))
t6 = server.Times(os.path.join(d, "t6.json"), None, "PRR", False, names_path=names, server_key=key,
                  usernames_path=users6, claims_path=os.path.join(d, "claims6.json"), history_path=hist)
assert os.path.exists(hist) and open(hist).read() == ""         # nothing to seed, but created


def lines(path=hist):
    return [json.loads(x) for x in open(path)]


def send6(name, aid):
    _, info = server.answer_for(request(name, android_id=aid), t6)
    return info


assert "renamed (none) -> Alpha" in send6("Alpha", B)
mb = t6.members[kb]
assert [(r["member"], r["from"], r["to"]) for r in lines()] == [(mb, "", "Alpha")]
assert "chosen" not in lines()[0] and lines()[0]["date"].endswith("Z")
assert "renamed" not in send6("Alpha", B)                       # same name: nothing written
assert len(lines()) == 1
assert "name alpha taken, renamed (none) -> alpha (2)" in send6("alpha", C)
mc = t6.members[kc]
assert lines()[-1] == dict(lines()[-1], member=mc, to="alpha (2)", chosen="alpha")
send6("Beta", B)
send6(None, B)                                                  # cleared
assert lines()[-1]["to"] == "" and lines()[-1]["from"] == "Beta"
send6("Alpha", B)
assert [r["to"] for r in lines() if r["member"] == mb] == ["Alpha", "Beta", "", "Alpha"]
assert all("player" not in json.dumps(r) and kb not in json.dumps(r) for r in lines())    # no keys

ps = server.username_periods(t6.history[mb])
assert [p["name"] for p in ps] == ["Alpha", "Beta", "Alpha"] and ps[-1]["until"] is None
assert ps[1]["until"] is not None                               # Beta ended when it was cleared
found = server.username_lookup(t6.history, "ALPHA")             # case ignored; chosen counts too
assert [x["member"] for x in found] == [mb, mc], found
assert server.username_lookup(t6.history, "beta")[0]["member"] == mb
assert server.username_lookup(t6.history, "nobody") == []

t7 = server.Times(os.path.join(d, "t6.json"), None, "PRR", False, server_key=key, usernames_path=users6,
                  claims_path=os.path.join(d, "claims6.json"), history_path=hist)
assert t7.history == t6.history                                 # read back, not seeded again

# seeded from --usernames when missing: the claim's "since", null with a suffix
t5h = server.Times(os.path.join(d, "t5.json"), None, "PRR", False, server_key=key, usernames_path=users5,
                   members_path=members5, claims_path=os.path.join(d, "claims5.json"),
                   history_path=os.path.join(d, "seed.jsonl"))
seed = lines(os.path.join(d, "seed.jsonl"))
assert [(r["member"], r["to"]) for r in seed] == [(1000, "dup"), (1001, "DUP (2)"), (2001, "Dup (3)"),
                                                  (2002, "Solo")], seed
assert all(r["seed"] is True and r["from"] is None for r in seed)
assert seed[0]["date"] == c5["claims"]["dup"]["since"] and seed[1]["date"] is None

# a linked phone (#1098): recorded against the group's data member
t6.links = server.MemberLinks(os.path.join(d, "links6.json"))
t6.links.add(mc, mb)
dm = t6.data_member(mc)
n = len(lines())
assert "renamed" in send6("Gamma", C)
assert lines()[n:] == [dict(lines()[n], member=dm, **{"from": "Alpha", "to": "Gamma"})], lines()[n:]
assert dm == mb != mc                                           # not the phone's own member

# admin API (staff only)
friends = server.Friends(os.path.join(d, "secrets6.json"), os.path.join(d, "friends6.json"))
tok_b, tok_x = friends.new_session(kb, 1), friends.new_session(kc, 1)


def web(path, tok):
    u = path.split("?")
    q = {k: [v] for k, v in (kv.split("=", 1) for kv in u[1].split("&"))} if len(u) > 1 else {}
    h = {"Cookie": f"prr_session={tok}", "X-PRR": "1"}
    st, _, data, _ = server.web_answer("GET", u[0], q, h, b"", "9.9.9.9", t6, friends, 60)
    return st, data


t6.admins = frozenset({mb})
assert web(f"/prr/api/admin/names?member={mb}", tok_x)[0] == 403         # not an admin
st, data = web(f"/prr/api/admin/names?member={mc}", tok_b)
assert st == 200 and data["member"] == mc and data["data_member"] == dm, data
assert [r["to"] for r in data["history"]] == ["Alpha", "Beta", "", "Alpha", "Gamma"], data
assert [p["name"] for p in data["names"]] == ["Alpha", "Beta", "Alpha", "Gamma"]
st, data = web("/prr/api/admin/names?name=alpha", tok_b)
assert st == 200 and [x["member"] for x in data["members"]] == [mb, mc] and data["members"][0]["name"], data
assert web("/prr/api/admin/names?member=99999", tok_b)[0] == 404
assert web("/prr/api/admin/names?member=x", tok_b)[0] == 400
assert web("/prr/api/admin/names", tok_b)[0] == 400
t6.links = None

def report(*args):
    return server.username_history_report(hist, *args, members_path=None, usernames_path=users6)


r = report("")
assert "with more than one name" in r and f"member {mb} " in r and "Alpha -> Beta -> Alpha -> Gamma" in r, r
assert f"member {mc}" not in r                                  # one name only
r = report(str(mb))
assert "5 line(s)" in r and "Beta -> (none)" in r, r
r = report("alpha")
assert "2 member(s)" in r and "typed alpha" in r, r
assert "1 line(s)" not in report("99999") and "0 line(s)" in report("99999")
print("all checks passed")
