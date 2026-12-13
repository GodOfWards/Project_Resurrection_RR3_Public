#!/usr/bin/env python3
"""Room and invite popups without a restart, on iOS (RealRacing3 14.0.1).
The iOS twin of tools/rr3_news_poll.py v1 (issues #1585, #1109; research
analysis/custom-rooms.md section 8; guide docs/news-poll.md, every byte
docs/details/news-poll-details.md, section "iPhone").

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-12-09): writes `news-poll@v1`, as Android's v1. Each
time the in-game browser closes, the game asks the server for its news
(10748) at once and lets one more news popup show this session, so a room
or invite popup queued on the site shows on the next front-end frame, not
at the next game start. Untested in game.

  0x1007bdb88  ldr w8, [x20, #0x38] -> bl 0x102341f00
               in MainMenuManager::Update (0x1007bdadc, Android 0x14c4370;
               every front-end frame)
  cave 0x102341f00..0x102341f80 (32 words; ios/tools/asm/rr3_ios_news_poll.s),
               this tool's slot 0x102341f00..0x102342000 in the zero gap
               after __objc_stubs. It reads cc::WebBrowserManager+0xa9
               (browser open; Android +0x101) and keeps "seen open" in one
               runtime byte at 0x10332fb00 (zero-filled tail of __DATA; not
               written by this tool). On open -> closed: news+0xd4 = 0,
               RequestNews(news, 1) (0x1005d2d18), popup latch
               [[mgr+0x7a58]+0x1e8]+0x20 = 0. Then the replaced ldr, ret.

Usage:
  rr3_ios_news_poll.py check EXE
  rr3_ios_news_poll.py patch IN OUT [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "news-poll"
VERSION = "1.0"
LATEST = 1                             # news-poll@v1
REQUIRES = []                          # the cave needs nothing from another tool

HOOK = 0x1007BDB88                     # ldr w8, [x20, #0x38] in MainMenuManager::Update
CAVE = 0x102341F00
CAVE_END = 0x102342000                 # end of this tool's slot (__const follows)
CORE = 0x103287FF0                     # cc::Cloudcell::Instance (the core pointer)
NEWS = 0x1031D1020                     # the news room manager pointer
REQUEST_NEWS = 0x1005D2D18             # RequestNews(news, force)
FLAG = 0x10332FB00                     # runtime byte, "browser seen open"


def bl(at, to):
    return struct.pack("<I", 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF))


HOOK_I00 = bytes.fromhex("883a40b9")   # ldr w8, [x20, #0x38]
HOOK_V1 = bl(HOOK, CAVE)
# ios/tools/asm/rr3_ios_news_poll.s linked at 0x102341f00 (build line there).
CODE_V1 = bytes.fromhex(
    "fd7bbfa9fd030091207a00d000f847f9200300b4080040f9081940f900013fd6"
    "a00200b409a442396a7f00d04a012c914b014039890000342b0080524b010039"
    "0d0000148b0100345f01003980740090001040f9800000b41fd400b921008052"
    "6e438a97950000b4a0f640f9400000b41f800039fd7bc1a8883a40b9c0035fd6")
assert len(CODE_V1) == 128 and CAVE + len(CODE_V1) <= CAVE_END
assert HOOK_V1 == bytes.fromhex("de106e94")
assert CODE_V1[0x60:0x64] == bl(CAVE + 0x60, REQUEST_NEWS)
assert CODE_V1[-8:-4] == HOOK_I00


class Part(c.Part):
    """Patched reads as `@v1` (as Android's contents())."""

    def state(self, d):
        st, _ = super().state(d)
        return (st, f"@v{LATEST}") if st == "patched" else (st, None)


PARTS = {"news-poll": Part([(HOOK, HOOK_I00, HOOK_V1), (CAVE, bytes(len(CODE_V1)), CODE_V1)])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
