#!/usr/bin/env python3
"""Stop the main menu crash at driver level 4 on iOS (RealRacing3 14.0.1):
the upgrade discount pop-up reads a championship that isn't there. The
iOS twin of tools/rr3_discount_popup.py (issue #234). Every byte:
ios/docs/details/ios-patch-details.md section 19.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-06, issue #399). Not tested on an iPhone.

The pop-up update 0x100b4abf0 (= Android 0x1528f64) asks ChampionshipData
(lookup 0x100aad708, = Android 0x9a8cac) for the pop-up's championship and
reads its start (+0x50) and duration (+0x58) at 0x100b4ac70 without a null
check: without the data, a read at address 0x50 (the same crash as
Android). The patch adds the check, in place (9 words, no cave): no
championship = offer expired (+0xb = 1), as when an offer runs out. Two
slots are freed: `add x8,#0xc58` + `ldr x0,[x8]` become one
`ldr x0,[x8,#0xc58]` (0x100b4ac38 sets w22 = 1; x22 is saved in the
prologue and next written at 0x100b4ad48), and `mov x20,x0` + `mov w20,w20`
become one `mov w20,w0` (same value). iOS differs from Android here: its
`mov w20,w20` is needed (x20 comes from `mov x20,x0`), so the slot comes
from the `mov w20,w0` merge instead.

  0x100b4ac34  add x8,x8,#0xc58   -> ldr x0,[x8,#0xc58]   (08613191 -> 002d46f9)
  0x100b4ac38  ldr x0,[x8]        -> mov w22,#1           (000140f9 -> 36008052)
  0x100b4ac44  mov x20,x0         -> mov w20,w0           (f40300aa -> f403002a)
  0x100b4ac70  ldr x8,[x0,#0x50]  -> cbz x0,0x100b4ac88   (082840f9 -> c00000b4)
  0x100b4ac74  ldrsw x9,[x0,#0x58]-> ldr x8,[x0,#0x50]    (095880b9 -> 082840f9)
  0x100b4ac78  add x8,x8,x9       -> ldrsw x9,[x0,#0x58]  (0801098b -> 095880b9)
  0x100b4ac7c  mov w20,w20        -> add x8,x8,x9         (f403142a -> 0801098b)
  0x100b4ac84  cset w8,le         -> cset w22,le          (e8c79f1a -> f6c79f1a)
  0x100b4ac88  strb w8,[x19,#0xb] -> strb w22,[x19,#0xb]  (682e0039 -> 762e0039)

Usage:
  rr3_ios_discount_popup.py check EXE
  rr3_ios_discount_popup.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "discount-popup"
VERSION = "1.0"
SITES = [
    (0x100B4AC34, "08613191", "002d46f9"),
    (0x100B4AC38, "000140f9", "36008052"),
    (0x100B4AC44, "f40300aa", "f403002a"),
    (0x100B4AC70, "082840f9", "c00000b4"),
    (0x100B4AC74, "095880b9", "082840f9"),
    (0x100B4AC78, "0801098b", "095880b9"),
    (0x100B4AC7C, "f403142a", "0801098b"),
    (0x100B4AC84, "e8c79f1a", "f6c79f1a"),
    (0x100B4AC88, "682e0039", "762e0039"),
]
PARTS = {"discount-popup": c.Part([(a, bytes.fromhex(o), bytes.fromhex(n)) for a, o, n in SITES])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
