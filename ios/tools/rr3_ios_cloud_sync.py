#!/usr/bin/env python3
"""Cloud save kept in step between phones, on iOS (RealRacing3 14.0.1).
The iOS twin of tools/rr3_cloud_sync.py v1 (issue #1097, part 1 of #979:
D3, D4, D14; Android guide docs/cloud-sync.md, every Android byte:
docs/details/cloud-sync-details.md). Every iOS byte and how each twin was
found: ios/docs/details/ios-patch-details.md, section 69.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-26): `cloud-sync=timer+pause`. Not tested on an
iPhone.

Android's three parts and their iOS twins:

  timer       the automatic upload every 4 h instead of 12 h (D3):
              0x1017021ec  mov w9, #0xa8c0 (43,200 s) -> mov w9, #0x3840 (14,400 s)
              in cc::GameSaveManager::QueueUpload (0x101702188; Android
              0x1ce849c in 0x1ce842c). Never 0: the upload's own syncs
              would trigger it again, in a loop.
  startcheck  NOT NEEDED ON iOS, so no part: the save loader (0x10013ab90,
              Android 0xccef08) sets m_bPromptToDownloadCloudSave on every
              successful load (0x10013ac08..0x10013ac28) with no Android
              TV test, which is what Android's part adds. iPhones already
              send the cloud list (47) after every start.
  pause       an upload when the game goes to the background (D3), skipped
              when the last upload is under 5 minutes old (D14):
              0x10092cf64  b 0x10008f2f4 -> b 0x101bec80c
              the tail call ending the app delegate's
              applicationWillResignActive: (0x10092cf30) into the game's
              pause function (Android 0x1405348), which writes the save.
              The cave 0x101bec80c..0x101bec8bc (176 bytes;
              ios/tools/asm/rr3_ios_cloud_sync.s) calls it, then runs the
              Settings button's QueueUpload(1, 1, 0, 1) with an empty
              callback and sends the sync, then returns. In the
              coordinator's slot 0x101bec80c..0x101bec940 (zero padding
              before the Keccak round constants). No flag bytes.

Usage:
  rr3_ios_cloud_sync.py check EXE
  rr3_ios_cloud_sync.py patch IN OUT [--parts timer,pause] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "cloud-sync"
VERSION = "1.0"
REQUIRES = []                          # the cave needs nothing from another tool

TIMER = 0x1017021EC                    # mov w9, #interval in GameSaveManager::QueueUpload
PAUSE = 0x10092CF64                    # b PAUSE_SAVE: end of applicationWillResignActive:
PAUSE_SAVE = 0x10008F2F4               # the game's pause function (writes the save)
CC_INSTANCE = 0x103287FF0              # cc::Cloudcell::Instance
CAVE = 0x101BEC80C
CAVE_END = 0x101BEC940                 # end of this tool's slot
INTERVAL = 14400                       # 4 h (EA: 43,200 s = 12 h)
SKIP = 300                             # D14: no pause upload within 5 minutes


def b(at, to, link=False):
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF))


def movz_w9(imm):
    return struct.pack("<I", 0x52800009 | (imm << 5))


TIMER_I00 = movz_w9(43200)             # 09189552
TIMER_V1 = movz_w9(INTERVAL)           # 09088752
PAUSE_I00 = b(PAUSE, PAUSE_SAVE)       # e488dd17
PAUSE_V1 = b(PAUSE, CAVE)
# ios/tools/asm/rr3_ios_cloud_sync.s linked at 0x101bec80c (build line there).
CODE = bytes.fromhex(
    "ff4301d1fd7b03a9f65f04a9fdc30091b68a9297c8b400f008c13f91160140f9"
    "160400b4c80240f9082940f9e00316aa00013fd6600300b4f70300aac80240f9"
    "08b540f9e00316aa00013fd6e81241b908b104110101631e0020611e24020054"
    "ff0f00f9e80240f9081d40f9e00317aa2100805222008052e3031f2a24008052"
    "e503009100013fd6c0000036c0e640f9800000b4080040f9081140f900013fd6"
    "f65f44a9fd7b43a9ff430191c0035fd6")
assert TIMER_I00 == bytes.fromhex("09189552") and TIMER_V1 == bytes.fromhex("09088752")
assert PAUSE_I00 == bytes.fromhex("e488dd17")
assert len(CODE) == 176 and CAVE + len(CODE) <= CAVE_END
assert CODE[0x10:0x14] == b(CAVE + 0x10, PAUSE_SAVE, True)
assert CODE[0x50:0x54] == struct.pack("<I", 0x11000108 | (SKIP << 10))   # add w8, w8, #300


class Part(c.Part):
    """`check` names no revision (only revisions carry @vN, as Android)."""


PARTS = {
    "timer": Part([(TIMER, TIMER_I00, TIMER_V1)]),
    "pause": Part([(PAUSE, PAUSE_I00, PAUSE_V1), (CAVE, bytes(len(CODE)), CODE)]),
}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
