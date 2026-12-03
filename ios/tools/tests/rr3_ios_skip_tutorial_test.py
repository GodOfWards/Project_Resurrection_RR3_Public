#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_skip_tutorial.py on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_skip_tutorial_test.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_skip_tutorial as tool  # noqa: E402


def target(addr, word):
    """Branch target of a b.cond / bl word at addr."""
    if word >> 26 == 0x25:                       # bl imm26
        imm = word & 0x3FFFFFF
        return addr + 4 * (imm - (1 << 26) if imm & (1 << 25) else imm)
    imm = (word >> 5) & 0x7FFFF                  # b.cond imm19
    return addr + 4 * (imm - (1 << 19) if imm & (1 << 18) else imm)


def main():
    # the original words are the branches the docstring names
    (s1, o1, _), (s2, o2, _) = tool.PARTS["skip-tutorial"].sites
    w1, w2 = struct.unpack("<I", o1)[0], struct.unpack("<I", o2)[0]
    assert w1 & 0xFF00001F == 0x54000001 and target(s1, w1) == 0x10072BE98   # b.ne onboarding
    assert w2 >> 26 == 0x25 and target(s2, w2) == 0x1002B9528               # bl money
    d = u.round_trip(tool, u.args(), "skip-tutorial")
    c.patch(tool, d, list(tool.PARTS), u.args())
    assert c.get(d, s1, 4) == c.NOP and c.get(d, s2, 4) == c.NOP
    u.foreign(tool)
    print("rr3_ios_skip_tutorial_test: OK")


if __name__ == "__main__":
    main()
