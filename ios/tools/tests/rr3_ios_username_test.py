#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_username.py v1.3 on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_username_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_username as tool  # noqa: E402


def main():
    u.round_trip(tool, u.args(), "username@v4")
    u.foreign(tool)
    # v1.1 (#299): v2 shows the Settings button; v1 (i01..i03) still recognised and writable
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["username"], u.args(username_version=1))
    assert u.c.contents(tool, d) == "username", u.c.contents(tool, d)
    assert u.c.get(d, 0x1008071D0, 4) == bytes.fromhex("604601f9"), "v1 leaves the Settings site"
    u.c.patch(tool, d, ["username"], u.args(username_version=2))      # v1 -> v2
    assert u.c.contents(tool, d) == "username@v2"
    u.c.patch(tool, d, ["username"], u.args(username_version=1))      # v2 -> v1
    assert u.c.contents(tool, d) == "username" and not any(u.c.get(d, tool.BTN_CAVE, 28))
    # v1.2: v3 = the live check + the button text; v2's 28 bytes zeroed, switching both ways is clean
    u.c.patch(tool, d, ["username"], u.args(username_version=2))
    u.c.patch(tool, d, ["username"], u.args(username_version=3))      # v2 -> v3
    assert u.c.contents(tool, d) == "username@v3"
    assert not any(u.c.get(d, tool.BTN_CAVE, 28)), "v2's show_btn zeroed in v3"
    assert u.c.get(d, 0x1008071D0, 4) == tool.V3_HOOK and u.c.get(d, tool.V3_AT, 244) == tool.V3_CODE
    u.c.patch(tool, d, ["username"], u.args(username_version=2))      # v3 -> v2
    assert u.c.contents(tool, d) == "username@v2" and not any(u.c.get(d, tool.V3_AT, 244))
    assert u.c.get(d, 0x10038F1C4, 4) == bytes.fromhex("a85e4039"), "chk hook restored"
    def tgt(at, word):
        w = int.from_bytes(word, "little")
        off = w & 0x3FFFFFF
        return at + ((off - (1 << 26)) if off & (1 << 25) else off) * 4
    assert tgt(0x10038F1C4, tool.V3_ONLY[0][2]) == tool.V3_AT                    # b chk
    assert tgt(0x1008071D0, tool.V3_HOOK) == tool.V3_AT + 0x54                    # bl btn
    import rr3_ios_selector_times as st
    assert tool.V3_AT >= st.CAVE + len(st.CODE), "overlaps selector-times"
    assert u.c.get(d, 0x10080AED8, 4) == bytes.fromhex("01008052"), "v2 leaves the refresh"
    # v1.3: v4 = v3 + the refresh's SetVisible(button, 1); every switch is clean
    for v, want in ((4, "username@v4"), (3, "username@v3"), (4, "username@v4"), (2, "username@v2"),
                    (4, "username@v4"), (1, "username")):
        u.c.patch(tool, d, ["username"], u.args(username_version=v))
        assert u.c.contents(tool, d) == want, (v, u.c.contents(tool, d))
        assert u.c.get(d, 0x10080AED8, 4) == bytes.fromhex("21008052" if v == 4 else "01008052"), v
    u.c.patch(tool, d, ["username"], u.args(username_version=4))
    u.c.patch(tool, d, ["username"], u.args(), restore=True)
    assert bytes(d) == bytes(u.c.fake([tool])), "v4 restore"
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["username"], u.args(username_version=2))
    u.c.put(d, 0x10080AED8, bytes.fromhex("21008052"))
    assert u.c.contents(tool, d) is None, "v2 + the v4 word: not a known version"
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["username"], u.args())
    u.c.put(d, 0x10080AED8, b"\1\2\3\4")
    assert u.c.contents(tool, d) is None, "unknown refresh site: not guessed"
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["username"], u.args())
    u.c.put(d, 0x1008071D0, b"\1\2\3\4")
    assert u.c.contents(tool, d) is None, "unknown Settings site: not guessed"
    # the hook is a bl to the button cave
    w = int.from_bytes(tool.BUTTON[0][2], "little")
    assert w >> 26 == 0x25 and 0x1008071D0 + ((w & 0x3FFFFFF) << 2) == tool.BTN_CAVE
    import rr3_ios_tt_laps as laps
    assert tool.CAVE >= laps.CAVE + len(laps.BEST[laps.BEST_LATEST]), "overlaps the best cave"
    assert tool.BTN_CAVE >= tool.CAVE + len(tool.CODE), "button cave overlaps the username cave"
    print("rr3_ios_username_test: OK")


if __name__ == "__main__":
    main()
