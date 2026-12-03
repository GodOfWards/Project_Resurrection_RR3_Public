#!/usr/bin/env python3
"""Checks tools/rr3_vinyl_limit.py on the develified library
(unicorn: `python3 -m pip install unicorn`):
- develified reads as 50, `contents()` gives '' and then 'vinyl-limit=300'
  (default) or 'vinyl-limit=250' (`--limit 250`);
- `patch` changes only the 4 bytes at 0x4c66a0; `--restore` gives back the
  develified library byte for byte; `--limit` 50, 1001 and an unknown value
  in the lib are refused;
- the value is reached only through GOT 0x1f71668 (one R_AARCH64_RELATIVE
  to it in .rela.dyn);
- the lib's own code of the three "add vinyl" checks (0xd847f4, 0xd8634c,
  0xd86ccc) runs in an emulator with the GOT slot filled as at load: with
  N vinyls on the car, develified goes to "LAYERS LIMIT REACHED" at N = 50,
  the patched lib only at N = 300 (and lets 50 and 299 through).
It does not show the editor works with 300 vinyls; only a test in game does
(docs/details/vinyl-limit-details.md).

Usage: python3 tools/tests/rr3_vinyl_limit_test.py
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
import rr3_vinyl_limit as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_vinyl_limit.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
STACK, DATA = 0x10000000, 0x20000000
DECAL = 0x34                        # bytes per vinyl in the screen's vector
# (first instruction, last instruction = the b.hs, "limit reached" target)
CHECKS = [(0xD847F4, 0xD84828, 0xD84908), (0xD8634C, 0xD86388, 0xD866B8), (0xD86CCC, 0xD86D00, 0xD87158)]


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def blocked(lib, check, n):
    """Run one add check with n vinyls; True = goes to the limit popup."""
    start, last, popup = check
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_write(T.GOT, struct.pack("<Q", T.SITE))       # R_AARCH64_RELATIVE, as at load
    mu.mem_map(STACK, 0x10000)
    mu.mem_map(DATA, 0x1000)
    screen = DATA
    mu.mem_write(screen + 0x598, struct.pack("<QQ", 0x30000000, 0x30000000 + n * DECAL))
    for r, v in {R.UC_ARM64_REG_SP: STACK + 0x8000, R.UC_ARM64_REG_X29: STACK + 0x8000,
                 R.UC_ARM64_REG_X0: screen, R.UC_ARM64_REG_X19: screen}.items():
        mu.reg_write(r, v)
    mu.emu_start(start, 0, count=(last - start) // 4 + 1)
    pc = mu.reg_read(R.UC_ARM64_REG_PC)
    assert pc in (popup, last + 4), hex(pc)
    return pc == popup


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, out250, back, bad = (os.path.join(d, n) for n in ("develified.so", "v.so", "v250.so", "back.so", "bad.so"))
open(src, "wb").write(develified)

assert T.limit(bytearray(develified)) == 50
assert T.contents(bytearray(develified)) == ""

# One relocation fills the GOT slot with the constant's address; no other points at it.
rel = struct.pack("<QQq", T.GOT, 0x403, T.SITE)
assert develified.count(rel) == 1
assert develified.count(struct.pack("<Qq", 0x403, T.SITE)) == 1

run("patch", src, out)
p = open(out, "rb").read()
assert len(p) == len(develified)
assert [i for i in range(len(p)) if develified[i] != p[i]] == [T.SITE, T.SITE + 1], "only bytes 0x32,0x00 -> 0x2c,0x01"
assert p[T.SITE:T.SITE + 4] == bytes.fromhex("2c010000")
assert T.contents(bytearray(p)) == "vinyl-limit=300"
assert "300 vinyls" in run("check", out).stdout

run("patch", src, out250, "--limit", "250")
assert T.contents(bytearray(open(out250, "rb").read())) == "vinyl-limit=250"
run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified
run("patch", src, os.path.join(d, "x.so"), "--limit", "50", ok=False)
run("patch", src, os.path.join(d, "x.so"), "--limit", "1001", ok=False)

odd = bytearray(develified)
struct.pack_into("<i", odd, T.SITE, 7)
open(bad, "wb").write(odd)
run("check", bad, ok=False)
assert T.contents(odd) is None

for check in CHECKS:
    assert [blocked(develified, check, n) for n in (0, 49, 50, 51)] == [False, False, True, True], hex(check[0])
    assert [blocked(p, check, n) for n in (50, 299, 300, 301)] == [False, False, True, True], hex(check[0])

print("rr3_vinyl_limit_test: ok")
