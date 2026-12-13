#!/usr/bin/env python3
"""Checks the CPU fixes of tools/rr3_cc_server.py v7.37 (issue #1653,
analysis/cc-load.md 3.4) against the v7.36 code they replace, copied
below as old_*(), on made-up data shaped like the box's (no game, no
HTTP). Each fix must give the same answer:

1. Board ban checks (Times.static_kinds / hide_kind(static=)): rows() for
   every event and viewer, friends_ok and show_all on and off, the 10484
   group answer (bytes) and the OMP board rows, equal to the old
   uncached code; then again after each change of a list the cache
   depends on (lb-banned and testers files, blocklist file, links,
   shadowing and --shadow-other, a new member, a replaced members dict,
   the shadow set changed in place). With nothing changed the cache is
   kept (same dict), after a change it is a new one.
2. display_name (Times.names_by_key): equal to the old scan for every
   key, --names entries that name the same player included (the first
   wins), and after the file changes.
3. GhostIndex: after every step of a random run of adds, replaces,
   deletes, pops, setdefault, update and popitem, names_on(event) is
   exactly the dict's names on that event in dict order; JSON, copy and
   deepcopy see a plain dict; Ghosts.ghosts wraps any dict assigned.
   top_tops (with and without an event, with skip) and speed_note equal
   the old full scans.
4. AdmitFile.add (rr3_build_policy v1.6): the file has the bytes
   json.dump wrote.

v7.39 (#1663, analysis/cc-load.md 3.6): CC v7.38 and rr3_build_policy
v1.6 are loaded from git (main after PR #1662, md5 checked) and run next
to this code on the same data:

5. Item 2, the sync header and player key once per request (sync_memo):
   two CCs over HTTP (build gate, blocklist, friends, time clears) get the
   same syncs: Android, every header string (rrname, sig trusted / other /
   bad, rrsecret good / bad, rrclear), Synergy only, an iPhone's typed
   header with and without a build label, no id, no build, an unlisted
   build, a blocked member, another secret, no secret; with
   --secret-check log and enforce, and --news-refused. Same status,
   answer bytes, log lines, files and tables; blob.header runs at most
   once per sync, the memo is started and ended for each request; the
   memo is per object and per thread and ends with sync_memo(None).
6. Item 3, apply_actions (Times.action_plan): two Times with 1,500
   members and a --lb-banned file of 4,000 approve/reject lines (nearly
   all no-ops) through times held and released between syncs, lines added
   and removed, a link and an unlink, a new member, a replaced members
   table, a rewritten and a removed file: after every sync the same count,
   data, files and log lines. Mutation checks: a plan that never
   refreshes, or refreshes only when the file changes, fails.
7. Item 5, AdmitFile.add keeps what it wrote: v1.6 and v1.7 through 3,000
   random adds, gets, expiries, outside writes and a broken file: same
   file bytes, get() answers and log lines; v1.7 doesn't read its own
   write back, and reads an outside write.

v7.43 (#1673, analysis/cc-load.md 3.7): CC v7.39 is loaded from git
(commit 8f80aa6, md5 checked) and run next to this code on the same data:

8. Item 2 (item 1 of #1673 is not done: v7.41's board cache answers a
   10484 faster): two Times (one per version, each with its own classes)
   on the same 4,000-member data: every 10484 (competition and not) and
   10477 (leaderboard_rows, an admin included; rows() with friends_ok and
   show_all; the OMP board) for 8 events and 30 viewers, held times with
   and without a previous best, bans, shadow, testers, friends; then
   again after each of 60 changes (new members with a time stored before
   they are members and a blocklist rule naming their id before it
   exists, plain new members, lists, links, shadow, names, held times
   (saved, as CC does), a replaced members dict): same bytes, rows and
   log lines, with v7.41's board cache off and on (its clock stopped, so
   a board kept too long shows). Mutation checks: a hide cache that keeps
   a new member's entry, or drops it but keeps the cached boards that
   hold the key, fails. A new member with no time keeps the hide cache
   and every cached board.
   Item 3: every json.dump site of v7.39 is, in v7.43, f.write(json.dumps(
   ...)) with the same arguments (AST compare, nothing else changed in
   those functions); json.dumps equals what json.dump writes for real-
   shaped data with each argument set CC uses; OmpLeagues.save (30,000
   members), Times.save_members, Friends.write (indented and compact),
   MemberLinks.save, save_usernames and save_shadowed write the same
   bytes as v7.39.

v7.48 (#1686, analysis/cc-load.md 3.8): CC v7.47 is loaded from git
(commit 910ab8b, md5 checked) and run next to this code on the same data:

9. A missing --lb-testers / --lb-banned file (and blocklist): two Times,
   the lists' clock moved by hand 0.5 s a step, v7.41's board cache on
   (its clock stopped). Same answers (10484 both kinds, 10477, rows, OMP
   board, names), log lines and every file the Times write, at every step.
   This code keeps the hide cache, every cached board and the lists'
   objects while a file is missing (v7.47 renews its hide cache about
   once a second); a file created with a member, edited or removed renews
   them; an empty file or an edit with the same members keeps them.
   Mutation checks: _list_sig by id() (item 1 reverted), refresh() as
   v7.47 (item 2), or both, fail.
   Note: section 5 sets WRITE_AT_ONCE on this code for the whole run; a
   version loaded from git is a separate module and must be given the
   same setting (section 9 does), or only one side writes its files at
   once.

Also prints old and new timings (information only).

Usage: python3 tools/tests/rr3_cc_cpu_test.py

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.
"""
import contextlib
import copy
import io
import json
import os
import random
import statistics
import struct
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_build_policy as policy  # noqa: E402
import rr3_cc_server as server  # noqa: E402

FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print("FAIL", what)


# ---- v7.36 code, as it was (the reference) --------------------------------

def old_hide_kind(t, key, viewer, event=None):
    if key == viewer:
        return None
    if t.shadow_other and t.is_shadowed(key):
        return "shadow"
    if t.banned(key):
        return "ban"
    if t.tester(key):
        return "tester"
    if event is not None and t.held(key, event):
        return "held"
    return None


def old_hidden(t, key, viewer, friends_ok=False, event=None):
    kind = old_hide_kind(t, key, viewer, event)
    if kind in ("ban", "tester") and friends_ok and viewer and t.friends is not None \
            and t.friends.are_friends(key, viewer):
        return False
    return kind is not None


def old_shown(t, key, e, viewer, friends_ok=False, event=None):
    kind = old_hide_kind(t, key, viewer, event)
    if kind == "held":
        p = e.get("prev")
        if not p or old_hidden(t, key, viewer, friends_ok):
            return None
        return p
    if kind in ("ban", "tester") and friends_ok and viewer and t.friends is not None \
            and t.friends.are_friends(key, viewer):
        return t.shown_own(e)
    return None if kind is not None else e


def old_display_name(t, key):
    key = t.data_key(key)
    for k, v in t.names().items():
        if t.names_key(k) == key:
            return str(v)[:24]
    if key in t.usernames:
        return t.usernames[key]
    return t.name or "Racer " + key[-4:]


def old_rows(t, event, key, friends_ok=False, show_all=False):
    entries = {} if event in server.IGNORED_EVENTS else t.data.get(str(event), {})
    rows = []
    for k, e in entries.items():
        if t.entry_problem(e):
            continue
        hidden = None
        if show_all:
            hidden = old_hide_kind(t, k, key, event)
        else:
            e = old_shown(t, k, e, key, friends_ok, event)
        if e is None:
            continue
        name = old_display_name(t, k) if ":" in k else k
        rows.append(dict(s1=name, i18=t.members.get(k, 0), s2="", s3="", s4="", s5=t.tag,
                         i8c=e["car"], time=e["pr"], s6="", i84=0, i88=e["time_ms"], i80=0,
                         key=k, hidden=hidden, t=e.get("t")))
    rows.sort(key=lambda r: r["i88"])
    for i, r in enumerate(rows):
        r["i84"] = i
    me = next((i for i, r in enumerate(rows) if r.get("key") == key), -1)
    return rows, me


def old_group_answer(payload, t, key):
    rows = old_rows(t, server.group_request(payload), key)[0]
    if len(payload) >= 4 and struct.unpack_from("<I", payload, 0)[0] == server.COMP_FIRST_WORD:
        return server.competition_groups_reply([r["i88"] for r in rows])
    return server.groups_reply(len(rows))


def old_omp_board_rows(ratings, p, key, t, now):
    if len(p) < 4 or struct.unpack_from("<I", p, 0)[0] != server.OMP_BOARD_WORD:
        return None
    if ratings.mode_at(now) != "on":
        return None
    me_member = t.members.get(key) if key != "unknown" else None
    rows, me = [], -1
    for m, e in ratings.leaderboard():
        k = t.by_member.get(m)
        if k is not None and old_hide_kind(t, k, key) is not None:
            continue
        if m == me_member:
            me = len(rows)
        rows.append(old_omp_board_row(m, k, e["rating"], t))
    if me < 0 and me_member:
        me = len(rows)
        rows.append(old_omp_board_row(me_member, key, server.RATING_START, t))
    for i, r in enumerate(rows):
        r["i84"] = i
    return rows, me


def old_omp_board_row(member, key, rating, t):
    name = old_display_name(t, key) if key is not None else server.NAME_HIDDEN
    return dict(s1=name, i18=member, s2="", s3="", s4="", s5=t.tag, i8c=0, time=0.0, s6="",
                i84=0, i88=rating, i80=0, key=key, hidden=None)


def old_top_tops(g, car, event=None, skip=None):
    trusted = getattr(g, "trusted", None)
    out = {}
    for k, x in list(g.ghosts.items()):
        m, _, ev = k.rpartition("_")
        if (k == skip or x.get("car") != car or not x.get("lap_ms") or not ev.isdigit()
                or (event is not None and ev != str(event))):
            continue
        if trusted is not None and not (m.isdigit() and trusted(int(m), int(ev), x["lap_ms"])):
            continue
        tp = g.top_of(k)
        if tp:
            out.setdefault(int(ev), []).append(tp)
    return out


def old_speed_note(g, name, event, lap_ms):
    path = g.path_of(name)
    if not path or not lap_ms:
        return ""
    others = [(g.path_of(k), x["lap_ms"]) for k, x in list(g.ghosts.items())
              if k != name and k.endswith(f"_{event}") and x.get("lap_ms")]
    others = [(p, tm) for p, tm in others if p]
    if len(others) < server.GHOST_SPEED_MIN:
        return ""
    plen = statistics.median(p for p, _t in others)
    notes = []
    if path < server.GHOST_PATH_SHORT * plen:
        notes.append(f"ghost path {100 * (1 - path / plen):.0f}% shorter than the event's median of {len(others)}")
    if not notes:
        return ""
    print(f"ghost speed member {name.split('_')[0]} event {event}: {'; '.join(notes)}", flush=True)
    return " (" + "; ".join(notes) + ")"


# ---- 1. board ban checks ---------------------------------------------------

class Clock:
    t = 1000.0

    def __call__(self):
        Clock.t += 2.0                  # every call is past the files' refresh gate
        return Clock.t


class Ratings:
    def __init__(self, board):
        self.board = board

    def mode_at(self, now):
        return "on"

    def leaderboard(self):
        return self.board


def write_list(path, members, extra=""):
    with open(path, "w") as f:
        f.write(extra + "".join(f"member {m}\n" for m in sorted(members)))
    st = os.stat(path)
    Clock.t += 10
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + int(Clock.t * 1e6)))     # a new stamp every write


rnd = random.Random(1653)
d = tempfile.mkdtemp()
skey = server.load_server_key(os.path.join(d, "server.key"))
names_path = os.path.join(d, "names.json")
t = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=skey, names_path=names_path,
                 members_path=os.path.join(d, "members.json"), usernames_path=os.path.join(d, "usernames.json"),
                 shadow_path=os.path.join(d, "shadowed.json"), shadow_other=True)
aids = [f"{rnd.getrandbits(64):016x}" for _ in range(60)]
keys = [t.names_key(a) for a in aids] + [f"h:{rnd.getrandbits(256):064x}" for _ in range(340)] + ["oldname"]
for k in keys:
    if ":" in k:
        t.add_member(k, save=False)
for k in keys[::3]:
    t.usernames[k] = f"user{rnd.randrange(10000)}"
EVENTS = [74842, 15001, 15002, 15003, 4321, 9999]
for ev in EVENTS:
    rows = {}
    for k in rnd.sample(keys, 220):
        e = dict(name="", time_ms=rnd.randrange(40000, 90000), car=rnd.randrange(1, 400),
                 pr=round(rnd.uniform(20, 80), 1), date="2026-12-01", t=rnd.randrange(1_700_000_000, 1_800_000_000))
        if rnd.random() < 0.08:
            e["held"] = ["t2"]
            if rnd.random() < 0.7:
                e["prev"] = dict(time_ms=e["time_ms"] + 900, car=e["car"], pr=e["pr"], t=e["t"] - 99)
        if rnd.random() < 0.01:
            e["car"] = -1               # entry_problem
        rows[k] = e
    t.data[str(ev)] = rows
IGNORED = min(server.IGNORED_EVENTS)          # a Race Selector event: no board
t.data[str(IGNORED)] = {keys[0]: dict(name="", time_ms=50000, car=5, pr=40.0)}

friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
for _ in range(300):
    a, b = rnd.sample(keys[:-1], 2)
    friends.pairs[frozenset((a, b))] = 0
t.friends = friends

links = server.MemberLinks(None)
mids = sorted(t.by_member)
for _ in range(40):
    a, b = rnd.sample(mids, 2)
    if not links.refusal(a, b):
        links.add(a, b)
t.links = links

lbfile, tsfile, blfile = (os.path.join(d, n) for n in ("lb-banned.txt", "lb-testers.txt", "blocklist.txt"))
banned_m, testers_m, blocked_m = set(rnd.sample(mids, 12)), set(rnd.sample(mids, 8)), set(rnd.sample(mids, 10))
write_list(lbfile, banned_m)
write_list(tsfile, testers_m)
write_list(blfile, blocked_m)
t.lb_banned = server.HiddenList(lbfile, log=lambda *_: None, clock=Clock(), label="lb-banned", diff=True, actions=True)
t.testers = server.HiddenList(tsfile, log=lambda *_: None, clock=Clock(), label="lb-testers", diff=True)
t.blocklist = policy.Blocklist(blfile, refresh_s=0.1, clock=Clock(), log=lambda *_: None)
t.blocklist.group = t.group_members
for k in rnd.sample(keys[:-1], 10):
    t.shadowed.add(k)

names = {aids[0]: "AidName", keys[0]: "SameKeyLater", keys[70]: "Direct70", aids[5]: "x" * 40,
         "zzzz": "NoSuchPlayer", keys[71]: "First71", aids[1]: "Second1"}
names[t.names_key(aids[1])] = "Dup1"   # an android id and its key: the first in the file wins
with open(names_path, "w") as f:
    json.dump(names, f)

VIEWERS = rnd.sample(keys, 40) + [None, "unknown"]
for k in list(t.shadowed)[:2] + list(t.by_member[m] for m in list(banned_m)[:2]):
    VIEWERS.append(k)
ratings = Ratings([(m, {"rating": 3000 - i}) for i, m in enumerate(rnd.sample(mids, 250))] + [(999999, {"rating": 1})])
OMP_P = struct.pack("<4I", server.OMP_BOARD_WORD, 2, 7, 0)


def compare(label):
    n = 0
    for ev in EVENTS + [IGNORED]:
        for v in VIEWERS:
            for fo in (False, True):
                for sa in (False, True):
                    new, old = t.rows(ev, v, friends_ok=fo, show_all=sa), old_rows(t, ev, v, fo, sa)
                    n += 1
                    if new != old:
                        check(False, f"{label}: rows({ev}, {v}, friends_ok={fo}, show_all={sa}) differ")
                        return
            for word in (0, server.COMP_FIRST_WORD):
                p = struct.pack("<3I", word, 0, ev)
                check(server.group_answer(p, t, v) == old_group_answer(p, t, v),
                      f"{label}: 10484 bytes for {ev} {v}")
    for v in VIEWERS:
        check(server.omp_board_rows(ratings, OMP_P, v, t, 0) == old_omp_board_rows(ratings, OMP_P, v, t, 0),
              f"{label}: OMP board for {v}")
    for k in keys + ["unknown"]:
        check(t.display_name(k) == old_display_name(t, k), f"{label}: display_name({k})")
    return n


def hidden_count():
    return sum(1 for k in keys if t.hide_static(k))


n = compare("start")
print(f"1. boards: {n} rows() calls equal at start; {hidden_count()} of {len(keys)} players hidden")
s1 = t.static_kinds()
check(s1 is t.static_kinds() and len(s1) > 0, "cache kept while nothing changes")


def m_ban():
    banned_m.symmetric_difference_update(rnd.sample(mids, 3))
    write_list(lbfile, banned_m, "approve member 1 event 2 time 3\n")


def m_tester():
    testers_m.symmetric_difference_update(rnd.sample(mids, 3))
    write_list(tsfile, testers_m)


def m_block():
    blocked_m.symmetric_difference_update(rnd.sample(mids, 3))
    write_list(blfile, blocked_m)


def m_link():
    a, b = rnd.sample(mids, 2)
    if rnd.random() < 0.5 and links.groups:
        links.remove(rnd.choice(rnd.choice(links.groups)))
    elif not links.refusal(a, b):
        links.add(a, b)


def m_shadow():
    k = rnd.choice(keys[:-1])
    t.set_shadowed(k, k not in t.shadowed)


def m_shadow_in_place():
    k = rnd.choice(keys[:-1])
    (t.shadowed.discard if k in t.shadowed else t.shadowed.add)(k)


def m_shadow_other():
    t.shadow_other = not t.shadow_other


def m_new_member():
    """v7.43 (#1673): the key has a time (and so a cache entry) before it
    becomes a member, and a blocklist rule names its id before it exists:
    after add_member the cache must drop that key's entry."""
    k = f"h:{rnd.getrandbits(256):064x}"
    m = t.next_member
    blocked_m.add(m)                    # a rule written before the member exists
    write_list(blfile, blocked_m)
    t.data[str(rnd.choice(EVENTS))][k] = dict(name="", time_ms=41000, car=5, pr=40.0, date="2026-12-11")
    keys.append(k)
    compare("new member rule")
    c0 = t.static_kinds()
    check(c0.get(k, "unasked") is None, "new member: its key cached as shown before it is a member")
    t.add_member(k, save=False)
    mids.append(m)
    c1 = t.static_kinds()               # v7.43: the same dict, without the new key
    check(c1 is c0 and k not in c1, "new member: cache kept, the new key dropped")
    check(t.hide_static(k) == "ban", "new member: the rule written before it existed bans it")


def m_members_replaced():
    t.members = dict(t.members)
    t.by_member = {i: k for k, i in t.members.items()}


def m_names():
    names[keys[rnd.randrange(len(keys) - 1)]] = f"N{rnd.randrange(999)}"
    with open(names_path, "w") as f:
        json.dump(names, f)
    st = os.stat(names_path)
    os.utime(names_path, ns=(st.st_atime_ns, st.st_mtime_ns + rnd.randrange(1, 10**9)))


MUTATIONS = [m_ban, m_tester, m_block, m_link, m_shadow, m_shadow_in_place, m_shadow_other, m_new_member,
             m_members_replaced, m_names]
for i in range(40):
    f = MUTATIONS[i % len(MUTATIONS)] if i < len(MUTATIONS) else rnd.choice(MUTATIONS)
    before = t.static_kinds()
    h0 = hidden_count()
    f()
    if f not in (m_names, m_new_member):    # v7.43: m_new_member checks its own cache
        after = t.static_kinds()
        changed = hidden_count() != h0
        check(after is not before or not changed, f"{f.__name__}: cache renewed after a change")
    compare(f.__name__)
print(f"1. boards: equal after 40 changes ({', '.join(m.__name__[2:] for m in MUTATIONS)})")

# an unknown blocklist object: no cache, same answers
real_bl = t.blocklist
t.blocklist = type("FakeBlocklist", (), {"member": lambda self, m: "member x" if m in blocked_m else None})()
check(t.static_kinds() is None, "unknown blocklist: no cache")
compare("fake blocklist")
t.blocklist = real_bl
print("2. display_name: equal for every key, before and after --names changes")

# ---- 3. ghosts --------------------------------------------------------------

gd = tempfile.mkdtemp()
g = server.Ghosts(gd, None)
check(isinstance(g.ghosts, server.GhostIndex), "Ghosts.ghosts is a GhostIndex")
ref = {}


def ref_names(dct, ev):
    return [k for k in dct if k.rpartition("_")[2] == str(ev)]


def gentry():
    return dict(lap_ms=rnd.choice([0, rnd.randrange(30000, 90000)]), car=rnd.randrange(1, 6), ghost_id="x",
                date="2026-12-01", top=rnd.choice([None, round(rnd.uniform(40, 90), 2)]),
                path=rnd.choice([None, round(rnd.uniform(3000, 6000), 1)]))


GEVS = [15001, 15002, 15003, 74842]


def gname():
    r = rnd.random()
    if r < 0.03:
        return f"a_b_{rnd.choice(GEVS)}"
    if r < 0.05:
        return f"{rnd.randrange(1000, 1100)}_x{rnd.choice(GEVS)}"
    return f"{rnd.randrange(1000, 1400)}_{rnd.choice(GEVS)}"


gi = g.ghosts
for step in range(6000):
    op = rnd.random()
    k = gname()
    if op < 0.45:
        v = gentry()
        gi[k] = v
        ref[k] = v
    elif op < 0.6 and ref:
        k = rnd.choice(list(ref))
        del gi[k]
        del ref[k]
    elif op < 0.7:
        check(gi.pop(k, None) is ref.pop(k, None), "pop")
    elif op < 0.78:
        v = gentry()
        check(gi.setdefault(k, v) is ref.setdefault(k, v), "setdefault")
    elif op < 0.86:
        upd = {gname(): gentry() for _ in range(3)}
        gi.update(upd)
        ref.update(upd)
    elif op < 0.88 and ref:
        check(gi.popitem() == ref.popitem(), "popitem")
    elif op < 0.9:
        upd = {gname(): gentry()}
        gi |= upd
        ref |= upd
    if step % 250 == 0 or step > 5980:
        check(list(gi.items()) == list(ref.items()), f"step {step}: same dict")
        for ev in GEVS + [99, "x15001"]:
            check(gi.names_on(ev) == ref_names(ref, ev), f"step {step}: names_on({ev}) in dict order")
check(json.dumps(gi) == json.dumps(ref) and json.dumps(gi, separators=(",", ":")) == json.dumps(ref, separators=(",", ":")),
      "JSON of a GhostIndex = JSON of the dict")
check(type(copy.deepcopy(gi)) is dict and copy.deepcopy(gi) == ref and type(copy.copy(gi)) is dict, "copies are plain dicts")
g.ghosts = dict(ref)
check(isinstance(g.ghosts, server.GhostIndex) and g.ghosts.names_on(15001) == ref_names(ref, 15001),
      "a dict assigned to Ghosts.ghosts is wrapped")
print(f"3. GhostIndex: same names per event in dict order through 6000 changes ({len(ref)} ghosts left)")

g.trusted = None
n = 0
out = io.StringIO()
with contextlib.redirect_stdout(out):
    for trusted in (None, lambda m, ev, lap: (m + ev + lap) % 3 != 0):
        g.trusted = trusted
        for car in range(0, 7):
            for ev in GEVS + [None, 99]:
                skip = rnd.choice(list(ref) + [None])
                check(g.top_tops(car, ev, skip) == old_top_tops(g, car, ev, skip), f"top_tops({car}, {ev}, {skip})")
                n += 1
        for name in list(ref)[:400]:
            ev = name.rpartition("_")[2]
            for e in (ev, int(ev) if ev.isdigit() else ev):
                lap = ref[name]["lap_ms"]
                check(g.speed_note(name, e, lap) == old_speed_note(g, name, e, lap), f"speed_note({name}, {e!r})")
                n += 1
print(f"3. top_tops and speed_note: {n} calls equal to the old scans")

# ---- 4. AdmitFile -----------------------------------------------------------

ap = os.path.join(d, "admit.json")
af = policy.AdmitFile(ap, clock=Clock(), log=lambda *_: None)
for i in range(60):
    af.add(f"ip:10.0.{i // 7}.{i}", f"PRR b{60 + i % 3}-beta \"q\" é")
    buf = io.StringIO()
    json.dump({"version": 1, "keys": {k: list(v) for k, v in af._keys.items()}}, buf)
    with open(ap, encoding="utf-8") as f:
        check(f.read() == buf.getvalue(), f"admit file bytes after add {i}")
print("4. AdmitFile: the same bytes as json.dump after 60 adds")

# ---- v7.39 (#1663): CC v7.38 and rr3_build_policy v1.6 from git ------------

V738_COMMIT = "aed0d94"         # main after PR #1662
V738_MD5 = "10d679c2c452f7c72db9c5379b5904bf"
V16_MD5 = "c281786c7e77bf055e86975e5a7afb84"
HERE = os.path.dirname(os.path.abspath(__file__))


def from_git(path, md5, name, commit=V738_COMMIT):
    import hashlib
    import importlib.util
    import subprocess
    src = subprocess.run(["git", "-C", HERE, "show", f"{commit}:{path}"],
                         capture_output=True, check=True).stdout
    assert hashlib.md5(src).hexdigest() == md5, f"{path} at {commit} is not the expected file"
    p = os.path.join(tempfile.mkdtemp(), name + ".py")
    with open(p, "wb") as f:
        f.write(src)
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = from_git("tools/rr3_cc_server.py", V738_MD5, "rr3_cc_server_v738")
oldp = from_git("tools/rr3_build_policy.py", V16_MD5, "rr3_build_policy_v16")
check(old.VERSION == "7.38" and tuple(map(int, server.VERSION.split("."))) >= (7, 39),
      "versions: CC v7.38 from git, v7.39 or later here")       # v7.40 (#1672): later versions keep these checks
check(oldp.VERSION == "1.6" and policy.VERSION == "1.7", "versions: policy v1.6 from git, v1.7 here")
old.WRITE_AT_ONCE[0] = server.WRITE_AT_ONCE[0] = True
import rr3_cc_blob as blob  # noqa: E402

# ---- 5. item 2: the sync header and player key once per request -------------

import http.client  # noqa: E402
import http.server  # noqa: E402
import re  # noqa: E402
import threading  # noqa: E402

AID = ["0123456789abcdef", "fedcba9876543210", "00000000000000aa"]
IDFV = "8E1F2A3B-4C5D-4E6F-8A9B-0C1D2E3F4A5B"
TRUSTED = "ab" * 32


def head(strings, typed=None):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    if typed is not None:           # an iPhone: count, then u32 type + string (#299)
        h += blob.u32(len(typed)) + b"".join(blob.u32(t) + blob.string(s) for t, s in typed)
    h += b"".join(blob.string(s) for s in strings)
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    return h + blob.u32(0xFFFFFFFF)


def sync(strings, types=(68,), typed=None):
    body = b"".join(blob.u32(t, 0, 0, 4) + blob.u32(0) for t in types)
    return blob.wrap(blob.wrap(head(strings, typed) + body, 1), 2)


def android(aid, *extra):
    return ["02:00:00:00:00:00", aid, "11111111-2222-3333-4444-555555555555", "1234567890123",
            "Android", "Phone", "14", *extra]


SYNCS = [   # (name, body, User-Agent)
    ("android", sync(android(AID[0])), "RealRacing3/14.0.1 [PRR b60-beta]"),
    ("android, all strings", sync(android(AID[0], "rrname:Tom_1", "sig:" + TRUSTED, "rrsecret:" + "a1" * 32,
                                          "rrclear:all:n1", "rrclear:65371:n2"), (68, 10748)),
     "RealRacing3/14.0.1 [PRR b60-beta]"),
    ("android, other sig, bad name", sync(android(AID[1], "rrname:x", "sig:" + "cd" * 32, "rrsecret:" + "b2" * 32)),
     "RealRacing3/14.0.1 [PRR b60-beta]"),
    ("android, sig: none", sync(android(AID[1], "sig:zz", "rrsecret:bad")), "RealRacing3/14.0.1 [PRR b60-beta]"),
    ("synergy only", sync(["02:00:00:00:00:00", "98765432109", "Android"]), "RealRacing3/14.0.1 [PRR b60-beta]"),
    ("iphone typed", sync(["iOS", "rrsecret:" + "c3" * 32], typed=[(1, IDFV), (3, "00000000-0000-0000-0000-000000000000"),
                                                                    (2, "iPhone14,2"), (4, "16.1"), (5, "x"), (6, "y")]),
     "RealRacing3/14.0.1 [PRR i30-beta]"),
    ("iphone, no ua", sync(["iOS"], typed=[(1, IDFV), (3, "00000000-0000-0000-0000-000000000000")]), None),
    ("no id", sync(["hello", "Android"]), "RealRacing3/14.0.1 [PRR b60-beta]"),
    ("no id, no build", sync(["hello", "Android"]), "Dalvik/2.1"),
    ("unlisted build", sync(android(AID[2])), "RealRacing3/14.0.1 [PRR b59-beta]"),
    ("blocked member", sync(android(AID[2], "rrsecret:" + "d4" * 32)), "RealRacing3/14.0.1 [PRR b60-beta]"),
    ("other secret", sync(android(AID[0], "rrsecret:" + "e5" * 32), (68, 10748)), "RealRacing3/14.0.1 [PRR b60-beta]"),
    ("no secret", sync(android(AID[0])), "RealRacing3/14.0.1 [PRR b60-beta]"),
]

PREFIX = re.compile(r"^\[\d+\] \d\d:\d\d:\d\d(\.\d+)? ")


class Side:
    """One CC (module mod) with its own files and HTTP server."""

    def __init__(self, mod, pol, root):
        os.makedirs(root)
        self.mod, self.root, self.out = mod, root, io.StringIO()
        t = mod.Times(os.path.join(root, "t.json"), None, "PRR", False, server_key=b"k" * 32,
                      members_path=os.path.join(root, "m.json"),
                      usernames_path=os.path.join(root, "u.json"))
        f = mod.Friends(os.path.join(root, "secrets.json"), os.path.join(root, "friends.json"),
                        os.path.join(root, "resets.txt"), reset_requests_path=os.path.join(root, "req.json"))
        t.friends = f
        with open(os.path.join(root, "allowed.txt"), "w") as fh:
            fh.write("PRR b60-beta\nPRR i30-beta\n")
        open(os.path.join(root, "block.txt"), "w").close()
        self.gate = pol.BuildGate(pol.BuildAllowlist(os.path.join(root, "allowed.txt")),
                                  admit_file=pol.AdmitFile(os.path.join(root, "admit.json"), log=lambda *_: None))
        self.block = pol.Blocklist(os.path.join(root, "block.txt"), refresh_s=0.0, log=lambda *_: None)
        self.times, self.friends = t, f
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), mod.make_handler(
            None, 503, t, friends=f, build_policy=self.gate, blocklist=self.block, trusted={TRUSTED},
            plugins=[]))
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def post(self, body, ua):
        c = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=20)
        n = len(self.out.getvalue())
        with contextlib.redirect_stdout(self.out):
            c.request("POST", "/CC_Sync.php", body, {"User-Agent": ua} if ua else {})
            r = c.getresponse()
            data = r.read()
        c.close()
        lines = [PREFIX.sub("", x).replace(self.root, "ROOT") for x in self.out.getvalue()[n:].splitlines()]
        return r.status, data, lines

    def files(self):
        out = {}
        for n in sorted(os.listdir(self.root)):
            if n != "admit.json":       # holds wall-clock times
                with open(os.path.join(self.root, n), "rb") as fh:
                    out[n] = fh.read()
        return out


real_time = time.time
time.time = lambda: 1_800_000_000.5        # the replies carry the server time: one clock for both
calls = {"memo": []}
real_memo = server.sync_memo


def spy_memo(plain):
    calls["memo"].append(plain is not None)
    real_memo(plain)


server.sync_memo = spy_memo
n_header = [0]
real_header = blob.header


def count_header(d):
    n_header[0] += 1
    return real_header(d)


try:
    so, sn = Side(old, oldp, os.path.join(d, "s-old")), Side(server, policy, os.path.join(d, "s-new"))
    per_sync = {}
    for mode in ("log", "enforce"):
        old.SECRET_CHECK[0] = server.SECRET_CHECK[0] = mode
        old.TIME_CLEARS[0] = old.TimeClears(os.path.join(so.root, "clears.txt"), log=lambda *_: None)
        server.TIME_CLEARS[0] = server.TimeClears(os.path.join(sn.root, "clears.txt"), log=lambda *_: None)
        for nm, body, ua in SYNCS:
            if nm == "blocked member":
                m = so.times.members.get(old.player_key(blob.unwrap(body)[0], b"k" * 32))
                if m:
                    for s in (so, sn):
                        with open(os.path.join(s.root, "block.txt"), "w") as fh:
                            fh.write(f"member {m}\n")
            blob.header = count_header
            n_header[0] = 0
            a = so.post(body, ua)
            n_old = n_header[0]
            n_header[0] = 0
            calls["memo"] = []
            b = sn.post(body, ua)
            n_new = n_header[0]
            blob.header = real_header
            per_sync[f"{mode}: {nm}"] = (n_old, n_new)
            check(a == b, f"item 2: {mode}: {nm}: same status, answer and log lines\n  old {a}\n  new {b}")
            # v7.43 (#1673): a refused sync (403) is answered inside the try, before
            # the handler's finally ends the memo, so the answer can arrive first:
            # wait up to 2 s for the end (it must still come)
            for _ in range(200):
                if calls["memo"] and calls["memo"][-1] is False:
                    break
                time.sleep(0.01)
            check(calls["memo"] and calls["memo"][0] and calls["memo"][-1] is False,
                  f"item 2: {mode}: {nm}: the memo is started and ended ({calls['memo']})")
            check(n_new <= 1,
                  f"item 2: {mode}: {nm}: blob.header {n_new} time(s) per sync")
            check(so.files() == sn.files(), f"item 2: {mode}: {nm}: same files")
            check(so.times.members == sn.times.members and so.friends.secrets == sn.friends.secrets,
                  f"item 2: {mode}: {nm}: same tables")
        for s in (so, sn):
            open(os.path.join(s.root, "block.txt"), "w").close()
    # the news-only answer (--news-refused) of a refused sync
    for s in (so, sn):
        news = os.path.join(s.root, "news.json")
        with open(news, "w") as fh:
            json.dump({"messages": [{"id": 7, "title": "Hello", "text": "x", "targets": {}}]}, fh)
        s.mod.NEWS[0] = s.mod.NewsBroadcast(news, log=lambda m: None)
        s.mod.NEWS_REFUSED[0] = True
    for nm, body, ua in SYNCS:
        if "secret" in nm or "build" in nm:
            a, b = so.post(body, ua), sn.post(body, ua)
            check(a == b, f"item 2: news refused: {nm}: same answer and log lines\n  old {a}\n  new {b}")
    for s in (so, sn):
        s.mod.NEWS[0], s.mod.NEWS_REFUSED[0], s.mod.TIME_CLEARS[0], s.mod.SECRET_CHECK[0] = None, False, None, "log"
        s.httpd.shutdown()
        s.httpd.server_close()
finally:
    time.time = real_time
    server.sync_memo = real_memo
    blob.header = real_header

# the memo itself: per object, per thread, ended by sync_memo(None)
p1 = blob.unwrap(SYNCS[1][1])[0]
p2 = bytes(bytearray(p1))           # equal bytes, another object
K = b"k" * 32
check(server.player_key(p1, K) == old.player_key(p1, K) and server.sync_header(p1) == blob.header(p1),
      "item 2: no memo: as before")
server.sync_memo(p1)
h1 = server.sync_header(p1)
check(server.sync_header(p1) is h1 and server.sync_header(p2) is not h1 and server.sync_header(p2) == h1,
      "item 2: memo only for the same object")
check(server.player_key(p1, K) == old.player_key(p1, K) and server.player_key(p1, b"j" * 32) == old.player_key(p1, b"j" * 32),
      "item 2: player key per server key")
seen = []
th = threading.Thread(target=lambda: seen.append(server._sync_memo(p1)))
th.start()
th.join()
check(seen == [None], "item 2: another thread doesn't see this thread's memo")
server.sync_memo(None)
check(server._sync_memo(p1) is None and server.sync_header(p1) is not h1, "item 2: sync_memo(None) ends it")
n_calls = sorted(set(per_sync.values()))
print(f"5. item 2: {len(per_sync)} syncs (log and enforce) + news-refused: same answers, log lines, files; "
      f"blob.header calls per sync old/new: {n_calls}")

# timing (information): what one answered sync asked for, old vs new
bodies = [blob.unwrap(b)[0] for _n, b, _u in SYNCS[:2]]
reps = 2000
t0 = time.perf_counter()
for _ in range(reps):
    for p in bodies:
        for _ in range(5):
            old.player_key(p, K)
        for _ in range(3):
            blob.header(p)
t1 = time.perf_counter()
for _ in range(reps):
    for p in bodies:
        server.sync_memo(p)
        for _ in range(5):
            server.player_key(p, K)
        for _ in range(3):
            server.sync_header(p)
        server.sync_memo(None)
t2 = time.perf_counter()
print(f"timing: header + player key of one answered sync (5 keys, 3 headers): old {1e6 * (t1 - t0) / reps / 2:.0f} us, "
      f"new {1e6 * (t2 - t1) / reps / 2:.0f} us")

# ---- 6. item 3: apply_actions --------------------------------------------------

rnd = random.Random(1663)
NM = 1500
B = server.FIRST_MEMBER     # the first member id
EVS = [15000 + i for i in range(25)]
PKEYS = [f"h:{i:064x}" for i in range(NM + 50)]


def bump(path, ns):
    os.utime(path, ns=(ns, ns))


class Lb:
    """One side for item 3: Times, its lb-banned file and links."""

    def __init__(self, mod, root):
        os.makedirs(root)
        self.mod, self.root, self.out = mod, root, io.StringIO()
        t = mod.Times(os.path.join(root, "t.json"), None, "PRR", False, server_key=b"k" * 32,
                      members_path=os.path.join(root, "m.json"))
        with contextlib.redirect_stdout(self.out):
            for k in PKEYS[:NM]:
                t.add_member(k, save=False)
        t.links = mod.MemberLinks(None, log=lambda *_: None)
        self.lb = os.path.join(root, "lb-banned.txt")
        open(self.lb, "w").close()
        t.lb_banned = mod.HiddenList(self.lb, log=lambda m: print(m), clock=Clock(), label="lb-banned",
                                     diff=True, actions=True)
        self.t = t

    def run(self, f, *a):
        with contextlib.redirect_stdout(self.out):
            return f(*a)

    def state(self):
        files = {}
        for n in sorted(os.listdir(self.root)):
            with open(os.path.join(self.root, n), "rb") as fh:
                files[n] = fh.read()
        log = [x.replace(self.root, "ROOT") for x in self.out.getvalue().splitlines()]
        return json.dumps(self.t.data, sort_keys=True), files, log


def scenario(mod_new):
    """The same steps on v7.38 and mod_new; returns the steps that differed."""
    a, b = Lb(old, os.path.join(d, f"lb-old-{scenario.n}")), Lb(mod_new, os.path.join(d, f"lb-new-{scenario.n}"))
    scenario.n += 1
    sides = (a, b)
    r = random.Random(7)
    data = {}
    for ev in EVS:
        data[str(ev)] = {}
        for k in r.sample(PKEYS[:NM], 300):
            data[str(ev)][k] = dict(name="", time_ms=r.randrange(40000, 90000), car=5, pr=40.0, date="2026-12-01")
    for s in sides:
        s.t.data = copy.deepcopy(data)
    lines = []
    for _ in range(4000):           # mostly no-ops: wrong time, or an approve of a time not held
        m = r.randrange(B, B + NM + 40)
        ev = r.choice(EVS)
        lines.append(f"{r.choice(['approve', 'reject'])} member {m} event {ev} time {r.randrange(40000, 90000)}")
    stamp = [1_700_000_000_000_000_000]

    def write(text):
        stamp[0] += 10_000_000_000
        for s in sides:
            with open(s.lb, "w") as fh:
                fh.write(text)
            bump(s.lb, stamp[0])

    def key_of(m):
        return a.t.by_member[m]       # the same on both sides

    def hold(m, ev, ms=None):
        for s in sides:
            e = s.t.data[str(ev)].setdefault(key_of(m), dict(name="", time_ms=ms or 55555, car=5, pr=40.0))
            if ms:
                e["time_ms"] = ms
            e["held"], e["held_at"] = ["t4"], 1_800_000_000

    diffs = []
    step = [0]

    def sync(what):
        step[0] += 1
        na, nb = a.run(a.t.apply_actions), b.run(b.t.apply_actions)
        if na != nb or a.state() != b.state():
            diffs.append(f"{step[0]} {what}: acted {na} / {nb}")
        return na

    write(f"member {B + 1}\n" + "\n".join(lines) + "\n")
    sync("first read (rejects of stored times act)")
    sync("again: nothing acts")
    # times that become held, no file change
    targets = []
    for ln in lines[:400]:
        v, _m, m, _e, ev, _t, ms = ln.split()
        if v == "approve" and int(m) < B + NM:
            targets.append((int(m), int(ev), int(ms)))
    for m, ev, ms in targets[:30]:
        hold(m, ev, ms)
    n = sync("30 times held that approve lines name")
    sync("held again after acting: nothing")
    # lines added and removed
    m, ev = B + 17, EVS[3]
    hold(m, ev, 61234)
    write("\n".join(lines[1:] + [f"approve member {m} event {ev} time 61234"]) + "\n")
    sync("a line added")
    hold(B + 18, EVS[4], 61235)
    write("\n".join(lines[2:] + [f"reject member {B + 18} event {EVS[4]} time 61235"]) + "\n")
    sync("a line added, two removed")
    # a link: the line names a secondary; its group's record (the primary's key) holds the time
    p, sec = B + 40, B + 41
    hold(p, EVS[5], 62000)
    write("\n".join(lines[2:] + [f"approve member {sec} event {EVS[5]} time 62000"]) + "\n")
    sync("line for a secondary not yet linked")
    for s in sides:
        s.t.links.add(sec, p, today="2026-12-11")
    sync("linked: the line acts on the primary's time")
    hold(p, EVS[5], 62000)
    for s in sides:
        s.t.links.remove(sec)
    sync("unlinked: the line names the secondary's own (no) time")
    hold(sec, EVS[5], 62000)
    sync("the secondary's own time held")
    # a new member: a line for an id that doesn't exist yet
    newm = B + NM
    write("\n".join(lines[2:] + [f"reject member {newm} event {EVS[6]} time 63000"]) + "\n")
    sync("line for an unknown member")
    for s in sides:
        s.run(s.t.add_member, PKEYS[NM], False)
        s.t.data[str(EVS[6])][PKEYS[NM]] = dict(name="", time_ms=63000, car=5, pr=40.0)
    sync("the member arrives with that time")
    # members replaced (as MemberMove.put_back does): a key moves to another id
    hold(B + 60, EVS[7], 64000)
    write("\n".join(lines[2:] + [f"approve member {B + 61} event {EVS[7]} time 64000"]) + "\n")
    sync("line for member 61; the time is member 60's")
    for s in sides:
        ms = dict(s.t.members)
        k60, k61 = s.t.by_member[B + 60], s.t.by_member[B + 61]
        ms[k60], ms[k61] = B + 61, B + 60
        s.t.members = ms
        s.t.by_member = {i: k for k, i in ms.items()}
    sync("members replaced: member 61 now owns that key")
    # same file contents, new stamp; then the file removed
    write("\n".join(lines[2:]) + "\n")
    for m, ev, ms in targets[30:60]:
        hold(m, ev, ms)
    sync("rewritten, more times held")
    for s in sides:
        os.remove(s.lb)
    hold(*targets[0])
    sync("file removed: nothing acts")
    write("\n".join(lines) + "\n")
    sync("file back")
    for _ in range(5):              # random holds between syncs
        for m, ev, ms in r.sample(targets, 10):
            hold(m, ev, ms)
        sync("random holds")
    return diffs, n


scenario.n = 0
diffs, acted = scenario(server)
for x in diffs:
    check(False, f"item 3: step {x}")
check(acted > 0, "item 3: the held times acted")

# mutation checks: a cache that never refreshes, or one keyed on the file only, must fail
real_plan = server.Times.action_plan


def stale(self, actions):
    p = self.__dict__.get("_stale_plan")
    if p is None:
        p = self._stale_plan = real_plan(self, actions)
    return p


def file_only(self, actions):
    p = self.__dict__.get("_file_plan")
    if p is None or p[0] is not actions:
        p = self._file_plan = (actions, real_plan(self, actions))
    return p[1]


for nm, f in (("never refreshes", stale), ("refreshes on a file change only", file_only)):
    server.Times.action_plan = f
    try:
        md, _ = scenario(server)
    finally:
        server.Times.action_plan = real_plan
    check(bool(md), f"item 3: mutation check: a plan that {nm} must fail")
    print(f"   mutation: a plan that {nm}: {len(md)} step(s) differ, e.g. {md[0] if md else '-'}")

# the plan is kept while nothing changed, and rebuilt after each change
t = Lb(server, os.path.join(d, "lb-keep")).t
with open(t.lb_banned.path, "w") as fh:
    fh.write(f"approve member {B} event 15000 time 1\n")
t.lb_banned.refresh(force=True)
p0 = t.action_plan(t.lb_banned.actions)
check(t.action_plan(t.lb_banned.actions) is p0, "item 3: plan kept while nothing changed")
t.links.add(B + 1, B, today="2026-12-11")
check(t.action_plan(t.lb_banned.actions) is not p0, "item 3: new plan after a link")
p1 = t.action_plan(t.lb_banned.actions)
t.add_member(PKEYS[NM], save=False)
check(t.action_plan(t.lb_banned.actions) is not p1, "item 3: new plan after a new member")
print(f"6. item 3: {scenario.n} runs; v7.38 and v7.39+ equal at every step ({acted} acted on held times at once)")

# timing (information): one sync's apply_actions with 4,000 lines, nothing to do
ta, tb = Lb(old, os.path.join(d, "lb-t-old")), Lb(server, os.path.join(d, "lb-t-new"))
text = "\n".join(f"{['approve', 'reject'][i % 2]} member {B + i % NM} event {EVS[i % 25]} time {i}"
                 for i in range(4000)) + "\n"
for s in (ta, tb):
    with open(s.lb, "w") as fh:
        fh.write(text)
    s.run(s.t.lb_banned.refresh, True)
    s.t.data = {str(ev): {k: dict(name="", time_ms=50000, car=5, pr=40.0) for k in PKEYS[:300]} for ev in EVS}
tm = []
for s in (ta, tb):
    s.run(s.t.apply_actions)
    t0 = time.perf_counter()
    for _ in range(200):
        s.run(s.t.apply_actions)
    tm.append(1000 * (time.perf_counter() - t0) / 200)
print(f"timing: apply_actions, 4,000 lines (no-ops): old {tm[0]:.2f} ms, new {tm[1]:.2f} ms per sync")

# ---- 7. item 5: AdmitFile keeps what it wrote ------------------------------------

clk = [1_800_000_000.25]


def wall():
    return clk[0]


pa, pb = os.path.join(d, "admit-old.json"), os.path.join(d, "admit-new.json")
la, lb_ = [], []
fa = oldp.AdmitFile(pa, ttl_s=100, write_s=10, clock=wall, log=la.append)
fb = policy.AdmitFile(pb, ttl_s=100, write_s=10, clock=wall, log=lb_.append)
reads = [0]
real_open = open


def counting_open(path, *a, **k):
    if path == pb and (not a or "r" in a[0]):
        reads[0] += 1
    return real_open(path, *a, **k)


r = random.Random(5)
ips = [f"ip:10.1.{i // 200}.{i % 200}" for i in range(400)]
labels = ["PRR b60-beta", "PRR b61-beta", "PRR i30-beta", "PRR b62-stable \"q\" é"]
policy.open = counting_open         # the module's own open: counts re-reads of the file
try:
    for i in range(3000):
        clk[0] += r.choice([0.25, 0.5, 3.0, 11.0, 0.0])
        op = r.random()
        if op < 0.6:
            k, lab = r.choice(ips), r.choice(labels)
            fa.add(k, lab)
            fb.add(k, lab)
        elif op < 0.97:
            k = r.choice(ips + ["ip:9.9.9.9"])
            check(fa.get(k) == fb.get(k), f"item 5: get({k}) at step {i}")
        elif op < 0.985:            # another process writes the file
            txt = json.dumps({"version": 1, "keys": {r.choice(ips): ["PRR b70-beta", clk[0] - 5]}})
            for p in (pa, pb):
                with real_open(p, "w") as fh:
                    fh.write(txt + " " * (i % 3))
        else:                       # a broken file, then the next add rewrites it
            for p in (pa, pb):
                with real_open(p, "w") as fh:
                    fh.write("{broken" + "x" * (i % 5))
        with real_open(pa, "rb") as x, real_open(pb, "rb") as y:
            if x.read() != y.read():
                check(False, f"item 5: file bytes at step {i}")
                break
    for k in ips:
        check(fa.get(k) == fb.get(k), f"item 5: final get({k})")
finally:
    del policy.open
check([x.replace(pa, "P") for x in la] == [x.replace(os.path.join(d, "admit-new.json"), "P") for x in lb_] and la,
      f"item 5: same log lines ({len(la)} / {len(lb_)})")
# no re-read after its own write; an outside write is read
fc = policy.AdmitFile(os.path.join(d, "admit-c.json"), clock=wall, log=lambda *_: None)
fc.add("ip:1.1.1.1", "PRR b60-beta")
policy.open = counting_open
pb = fc.path
reads[0] = 0
try:
    fc.get("ip:1.1.1.1")
    clk[0] += 1000
    fc.add("ip:203.0.113.7", "PRR b60-beta")
    fc.get("ip:203.0.113.7")
    check(reads[0] == 0, f"item 5: own writes not read back ({reads[0]} reads)")
    with real_open(fc.path, "w") as fh:
        fh.write(json.dumps({"version": 1, "keys": {"ip:2.2.2.2": ["PRR b61-beta", clk[0]]}}) + "  ")
    check(fc.get("ip:2.2.2.2") == "PRR b61-beta" and reads[0] == 1, "item 5: an outside write is read")
finally:
    del policy.open
print("7. item 5: AdmitFile v1.6 and v1.7: same file bytes, get() answers and log lines through 3,000 steps "
      "(adds, expiry, outside writes, a broken file); its own writes are not read back")

# timing (information): 2,000 adds of 400 addresses (each write; no write_s gate)
for nm, mod in (("old", oldp), ("new", policy)):
    p = os.path.join(d, f"admit-t-{nm}.json")
    clk[0] = 1_800_000_000.0
    af2 = mod.AdmitFile(p, ttl_s=1e9, write_s=0, clock=wall, log=lambda *_: None)
    for k in ips:
        af2.add(k, "PRR b60-beta")
    t0 = time.perf_counter()
    for i in range(2000):
        clk[0] += 1
        af2.add(ips[i % 400], "PRR b60-beta")
        af2.get(ips[(i * 7) % 400])
    print(f"timing: AdmitFile add + get, 400 keys: {nm} {1000 * (time.perf_counter() - t0) / 2000:.3f} ms")

# ---- timings (information) --------------------------------------------------

big = {f"{1000 + i // 40}_{15000 + i % 4000}": dict(lap_ms=50000, car=i % 300, top=60.0, path=4000.0)
       for i in range(160_000)}
g.ghosts = big
t0 = time.perf_counter()
for _ in range(20):
    old_top_tops(g, 5, 15005, "x")
t1 = time.perf_counter()
for _ in range(20):
    g.top_tops(5, 15005, "x")
t2 = time.perf_counter()
print(f"timing: top_tops on 160k ghosts: old {1000 * (t1 - t0) / 20:.1f} ms, new {1000 * (t2 - t1) / 20:.3f} ms")
ev = str(EVENTS[1])
t.data[ev] = {k: dict(name="", time_ms=40000 + i, car=5, pr=40.0) for i, k in enumerate(keys)}
for i in range(3000):
    k = f"h:{i:064x}"
    t.data[ev][k] = dict(name="", time_ms=50000 + i, car=5, pr=40.0)
t0 = time.perf_counter()
for _ in range(10):
    old_rows(t, int(ev), keys[3])
t1 = time.perf_counter()
for _ in range(10):
    t.rows(int(ev), keys[3])
t2 = time.perf_counter()
print(f"timing: rows() of {len(t.data[ev])} entries: old {100 * (t1 - t0):.1f} ms, new {100 * (t2 - t1):.1f} ms")

# ---- v7.43 (#1673): CC v7.39 from git -----------------------------------------

V739_COMMIT = "8f80aa6"         # main after PR #1665 (CC v7.39)
V739_MD5 = "3f1ded088ec6b38f2c6d301db0f65ab5"
old39 = from_git("tools/rr3_cc_server.py", V739_MD5, "rr3_cc_server_v739", commit=V739_COMMIT)
check(old39.VERSION == "7.39", "versions: CC v7.39 from git")


class Clk:
    """A clock per Times, so both versions see the same times."""

    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        self.t += 2.0
        return self.t


def stamp(path, ns):
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + ns))


class Side:
    """One version's Times and everything around it, built from a seed;
    every change is made from that seed too, so both sides stay equal."""

    def __init__(self, mod, seed, n_members=4000):
        self.mod, self.r, self.log = mod, random.Random(seed), []
        self.d = d = tempfile.mkdtemp()
        lg = self.log.append
        self.skey = b"k" * 32
        self.names_path = os.path.join(d, "names.json")
        t = self.t = mod.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=self.skey,
                               names_path=self.names_path, members_path=os.path.join(d, "members.json"),
                               usernames_path=os.path.join(d, "usernames.json"),
                               shadow_path=os.path.join(d, "shadowed.json"), shadow_other=True)
        r = self.r
        self.aids = [f"{r.getrandbits(64):016x}" for _ in range(80)]
        self.keys = [t.names_key(a) for a in self.aids] + [f"h:{r.getrandbits(256):064x}"
                                                           for _ in range(n_members - 80)]
        for k in self.keys:
            t.add_member(k, save=False)
        self.keys.append("oldname")      # a name-keyed entry from before player keys
        for k in self.keys[::4]:
            t.usernames[k] = f"user{r.randrange(100000)}"
        self.events = [74842, 15001, 15002, 15003, 15004, 4321, 9999, min(mod.IGNORED_EVENTS)]
        for ev in self.events:
            rows = {}
            for k in r.sample(self.keys, min(1500, len(self.keys) * 3 // 8)):
                rows[k] = self.entry()
            t.data[str(ev)] = rows
        fr = mod.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
        for _ in range(3000):
            a, b = r.sample(self.keys[:-1], 2)
            fr.pairs[frozenset((a, b))] = r.randrange(10**9)
        t.friends = fr
        self.links = mod.MemberLinks(os.path.join(d, "links.json"), log=lg)
        self.mids = sorted(t.by_member)
        for _ in range(150):
            a, b = r.sample(self.mids, 2)
            if not self.links.refusal(a, b):
                self.links.add(a, b, today="2026-12-12")
        t.links = self.links
        self.lb, self.ts, self.bl = (os.path.join(d, n) for n in ("lb-banned.txt", "lb-testers.txt", "bl.txt"))
        self.banned_m, self.testers_m = set(r.sample(self.mids, 40)), set(r.sample(self.mids, 20))
        self.blocked_m = set(r.sample(self.mids, 30))
        self.ns = 0
        for p, ms in ((self.lb, self.banned_m), (self.ts, self.testers_m), (self.bl, self.blocked_m)):
            self.write_list(p, ms)
        clk = Clk()
        t.lb_banned = mod.HiddenList(self.lb, log=lg, clock=clk, label="lb-banned", diff=True, actions=True)
        t.testers = mod.HiddenList(self.ts, log=lg, clock=clk, label="lb-testers", diff=True)
        t.blocklist = policy.Blocklist(self.bl, refresh_s=0.1, clock=clk, log=lg)
        t.blocklist.group = t.group_members
        for k in r.sample(self.keys[:-1], 30):
            t.shadowed.add(k)
        t.admins = {t.members[self.keys[7]]}
        self.names = {self.aids[0]: "AidName", self.keys[100]: "Direct100", self.aids[5]: "y" * 40,
                      "zzzz": "Nobody", self.keys[101]: "First101", self.aids[1]: "Second1"}
        self.names[t.names_key(self.aids[1])] = "Dup1"
        self.write_names()
        self.viewers = r.sample(self.keys, 24) + [None, "unknown", self.keys[7]] \
            + r.sample(sorted(t.shadowed), 2) + [t.by_member[m] for m in sorted(self.banned_m)[:2]]
        self.ratings = Ratings([(m, {"rating": 3000 - i}) for i, m in enumerate(r.sample(self.mids, 600))])

    def entry(self):
        r = self.r
        e = dict(name="", time_ms=r.randrange(40000, 90000), car=r.randrange(1, 400),
                 pr=round(r.uniform(20, 80), 1), date="2026-12-01", t=r.randrange(1_700_000_000, 1_800_000_000))
        x = r.random()
        if x < 0.08:
            e["held"] = ["t2"]
            if r.random() < 0.7:
                e["prev"] = dict(time_ms=e["time_ms"] + 900, car=e["car"], pr=e["pr"], t=e["t"] - 99)
        elif x < 0.09:
            e["car"] = -1               # entry_problem
        return e

    def write_list(self, path, members, extra=""):
        with open(path, "w") as f:
            f.write(extra + "".join(f"member {m}\n" for m in sorted(members)))
        self.ns += 10**7
        stamp(path, self.ns)

    def write_names(self):
        with open(self.names_path, "w") as f:
            json.dump(self.names, f)
        self.ns += 10**7
        stamp(self.names_path, self.ns)

    # changes (each side draws the same numbers)
    def c_ban(self):
        self.banned_m.symmetric_difference_update(self.r.sample(self.mids, 3))
        self.write_list(self.lb, self.banned_m)

    def c_tester(self):
        self.testers_m.symmetric_difference_update(self.r.sample(self.mids, 3))
        self.write_list(self.ts, self.testers_m)

    def c_block(self):
        self.blocked_m.symmetric_difference_update(self.r.sample(self.mids, 3))
        self.write_list(self.bl, self.blocked_m)

    def c_link(self):
        a, b = self.r.sample(self.mids, 2)
        if self.r.random() < 0.5 and self.links.groups:
            self.links.remove(self.r.choice(self.r.choice(self.links.groups)))
        elif not self.links.refusal(a, b):
            self.links.add(a, b, today="2026-12-12")

    def c_shadow(self):
        k = self.r.choice(self.keys[:-1])
        self.t.set_shadowed(k, k not in self.t.shadowed)

    def c_names(self):
        self.names[self.r.choice(self.keys[:-1])] = f"N{self.r.randrange(999)}"
        self.write_names()

    def c_held(self):
        ev = str(self.r.choice(self.events[:-1]))
        for k in self.r.sample(sorted(self.t.data[ev]), 20):
            e = self.t.data[ev][k]
            if e.get("held"):
                e.pop("held")
                e.pop("prev", None)
            else:
                e["held"] = ["t9"]
                if self.r.random() < 0.6:
                    e["prev"] = dict(time_ms=e["time_ms"] + 333, car=e["car"], pr=e["pr"])
        self.saved([ev])

    def saved(self, evs):
        """Times.save() as CC calls it after changing entries (v7.41+: drops
        those events' cached boards; v7.39 takes no events)."""
        if hasattr(self.t, "board_changed"):
            self.t.save(evs)
        else:
            self.t.save()

    def c_new_ruled(self):
        """A time stored under a key before it is a member, a blocklist rule
        naming its id before it exists; then add_member."""
        k = f"h:{self.r.getrandbits(256):064x}"
        m = self.t.next_member
        self.blocked_m.add(m)
        self.write_list(self.bl, self.blocked_m)
        evs = self.r.sample(self.events[:-1], 3)
        for ev in evs:
            self.t.data[str(ev)][k] = dict(name="", time_ms=self.r.randrange(40000, 41000), car=5, pr=40.0)
        self.saved(evs)
        self.keys.insert(-1, k)
        return k

    def c_new_ruled_add(self, k):
        self.t.add_member(k, save=False)
        self.mids.append(self.t.members[k])

    def c_new_plain(self):
        for _ in range(self.r.randrange(1, 4)):
            k = f"h:{self.r.getrandbits(256):064x}"
            self.t.add_member(k, save=False)
            self.mids.append(self.t.members[k])
            ev = self.r.choice(self.events[:-1])
            self.t.data[str(ev)][k] = self.entry()
            self.saved([ev])
            self.keys.insert(-1, k)

    def c_members_replaced(self):
        self.t.members = dict(self.t.members)
        self.t.by_member = {i: k for k, i in self.t.members.items()}


def answers(sd):
    """Everything the boards answer, for every event and viewer, and the
    log lines written meanwhile."""
    mod, t, out = sd.mod, sd.t, []
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        for ev in sd.events:
            for v in sd.viewers:
                for word in (0, mod.COMP_FIRST_WORD):
                    out.append(mod.group_answer(struct.pack("<3I", word, 0, ev), t, v))
                out.append(mod.leaderboard_rows(ev, v, t))
                out.append(t.rows(ev, v, friends_ok=True))
                out.append(t.rows(ev, v, show_all=True))
        for v in sd.viewers:
            out.append(mod.omp_board_rows(sd.ratings, OMP_P, v, t, 0))
        for k in sd.keys[::7] + ["unknown"]:
            out.append(t.display_name(k))
    log = [x.replace(sd.d, "<dir>") for x in buf.getvalue().splitlines() + sd.log]
    sd.log.clear()
    return out, log


CHANGES = ["c_ban", "c_tester", "c_block", "c_link", "c_shadow", "c_names", "c_held", "c_new_ruled",
           "c_new_plain", "c_members_replaced"]


def scenario8(steps=60, seed=1673, n_members=4000, cache=False):
    """Returns how many comparisons differed (0 = equal everywhere).
    cache: v7.41's board cache on, its clock stopped (no board ever
    expires, so a board kept too long shows); else off (BOARD_CACHE_S 0:
    every board built, v7.39's path)."""
    keep = server.BOARD_CACHE_S
    server.BOARD_CACHE_S = 5.0 if cache else 0
    try:
        return _scenario8(steps, seed, n_members, cache)
    finally:
        server.BOARD_CACHE_S = keep


def _scenario8(steps, seed, n_members, cache):
    a, b = Side(old39, seed, n_members), Side(server, seed, n_members)
    if cache:
        b.t.board_clock = lambda: 0.0
    rc = random.Random(seed + 1)
    bad = 0

    def same(label):
        nonlocal bad
        oa, ob = answers(a), answers(b)
        if oa != ob:
            bad += 1
            if not scenario8.quiet:
                diff = sum(1 for x, y in zip(oa[0], ob[0]) if x != y)
                print(f"FAIL 8. {label}: {diff} answer(s) differ, logs equal: {oa[1] == ob[1]}")

    same("start")
    for i in range(steps):
        c = CHANGES[i % len(CHANGES)] if i < len(CHANGES) else rc.choice(CHANGES)
        if c == "c_new_ruled":
            ka, kb = a.c_new_ruled(), b.c_new_ruled()
            same("c_new_ruled (before add_member)")
            a.c_new_ruled_add(ka)
            b.c_new_ruled_add(kb)
        else:
            getattr(a, c)()
            getattr(b, c)()
        same(c)
        scenario8.n += 1
    return bad


scenario8.n, scenario8.quiet = 0, False
for cache_on in (False, True):
    bad = scenario8(cache=cache_on)
    label = "board cache on (clock stopped)" if cache_on else "board cache off"
    check(bad == 0, f"8. item 2: v7.39 and v7.43 boards equal, {label}")
    print(f"8. item 2, {label}: v7.39 and v7.43 equal (10484 both kinds, 10477, rows, OMP board, names, "
          f"log lines) at start and after 60 changes")

# mutation checks: a hide cache that keeps a new member's entry, or one that
# drops it but keeps the cached boards that hold it, must fail
real_grown = server.Times._static_grown


def keeps_new_keys(self, cache, sig, refs):
    c = self._static_cache = (sig, refs, cache[2])
    return c


def keeps_boards(self, cache, sig, refs):
    boards = self.__dict__.pop("_boards", None)     # hide them from the real drop
    try:
        return real_grown(self, cache, sig, refs)
    finally:
        if boards is not None:
            self._boards = boards


scenario8.quiet = True
muts = {}
for nm, fn, cache_on in (("keeps the new member's entry", keeps_new_keys, False),
                         ("keeps the new member's entry (board cache on)", keeps_new_keys, True),
                         ("keeps the boards that hold it (board cache on)", keeps_boards, True)):
    server.Times._static_grown = fn
    try:
        muts[nm] = scenario8(steps=len(CHANGES), seed=99, cache=cache_on)
    finally:
        server.Times._static_grown = real_grown
    check(muts[nm] > 0, f"8. mutation: a cache that {nm} is caught")
scenario8.quiet = False
print("8. mutation checks: a hide cache that " + "; that ".join(f"{k}: differs in {v} step(s)" for k, v in muts.items()))

# a new member with no time keeps the hide cache and every cached board
# (v7.41-v7.42 replaced both on every new member)
keep_s = server.BOARD_CACHE_S
server.BOARD_CACHE_S = 5.0
sdk = Side(server, 5, n_members=800)
sdk.t.board_clock = lambda: 0.0
for ev in sdk.events[:-1]:
    sdk.t.rows(ev, sdk.keys[2])
held = dict(sdk.t._boards)
st0 = sdk.t.static_kinds()
sdk.t.add_member(f"h:{1:064x}", save=False)
for ev in sdk.events[:-1]:
    sdk.t.rows(ev, sdk.keys[2])
check(sdk.t.static_kinds() is st0 and all(sdk.t._boards.get(k) is b for k, b in held.items()) and held,
      "8. a new member with no time keeps the hide cache and the cached boards")
server.BOARD_CACHE_S = keep_s
print(f"8. a new member with no time keeps the hide cache and all {len(held)} cached boards")

# ---- 8. item 3: json.dumps instead of json.dump ------------------------------------
import ast  # noqa: E402
import inspect  # noqa: E402


class DumpToDumps(ast.NodeTransformer):
    """v7.39's json.dump(obj, f, **kw) as v7.43 writes it:
    f.write(json.dumps(obj, **kw))."""
    n = 0

    def visit_Call(self, node):
        self.generic_visit(node)
        fn = node.func
        if isinstance(fn, ast.Attribute) and fn.attr == "dump" and isinstance(fn.value, ast.Name) \
                and fn.value.id == "json" and len(node.args) == 2:
            DumpToDumps.n += 1
            obj, f = node.args
            dumps = ast.Call(ast.Attribute(ast.Name("json", ast.Load()), "dumps", ast.Load()), [obj], node.keywords)
            return ast.Call(ast.Attribute(f, "write", ast.Load()), [dumps], [])
        return node


def strip_docs(tree):
    """Docstrings out (v7.43 adds notes to some)."""
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Module)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) \
                and isinstance(n.body[0].value.value, str):
            n.body = n.body[1:] or [ast.Pass()]
    return tree


def funcs(tree):
    out, stack = {}, []

    class V(ast.NodeVisitor):
        def visit_ClassDef(self, n):
            stack.append(n.name)
            self.generic_visit(n)
            stack.pop()

        def visit_FunctionDef(self, n):
            out[".".join(stack + [n.name])] = n
            stack.append(n.name)
            self.generic_visit(n)
            stack.pop()
    V().visit(tree)
    return out


old_src = inspect.getsource(old39)
new_src = inspect.getsource(server)
old_f, new_f = funcs(ast.parse(old_src)), funcs(ast.parse(new_src))
sites = []
for name, fn in old_f.items():
    if "json.dump(" not in ast.unparse(fn) or "." in name and name.rsplit(".", 1)[0] in old_f:
        continue                         # nested functions are compared with their parent
    want = ast.dump(strip_docs(DumpToDumps().visit(copy.deepcopy(fn))))
    got = ast.dump(strip_docs(copy.deepcopy(new_f[name])))
    check(want == got, f"8. item 3: {name} is v7.39's with json.dump -> f.write(json.dumps(...)) only")
    sites.append(name)
check("json.dump(" not in new_src, "8. item 3: no json.dump( left in v7.43")
check(DumpToDumps.n == 24, f"8. item 3: 24 json.dump sites in v7.39 ({DumpToDumps.n})")
print(f"8. item 3: {DumpToDumps.n} json.dump sites in {len(sites)} functions: each is f.write(json.dumps(...)) "
      f"with the same arguments, nothing else changed: {', '.join(sorted(sites))}")


def shaped(r, depth=0):
    """Real-shaped JSON: member tables, nested records, unicode names,
    floats, ints, None, bools, empty containers, int-like and text keys."""
    x = r.random()
    if depth > 3 or x < 0.35:
        return r.choice([r.randrange(-2**40, 2**40), round(r.uniform(-1e6, 1e6), r.randrange(0, 8)), 1e-7,
                         123456789.125, None, True, False, "", "Ñandú ✓ 車   \"q\" \\ \t",
                         f"h:{r.getrandbits(256):064x}", "x" * r.randrange(0, 40)])
    if x < 0.55:
        return [shaped(r, depth + 1) for _ in range(r.randrange(0, 6))]
    return {r.choice([str(r.randrange(1000, 99999)), f"k{r.randrange(50)}", "é", "Z", "a b"]): shaped(r, depth + 1)
            for _ in range(r.randrange(0, 8))}


KWS = [dict(indent=1), dict(indent=1, sort_keys=True), dict(indent=1, sort_keys=True, ensure_ascii=False),
       dict(separators=(",", ":"))]
rj = random.Random(14)
nj = 0
for _ in range(400):
    obj = shaped(rj)
    for kw in KWS:
        f = io.StringIO()
        json.dump(obj, f, **kw)
        check(json.dumps(obj, **kw) == f.getvalue(), f"8. item 3: json.dumps == json.dump for {kw}")
        nj += 1
print(f"8. item 3: json.dumps == json.dump on {nj} real-shaped objects (Python "
      f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro})")


def leagues_data(r, n):
    return {str(1000 + i): dict(pick=r.randrange(4), served=r.randrange(1, 4), at=r.randrange(1_700_000_000,
            1_800_000_000) + r.random(), **({"force": r.randrange(1, 4)} if r.random() < 0.01 else {}))
            for i in range(n)}


def file_bytes(p):
    with open(p, "rb") as f:
        return f.read()


rf = random.Random(5)
LEAGUES = leagues_data(rf, 30000)
paths = {}
for nm, mod in (("old", old39), ("new", server)):
    root = tempfile.mkdtemp()
    ol = mod.OmpLeagues(os.path.join(root, "omp", "leagues.json"), log=lambda *_: None)
    ol.data = copy.deepcopy(LEAGUES)
    ol.save()
    sd = Side(mod, 77, n_members=600)
    sd.t.save_members()
    sd.t.save_usernames()
    sd.t.save_shadowed()
    sd.links.save()
    fr = sd.t.friends
    n1 = mod.Friends.write(os.path.join(root, "friends.json"), dict(
        friends=sorted([*sorted(p), t_] for p, t_ in fr.pairs.items()), requests=[]))
    n2 = mod.Friends.write(os.path.join(root, "details.json"), {"x": {"é": [1, 2.5, None]}}, compact=True)
    n3 = mod.Friends.write(os.path.join(root, "secrets.json"), {k: "s" for k in sd.keys[:50]}, private=True)
    paths[nm] = dict(leagues=ol.path, members=sd.t.members_path, usernames=sd.t.usernames_path,
                     shadowed=sd.t.shadow_path, links=sd.links.path, friends=os.path.join(root, "friends.json"),
                     details=os.path.join(root, "details.json"), secrets=os.path.join(root, "secrets.json"),
                     ret=(n1, n2, n3), mode=os.stat(os.path.join(root, "secrets.json")).st_mode)
for what in ("leagues", "members", "usernames", "shadowed", "links", "friends", "details", "secrets"):
    check(file_bytes(paths["old"][what]) == file_bytes(paths["new"][what]), f"8. item 3: {what} file bytes")
check(paths["old"]["ret"] == paths["new"]["ret"], "8. item 3: Friends.write return values")
check(paths["old"]["mode"] == paths["new"]["mode"], "8. item 3: Friends.write private mode")
print(f"8. item 3: OmpLeagues.save ({len(LEAGUES)} members, {len(file_bytes(paths['new']['leagues']))} bytes), "
      "save_members, save_usernames, save_shadowed, MemberLinks.save, Friends.write (indented, compact, "
      "private): the same bytes as v7.39")

# timings (information). Built boards (cache off): v7.39 vs v7.43 (the
# --names map once per board). A new member then a 10477 with v7.41's cache
# on: as v7.41-v7.42 (hide cache and every board replaced; _static_grown
# off) vs v7.43. And the 10484 from the cached board vs board_times(), the
# #1673 item 1 not done (taken out again: rows() of the cached board).
ta, tb = Side(old39, 3, 4000), Side(server, 3, 4000)
for sd in (ta, tb):
    big = {k: dict(name="", time_ms=40000 + i * 7 % 50000, car=5, pr=40.0) for i, k in enumerate(sd.keys[:-1])}
    sd.t.data["15001"] = big
    sd.t.rows(15001, sd.keys[3])         # warm the caches
P10484 = struct.pack("<3I", server.COMP_FIRST_WORD, 0, 15001)


def per_call(fn, reps):
    t0 = time.perf_counter()
    for _ in range(reps):
        fn()
    return 1000 * (time.perf_counter() - t0) / reps


keep_s = server.BOARD_CACHE_S
server.BOARD_CACHE_S = 0
print(f"timing: 10477 rows() built, 4,000 entries: v7.39 "
      f"{per_call(lambda: old39.leaderboard_rows(15001, ta.keys[3], ta.t), 20):.2f} ms, v7.43 "
      f"{per_call(lambda: server.leaderboard_rows(15001, tb.keys[3], tb.t), 20):.2f} ms")
server.BOARD_CACHE_S = 5.0


def board_times(t, event, key):
    """#1673 item 1 as first written (v7.43 draft): the board's times
    without rows."""
    entries = {} if event in server.IGNORED_EVENTS else t.data.get(str(event), {})
    out, static = [], (t.static_kinds() if entries else None)
    for k, e in entries.items():
        if t.entry_problem(e):
            continue
        e = t.shown(k, e, key, False, event, static)
        if e is not None:
            out.append(e["time_ms"])
    out.sort()
    return out


tb.t.rows(15001, tb.keys[3])
check(server.group_answer(P10484, tb.t, tb.keys[3])
      == server.competition_groups_reply(board_times(tb.t, 15001, tb.keys[3])), "board_times sketch")
print(f"timing: 10484 (competition), 4,000 entries, cache on: rows() of the cached board "
      f"{per_call(lambda: server.group_answer(P10484, tb.t, tb.keys[3]), 200):.3f} ms, board_times() "
      f"{per_call(lambda: server.competition_groups_reply(board_times(tb.t, 15001, tb.keys[3])), 20):.3f} ms")


def new_member_then_board(sd):
    def f():
        sd.t.add_member(f"h:{sd.r.getrandbits(256):064x}", save=False)
        sd.t.rows(15001, sd.keys[3])
    return f


server.Times._static_grown = lambda self, cache, sig, refs: None     # v7.41-v7.42: renew all
t_old = per_call(new_member_then_board(tb), 20)
server.Times._static_grown = real_grown
print(f"timing: add_member + 10477 rows(), 4,000 entries, cache on: as v7.42 {t_old:.2f} ms, "
      f"v7.43 {per_call(new_member_then_board(tb), 20):.3f} ms")
server.BOARD_CACHE_S = keep_s
for nm, mod in (("v7.39", old39), ("v7.43", server)):
    ol = mod.OmpLeagues(os.path.join(tempfile.mkdtemp(), "leagues.json"), log=lambda *_: None)
    ol.data = LEAGUES
    print(f"timing: OmpLeagues.save, 30,000 members: {nm} {per_call(ol.save, 10):.1f} ms")


# ---- v7.48 (#1686): CC v7.47 from git, a missing lb-testers / lb-banned file ----

V747_COMMIT = "910ab8b"         # main after PR #1684 (CC v7.47)
V747_MD5 = "c0d914f773e582a76d0cfa1a3ad34986"
old47 = from_git("tools/rr3_cc_server.py", V747_MD5, "rr3_cc_server_v747", commit=V747_COMMIT)
check(old47.VERSION == "7.47", "versions: CC v7.47 from git")
# section 5 set WRITE_AT_ONCE on this code (and v7.38) for the whole run; v7.47 is a
# separate module: same setting on both sides, or only this side's save() writes
# times.json at once (the first run of this section compared that by mistake)
old47.WRITE_AT_ONCE[0] = server.WRITE_AT_ONCE[0]


class HandClock:
    """A clock moved by hand (seconds), for the lists' once-a-second check."""

    def __init__(self):
        self.t = 5000.0

    def __call__(self):
        return self.t


def scenario9(compare=True, quiet=False):
    """Two Times (v7.47 from git, this code) on the same data, with
    --lb-testers, --lb-banned and --blocklist files that don't exist, the
    lists' clock moved by hand (0.5 s a step) and v7.41's board cache on
    (its clock stopped). Returns (failed expectations of this code, the
    v7.47 hide cache renewals while the files were missing, labels).
    compare: also compare every answer and log line with v7.47."""
    keep = server.BOARD_CACHE_S, old47.BOARD_CACHE_S
    server.BOARD_CACHE_S = old47.BOARD_CACHE_S = 60.0
    try:
        return _scenario9(compare, quiet)
    finally:
        server.BOARD_CACHE_S, old47.BOARD_CACHE_S = keep


def _scenario9(compare, quiet):
    sides = [Side(old47, 1686, 1500), Side(server, 1686, 1500)] if compare else [Side(server, 1686, 1500)]
    for sd in sides:
        for p in (sd.lb, sd.ts, sd.bl):
            os.remove(p)
        sd.clk = HandClock()
        lg = sd.log.append
        mod, t = sd.mod, sd.t
        t.lb_banned = mod.HiddenList(sd.lb, log=lg, clock=sd.clk, label="lb-banned", diff=True, actions=True)
        t.testers = mod.HiddenList(sd.ts, log=lg, clock=sd.clk, label="lb-testers", diff=True)
        t.blocklist = policy.Blocklist(sd.bl, refresh_s=1.0, clock=sd.clk, log=lg)
        t.blocklist.group = t.group_members
        t.board_clock = lambda: 0.0
        sd.viewers = sd.viewers[:8] + [None]
    b = sides[-1]
    a = sides[0] if compare else None
    bad, labels, old_renewed = 0, [], 0

    def expect(ok, label):
        nonlocal bad
        if not ok:
            bad += 1
            labels.append(label)
            if not quiet:
                print(f"FAIL 9. {label}")

    def same(label):
        if compare:
            oa, ob = answers(a), answers(b)
            expect(oa == ob, f"{label}: v7.47 and v7.48 answers and log lines equal")
        else:
            answers(b)

    def boards(sd):
        return dict(sd.t.__dict__.get("_boards") or {})

    def tick(sec):
        for sd in sides:
            sd.clk.t += sec

    def steady(label, steps=20):
        """steps x 0.5 s with nothing changed: this code keeps the hide
        cache, every cached board and the lists' objects."""
        nonlocal old_renewed
        st, bd = b.t.static_kinds(), boards(b)
        objs = (b.t.testers.members, b.t.testers.actions, b.t.lb_banned.members, b.t.lb_banned.actions)
        prev = a.t.static_kinds() if compare else None
        for _ in range(steps):
            tick(0.5)
            same(label)
            if compare:
                cur = a.t.static_kinds()
                old_renewed += cur is not prev
                prev = cur
        expect(b.t.static_kinds() is st, f"{label}: the hide cache kept over {steps * 0.5:g} s")
        expect(bd and all(boards(b).get(k) is x for k, x in bd.items()),
               f"{label}: the {len(bd)} cached boards kept over {steps * 0.5:g} s")
        now = (b.t.testers.members, b.t.testers.actions, b.t.lb_banned.members, b.t.lb_banned.actions)
        expect(all(x is y for x, y in zip(objs, now)), f"{label}: the lists' objects kept")

    def change(label, fn, renews):
        st, bd = b.t.static_kinds(), boards(b)
        for sd in sides:
            fn(sd)
        tick(1.1)
        same(label)
        kept_st = b.t.static_kinds() is st
        kept_bd = any(boards(b).get(k) is x for k, x in bd.items())
        if renews:
            expect(not kept_st and not kept_bd, f"{label}: the hide cache and the boards renewed")
        else:
            expect(kept_st and len(bd) == len(boards(b)) and not
                   any(boards(b).get(k) is not x for k, x in bd.items()),
                   f"{label}: the hide cache and the boards kept (same members)")

    same("start")
    steady("both files missing (and the blocklist)")
    m1, m2 = b.mids[3], b.mids[4]
    for path, nm in ((b.ts, "lb-testers"), (b.lb, "lb-banned")):
        p = os.path.basename(path)
        change(f"{nm} created empty", lambda sd: sd.write_list(os.path.join(sd.d, p), ()), False)
        steady(f"{nm} empty")
        change(f"{nm} created with a member", lambda sd: sd.write_list(os.path.join(sd.d, p), {m1}), True)
        steady(f"{nm} with a member", 6)
        change(f"{nm} edited: another member", lambda sd: sd.write_list(os.path.join(sd.d, p), {m1, m2}), True)
        change(f"{nm} edited: same members, a comment added",
               lambda sd: sd.write_list(os.path.join(sd.d, p), {m1, m2}, "# note\n"), False)
        change(f"{nm} removed", lambda sd: os.remove(os.path.join(sd.d, p)), True)
        steady(f"{nm} missing again")
    if compare:
        for sd in sides:            # every file these Times write
            sd.saved(None)
            sd.t.save_times(force=True)
            sd.t.save_members()
            sd.t.save_usernames()
            sd.t.save_shadowed()
        fa = {n: file_bytes(os.path.join(a.d, n)) for n in sorted(os.listdir(a.d))}
        fb = {n: file_bytes(os.path.join(b.d, n)) for n in sorted(os.listdir(b.d))}
        differ = sorted(n for n in fa.keys() | fb.keys() if fa.get(n) != fb.get(n))
        expect(not differ and "times.json" in fa,
               f"files equal ({len(fa)} files: {', '.join(sorted(fa))}; differ: {differ})")
    return bad, old_renewed, labels


bad9, old_renewed, _ = scenario9()
check(bad9 == 0, "9. v7.48: a missing lb-testers / lb-banned file keeps the hide cache and the boards")
check(old_renewed >= 40, f"9. v7.47 renews the hide cache about once a second with a file missing ({old_renewed})")
print(f"9. v7.48 and v7.47: same answers (10484 both kinds, 10477, rows, OMP board, names), log lines and files "
      f"at every step; v7.48 keeps the hide cache, the cached boards and the lists' objects while a file is "
      f"missing (v7.47 renewed its hide cache {old_renewed} times in the same steps), renews them when a "
      f"file is created with a member, edited or removed, keeps them for an empty file or an edit with the "
      f"same members")

# mutation checks: reverting item 1 (_list_sig by id()) or item 2 (refresh()
# with new frozensets every check) must fail
real_list_sig, real_refresh = server.Times.__dict__["_list_sig"], server.HiddenList.refresh


def list_sig_by_id(x, refs):
    if x is None:
        return None
    if isinstance(x, server.HiddenList):
        x.refresh()
        x = x.members
    if not isinstance(x, frozenset):
        x = frozenset(x)
    refs.append(x)
    return id(x)


muts9 = {}
for nm, sig, ref in (("item 1 reverted (_list_sig by id())", staticmethod(list_sig_by_id), real_refresh),
                     ("item 2 reverted (refresh() as v7.47)", real_list_sig, old47.HiddenList.refresh),
                     ("items 1 and 2 reverted", staticmethod(list_sig_by_id), old47.HiddenList.refresh)):
    server.Times._list_sig, server.HiddenList.refresh = sig, ref
    try:
        muts9[nm] = scenario9(compare=False, quiet=True)
    finally:
        server.Times._list_sig, server.HiddenList.refresh = real_list_sig, real_refresh
    check(muts9[nm][0] > 0, f"9. mutation: {nm} is caught")
print("9. mutation checks: " + "; ".join(f"{k}: {v[0]} failed expectation(s)" for k, v in muts9.items()))


if FAILS:
    print(f"rr3_cc_cpu_test: {len(FAILS)} FAILED")
    sys.exit(1)
print("rr3_cc_cpu_test: all checks passed")
