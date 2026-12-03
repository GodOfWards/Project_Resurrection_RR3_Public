#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_comp_ghost.py on a synthetic Mach-O (no game
file): round trip, unknown bytes refused, and the new word is `b` to the
queue call 0x1004d903c (the `bl 0x1003eb4e8` the normal Time Trial takes).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_comp_ghost_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_comp_ghost as tool  # noqa: E402


def main():
    u.round_trip(tool, u.args(), "comp-ghost")
    u.foreign(tool)
    (at, old, new), = tool.PARTS["comp-ghost"].sites
    o, n = int.from_bytes(old, "little"), int.from_bytes(new, "little")
    assert o >> 24 == 0x34 and at + ((o >> 5) & 0x7FFFF) * 4 == 0x1004D903C   # cbz w22 to the queue call
    assert n >> 26 == 0x05 and at + (n & 0x3FFFFFF) * 4 == 0x1004D903C        # b to the same
    print("rr3_ios_comp_ghost_test: OK")


if __name__ == "__main__":
    main()
