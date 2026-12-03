#!/usr/bin/env python3
"""Checks tools/rr3_lb_tab.py on the develified library (issue #609):
- develified reads as develified, `contents()` gives '';
- the bytes the patch was designed on are there: the constructor's
  `mov w8, #1` / `str w8, [x19, #0x3e0]` (0xda9898, 0xda98a4), the
  `bl 0xda2780` at 0xda9718, and the set-up's Friends test `cmp w20, #1`
  (0xda284c);
- `patch` writes only the 4 bytes at 0xda9700 (`mov w6, wzr`), and
  `contents()` gives lb-global; `check` reads it as patched;
- emulator (unicorn), from 0xda9700 to the `bl 0xda2780`: develified passes
  w6 = the tab stored at +0x3e0 (1, Friends), patched passes w6 = 0
  (Global) whatever is stored; x1..x5 (the call's other arguments) are the
  same in both;
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte.
It does not open a leaderboard; only a test in game does (#259).

Usage: python3 tools/tests/rr3_lb_tab_test.py (needs unicorn)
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
import rr3_lb_tab as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_lb_tab.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
CALL, SETUP = 0xDA9718, 0xDA2780
OBJ = 0x100000


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def u32(d, at):
    return struct.unpack_from("<I", d, at)[0]


def emulate(lib, stored):
    """Run from 0xda9700 with x19 -> an object whose +0x3e0 holds `stored`;
    returns w6 and x1..x5 at the `bl 0xda2780`."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    base = T.SITE & ~0xFFF
    mu.mem_map(base, 0x2000)
    mu.mem_write(base, bytes(lib[base:base + 0x2000]))
    mu.mem_map(OBJ, 0x1000)
    mu.mem_write(OBJ + 0x3E0, struct.pack("<I", stored))
    mu.reg_write(A.UC_ARM64_REG_X19, OBJ)
    mu.reg_write(A.UC_ARM64_REG_X6, 0x7777777777)
    hit = []

    def hook(uc, addr, size, _):
        if u32(lib, addr) >> 26 == 0x25:   # bl
            hit.append(addr)
            uc.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(T.SITE, T.SITE + 0x40, count=10)
    assert hit == [CALL], hit
    regs = [mu.reg_read(getattr(A, f"UC_ARM64_REG_X{i}")) for i in range(1, 6)]
    return mu.reg_read(A.UC_ARM64_REG_X6) & 0xFFFFFFFF, regs


def main():
    dev = bytearray(gzip.decompress(open(DEVELIFIED, "rb").read()))
    assert T.contents(dev) == "", T.contents(dev)
    assert u32(dev, T.SITE) == T.DEVELIFIED
    assert u32(dev, 0xDA9898) == 0x52800028          # mov w8, #1
    assert u32(dev, 0xDA98A4) == 0xB903E268          # str w8, [x19, #0x3e0]
    assert u32(dev, CALL) == 0x94000000 | (((SETUP - CALL) >> 2) & 0x3FFFFFF)
    assert u32(dev, 0xDA284C) == 0x7100069F          # cmp w20, #1
    assert "develified" in run("check", DEVELIFIED).stdout

    w6, regs = emulate(dev, 1)
    assert w6 == 1
    assert regs == [OBJ + o for o in (0x310, 0x490, 0x493, 0x497, 0x49A)], [hex(r) for r in regs]

    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, p)
        lib = bytearray(open(p, "rb").read())
        assert len(lib) == len(dev)
        assert lib[:T.SITE] == dev[:T.SITE] and lib[T.SITE + 4:] == dev[T.SITE + 4:]
        assert u32(lib, T.SITE) == 0x2A1F03E6            # mov w6, wzr
        assert T.contents(lib) == "lb-global"
        assert "patched" in run("check", p).stdout
        for stored in (0, 1, 2):
            pw6, pregs = emulate(lib, stored)
            assert pw6 == 0 and pregs == regs

        # Patching a patched lib again is the same; a gzipped OUT reads back.
        gz = os.path.join(t, "p.so.gz")
        run("patch", p, gz)
        assert gzip.decompress(open(gz, "rb").read()) == bytes(lib)

        # Unexpected bytes are refused.
        bad = bytearray(dev)
        bad[T.SITE] ^= 1
        bp = os.path.join(t, "b.so")
        open(bp, "wb").write(bad)
        assert T.contents(bad) is None
        run("check", bp, ok=False)
        run("patch", bp, os.path.join(t, "x.so"), ok=False)

        r = os.path.join(t, "r.so")
        run("patch", p, r, "--restore")
        assert open(r, "rb").read() == bytes(dev)
    print("ok: rr3_lb_tab.py")


if __name__ == "__main__":
    main()
