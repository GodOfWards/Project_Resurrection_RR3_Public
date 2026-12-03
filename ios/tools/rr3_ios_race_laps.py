#!/usr/bin/env python3
"""Race Selector on iOS (RealRacing3 14.0.1): the lap slider goes to 99 and
the race lap clamp to 99. The iOS twin of tools/rr3_race_laps.py. Every
byte: ios/docs/details/ios-patch-details.md section 21.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-06, issue #399). Not tested on an iPhone.

  0x10024af30  slider range (DebugRaceSelectScreen setup; widget 20040,
               SetRange 0x10054b5c4) `mov w2,#10` -> `mov w2,#99`
  0x10007b424  SetRaceLapCount 0x10007b408 (its only string: "The lap count,
               %d, is too large", game_share.cpp:2773, as on Android)
               `cmp w1,#0x15` -> `cmp w1,#0x64`
  0x10007b42c  its clamp `mov w20,#0x14` -> `mov w20,#0x63`
iOS keeps the logged and the clamped value in one register (w20), so it
has two clamp sites where Android has three.

Usage:
  rr3_ios_race_laps.py check EXE
  rr3_ios_race_laps.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "race-laps"
VERSION = "1.0"
PARTS = {"race-laps": c.Part([
    (0x10024AF30, bytes.fromhex("42018052"), bytes.fromhex("620c8052")),   # mov w2,#10   -> #99
    (0x10007B424, bytes.fromhex("3f540071"), bytes.fromhex("3f900171")),   # cmp w1,#0x15 -> #0x64
    (0x10007B42C, bytes.fromhex("94028052"), bytes.fromhex("740c8052")),   # mov w20,#0x14 -> #0x63
])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
