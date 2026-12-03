#!/usr/bin/env python3
"""Checks tools/rr3_discount_popup.py on the develified library
(unicorn: `python3 -m pip install unicorn`):
- develified reads as develified, `contents()` gives '' and then
  'discount-popup';
- `patch` changes only the eight words in SITES; `--restore` gives back the
  develified library byte for byte; one patched word of eight is refused;
- the lib's own code 0x1528fd0..0x152901c runs in an emulator, with the two
  ChampionshipData calls (0x9a8f88, 0x9a8cac) stubbed: with a championship
  the patched code sets the expired byte +0xb like develified (0 before the
  end, 1 at and after it) and leaves x10 = [x19+0x10], the arguments of
  both calls are unchanged; with no championship (null) develified faults
  reads address 0x50 and the patched code sets +0xb = 1.
It does not show the main menu then works in game; only a test in game does
(docs/details/discount-popup-details.md).

Usage: python3 tools/tests/rr3_discount_popup_test.py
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
import rr3_discount_popup as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_discount_popup.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

START, STOP = 0x1528FD0, 0x152901C
GET_NAME, FIND = 0x9A8F88, 0x9A8CAC
STACK, DATA = 0x10000000, 0x20000000
GLOBAL, OWNER, MGR, POPUP, CHAMP = DATA, DATA + 0x100, DATA + 0x200, DATA + 0x400, DATA + 0x600
STREAM, NOW, CAR = 4321, 1_700_000_000, 0x5555AAAA0000


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def emulate(lib, champ):
    """Run the lib from START to STOP. champ: None (null) or (start, duration).
    Returns (expired byte, x10, x20, reads below 0x1000). The lib is mapped
    at 0, so a null read doesn't fault here; it shows up in the last item."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(STACK, 0x10000)
    mu.mem_map(DATA, 0x1000)
    mu.mem_write(GLOBAL, struct.pack("<Q", OWNER))
    mu.mem_write(OWNER + 0x98, struct.pack("<Q", MGR))
    mu.mem_write(POPUP + 0x10, struct.pack("<Q", CAR))
    mu.mem_write(POPUP + 0x44, struct.pack("<i", STREAM))
    if champ:
        mu.mem_write(CHAMP + 0x50, struct.pack("<q", champ[0]))
        mu.mem_write(CHAMP + 0x58, struct.pack("<i", champ[1]))
    sp = STACK + 0x8000
    calls = []

    def hook(uc, addr, size, _):
        if addr not in (GET_NAME, FIND):
            return
        x0, x1, x8 = (uc.reg_read(r) for r in (R.UC_ARM64_REG_X0, R.UC_ARM64_REG_X1, R.UC_ARM64_REG_X8))
        calls.append((addr, x0, x1 & 0xFFFFFFFF if addr == GET_NAME else x1, x8 if addr == GET_NAME else None))
        for r in range(R.UC_ARM64_REG_X9, R.UC_ARM64_REG_X15 + 1):     # caller-saved: clobber
            uc.reg_write(r, 0xDEAD0000 + r)
        uc.reg_write(R.UC_ARM64_REG_X8, 0xBAD8)
        uc.reg_write(R.UC_ARM64_REG_X0, (CHAMP if champ else 0) if addr == FIND else 0xBAD0)
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))

    mu.hook_add(UC_HOOK_CODE, hook)
    low = []
    mu.hook_add(UC_HOOK_MEM_READ, lambda uc, acc, addr, size, val, _: low.append(addr) if addr < 0x1000 else None)
    regs = {R.UC_ARM64_REG_SP: sp, R.UC_ARM64_REG_X0: NOW, R.UC_ARM64_REG_X19: POPUP,
            R.UC_ARM64_REG_X20: 0xFFFFFFFF00000000 | NOW, R.UC_ARM64_REG_X21: GLOBAL,
            R.UC_ARM64_REG_X22: 0x2222222222222222, R.UC_ARM64_REG_X8: 0x8888}
    for r, v in regs.items():
        mu.reg_write(r, v)
    mu.mem_write(POPUP + 0xB, b"\x07")
    mu.emu_start(START, STOP)
    assert calls == [(GET_NAME, MGR, STREAM, sp + 0x10), (FIND, MGR, sp + 0x10, None)], calls
    return (mu.mem_read(POPUP + 0xB, 1)[0], mu.reg_read(R.UC_ARM64_REG_X10),
            mu.reg_read(R.UC_ARM64_REG_X20), low)


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, back, bad = (os.path.join(d, n) for n in ("develified.so", "dp.so", "back.so", "bad.so"))
open(src, "wb").write(develified)

assert T.contents(bytearray(develified)) == ""
run("patch", src, out)
p = open(out, "rb").read()
assert len(p) == len(develified)
changed = {i & ~3 for i in range(len(p)) if develified[i] != p[i]}
assert changed == {s for s, _, _ in T.SITES}, sorted(map(hex, changed))
assert T.contents(bytearray(p)) == "discount-popup"

run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified

half = bytearray(develified)
struct.pack_into("<I", half, T.SITES[3][0], T.SITES[3][2])
open(bad, "wb").write(half)
run("check", bad, ok=False)
assert T.contents(half) is None

# Championship running (ends after now), ended exactly now, ended before now.
for champ, expired in (((NOW - 100, 200), 0), ((NOW - 100, 100), 1), ((NOW - 300, 100), 1)):
    dv, pt = emulate(develified, champ), emulate(p, champ)
    # x20 starts with its top half set: mov w20, w0 (0x1528fd4) clears it,
    # which is why the patch can drop mov w20, w20.
    assert dv == (expired, CAR, NOW, []), dv
    assert pt == (expired, CAR, NOW, []), pt

dv = emulate(develified, None)
assert dv[3][:1] == [0x50], dv      # the crash: ldr x8, [x0, #0x50] with x0 = 0
assert emulate(p, None) == (1, CAR, NOW, []), emulate(p, None)

print("rr3_discount_popup_test: ok")
