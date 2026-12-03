#!/usr/bin/env python3
"""No crash when VP is added to a round with an empty listener, in RR3 iOS
(RealRacing3 14.0.1). The iOS twin of tools/mods/rr3_vp_listener.py v1
(issue #648). Every byte: ios/docs/details/ios-patch-details.md section 56.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Based on PhilouFox's mod (Discord, 2026-11-13); re-made by Project
Resurrection as our own patch. A mod's tool, so it lives in ios/tools/mods/
(ios/tools/mods/README.md); same rules as every iOS patch tool.

Version 1.0 (2026-11-19). Not tested on an iPhone.

RoundState's add-VP routine 0x100ab5658 (this, amount, type; = Android
0x9b4848) adds the amount to VP Other (+0x98, type 1) or VP Permanent
(+0x80, type 0), then calls every listener in its std::list of
std::function at this+8. An empty std::function went to 0x100ab57a8, `bl`
std::__throw_bad_function_call: the game crashed. That is what happens
when the debug menu's Championships > Season > Round > Add VP is tapped
(handler 0x1002d3320, call 0x1002d336c; = Android 0xa81a5c / 0xa81aa8).
This skips an empty listener and goes on with the next one:

  0x100ab5774  cbz x0, 0x100ab57a8 -> cbz x0, 0x100ab5784   (b40001a0 -> b4000080)

The same two words as Android's (the branch distances are the same).
Needed by rr3_ios_debug_menu.py `trim` v14 / v15 (Add VP).

Usage:
  rr3_ios_vp_listener.py check EXE
  rr3_ios_vp_listener.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_common as c  # noqa: E402

NAME = "vp-listener"
VERSION = "1.0"
SITE = 0x100AB5774
PARTS = {"vp-listener": c.Part([
    (SITE, bytes.fromhex("a00100b4"), bytes.fromhex("800000b4")),   # cbz x0, throw -> cbz x0, next listener
])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    """`patches` entry: 'vp-listener' (v1; only revisions carry @vN), '' none, None unrecognised."""
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
