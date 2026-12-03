#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_omp_classpos.py (the iOS port of
tools/rr3_omp_classpos.py v1, `omp-classpos@v1`, issue #831) on a synthetic
file, then runs the game's own code at the site in an arm64 emulator
(unicorn), with the original words (read from the i00 file, written below)
and with the patch. No game file needed.

- the tool: i00 bytes read as original; patching gives 'omp-classpos@v1';
  patching again is fine; --restore gives the original bytes back; a file
  with a site overwritten is refused; the hook reaches the cave; the cave
  is inside the tool's slot; the embedded code is what the asm file builds
  with the tool's CLASS_FIELD (when llvm-mc, ld.lld and llvm-objcopy are
  installed);
- emulator: runs the ranking's own HUD call block 0x1004926ec..0x100492700
  (Android 0x1017b18..0x1017b30) with a made-up game, rule set, order array
  and MP roster, up to the HUD setter 0x10040baa0 (stopped there). The
  slot -> car lookup 0x100610398 is answered from a table, and it
  scrambles x1..x18 like a real call. Checked each time: the setter gets
  the same HUD, car and count, the expected position, returns to
  0x100492704, with sp and x19..x29 unchanged.
  - i00: always rank + 1;
  - patched, not OMP (mode 5), classes set: rank + 1;
  - patched, OMP, no OnlineComm / no mp: rank + 1;
  - patched, OMP, every class 0: rank + 1;
  - patched, OMP, two classes: the position in the player's class, also
    for rank 0 and when the player's class has no car ahead;
  - empty slots (byte +0x1c4 = 0) are not looked up; unmapped slots (-1),
    car indexes >= the car count or >= 43 are ignored (those cars count as
    class 0);
  - the class is read from CLASS_FIELD only (a value in the other
    candidate field changes nothing);
  - a full 43-slot roster with 40 cars.
It does not show a HUD; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_omp_classpos_test.py (needs unicorn)
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_omp_classpos as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_omp_classpos.s")

# i00's ranking block (Android 0x1017b18..0x1017b34): x8 = car index, x0 = HUD.
BLOCK = 0x1004926EC
BLOCK_CODE = bytes.fromhex("690640f929f563f90125379b631a40b982060011e8e4fd9794060091")
BACK = 0x100492704
assert BLOCK_CODE[T.HOOK - BLOCK:T.HOOK - BLOCK + 4] == T.SITES[0][1]

GAME, OC, MP, R, CARS, HUD, STACK = (0x20000000, 0x20100000, 0x20200000, 0x20300000, 0x20400000,
                                     0x20500000, 0x20600000)
OTHER_FIELD = 0x2E0 if T.CLASS_FIELD == 0x2E4 else 0x2E4
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731


def race(patched, order, rank, slots, mode=0x18, oc=True, mp=True):
    """order: car index per rank; slots: {slot: (used, car index, class,
    other field)}. Returns what the HUD setter got."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for page in (BLOCK & ~0xFFFF, T.CAVE & ~0xFFFF, T.SETPOS & ~0xFFFF, T.LOOKUP & ~0xFFFF,
                 T.GAMEPTR & ~0xFFFF):
        mu.mem_map(page, 0x10000)
    mu.mem_write(BLOCK, BLOCK_CODE)
    if patched:
        for a, _, new in T.SITES:
            mu.mem_write(a, new)
    mu.mem_map(GAME, 0x20000)
    for base in (OC, MP, R, CARS, HUD, STACK):
        mu.mem_map(base, 0x10000)
    mu.mem_write(T.GAMEPTR, struct.pack("<Q", GAME))
    mu.mem_write(GAME + 0xFF58, struct.pack("<I", mode))
    mu.mem_write(GAME + 0x47A0, struct.pack("<Q", OC if oc else 0))
    mu.mem_write(GAME + 0x47E8, struct.pack("<Q", CARS))
    mu.mem_write(OC + 0x188, struct.pack("<Q", MP if mp else 0))
    n = len(order)
    mu.mem_write(R + 0x8, struct.pack("<Q", GAME))
    mu.mem_write(R + 0x18, struct.pack("<i", n))
    for s, (used, _ci, cls, other) in slots.items():
        slot = MP + 0x158 + s * 0x308
        mu.mem_write(slot + 0x1C4, bytes([used]))
        mu.mem_write(slot + T.CLASS_FIELD, struct.pack("<I", cls))
        mu.mem_write(slot + OTHER_FIELD, struct.pack("<I", other))

    sp = STACK + 0x9000
    order_at = sp + 0x224                             # as the iOS ranking keeps it
    mu.mem_write(order_at, struct.pack(f"<{n}i", *order))
    mu.reg_write(A.UC_ARM64_REG_SP, sp)
    saved = {i: 0x5A5A0000 + i for i in range(22, 30)}
    saved[23] = 0xAB0                                 # the ranking's car size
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
    mu.emu_start(BLOCK, 0, count=20000)
    assert "pos" in got, "the HUD setter was not reached"
    assert got["hud"] == HUD and got["car"] == CARS + order[rank] * 0xAB0, got
    assert got["n"] == n and got["ret"] == BACK and got["sp"] == sp, got
    want = {**saved, 19: R, 20: rank, 21: order_at}
    assert got["regs"] == want, (got["regs"], want)
    return got


def tool_test():
    u.round_trip(T, u.args(), "omp-classpos@v1")
    u.foreign(T)
    w = struct.unpack("<I", T.SITES[0][2])[0]
    assert w >> 26 == 0x25 and T.HOOK + ((w & 0x3FFFFFF) << 2) == T.CAVE
    assert T.CAVE == 0x102B51D00 and T.CAVE + len(T.CODE) <= T.CAVE_END == 0x102B52000
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        with tempfile.TemporaryDirectory() as tmp:
            o, e, bn = (os.path.join(tmp, n) for n in ("c.o", "c.elf", "c.bin"))
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj",
                            f"--defsym=CLASS_FIELD={T.CLASS_FIELD:#x}", ASM, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}", f"--defsym=SETPOS={T.SETPOS:#x}",
                            f"--defsym=LOOKUP={T.LOOKUP:#x}", f"--defsym=GAME_PTR={T.GAMEPTR:#x}",
                            "-e", "classpos", "-o", e, o], check=True)
            subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
            assert open(bn, "rb").read() == T.CODE, "asm != embedded code"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
    print("  tool: round trip, foreign bytes refused, hook -> cave, asm = embedded code")


def emu_test():
    # 6 cars. Overall order (car index by rank): 3 0 5 1 4 2.
    # Classes: cars 3, 1, 2 -> class 1; cars 0, 5, 4 -> class 2.
    order = [3, 0, 5, 1, 4, 2]
    car_class = {3: 1, 1: 1, 2: 1, 0: 2, 5: 2, 4: 2}
    two = {s: (1, (s + 2) % 6, car_class[(s + 2) % 6], 7) for s in range(6)}   # slot != car index
    zero = {s: (1, (s + 2) % 6, 0, 7) for s in range(6)}
    want_two = {0: 1, 1: 1, 2: 2, 3: 2, 4: 3, 5: 3}
    for rank in range(6):
        assert race(False, order, rank, two)["pos"] == rank + 1
        assert race(True, order, rank, two)["pos"] == want_two[rank], rank
        assert race(True, order, rank, two, mode=5)["pos"] == rank + 1      # career
        assert race(True, order, rank, two, oc=False)["pos"] == rank + 1
        assert race(True, order, rank, two, mp=False)["pos"] == rank + 1
        assert race(True, order, rank, zero)["pos"] == rank + 1             # no classes
    g = race(True, order, 4, two)
    assert sorted(g["looked"]) == list(range(6)), g["looked"]

    odd = dict(two)
    odd[10] = (0, 4, 1, 0)        # empty slot naming car 4 as class 1: ignored
    odd[11] = (1, -1, 1, 0)       # not in the map
    odd[12] = (1, 6, 1, 0)        # car index == car count
    odd[13] = (1, 50, 1, 0)       # car index >= 43
    g = race(True, order, 4, odd)
    assert g["pos"] == 3 and 10 not in g["looked"], g
    part = {s: v for s, v in two.items() if v[1] not in (0, 5)}
    assert race(True, order, 4, part)["pos"] == 1          # cars 0, 5 have no slot: class 0
    part = {s: v for s, v in two.items() if v[1] in (3, 1)}
    assert race(True, order, 4, part)["pos"] == 3          # own car class 0, with 0 and 5
    other = {s: (1, (s + 2) % 6, 0, car_class[(s + 2) % 6]) for s in range(6)}
    for rank in range(6):
        assert race(True, order, rank, other)["pos"] == rank + 1

    order = list(range(39, -1, -1))
    full = {s: (1, s if s < 40 else -1, 1 + s % 2, 0) for s in range(43)}
    for rank in (0, 1, 20, 39):
        cl = 1 + order[rank] % 2
        ahead = sum(1 for k in range(rank) if 1 + order[k] % 2 == cl)
        assert race(True, order, rank, full)["pos"] == ahead + 1, rank
    print("  ranking block + cave: i00 rank + 1; patched: class position in OMP, overall otherwise")


def main():
    tool_test()
    emu_test()
    print("rr3_ios_omp_classpos_test: OK")


if __name__ == "__main__":
    main()
