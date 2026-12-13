#!/usr/bin/env python3
"""Checks rr3_cc_blob.checksum (CC v7.36, issue #1653: struct reads, one
mask) against the byte loop it replaced (kept below as old_checksum):
- every length 0..64 and 3,000 random lengths up to 5,000 bytes, of random
  bytes, of bytes from the edge values (0, 1, 3, 127, 128, 255) and zeros;
- bytes and bytearray alike, and a memoryview slice as unwrap() passes;
- one word with a, b in edge values and every c, d in -128..127 (the
  truncating a*b*c/d the float quotient must get right);
- wrap()/unwrap() still round-trip (mode 0, 1, and 2 around 1).
Also prints the speed of both on 400 KB (a large cloud save); the new one
must be faster."""
import os
import random
import struct
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob   # noqa: E402


def old_checksum(b):
    """The checksum before v7.36 (0x1cb9734, byte by byte)."""
    n, t = len(b), 0
    for i in range(0, n, 4):
        v = blob.s8(b[i])
        if i + 1 < n:
            v *= blob.s8(b[i + 1])
        if i + 2 < n:
            v *= blob.s8(b[i + 2])
        if i + 3 < n and b[i + 3]:
            d = blob.s8(b[i + 3])
            q = abs(v) // abs(d)
            v = q if (v < 0) == (d < 0) else -q
        t = (t + v) & 0xFFFFFFFF
    return t


rnd = random.Random(1653)
EDGES = [0, 1, 3, 127, 128, 255]
lengths = list(range(65)) + [rnd.randrange(1, 5000) for _ in range(3000)]
n_checked = 0
for n in lengths:
    for b in (bytes(rnd.randrange(256) for _ in range(n)) if n < 64 else os.urandom(n),
              bytes(rnd.choice(EDGES) for _ in range(n)),
              bytes(n)):
        want = old_checksum(b)
        assert blob.checksum(b) == want, (n, b[:16])
        assert blob.checksum(bytearray(b)) == want, n
        n_checked += 1
body = os.urandom(1001)
assert blob.checksum(body[8:]) == old_checksum(body[8:]) == blob.checksum(memoryview(body)[8:])

for a in (-128, -127, -2, -1, 0, 1, 2, 127):
    for x in (-128, -1, 1, 127):
        for c in range(-128, 128):
            for d in range(-128, 128):
                w = struct.pack("<4b", a, x, c, d)
                assert blob.checksum(w) == old_checksum(w), (a, x, c, d)

plain = os.urandom(3000) + bytes(500)
for body, modes in ((blob.wrap(plain, 0), [0]), (blob.wrap(plain, 1), [1]),
                    (blob.wrap(blob.wrap(plain, 1), 2, seed=0x77), [2, 1])):   # the game: 2 around 1
    assert blob.unwrap(body) == (plain, modes), modes

big = os.urandom(400_000)
t0 = time.perf_counter()
assert blob.checksum(big) == old_checksum(big)
t_old = time.perf_counter()
old_checksum(big)
t_old = time.perf_counter() - t_old
t_new = time.perf_counter()
blob.checksum(big)
t_new = time.perf_counter() - t_new
print(f"400 KB: old {t_old * 1000:.1f} ms, new {t_new * 1000:.1f} ms ({t_old / t_new:.1f}x)")
assert t_new < t_old, (t_new, t_old)
print(f"rr3_cc_blob_checksum_test: all checks passed ({n_checked} bodies)")
