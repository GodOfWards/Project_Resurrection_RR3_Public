#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_omp_contact.py v1.1 (the iOS port of
tools/rr3_omp_contact.py v2, `omp-contact@v2`, and v1, `omp-contact@v1`,
issue #471) on a synthetic file, then runs the game's own code around every
site in an arm64 emulator (unicorn), with the original words (read from the
i00 file, written below) and with each version. No game file needed.

- the tool: i00 bytes read as original; patching gives 'omp-contact@v2'
  (`--version 1`: '@v1'); patching again is fine; v1 -> v2 and v2 -> v1
  leave no byte of the other; --restore gives the original bytes back from
  either; a file with one site overwritten is refused; the hooks reach the
  cave's entries; the cave is inside the tool's slot; the embedded code of
  both versions is what the asm file builds (when llvm-mc, ld.lld and
  llvm-objcopy are installed);
- v2, the anti-griefing tick's choice (0x10049eefc..0x10049ef88, with
  SetCollisionMode 0x10094a358 and 0x100614b38 stubbed), 64 cases (lagging
  flag w25 0/1 x car in the ghost map or not x enable_opp_penalty_ghost
  0/1 x its check 0/1 x game mode 0x18 or 0x17 x field 6 = 0 or 1): i00
  sets mode 4 or [x19+0x50] (6); v2 the same but 0 instead of 6 when the
  mode is OMP and field 6 is set; both go back to 0x10049ed94 with the
  same registers but x8..x11; the cave alone with omp NULL keeps 6;
- pair loop (0x100097f34..0x100098000) over 43 cars with the pair check
  0x10098a61c stubbed: i00 calls it only for pairs of two local cars; v1
  for every pair of cars whose +0x6e6 (collision mode allows contact) is
  set, network cars included; cars with +0x6e6 = 0 stay out in both;
- pair check head (0x10098a61c..0x10098a6a8, epilogue 0x10098ab5c..) with
  0x100672c2c stubbed (returns 0), 64 cases (each car local or network x
  game mode OMP 0x18 or not (0x17) x omp set or NULL x field 6 = 0 or 1 x
  car B's +0x6a4 low or high): i00 goes on only for two local cars; v1 also
  for exactly one network car in OMP mode with omp set and field 6 not 0;
  skips return with callee-saved registers and sp as at the call; a pair
  that goes on reaches 0x10098a6a8 with the same registers (but w8/w9) as
  i00's run for two local cars;
- impulse force scale (0x10098bb0c..0x10098bb78 with the getter
  0x100459298), 64 cases (car B's +0x698 0/1, car A's +0x698 0/1, each car
  local or network, game mode 0x18 or 0x17, [[x0]+0x47b0] 0 or set): i00
  scales the 1000 impulse to 45% (omp+0x3d0 = 45) when B's +0x698 or A's
  +0x698 is set in OMP mode; v1 also when either car is network-controlled;
  v2 (x field 6 = 0 or 1) also when field 6 is set; never outside OMP mode;
  [[x0]+0x47b0] set keeps the factor 1.0 as in i00.
It does not show how a pushed remote car moves afterwards, or that the
phone gets field 6 in a real race; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_omp_contact_test.py (needs unicorn)
"""
import itertools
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
import rr3_ios_omp_contact as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_omp_contact.s")

# the game's words (i00), address -> code
GAME_CODE = {
    0x100097F34: bytes.fromhex(                 # race update pair loop (Android 0xb157e0..)
        "170080d23800805205000014f706009118070091ffae00f1a005005488fa63f9"
        "087977f809615b3929ff0737ffa600f1e8feff5408995b39a8fe0736f90318aa"
        "04000014390700913faf00f100feff5488fa63f9027979f849605b3949ff0737"
        "49985b393f050071e1feff54017977f828d040b949d040b90801096b0855885a"
        "1f6d177108feff5428d440b949d440b90801096b0855885a1f6d177148fdff54"
        "28d840b949d840b90801096b0855885a1f6d177188fcff54204441f9e30313aa"
        "e40315aa89c92394dfffff17"),
    0x10098A61C: bytes.fromhex(                 # pair check head (Android 0x1595e98)
        "489c46b9299c46b91f01096b412a0054fa67bba9f85f01a9f65702a9f44f03a9"
        "fd7b04a9fd030191f60304aaf50303aaf30302aaf40301aaf70300aa080040f9"
        "003540f973a1f397c027003788625b398827003768625b394827003768a646b9"
        "1f451f718b00005488a646b91f411f718c260054e90240f9c8d380522800a072"
        "286968381f050071c1250054"),
    0x10098AB5C: bytes.fromhex(                 # pair check epilogue
        "fd7b44a9f44f43a9f65742a9f85f41a9fa67c5a8c0035fd6"),
    0x10098BB0C: bytes.fromhex(                 # impulse, OMP force scale (Android 0x1597600..)
        "c002221e0009201e1600381e17000014284601d008813991080140f909eb9f52"
        "086969b808102e1e1f610071e101005468625a398800003788625a391f050071"
        "41010054080040f908d963f9a8fdffb5284601b008c13391000140f9cc35eb97"
        "0840201ee7ffff17df060071"),
    0x100459298: bytes.fromhex(                 # omp+0x3d0 * 0.01 (Android 0xf7f978)
        "00d043bd00d8215e48e19a526884a7720101271e0008211ec0035fd6"),
    0x10049EEFC: bytes.fromhex(                 # anti-griefing tick, mode choice (Android 0xb2bfe0..)
        "880340f908754f391f05007181000054e00318aa0ad70594a0020035ea0240f9"
        "ca0100b4a9a644b9e80317aa4b1d40b97f01096beba79f1a08b18a9a4a596bf8"
        "6affffb51f0117eb800000540a1d40b93f010a6b4a000054e80317aa1f0117eb"
        "e8079f1a0801192aa8000036e00315aa81008052faac129488ffff17615240b9"
        "e00315aaf6ac129484ffff17"),
}
LOOP, LOOP_END = 0x100097F34, 0x100098000
PAIR_FN, PAIR_ON, PAIR_IS_FAST = 0x10098A61C, 0x10098A6A8, 0x100672C2C
IMP_START, IMP_END = 0x10098BB1C, 0x10098BB74
TICK, TICK_NEXT, SET_MODE, PEN_GHOST = 0x10049EEFC, 0x10049ED94, 0x10094A358, 0x100614B38
GAMEPTR, OMPPTR = 0x103251E60, 0x103250CF0
STOP = 0x100AF0000
HEAP, STK = 0x50000000, 0x60000000
GAME, OMP, OBJ, CARS = HEAP, HEAP + 0x20000, HEAP + 0x80000, HEAP + 0x30000
CAR_SIZE = 0x1000

for a, old in T.ORIGINAL.items():
    if a == T.CAVE:
        continue
    base = max(k for k in GAME_CODE if k <= a)
    assert GAME_CODE[base][a - base:a - base + 4] == old, hex(a)


def x(mu, i):
    return mu.reg_read(getattr(R, f"UC_ARM64_REG_X{i}"))


def setx(mu, i, v):
    mu.reg_write(getattr(R, f"UC_ARM64_REG_X{i}"), v & 0xFFFFFFFFFFFFFFFF)


def emu(version):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(R.UC_ARM64_REG_CPACR_EL1, 3 << 20)          # floating point on
    pages = sorted({a & ~0xFFFF for a in GAME_CODE} | {T.CAVE & ~0xFFFF, PAIR_IS_FAST & ~0xFFFF, STOP & ~0xFFFF,
                                                       GAMEPTR & ~0xFFFF, SET_MODE & ~0xFFFF, PEN_GHOST & ~0xFFFF})
    for page in pages:
        if not any(p < page < p + 0x20000 for p in pages):
            mu.mem_map(page, 0x20000)
    mu.mem_map(HEAP, 0x100000)
    mu.mem_map(STK - 0x10000, 0x20000)
    for a, w in GAME_CODE.items():
        mu.mem_write(a, w)
    mu.mem_write(PAIR_IS_FAST, bytes.fromhex("00008052c0035fd6"))   # mov w0,#0; ret
    for a, w in T.image(version).items():
        mu.mem_write(a, w)
    mu.mem_write(GAMEPTR, struct.pack("<Q", GAME))
    mu.mem_write(OBJ, struct.pack("<Q", OBJ + 0x100))       # [x0] -> object
    mu.mem_write(OBJ + 0x100 + 0x68, struct.pack("<Q", 0))  # [[x0]+0x68] for 0x100672c2c
    mu.mem_write(OBJ + 0x100 + 0x1069E, b"\x01")            # pair check: [[x0]+0x1069e] == 1
    mu.mem_write(OMP + 0x3D0, struct.pack("<I", 45))
    mu.hook_add(UC_HOOK_CODE, lambda m, *_: m.emu_stop(), begin=STOP, end=STOP)
    return mu


def run(mu, start, until):
    mu.reg_write(R.UC_ARM64_REG_SP, STK)
    mu.reg_write(R.UC_ARM64_REG_LR, STOP)
    mu.emu_start(start, until, count=100000)
    return mu.reg_read(R.UC_ARM64_REG_PC)


def set_world(mu, mode, omp, field6):
    mu.mem_write(GAME + 0xFF58, struct.pack("<I", mode))
    mu.mem_write(OMPPTR, struct.pack("<Q", OMP if omp else 0))
    mu.mem_write(OMP + 0x41C, struct.pack("<I", field6))


def car(i):
    return CARS + i * CAR_SIZE


def asm_build(tmp, v1):
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if not all(tools):
        return None
    o, e, bn = (os.path.join(tmp, n) for n in ("c.o", "c.elf", "c.bin"))
    subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj"] + (["--defsym", "V1=1"] if v1 else [])
                   + [ASM, "-o", o], check=True)
    syms = (["--defsym=PAIR_GO=0x10098a678", "--defsym=PAIR_SKIP=0x10098ab5c", "-e", "pair_check"] if v1 else
            ["--defsym=MODE_BACK=0x10049ef7c", "-e", "cave_mode"])
    subprocess.run([tools[1], "-Ttext=0x102b4fc00", "--defsym=SCALE=0x10098bb50", "--defsym=NO_SCALE=0x10098bb74",
                    "--defsym=GAME_PTR=0x103251e60", "--defsym=OMP_PTR=0x103250cf0"] + syms + ["-o", e, o],
                   check=True)
    subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
    return open(bn, "rb").read()


def tool_test():
    d0 = u.round_trip(T, u.args(), "omp-contact@v2")
    u.round_trip(T, u.args(version=1), "omp-contact@v1")
    u.foreign(T)
    # v1 -> v2 -> v1 -> i00: each step leaves exactly that version's bytes
    d = bytearray(d0)
    for v in (1, 2, 1, 2):
        c.patch(T, d, ["omp-contact"], u.args(version=v))
        assert T.version_of(d) == v and c.contents(T, d) == f"omp-contact@v{v}"
    c.patch(T, d, ["omp-contact"], u.args(), restore=True)
    assert d == d0 and T.version_of(d) == 0
    # hooks reach the entries; the cave fits the slot
    for v, hooks in ((1, ((T.PAIR, T.V1_PAIR_CHECK), (T.SCALE, T.V1_FORCE))),
                     (2, ((T.MODE, T.V2_MODE), (T.SCALE, T.V2_FORCE)))):
        img = T.image(v)
        for site, entry in hooks:
            w = struct.unpack("<I", img[site])[0]
            assert w >> 26 == 0x05 and site + ((w & 0x3FFFFFF) << 2) == entry, (v, hex(site))
    assert T.image(2)[T.LOOP_A] == T.ORIGINAL[T.LOOP_A] and T.image(2)[T.PAIR] == T.ORIGINAL[T.PAIR]
    assert T.CAVE == 0x102B4FC00 and T.CAVE + T.CAVE_LEN <= T.CAVE_END == 0x102B4FC80
    # the asm source builds to the embedded words
    with tempfile.TemporaryDirectory() as tmp:
        built = asm_build(tmp, False)
        if built is None:
            print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
        else:
            assert built == T.CODE_V2, "asm != embedded v2 code"
            assert asm_build(tmp, True) == T.CODE_V1, "asm (V1) != embedded v1 code"
    print("  tool: round trips v2/v1, v1 <-> v2 <-> i00, foreign bytes refused, hooks -> cave entries, "
          "asm = embedded code")


TICK_REGS = [0, 1] + list(range(12, 30))


def tick_case(version, lag, in_map, pen_flag, pen_check, mode, field6, omp=True, start=TICK):
    mu = emu(version)
    set_world(mu, mode, omp, field6)
    rule, carp, player, root = OBJ + 0x2000, car(3), OBJ + 0x3000, OBJ + 0x4000
    mu.mem_write(rule + 0x50, struct.pack("<I", 6))
    mu.mem_write(carp + 0x4A4, struct.pack("<I", 5))          # the car's player id
    mu.mem_write(OMP + 0x3DD, bytes([pen_flag]))
    head = rule + 0x28                                        # x23: the ghost map's end node
    mu.mem_write(head, struct.pack("<Q", root if in_map else 0))
    mu.mem_write(root, struct.pack("<QQ", 0, 0))
    mu.mem_write(root + 0x1C, struct.pack("<I", 5))
    mu.mem_write(SET_MODE, bytes.fromhex("c0035fd6"))         # ret (w1 is read by the hook)
    mu.mem_write(PEN_GHOST, struct.pack("<I", 0x52800000 | (pen_check << 5)) + bytes.fromhex("c0035fd6"))
    got = []

    def hook(m, addr, size, _):
        got.append((x(m, 0), x(m, 1) & 0xFFFFFFFF))
    mu.hook_add(UC_HOOK_CODE, hook, begin=SET_MODE, end=SET_MODE)
    for i in TICK_REGS:
        setx(mu, i, 0x2000 + i)
    setx(mu, 19, rule)
    setx(mu, 21, carp)
    setx(mu, 23, head)
    setx(mu, 24, player)
    setx(mu, 25, lag)
    setx(mu, 28, OMPPTR)
    mu.reg_write(R.UC_ARM64_REG_SP, STK)
    mu.emu_start(start, TICK_NEXT, count=10000)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == TICK_NEXT
    assert len(got) == 1 and got[0][0] == carp
    return got[0][1], [x(mu, i) for i in range(12, 30)] + [mu.reg_read(R.UC_ARM64_REG_SP)]


def tick_test():
    n = 0
    for lag, in_map, pen_flag, pen_check, mode, field6 in itertools.product((0, 1), (0, 1), (0, 1), (0, 1),
                                                                           (0x18, 0x17), (0, 1)):
        ref, ref_regs = tick_case(0, lag, in_map, pen_flag, pen_check, mode, field6)
        ghost = lag or in_map or (pen_flag and pen_check)
        assert ref == (4 if ghost else 6), (lag, in_map, pen_flag, pen_check, ref)
        for v in (1, 2):
            got, regs = tick_case(v, lag, in_map, pen_flag, pen_check, mode, field6)
            want = 0 if v == 2 and not ghost and mode == 0x18 and field6 else ref
            assert got == want, (v, lag, in_map, pen_flag, pen_check, hex(mode), field6, got)
            assert regs == ref_regs, "registers but x8..x11 as i00"
            n += got == 0
    # the cave alone, omp NULL: i00's mode
    assert tick_case(2, 0, 0, 0, 0, 0x18, 1, omp=False, start=T.MODE)[0] == 6
    assert tick_case(2, 0, 0, 0, 0, 0x18, 1, omp=True, start=T.MODE)[0] == 0
    assert n == 3                       # not lagging, not in the map, no penalty ghost
    print("  anti-griefing tick: 64 cases x i00/v1/v2 as expected (v2: mode 0 only on the normal path, "
          "OMP, field 6 set)")


def loop_test():
    net = {0: 0, 1: 1, 2: 1, 3: 0, 5: 0, 7: 1}               # index -> network-controlled; others +0x6e6 = 0
    for patched in (False, True):
        mu = emu(1 if patched else 0)
        lst = HEAP + 0x28000
        mu.mem_write(GAME + 0x47F0, struct.pack("<Q", lst))
        for i in range(43):
            mu.mem_write(lst + 8 * i, struct.pack("<Q", car(i)))
            mu.mem_write(car(i) + 0x6D8, bytes([net.get(i, 0)]))
            mu.mem_write(car(i) + 0x6E6, bytes([1 if i in net else 0]))
            mu.mem_write(car(i) + 0xD0, struct.pack("<III", 100, 200, 300))
        seen = []

        def hook(m, addr, size, _):
            if addr == PAIR_FN:
                seen.append((x(m, 1), x(m, 2)))
                m.reg_write(R.UC_ARM64_REG_PC, m.reg_read(R.UC_ARM64_REG_LR))
        mu.hook_add(UC_HOOK_CODE, hook, begin=PAIR_FN, end=PAIR_FN)
        setx(mu, 20, GAME)
        assert run(mu, LOOP, LOOP_END) == LOOP_END
        idx = [i for i in sorted(net)]
        want = [(car(a), car(b)) for a, b in itertools.combinations(idx, 2)
                if patched or not (net[a] or net[b])]
        assert seen == want, (patched, [((a - CARS) // CAR_SIZE, (b - CARS) // CAR_SIZE) for a, b in seen])
    print("  pair loop: i00 only the 3 pairs of local cars, v1 all 15 contact-mode pairs")


SAVED = list(range(19, 30))


def pair_case(patched, net_a, net_b, mode, omp, field6, high):
    mu = emu(1 if patched else 0)
    set_world(mu, mode, omp, field6)
    a, b = car(0), car(1)
    for k, (cr, n) in enumerate(((a, net_a), (b, net_b))):
        mu.mem_write(cr + 0x69C, struct.pack("<I", 7))
        mu.mem_write(cr + 0x6D8, bytes([n]))
        mu.mem_write(cr + 0x6A4, struct.pack("<I", 0x7D1 if high else 0))
    setx(mu, 0, OBJ)
    setx(mu, 1, a)
    setx(mu, 2, b)
    setx(mu, 3, 0x33)
    setx(mu, 4, 0x44)
    for i in SAVED:
        setx(mu, i, 0x1000 + i)
    end = run(mu, PAIR_FN, PAIR_ON)
    regs = [x(mu, i) for i in SAVED] + [mu.reg_read(R.UC_ARM64_REG_SP)]
    return end, regs, [x(mu, i) for i in list(range(0, 8)) + list(range(10, 30))]


def pair_test():
    n_on = 0
    ref_on = pair_case(False, 0, 0, 0x18, True, 1, False)
    assert ref_on[0] == PAIR_ON
    for net_a, net_b, mode, omp, field6, high in itertools.product((0, 1), (0, 1), (0x18, 0x17), (True, False),
                                                                    (0, 1), (False, True)):
        for patched in (False, True):
            end, regs, live = pair_case(patched, net_a, net_b, mode, omp, field6, high)
            on = not net_a and not net_b
            if patched and net_a != net_b and mode == 0x18 and omp and field6:
                on = True
            # car B's +0x6a4 > 2000 with car A's > 2000: i00's own check after GO skips
            want = PAIR_ON if on and not high else STOP
            assert end == want, (patched, net_a, net_b, hex(mode), omp, field6, high, hex(end))
            if end == STOP:
                assert regs == [0x1000 + i for i in SAVED] + [STK], "skip restores the frame"
            else:
                n_on += patched and (net_a or net_b)
                assert live == ref_on[2], "go on: same registers as two local cars (but w8/w9)"
    assert n_on == 2
    for net_a, net_b, field6 in itertools.product((0, 1), (0, 1), (0, 1)):  # v2 leaves it as i00
        assert pair_case(False, net_a, net_b, 0x18, True, field6, False)[0] == \
            (PAIR_ON if not net_a and not net_b else STOP)
    print("  pair check: 64 cases x i00/v1 as expected")


def scale_case(version, b698, a698, net_a, net_b, mode, fixed, field6=0):
    mu = emu(version)
    set_world(mu, mode, True, field6)
    a, b = car(0), car(1)                                    # x20 = A, x19 = B
    mu.mem_write(a + 0x698, bytes([a698]))
    mu.mem_write(b + 0x698, bytes([b698]))
    mu.mem_write(a + 0x6D8, bytes([net_a]))
    mu.mem_write(b + 0x6D8, bytes([net_b]))
    mu.mem_write(OBJ + 0x100 + 0x47B0, struct.pack("<Q", 1 if fixed else 0))
    setx(mu, 0, OBJ)
    setx(mu, 19, b)
    setx(mu, 20, a)
    setx(mu, 22, 1000)
    assert run(mu, IMP_START, IMP_END) == IMP_END
    return x(mu, 22) & 0xFFFFFFFF


def scale_test():
    for b698, a698, net_a, net_b, mode, fixed, field6 in itertools.product((0, 1), (0, 1), (0, 1), (0, 1),
                                                                           (0x18, 0x17), (False, True), (0, 1)):
        for v in (0, 1, 2):
            got = scale_case(v, b698, a698, net_a, net_b, mode, fixed, field6)
            scale = mode == 0x18 and (b698 or a698 or (v == 1 and (net_a or net_b)) or (v == 2 and field6))
            want = 1000 if not scale or fixed else got
            assert got == want and (not scale or fixed or 440 <= got <= 450), \
                (v, b698, a698, net_a, net_b, hex(mode), fixed, field6, got)
    print(f"  force scale: 128 cases x i00/v1/v2 as expected (1000 at 45%: "
          f"{scale_case(2, 0, 0, 0, 0, 0x18, False, 1)})")


def main():
    tool_test()
    tick_test()
    loop_test()
    pair_test()
    scale_test()
    print("rr3_ios_omp_contact_test: OK")


if __name__ == "__main__":
    main()
