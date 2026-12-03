#!/usr/bin/env python3
"""Checks tools/rr3_comp_ghost.py on the develified library (issue #392):
- develified reads as develified, `contents()` gives '';
- the bytes around the site are the ones the patch was designed on (the
  argument set-up, `bl 0xf4e898`, `b 0x10459cc`, `bl 0xf4e708`);
- `patch` writes only the 4 bytes at 0x10459bc (`b 0x10459c8`), and
  `contents()` gives comp-ghost; `check` reads it as patched;
- emulator (unicorn), from 0x10459bc to the first call:
  - develified: w23 bit 0 set (competition) reaches `bl 0xf4e898` at
    0x10459c0, clear (normal Time Trial) reaches `bl 0xf4e708` at 0x10459c8;
  - patched: both reach `bl 0xf4e708` at 0x10459c8, with x0..x6 and
    s0..s3 unchanged (the call's arguments);
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte.
It does not upload a ghost; only a test in game does (#259).

Usage: python3 tools/tests/rr3_comp_ghost_test.py (needs unicorn)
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

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn import arm64_const as A

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_comp_ghost as G  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_comp_ghost.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
HELD, QUEUE = 0x10459C0, 0x10459C8


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def bl(at, to):
    return 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF)


def emulate(lib, w23):
    """Run from 0x10459bc; returns the pc of the first `bl` reached and the
    argument registers there."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    base = G.SITE & ~0xFFF
    mu.mem_map(base, 0x2000)
    mu.mem_write(base, bytes(lib[base:base + 0x2000]))
    args = {getattr(A, f"UC_ARM64_REG_X{i}"): 0x1111 * (i + 1) for i in range(7)}
    floats = {getattr(A, f"UC_ARM64_REG_S{i}"): 0x3F800000 + i for i in range(4)}
    for r, v in {**args, **floats}.items():
        mu.reg_write(r, v)
    mu.reg_write(A.UC_ARM64_REG_X23, w23)
    hit = []

    def hook(uc, addr, size, _):
        if struct.unpack_from("<I", lib, addr)[0] >> 26 == 0x25:   # bl
            hit.append(addr)
            uc.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(G.SITE, G.SITE + 0x40, count=8)
    assert len(hit) == 1, hit
    for r, v in {**args, **floats}.items():
        assert mu.reg_read(r) == v
    return hit[0]


def main():
    dev = bytearray(gzip.decompress(open(DEVELIFIED, "rb").read()))
    assert G.contents(dev) == "", G.contents(dev)
    assert struct.unpack_from("<4I", dev, G.SITE) == (G.DEVELIFIED, bl(HELD, 0xF4E898), 0x14000002,
                                                      bl(QUEUE, 0xF4E708))
    assert "develified" in run("check", DEVELIFIED).stdout

    assert emulate(dev, 1) == HELD
    assert emulate(dev, 0) == QUEUE
    assert emulate(dev, 0xFFFFFFFE) == QUEUE   # only bit 0 counts

    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, p)
        lib = bytearray(open(p, "rb").read())
        assert len(lib) == len(dev)
        assert lib[:G.SITE] == dev[:G.SITE] and lib[G.SITE + 4:] == dev[G.SITE + 4:]
        assert struct.unpack_from("<I", lib, G.SITE)[0] == 0x14000003     # b 0x10459c8
        assert G.contents(lib) == "comp-ghost"
        assert "patched" in run("check", p).stdout
        for w23 in (0, 1, 0xFFFFFFFF):
            assert emulate(lib, w23) == QUEUE

        # Patching a patched lib again is the same; a gzipped OUT reads back.
        gz = os.path.join(t, "p.so.gz")
        run("patch", p, gz)
        assert gzip.decompress(open(gz, "rb").read()) == bytes(lib)

        # Unexpected bytes are refused.
        bad = bytearray(dev)
        bad[G.SITE] ^= 1
        bp = os.path.join(t, "b.so")
        open(bp, "wb").write(bad)
        assert G.contents(bad) is None
        run("check", bp, ok=False)
        run("patch", bp, os.path.join(t, "x.so"), ok=False)

        r = os.path.join(t, "r.so")
        run("patch", p, r, "--restore")
        assert open(r, "rb").read() == bytes(dev)
    print("ok: rr3_comp_ghost.py")


if __name__ == "__main__":
    main()
