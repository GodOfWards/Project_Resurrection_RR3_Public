#!/usr/bin/env python3
"""Checks tools/rr3_omp_session.py on the develified library (issue #1524):
- develified reads as develified, `contents()` gives '';
- the cave words match tools/asm/rr3_omp_session.s when llvm-mc and ld.lld
  are installed (skipped otherwise);
- `patch` refuses a lib without omp-contact@v3 (develified, contact v2);
  on a contact v3 lib it changes only the 6 sites and the cave
  0x987ec0..0x988000; `contents()` gives omp-session@v1, `check` reads it;
- emulator (unicorn), develified vs v1, for every StartMatch field 6 value
  0..7 (bit 0 contact, bit 1 slipstream, bit 2 session run), OMP or not,
  omp pointer set or NULL where the hook reads it:
  - check 5 (0xf7adcc..): develified fails with no other player; v1 goes on
    with bit 2 set; with another player both go on;
  - forfeit walk (0x10046dc): develified ends the race when every other
    slot is gone (0x10046e4), else the finish timer (0x10046f4); v1 goes to
    0x100472c (no forfeit end, no finish timer) only in OMP with bit 2;
  - penalty mark (0x1002e1c): v1 sets the mark (+0x2 = 1) only with bit 2
    and a corner cut or an off-track (neither flag), never for a collision
    alone; w8 / w9 as develified at 0x1002e20;
  - best compare (0x102dc70..0x102dc9c): develified stores a faster lap as
    the best; v1 skips it (0x102dc84) for a marked lap in OMP with bit 2 on
    car 0's timer only, mark 1 -> 2 -> 0 over two laps, other cars, modes
    and clean laps as develified;
  - mark reset (0x10041bc): v1 clears +0x0..+0x3, develified +0x0..+0x1;
  - payout (0xf2b5f0): develified calls the R$ function (0xf2b600); v1 goes
    to 0xf2b678 with R$ (w23) and fame (w25) 0 only with bit 2;
  - with omp-contact@v3 in the same lib, field 6 = 4 (session, no contact)
    leaves the OMP collision mode at 6 (ghost), 5 gives 0 (contact);
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the contact v3 lib byte for byte.
It does not drive a session run; only a test in game does (#259).

Usage: python3 tools/tests/rr3_omp_session_test.py (needs unicorn)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import itertools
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
import rr3_omp_session as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_omp_session.py")
CONTACT = os.path.join(HERE, "..", "rr3_omp_contact.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_omp_session.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

GOT_GAME, GOT_OMP = 0x1F6D5D8, 0x1F6DAC0
GAME, OMP, MODEOBJ, PEN, TIMER, OTHER, STACK = (0x10000000, 0x10100000, 0x10200000, 0x10300000,
                                                0x10400000, 0x10500000, 0x10600000)
GAMEMODE, MODEPTR = 0x10C78, 0x10D88
CODE = (0x987000, 0xB2C000, 0xF2B000, 0xF7A000, 0xFED000, 0x1002000, 0x102D000)  # 0x3000 each
LINK = ["--defsym=GOT_PAGE=0x1f6d000", "--defsym=CHECK5_OK=0xf7add4", "--defsym=CHECK5_FAIL=0xf7ae10",
        "--defsym=FORFEIT_NONE=0x100472c", "--defsym=FORFEIT_TIMER=0x10046f4",
        "--defsym=FORFEIT_END=0x10046e4", "--defsym=MARK_BACK=0x1002e20",
        "--defsym=BEST_CMP=0x102dc74", "--defsym=BEST_SKIP=0x102dc84",
        "--defsym=PAY_BACK=0xf2b5f4", "--defsym=PAY_ZERO=0xf2b678"]
R = A.__dict__


def run(tool, *args, ok=True):
    r = subprocess.run([sys.executable, tool, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def machine(lib, mode=0x18, omp_set=1, field6=0):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in CODE:
        mu.mem_map(base, 0x3000)
        mu.mem_write(base, bytes(lib[base:base + 0x3000]))
    mu.mem_map(0x1F6D000, 0x1000)
    for base in (GAME, OMP, MODEOBJ, PEN, TIMER, OTHER, STACK):
        mu.mem_map(base, 0x20000)
    mu.mem_write(GOT_GAME, struct.pack("<Q", GOT_GAME + 0x100))   # GOT -> slot holding the pointer
    mu.mem_write(GOT_GAME + 0x100, struct.pack("<Q", GAME))
    mu.mem_write(GOT_OMP, struct.pack("<Q", GOT_OMP + 0x100))
    mu.mem_write(GOT_OMP + 0x100, struct.pack("<Q", OMP if omp_set else 0))
    mu.mem_write(GAME + GAMEMODE, struct.pack("<I", mode))
    mu.mem_write(OMP + 0x41C, struct.pack("<I", field6))
    mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0x10000)
    return mu


def reg(mu, name, value=None):
    r = R[f"UC_ARM64_REG_{name.upper()}"]
    if value is None:
        return mu.reg_read(r)
    mu.reg_write(r, value)


def until(mu, start, stops):
    hit = []

    def hook(uc, addr, size, _):
        if addr in stops:
            hit.append(addr)
            uc.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(start, 0, count=300)
    assert len(hit) == 1, f"no stop reached from {start:#x}"
    return hit[0]


def session(mode, omp_set, f6):
    return mode == 0x18 and omp_set and bool(f6 & 4)


def check5(lib, others, f6):
    """StartMatch check 5 from 0xf7adcc (w8 = players other than this phone): True if it goes on."""
    mu = machine(lib, field6=f6)
    reg(mu, "x19", OMP)
    reg(mu, "x8", others)
    return until(mu, 0xF7ADCC, {0xF7ADD4, 0xF7AE10}) == 0xF7ADD4


def forfeit(lib, gone, others, mode, omp_set, f6):
    """Forfeit walk from 0x10046dc: where the frame goes."""
    mu = machine(lib, mode, omp_set, f6)
    reg(mu, "x25", gone)
    reg(mu, "x8", others)
    reg(mu, "x19", MODEOBJ)
    return until(mu, 0x10046DC, {0x10046E4, 0x10046F4, 0x100472C})


def mark(lib, cut, collision, before, omp_set, f6):
    """Penalty update from 0x1002e1c: (mark after, w8, w9) at 0x1002e20."""
    mu = machine(lib, omp_set=omp_set, field6=f6)
    mu.mem_write(PEN, bytes([0, collision, before, 0]))
    reg(mu, "x20", PEN)
    reg(mu, "x8", cut)
    reg(mu, "x9", 0x55)
    assert until(mu, 0x1002E1C, {0x1002E20}) == 0x1002E20
    return mu.mem_read(PEN + 2, 1)[0], reg(mu, "x8") & 0xFFFFFFFF, reg(mu, "x9") & 0xFFFFFFFF


def lap(lib, lap_ms, best, marked, mode, omp_set, f6, local=True, modeobj=True, pen=True):
    """Lap end from 0x102dc70: (stop, mark after). 0x102dc9c = new best, 0x102dc84 = lap kept only."""
    mu = machine(lib, mode, omp_set, f6)
    mu.mem_write(GAME + MODEPTR, struct.pack("<Q", MODEOBJ if modeobj else 0))
    mu.mem_write(MODEOBJ + 0x360, struct.pack("<Q", PEN if pen else 0))
    mu.mem_write(MODEOBJ + 0x200, struct.pack("<Q", TIMER if local else OTHER))
    mu.mem_write(PEN, bytes([0, 0, marked, 0]))
    mu.mem_write(TIMER + 0x64, struct.pack("<i", best))
    reg(mu, "x19", TIMER)
    reg(mu, "x25", lap_ms)
    stop = until(mu, 0x102DC70, {0x102DC84, 0x102DC9C})
    assert reg(mu, "x19") == TIMER and reg(mu, "x25") == lap_ms
    return stop, mu.mem_read(PEN + 2, 1)[0]


def ctor(lib):
    """Penalty object ctor's 0x10041bc: which of bytes +0..+3 are cleared."""
    mu = machine(lib)
    mu.mem_write(PEN, b"\xff" * 8)
    reg(mu, "x0", PEN)
    assert until(mu, 0x10041BC, {0x10041C0}) == 0x10041C0
    return bytes(mu.mem_read(PEN, 4))


def pay(lib, omp_set, f6):
    """Race-end payout from 0xf2b5f0: (stop, w23, w25, w10, x22)."""
    mu = machine(lib, omp_set=omp_set, field6=f6)
    mu.mem_write(STACK + 0x3C, struct.pack("<I", 0x1234))
    reg(mu, "x19", STACK)
    reg(mu, "x20", 2)                               # position
    reg(mu, "x23", 777)
    reg(mu, "x25", 888)
    stop = until(mu, 0xF2B5F0, {0xF2B600, 0xF2B678})
    return (stop, reg(mu, "x23") & 0xFFFFFFFF, reg(mu, "x25") & 0xFFFFFFFF,
            reg(mu, "x10") & 0xFFFFFFFF, reg(mu, "x22"))


def collision_mode(lib, f6):
    """omp-contact's anti-griefing hook from 0xb2c050 in OMP: the mode for SetCollisionMode."""
    mu = machine(lib, field6=f6)
    mu.mem_write(STACK + 0x50, struct.pack("<I", 6))
    reg(mu, "x19", STACK)
    assert until(mu, 0xB2C050, {0xB2C054}) == 0xB2C054
    return reg(mu, "x1") & 0xFFFFFFFF


def asm_words():
    if not (shutil.which("llvm-mc") and shutil.which("ld.lld") and shutil.which("llvm-objcopy")):
        print("skip: llvm-mc / ld.lld / llvm-objcopy not installed")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        o, elf, binf = (os.path.join(tmp, n) for n in ("s.o", "s.elf", "s.bin"))
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
        subprocess.run(["ld.lld", "-Ttext=0x987ec0", *LINK, "-e", "cave_check5", "-o", elf, o], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", elf, binf], check=True)
        b = open(binf, "rb").read()
        return struct.unpack(f"<{len(b) // 4}I", b)


def main():
    dev = bytearray(gzip.open(DEVELIFIED).read())
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    words = asm_words()
    if words is not None:
        assert words == T.CAVE_V1, "cave words differ from tools/asm/rr3_omp_session.s"
        print("ok: v1 cave words = asm source")

    with tempfile.TemporaryDirectory() as tmp:
        src, c2, c3, out, outgz, back = (os.path.join(tmp, n) for n in
                                         ("dev.so", "c2.so", "c3.so", "out.so", "out.so.gz", "back.so"))
        open(src, "wb").write(dev)
        assert "develified" in run(TOOL, "check", src).stdout
        run(CONTACT, "patch", src, c2, "--version", "2")
        run(CONTACT, "patch", src, c3)
        for lib in (src, c2):
            assert "omp-contact@v3" in run(TOOL, "patch", lib, out, ok=False).stderr
        base = bytearray(open(c3, "rb").read())
        run(TOOL, "patch", c3, out)
        pat = bytearray(open(out, "rb").read())
        assert T.version_of(pat) == 1 and T.contents(pat) == "omp-session@v1"
        assert "patched v1" in run(TOOL, "check", out).stdout
        allowed = {a for a, *_ in T.SITES} | {T.CAVE + 4 * i for i in range(len(T.CAVE_V1))}
        changed = {i & ~3 for i in range(len(base)) if base[i] != pat[i]}
        assert changed <= allowed and len(base) == len(pat), sorted(hex(c) for c in changed - allowed)
        print(f"ok: refused without omp-contact@v3; v1 changes {len(changed)} words "
              "(6 sites, cave 0x987ec0..0x988000)")

        n = 0
        for others, f6 in itertools.product((0, 1, 2), range(8)):
            assert check5(dev, others, f6) == (others >= 1)
            assert check5(pat, others, f6) == (others >= 1 or bool(f6 & 4)), (others, f6)
            n += 1
        print(f"ok: check 5, {n} cases: v1 lets a phone start alone only with bit 2")

        n = 0
        for (gone, others), mode, omp_set, f6 in itertools.product(
                ((0, 0), (1, 1), (0, 1), (2, 3)), (0x18, 0xC), (1, 0), range(8)):
            want = 0x10046E4 if gone == others else 0x10046F4
            assert forfeit(dev, gone, others, mode, omp_set, f6) == want
            if session(mode, omp_set, f6):
                want = 0x100472C
            assert forfeit(pat, gone, others, mode, omp_set, f6) == want, (gone, others, mode, omp_set, f6)
            n += 1
        print(f"ok: forfeit walk, {n} cases: v1 skips the forfeit end and finish timer only in OMP with bit 2")

        n = 0
        for cut, col, before, omp_set, f6 in itertools.product((0, 1), (0, 1), (0, 1, 2), (1, 0), range(8)):
            assert mark(dev, cut, col, before, omp_set, f6) == (before, cut, col)
            want = 1 if (omp_set and f6 & 4 and (cut or not col)) else before
            assert mark(pat, cut, col, before, omp_set, f6) == (want, cut, col), (cut, col, before, omp_set, f6)
            n += 1
        print(f"ok: penalty mark, {n} cases: cut or off-track marks with bit 2, a collision alone never")

        NEW, KEPT = 0x102DC9C, 0x102DC84
        n = 0
        for lap_ms, best in ((60000, 61000), (62000, 61000), (60000, -1)):
            dev_stop = NEW if (lap_ms < best or best == -1) else KEPT
            for marked, mode, omp_set, f6, local in itertools.product(
                    (0, 1, 2), (0x18, 0xC), (1, 0), range(8), (True, False)):
                assert lap(dev, lap_ms, best, marked, mode, omp_set, f6, local) == (dev_stop, marked)
                if marked and local and session(mode, omp_set, f6):
                    want = (KEPT, 2 if marked == 1 else 0)
                else:
                    want = (dev_stop, marked)
                got = lap(pat, lap_ms, best, marked, mode, omp_set, f6, local)
                assert got == want, (lap_ms, best, marked, mode, omp_set, f6, local, got)
                n += 1
            for modeobj, pen in ((False, True), (True, False)):
                assert lap(pat, lap_ms, best, 1, 0x18, 1, 4, True, modeobj, pen) == (dev_stop, 1)
        # a penalised lap, the lap after it, then a clean lap: only the third can be the best
        m, seq = 1, []
        for lap_ms in (50000, 51000, 52000):
            stop, m = lap(pat, lap_ms, 61000, m, 0x18, 1, 4)
            seq.append((stop, m))
        assert seq == [(KEPT, 2), (KEPT, 0), (NEW, 0)], seq
        print(f"ok: best compare, {n} cases: a marked lap and the next never become car 0's best "
              "in a session run; mark 1 -> 2 -> 0")

        assert ctor(dev) == b"\x00\x00\xff\xff" and ctor(pat) == b"\x00" * 4
        print("ok: penalty object ctor clears +0x0..+0x3 (develified +0x0..+0x1)")

        for omp_set, f6 in itertools.product((1, 0), range(8)):
            stop, *_ = pay(dev, omp_set, f6)
            assert stop == 0xF2B600
            got = pay(pat, omp_set, f6)
            if omp_set and f6 & 4:
                assert got == (0xF2B678, 0, 0, 0x1234, 0x1F6D000), got
            else:
                assert got[:3] == (0xF2B600, 777, 888) and got[4] == GOT_OMP + 0x100, got   # x22 = the omp slot
        print("ok: payout: R$ and fame 0 only with bit 2, past both reward calls")

        for f6, want in ((0, 6), (1, 0), (2, 6), (3, 0), (4, 6), (5, 0), (6, 6), (7, 0)):
            assert collision_mode(pat, f6) == want, (f6, want)
        print("ok: with omp-contact@v3, the session bit alone leaves contact off")

        run(TOOL, "patch", c3, outgz)
        assert T.version_of(bytearray(gzip.open(outgz).read())) == 1
        bad = bytearray(base)
        struct.pack_into("<I", bad, 0xF2B5F0, 0)
        open(back, "wb").write(bad)
        assert "unexpected bytes" in run(TOOL, "check", back, ok=False).stderr
        run(TOOL, "patch", out, back, "--restore")
        assert open(back, "rb").read() == bytes(base)
        print("ok: gzip out, unexpected bytes refused, --restore gives the contact v3 lib back")
    print("all ok")


if __name__ == "__main__":
    main()
