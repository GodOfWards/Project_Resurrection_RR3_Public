#!/usr/bin/env python3
"""Checks tools/rr3_omp_slipstream.py on the develified library (#1254):
- develified reads as develified, `contents()` gives '';
- the v1 cave words match tools/asm/rr3_omp_slipstream.s when llvm-mc is
  installed (skipped otherwise);
- `patch` changes only 0x1005e90 and the cave 0xfee430..0xfee444;
  `contents()` gives omp-slipstream@v1, `check` reads it;
- emulator (unicorn), P2PMultiplayerMode's "is slipstream on?" 0x1005e84
  called with a return address, for every mix of enable_slipstreaming
  (omp+0x3df: 0 or 1) and StartMatch field 6 (omp+0x41c: 0, 1, 2, 3,
  0xff): develified answers enable_slipstreaming; v1 answers
  enable_slipstreaming OR bit 1 of field 6; both return to the caller;
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte.
It does not show slipstream in a race; only a test in game does (#259).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_omp_slipstream_test.py (needs unicorn)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import itertools
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn import arm64_const as A

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_omp_slipstream as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_omp_slipstream.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_omp_slipstream.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

FN, GOT_OMP = 0x1005E84, 0x1F6DAC0
VAR, OMP, RET = 0x10000000, 0x10100000, 0x10200000


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def answer(lib, slip, field6):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in (0x1005000, 0xFEE000, 0x1F6D000):
        mu.mem_map(base, 0x1000)
        mu.mem_write(base, bytes(lib[base:base + 0x1000]))
    for base in (VAR, OMP, RET):
        mu.mem_map(base, 0x1000)
    mu.mem_write(GOT_OMP, struct.pack("<Q", VAR))
    mu.mem_write(VAR, struct.pack("<Q", OMP))
    mu.mem_write(OMP + 0x3DF, bytes([slip]))
    mu.mem_write(OMP + 0x41C, struct.pack("<I", field6))
    mu.reg_write(A.UC_ARM64_REG_X0, 0xDEAD)             # this (not read)
    mu.reg_write(A.UC_ARM64_REG_X30, RET)
    mu.emu_start(FN, RET, count=20)
    assert mu.reg_read(A.UC_ARM64_REG_PC) == RET
    return mu.reg_read(A.UC_ARM64_REG_W0)


def main():
    dev = T.load(DEVELIFIED)
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    if shutil.which("llvm-mc"):
        with tempfile.TemporaryDirectory() as d:
            o = os.path.join(d, "s.o")
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            dump = subprocess.run(["llvm-objdump", "-d", o], capture_output=True, text=True, check=True).stdout
            words = [int(m.group(1), 16) for m in re.finditer(r"^\s*[0-9a-f]+:\s+([0-9a-f]{8})\s", dump, re.M)]
            assert tuple(words) == T.CAVE_V1, [hex(w) for w in words]
        print("ok: cave words match tools/asm/rr3_omp_slipstream.s")
    else:
        print("skipped: llvm-mc not installed")

    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "v1.so")
        run("patch", DEVELIFIED, out)
        v1 = T.load(out)
        diff = [i for i in range(len(dev)) if dev[i] != v1[i]] if len(dev) == len(v1) else None
        assert diff is not None, "length changed"
        changed = {i & ~3 for i in diff}
        assert changed <= {T.SITE} | {T.CAVE + 4 * k for k in range(5)}, sorted(map(hex, changed))
        assert T.SITE in changed and T.contents(v1) == "omp-slipstream@v1"
        assert "patched v1" in run("check", out).stdout
        print("ok: v1 changes only 0x1005e90 and the cave 0xfee430..0xfee444")

        for slip, f6 in itertools.product((0, 1), (0, 1, 2, 3, 0xFF)):
            assert answer(dev, slip, f6) == slip, (slip, f6)
            assert answer(v1, slip, f6) == (slip | (f6 >> 1) & 1), (slip, f6)
        print("ok: develified answers enable_slipstreaming; v1 also bit 1 of field 6")

        gz = os.path.join(d, "v1.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == bytes(v1)
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.SITE, 0)
        badp = os.path.join(d, "bad.so")
        open(badp, "wb").write(bad)
        assert "unexpected bytes" in run("check", badp, ok=False).stderr
        back = os.path.join(d, "back.so")
        run("patch", out, back, "--restore")
        assert open(back, "rb").read() == bytes(dev)
        print("ok: gzip out, unexpected bytes refused, --restore gives develified back")
    print("all ok")


if __name__ == "__main__":
    main()
