#!/usr/bin/env python3
"""Checks tools/rr3_build_tag.py on the develified library (issue #202):
- develified reads as develified, `contents()` gives '';
- `--channel alpha --build b43` writes only 0x12c2008..0x12c2098 and
  `contents()` gives build-tag=PRR b43-alpha; without --build the number is
  the next free one in tables/builds.csv;
- emulator (unicorn): the new 0x12c2008, called as its two callers call it
  (x1 = a 128-byte buffer), tail-calls memcpy (0x1e17c00) with x0 = the
  buffer, x1 = 0x12c2018 and x2 = 128, and returns to the caller with the
  tag and NUL bytes in the buffer;
- a tagged lib can be re-tagged (a shorter tag leaves no old bytes);
- a tag with ';', over 127 characters or empty, and --build without
  --channel, are refused; a damaged tag field is not recognised;
- `patch --restore` gives back the develified library byte for byte.
It does not show the tag on the Settings screen or in subsync 68; only a
test in game does.

Usage: python3 tools/tests/rr3_build_tag_test.py (needs unicorn)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import subprocess
import sys
import tempfile

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, \
    UC_ARM64_REG_X2, UC_ARM64_REG_X30

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_build_tag as T  # noqa: E402
import rr3_cc_blob as B  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_build_tag.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def diff(a, b):
    return [i for i in range(len(a)) if a[i] != b[i]]


def emulate(lib):
    """Run 0x12c2008 with x1 = a 128-byte buffer full of 0xaa; memcpy is
    done here. Returns (memcpy args, buffer, returned to the caller)."""
    BUF, RET, STACK = 0x40000000, 0x50000000, 0x60000000
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    size = (len(lib) + 0xFFFF) & ~0xFFFF
    mu.mem_map(0, size)
    mu.mem_write(0, bytes(lib))
    for base in (BUF, RET, STACK):
        mu.mem_map(base, 0x10000)
    mu.mem_write(BUF, b"\xaa" * 0x80)
    mu.reg_write(UC_ARM64_REG_X1, BUF)
    mu.reg_write(UC_ARM64_REG_X30, RET)
    mu.reg_write(UC_ARM64_REG_SP, STACK + 0x8000)
    seen = {}

    def hook(uc, addr, size, _):
        if addr == T.MEMCPY:
            dst, src, n = (uc.reg_read(r) for r in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2))
            seen["memcpy"] = (dst, src, n)
            uc.mem_write(dst, bytes(uc.mem_read(src, n)))
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_X30))
        elif addr == RET:
            seen["returned"] = True
            uc.emu_stop()
        elif not T.SITE <= addr < T.TAG_AT:
            seen["stray"] = addr
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(T.SITE, 0, count=100)
    return seen, bytes(mu.mem_read(BUF, 0x80))


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, nxt, re_, back, bad = (os.path.join(d, n) for n in
                                 ("develified.so", "b43.so", "next.so", "retag.so", "back.so", "bad.so"))
open(src, "wb").write(develified)

assert T.contents(bytearray(develified)) == ""
assert "develified" in run("check", src).stdout

run("patch", src, out, "--channel", "alpha", "--build", "b43")
o = open(out, "rb").read()
changed = diff(develified, o)
assert changed and min(changed) >= T.SITE and max(changed) < T.END, [hex(x) for x in changed]
assert T.contents(bytearray(o)) == "build-tag=PRR b43-alpha", T.contents(bytearray(o))
assert "[PRR b43-alpha]" in run("check", out).stdout

# The support channel must be accepted by both the tag generator
# and the Cloudcell type-68 build-report parser.
support = os.path.join(d, "support.so")
run("patch", src, support, "--channel", "support", "--build", "b49")
support_lib = bytearray(open(support, "rb").read())
assert T.contents(support_lib) == "build-tag=PRR b49-support"
assert B.BUILD_REPORT_RE.fullmatch(
    b"RealRacing3/14.0.1 [PRR b49-support]"
)

seen, buf = emulate(o)
assert "stray" not in seen, hex(seen["stray"])
assert seen.get("memcpy") == (0x40000000, T.TAG_AT, 0x80), seen
assert seen.get("returned"), seen
assert buf == b"PRR b43-alpha".ljust(0x80, b"\0"), buf

run("patch", src, nxt, "--channel", "beta")
assert T.contents(bytearray(open(nxt, "rb").read())) == f"build-tag=PRR {T.next_build()}-beta"

# Re-tag a tagged lib with a shorter tag: no bytes of the old one stay.
run("patch", out, re_, "--tag", "PRR b4-x")
r = open(re_, "rb").read()
assert r[T.TAG_AT:T.END] == b"PRR b4-x".ljust(0x80, b"\0")
assert T.contents(bytearray(r)) == "build-tag=PRR b4-x"
long_ok = "x" * 127
run("patch", src, re_, "--tag", long_ok)
assert emulate(open(re_, "rb").read())[1] == long_ok.encode() + b"\0"

for args in (["--tag", "a;b"], ["--tag", "x" * 128], ["--tag", ""], ["--tag", "PRR\tb43"],
             ["--tag", "x", "--build", "b43"], ["--channel", "gamma"], ["--channel", "alpha", "--build", "43"]):
    run("patch", src, bad, *args, ok=False)

damaged = bytearray(o)
damaged[T.END - 1] = 0x41                   # no NUL at the end of the field
assert T.contents(damaged) is None
damaged = bytearray(o)
damaged[T.SITE] ^= 1
assert T.contents(damaged) is None

run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified

print("rr3_build_tag_test: all checks passed")
