#!/usr/bin/env python3
"""Checks tools/rr3_omp_classpos.py on the develified library (issue #831):
- develified reads as develified, `contents()` gives '';
- the cave words match tools/asm/rr3_omp_classpos.s (assembled with the
  tool's CLASS_FIELD) when llvm-mc and ld.lld are installed (skipped
  otherwise);
- `patch` changes only the hook word 0x1017b30 and the cave
  0xfed4cc..0xfed5d0, `contents()` gives omp-classpos@v1, `check` reads it
  as patched;
- emulator (unicorn): runs the ranking's own HUD call block 0x1017b18..
  0x1017b30 with a made-up game, rule set, order array and MP roster, up to
  the HUD setter 0xf6fef8 (stopped there). The slot -> car lookup 0x12e7e4c
  is answered from a table, and it scrambles x1..x18 like a real call.
  Checked each time: the setter gets the same HUD, car and count, the
  expected position, returns to 0x1017b34, with sp and x19..x29 unchanged.
  - develified: always rank + 1;
  - patched, not OMP (mode 5), classes set: rank + 1;
  - patched, OMP, no OnlineComm / no mp: rank + 1;
  - patched, OMP, every class 0: rank + 1;
  - patched, OMP, two classes: the position in the player's class, also
    for rank 0 and when the player's class has no car ahead;
  - empty slots (byte +0x1c4 = 0) are not looked up and their class is
    ignored; unmapped slots (-1), car indexes >= the car count or >= 43
    are ignored (those cars count as class 0);
  - the class is read from CLASS_FIELD only (a value in the other
    candidate field changes nothing);
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte.
It does not show a HUD; only a test in game does (#259).

Usage: python3 tools/tests/rr3_omp_classpos_test.py (needs unicorn)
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
import rr3_omp_classpos as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_omp_classpos.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_omp_classpos.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

GAME, OC, MP, R, CARS, HUD, STACK, CELL = (
    0x20000000, 0x20100000, 0x20200000, 0x20300000, 0x20400000, 0x20500000, 0x20600000,
    0x20700000)
GOT_GAME = 0x1F6D5D8
START, BACK = 0x1017B18, 0x1017B34
OTHER_FIELD = 0x2E0 if T.CLASS_FIELD == 0x2E4 else 0x2E4
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def race(lib, order, rank, slots, mode=0x18, oc=True, mp=True, hud_count=None):
    """order: car index per rank; slots: {slot: (used, car index, class,
    other field)}. Returns what the HUD setter got."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in (0x1017000, 0xFED000, 0xF6F000, 0x12E7000, 0x1F6D000):
        mu.mem_map(base, 0x2000)
        mu.mem_write(base, bytes(lib[base:base + 0x2000]))
    mu.mem_map(GAME, 0x20000)
    for base in (OC, MP, R, CARS, HUD, STACK, CELL):
        mu.mem_map(base, 0x10000)
    mu.mem_write(GOT_GAME, struct.pack("<Q", CELL))
    mu.mem_write(CELL, struct.pack("<Q", GAME))
    mu.mem_write(GAME + 0x10C78, struct.pack("<I", mode))
    mu.mem_write(GAME + 0x54C0, struct.pack("<Q", OC if oc else 0))
    mu.mem_write(GAME + 0x5508, struct.pack("<Q", CARS))
    mu.mem_write(OC + 0x188, struct.pack("<Q", MP if mp else 0))
    n = len(order)
    mu.mem_write(R + 0x8, struct.pack("<Q", GAME))
    mu.mem_write(R + 0x18, struct.pack("<i", n))
    for s, (used, _ci, cls, other) in slots.items():
        slot = MP + 0x158 + s * 0x308
        mu.mem_write(slot + 0x1C4, bytes([used]))
        mu.mem_write(slot + T.CLASS_FIELD, struct.pack("<I", cls))
        mu.mem_write(slot + OTHER_FIELD, struct.pack("<I", other))

    # The caller's frame: order[] at x29-0xbc as in 0x10177e4.
    caller_fp = STACK + 0xC000
    order_at = caller_fp - 0xBC
    mu.mem_write(order_at, struct.pack(f"<{n}i", *order))
    sp = STACK + 0x9000
    mu.reg_write(A.UC_ARM64_REG_SP, sp)
    saved = {i: 0x5A5A0000 + i for i in range(22, 30)}
    saved[23] = 0xAA0                                 # the ranking's car size
    saved[29] = caller_fp
    for i, v in saved.items():
        mu.reg_write(X(i), v)
    mu.reg_write(X(19), R)
    mu.reg_write(X(20), rank)
    mu.reg_write(X(21), order_at)
    mu.reg_write(X(0), HUD)
    mu.reg_write(X(8), order[rank])
    mu.reg_write(X(30), 0xDEAD)

    got = {}

    def hook(mu, addr, size, _):
        if addr == T.LOOKUP:
            assert mu.reg_read(X(0)) == MP
            s, rem = divmod(mu.reg_read(X(1)) - MP - 0x158, 0x308)
            assert rem == 0 and 0 <= s < 43, hex(mu.reg_read(X(1)))
            assert slots.get(s, (0,))[0], f"empty slot {s} looked up"
            got.setdefault("looked", []).append(s)
            ci = slots[s][1]
            for i in range(1, 19):
                mu.reg_write(X(i), 0xBAD00000 + i)
            mu.reg_write(X(0), ci & 0xFFFFFFFF)
            mu.reg_write(A.UC_ARM64_REG_PC, mu.reg_read(X(30)))
        elif addr == T.SETPOS:
            got.update(hud=mu.reg_read(X(0)), car=mu.reg_read(X(1)),
                       pos=mu.reg_read(X(2)) & 0xFFFFFFFF, n=mu.reg_read(X(3)) & 0xFFFFFFFF,
                       ret=mu.reg_read(X(30)), sp=mu.reg_read(A.UC_ARM64_REG_SP),
                       regs={i: mu.reg_read(X(i)) for i in range(19, 30)})
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(START, 0, count=20000)
    assert "pos" in got, "the HUD setter was not reached"
    assert got["hud"] == HUD and got["car"] == CARS + order[rank] * 0xAA0, got
    assert got["n"] == n and got["ret"] == BACK and got["sp"] == sp, got
    want = {**saved, 19: R, 20: rank, 21: order_at}
    assert got["regs"] == want, (got["regs"], want)
    return got


def main():
    dev = bytes(T.load(DEVELIFIED))
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    if shutil.which("llvm-mc") and shutil.which("ld.lld"):
        with tempfile.TemporaryDirectory() as t:
            o, e = os.path.join(t, "c.o"), os.path.join(t, "c.elf")
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj",
                            f"--defsym=CLASS_FIELD={T.CLASS_FIELD:#x}", ASM, "-o", o], check=True)
            subprocess.run(["ld.lld", f"-Ttext={T.CAVE:#x}", f"--defsym=SETPOS={T.SETPOS:#x}",
                            f"--defsym=LOOKUP={T.LOOKUP:#x}", "--defsym=GOT_PAGE=0x1f6d000",
                            "-e", "classpos", "-o", e, o], check=True)
            elf = open(e, "rb").read()
            words = struct.pack(f"<{len(T.CAVE_V1)}I", *T.CAVE_V1)
            assert words in elf, "cave words differ from tools/asm/rr3_omp_classpos.s"
    else:
        print("llvm-mc / ld.lld not found: asm rebuild skipped")

    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, out)
        new = open(out, "rb").read()
        diff = [i for i in range(len(dev)) if dev[i] != new[i]] if len(dev) == len(new) else None
        allowed = set(range(T.HOOK, T.HOOK + 4)) | set(range(T.CAVE, T.CAVE_END))
        assert diff is not None and set(diff) <= allowed and len(diff) > 0, "changes outside the sites"
        assert T.version_of(new) == 1 and T.contents(new) == "omp-classpos@v1"
        assert "patched v1" in run("check", out).stdout

        # 6 cars. Overall order (car index by rank): 3 0 5 1 4 2.
        # Classes: cars 3, 1, 2 -> class 1; cars 0, 5, 4 -> class 2.
        order = [3, 0, 5, 1, 4, 2]
        car_class = {3: 1, 1: 1, 2: 1, 0: 2, 5: 2, 4: 2}
        # Slot s holds car (s + 2) % 6, so slot number != car index.
        two = {s: (1, (s + 2) % 6, car_class[(s + 2) % 6], 7) for s in range(6)}
        zero = {s: (1, (s + 2) % 6, 0, 7) for s in range(6)}
        want_two = {0: 1, 1: 1, 2: 2, 3: 2, 4: 3, 5: 3}

        for rank in range(6):
            assert race(dev, order, rank, two)["pos"] == rank + 1
            assert race(new, order, rank, two)["pos"] == want_two[rank], rank
            assert race(new, order, rank, two, mode=5)["pos"] == rank + 1      # career
            assert race(new, order, rank, two, oc=False)["pos"] == rank + 1
            assert race(new, order, rank, two, mp=False)["pos"] == rank + 1
            assert race(new, order, rank, zero)["pos"] == rank + 1             # no classes
        g = race(new, order, 4, two)
        assert sorted(g["looked"]) == list(range(6)), g["looked"]

        # Empty slots, unmapped slots and out-of-range car indexes: the
        # cars they would have classed stay class 0.
        odd = dict(two)
        odd[10] = (0, 4, 1, 0)        # empty slot naming car 4 as class 1: ignored
        odd[11] = (1, -1, 1, 0)       # not in the map
        odd[12] = (1, 6, 1, 0)        # car index == car count
        odd[13] = (1, 50, 1, 0)       # car index >= 43
        g = race(new, order, 4, odd)
        assert g["pos"] == 3 and 10 not in g["looked"], g
        # Cars 0 and 5 have no slot: class 0, so car 4 (class 2) is 1st in class.
        part = {s: v for s, v in two.items() if v[1] not in (0, 5)}
        assert race(new, order, 4, part)["pos"] == 1
        # The player's own car with no slot: class 0, counted with 0 and 5.
        part = {s: v for s, v in two.items() if v[1] in (3, 1)}
        assert race(new, order, 4, part)["pos"] == 3     # cars 0, 5 and 4 are class 0
        # Only CLASS_FIELD counts: classes in the other field change nothing.
        other = {s: (1, (s + 2) % 6, 0, car_class[(s + 2) % 6]) for s in range(6)}
        for rank in range(6):
            assert race(new, order, rank, other)["pos"] == rank + 1

        # A full 43-slot roster, all used, 40 cars, alternating classes.
        order = list(range(39, -1, -1))
        full = {s: (1, s if s < 40 else -1, 1 + s % 2, 0) for s in range(43)}
        for rank in (0, 1, 20, 39):
            c = 1 + order[rank] % 2
            ahead = sum(1 for k in range(rank) if 1 + order[k] % 2 == c)
            assert race(new, order, rank, full)["pos"] == ahead + 1, rank

        gz = os.path.join(t, "p.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == new
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.HOOK, 0xD503201F)
        badp = os.path.join(t, "bad.so")
        open(badp, "wb").write(bad)
        run("check", badp, ok=False)
        back = os.path.join(t, "back.so")
        run("patch", out, back, "--restore")
        assert open(back, "rb").read() == dev
    print("all checks passed")


if __name__ == "__main__":
    main()
