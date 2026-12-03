#!/usr/bin/env python3
"""The VIP offer pops up after buying any (paid) car, in RR3 iOS
(RealRacing3 14.0.1). The iOS twin of tools/mods/rr3_vip_always.py v1.
Every byte: ios/docs/details/ios-patch-details.md section 53.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Based on PhilouFox's mod (lib v15j, Discord, 2026-11-19); re-made by
Project Resurrection as our own patch. A mod's tool, so it lives in
ios/tools/mods/ (ios/tools/mods/README.md). **PhilouFox's permission is
not yet recorded (#931): this doesn't ship until it is.**

Version 1.0 (2026-11-19). Not tested on an iPhone.

After a purchase, the car purchase screen's handler (frame at 0x10021d0ac;
= Android 0xd65758, the same strings: "Premium Unlock", "Free Sale",
"Purchase Referrer", "Car Purchase", "Credit Type") offers VIP only if
  - game feature 0x21 is on (0x10021dbe0 `bl 0x10016d020`, w1 = 0x21),
  - the character's byte +0x1c was already set ([sp+0x20], stored at
    0x10021d558 from the getter 0x1005e9ed4 `ldrb w0,[x0,#0x1c]`; set to 1
    after the first purchase at 0x10021dbbc),
  - the handler's second argument w2 ([sp+0x24], stored at 0x10021d160)
    is 0.
iOS computes `byte AND (w2 XOR 1)` where Android has `bic`; this drops the
w2 condition the same way:

  0x10021dbec  eor w8, w8, #1  -> mov w8, #1   (08010052 -> 28008052)

so `and w8, w20, w8` is the byte's bit 0, as Android's `tbz w20, #0` after
its nop.

Usage:
  rr3_ios_vip_always.py check EXE
  rr3_ios_vip_always.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_common as c  # noqa: E402

NAME = "vip-always"
VERSION = "1.0"
SITE = 0x10021DBEC
PARTS = {"vip-always": c.Part([
    (SITE, bytes.fromhex("08010052"), bytes.fromhex("28008052")),   # eor w8,w8,#1 (offer only if w2 == 0) -> mov w8,#1
])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    """`patches` entry: 'vip-always' (v1; only revisions carry @vN), '' none, None unrecognised."""
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
