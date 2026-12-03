#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_tt_laps.py on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_tt_laps_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_tt_laps as tool  # noqa: E402


def main():
    d = u.round_trip(tool, u.args(laps="best"), "tt-laps=best@v3")
    orig = bytes(d)
    for m in ("2", "best", "3", "5", "17", "best", "unlimited", "reset", "9"):
        u.c.patch(tool, d, ["tt-laps"], u.args(laps=m))
        want = "best@v3" if m == "best" else m
        assert u.c.contents(tool, d) == f"tt-laps={want}", (m, u.c.contents(tool, d))
    u.c.patch(tool, d, ["tt-laps"], u.args(laps=None), restore=True)
    assert bytes(d) == orig, "restore after mode changes"
    u.refuses(lambda: tool.word("4"), "laps 4")
    # best@v2: the event is at game+0x10680 (mov w9, #0x680; movk w9, #1, lsl #16),
    # as the game's own TT finish handler reads it (0x1004d74a4); v1 had #0x1680 and crashed.
    assert tool.BEST[2][tool.EVENT_AT:tool.EVENT_AT + 8] == bytes.fromhex("09d0805229 00a072")
    # a v1 file (build i01) is recognised; patching over it writes the latest
    u.c.patch(tool, d, ["tt-laps"], u.args(laps="best"))
    u.c.put(d, tool.CAVE, tool.BEST[1])
    assert u.c.contents(tool, d) == "tt-laps=best@v1"
    u.c.patch(tool, d, ["tt-laps"], u.args(laps="best"))
    assert u.c.contents(tool, d) == "tt-laps=best@v3"
    # v1.1: v3 is 160 bytes, v1/v2 168: v2 still recognised, and v3 over v2 leaves no v2 bytes
    u.c.patch(tool, d, ["tt-laps"], u.args(laps="best", best_version=2))
    assert u.c.contents(tool, d) == "tt-laps=best@v2"
    u.c.patch(tool, d, ["tt-laps"], u.args(laps="best", best_version=3))
    assert u.c.contents(tool, d) == "tt-laps=best@v3"
    assert u.c.get(d, tool.CAVE + 160, 8) == bytes(8), "v2's tail cleared"
    u.c.patch(tool, d, ["tt-laps"], u.args(laps="best"), restore=True)
    assert u.c.get(d, tool.CAVE, tool.CAVE_LEN) == bytes(tool.CAVE_LEN)
    # junk in the cave is never taken for a mode
    d2 = u.c.fake([tool])
    u.c.put(d2, tool.CAVE, b"\1")
    assert u.c.contents(tool, d2) is None
    print("rr3_ios_tt_laps_test: OK")


if __name__ == "__main__":
    main()
