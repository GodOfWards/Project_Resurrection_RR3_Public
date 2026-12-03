#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_race_laps.py on a synthetic Mach-O (no game
file): round trip, unknown bytes refused, and the new immediates (99 / 100).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_race_laps_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_race_laps as tool  # noqa: E402


def main():
    u.round_trip(tool, u.args(), "race-laps")
    u.foreign(tool)
    new = {a: int.from_bytes(n, "little") for a, _o, n in tool.PARTS["race-laps"].sites}
    assert (new[0x10024AF30] >> 5) & 0xFFFF == 99 and new[0x10024AF30] & 31 == 2       # mov w2,#99
    assert (new[0x10007B424] >> 10) & 0xFFF == 100                                      # cmp w1,#100
    assert (new[0x10007B42C] >> 5) & 0xFFFF == 99 and new[0x10007B42C] & 31 == 20     # mov w20,#99
    print("rr3_ios_race_laps_test: OK")


if __name__ == "__main__":
    main()
