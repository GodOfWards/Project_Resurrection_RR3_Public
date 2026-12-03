#!/usr/bin/env python3
"""OMP live position per class, on iOS (RealRacing3 14.0.1). The iOS twin
of tools/rr3_omp_classpos.py v1 (issue #831, #327 decision D4; Android
research: analysis/online-multiplayer.md, "Live race position per class";
Android guide docs/omp-class-position.md). Every byte and how each twin was
found: ios/docs/details/ios-patch-details.md section 57.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-19): `patches` entry `omp-classpos@v1`, as Android's.
Not tested on an iPhone.

In a multiclass OMP race, the HUD position ("3rd") shows the player's
place among the cars of their own class instead of the whole grid. The
class of each player comes from the MP server, one number per roster slot
in LOBBY_SETTINGS (msg 6). With no class sent (every slot 0, today's MP
and every room that isn't multiclass) the HUD shows the overall position,
as i00. Career and every other mode are unchanged.

  0x100492700  bl 0x10040baa0 -> bl 0x102b51d00  (the ranking's HUD position
                                call, StandardHud::SetPosition; Android
                                0x1017b30 -> 0xf6fef8)

Cave 0x102b51d00..0x102b51dfc (63 words, ios/tools/asm/rr3_ios_omp_classpos.s)
in this tool's slot 0x102b51d00..0x102b52000 of the __TEXT gap (zeros in
i00): if the game mode ([game+0xff58]) is OMP (0x18) and mp
([[game+0x47a0]+0x188]) exists, it builds a class per car from the roster
(slot -> car index through 0x100610398) and calls the setter with 1 + the
number of same-class cars ahead; otherwise it calls the setter unchanged.
The overall rank, the sort, results and payouts stay overall. No flag
bytes.

CLASS_FIELD (#831 Q1, final 2026-11-23, the same as Android's): the roster
slot field the class is read from, 0x2e4 (msg 6 flag bit 11). MP sends the
class there (v0.35 and later).

Usage:
  rr3_ios_omp_classpos.py check EXE
  rr3_ios_omp_classpos.py patch IN OUT [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "omp-classpos"
VERSION = "1.0"
REQUIRES = []                          # the cave needs nothing from another tool

# The roster slot field carrying the class (#831 Q1): 0x2e4, msg 6 bit 11
# (final, Tom 2026-11-23), as tools/rr3_omp_classpos.py.
# Keep ios/tools/asm/rr3_ios_omp_classpos.s's CLASS_FIELD (--defsym) the same.
CLASS_FIELD = 0x2E4

HOOK = 0x100492700                     # bl SETPOS in the ranking
CAVE = 0x102B51D00
CAVE_END = 0x102B52000                 # end of this tool's slot (update-link follows)
SETPOS = 0x10040BAA0                   # StandardHud::SetPosition(hud, car, pos, n)
LOOKUP = 0x100610398                   # mp slot -> car index (-1: none)
GAMEPTR = 0x103251E60


def bl(at, to):
    return struct.pack("<I", 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF))


def ldr_class():
    """ldr w9, [x23, #CLASS_FIELD]"""
    assert CLASS_FIELD % 4 == 0 and 0 <= CLASS_FIELD < 0x308
    return struct.pack("<I", 0xB9400000 | (CLASS_FIELD >> 2) << 10 | 23 << 5 | 9)


CLASS_AT = 33                          # index of the CLASS_FIELD load in the cave
# ios/tools/asm/rr3_ios_omp_classpos.s linked at 0x102b51d00 (build line in that file),
# with the word at CLASS_AT taken from CLASS_FIELD.
_CODE = bytes.fromhex(
    "09380090293147f90aeb9f522a696ab85f610071210700542ad163f9ea0600b4"
    "4ac540f9aa0600b4fd7bb1a9fd030091e00701a9e35b02a9f76303a9f6030aaa"
    "e9030191ca0280523f8500f84a050071c1ffff54d762059178058052e8124739"
    "88010034e00316aae10317aa8bf96a97681a40b91f00086bc20000541fac0071"
    "82000054e9e642b9ea030191495920b8f7220c911807007121feff54ea030191"
    "a87a74b8ec031f2a1fad0071420000544c5968b822008052eb031faa7f0114eb"
    "42010054a87a6bb86b050091e9031f2a1fad007142000054495968b83f010c6b"
    "4214821af6ffff17e00741a9e35b42a9f76343a9fd7bcfa82ae76217")
CODE = _CODE[:4 * CLASS_AT] + ldr_class() + _CODE[4 * CLASS_AT + 4:]
assert len(CODE) == 252 and CAVE + len(CODE) <= CAVE_END
assert CODE[4 * 27:4 * 28] == bl(CAVE + 4 * 27, LOOKUP)
assert CODE[-4:] == struct.pack("<I", 0x14000000 | (((SETPOS - (CAVE + len(CODE) - 4)) >> 2) & 0x3FFFFFF))

SITES = [
    (HOOK, bl(HOOK, SETPOS), bl(HOOK, CAVE)),   # e8e4fd97 -> 80fd9a94
    (CAVE, bytes(len(CODE)), CODE),
]


class ClassPos(c.Part):
    """One revision so far; `check` names it `@v1` as Android's contents() does."""

    def state(self, d):
        st, _ = super().state(d)
        return st, "@v1" if st == "patched" else None


PARTS = {"omp-classpos": ClassPos(SITES)}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
