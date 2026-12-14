#!/usr/bin/env python3
"""Checks tools/rr3_bonnet_tilt.py v1.

Without game files (a made-up version 23 file):
- the reader finds every record's flags word, `patch` sets bits 5 and 7
  and changes nothing else, `--restore` gives the input back byte for byte,
  a decrypted input is written back decrypted;
- another version, bytes after the last record, a truncated file, unknown
  flag bits and mixed bonnet tilt bits are refused.

With your own game files (game/develified-libRealRacing3.so.gz and
game/vehicles/data/carappearances.appearances.nct copied from
.depot/vehicles/data; checked with the file of 2026-12-14; unicorn:
`python3 -m pip install unicorn`):
- EA's file reads as 540 cars, flags 0x5f or 0x4f only, bonnet tilt off;
- `patch` changes one byte per car (540), stays encrypted, and `--restore`
  gives EA's file back;
- the lib's own per-view check 0x1347148 runs in an emulator on every
  car's flags: before the patch BONNET and BONNET_HIGH may not roll and
  BUMPER, BUMPER_HIGH may; after it all four may.
In game (Tab S6 Lite, 2026-12-14): with the patched file the bonnet view
rolls with the device like the cockpit and chase views; with EA's it stays
level (docs/details/bonnet-tilt-details.md §4).

Usage: python3 tools/tests/rr3_bonnet_tilt_test.py
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_bonnet_tilt as T  # noqa: E402
from needs_game import need_game  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_bonnet_tilt.py")
ROOT = os.path.join(HERE, "..", "..")
BUMPER, BUMPER_HIGH, BONNET, BONNET_HIGH = 4, 6, 3, 5


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def s(t):
    return struct.pack("<I", len(t)) + t


def record(i, flags, block=True, names=2):
    b = struct.pack("<I", i) + s(b"car_%d" % i)
    b += bytes(range(10 * 4 + 2 + 9 * 4)) + s(b"mesh")
    b += struct.pack("<I", names) + b"".join(s(b"n%d" % k) for k in range(names))
    b += struct.pack("<II", 7, 8) + struct.pack("<I", int(block)) + (bytes(32) if block else b"")
    b += b"".join(s(b"tex%d" % k) for k in range(4))
    b += bytes(4 + 3 + 4 + 3 + 4 + 8) + struct.pack("<I", flags) + bytes(16)
    return b


def made_up(fl, version=T.FORMAT):
    return struct.pack("<II", version, len(fl)) + b"".join(
        record(i, f, block=i % 2 == 0, names=i % 3) for i, f in enumerate(fl))


# --- made-up file -------------------------------------------------------
fl = [0x5F, 0x4F, 0x0F, 0x5F]
b = made_up(fl)
assert T.flags(b) == fl and T.state(b) == "off"
on = T.apply(b)
assert T.flags(on) == [f | 0xA0 for f in fl] and T.state(on) == "on"
assert sum(x != y for x, y in zip(b, on)) == len(fl) and len(on) == len(b)
assert T.apply(on, restore=True) == b
assert T.state(made_up(fl, version=22)) is None
assert T.state(b + b"\0") is None and T.state(b[:-1]) is None
assert T.state(made_up([0x15F])) is None              # unknown bit
assert T.state(made_up([0x5F, 0xFF])) is None         # mixed tilt bits

d = tempfile.mkdtemp()
src, out, back, bad = (os.path.join(d, n) for n in ("in.bin", "on.bin", "back.bin", "bad.bin"))
open(src, "wb").write(b)
open(bad, "wb").write(made_up(fl, version=22))
assert "bonnet horizon tilt off" in run("check", src).stdout
run("patch", src, out)
assert open(out, "rb").read() == on                   # decrypted in, decrypted out
assert "bonnet horizon tilt on" in run("check", out).stdout
run("patch", out, back, "--restore")
assert open(back, "rb").read() == b
run("check", bad, ok=False)
run("patch", bad, out, ok=False)
print("made-up file: ok")

# --- EA's file and lib --------------------------------------------------
need_game("develified-libRealRacing3.so.gz", "vehicles/data/carappearances.appearances.nct")
import rr3_nct  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(ROOT, "game", "develified-libRealRacing3.so.gz")
EA = os.path.join(ROOT, "game", "vehicles", "data", "carappearances.appearances.nct")
lib = rr3_nct.read_lib(LIB)
ea_enc = open(EA, "rb").read()
ea = rr3_nct.crypt(ea_enc, lib)
fs = T.flags(ea)
assert len(fs) == 540 and set(fs) <= {0x5F, 0x4F} and T.state(ea) == "off", sorted(set(fs))

patched = os.path.join(d, "patched.nct")
restored = os.path.join(d, "restored.nct")
run("--lib", LIB, "patch", EA, patched)
p_enc = open(patched, "rb").read()
assert len(p_enc) == len(ea_enc) and p_enc[:4] != struct.pack("<I", T.FORMAT)   # still encrypted
p = rr3_nct.crypt(p_enc, lib)
assert sum(x != y for x, y in zip(ea, p)) == 540 and T.state(p) == "on"
run("--lib", LIB, "patch", patched, restored, "--restore")
assert open(restored, "rb").read() == ea_enc

H = 0x30000000
CODE = 0x1347148          # per-view "may this view roll" check


def may_roll(flags, view):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (0x1E19AE0 + 0xFFF) & ~0xFFF)
    mu.mem_write(0, lib[:0x1E19AE0])                     # .rodata/.text: file offset = address
    mu.mem_map(H, 0x100000)
    cam, car, arr, app, desc, rec = H + 0x1000, H + 0x2000, H + 0x3000, H + 0x4000, H + 0x10000, H + 0x20000
    for a, v in ((cam + 0x6A0, car), (car + 0x278, arr), (arr, app), (app + 0x4938, desc), (desc + 0x670, rec)):
        mu.mem_write(a, struct.pack("<Q", v))
    mu.mem_write(rec + 0x190, struct.pack("<I", flags))
    for r, v in ((R.UC_ARM64_REG_X0, cam), (R.UC_ARM64_REG_X1, view),
                 (R.UC_ARM64_REG_X30, H + 0x80000), (R.UC_ARM64_REG_SP, H + 0x90000)):
        mu.reg_write(r, v)
    mu.emu_start(CODE, H + 0x80000, count=64)
    return mu.reg_read(R.UC_ARM64_REG_X0) & 1


for f in set(fs):
    assert [may_roll(f, v) for v in (BONNET, BONNET_HIGH, BUMPER, BUMPER_HIGH)] == [0, 0, 1, 1], hex(f)
for f in set(T.flags(p)):
    assert [may_roll(f, v) for v in (BONNET, BONNET_HIGH, BUMPER, BUMPER_HIGH)] == [1, 1, 1, 1], hex(f)
# Which bit each view reads (BUMPER reads its availability bit 0, see the tool).
assert [[k for k in range(8) if may_roll(1 << k, v)] for v in (BUMPER, BUMPER_HIGH, BONNET, BONNET_HIGH)] \
    == [[0], [3], [5], [7]]
print("EA's file and lib: ok")
