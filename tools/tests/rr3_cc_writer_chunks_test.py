#!/usr/bin/env python3
"""Checks the data writer of tools/rr3_cc_server.py v7.42 (issue #1413
F12): the times file and the ghost index are encoded in pieces, with the
server lock taken per piece (dumps_chunked, DirtyFile(chunked=True)),
not for the whole file.

1. dumps_chunked gives exactly json.dumps(d, separators=(",", ":")) for
   random dicts (str and int keys, unicode, nesting, empty) and every
   piece size.
2. Times.times_encode_chunked and Ghosts.index_encode_chunked give the
   same text and counts as the v6.42 encoders (times_encode,
   index_encode), and save_times / save_index write those bytes.
3. The lock is taken once per piece (one event of the times, JSON_CHUNK
   ghosts) and released in between; the longest hold is a piece, not the
   file.
4. Changes made between pieces (an entry replaced, a key removed, a key
   added, each with save()) leave a valid file; the file is marked again,
   and the next write has exactly the data as it is then.
5. A failed encode raises, leaves the file marked and writes nothing; the
   unchunked DirtyFile (the other files) works as before.

Also prints the longest lock hold for 127,000 times, whole and in pieces
(information only).

Usage: python3 tools/tests/rr3_cc_writer_chunks_test.py

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.
"""
import json
import os
import random
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_server as server  # noqa: E402

FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print("FAIL", what)


class CountingLock:
    """A lock that counts its takes, times its holds and can run a hook
    at the start of the Nth take (another thread's change between pieces)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.takes, self.longest, self.hooks = 0, 0.0, {}

    def __enter__(self):
        self.lock.acquire()
        self.takes += 1
        hook = self.hooks.pop(self.takes, None)
        if hook:
            hook()
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.longest = max(self.longest, time.perf_counter() - self.t0)
        self.lock.release()


rnd = random.Random(1413)


def rand_value(depth=0):
    r = rnd.random()
    if depth > 2 or r < 0.4:
        return rnd.choice([rnd.randrange(-10**6, 10**6), round(rnd.uniform(0, 100), 2), "x", "é✓", None, True,
                           [1, "a"], ""])
    return {rnd.choice([f"k{rnd.randrange(50)}", "ü", "a\"b", str(rnd.randrange(9))]): rand_value(depth + 1)
            for _ in range(rnd.randrange(0, 5))}


# 1. dumps_chunked == json.dumps
n = 0
for trial in range(300):
    d = {}
    for _ in range(rnd.randrange(0, 40)):
        k = rnd.choice([f"m{rnd.randrange(1000)}_{rnd.randrange(99)}", rnd.randrange(1000), "ä\n", ""])
        d[k] = rand_value()
    want = json.dumps(d, separators=(",", ":"))
    for per in (1, 2, 3, 7, 2000):
        got = server.dumps_chunked(None if per % 2 else CountingLock(), d, per)
        check(got == want, f"dumps_chunked trial {trial} per {per}")
        n += 1
print(f"1. dumps_chunked: {n} encodings equal json.dumps")

# 2. the same text as the v6.42 encoders, and the files
d = tempfile.mkdtemp()
server.WRITE_AT_ONCE[0] = False
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False)
for ev in range(60):
    times.data[str(70000 + ev)] = {f"h:{rnd.getrandbits(128):032x}": dict(
        name="", time_ms=rnd.randrange(30000, 90000), car=rnd.randrange(1, 400), pr=round(rnd.uniform(20, 80), 2),
        date="2026-12-12", t=rnd.randrange(1_700_000_000, 1_800_000_000)) for _ in range(rnd.randrange(0, 300))}
lk = CountingLock()
txt, counts = times.times_encode_chunked(lk)
check((txt, counts) == times.times_encode(), "times: chunked text and counts equal times_encode")
check(lk.takes == 2 + len(times.data), f"times: one take per event, plus two ({lk.takes})")
times.save()
r = times.save_times(lk, force=True)
check(r is not None and open(times.times_file.path).read() == times.times_encode()[0], "times: file bytes")
check(not times.times_file.dirty, "times: unmarked after the write")

ghosts = server.Ghosts(os.path.join(d, "ghosts"), None)
for i in range(5000):
    ghosts.ghosts[f"{1000 + i % 700}_{70000 + i % 60}"] = dict(car=rnd.randrange(1, 400), lap_ms=rnd.randrange(30000, 90000),
                                                             key=f"{rnd.getrandbits(64):016x}")
ghosts.slots.update({f"{rnd.getrandbits(64):016x}": dict(name=f"1_{i}", t=i) for i in range(30)})
lk = CountingLock()
txt, counts = ghosts.index_encode_chunked(lk)
check((txt, counts) == ghosts.index_encode(), "ghost index: chunked text and counts equal index_encode")
pieces = -(-len(ghosts.ghosts) // server.JSON_CHUNK)
check(lk.takes == 2 + pieces, f"ghost index: one take per {server.JSON_CHUNK} ghosts, plus two ({lk.takes})")
ghosts.index.mark()
ghosts.save_index(lk, force=True)
check(open(ghosts.index_path).read() == ghosts.index_encode()[0], "ghost index: file bytes")
print("2. same text, counts and files as the v6.42 encoders")

# 3. a piece per take: the hold is a piece
check(lk.longest < 0.5, f"ghost index: longest hold {lk.longest * 1000:.1f} ms")

# 4. changes between pieces
evs = list(times.data)
lk = CountingLock()
victim = next(k for k in times.data[evs[10]])


def change():
    times.data[evs[10]][victim] = dict(times.data[evs[10]][victim], time_ms=1234)   # an entry replaced
    del times.data[evs[20]]                                                        # an event removed
    times.data["99999"] = {"h:new": dict(name="", time_ms=5, car=1, pr=1.0)}       # an event added
    times.save()


lk.hooks[5] = change                    # while the writer is between pieces
times.save()
times.save_times(lk, force=True)
written = json.load(open(times.times_file.path))
check(evs[20] not in written and "99999" not in written, "a removed event is left out, an added one waits")
check(written[evs[10]][victim]["time_ms"] == 1234, "an entry changed before its piece is written as changed")
check(times.times_file.dirty, "a change during the write marks the file again")
times.save_times(lk, force=True)
check(open(times.times_file.path).read() == times.times_encode()[0], "the next write has the data as it is now")
check(not times.times_file.dirty, "and unmarks it")

lk = CountingLock()
gk = list(ghosts.ghosts)


def gchange():
    ghosts.ghosts.pop(gk[2050])
    ghosts.ghosts["1_99999"] = dict(car=1, lap_ms=1, key="0" * 16)
    ghosts.index.mark()


lk.hooks[4] = gchange                  # before the second piece (ghosts 2000..)
ghosts.index.mark()
ghosts.save_index(lk, force=True)
gw = json.load(open(ghosts.index_path))["ghosts"]
check(gk[2050] not in gw and "1_99999" not in gw and len(gw) == len(gk) - 1, "ghosts: removed left out, added waits")
check(ghosts.index.dirty, "ghosts: marked again")
ghosts.save_index(lk, force=True)
check(open(ghosts.index_path).read() == ghosts.index_encode()[0], "ghosts: the next write is exact")
print("4. changes between pieces: valid files, marked again, the next write exact")

# 5. failures, and the unchunked file
before = open(times.times_file.path).read()


def boom(lock):
    raise RuntimeError("dictionary changed size during iteration")


times.times_file.encode = boom
times.save()
try:
    times.save_times(CountingLock(), force=True)
    check(False, "a failed chunked encode raises")
except RuntimeError:
    pass
check(times.times_file.dirty and open(times.times_file.path).read() == before, "a failed encode: marked, file kept")
times.times_file.encode = times.times_encode_chunked
plain = server.DirtyFile(os.path.join(d, "plain.json"), 30, lambda: ('{"a":1}', (1,)))
plain.mark()
check(plain.save(CountingLock(), force=True)[0] == 1 and open(plain.path).read() == '{"a":1}', "unchunked file as before")
print("5. failures and the unchunked file")

# timings (information only)
big = server.Times(os.path.join(d, "big.json"), None, "PRR", False)
for ev in range(300):
    big.data[str(ev)] = {f"h:{rnd.getrandbits(128):032x}": dict(name="", time_ms=50000, car=5, pr=40.0,
                                                                date="2026-12-12", t=1765000000)
                         for _ in range(127000 // 300)}
lk = CountingLock()
with lk:
    big.times_encode()
whole = lk.longest
lk = CountingLock()
big.times_encode_chunked(lk)
print(f"127,000 times: longest lock hold whole {whole * 1000:.0f} ms, in pieces {lk.longest * 1000:.1f} ms")

print("FAILED: " + str(len(FAILS)) if FAILS else "all writer chunk checks passed")
sys.exit(1 if FAILS else 0)
