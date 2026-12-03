#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_graphics.py v1.0 (no game file):
- the branch sites reach the code they name (handler 0x100931350 ->
  0x102b53b84, frame-rate change 0x10092876c -> 0x102b53b28, display-link
  setup 0x1009266e8 -> 0x102b53b50, graphics init 0x1007297b4 ->
  0x102b53bec), and the code's way back from the init block is
  0x1007297b8;
- the code reads and writes only its own flag bytes 0x10332f700..712, which
  lie after __bss in the __DATA segment; the strings "60 FPS", "120 FPS",
  "setPreferredFrameRateRange:", "PRR|Max Graphics (restart): " and the
  filter's "PRR|Fram" key are in it; the entry label keeps its length;
- it refuses without debug-menu settings v6 and trim v9, then patches,
  checks and restores on a synthetic Mach-O; restore works without them.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_graphics_test.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_debug_menu as dm  # noqa: E402
import rr3_ios_graphics as tool  # noqa: E402


def target(addr, word):
    w = struct.unpack("<I", word)[0]
    assert w >> 26 in (0x05, 0x25), hex(w)                   # b / bl
    imm = w & 0x3FFFFFF
    return addr + 4 * (imm - (1 << 26) if imm & (1 << 25) else imm)


def main():
    sites = {a: (o, n) for a, o, n in tool.SITES}
    for at, to in ((0x100931350, 0x102B53B84), (0x10092876C, 0x102B53B28), (0x1009266E8, 0x102B53B50),
                   (0x1007297B4, 0x102B53BEC)):
        assert target(at, sites[at][1][:4]) == to, hex(at)
    code_at = lambda a: tool.CODE[a - tool.CAVE:a - tool.CAVE + 4]
    assert target(0x102B53C9C, code_at(0x102B53C9C)) == 0x1007297B8
    for s in (b"60 FPS\0", b"120 FPS\0", b"setPreferredFrameRateRange:\0", b"PRR|Max Graphics (restart): \0"):
        assert s in tool.CODE, s
    assert code_at(0x102B53D88) + code_at(0x102B53D8C) == b"PRR|Fram"
    o, n = sites[0x10258802D]
    assert len(o) == len(n) == 37 and n.startswith(b"PRR|Framerate Target")
    # flags: adrp to the 0x10332f000 page, offsets 0x700..0x712 only, all after __bss (0x10332f6d0)
    offs = set()
    for i in range(0, len(tool.CODE), 4):
        w = struct.unpack_from("<I", tool.CODE, i)[0]
        if w & 0x9F000000 == 0x90000000:                     # adrp
            pc = tool.CAVE + i
            imm = ((w >> 29) & 3) | (((w >> 5) & 0x7FFFF) << 2)
            page = (pc & ~0xFFF) + ((imm - (1 << 21) if imm & (1 << 20) else imm) << 12)
            if page == 0x10332F000:
                for j in range(1, 4):
                    v = struct.unpack_from("<I", tool.CODE, i + 4 * j)[0]
                    if v & 0x3B000000 == 0x39000000 and (v >> 5) & 31 == w & 31:   # ldr/str unsigned offset
                        offs.add(((v >> 10) & 0xFFF) << (v >> 30))                # scaled by the access size
    assert offs and all(0x700 <= x <= 0x712 for x in offs), sorted(map(hex, offs))
    assert 0x10332F6D0 <= tool.FPS_FLAG < tool.MAXGFX_FLAG < 0x103330000
    # refuses without the debug-menu hooks; with them: round trip
    d = u.c.fake([tool, dm])
    orig = bytes(d)
    u.refuses(lambda: u.c.patch(tool, d, ["graphics"], u.args()), "graphics without settings v6 / trim v9")
    u.c.patch(dm, d, ["settings", "trim"], u.args(settings_version=6, trim_version=9))
    u.c.patch(tool, d, ["graphics"], u.args(graphics_version=1))
    assert u.c.contents(tool, d) == "graphics"
    u.c.patch(tool, d, ["graphics"], u.args())
    assert u.c.contents(tool, d) == "graphics@v2"
    u.c.patch(tool, d, ["graphics"], u.args(), restore=True)
    u.c.patch(dm, d, ["settings", "trim"], u.args(), restore=True)
    assert bytes(d) == orig
    # v1.1: also over trim v11 (= trim v10 + this tool's check), not over v10
    u.c.patch(dm, d, ["settings", "trim"], u.args(settings_version=6, trim_version=10))
    u.refuses(lambda: u.c.patch(tool, d, ["graphics"], u.args()), "graphics over trim v10")
    u.c.patch(dm, d, ["trim"], u.args(trim_version=11))
    u.refuses(lambda: u.c.patch(tool, d, ["graphics"], u.args()), "graphics@v2 over trim v11's list")
    u.c.patch(tool, d, ["graphics"], u.args(graphics_version=1))
    assert u.c.contents(tool, d) == "graphics", "i12-beta"
    u.c.patch(tool, d, ["graphics"], u.args(), restore=True)
    u.c.patch(dm, d, ["trim"], u.args(trim_version=13))
    u.c.patch(tool, d, ["graphics"], u.args())
    assert u.c.contents(tool, d) == "graphics@v2" and dm.trim_version(d) == 13
    # v1.3: also over settings v8 (= v7, AI Skill Dead kept, #911, + the same hooks), not over v7
    u.c.patch(tool, d, ["graphics"], u.args(), restore=True)
    u.c.patch(dm, d, ["settings"], u.args(settings_version=7))
    u.refuses(lambda: u.c.patch(tool, d, ["graphics"], u.args()), "graphics over settings v7")
    u.c.patch(dm, d, ["settings"], u.args(settings_version=8))
    u.c.patch(tool, d, ["graphics"], u.args())
    assert u.c.contents(tool, d) == "graphics@v2" and dm.settings_version(d) == 8
    u.c.patch(dm, d, ["settings"], u.args(settings_version=6))
    assert u.c.contents(tool, d) == "graphics@v2" and dm.settings_version(d) == 6
    # v1.2: the toast hook and code (Simon's i11 of 2026-11-15)
    w = int.from_bytes(tool.CODE_V2[tool.TOAST_HOOK - tool.CAVE:tool.TOAST_HOOK - tool.CAVE + 4], "little")
    assert w >> 26 == 0x25 and tool.TOAST_HOOK + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == tool.TOAST_CAVE
    for st in (b"Project: Resurrection\0", b"This is a non-profitable project\0", b"UILabel\0"):
        assert st in tool.TOAST, st
    assert tool.TOAST[0x2A8:0x2B0] == bytes.fromhex("e00315aac0035fd6"), "ends with the replaced mov x0,x21; ret"
    assert tool.TOAST_CAVE + len(tool.TOAST) <= dm.TRIM_LIST_CAVE_V12
    u.c.patch(tool, d, ["graphics"], u.args(), restore=True)
    u.c.patch(dm, d, ["settings", "trim"], u.args(), restore=True)
    assert bytes(d) == orig
    u.foreign(tool)
    print("rr3_ios_graphics_test: OK")


if __name__ == "__main__":
    main()
