#!/usr/bin/env python3
"""Test for ios/tools/mods/rr3_ios_vp_listener.py v1.0 (no game file needed;
with RR3_IOS_I00 set to the i00 executable it also runs i00's own listener
loop in unicorn).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_vp_listener_test.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mods"))
import ios_test_util as u  # noqa: E402
import rr3_ios_vp_listener as tool  # noqa: E402

LOOP, DONE, THROW, NEXT = 0x100AB5760, 0x100AB5790, 0x100AB57A8, 0x100AB5784


def run_loop(exe, listeners):
    """i00's loop 0x100ab5760.. over a std::list of std::function (None = empty).
    Returns (where it stopped, the listeners called, in order)."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_X19, UC_ARM64_REG_PC
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0x100AB5000, 0x1000)
    mu.mem_write(0x100AB5000, bytes(exe[u.c.off(0x100AB5000):u.c.off(0x100AB6000)]))
    this, nodes, funcs, stubs = 0x10000, 0x20000, 0x30000, 0x40000
    for a in (this, nodes, funcs, stubs):
        mu.mem_map(a, 0x1000)
    head = this + 8                                   # sentinel: prev +0, next +8
    addrs = [nodes + 0x40 * i for i in range(len(listeners))]
    chain = [head] + addrs + [head]
    for i, n in enumerate(chain[:-1]):
        mu.mem_write(n + 8, struct.pack("<Q", chain[i + 1]))
    called = []
    for i, (n, lst) in enumerate(zip(addrs, listeners)):
        if lst is None:
            mu.mem_write(n + 0x28, struct.pack("<Q", 0))
            continue
        obj, vt, fn = funcs + 0x40 * i, funcs + 0x800 + 0x40 * i, stubs + 0x10 * i
        mu.mem_write(n + 0x28, struct.pack("<Q", obj))
        mu.mem_write(obj, struct.pack("<Q", vt))
        mu.mem_write(vt + 0x30, struct.pack("<Q", fn))
        mu.mem_write(fn, bytes.fromhex("c0035fd6"))   # ret
    mu.reg_write(UC_ARM64_REG_X19, this)
    stubs_at = {stubs + 0x10 * i: lst for i, lst in enumerate(listeners)}
    mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, ud: (called.append(stubs_at[a]) if a in stubs_at else None,
                                                     uc.emu_stop() if a in (DONE, THROW) else None))
    mu.emu_start(LOOP, 0, count=500)
    return mu.reg_read(UC_ARM64_REG_PC), called


def main():
    d = u.round_trip(tool, u.args(), "vp-listener")
    u.foreign(tool)
    (a, old, new), = tool.PARTS["vp-listener"].sites
    for word, to in ((old, THROW), (new, NEXT)):                       # cbz x0, imm19
        w = int.from_bytes(word, "little")
        assert w & 0xFF00001F == 0xB4000000 and a + ((w >> 5) & 0x7FFFF) * 4 == to
    assert (a, new) == (0x100AB5774, bytes.fromhex("800000b4"))
    import rr3_ios_debug_menu as dm
    assert dm.VP_LISTENER == (a, new), "debug-menu's problems() checks this word"
    exe = os.environ.get("RR3_IOS_I00")
    if not exe:
        print("  i00 checks skipped (RR3_IOS_I00 not set)")
    else:
        e = bytearray(open(exe, "rb").read())
        assert u.c.get(e, a, 4) == old and u.c.get(e, THROW, 4) == bytes.fromhex("899fd597")   # bl 0x10001d5cc
        # the add-VP routine (= Android 0x9b4848): cmp w2,#1; +0x80 / +0x98; the debug menu's call
        assert u.c.get(e, 0x100AB5678, 4) == bytes.fromhex("5f040071")
        assert u.c.get(e, 0x1002D336C, 4) == bytes.fromhex("bb881f94")                        # bl 0x100ab5658
        assert run_loop(e, ["a", None, "b"]) == (THROW, ["a"]), "i00: an empty listener throws"
        assert run_loop(e, ["a", "b"]) == (DONE, ["a", "b"])
        u.c.patch(tool, e, ["vp-listener"], u.args())
        assert run_loop(e, ["a", None, "b"]) == (DONE, ["a", "b"]), "patched: skipped"
        assert run_loop(e, [None]) == (DONE, [])
        assert run_loop(e, []) == (DONE, [])
        assert run_loop(e, ["a", "b", None]) == (DONE, ["a", "b"])
        print("  i00: listener loop run in unicorn (empty listener skipped, the others called)")
    print("rr3_ios_vp_listener_test: OK")


if __name__ == "__main__":
    main()
