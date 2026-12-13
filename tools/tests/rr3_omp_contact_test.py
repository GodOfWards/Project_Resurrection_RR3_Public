#!/usr/bin/env python3
"""Checks tools/rr3_omp_contact.py on the develified library (issue #471):
- develified reads as develified, `contents()` gives '';
- the v3 cave words match tools/asm/rr3_omp_contact.s when llvm-mc and
  ld.lld are installed (skipped otherwise);
- `patch` (v3, default) changes only 0xb2c050, 0x1597624 and the cave
  0xfed000..0xfed080; `contents()` gives omp-contact@v3, `check` reads it;
- `--version 2` still writes v2 (omp-contact@v2); v3 differs from v2 only
  in cave words 14 and 26 (the two field 6 tests); v2 patched to v3 = v3;
- `--version 1` still writes v1 (omp-contact@v1, the 5 v1 sites); a v1 lib
  patched to v2 is the same as develified patched to v2 (v1's pair loop and
  pair check sites get their develified bytes back);
- emulator (unicorn):
  - mode from 0xb2c050 (anti-griefing tick, normal path), for every mix of
    game mode (OMP 0x18 or not), omp pointer (set or NULL) and StartMatch
    field 6 (every value 0..7: bit 0 contact, bit 1 slipstream, bit 2
    session room): develified and v1 pass the rule set's mode (6); v2
    passes 0 in OMP with omp set and field 6 != 0; v3 only with bit 0 set.
    Ends at 0xb2c054 with x19/x21 unchanged;
  - force scale from 0x1597624, every mix of +0x690 on each car, omp set
    and field 6 (0..7): develified scales (0x1597634) only with +0x690; v2
    also when omp is set and field 6 != 0; v3 only with bit 0;
  - v1's pair loop / pair check cases still hold for a v1 lib;
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte.
It does not make two phones collide; only a test in game does (#259).

Usage: python3 tools/tests/rr3_omp_contact_test.py (needs unicorn)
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
import rr3_omp_contact as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_omp_contact.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_omp_contact.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

GOT_GAME, GOT_OMP = 0x1F6D5D8, 0x1F6DAC0
GAME, OMP, CAR_A, CAR_B, STACK = 0x10000000, 0x10100000, 0x10200000, 0x10300000, 0x10400000
MODE = 0x10C78


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def machine(lib):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in (0xB15000, 0xB2C000, 0x1595000, 0x1597000, 0xFED000):
        mu.mem_map(base, 0x2000)
        mu.mem_write(base, bytes(lib[base:base + 0x2000]))
    mu.mem_map(0x1F6D000, 0x1000)                       # GOT page (values set by each case)
    for base in (GAME, OMP, CAR_A, CAR_B, STACK):
        mu.mem_map(base, 0x20000)
    return mu


def until(mu, start, stops):
    hit = []

    def hook(uc, addr, size, _):
        if addr in stops:
            hit.append(addr)
            uc.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(start, 0, count=200)
    assert len(hit) == 1, f"no stop reached from {start:#x}"
    return hit[0]


def car(mu, at, net, flag690=0, solid=1):
    mu.mem_write(at + 0x6CC, bytes([net]))
    mu.mem_write(at + 0x690, bytes([flag690]))
    mu.mem_write(at + 0x6DA, bytes([solid]))


def pair_loop(lib, site, net):
    """One car-flag check of the pair loop: True if the car goes on."""
    mu = machine(lib)
    car(mu, CAR_A, net)
    if site == 0xB15804:
        mu.reg_write(A.UC_ARM64_REG_X9, CAR_A)
        stop = until(mu, site, {0xB157EC, 0xB1580C})
        return stop == 0xB1580C
    mu.reg_write(A.UC_ARM64_REG_X2, CAR_A)
    stop = until(mu, site, {0xB15848, 0xB1582C})
    return stop == 0xB15848


def switch(mu, mode, omp_set, field6):
    """Game mode, omp pointer and StartMatch field 6 (the server's switch)."""
    mu.mem_write(GOT_GAME, struct.pack("<Q", GOT_GAME + 0x100))   # GOT -> slot holding the game pointer
    mu.mem_write(GOT_GAME + 0x100, struct.pack("<Q", GAME))
    mu.mem_write(GOT_OMP, struct.pack("<Q", GOT_OMP + 0x100))
    mu.mem_write(GOT_OMP + 0x100, struct.pack("<Q", OMP if omp_set else 0))
    mu.mem_write(GAME + MODE, struct.pack("<I", mode))
    mu.mem_write(OMP + 0x41C, struct.pack("<I", field6))


def collision_mode(lib, mode, omp_set, field6):
    """Anti-griefing tick from 0xb2c050: the mode passed to SetCollisionMode."""
    mu = machine(lib)
    switch(mu, mode, omp_set, field6)
    rules = STACK                                     # the rule set, default mode 6 at +0x50
    mu.mem_write(rules + 0x50, struct.pack("<I", 6))
    mu.reg_write(A.UC_ARM64_REG_X19, rules)
    mu.reg_write(A.UC_ARM64_REG_X21, CAR_A)
    mu.reg_write(A.UC_ARM64_REG_X1, 0x77)
    assert until(mu, 0xB2C050, {0xB2C054}) == 0xB2C054
    assert mu.reg_read(A.UC_ARM64_REG_X19) == rules and mu.reg_read(A.UC_ARM64_REG_X21) == CAR_A
    return mu.reg_read(A.UC_ARM64_REG_X1) & 0xFFFFFFFF


def pair_check(lib, net_a, net_b, mode, omp_set, field6):
    """Pair check from 0x1595ee4: True if the pair goes on to the overlap test."""
    mu = machine(lib)
    car(mu, CAR_A, net_a)
    car(mu, CAR_B, net_b)
    switch(mu, mode, omp_set, field6)
    mu.reg_write(A.UC_ARM64_REG_X20, CAR_A)
    mu.reg_write(A.UC_ARM64_REG_X19, CAR_B)
    mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0x10000)
    stop = until(mu, 0x1595EE4, {0x1595F0C, 0x1595EF4})
    assert mu.reg_read(A.UC_ARM64_REG_X19) == CAR_B and mu.reg_read(A.UC_ARM64_REG_X20) == CAR_A
    return stop == 0x1595F0C


def force(lib, net_a, net_b, f_a, f_b, omp_set=0, field6=0):
    """Impulse from 0x1597624 (OMP mode only): True if the force scale is applied."""
    mu = machine(lib)
    car(mu, CAR_A, net_a, f_a)
    car(mu, CAR_B, net_b, f_b)
    switch(mu, 0x18, omp_set, field6)
    mu.reg_write(A.UC_ARM64_REG_X19, CAR_A)
    mu.reg_write(A.UC_ARM64_REG_X20, CAR_B)
    return until(mu, 0x1597624, {0x1597634, 0x1597664}) == 0x1597634


def asm_words():
    if not (shutil.which("llvm-mc") and shutil.which("ld.lld") and shutil.which("llvm-objcopy")):
        print("skip: llvm-mc / ld.lld / llvm-objcopy not installed")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        o, elf, binf = (os.path.join(tmp, n) for n in ("c.o", "c.elf", "c.bin"))
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
        subprocess.run(["ld.lld", "-Ttext=0xfed000", "--defsym=MODE_BACK=0xb2c054",
                        "--defsym=SCALE=0x1597634", "--defsym=NO_SCALE=0x1597664",
                        "--defsym=GOT_PAGE=0x1f6d000", "-e", "cave_mode", "-o", elf, o], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", elf, binf], check=True)
        b = open(binf, "rb").read()
        return struct.unpack(f"<{len(b) // 4}I", b)


def main():
    dev = bytearray(gzip.open(DEVELIFIED).read())
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    words = asm_words()
    if words is not None:
        assert words == T.CAVE_V3_CODE, "v3 cave words differ from tools/asm/rr3_omp_contact.s"
        print("ok: v3 cave words = asm source")

    with tempfile.TemporaryDirectory() as tmp:
        src, out, v1, v1v2, outgz, back, v2, v2v3 = (os.path.join(tmp, n) for n in (
            "dev.so", "out.so", "v1.so", "v1v2.so", "out.so.gz", "back.so", "v2.so", "v2v3.so"))
        open(src, "wb").write(dev)
        assert "develified" in run("check", src).stdout
        run("patch", src, out)
        p3 = bytearray(open(out, "rb").read())
        assert T.version_of(p3) == 3 and T.contents(p3) == "omp-contact@v3"
        assert "patched v3" in run("check", out).stdout
        allowed = {0xB2C050, 0x1597624} | {T.CAVE + 4 * i for i in range(32)}
        changed = {i & ~3 for i in range(len(dev)) if dev[i] != p3[i]}
        assert changed <= allowed and len(dev) == len(p3), sorted(hex(c) for c in changed - allowed)
        print(f"ok: v3 changes {len(changed)} words, at 0xb2c050, 0x1597624 and in 0xfed000..0xfed080")

        run("patch", src, v2, "--version", "2")
        pat = bytearray(open(v2, "rb").read())
        assert T.version_of(pat) == 2 and T.contents(pat) == "omp-contact@v2"
        assert "patched v2" in run("check", v2).stdout
        diff = {i & ~3 for i in range(len(dev)) if pat[i] != p3[i]}
        assert diff == {T.CAVE + 4 * T.V3_MODE_TEST, T.CAVE + 4 * T.V3_FORCE_TEST}, sorted(hex(c) for c in diff)
        run("patch", v2, v2v3)
        assert open(v2v3, "rb").read() == bytes(p3)
        print("ok: --version 2 writes v2; v3 = v2 but cave words 14 and 26; v2 patched to v3 = v3")

        run("patch", src, v1, "--version", "1")
        p1 = bytearray(open(v1, "rb").read())
        assert T.version_of(p1) == 1 and T.contents(p1) == "omp-contact@v1"
        assert "patched v1" in run("check", v1).stdout
        allowed1 = {a for a, *_ in T.SITES if a != 0xB2C050} | {T.CAVE + 4 * i for i in range(32)}
        changed1 = {i & ~3 for i in range(len(dev)) if dev[i] != p1[i]}
        assert changed1 <= allowed1, sorted(hex(c) for c in changed1 - allowed1)
        run("patch", v1, v1v2, "--version", "2")
        assert open(v1v2, "rb").read() == bytes(pat)
        print("ok: --version 1 writes v1; v1 patched to v2 = develified patched to v2")

        # collision mode at 0xb2c050
        n = 0
        for mode, omp_set, f6 in itertools.product((0x18, 0xC), (1, 0), range(8)):
            assert collision_mode(dev, mode, omp_set, f6) == 6
            assert collision_mode(p1, mode, omp_set, f6) == 6
            want = 0 if (mode == 0x18 and omp_set and f6) else 6
            assert collision_mode(pat, mode, omp_set, f6) == want, (mode, omp_set, f6)
            want = 0 if (mode == 0x18 and omp_set and f6 & 1) else 6
            assert collision_mode(p3, mode, omp_set, f6) == want, (mode, omp_set, f6)
            n += 1
        print(f"ok: collision mode, {n} cases: v2 gives 0 in OMP with any field 6 bit, v3 only with bit 0")

        # force scale matrix (OMP mode; +0x6cc no longer matters in v2)
        n = 0
        for na, nb, fa, fb, omp_set, f6 in itertools.product((0, 1), (0, 1), (0, 1), (0, 1), (0, 1), range(8)):
            assert force(dev, na, nb, fa, fb, omp_set, f6) == bool(fa or fb)
            if f6 < 2:
                assert force(p1, na, nb, fa, fb, omp_set, f6) == bool(fa or fb or na or nb)
            want = bool(fa or fb or (omp_set and f6))
            assert force(pat, na, nb, fa, fb, omp_set, f6) == want, (na, nb, fa, fb, omp_set, f6)
            want = bool(fa or fb or (omp_set and f6 & 1))
            assert force(p3, na, nb, fa, fb, omp_set, f6) == want, (na, nb, fa, fb, omp_set, f6)
            n += 1
        print(f"ok: force scale, {n} cases: v2 scales with +0x690 or any field 6 bit, v3 with bit 0")

        # v1 and v2 at the pair loop / pair check
        for site in (0xB15804, 0xB15824, 0xB15840):
            for lib in (dev, pat, p3):
                assert pair_loop(lib, site, 0) and not pair_loop(lib, site, 1)
            assert pair_loop(p1, site, 0) and pair_loop(p1, site, 1)
        for na, nb, mode, omp_set, f6 in itertools.product((0, 1), (0, 1), (0x18, 0xC), (1, 0), (0, 1)):
            for lib in (dev, pat, p3):
                assert pair_check(lib, na, nb, mode, omp_set, f6) == (not na and not nb)
            want = (not na and not nb) or (na != nb and mode == 0x18 and omp_set and f6 != 0)
            assert pair_check(p1, na, nb, mode, omp_set, f6) == want, (na, nb, mode, omp_set, f6)
        print("ok: pair loop / pair check: develified, v2 and v3 skip network cars, v1 as before")

        run("patch", src, outgz)
        assert T.version_of(bytearray(gzip.open(outgz).read())) == 3
        bad = bytearray(dev)
        struct.pack_into("<I", bad, 0xB2C050, 0)
        open(back, "wb").write(bad)
        assert "unexpected bytes" in run("check", back, ok=False).stderr
        for lib in (out, v1, v2):
            run("patch", lib, back, "--restore")
            assert open(back, "rb").read() == bytes(dev)
        print("ok: gzip out, unexpected bytes refused, --restore (from v1, v2 or v3) gives develified back")
    print("all ok")


if __name__ == "__main__":
    main()
