#!/usr/bin/env python3
"""OMP car contact switched on by the server, on iOS (RealRacing3 14.0.1).
The iOS twin of tools/rr3_omp_contact.py v2 (issue #471; Android research:
analysis/omp-contact.md, analysis/online-multiplayer.md). Every byte and
how each twin was found: ios/docs/details/ios-patch-details.md sections 50
(v1) and 52 (v2).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-19): writes `omp-contact@v2` (= Android v2);
`--version 1` still writes v1 (`omp-contact@v1`, v1.0, i13). `check` reads
i00, v1 and v2. Not tested on an iPhone.

"Contact on": the game mode ([game+0xff58], Android +0x10c78) is OMP (0x18)
and the StartMatch 10626 reply's field 6 (omp+0x41c, as on Android) is not
0. Our CC sends 0 unless a week asks for contact.

v2 (`omp-contact@v2`): in OMP races the rule set RuleSet_P2P_AntiGriefing
(tick 0x10049ed14, Android 0xb2bdfc) sets every remote player's car to
collision mode 6 each frame (no contact, drawn faded), or 4 for lagging
players and cars in its ghost map. v2 makes the "normal" path use mode 0
(solid, collides) when contact is on; lagging players stay ghosted (mode
4). Player-vs-player hits are scaled by car_collision_force_percentage
(onlinemp.dat, 45 in ours) whenever contact is on.

  0x10049ef78 ldr w1,[x19,#0x50]   -> b 0x102b4fc00  (cave_mode: 0 if on,
                                       else i00's mode; Android 0xb2c050)
  0x10098bb3c ldrb w8,[x19,#0x698] -> b 0x102b4fc38  (cave_force: i00's
                                       rule or contact on -> scale;
                                       Android 0x1597624)

v1 (`omp-contact@v1`, v1.0, in i13; on Android, tested 2026-11-15: no
collisions, as connected players are not network-controlled) changed the
pair loop (0x100097f5c, 0x100097f90) and the pair check (0x10098a668) for
network-controlled cars. v2 keeps i00's bytes there (patching a v1 file to
v2 puts them back).

Cave 0x102b4fc00 (v2: 104 bytes, v1: 120;
ios/tools/asm/rr3_ios_omp_contact.s) in this tool's slot
0x102b4fc00..0x102b4fc80 of the __TEXT gap after __eh_frame (zeros in
i00). No flag bytes. The slot ended at 0x102b50000 until 2026-11-26; its
unused tail 0x102b4fc80..0x102b50000 now holds rr3_ios_debug_menu.py
settings v9..v12's old song paths (no byte of this tool changed).

Usage:
  rr3_ios_omp_contact.py check EXE
  rr3_ios_omp_contact.py patch IN OUT [--version 1|2] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "omp-contact"
VERSION = "1.1"
REQUIRES = []                          # the cave needs nothing from another tool
LATEST = 2

CAVE = 0x102B4FC00
CAVE_END = 0x102B4FC80                 # end of this tool's slot (was 0x102b50000; the rest: debug-menu songs)
V1_PAIR_CHECK, V1_FORCE = CAVE, CAVE + 0x4C
V2_MODE, V2_FORCE = CAVE, CAVE + 0x38


def b(at, to):
    return struct.pack("<I", 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF))


LOOP_A = 0x100097F5C                   # tbnz w9, #0, 0x100097f40
LOOP_B = 0x100097F90                   # tbnz w9, #0, 0x100097f78
PAIR = 0x10098A668                     # ldrb w8, [x20, #0x6d8]
SCALE = 0x10098BB3C                    # ldrb w8, [x19, #0x698]
MODE = 0x10049EF78                     # ldr w1, [x19, #0x50] (anti-griefing tick)

# ios/tools/asm/rr3_ios_omp_contact.s linked at 0x102b4fc00 (build lines in that file).
CODE_V2 = bytes.fromhex(
    "615240b9083800d0083147f909eb9f52096969b83f610071e1000054083800b0"
    "087946f9880000b4081d44b948000034e1031f2ad23c6517"                  # cave_mode, 14 words
    "68625a394801003788625a391f050071e0000054083800b0087946f968000"
    "0b4081d44b948000035c5ef7817bbef7817")                              # cave_force, 12 words
CODE_V1 = bytes.fromhex(
    "88625b3969625b3968000037c901003602000014a9010037083800d0083147f9"
    "09eb9f52096969b83f610071e1000054083800b0087946f9880000b4081d44b9"
    "480000348dea7817c5eb7817"                                          # pair_check, 19 words
    "68625a392801003788625a391f050071c000005468625b398800003788625b39"
    "48000037c1ef7817b7ef7817")                                         # force_scale, 11 words
CAVE_LEN = max(len(CODE_V1), len(CODE_V2))
assert len(CODE_V2) == 104 and len(CODE_V1) == 120 and CAVE + CAVE_LEN <= CAVE_END
assert CODE_V1[V1_FORCE - CAVE:V1_FORCE - CAVE + 4] == bytes.fromhex("68625a39")
assert CODE_V2[V2_FORCE - CAVE:V2_FORCE - CAVE + 4] == bytes.fromhex("68625a39")
assert CODE_V2[:4] == bytes.fromhex("615240b9")

ORIGINAL = {
    LOOP_A: bytes.fromhex("29ff0737"),
    LOOP_B: bytes.fromhex("49ff0737"),
    PAIR: bytes.fromhex("88625b39"),
    SCALE: bytes.fromhex("68625a39"),
    MODE: bytes.fromhex("615240b9"),
    CAVE: bytes(CAVE_LEN),
}


def image(v):
    """{address: bytes} for i00 (0) or a version."""
    if v == 0:
        return dict(ORIGINAL)
    if v == 1:
        return {**ORIGINAL, LOOP_A: c.NOP, LOOP_B: c.NOP, PAIR: b(PAIR, V1_PAIR_CHECK),
                SCALE: b(SCALE, V1_FORCE), CAVE: CODE_V1 + bytes(CAVE_LEN - len(CODE_V1))}
    return {**ORIGINAL, SCALE: b(SCALE, V2_FORCE), MODE: b(MODE, V2_MODE),
            CAVE: CODE_V2 + bytes(CAVE_LEN - len(CODE_V2))}


def version_of(d):
    for v in (0, 1, 2):
        if all(c.get(d, a, len(w)) == w for a, w in image(v).items()):
            return v
    return None


class Contact:
    def __init__(self):
        # (address, original, latest) for every address any version writes
        self.sites = [(a, ORIGINAL[a], w) for a, w in image(LATEST).items()]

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
        for at, w in ORIGINAL.items():
            c.put(d, at, w)

    def end(self):
        return max(a + len(w) for a, w in ORIGINAL.items())


PARTS = {"omp-contact": Contact()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--version", type=int, choices=(1, 2), default=LATEST,
                   help="2 (default): contact through the anti-griefing collision mode (Android v2); "
                        "1: v1.0's pair loop / pair check for network cars (Android v1, i13)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
