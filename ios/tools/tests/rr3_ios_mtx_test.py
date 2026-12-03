#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_mtx.py v1.1 on a synthetic Mach-O (no game
file): v2 (all five parts, `store@v2`), v1 (`--version 1`, `store`), a
part subset, and restore.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_mtx_test.py
With RR3_IOS_I00=path/to/i00 also: every `online` site is a `bl` to EA's
connection check (or its store-opening wrapper), v2 and v1 give the right
entry and --restore gives md5 07616e0d... back.
"""
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_mtx as tool  # noqa: E402

c = u.c
CHECK, OPEN_CHECK = 0x100144E60, 0x10038C298   # EA's connection check; store opening's wrapper


def bl_target(d, a):
    w = struct.unpack("<I", c.get(d, a, 4))[0]
    assert w >> 26 == 0x25, hex(a)                 # bl
    imm = w & 0x3FFFFFF
    return a + ((imm - (1 << 26) if imm >> 25 else imm) << 2)


def real(path):
    d = bytearray(open(path, "rb").read())
    assert hashlib.md5(d).hexdigest() == c.ORIGINAL_MD5, "not i00"
    want = [CHECK, CHECK, CHECK, OPEN_CHECK]
    assert [bl_target(d, a) for a, _, _ in tool.PARTS["online"].sites] == want
    assert bl_target(d, OPEN_CHECK + 0x40) == CHECK   # the wrapper calls the check
    orig = bytes(d)
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(version=2))
    assert tool.contents(d) == "store@v2"
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(version=1))
    assert tool.contents(d) == "store"
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(), restore=True)
    assert bytes(d) == orig and hashlib.md5(d).hexdigest() == c.ORIGINAL_MD5
    print("  on i00: OK")


def main():
    # v2 (default): every part; restore gives the original bytes back
    d = c.fake([tool])
    orig = bytes(d)
    assert tool.contents(d) == ""
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(version=2))
    assert tool.contents(d) == "store@v2", tool.contents(d)
    for a, _, new in tool.PARTS["online"].sites:
        assert c.get(d, a, 4) == c.MOV_W0_1, hex(a)
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(version=2))   # re-patching is fine
    assert tool.contents(d) == "store@v2"
    # v2 -> v1 in place: online goes back to the original bytes
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(version=1))
    assert tool.contents(d) == "store", tool.contents(d)
    for a, old, _ in tool.PARTS["online"].sites:
        assert c.get(d, a, 4) == old, hex(a)
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(version=2), restore=True)
    assert bytes(d) == orig, "restore"

    # v1 on a clean file
    d = c.fake([tool])
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(version=1))
    assert tool.contents(d) == "store"

    # subsets
    d = c.fake([tool])
    c.patch(tool, d, ["open", "valid"], u.args())
    assert tool.contents(d) == "store=open+valid"
    c.patch(tool, d, ["online"], u.args())
    assert tool.contents(d) == "store=open+valid+online"

    # unknown bytes: unrecognised and refused (first site, and an online site)
    u.foreign(tool)
    d = c.fake([tool])
    c.put(d, 0x1009B0BA0, b"\x01\x02\x03\x04")
    assert tool.contents(d) is None
    u.refuses(lambda: c.patch(tool, d, ["online"], u.args()), "online over unknown bytes")
    if os.environ.get("RR3_IOS_I00"):
        real(os.environ["RR3_IOS_I00"])
    print("rr3_ios_mtx_test: OK")


if __name__ == "__main__":
    main()
