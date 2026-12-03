#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_friends_mail.py on a synthetic Mach-O (no game
file): round trip, unknown bytes refused, and the new words: `mov w2,#1`,
the branch to 0x100624d34, the call to the map getter 0x100620284.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_friends_mail_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_friends_mail as tool  # noqa: E402


def target(at, word):
    w = int.from_bytes(word, "little")
    off = w & 0x3FFFFFF
    return at + ((off - (1 << 26)) if off & (1 << 25) else off) * 4


def main():
    u.round_trip(tool, u.args(), "friends-mail")
    u.foreign(tool)
    new = {a: n for a, _o, n in tool.PARTS["friends-mail"].sites}
    assert int.from_bytes(new[0x100624CFC], "little") == 0x52800022                       # mov w2,#1
    assert int.from_bytes(new[0x100624D00], "little") >> 26 == 0x05 and target(0x100624D00, new[0x100624D00]) == 0x100624D34
    assert int.from_bytes(new[0x100624D3C], "little") >> 26 == 0x25 and target(0x100624D3C, new[0x100624D3C]) == 0x100620284
    print("rr3_ios_friends_mail_test: OK")


if __name__ == "__main__":
    main()
