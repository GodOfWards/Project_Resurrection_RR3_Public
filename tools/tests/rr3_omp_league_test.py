#!/usr/bin/env python3
"""Checks tools/rr3_omp_league.py on the develified library (issue #961
stage 1):
- develified reads as develified, `contents()` gives '';
- the cave words match tools/asm/rr3_omp_league.s when llvm-mc and
  ld.lld are installed (skipped otherwise);
- `patch` (v3) changes only 0x14ca1d0, 0xf7426c, 0xf76e18, 0xf790e8 and
  the caves 0xfed84c..0xfed86c, 0x1584674..0x15846a0 and
  0x1b4ff48..0x1b4ff6c; `contents()` gives omp-league@v3; `check` reads it
  as patched v3; `--version 2` writes v2 (v3 minus 0xf790e8 and the third
  cave), read as v2; `--version 1` writes v1 (v2 minus 0xf76e18 and the
  second cave), read as v1; patching a v1 or v2 library gives v3;
- emulator, v3: 0xf790e8 (the `bl` into sync_on_invite, in the OMP invite
  handler 0xf790ac) with a made-up schedule object behind the GOT slot
  0x1f6dac0 and a stub at SyncData 0xf753d4: SyncData is called once, with
  x0 = the schedule object and w1 = 1; back at 0xf790ec, x8 = 0x1f6d000,
  x19..x29, sp and the stack above it unchanged; develified and v2: the
  single `adrp`, no call;
- emulator, v2: 0xf76e18 (the `bl` into league_for_entry, in 0xf76bf8,
  which every OMP entry calls before car select) with a made-up OMP
  schedule object behind x8 and mp in x9: field 32 = 1, 2, 3 -> w20 and
  mp+0x120 = that league; 0, 4, -1 or no schedule object -> w20 = the old
  mp+0x120, left as it was; develified and v1: w20 = mp+0x120; x8, x9,
  x12..x19, x21..x29 and sp unchanged;
- emulator (unicorn): runs Race Now's 0x14ca1d0 (the patched `bl` into the
  cave) and 0x14ca1d4..0x14ca1d8 (`mov w0, #0x50; str w8, [x22, #0x120]`)
  with a made-up OMP schedule object behind x24 and mp in x22, and checks
  mp+0x120: field 32 = 1, 2, 3 -> that league; 0, 4, -1 -> 1; no schedule
  object (null) -> 1; develified always 1. x0 = 0x50 and x10..x29 are
  unchanged;
- the rotation word: develified `add w9, w9, w21`, patched `add w9, w9, #1`
  (emulated: w9 = flag + 1 whatever w21 holds);
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte.
It does not show a screen; only a test in game does (#259).

Usage: python3 tools/tests/rr3_omp_league_test.py (needs unicorn)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import shutil
import struct
import subprocess
import sys
import tempfile

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn import arm64_const as A

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_omp_league as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_omp_league.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_omp_league.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

SLOT, OMP, MP, STACK = 0x20000000, 0x20100000, 0x20200000, 0x20300000
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731


def run(cmd):
    r = subprocess.run([sys.executable, TOOL] + cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def race_now(d, field32, have_omp=True):
    """mp+0x120 after 0x14ca1d0..0x14ca1d8."""
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    base = 0xF00000
    uc.mem_map(base, 0x600000)
    uc.mem_write(base, bytes(d[base:base + 0x600000]))
    for m in (SLOT, OMP, MP, STACK):
        uc.mem_map(m, 0x10000)
    uc.mem_write(SLOT, struct.pack("<Q", OMP if have_omp else 0))
    uc.mem_write(OMP + 0x1A8, struct.pack("<i", field32))
    uc.mem_write(MP + 0x120, struct.pack("<I", 0xDEAD))
    uc.reg_write(X(24), SLOT)
    uc.reg_write(X(22), MP)
    uc.reg_write(A.UC_ARM64_REG_SP, STACK + 0x8000)
    for i in range(10, 30):
        if i not in (22, 24):
            uc.reg_write(X(i), 0x1000 + i)
    uc.emu_start(T.RACE_NOW, T.RACE_NOW + 12)
    for i in range(10, 30):
        if i not in (22, 24):
            assert uc.reg_read(X(i)) == 0x1000 + i, f"x{i} changed"
    assert uc.reg_read(X(0)) == 0x50
    return struct.unpack("<I", uc.mem_read(MP + 0x120, 4))[0]


def entry(d, field32, old, have_omp=True):
    """(w20, mp+0x120) after 0xf76e18 (one instruction, or the bl and the cave)."""
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in (0xF76000, 0x1584000):
        uc.mem_map(base, 0x1000)
        uc.mem_write(base, bytes(d[base:base + 0x1000]))
    for m in (SLOT, OMP, MP, STACK):
        uc.mem_map(m, 0x10000)
    uc.mem_write(SLOT, struct.pack("<Q", OMP if have_omp else 0))
    uc.mem_write(OMP + 0x1A8, struct.pack("<i", field32))
    uc.mem_write(MP + 0x120, struct.pack("<I", old))
    uc.reg_write(X(8), SLOT)
    uc.reg_write(X(9), MP)
    uc.reg_write(A.UC_ARM64_REG_SP, STACK + 0x8000)
    keep = [i for i in range(12, 30) if i != 20]
    for i in keep:
        uc.reg_write(X(i), 0x1000 + i)
    uc.reg_write(X(30), 0x7777)
    uc.emu_start(T.ENTRY, T.ENTRY + 4)
    assert all(uc.reg_read(X(i)) == 0x1000 + i for i in keep), "a kept register changed"
    assert uc.reg_read(X(8)) == SLOT and uc.reg_read(X(9)) == MP and uc.reg_read(A.UC_ARM64_REG_SP) == STACK + 0x8000
    return uc.reg_read(X(20)) & 0xFFFFFFFF, struct.unpack("<I", uc.mem_read(MP + 0x120, 4))[0]


def invite(d):
    """SyncData calls [(x0, w1)] and the end state after 0xf790e8 (the bl and the cave, or the adrp)."""
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in (0xF75000, 0xF79000, 0x1B4F000, 0x1F6D000):
        uc.mem_map(base, 0x1000)
        uc.mem_write(base, bytes(d[base:base + 0x1000]))
    for m in (SLOT, OMP, STACK):
        uc.mem_map(m, 0x10000)
    uc.mem_write(T.SCHED_GOT, struct.pack("<Q", SLOT))                     # GOT: &sched
    uc.mem_write(SLOT, struct.pack("<Q", OMP))
    sp = STACK + 0x8000
    frame = os.urandom(0x300)                                               # the handler's frame
    uc.mem_write(sp, frame)
    uc.reg_write(A.UC_ARM64_REG_SP, sp)
    keep = list(range(19, 30))
    for i in keep:
        uc.reg_write(X(i), 0x1000 + i)
    uc.reg_write(X(1), 0x51)
    uc.reg_write(X(30), 0x7777)
    calls = []

    def stub(u, addr, size, _):
        calls.append((u.reg_read(X(0)), u.reg_read(X(1)) & 0xFFFFFFFF))
        assert u.reg_read(A.UC_ARM64_REG_SP) % 16 == 0, "sp not 16-aligned at SyncData"
        for i in range(0, 19):                                              # SyncData may clobber these
            u.reg_write(X(i), 0xBAD0 + i)
        u.reg_write(A.UC_ARM64_REG_PC, u.reg_read(X(30)))
    uc.hook_add(UC_HOOK_CODE, stub, begin=T.SYNC_DATA, end=T.SYNC_DATA)
    uc.emu_start(T.INVITE, T.INVITE + 4, count=64)
    assert uc.reg_read(A.UC_ARM64_REG_PC) == T.INVITE + 4
    assert all(uc.reg_read(X(i)) == 0x1000 + i for i in keep), "x19..x29 changed"
    assert uc.reg_read(A.UC_ARM64_REG_SP) == sp and bytes(uc.mem_read(sp, 0x300)) == frame
    assert uc.reg_read(X(8)) == 0x1F6D000
    return calls


def rotation(d, flag, league):
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0xF74000, 0x1000)
    uc.mem_write(0xF74000, bytes(d[0xF74000:0xF75000]))
    uc.reg_write(X(9), flag)
    uc.reg_write(X(21), league)
    uc.emu_start(T.ROTATION, T.ROTATION + 4)
    return uc.reg_read(X(9)) & 0xFFFFFFFF


def asm_words():
    if not (shutil.which("llvm-mc") and shutil.which("ld.lld")):
        print("skipped: llvm-mc / ld.lld not installed")
        return
    with tempfile.TemporaryDirectory() as t:
        o, e = os.path.join(t, "l.o"), os.path.join(t, "l.elf")
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
        subprocess.run(["ld.lld", f"-Ttext={T.CAVE:#x}", f"--section-start=.prr_entry={T.CAVE2:#x}",
                        f"--section-start=.prr_sync={T.CAVE3:#x}", "--defsym=GOT_PAGE=0x1f6d000",
                        f"--defsym=SYNC_DATA={T.SYNC_DATA:#x}", "-e", "league_from_server", "-o", e, o],
                       check=True)
        out = subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, os.path.join(t, "b")],
                             capture_output=True)
        if out.returncode:
            print("skipped: llvm-objcopy not installed")
            return
        raw = open(os.path.join(t, "b"), "rb").read()
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.prr_entry", e, os.path.join(t, "c")],
                       check=True)
        raw2 = open(os.path.join(t, "c"), "rb").read()
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.prr_sync", e, os.path.join(t, "s")],
                       check=True)
        raw3 = open(os.path.join(t, "s"), "rb").read()
    words = struct.unpack(f"<{len(raw3) // 4}I", raw3)
    assert words == T.CAVE3_V3, [hex(w) for w in words]
    words = struct.unpack(f"<{len(raw) // 4}I", raw)
    assert words == T.CAVE_V1, [hex(w) for w in words]
    words = struct.unpack(f"<{len(raw2) // 4}I", raw2)
    assert words == T.CAVE2_V2, [hex(w) for w in words]
    print("asm words match")


def main():
    dev = bytearray(gzip.decompress(open(DEVELIFIED, "rb").read()))
    assert T.version_of(dev) == 0 and T.contents(dev) == ""
    asm_words()
    for v in (1, 2, 3, 0, 4, -1):
        assert race_now(dev, v) == 1, v
    assert rotation(dev, 1, 3) == 4
    for v in (1, 2, 3, 0):
        assert entry(dev, v, 2) == (2, 2), v                                   # develified: mp+0x120 as it is
    assert invite(dev) == []                                                  # develified: no sync

    with tempfile.TemporaryDirectory() as t:
        inp, out, gz, back = (os.path.join(t, n) for n in ("in.so", "out.so", "out.so.gz", "back.so"))
        open(inp, "wb").write(dev)
        rc, msg = run(["patch", inp, out])
        assert rc == 0, msg
        p = bytearray(open(out, "rb").read())
        assert T.version_of(p) == 3 and T.contents(p) == "omp-league@v3"
        changed = {a for a in range(0, len(dev), 4) if dev[a:a + 4] != p[a:a + 4]}
        allowed = ({T.RACE_NOW, T.ROTATION, T.ENTRY, T.INVITE} | set(range(T.CAVE, T.CAVE_END, 4))
                   | set(range(T.CAVE2, T.CAVE2_END, 4)) | set(range(T.CAVE3, T.CAVE3_END, 4)))
        assert changed == allowed, sorted(hex(a) for a in changed ^ allowed)
        rc, msg = run(["check", out])
        assert rc == 0 and "patched v3" in msg, msg
        assert invite(p) == [(OMP, 1)], invite(p)                              # v3: one forced sync

        out2 = os.path.join(t, "out2.so")
        rc, msg = run(["patch", inp, out2, "--version", "2"])
        assert rc == 0, msg
        p2 = bytearray(open(out2, "rb").read())
        assert T.version_of(p2) == 2 and T.contents(p2) == "omp-league@v2"
        assert sorted(a for a in range(0, len(p), 4) if p[a:a + 4] != p2[a:a + 4]) == \
            [T.INVITE] + list(range(T.CAVE3, T.CAVE3_END, 4))
        rc, msg = run(["check", out2])
        assert rc == 0 and "patched v2" in msg, msg
        assert invite(p2) == []                                                 # v2: no sync
        rc, msg = run(["patch", out2, os.path.join(t, "up2.so")])          # v2 -> v3
        assert rc == 0 and open(os.path.join(t, "up2.so"), "rb").read() == bytes(p), msg
        out1 = os.path.join(t, "out1.so")
        rc, msg = run(["patch", inp, out1, "--version", "1"])
        assert rc == 0, msg
        p1 = bytearray(open(out1, "rb").read())
        assert T.version_of(p1) == 1 and T.contents(p1) == "omp-league@v1"
        assert sorted(a for a in range(0, len(p2), 4) if p2[a:a + 4] != p1[a:a + 4]) == \
            [T.ENTRY] + list(range(T.CAVE2, T.CAVE2_END, 4))
        rc, msg = run(["check", out1])
        assert rc == 0 and "patched v1" in msg, msg
        rc, msg = run(["patch", out1, os.path.join(t, "up.so"), "--version", "2"])   # v1 -> v2
        assert rc == 0 and open(os.path.join(t, "up.so"), "rb").read() == bytes(p2), msg
        rc, msg = run(["patch", out1, os.path.join(t, "up3.so")])          # v1 -> v3
        assert rc == 0 and open(os.path.join(t, "up3.so"), "rb").read() == bytes(p), msg
        for v, want in ((1, 1), (2, 2), (3, 3)):
            assert entry(p, v, 0) == (want, want), (v, entry(p, v, 0))         # 0 = left by a selector race
            assert entry(p, v, 3) == (want, want), v
        for v in (0, 4, -1):
            assert entry(p, v, 2) == (2, 2), v                                 # not a league: as develified
        assert entry(p, 1, 3, have_omp=False) == (3, 3)
        assert entry(p1, 1, 3) == (3, 3)                                        # v1: as develified

        for v, want in ((1, 1), (2, 2), (3, 3), (0, 1), (4, 1), (-1, 1)):
            assert race_now(p, v) == want, (v, race_now(p, v))
        assert race_now(p, 3, have_omp=False) == 1
        for league in (0, 1, 2, 3, 77):
            assert rotation(p, 0, league) == 1 and rotation(p, 1, league) == 2

        for v in (1, 2, 3):
            assert entry(p2, v, 0) == (v, v), v                                 # v2 as well
        rc, msg = run(["patch", inp, gz])
        assert rc == 0 and gzip.decompress(open(gz, "rb").read()) == bytes(p), msg
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.ROTATION, 0)
        open(inp, "wb").write(bad)
        rc, msg = run(["patch", inp, out])
        assert rc != 0 and "unexpected bytes" in msg, msg
        open(inp, "wb").write(p)
        rc, msg = run(["patch", inp, back, "--restore"])
        assert rc == 0 and open(back, "rb").read() == bytes(dev), msg
    print("ok")


if __name__ == "__main__":
    main()
