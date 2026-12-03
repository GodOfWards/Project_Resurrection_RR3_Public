#!/usr/bin/env python3
"""Test for ios/tools/mods/rr3_ios_vip_always.py v1.0 (no game file needed;
with RR3_IOS_I00 set to the i00 executable it also runs i00's own VIP
decision 0x10021dbe4..0x10021dbf8 in unicorn for all eight cases).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_vip_always_test.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mods"))
import ios_test_util as u  # noqa: E402
import rr3_ios_vip_always as tool  # noqa: E402

START, OFFER, NO_OFFER = 0x10021DBE4, 0x10021DBF8, 0x10021DC88


def decide(exe, byte, arg, feature):
    """i00's decision after the feature check returned `feature`: True = the VIP pop-up."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_W0, UC_ARM64_REG_W20, UC_ARM64_REG_SP, UC_ARM64_REG_PC
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0x10021D000, 0x1000)
    mu.mem_write(0x10021D000, bytes(exe[u.c.off(0x10021D000):u.c.off(0x10021E000)]))
    mu.mem_map(0x70000, 0x10000)
    sp = 0x78000
    mu.mem_write(sp + 0x20, struct.pack("<I", byte))
    mu.mem_write(sp + 0x24, struct.pack("<I", arg))
    mu.reg_write(UC_ARM64_REG_SP, sp)
    mu.reg_write(UC_ARM64_REG_W20, byte)                 # ldr w20, [sp, #0x20] at 0x10021dba0
    mu.reg_write(UC_ARM64_REG_W0, feature)               # bl 0x10016d020 (feature 0x21)
    mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, ud: uc.emu_stop() if a in (OFFER, NO_OFFER) else None)
    mu.emu_start(START, 0, count=20)
    pc = mu.reg_read(UC_ARM64_REG_PC)
    assert pc in (OFFER, NO_OFFER), hex(pc)
    return pc == OFFER


def main():
    u.round_trip(tool, u.args(), "vip-always")
    u.foreign(tool)
    exe = os.environ.get("RR3_IOS_I00")
    if not exe:
        print("  i00 checks skipped (RR3_IOS_I00 not set)")
    else:
        e = bytearray(open(exe, "rb").read())
        # the handler: w2 -> [sp+0x24], byte +0x1c -> [sp+0x20], feature 0x21, the eor / and / cbz
        for at, word in ((0x10021D160, "f52700b9"), (0x10021D558, "fb2300b9"), (0x10021DBDC, "21048052"),
                         (0x10021DBEC, "08010052"), (0x10021DBF0, "8802080a")):
            assert u.c.get(e, at, 4) == bytes.fromhex(word), hex(at)
        assert u.c.get(e, 0x1005E9ED4, 4) == bytes.fromhex("00704039"), "getter ldrb w0, [x0, #0x1c]"
        cases = [(b, a, f) for b in (0, 1) for a in (0, 1) for f in (0, 1)]
        for b, a, f in cases:
            assert decide(e, b, a, f) == (b == 1 and a == 0 and f == 1), ("i00", b, a, f)
        u.c.patch(tool, e, ["vip-always"], u.args())
        for b, a, f in cases:
            assert decide(e, b, a, f) == (b == 1 and f == 1), ("patched", b, a, f)
        print("  i00: the VIP decision run in unicorn for all eight cases")
    print("rr3_ios_vip_always_test: OK")


if __name__ == "__main__":
    main()
