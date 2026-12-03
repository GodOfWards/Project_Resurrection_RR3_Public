#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_discount_popup.py on a synthetic Mach-O (no
game file): round trip, unknown bytes refused, and the new words: the
`cbz x0` lands on the `strb w22`, and the old and new words of the moved
instructions are the same instructions one slot later.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_discount_popup_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_discount_popup as tool  # noqa: E402


def main():
    u.round_trip(tool, u.args(), "discount-popup")
    u.foreign(tool)
    s = {a: (o, n) for a, o, n in tool.SITES}
    w = int.from_bytes(bytes.fromhex(s[0x100B4AC70][1]), "little")
    assert w >> 24 == 0xB4 and 0x100B4AC70 + (((w >> 5) & 0x7FFFF) << 2) == 0x100B4AC88, "cbz -> strb"
    for frm, to in ((0x100B4AC70, 0x100B4AC74), (0x100B4AC74, 0x100B4AC78), (0x100B4AC78, 0x100B4AC7C)):
        assert s[frm][0] == s[to][1], f"{hex(frm)} moved to {hex(to)}"
    print("rr3_ios_discount_popup_test: OK")


if __name__ == "__main__":
    main()
