#!/usr/bin/env python3
"""Skip the tutorials for a new player, on iOS (RealRacing3 14.0.1). The
iOS twin of tools/rr3_skip_tutorial.py v1 (issue #429). Every byte:
ios/docs/details/ios-patch-details.md section 29.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-08): skip-tutorial (= Android v1).

At first start the splash step 0x10072bd98 (= Android 0x13cead0) decides,
for a new player (tutorial state Character+4 == 0), between EA's own
auto-skip 0x1002bbccc (= Android 0xa69ff4) and the Rookie Championship
onboarding (0x10072be98..). The choice reads a byte (0x103250ae5) that
nothing writes, so the onboarding always runs. 0x1002bbccc marks the
service/upgrade tips seen, gives the Nissan Silvia S15 (car 0x72 = 114)
when the garage is empty, marks the tutorial quests done (0x1009c613c),
runs CareerHelper::CompleteTutorial (0x1006a5c38, state 20), calls
0x1002b9528 and ends in a tail call to 0x100645574 (Android: save; not
read on iOS). 0x1002b9528 is a developer money grant (5,000,000 with type 2,
source 3, as Android 0xa675a8). v1 takes the skip and drops the money:

  0x10072be80  b.ne 0x10072be98 -> nop   (c1000054 -> 1f2003d5)
  0x1002bbdec  bl   0x1002b9528 -> nop   (cff5ff97 -> 1f2003d5)

Android tests the byte with `cbz w8` (0x13ceb84); iOS with
`cmp w8,#1; b.ne`, so the nop is on the b.ne. A player whose tutorial
state is not 0 (existing save) never reaches the patched branch.
0x1002bbccc has one caller (0x10072be84); 0x1002b9528 keeps its two debug
menu callers (0x1002b9234, 0x1002b9274).

Usage:
  rr3_ios_skip_tutorial.py check EXE
  rr3_ios_skip_tutorial.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "skip-tutorial"
VERSION = "1.0"
SPLASH_SKIP = 0x10072BE80   # b.ne 0x10072be98 (onboarding) in the splash step
NO_MONEY = 0x1002BBDEC      # bl 0x1002b9528 (developer money) in the auto-skip
PARTS = {"skip-tutorial": c.Part([
    (SPLASH_SKIP, bytes.fromhex("c1000054"), c.NOP),
    (NO_MONEY, bytes.fromhex("cff5ff97"), c.NOP),
])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
