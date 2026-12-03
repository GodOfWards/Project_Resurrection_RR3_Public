#!/usr/bin/env python3
"""Checks tools/rr3_mtx.py (v2) on the develified library (no emulator needed):
- develified reads as develified in every part, `contents()` gives '';
- `patch` (v2 default) gives 'store@v2' and changes only the bytes of the
  five parts; part `online` writes `mov w0, #1` at its four sites;
- `--version 1` gives 'store' (the v1 build part) and leaves the `online`
  sites develified; a v1 library patched again gives 'store@v2';
- `--parts online` alone gives 'store=online';
- the replaced develified `bl`s go to EA's connection check 0xcd80c0 (three
  Buy sites) and to the store's fallback check 0xee6540, and the caller
  keeps the result in w21/w22 (so `mov w0, #1` reads as "online");
- 0xcd80c0's online path is `mov w0, #1` then the shared return (it calls no
  callback), which is what the patch reproduces.
It does not show the store buying a pack with no network; only a test in
game does (docs/details/store-purchases-details.md).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_mtx_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_mtx as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_mtx.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def word(d, a):
    return struct.unpack_from("<I", d, a)[0]


def bl_target(d, a):
    w = word(d, a)
    assert w >> 26 == 0x25, f"{a:#x}: not a bl ({w:#010x})"
    off = w & 0x3FFFFFF
    if off & 0x2000000:
        off -= 1 << 26
    return a + off * 4


def changed(a, b):
    """Changed bytes, widened to whole 4-byte words."""
    return {w + k for w in {i & ~3 for i in range(len(a)) if a[i] != b[i]} for k in range(4)}


def allowed_bytes():
    r = set()
    for a in T.OPEN_SITES:
        r |= set(range(a, a + len(T.OPEN_CODE)))
    r |= set(range(T.BUY_SITE, T.BUY_SITE + len(T.BUY_CODE)))
    for a in list(T.VALID_SITES) + list(T.ONLINE_SITES):
        r |= set(range(a, a + 4))
    for o in T.LIST_SITES:
        r |= set(range(o, o + 8))
    return r


def main():
    dev = gzip.decompress(open(DEVELIFIED, "rb").read())
    assert all(v is False for v in T.state(dev).values()), T.state(dev)
    assert T.contents(dev) == ""

    # The develified sites and what they call.
    for a in (0xEE4E9C, 0xA09098, 0xAF0618):
        assert bl_target(dev, a) == 0xCD80C0, hex(a)
    assert bl_target(dev, 0xEE63B4) == 0xEE6540
    assert word(dev, 0xEE4EA8) == 0x2A0003F6   # mov w22, w0
    assert word(dev, 0xA090A4) == 0x2A0003F5   # mov w21, w0
    assert word(dev, 0xAF0624) == 0x2A0003F5   # mov w21, w0
    assert word(dev, 0xEE63AC) == 0x52800020   # mov w0, #1 (result when products exist)
    # 0xcd80c0 online path: mov w0, #1; b <return>; no callback call.
    assert word(dev, 0xCD81B4) == 0x52800020
    assert word(dev, 0xCD81B8) >> 26 == 0x05 and (0xCD81B8 + (word(dev, 0xCD81B8) & 0x3FFFFFF) * 4) == 0xCD8254

    with tempfile.TemporaryDirectory() as t:
        v2, v1, v1v2, on = (os.path.join(t, n) for n in ("v2.so", "v1.so", "v1v2.so", "on.so"))
        run("patch", DEVELIFIED, v2)
        run("patch", DEVELIFIED, v1, "--version", "1")
        run("patch", v1, v1v2)
        run("patch", DEVELIFIED, on, "--parts", "online")
        d2, d1, d12, don = (open(p, "rb").read() for p in (v2, v1, v1v2, on))

        assert T.contents(d2) == "store@v2", T.contents(d2)
        assert changed(dev, d2) <= allowed_bytes()
        for a in T.ONLINE_SITES:
            assert word(d2, a) == T.ONLINE_CODE, hex(a)

        assert T.contents(d1) == "store", T.contents(d1)
        assert T.state(d1)["online"] is False
        assert changed(d1, d2) == {i for a in T.ONLINE_SITES for i in range(a, a + 4)}

        assert d12 == d2
        assert T.contents(don) == "store=online", T.contents(don)
        assert changed(dev, don) == {i for a in T.ONLINE_SITES for i in range(a, a + 4)}

        # Half of `online` is unrecognised and refused.
        half = bytearray(dev)
        struct.pack_into("<I", half, 0xEE4E9C, T.ONLINE_CODE)
        hp = os.path.join(t, "half.so")
        open(hp, "wb").write(half)
        assert T.state(half)["online"] is None and T.contents(half) is None
        run("patch", hp, os.path.join(t, "x.so"), ok=False)
        assert "UNRECOGNISED" in run("check", hp).stdout
    print("rr3_mtx v2: OK")


if __name__ == "__main__":
    main()
