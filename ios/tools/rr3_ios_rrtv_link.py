#!/usr/bin/env python3
"""Real Racing TV's VIEW CONTENT opens a link, on iOS (RealRacing3 14.0.1).
The iOS twin of tools/rr3_rrtv_link.py v2 (issues #918, #888; Android
research analysis/rrtv-view-content.md; Android guide docs/rrtv-link.md).
Every byte and how each twin was found: ios/docs/details/ios-patch-details.md
sections 59 (v1) and 68 (v2).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-26): writes `rrtv-link@v2`, as Android's v2;
`--version 1` writes v1 (`rrtv-link@v1`, v1.0, 2026-11-19). Not tested on
an iPhone.

The "REAL RACING TV" popup (CC's news answer 10748) shows VIEW CONTENT for
content items (type 2). Its click reaches the RRTV web helper 0x1001b9424
(Android 0xa648a4), which opens YouTube for videos (type 0/1, item string
2 = video id) but returns at once for content:

  0x1001b9570  cmp  w8, #2
  0x1001b9574  b.eq 0x1001b960c     ; content: return 1, nothing opens

v1 (`rrtv-link@v1`): a content item whose string 2 is not empty opens
string 2 as a URL in the phone's browser (cc::LaunchExternalBrowser
0x10170a87c, Android 0x1cbc61c). The server sends the URL per item (CC
`--news` message key `url`). Empty string 2: as before.

v2 (`rrtv-link@v2`): an rr3:// string 2 goes to the game itself, as the
debug menu's "Main Menu > Enter Deep Link" sends it (and browser-rr3's
cave): 0x100144888 parses it (Android 0xcd8768), 0x1007c0e6c(
0x100074d44(), cmd, params, 0) stores the command for the main menu
(Android 0x14c7a7c(0x10ab9c4(), ...)); not dispatched when there is no
game object. Other URLs open in the phone's browser as in v1.

  0x1001b9574  b.eq 0x1001b960c  ->  b 0x102b52100   (Android 0xa649fc)

Both versions' code starts at 0x102b52100 (ios/tools/asm/rr3_ios_rrtv_link.s),
in this tool's slot 0x102b52100..0x102b52200 of the __TEXT gap (zeros in
i00): v2 196 bytes, v1 40. No flag bytes.

Usage:
  rr3_ios_rrtv_link.py check EXE
  rr3_ios_rrtv_link.py patch IN OUT [--version 1|2] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "rrtv-link"
VERSION = "1.1"
LATEST = 2                             # rrtv-link@v2
REQUIRES = []                          # the cave needs nothing from another tool

SITE = 0x1001B9574                     # b.eq DONE after cmp w8 (item type), #2
CAVE = 0x102B52100
CAVE_END = 0x102B52200                 # end of this tool's slot
VIDEO = 0x1001B9578                    # the helper's video path (after the b.eq)
DONE = 0x1001B960C                     # the helper's "return 1"
EXT = 0x10170A87C                      # cc::LaunchExternalBrowser(const std::string&)
PARSE_LINK = 0x100144888               # "rr3://<cmd>/<params>" -> cmd, params (v2)
MAIN_MENU = 0x100074D44                # the MainMenuManager, 0 without a game (v2)
DISPATCH = 0x1007C0E6C                 # main-menu deep-link dispatcher (v2)
OP_DELETE = 0x102270F08                # operator delete (v2)


def b(at, to, link=False):
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF))


SITE_I00 = struct.pack("<I", 0x54000000 | (((DONE - SITE) >> 2) << 5))   # b.eq DONE: c0040054
# ios/tools/asm/rr3_ios_rrtv_link.s linked at 0x102b52100 (build line there).
CODE_V1 = bytes.fromhex(
    "400000541d9d5917885ec039890640f91f01007128b1889a680000b4e00314aa"
    "d7e1ae973a9d5917")
CODE_V2 = bytes.fromhex(
    "400000541d9d59178b5e4039681d0013890640f98a0240f91f01007129b18b9a"
    "4ab1949ae90400b43f1900f1630400544b0140b94c4e8e526c46a7727f010c6b"
    "c10300544b094079ece585527f010c6b41030054ff0301d1ff7f00a9ff0b00f9"
    "ffff01a9ff1700f9e00314aae1030091e2630091c5c95797f38a5497a00000b4"
    "e1030091e2630091e3031f2a38bb7197e85f403968003836e00340f95b7bdc97"
    "e8bf403968003836e00f40f9577bdc97ff03019103000014e00314aab0e1ae97"
    "139d5917")
CODE = CODE_V2
CAVE_LEN = len(CODE_V2)                # every version's image covers v2's bytes
assert len(CODE_V1) == 40 and len(CODE_V2) == 196 and CAVE + CAVE_LEN <= CAVE_END
assert SITE_I00 == bytes.fromhex("c0040054")
assert CODE_V1[4:8] == b(CAVE + 4, VIDEO) and CODE_V1[0x20:0x24] == b(CAVE + 0x20, EXT, True)
assert CODE_V1[0x24:0x28] == b(CAVE + 0x24, DONE)
assert CODE_V2[4:8] == b(CAVE + 4, VIDEO) and CODE_V2[0x74:0x78] == b(CAVE + 0x74, PARSE_LINK, True)
assert CODE_V2[0x78:0x7c] == b(CAVE + 0x78, MAIN_MENU, True)
assert CODE_V2[0x8c:0x90] == b(CAVE + 0x8c, DISPATCH, True)
assert CODE_V2[0x9c:0xa0] == b(CAVE + 0x9c, OP_DELETE, True)
assert CODE_V2[0xac:0xb0] == b(CAVE + 0xac, OP_DELETE, True)
assert CODE_V2[0xbc:0xc0] == b(CAVE + 0xbc, EXT, True) and CODE_V2[0xc0:0xc4] == b(CAVE + 0xc0, DONE)


def image(v):
    """{address: bytes} for i00 (0) or a version."""
    if v == 0:
        return {SITE: SITE_I00, CAVE: bytes(CAVE_LEN)}
    code = CODE_V1 if v == 1 else CODE_V2
    return {SITE: b(SITE, CAVE), CAVE: code + bytes(CAVE_LEN - len(code))}


def version_of(d):
    for v in (0, 1, 2):
        if all(c.get(d, a, len(w)) == w for a, w in image(v).items()):
            return v
    return None


# (address, i00, latest) for every address any version writes (tests, rr3_ios_build)
SITES = [(a, w, image(LATEST)[a]) for a, w in image(0).items()]


class RrtvLink:
    def __init__(self):
        self.sites = SITES

    def state(self, d):
        v = version_of(d)
        if v is None:
            return "unknown", None
        return ("original", None) if v == 0 else ("patched", f"@v{v}")

    def apply(self, d, a, restore):
        v = 0 if restore else (getattr(a, "version", None) or LATEST)
        if v not in (0, 1, 2):
            raise SystemExit("--version must be 1 or 2")
        for at, w in image(v).items():
            c.put(d, at, w)

    def plant(self, d):
        for at, w in image(0).items():
            c.put(d, at, w)

    def end(self):
        return max(a + len(w) for a, w in image(0).items())


PARTS = {"rrtv-link": RrtvLink()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--version", type=int, choices=(1, 2), default=LATEST,
                   help="2 (default): rr3:// links go to the game itself (Android v2); "
                        "1: every link to the phone's browser (v1.0, Android v1)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
