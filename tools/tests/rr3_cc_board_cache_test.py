#!/usr/bin/env python3
"""Checks the board cache of tools/rr3_cc_server.py v7.41 (issue #1413
F11): Times.rows(event, key) for the in-game boards (10477, 10484) comes
from the event's cached public board, kept BOARD_CACHE_S (v7.41: 5 s;
v7.46, F14: 60 s).

On made-up data shaped like the box's (held times with and without a
previous best, broken entries, equal times, links, lb-banned, testers,
blocklist, shadowed players, --names), every answer is compared with the
uncached build (Times.built_rows, the v7.39 code path), for every event
and many viewers (none, unknown, on the board, not on it, held, banned,
shadowed), with the 10484 group answer and the 10477 payload bytes too:

1. Cold and warm cache: the same answers; the second call reuses the
   board (same object) and the cached rows keep their ranks.
2. Changes that must show at once: a new best through add_history (only
   that event's board is dropped), Times.save() with and without events,
   the ban, tester, blocklist, link and shadow lists, a new member, a
   replaced event dict.
3. The asking player's own row is always live: their entry changed,
   held, broken or removed without save(), and a new entry newer than the
   board (falls back to the build).
   An edit of the --names file and an in-game rename (set_username) too.
4. A change allowed to lag up to BOARD_CACHE_S: another player's held
   flag set without save(); exact again once BOARD_CACHE_S has passed.
5. A random run of 400 changes (saved, unsaved own, unsaved other, list
   changes, clock steps): after each, own rows are live and every answer
   is exact whenever the change was saved or BOARD_CACHE_S passed.
6. Old boards are dropped; BOARD_CACHE_S = 0 builds every time; friends'
   and admin views (friends_ok, show_all) are never cached.

Also prints old and new timings for a 12,000-row board (information).

Usage: python3 tools/tests/rr3_cc_board_cache_test.py

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.
"""
import json
import os
import random
import struct
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_build_policy as policy  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print("FAIL", what)


class Clock:
    t = 1000.0

    def __call__(self):
        Clock.t += 2.0                  # every call is past the files' refresh gate
        return Clock.t


class BoardClock:
    """The board cache's clock (Times.board_clock), moved by hand."""
    now = 50.0

    def __call__(self):
        return BoardClock.now


def write_list(path, members):
    with open(path, "w") as f:
        f.write("".join(f"member {m}\n" for m in sorted(members)))
    st = os.stat(path)
    Clock.t += 10
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + int(Clock.t * 1e6)))


rnd = random.Random(1413)
d = tempfile.mkdtemp()
skey = server.load_server_key(os.path.join(d, "server.key"))
names_path = os.path.join(d, "names.json")
t = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=skey, names_path=names_path,
                 members_path=os.path.join(d, "members.json"), usernames_path=os.path.join(d, "usernames.json"),
                 shadow_path=os.path.join(d, "shadowed.json"), shadow_other=True)
t.board_clock = BoardClock()
aids = [f"{rnd.getrandbits(64):016x}" for _ in range(60)]
keys = [t.names_key(a) for a in aids] + [f"h:{rnd.getrandbits(256):064x}" for _ in range(340)] + ["oldname"]
for k in keys:
    if ":" in k:
        t.add_member(k, save=False)
for k in keys[::3]:
    t.usernames[k] = f"user{rnd.randrange(10000)}"


def new_entry():
    e = dict(name="", time_ms=rnd.choice([rnd.randrange(40000, 90000), 55555]),    # some equal times
             car=rnd.randrange(1, 400), pr=round(rnd.uniform(20, 80), 1), date="2026-12-01",
             t=rnd.randrange(1_700_000_000, 1_800_000_000))
    if rnd.random() < 0.08:
        e["held"] = ["t2"]
        if rnd.random() < 0.7:
            e["prev"] = dict(time_ms=e["time_ms"] + 900, car=e["car"], pr=e["pr"], t=e["t"] - 99)
    if rnd.random() < 0.01:
        e["car"] = -1                   # entry_problem
    return e


EVENTS = [74842, 15001, 15002, 15003, 4321]
for ev in EVENTS:
    t.data[str(ev)] = {k: new_entry() for k in rnd.sample(keys, 220)}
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
with open(names_path, "w") as f:
    json.dump({aids[0]: "AidName", keys[70]: "Direct70"}, f)

VIEWERS = rnd.sample(keys, 40) + [None, "unknown", "h:" + "0" * 64]
VIEWERS += list(t.shadowed)[:2] + [t.by_member[m] for m in list(banned_m)[:2]]
VIEWERS += [k for k, e in t.data["74842"].items() if e.get("held")][:3]


def payloads(ev):
    p77 = struct.pack("<7I", 0, 1, ev, 1, 1, 0, 0)
    p84 = struct.pack("<3I", 0, 1, ev)
    p84c = struct.pack("<3I", server.COMP_FIRST_WORD, 1, ev)
    return p77, p84, p84c


def answers(rows_fn, ev, v):
    """rows, me, the 10477 payload and both 10484 answers, with rows_fn
    standing in for Times.rows."""
    rows, me = rows_fn(ev, v)
    top, tme = server.top_rows(rows, me)
    p77, p84, p84c = payloads(ev)
    real = t.rows
    t.rows = lambda e, k, **kw: rows_fn(e, k)
    try:
        g = server.group_answer(p84, t, v), server.group_answer(p84c, t, v)
    finally:
        t.rows = real
    return rows, me, blob.leaderboard_rows(top, tme, len(rows)), g


def built(ev, v):
    return t.built_rows(ev, v)


def compare(label, viewers=None, events=None):
    n = 0
    for ev in events or EVENTS + [IGNORED, 99999]:
        for v in viewers or VIEWERS:
            got, want = answers(t.rows, ev, v), answers(built, ev, v)
            if got != want:
                check(False, f"{label}: event {ev} viewer {v and v[:10]}: cached answer differs")
                return
            n += 1
    return n


def own_live(label, ev, v):
    """The asking player's row is their live entry (or absent)."""
    rows, me = t.rows(ev, v)
    e = t.data.get(str(ev), {}).get(v)
    if e is None or t.entry_problem(e):
        check(me == -1 and all(r["key"] != v for r in rows), f"{label}: a removed own row is gone")
    else:
        check(me >= 0 and rows[me]["key"] == v and rows[me]["i88"] == e["time_ms"]
              and rows[me]["i8c"] == e["car"], f"{label}: own row is the live entry")
    check([r["i84"] for r in rows] == list(range(len(rows))), f"{label}: ranks 0..n-1")
    check(rows == sorted(rows, key=lambda r: r["i88"]), f"{label}: rows sorted by time")


def cached_ranks_ok(label):
    for ev, b in t._boards.items():
        check([r["i84"] for r in b["rows"]] == list(range(len(b["rows"]))), f"{label}: cached ranks of {ev} kept")


# 1. cold and warm
n = compare("cold")
b0 = t._boards["74842"]
compare("warm")
check(t._boards["74842"] is b0, "warm: the board is reused")
cached_ranks_ok("warm")
print(f"1. {n} answers equal, cold and warm")

# 2. changes that show at once
v = VIEWERS[0]
ev74 = t.data["74842"]
other = next(k for k in ev74 if k != v and not ev74[k].get("held"))
ev74[other] = dict(ev74[other], time_ms=30000)      # a new best, saved for its event only
b1 = t._boards["15001"]
t.save(["74842"])
check("74842" not in t._boards, "save(events): that board dropped")
check(t._boards.get("15001") is b1, "save(events): other boards kept")
compare("after save(events)")
pr = blob.RACE_RECORD.pack(7469, 15002, blob.MODE_TIME_TRIAL, 0, 0, 0, 31000, 0, 0, 77, 0, 45.0, 0, 0, 0, 0, 0)
b2 = t._boards["15003"]
got = t.add_history(struct.pack("<I", 1) + pr, keys[5], now=1_765_000_000)
check(got == 1, f"add_history stored the best ({got})")
check("15002" not in t._boards and t._boards.get("15003") is b2, "add_history drops only its event's board")
compare("after add_history")
t.save()
check(not t._boards, "save(): every board dropped")
compare("after save()")
banned_m |= set(rnd.sample(mids, 3))
write_list(lbfile, banned_m)
compare("lb-banned changed")
testers_m.symmetric_difference_update(rnd.sample(mids, 3))
write_list(tsfile, testers_m)
compare("testers changed")
blocked_m |= set(rnd.sample(mids, 3))
write_list(blfile, blocked_m)
compare("blocklist changed")
a, b = rnd.sample(mids, 2)
if not links.refusal(a, b):
    links.add(a, b)
compare("link added")
links.remove(rnd.choice(rnd.choice(links.groups)))
compare("link removed")
t.set_shadowed(keys[9], keys[9] not in t.shadowed)
compare("shadow changed")
t.add_member("h:" + "1" * 64, save=False)
compare("new member")
t.data["4321"] = dict(t.data["4321"])
compare("event dict replaced")
with open(names_path, "w") as f:
    json.dump({aids[0]: "Renamed", keys[70]: "Direct70", keys[3]: "New3"}, f)
st = os.stat(names_path)
os.utime(names_path, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
compare("--names edited")
t.set_username(keys[11], "Fresh.Name")
check(not t._boards, "a rename drops the boards")
compare("renamed")
print("2. changes shown at once: equal")

# 3. own row always live
for i, v in enumerate([x for x in VIEWERS[:10] if x and x != "unknown"]):
    ev = rnd.choice(EVENTS)
    t.save()                            # earlier unsaved changes may lag: start from a fresh board
    t.rows(ev, v)                       # board cached
    rows = t.data[str(ev)]
    if v in rows:
        if i % 4 == 0:
            rows[v] = dict(rows[v], time_ms=rnd.randrange(30000, 95000))
        elif i % 4 == 1:
            rows[v] = dict(rows[v], held=["t2"], prev=dict(time_ms=99000, car=1, pr=1.0))
        elif i % 4 == 2:
            rows[v] = dict(rows[v], car=-1)
        else:
            del rows[v]
    else:
        rows[v] = new_entry()           # newer than the board: built afresh
        rows[v].pop("held", None)
        rows[v]["car"] = 5
    own_live(f"own row {i}", ev, v)
    rest = [r for r in t.rows(ev, v)[0] if r["key"] != v]
    want = [r for r in t.built_rows(ev, v)[0] if r["key"] != v]
    strip = lambda rs: [{k: x for k, x in r.items() if k != "i84"} for r in rs]     # noqa: E731
    check(strip(rest) == strip(want) or not v, f"own row {i}: the other rows as built")
cached_ranks_ok("own rows")
print("3. own rows live")

# 4. allowed lag, then exact
t.save()
compare("before lag")
ev = "15003"
shown = {r["key"] for r in t.built_rows(int(ev), None)[0]}
k = next(k for k, e in t.data[ev].items() if not e.get("held") and k not in VIEWERS and k in shown)
t.data[ev][k]["held"] = ["t2"]          # in place, no save()
BoardClock.now += server.BOARD_CACHE_S - 0.01
stale = any(r["key"] == k for r in t.rows(int(ev), None)[0])
check(stale, "held change not seen before BOARD_CACHE_S (the cache is used)")
BoardClock.now += 0.02
compare("after BOARD_CACHE_S")
print(f"4. lagging changes exact after {server.BOARD_CACHE_S:.0f} s")

# 5. random run
for step in range(400):
    op = rnd.randrange(7)
    ev = str(rnd.choice(EVENTS))
    rows = t.data[ev]
    v = rnd.choice(VIEWERS[:30])
    exact = False                       # True: every event exact; a list: those events
    if op == 0:                         # a saved change of anyone's entry
        k = rnd.choice(list(rows))
        rows[k] = new_entry()
        t.save([ev])
        exact = [int(ev)]
    elif op == 1 and v:                 # the viewer's own entry, unsaved
        rows[v] = new_entry() if v in rows or rnd.random() < 0.3 else rows.get(v, new_entry())
    elif op == 2:                       # another entry, unsaved
        k = rnd.choice(list(rows))
        rows[k] = dict(rows[k], held=["t2"]) if rnd.random() < 0.5 else dict(rows[k], time_ms=rnd.randrange(40000, 90000))
    elif op == 3:
        banned_m.symmetric_difference_update(rnd.sample(mids, 1))
        write_list(lbfile, banned_m)
    elif op == 4:
        BoardClock.now += server.BOARD_CACHE_S + 0.01      # (a float sum of exactly the expiry can fall short)
        exact = True
    elif op == 5 and v and v in rows:
        del rows[v]
    else:
        t.save()
        exact = True
    if v and v != "unknown":
        own_live(f"random {step}", int(ev), v)
    if exact:
        if compare(f"random {step}", VIEWERS[::4], exact if isinstance(exact, list) else None) is None:
            break
cached_ranks_ok("random")
print("5. random run of 400 changes: own rows live, exact after saves and the expiry")

# 6. pruning, off, uncached views
BoardClock.now += server.BOARD_CACHE_S + 1
t.rows(15001, None)
check(list(t._boards) == ["15001"], f"old boards dropped ({sorted(t._boards)})")
t._boards.clear()
t.rows(15001, VIEWERS[0], friends_ok=True)
t.rows(15001, VIEWERS[0], show_all=True)
check(not t._boards, "friends' and admin views are not cached")
server.BOARD_CACHE_S = 0
check(t.rows(15002, VIEWERS[1]) == t.built_rows(15002, VIEWERS[1]) and not t._boards, "BOARD_CACHE_S 0: no cache")
server.BOARD_CACHE_S = 60.0
print("6. pruning, off switch and uncached views")

# timings (information only)
big = {f"h:{rnd.getrandbits(256):064x}": new_entry() for _ in range(12000)}
for k in big:
    t.add_member(k, save=False)
t.data["61264"] = big
viewer = next(iter(big))
t0 = time.perf_counter()
for _ in range(20):
    t.built_rows(61264, viewer)
old = (time.perf_counter() - t0) / 20
t.rows(61264, viewer)
t0 = time.perf_counter()
for _ in range(200):
    t.rows(61264, viewer)
new = (time.perf_counter() - t0) / 200
print(f"12,000-row board: build {old * 1000:.1f} ms, cached {new * 1000:.2f} ms")

print("FAILED: " + str(len(FAILS)) if FAILS else "all board cache checks passed")
sys.exit(1 if FAILS else 0)
