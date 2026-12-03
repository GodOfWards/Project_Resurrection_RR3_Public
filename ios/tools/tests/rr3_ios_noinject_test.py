#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_noinject.py on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_noinject_test.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_noinject as tool  # noqa: E402


def main():
    u.round_trip(tool, u.args(), "noinject=ipastore-fix+appdata")
    d = u.c.fake([tool])
    orig = bytes(d)
    assert struct.unpack_from("<2I", d, 16) == (127, 0x33B8)
    u.c.patch(tool, d, ["ipastore-fix"], u.args())
    assert u.c.contents(tool, d) == "noinject=ipastore-fix"
    assert struct.unpack_from("<2I", d, 16) == (126, 0x33B8 - 80)
    assert bytes(d[tool.TAIL:tool.TAIL + 72]) == tool.CMDS[0][1], "AppData kept, in place"
    assert not any(d[tool.TAIL + 72:tool.TAIL + 152]), "freed bytes are zeros"
    # only AppData dropped: the fix's command moves up
    d2 = u.c.fake([tool])
    u.c.patch(tool, d2, ["appdata"], u.args())
    assert bytes(d2[tool.TAIL:tool.TAIL + 80]) == tool.CMDS[1][1]
    assert struct.unpack_from("<2I", d2, 16) == (126, 0x33B8 - 72)
    # restore in any order gives the original back
    u.c.patch(tool, d, ["appdata"], u.args())
    assert struct.unpack_from("<2I", d, 16) == (125, 0x33B8 - 152)
    u.c.patch(tool, d, ["ipastore-fix", "appdata"], u.args(), restore=True)
    assert bytes(d) == orig
    # an unknown tail is refused
    d3 = u.c.fake([tool])
    d3[tool.TAIL + 8] ^= 1
    assert u.c.contents(tool, d3) is None
    u.refuses(lambda: u.c.patch(tool, d3, ["ipastore-fix"], u.args()), "patch over an unknown tail")
    print("rr3_ios_noinject_test: OK")


if __name__ == "__main__":
    main()
