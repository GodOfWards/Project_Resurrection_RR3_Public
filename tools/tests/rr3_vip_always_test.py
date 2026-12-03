#!/usr/bin/env python3
"""Checks tools/mods/rr3_vip_always.py (v1) on the develified library
(unicorn: `python3 -m pip install unicorn`):
- develified reads as develified, `contents()` gives '' and then
  'vip-always'; `patch` changes only the one word; `--restore` gives back
  the develified library byte for byte; a wrong word is refused;
- the VIP decision 0xd66210..0xd66224 runs in an emulator with the lib's
  own code (the feature check 0xcfea60 is a stub returning the feature
  flag), for every combination of the character flag ([sp+0x18], w20), the
  handler's second argument ([sp+0x1c]) and feature 0x21:
  * develified: the pop-up path (0xd66224) only when the flag is set, the
    argument is 0 and the feature is on; otherwise 0xd66284 (no pop-up);
  * patched: the pop-up path whenever the flag is set and the feature is
    on, whatever the argument; the feature is asked for 0x21 both times.
It does not show the pop-up in game; only a test in game does
(docs/vip-always.md).

Usage: python3 tools/tests/rr3_vip_always_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import itertools
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "mods"))
import rr3_vip_always as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "mods", "rr3_vip_always.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
START, POPUP, NO_POPUP, FEATURE = 0xD66210, 0xD66224, 0xD66284, 0xCFEA60
STACK = 0x10000000


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def decide(lib, flag, arg, feature):
    """Where the decision goes: POPUP or NO_POPUP; and the feature asked."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0xD66000, 0x1000)
    mu.mem_write(0xD66000, bytes(lib[0xD66000:0xD67000]))
    mu.mem_map(STACK, 0x10000)
    sp = STACK + 0x8000
    mu.mem_write(sp + 0x18, struct.pack("<II", flag, arg))
    mu.reg_write(R.UC_ARM64_REG_SP, sp)
    mu.reg_write(R.UC_ARM64_REG_X20, flag)     # w20 = [sp+0x18], loaded at 0xd661d0
    mu.reg_write(R.UC_ARM64_REG_X1, 0x21)
    asked = []

    def hook(uc, addr, size, _):
        if addr == 0xD66218:                    # bl 0xcfea60 (feature check): stub
            asked.append(uc.reg_read(R.UC_ARM64_REG_X1))
            uc.reg_write(R.UC_ARM64_REG_X0, feature)
            uc.reg_write(R.UC_ARM64_REG_PC, addr + 4)

    mu.hook_add(UC_HOOK_CODE, hook)
    end = []
    for _ in range(10):
        pc = mu.reg_read(R.UC_ARM64_REG_PC) if end else START
        mu.emu_start(pc, 0, count=1)
        pc = mu.reg_read(R.UC_ARM64_REG_PC)
        end.append(pc)
        if pc in (POPUP, NO_POPUP):
            break
    return end[-1], asked


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, back, bad = (os.path.join(d, n) for n in ("develified.so", "vip.so", "back.so", "bad.so"))
open(src, "wb").write(develified)

# --- tool behaviour ---
assert T.contents(bytearray(develified)) == ""
assert "develified" in run("check", src).stdout
run("patch", src, out)
p = open(out, "rb").read()
assert len(p) == len(develified)
assert {i & ~3 for i in range(len(p)) if develified[i] != p[i]} == {s for s, _, _ in T.SITES}
assert T.contents(bytearray(p)) == "vip-always"
assert "patched v1" in run("check", out).stdout
run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified
wrong = bytearray(develified)
struct.pack_into("<I", wrong, T.SITES[0][0], 0x12345678)
open(bad, "wb").write(wrong)
run("check", bad, ok=False)
run("patch", bad, back, ok=False)
assert T.contents(wrong) is None

# --- emulator: the decision ---
for flag, arg, feature in itertools.product((0, 1), (0, 1), (0, 1)):
    where, asked = decide(develified, flag, arg, feature)
    want = POPUP if flag and not arg and feature else NO_POPUP
    assert where == want and asked == [0x21], ("develified", flag, arg, feature, hex(where))
    where, asked = decide(p, flag, arg, feature)
    want = POPUP if flag and feature else NO_POPUP
    assert where == want and asked == [0x21], ("patched", flag, arg, feature, hex(where))
print("rr3_vip_always_test: ok")
