#!/usr/bin/env python3
"""Event leaderboards open on the Global tab instead of Friends, on iOS
(RealRacing3 14.0.1). The iOS twin of tools/rr3_lb_tab.py v1 (issue #609;
Android research: analysis/leaderboard-tabs.md).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-13): `patches` entry `lb-global`, as Android's v1
(only revisions carry @vN). One instruction, no code cave.

The leaderboard set-up 0x100254c84 (Android 0xda2780) takes the requested
tab in w6 (0 Global, 1 Friends, 2 Group). For 1 it copies the friends list
(FriendDetails records of 0x160 bytes, getter 0x1006242f8) and keeps
Friends only when the list is not empty (`cmp w20,#1` 0x100254d2c ..
`eor w20,w20,#1` 0x100254d88); then the check 0x1003c752c forces 0
(`csel w20,wzr,w20,ne` 0x100254d9c), and the open/redraw 0x100255398
(Android 0xda2e24; it looks up BTN_GLOBAL_ON / BTN_FRIENDS_ON / BTN_GROUP_ON)
is called with that tab.

Six calls to 0x100254c84, as on Android: five pass `mov w6,#0`
(0x1001bdae0, 0x1001bfd18, 0x10025b778, 0x10035c978, 0x1003d4330); one,
FrontEnd2::EventLeaderboardWithGroups' show function, passes its field
+0x3c0 (Android +0x3e0), set to 1 by its constructor (0x10025b9d4
`mov w8,#1`, 0x10025b9d8 `str w8,[x19,#0x3c0]`) and never written again
(the only other access in the class is the load below):

  0x10025b874  ldr x0, [x19, #0x3b8]
  0x10025b878  ldr w6, [x19, #0x3c0]     ; requested tab (always 1)
  0x10025b87c  add x1..x5, x19, ...       ; five adds, w6 not touched
  0x10025b890  bl  0x100254c84

Patch, 0x10025b878: 66c243b9 (`ldr w6,[x19,#0x3c0]`) -> e6031f2a
(`mov w6,wzr`, = Android's 0x2A1F03E6). The leaderboard opens on Global;
the field, the friends list, the logged-in state and the tab buttons are
untouched, so tapping Friends or Group works as before. Same bytes in i00
and i11-beta.

Usage:
  rr3_ios_lb_tab.py check EXE
  rr3_ios_lb_tab.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "lb-global"
VERSION = "1.0"
SITE = 0x10025B878
ORIG = bytes.fromhex("66c243b9")       # ldr w6, [x19, #0x3c0]
PATCH = bytes.fromhex("e6031f2a")      # mov w6, wzr
PARTS = {"lb-global": c.Part([(SITE, ORIG, PATCH)])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
