#!/usr/bin/env python3
"""Checks tools/rr3_skip_tutorial.py (v1) on the develified library
(unicorn: `python3 -m pip install unicorn`):
- develified reads as develified, `contents()` gives '' and then
  'skip-tutorial'; `patch` changes only the two words; `--restore` gives
  back the develified library byte for byte; one site alone is refused;
- the develified `bl` at 0xa6a124 decodes to 0xa675a8 (the money grant);
- the splash step 0x13cead0 runs in an emulator with the lib's own code for
  0x13cead0, the skip 0xa69ff4, CompleteTutorial 0xc7ae50 and the state
  setter 0x152beec; every other call is a stub that is logged and returns a
  fixed value (GetCharacter, the garage, car lookups, the boot checks):
  * new player (state 0), develified: the onboarding 0x13b5ec4 is called,
    the skip is not, the result is 1 and the state stays 0;
  * new player, patched, empty garage: the skip runs, the state becomes 20
    through the setter, car 114 (Nissan Silvia S15) is looked up and added
    (0x153ed64), 0xa675a8 is never called, the onboarding is not started,
    the result is 0 (the splash goes on);
  * new player, patched, one car in the garage: same, but no car is added;
  * existing player (state 20 or 4), patched: nothing is called after the
    state check, the state is unchanged, the result is 0;
  * the develified skip routine, run alone, does call 0xa675a8 (so the
    patched run proves the nop, not a missed path).
It does not show the game start without the onboarding; only a test in
game does (docs/details/skip-tutorial-details.md).

Usage: python3 tools/tests/rr3_skip_tutorial_test.py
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
import rr3_skip_tutorial as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_skip_tutorial.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

TEXT = (0x988000, 0x988000 + 0x148FAF0)
MAP_END = 0x2000000                       # past .bss (ends 0x1fc7a99)
SPLASH_STEP, SKIP, COMPLETE, SETTER = 0x13CEAD0, 0xA69FF4, 0xC7AE50, 0x152BEEC
REAL = [(SPLASH_STEP, 0x13CEBA8), (SKIP, 0xA6A148), (COMPLETE, 0xC7AECC), (SETTER, 0x152BF54)]
ONBOARDING, MONEY, ADD_CAR, FIND_CAR, CAR_DESC_OF = 0x13B5EC4, 0xA675A8, 0x153ED64, 0x153ECD0, 0xC5C558

GOT_GLOBAL, GOT_SKIP_BYTE, SKIP_BYTE = 0x1F6DC88, 0x1F799E0, 0x1F9D6D5
STACK, DATA, RET = 0x10000000, 0x20000000, 0x30000000
GPTR, G, SPLASH, SCRATCH, GARAGE, CARDESC = (DATA + o for o in (0x0, 0x1000, 0x8000, 0x9000, 0xA000, 0xB000))
CHAR = G + 0x478


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def in_real(a):
    return any(s <= a < e for s, e in REAL)


def emulate(lib, start, tut_state, garage_count=0):
    """Run `start` until it returns. Returns (w0, calls, state after) where
    calls = [(target, x0, x1, x2)] for every stubbed call."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, MAP_END)
    mu.mem_write(0, bytes(lib))
    for m in (STACK, DATA, RET):
        mu.mem_map(m, 0x20000)
    # .got: every slot -> zeroed scratch, except the global pointer and the skip byte.
    mu.mem_write(0x1F6D598, struct.pack("<Q", SCRATCH) * (0x112E8 // 8))
    mu.mem_write(GOT_GLOBAL, struct.pack("<Q", GPTR))
    mu.mem_write(GPTR, struct.pack("<Q", G))
    mu.mem_write(GOT_SKIP_BYTE, struct.pack("<Q", SKIP_BYTE))
    mu.mem_write(SKIP_BYTE, b"\0")                         # .bss at load
    mu.mem_write(G + 0x78, struct.pack("<Q", SCRATCH))     # [[G+0x78]+0x18] == 0
    mu.mem_write(CHAR + 4, struct.pack("<i", tut_state))
    mu.mem_write(SPLASH + 0x10, struct.pack("<Q", G))

    def stub(t, x):
        return {
            0x10AB9A8: CHAR,                       # GetCharacter
            0x152D9D4: GARAGE,                     # character's garage
            0x153FE98: garage_count,               # garage car count
            FIND_CAR: CARDESC if x[2] == 7 else 0,  # car 114 owned (flags 2)? no; its record (7): yes
            0x13833CC: 1,                          # Rookie manager active (setter skips 0x1384a94)
            0x10AB9C4: 0,                          # no GUI
            0xCFEA60: 1,                           # game-mode feature 87 on (normal play)
        }.get(t, 0)

    calls = []

    def hook(uc, addr, size, _):
        w = struct.unpack("<I", uc.mem_read(addr, 4))[0]
        x = [uc.reg_read(getattr(R, f"UC_ARM64_REG_X{i}")) for i in range(3)]
        if w >> 26 in (0x25, 0x05):                    # bl / b imm26
            off = w & 0x3FFFFFF
            t = addr + ((off - (1 << 26) if off >> 25 else off) << 2)
            if w >> 26 == 0x25 and t != addr and t not in [s for s, _ in REAL]:
                calls.append((t, *x))
                uc.reg_write(R.UC_ARM64_REG_X0, stub(t, x))
                uc.reg_write(R.UC_ARM64_REG_PC, addr + 4)
            elif w >> 26 == 0x05 and not in_real(t):     # tail call out of our code
                calls.append((t, *x))
                uc.reg_write(R.UC_ARM64_REG_X0, stub(t, x))
                uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
        elif w & 0xFFFFFC1F == 0xD63F0000:             # blr
            calls.append((uc.reg_read(R.UC_ARM64_REG_X0 + ((w >> 5) & 31)), *x))
            uc.reg_write(R.UC_ARM64_REG_X0, 0)
            uc.reg_write(R.UC_ARM64_REG_PC, addr + 4)

    mu.hook_add(UC_HOOK_CODE, hook, begin=TEXT[0], end=TEXT[1])
    mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x10000)
    mu.reg_write(R.UC_ARM64_REG_X0, SPLASH)
    mu.reg_write(R.UC_ARM64_REG_LR, RET)
    mu.emu_start(start, RET, count=20000)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == RET, hex(mu.reg_read(R.UC_ARM64_REG_PC))
    st = struct.unpack("<i", mu.mem_read(CHAR + 4, 4))[0]
    return mu.reg_read(R.UC_ARM64_REG_X0) & 0xFFFFFFFF, calls, st


def targets(calls):
    return [c[0] for c in calls]


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, back, bad = (os.path.join(d, n) for n in ("develified.so", "st.so", "back.so", "bad.so"))
open(src, "wb").write(develified)

# --- tool behaviour ---
assert T.contents(bytearray(develified)) == ""
assert "develified" in run("check", src).stdout
run("patch", src, out)
p = open(out, "rb").read()
assert len(p) == len(develified)
assert {i & ~3 for i in range(len(p)) if develified[i] != p[i]} == {s for s, _, _ in T.SITES}
assert T.contents(bytearray(p)) == "skip-tutorial"
assert "patched v1" in run("check", out).stdout
run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified
half = bytearray(develified)
struct.pack_into("<I", half, T.SITES[0][0], T.NOP)
open(bad, "wb").write(half)
run("check", bad, ok=False)
run("patch", bad, back, ok=False)
assert T.contents(half) is None
w = T.SITES[1][1]
assert w >> 26 == 0x25 and T.SITES[1][0] + (((w & 0x3FFFFFF) - (1 << 26)) << 2) == MONEY

# --- emulator ---
# New player, develified: the onboarding starts.
r, calls, st = emulate(develified, SPLASH_STEP, 0)
assert r == 1 and st == 0, (r, st)
assert ONBOARDING in targets(calls) and SETTER not in targets(calls)

# New player, patched, empty garage: EA's skip without the money.
r, calls, st = emulate(p, SPLASH_STEP, 0, garage_count=0)
t = targets(calls)
assert r == 0 and st == 20, (r, st)
assert ONBOARDING not in t and MONEY not in t, [hex(x) for x in t]
assert 0x15340F4 in t and 0x9A4D04 in t                 # service/upgrade tips, tutorial entries
assert any(c[0] == FIND_CAR and c[2] == 114 for c in calls)
assert any(c[0] == CAR_DESC_OF and c[2] == 114 for c in calls)
assert ADD_CAR in t
assert t[-1] == 0x13A14B8                                # save request last

# New player, patched, a car already in the garage: no car added.
r, calls, st = emulate(p, SPLASH_STEP, 0, garage_count=1)
t = targets(calls)
assert r == 0 and st == 20 and ADD_CAR not in t and FIND_CAR not in t and MONEY not in t

# Existing player (done, or mid-onboarding at "orientation"): untouched.
for s in (20, 4):
    r, calls, st = emulate(p, SPLASH_STEP, s)
    assert r == 0 and st == s and targets(calls) == [0xCFEAD4], calls

# The develified skip routine itself calls the money grant; the patched one does not.
assert MONEY in targets(emulate(develified, SKIP, 0)[1])
assert MONEY not in targets(emulate(p, SKIP, 0)[1])

print("rr3_skip_tutorial_test: ok")
