#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_omp_league.py (the iOS port of
tools/rr3_omp_league.py v3, `omp-league@v1`..`@v3`, issues #961, #1109) on
a synthetic file, then runs i00's own code at each site in an arm64
emulator (unicorn), with the original words (read from the i00 file,
written below) and with each version. No game file needed.

- the tool: i00 bytes read as original; each version gives
  'omp-league@vN'; v1 -> v2 -> v3 and back; --restore gives the original
  bytes back; a file with a site overwritten is refused; the caves are in
  the tool's slot; the embedded code is what the asm file builds (when
  llvm-mc, ld.lld and llvm-objcopy are installed);
- Race Now (0x1007c3284..0x1007c3290, Android 0x14ca1d0): mp+0x120 is 1
  in i00; with v1-v3 it is field 32 (the schedule's +0x1a8) for 1, 2, 3,
  else 1 (0, 4, -1, no schedule object);
- the current race (0x10044e550..0x10044e588, Android 0xf74268): i00
  gives (flag + league + t / period) % 3, every version (flag + 1 + ...);
- the car-list entry (0x100450d1c, Android 0xf76e18): i00 and v1 read
  mp+0x120; v2/v3 take field 32 when 1..3 (and store it in mp+0x120),
  else mp+0x120; x8 (mp) is kept;
- the invite handler (0x100452ef8..0x100452f04, Android 0xf790e8): v3
  calls SyncData (stub) once with x0 = the schedule, w1 = 1, sp
  16-aligned, then x8 = 0x103287000 and x0 = the handler's object as in
  i00, x19..x29 and sp unchanged; i00, v1, v2: no call.
It does not race; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_omp_league_test.py (needs unicorn)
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
import rr3_ios_omp_league as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_omp_league.s")
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731
SP = A.UC_ARM64_REG_SP
PC = A.UC_ARM64_REG_PC

# i00's code at the sites (read from the i00 file).
RACE = 0x1007C3284                     # mov w8, #1; str w8, [x24, #0x120]; mov w0, #0x38
RACE_CODE = bytes.fromhex("28008052082301b900078052")
ROT = 0x10044E550                      # bl NOW .. the % 3
ROT_CODE = bytes.fromhex("6ddd0b94e81f40b90801000b080dd71aa902160b2801080bc9aa8a52a9aaaa72"
                         "097d299b2afd7fd329fd60d329010a0b2905090b0801094b")
ENTRY_CODE = bytes.fromhex("142141b9")
INV = 0x100452EF8                      # adrp x8, 0x103287000; add x8, x8, #0xff0; ldr x0, [x8]
INV_CODE = bytes.fromhex("a87101b008c13f91000140f9")
assert RACE_CODE[:4] == T.SITES[T.RACE_NOW][0] and ENTRY_CODE == T.SITES[T.ENTRY][0]
assert ROT_CODE[T.ROTATION - ROT:T.ROTATION - ROT + 4] == T.SITES[T.ROTATION][0]
assert INV_CODE[:4] == T.SITES[T.INVITE][0]

SCHED_OBJ, MP, STACK, HANDLER_OBJ = 0x20000000, 0x20100000, 0x20200000, 0x20300000


def machine(v):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for page in {a & ~0xFFFF for a in (RACE, ROT, T.ENTRY, INV, T.CAVE, T.SCHED, T.SYNC_DATA,
                                       0x103287FF0)}:
        mu.mem_map(page, 0x10000)
    for base in (SCHED_OBJ, MP, STACK, HANDLER_OBJ):
        mu.mem_map(base, 0x10000)
    mu.mem_write(RACE, RACE_CODE)
    mu.mem_write(ROT, ROT_CODE)
    mu.mem_write(T.ENTRY, ENTRY_CODE)
    mu.mem_write(INV, INV_CODE)
    for a, b in T.image(v).items():
        mu.mem_write(a, b)
    mu.mem_write(0x103287FF0, struct.pack("<Q", HANDLER_OBJ))
    mu.reg_write(SP, STACK + 0x8000)
    return mu


def set_sched(mu, field32, exists=True):
    mu.mem_write(T.SCHED, struct.pack("<Q", SCHED_OBJ if exists else 0))
    mu.mem_write(SCHED_OBJ + 0x1A8, struct.pack("<i", field32))


def race_now(v, field32, exists=True):
    mu = machine(v)
    set_sched(mu, field32, exists)
    mu.mem_write(MP + 0x120, struct.pack("<I", 0x77))
    mu.reg_write(X(23), T.SCHED)
    mu.reg_write(X(24), MP)
    mu.reg_write(X(30), 0xDEAD)
    mu.emu_start(RACE, RACE + 12)
    return struct.unpack("<i", mu.mem_read(MP + 0x120, 4))[0]


def rotation(v, flag, league, t, period=300, off=0):
    mu = machine(v)
    hit = []

    def hook(mu, addr, size, _):
        if addr == 0x100745B04:                          # NOW: returns t
            hit.append(1)
            mu.reg_write(X(0), t)
            mu.reg_write(PC, mu.reg_read(X(30)))
    mu.mem_map(0x100740000, 0x10000)
    mu.hook_add(UC_HOOK_CODE, hook)
    sp = mu.reg_read(SP)
    mu.mem_write(sp + 0x1C, struct.pack("<i", off))
    mu.reg_write(X(21), flag)
    mu.reg_write(X(22), league)
    mu.reg_write(X(23), period)
    mu.emu_start(ROT, ROT + len(ROT_CODE))
    assert hit
    return mu.reg_read(X(8)) & 0xFFFFFFFF


def entry(v, field32, mp120, exists=True):
    mu = machine(v)
    set_sched(mu, field32, exists)
    mu.mem_write(MP + 0x120, struct.pack("<i", mp120))
    mu.reg_write(X(8), MP)
    mu.reg_write(X(20), 0x5555)
    mu.reg_write(X(30), 0xDEAD)
    stop = T.ENTRY + 4
    mu.emu_start(T.ENTRY, stop, count=100)
    assert mu.reg_read(X(8)) == MP
    return (mu.reg_read(X(20)) & 0xFFFFFFFF, struct.unpack("<i", mu.mem_read(MP + 0x120, 4))[0])


def invite(v):
    mu = machine(v)
    set_sched(mu, 1)
    calls = []

    def hook(mu, addr, size, _):
        if addr == T.SYNC_DATA:
            calls.append((mu.reg_read(X(0)), mu.reg_read(X(1)) & 0xFFFFFFFF, mu.reg_read(SP) % 16))
            for i in range(0, 19):
                mu.reg_write(X(i), 0xBAD00000 + i)
            mu.reg_write(PC, mu.reg_read(X(30)))
    mu.hook_add(UC_HOOK_CODE, hook)
    saved = {i: 0x5A5A0000 + i for i in range(19, 30)}
    for i, val in saved.items():
        mu.reg_write(X(i), val)
    mu.reg_write(X(30), 0xDEAD)
    sp = mu.reg_read(SP)
    mu.emu_start(INV, INV + len(INV_CODE), count=200)
    assert mu.reg_read(SP) == sp
    assert {i: mu.reg_read(X(i)) for i in range(19, 30)} == saved
    assert mu.reg_read(X(8)) == 0x103287FF0 and mu.reg_read(X(0)) == HANDLER_OBJ
    return calls


def tool_test():
    for v in T.VERSIONS:
        u.round_trip(T, u.args(version=v), f"omp-league@v{v}")
    u.round_trip(T, u.args(), "omp-league@v3")
    u.foreign(T)
    d = c.fake([T])
    orig = bytes(d)
    for v in (1, 2, 3, 1, 3, 2):
        c.patch(T, d, list(T.PARTS), u.args(version=v))
        assert c.contents(T, d) == f"omp-league@v{v}"
    c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert bytes(d) == orig
    assert T.CAVE == 0x102B52540 and T.CAVE_END == 0x102B525B0
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        with tempfile.TemporaryDirectory() as tmp:
            o, e = os.path.join(tmp, "l.o"), os.path.join(tmp, "l.elf")
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}", f"--section-start=.prr_entry={T.CAVE2:#x}",
                            f"--section-start=.prr_sync={T.CAVE3:#x}", f"--defsym=SCHED={T.SCHED:#x}",
                            f"--defsym=SYNC_DATA={T.SYNC_DATA:#x}", "--defsym=INVITE_PAGE=0x103287000",
                            "-e", "league_from_server", "-o", e, o], check=True)
            for sec, code in ((".text", T.CODE1), (".prr_entry", T.CODE2), (".prr_sync", T.CODE3)):
                bn = os.path.join(tmp, sec + ".bin")
                subprocess.run([tools[2], "-O", "binary", f"--only-section={sec}", e, bn], check=True)
                assert open(bn, "rb").read() == code, f"asm {sec} != embedded code"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
    print("  tool: v1/v2/v3 round trips and switches, foreign bytes refused, asm = embedded code")


def emu_test():
    for v in (0, 1, 2, 3):
        for f, want in ((1, 1), (2, 2), (3, 3), (0, 1), (4, 1), (-1, 1)):
            got = race_now(v, f)
            assert got == (1 if v == 0 else want), (v, f, got)
        assert race_now(v, 2, exists=False) == 1
    print("  Race Now: i00 league 1; v1-v3 field 32 when 1..3, else 1")

    for flag in (0, 1):
        for league in (1, 2, 3):
            for t in (0, 299, 300, 1000, 12345):
                base = (t // 300)
                assert rotation(0, flag, league, t) == (flag + league + base) % 3
                for v in (1, 2, 3):
                    assert rotation(v, flag, league, t) == (flag + 1 + base) % 3, (v, flag, league, t)
    print("  current race: i00 (flag + league + t/period) % 3; v1-v3 (flag + 1 + t/period) % 3")

    for v in (0, 1, 2, 3):
        for f in (1, 2, 3):
            for old in (0, 3):
                w20, m = entry(v, f, old)
                assert (w20, m) == ((f, f) if v >= 2 else (old, old)), (v, f, old, w20, m)
        for f in (0, 4, -1):
            assert entry(v, f, 2) == (2, 2)
        assert entry(v, 3, 1, exists=False) == (1, 1)
    print("  car-list entry: v2/v3 field 32 (and mp+0x120) when 1..3, else mp+0x120; i00/v1 unchanged")

    for v in (0, 1, 2):
        assert invite(v) == []
    assert invite(3) == [(SCHED_OBJ, 1, 0)], invite(3)
    print("  invite handler: v3 SyncData(sched, 1) once, sp aligned, state as i00 after; others no call")


def main():
    tool_test()
    emu_test()
    print("rr3_ios_omp_league_test: OK")


if __name__ == "__main__":
    main()
