#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_wtt.py v1.1 (no game file):
- round trip on a synthetic Mach-O for wtt@v2 (the default) and wtt@v1
  (`--version 1`): patch, re-patch with other dates, v1 -> v2 -> v1,
  --restore from either gives the original, the `patches` entries, bad
  dates refused, --lts-start/--round-start refused for v2, a v2 cave with
  a non-zero LTS shift and unknown bytes reported as unrecognised;
- both caves are the bytes the asm files build (llvm-mc, ld.lld and
  llvm-objcopy, if installed);
- each cave (the tool's own bytes) in an arm64 emulator (unicorn, if
  installed): the twelve cases of the iOS research (WTT first and last week,
  WTT past its cutoff, TTC without the flag, plain LTS with a short and a
  long empty string, Seasons with a short and a long round string, LTS at
  and past its cutoff, community LTS, end 0), with the stack slots and
  registers of the iOS parser at 0x1000dfa58; only x8..x11, x19 and the
  end slot [sp+0x58] may change; x11 = start - lead after the shift. v1
  moves LTS, TTC and Seasons by their shifts, v2 by 0 (only the WTTs move).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_wtt_test.py
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_wtt as tool  # noqa: E402

A = tool.A


def emulate(version):
    try:
        from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
        from unicorn import arm64_const as R
    except ImportError:
        print("  (unicorn not installed: emulator part skipped)")
        return
    d = u.c.fake([tool])
    tool.PARTS["wtt"].apply(d, u.args(version=version), False)
    at, t = tool.REV[version]
    cave = u.c.get(d, at, 4 * len(t))
    WTT = A.shift_for(A.DEFAULT_START)
    LTS = A.day_shift_for(A.DEFAULT_START, A.FIRST_LTS, A.CUTOFF_LTS, "x") if version == 1 else 0
    RND = A.day_shift_for(A.DEFAULT_START, A.FIRST_ROUND, A.LAST_ROUND_END, "x") if version == 1 else 0
    CW, CL = A.CUTOFF, A.CUTOFF_LTS
    CAVE, RET, SP = 0x300000000, 0x400000000, 0x7F0000000
    regs = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(29)]

    def run(sub, flag, start, end, lead, round_str):
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.mem_map(CAVE, 0x1000)
        mu.mem_write(CAVE, cave)
        mu.mem_map(RET, 0x1000)
        mu.mem_write(RET, struct.pack("<I", 0xD65F03C0))
        mu.mem_map(SP - 0x1000, 0x3000)
        for i, r in enumerate(regs):
            mu.reg_write(r, 0x1111 * (i + 1))
        mu.reg_write(R.UC_ARM64_REG_SP, SP)
        mu.reg_write(R.UC_ARM64_REG_X27, sub)
        mu.reg_write(R.UC_ARM64_REG_X19, start)
        mu.reg_write(R.UC_ARM64_REG_X25, lead)
        mu.reg_write(R.UC_ARM64_REG_X30, RET)
        mu.mem_write(SP + 0x58, struct.pack("<q", end))
        mu.mem_write(SP + 0x4C, struct.pack("<I", flag))
        s = bytearray(24)                       # iOS libc++ std::string
        if round_str == "long":
            s[0x17], s[8:16] = 0x80, struct.pack("<Q", 30)
        elif round_str == "longempty":
            s[0x17] = 0x80
        elif round_str:
            s[0x17], s[:len(round_str)] = len(round_str), round_str.encode()
        mu.mem_write(SP + 0x1A0, bytes(s))
        before = bytes(mu.mem_read(SP - 0x1000, 0x3000))
        mu.emu_start(CAVE, RET, count=200)
        after = bytes(mu.mem_read(SP - 0x1000, 0x3000))
        changed_mem = {SP - 0x1000 + i for i in range(len(before)) if before[i] != after[i]}
        out = [mu.reg_read(r) for r in regs]
        return out, struct.unpack("<q", mu.mem_read(SP + 0x58, 8))[0], changed_mem, mu.reg_read(R.UC_ARM64_REG_SP)

    cases = [
        ("WTT first", 2, 1, 1534809600, 1534809600 + 7 * 86400, 86400, "", WTT),
        ("WTT last", 2, 1, CW - 7 * 86400, CW, 86400, "", WTT),
        ("WTT after cutoff", 2, 1, CW, CW + 1, 0, "", 0),
        ("TTC no flag", 2, 0, 1500000000, 1500100000, 100, "", LTS),
        ("plain LTS", 0, 0, 1457568000, 1457568000 + 86400, 3600, "", LTS),
        ("plain LTS empty long", 0, 0, 1457568000, 1457568000 + 86400, 3600, "longempty", LTS),
        ("season short round", 0, 0, 1609891200, 1609891200 + 86400, 3600, "2021_ROUND_1", RND),
        ("season long round", 0, 0, 1609891200, 1609891200 + 86400, 3600, "long", RND),
        ("LTS at cutoff", 0, 0, CL - 86400, CL, 0, "", LTS),
        ("LTS past cutoff", 0, 0, CL - 86400, CL + 1, 0, "", 0),
        ("community", 1, 1, 1500000000, 1500100000, 5, "x", 0),
        ("end 0", 0, 0, 1500000000, 0, 5, "", 0),
    ]
    for name, sub, flag, st, en, ld, rs, sh in cases:
        r, end, mem, sp = run(sub, flag, st, en, ld, rs)
        want_end = en + sh if sh else en
        assert r[19] == st + sh and end == want_end and r[11] == st + sh - ld and sp == SP, name
        changed = {i for i in range(29) if r[i] != 0x1111 * (i + 1)} - {19, 25, 27}
        assert changed <= {8, 9, 10, 11}, (name, changed)
        assert mem <= {SP + 0x58 + i for i in range(8)}, name
    print(f"  emulator v{version}: 12 cases OK")


def asm_check():
    tools = [shutil.which(x) for x in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if not all(tools):
        print("  (llvm-mc / ld.lld / llvm-objcopy not installed: asm check skipped)")
        return
    asm = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "asm")
    for v, name in ((1, "rr3_ios_wtt_v1.s"), (2, "rr3_ios_wtt.s")):
        at, t = tool.REV[v]
        with tempfile.TemporaryDirectory() as tmp:
            o, e, b = (os.path.join(tmp, x) for x in ("w.o", "w.elf", "w.bin"))
            subprocess.check_call([tools[0], "-triple=aarch64", "-filetype=obj", os.path.join(asm, name), "-o", o])
            subprocess.check_call([tools[1], f"-Ttext={at:#x}", "-e", "wtt_shift", "-o", e, o])
            subprocess.check_call([tools[2], "-O", "binary", "--only-section=.text", e, b])
            assert open(b, "rb").read() == struct.pack("<%dI" % len(t), *t), name
    print("  asm: both templates match")


def main():
    v2 = "wtt@v2=2026-11-17"
    v1 = "wtt=2026-11-17+lts=2026-11-17+rounds=2026-11-17"
    u.round_trip(tool, u.args(), v2)
    u.round_trip(tool, u.args(version=1), v1)
    d = u.c.fake([tool])
    orig = bytes(d)
    u.c.patch(tool, d, ["wtt"], u.args(version=1, start="2026-12-01", lts_start="2026-12-02",
                                       round_start="2027-01-05"))
    assert u.c.contents(tool, d) == "wtt=2026-12-01+lts=2026-12-02+rounds=2027-01-05", u.c.contents(tool, d)
    u.c.patch(tool, d, ["wtt"], u.args(start="2026-12-01"))             # v1 -> v2: v1's cave cleared
    assert u.c.contents(tool, d) == "wtt@v2=2026-12-01", u.c.contents(tool, d)
    assert not any(u.c.get(d, tool.CAVE_V1, tool.CAVE_V1_LEN))
    u.c.patch(tool, d, ["wtt"], u.args())                               # re-patch with the defaults
    assert u.c.contents(tool, d) == v2
    u.c.patch(tool, d, ["wtt"], u.args(version=1))                      # v2 -> v1: v2's cave cleared
    assert u.c.contents(tool, d) == v1 and not any(u.c.get(d, tool.CAVE_V2, tool.CAVE_V2_LEN))
    for a in (u.args(), u.args(version=1)):                            # --restore from either revision
        u.c.patch(tool, d, ["wtt"], a)
        u.c.patch(tool, d, ["wtt"], u.args(), restore=True)
        assert bytes(d) == orig
    for v in (1, 2):
        at, _t = tool.REV[v]
        w = int.from_bytes(tool.bl(tool.SITE, at), "little")
        assert w >> 26 == 0x25 and tool.SITE + ((w & 0x3FFFFFF) << 2) == at
    assert tool.bl(tool.SITE, tool.CAVE_V2) == bytes.fromhex("f7888994")   # i14-beta's word
    import rr3_ios_omp as omp
    assert tool.CAVE_V1 >= omp.STOCK_CAVE + 144, "overlaps omp stock"
    for kw, why in ((dict(start="2026-11-18"), "not a Tuesday"), (dict(start="2025-12-02"), "before EA's last WTT"),
                    (dict(version=1, lts_start="2025-01-01"), "LTS before EA's last"), (dict(start="nope"), "bad date"),
                    (dict(lts_start="2026-11-17"), "--lts-start with v2"),
                    (dict(round_start="2026-11-17"), "--round-start with v2")):
        u.refuses(lambda: u.c.patch(tool, u.c.fake([tool]), ["wtt"], u.args(**kw)), why)
    d = u.c.fake([tool])                                                # v2 with an LTS shift: not ours
    u.c.patch(tool, d, ["wtt"], u.args())
    words = tool.cave_words(A.shift_for(A.DEFAULT_START), A.DAY, 0, 0, version=2)
    u.c.put(d, tool.CAVE_V2, struct.pack("<36I", *words))
    assert u.c.contents(tool, d) is None
    d = u.c.fake([tool])
    u.c.put(d, tool.SITE, b"\1\2\3\4")
    assert u.c.contents(tool, d) is None
    asm_check()
    emulate(1)
    emulate(2)
    print("rr3_ios_wtt_test: OK")


if __name__ == "__main__":
    main()
