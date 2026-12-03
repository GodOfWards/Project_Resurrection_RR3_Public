#!/usr/bin/env python3
"""Checks tools/rr3_race_laps.py on the develified library
(unicorn: `python3 -m pip install unicorn`):
- develified reads as develified, `contents()` gives '' and then
  'race-laps';
- `patch` changes only the four words in SITES; `--restore` gives back the
  develified library byte for byte; one patched word of four is refused;
- the lib's own SetRaceLapCount (0x10b2d18..0x10b2d6c) runs in an
  emulator with the log call (0x109f730) stubbed: develified stores
  min(max(n, 1), 20) at game+0x10c80 and logs above 20 (arguments: the asked count and 20);
  patched stores min(max(n, 1), 99) and logs above 99 (argument 99);
- the selector setup 0xd98970..0xd9897c runs with SetRange (0x107e538)
  stubbed: develified asks for 1..10, patched for 1..99.
It does not show a 99-lap race works in game; only a test in game does
(docs/details/race-laps-details.md).

Usage: python3 tools/tests/rr3_race_laps_test.py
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
import rr3_race_laps as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_race_laps.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

SET_LAPS, LOG = 0x10B2D18, 0x109F730
SLIDER_START, SET_RANGE = 0xD98970, 0x107E538
STACK, GAME, SCREEN = 0x10000000, 0x20000000, 0x30000000
LAP_FIELD = 0x10C80
RET = 0x4  # any lib address that isn't run: emu_start stops there


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def machine(lib):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(STACK, 0x10000)
    mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x8000)
    return mu


def stub(mu, addr, seen):
    """Return at once from `addr`, recording (w0..w4) of each call."""
    def hook(uc, a, size, _):
        if a == addr:
            seen.append(tuple(uc.reg_read(getattr(R, f"UC_ARM64_REG_W{i}")) for i in range(5)))
            uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
    mu.hook_add(UC_HOOK_CODE, hook)


def set_laps(lib, n):
    """SetRaceLapCount(game, n): (stored lap count, log calls)."""
    mu = machine(lib)
    mu.mem_map(GAME, 0x20000)
    mu.mem_write(GAME + LAP_FIELD, struct.pack("<i", -7))
    logs = []
    stub(mu, LOG, logs)
    mu.reg_write(R.UC_ARM64_REG_X0, GAME)
    mu.reg_write(R.UC_ARM64_REG_X1, n & 0xFFFFFFFF)
    mu.reg_write(R.UC_ARM64_REG_LR, RET)
    mu.emu_start(SET_LAPS, RET)
    return struct.unpack("<i", mu.mem_read(GAME + LAP_FIELD, 4))[0], logs


def slider_range(lib):
    """Arguments (w1, w2) of the selector's SetRange call."""
    mu = machine(lib)
    mu.mem_map(SCREEN, 0x1000)
    calls = []
    stub(mu, SET_RANGE, calls)
    mu.reg_write(R.UC_ARM64_REG_X19, SCREEN)
    mu.reg_write(R.UC_ARM64_REG_X0, 0x5111DE40)
    mu.emu_start(SLIDER_START, SLIDER_START + 0x10)
    assert len(calls) == 1, calls
    assert struct.unpack("<Q", mu.mem_read(SCREEN + 0x348, 8))[0] == 0x5111DE40
    return calls[0][1], calls[0][2]


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, back, bad = (os.path.join(d, n) for n in ("develified.so", "rl.so", "back.so", "bad.so"))
open(src, "wb").write(develified)

assert T.contents(bytearray(develified)) == ""
run("check", src)
run("patch", src, out)
p = open(out, "rb").read()
assert len(p) == len(develified)
changed = {i & ~3 for i in range(len(p)) if develified[i] != p[i]}
assert changed == {s for s, _, _ in T.SITES}, sorted(map(hex, changed))
assert T.contents(bytearray(p)) == "race-laps"

run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified

half = bytearray(develified)
struct.pack_into("<I", half, T.SITES[1][0], T.SITES[1][2])
open(bad, "wb").write(half)
run("check", bad, ok=False)
assert T.contents(half) is None

for n in (-5, 0, 1, 2, 10, 19, 20, 21, 50, 98, 99, 100, 101, 4094, 100000):
    for lib, top in ((develified, 20), (p, 99)):
        laps, logs = set_laps(lib, n)
        want = min(max(n, 1), top)
        assert laps == want, (top, n, laps)
        if max(n, 1) > top:
            assert len(logs) == 1 and logs[0][0] == 2 and logs[0][3] == max(n, 1) and logs[0][4] == top, (top, n, logs)
        else:
            assert logs == [], (top, n, logs)

assert slider_range(develified) == (1, 10)
assert slider_range(p) == (1, 99)

print("rr3_race_laps_test: ok")
