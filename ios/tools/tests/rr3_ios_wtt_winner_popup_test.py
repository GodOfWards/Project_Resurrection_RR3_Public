#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_wtt_winner_popup.py.

Synthetic Mach-O (no game file): round trip (`patches` entry as Android's,
`wtt-winner=link+hide`, `=link`, `=hide`), unknown bytes refused, the
patched link is the new URL then NULs to the slot end, and the new `b`
goes to the same target 0x100202c94 as the original `b.eq`.

With RR3_IOS_I00=path to the i00 executable (md5 07616e0d…), also on the
real file: original bytes recognised, the slot is followed by
`TTC_WinnerURL`, patch changes only the 79-byte slot and one word, and
`--restore` gives back i00 byte for byte. It does not show the popup is
gone in game.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_wtt_winner_popup_test.py
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_wtt_winner_popup as tool  # noqa: E402

c = u.c


def branch_target(at, word):
    w = int.from_bytes(word, "little")
    if w >> 26 == 0x05:                                   # b imm26
        off = w & 0x3FFFFFF
        return at + ((off - (1 << 26)) if off & (1 << 25) else off) * 4
    assert w & 0xFF00001F == 0x54000000, hex(w)           # b.eq imm19
    off = (w >> 5) & 0x7FFFF
    return at + ((off - (1 << 19)) if off & (1 << 18) else off) * 4


def synthetic():
    u.round_trip(tool, u.args(), "wtt-winner=link+hide")
    u.foreign(tool)
    for part in tool.PARTS:
        d = c.fake([tool])
        c.patch(tool, d, [part], u.args())
        assert tool.contents(d) == f"wtt-winner={part}", tool.contents(d)
    assert tool.LINK_PATCHED.startswith(tool.LINK_URL + b"\0") and not tool.LINK_PATCHED[len(tool.LINK_URL):].strip(b"\0")
    assert len(tool.LINK_PATCHED) == tool.LINK_SLOT
    assert branch_target(tool.HIDE_AT, tool.HIDE_ORIGINAL) == 0x100202C94
    assert branch_target(tool.HIDE_AT, tool.HIDE_PATCHED) == 0x100202C94
    assert int.from_bytes(tool.HIDE_PATCHED, "little") >> 26 == 0x05      # unconditional


def real(path):
    d = bytearray(open(path, "rb").read())
    assert hashlib.md5(d).hexdigest() == c.ORIGINAL_MD5, "not i00"
    orig = bytes(d)
    assert tool.contents(d) == ""
    assert c.get(d, tool.LINK_AT - 1, 1) == b"\0"
    assert c.get(d, tool.LINK_AT + tool.LINK_SLOT, 14) == b"TTC_WinnerURL\0"
    c.patch(tool, d, list(tool.PARTS), u.args())
    assert tool.contents(d) == "wtt-winner=link+hide"
    diff = [i for i, (x, y) in enumerate(zip(d, orig)) if x != y]
    lo, hi = c.off(tool.LINK_AT), c.off(tool.LINK_AT) + tool.LINK_SLOT
    h = c.off(tool.HIDE_AT)
    assert all(lo <= i < hi or h <= i < h + 4 for i in diff), [hex(i) for i in diff[:8]]
    c.patch(tool, d, list(tool.PARTS), u.args(), restore=True)
    assert hashlib.md5(d).hexdigest() == c.ORIGINAL_MD5, "restore"
    print("  on i00: OK")


def main():
    synthetic()
    path = os.environ.get("RR3_IOS_I00")
    if path:
        real(path)
    print("rr3_ios_wtt_winner_popup_test: OK")


if __name__ == "__main__":
    main()
