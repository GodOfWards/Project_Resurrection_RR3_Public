#!/usr/bin/env python3
"""Checks tools/rr3_friends_mail.py on the develified library (no emulator):
- develified reads as develified, `contents()` gives '' and then 'friends-mail';
- `patch` changes only the three words at 0x135734c, 0x1357350 and
  0x135738c, to mov w2, #1 / b 0x1357384 / bl 0x1351d90;
- `patch --restore` gives back the develified library byte for byte;
- a library with one patched word of three is refused.
It does not show that mail is then kept in game; only a test in game does
(docs/details/friends-mail-details.md).

Usage: python3 tools/tests/rr3_friends_mail_test.py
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
import rr3_friends_mail as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_friends_mail.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")


def branch(site, target, link):
    return (0x94000000 if link else 0x14000000) | (((target - site) >> 2) & 0x3FFFFFF)


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, back, bad = (os.path.join(d, n) for n in ("develified.so", "fm.so", "back.so", "bad.so"))
open(src, "wb").write(develified)

assert T.contents(bytearray(develified)) == ""
assert T.SITES[1][2] == branch(0x1357350, 0x1357384, False)
assert T.SITES[2][1] == branch(0x135738C, 0x1356C68, True)
assert T.SITES[2][2] == branch(0x135738C, 0x1351D90, True)

run("patch", src, out)
p = open(out, "rb").read()
assert len(p) == len(develified)
changed = {i & ~3 for i in range(0x1357300, 0x1357400) if develified[i] != p[i]}
assert changed == {0x135734C, 0x1357350, 0x135738C}, sorted(map(hex, changed))
assert develified[:0x135734C] == p[:0x135734C] and develified[0x1357390:] == p[0x1357390:]
assert T.contents(bytearray(p)) == "friends-mail"

run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified

half = bytearray(develified)
struct.pack_into("<I", half, T.SITES[0][0], T.SITES[0][2])
open(bad, "wb").write(half)
run("check", bad, ok=False)
assert T.contents(half) is None

print("rr3_friends_mail_test: ok")
