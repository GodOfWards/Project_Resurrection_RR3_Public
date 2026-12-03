#!/usr/bin/env python3
"""Race Selector on iOS (RealRacing3 14.0.1): a Time Trial best per track and
car. The iOS twin of tools/rr3_selector_times.py v3 (issues #48, #106,
#725): the same behaviour and the same file,
<app>/Documents/race_selector_times.dat (`tools/rr3_selector_times.py list`
reads it). Every byte: ios/docs/details/ios-patch-details.md sections 23
(v2) and 49 (v3).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-15, issue #725): Android v3 (`selector-times@v3`,
default) and v2 (`--version 2`). Version 1.0 (2026-11-06, issue #399):
Android v2, reported as plain `selector-times` (builds with it keep
reading that way). Not tested on an iPhone.

Every Debug Race Selector race reuses debug event 18130, which keeps one
result record. The new code keeps that record in our file under the track
and the player's current car, and puts the one stored for the picked track
and car into event 18130 before the race starts.

  0x100a60b24  selector start, `bl 0x100628228` (START, c11def97)
               -> `bl 0x102b50010` (3bbd8394)
  0x100254f0c  leaderboard row setup 0x100254e04 (= Android 0xda2954),
               `bl 0x1003e8860` (554e0694) -> `bl 0x102b50448` (sel_gate,
               v3; 4feda394). For event 18130 it returns 1 without the
               call, so the player's own row doesn't sync the record with
               the server (CC sends no 18130 rows; the sync reset it to -1
               at every TT loading and results screen). Other events: the
               original call.
  0x102b50010  756 bytes (ios/tools/asm/rr3_ios_selector_times.s, sel_start;
               v3 changes 6 words of v2's) in the zero tail of the r-x
               __TEXT segment (after __oslogstring)
  0x102b50410  80 bytes (v3: fix, sel_gate at 0x102b50448), after
               rr3_ios_username.py v3's code (0x102b50310..0x102b50404),
               ending 0x102b50460. 0x102b50460..0x102b50480 stays zero;
               0x102b50480..0x102b50800 is mods/rr3_ios_gearbox.py's
               (2026-11-26; this area's bound was 0x102b50800 before).

v3 also writes the game's own "never raced" value, -1 (record +0..+0x17,
as its reset 0x100ab5ff4), for a new track and car, not 0 (the game's best
update 0x100ab6074 stores a lap only over -1 or a slower one), and turns a
loaded entry's bestResult/bestRaceTime/bestScore/completionTime of 0 into
-1 (heals v2 files). File version 2, unchanged.

`check` and `contents()`: v3 `selector-times@v3`, v2 `selector-times`.
`patch` writes v3 over i00 or v2; `--version 2` writes v2.

Usage:
  rr3_ios_selector_times.py check EXE
  rr3_ios_selector_times.py patch IN OUT [--version 2|3] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "selector-times"
VERSION = "1.1"
REQUIRES = []                       # the cave needs nothing switched off first
LATEST = 3
SITE = 0x100A60B24                  # selector start: bl START
GATE_SITE = 0x100254F0C             # leaderboard row: bl 0x1003e8860 (v3)
CAVE = 0x102B50010                  # sel_start, 756 bytes (v2 and v3)
EXT = 0x102B50410                   # v3: fix + sel_gate, 80 bytes (username v3 ends 0x102b50404)
# v2: ios/tools/asm/rr3_ios_selector_times.s at git a9af2b6 (tool v1.0)
CODE_V2 = bytes.fromhex(
    "ffc305d1fd7b16a9fd830591f35311a9f55b12a9f76313a9f96b14a9fb7315a9"
    "f30300aaf40301aaf50302aa880240b949da88521f01096b81100054083800b0"
    "083147f909d98cb90910f8370a7545f90b7945f90c0380d22a290c9b5f010beb"
    "420f00544a0140f90a0f00b45b4140b98022009131655397f603002a083800b0"
    "083147f900e11191b1317097e10314aa529d7d97f70300aa000480d22000a0f2"
    "3689dc97200d00b4f80300aaf2416a97e00300f9e0430091012080d2c2100050"
    "778bdc97e043009141100010c285dc971a0080d2600100b4f90300aae00318aa"
    "210080d2020480d22200a0f2e30319aac885dc97fa0300aae00319aa9b85dc97"
    "5f8300f10b020054080340b9494a8a52698aaa721f01096b61010054080740b9"
    "1f09007101010054080b40b91f011071a8000054090480d22919088b5f0309eb"
    "8a010054494a8a52698aaa72090300b949008052090700b91f0b00b909008012"
    "090f00b9091300b91f1700b91f0f00f9970400b4010f40b94102f837021340b9"
    "e00318aa3c000094600100b5080b40b91f0110716201005409050011090b00b9"
    "008300910018088b010f40b9021340b90108002900200091e10317aa3c000094"
    "e00318aae103162ae2031b2a2a000094a00000b401200091e00317aa34000094"
    "08000014ff0200b9ff0a00b9ff0e00b9ff1200b9ffc6003928008052e8ca0039"
    "160f00b91b1300b9e0430091210600707185dc97600100b4f90300aa080b40b9"
    "020480d24218088be00318aa210080d2e30319aa9b85dc97e00319aa4b85dc97"
    "e00318aa7685dc97e00313aae10314aae20315aaf35351a9f55b52a9f76353a9"
    "f96b54a9fb7355a9fd7b56a9ffc30591ea5f6b17080840b909800091000080d2"
    "480100342a2d40295f01016b6001427a61000054e00309aac0035fd629010191"
    "08050051f7ffff17c0035fd6282440a9082400a9282441a9082401a9282442a9"
    "082402a9281840f9081800f9c0035fd672620077620025732f726163655f7365"
    "6c6563746f725f74696d65732e64617400000000")
# v3: ios/tools/asm/rr3_ios_selector_times.s linked as its build line says:
# .text (sel_start, at CAVE) and .selext (fix, sel_gate, at EXT)
CODE_V3 = bytes.fromhex(
    "ffc305d1fd7b16a9fd830591f35311a9f55b12a9f76313a9f96b14a9fb7315a9"
    "f30300aaf40301aaf50302aa880240b949da88521f01096b81100054083800b0"
    "083147f909d98cb90910f8370a7545f90b7945f90c0380d22a290c9b5f010beb"
    "420f00544a0140f90a0f00b45b4140b98022009131655397f603002a083800b0"
    "083147f900e11191b1317097e10314aa529d7d97f70300aa000480d22000a0f2"
    "3689dc97200d00b4f80300aaf2416a97e00300f9e0430091012080d2c2100050"
    "778bdc97e043009141100010c285dc971a0080d2600100b4f90300aae00318aa"
    "210080d2020480d22200a0f2e30319aac885dc97fa0300aae00319aa9b85dc97"
    "5f8300f10b020054080340b9494a8a52698aaa721f01096b61010054080740b9"
    "1f09007101010054080b40b91f011071a8000054090480d22919088b5f0309eb"
    "8a010054494a8a52698aaa72090300b949008052090700b91f0b00b909008012"
    "090f00b9091300b91f1700b91f0f00f9970400b4010f40b94102f837021340b9"
    "e00318aa3c000094600100b5080b40b91f0110716201005409050011090b00b9"
    "008300910018088b010f40b9021340b90108002900200091e10317aa3c000094"
    "e00318aae103162ae2031b2a2a000094c00000b401200091e00317aa34000094"
    "880000940700001408008092e82200a9e80a00f9ffc6003928008052e8ca0039"
    "160f00b91b1300b9e0430091210600707185dc97600100b4f90300aa080b40b9"
    "020480d24218088be00318aa210080d2e30319aa9b85dc97e00319aa4b85dc97"
    "e00318aa7685dc97e00313aae10314aae20315aaf35351a9f55b52a9f76353a9"
    "f96b54a9fb7355a9fd7b56a9ffc30591ea5f6b17080840b909800091000080d2"
    "480100342a2d40295f01016b6001427a61000054e00309aac0035fd629010191"
    "08050051f7ffff17c0035fd6282440a9082400a9282441a9082401a9282442a9"
    "082402a9281840f9081800f9c0035fd672620077620025732f726163655f7365"
    "6c6563746f725f74696d65732e64617400000000")
EXT_V3 = bytes.fromhex(
    "09008012080040b948000035090000b9080840b948000035090800b9080c40b9"
    "48000035090c00b9081040b948000035091000b9c0035fd649da88523f00096b"
    "400000540361621720008052c0035fd6")
SEL_GATE = 0x102B50448
assert len(CODE_V2) == len(CODE_V3) == 756 and len(EXT_V3) == 80
assert CAVE + 756 <= 0x102B50310 and 0x102B50404 <= EXT and EXT + 80 <= 0x102B50460   # then 0x20 zero, gearbox
assert EXT_V3[SEL_GATE - EXT:SEL_GATE - EXT + 4] == bytes.fromhex("49da8852")   # mov w9, #18130
CODE = CODE_V3


def bl(at, to):
    return struct.pack("<I", 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF))


ORIGINAL = {SITE: bytes.fromhex("c11def97"),        # bl 0x100628228 (START)
            GATE_SITE: bytes.fromhex("554e0694"),   # bl 0x1003e8860
            CAVE: bytes(756), EXT: bytes(80)}
assert ORIGINAL[SITE] == bl(SITE, 0x100628228) and ORIGINAL[GATE_SITE] == bl(GATE_SITE, 0x1003E8860)


def image(v):
    """{address: bytes} for the original (0) or a version (2, 3)."""
    if v == 0:
        return dict(ORIGINAL)
    if v == 2:
        return {**ORIGINAL, SITE: bl(SITE, CAVE), CAVE: CODE_V2}
    return {SITE: bl(SITE, CAVE), GATE_SITE: bl(GATE_SITE, SEL_GATE), CAVE: CODE_V3, EXT: EXT_V3}


assert image(2)[SITE] == bytes.fromhex("3bbd8394") and image(3)[GATE_SITE] == bytes.fromhex("4feda394")


def version_of(d):
    """0 original, 2 or 3 patched, None unrecognised."""
    for v in (0, 2, 3):
        if all(c.get(d, a, len(w)) == w for a, w in image(v).items()):
            return v
    return None


class Times:
    def __init__(self):
        # (address, original, latest) for every address any version writes
        self.sites = [(a, ORIGINAL[a], w) for a, w in image(LATEST).items()]

    def state(self, d):
        v = version_of(d)
        if v is None:
            return "unknown", None
        if v == 0:
            return "original", None
        return "patched", None if v == 2 else f"@v{v}"     # v2 as tool v1.0 reported it

    def apply(self, d, a, restore):
        v = 0 if restore else (getattr(a, "version", None) or LATEST)
        if v not in (0, 2, 3):
            raise SystemExit("--version must be 2 or 3")
        for at, w in image(v).items():
            c.put(d, at, w)

    def plant(self, d):
        for at, w in ORIGINAL.items():
            c.put(d, at, w)

    def end(self):
        return max(a + len(w) for a, w in ORIGINAL.items())


PARTS = {"selector-times": Times()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--version", type=int, choices=(2, 3), default=LATEST,
                   help="2: Android v2 (tool v1.0, `selector-times`); "
                        "3 (default): Android v3, no leaderboard sync for 18130, never raced = -1")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
