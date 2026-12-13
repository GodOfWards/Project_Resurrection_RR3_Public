#!/usr/bin/env python3
"""OMP car contact switched on by the server, in libRealRacing3.so (v14.0.1,
arm64, develified build). Issue #471; research in analysis/omp-contact.md.
Guide: docs/omp-contact.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The switch ("contact on"): the game mode is OMP (0x18) and the StartMatch
10626 reply's field 6 (`omp+0x41c`) is not 0. Our CC sends 0 unless a week
asks for contact, so the patch changes nothing until the server turns it on.

v3 (`omp-contact@v3`, 2026-12-09, #1524): as v2, but "contact on" is bit 0
of field 6 only (`tbz`/`tbnz w8, #0` instead of `cbz`/`cbnz w8` at both
reads, cave words 14 and 26). Bit 1 is slipstream (omp-slipstream@v1) and
bit 2 the session-room marker (omp-session@v1); with v2 any set bit meant
contact on. `--version 2` still writes v2.

v2 (`omp-contact@v2`, 2026-11-16): in OMP races the rule set
`RuleSet_P2P_AntiGriefing` (tick 0xb2bdfc) sets every remote player's car
to collision mode 6 each frame (no contact, drawn faded), or 4 for lagging
players and cars in its ghost map. v2 makes the "normal" path use mode 0
(solid, collides, drawn at full opacity) when contact is on. Lagging
players stay ghosted (mode 4, Tom 2026-11-16). Player-vs-player hits are
scaled by `car_collision_force_percentage` (onlinemp.dat, 45 in ours)
whenever contact is on.

  0xb2c050  ldr w1,[x19,#0x50]  -> b 0xfed000  (cave_mode: 0 if on, else 6)
  0x1597624 ldrb w8,[x19,#0x690] -> b 0xfed044 (cave_force: +0x690 on a car
                                                or contact on -> scale)

v1 (`omp-contact@v1`, b57; tested 2026-11-15: no collisions) changed the
pair loop (0xb15808, 0xb15828, 0xb15844) and the pair check (0x1595ee4)
for network-controlled cars, which connected players are not. v2 keeps the
develified bytes there (patching a v1 lib to v2 puts them back).
`--version 1` still writes v1, for testing.

Cave 0xfed000..0xfed080 (32 words; v2 and v3 use 29, tools/asm/rr3_omp_contact.s),
the free end of the dead benchmark table filler 0xfec9c4..0xfede6c
(tables/lib-code-caves.csv, requires nothing). #639 uses 0xfed080..

Usage:
  rr3_omp_contact.py check LIB
  rr3_omp_contact.py patch IN OUT [--version N] [--restore]
IN may be develified, v1, v2 or v3, gzipped or not; OUT is written uncompressed
(or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 3
VERSIONS = (1, 2, 3)
REQUIRES = []                         # the cave needs nothing switched off first

NOP = 0xD503201F
CAVE = 0xFED000
CAVE_END = 0xFED080                   # #639 starts here
V1_PAIR_CHECK, V1_FORCE = CAVE, CAVE + 0x58
V2_MODE, V2_FORCE = CAVE, CAVE + 0x44


def b(at, to):
    return 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF)


# (address, develified word, v1 word, v2 word, v3 word)
SITES = [
    (0xB15808, 0x35FFFF2A, NOP, 0x35FFFF2A, 0x35FFFF2A),                        # cbnz w10, 0xb157ec
    (0xB15828, 0x34000109, b(0xB15828, 0xB15848), 0x34000109, 0x34000109),      # cbz w9, 0xb15848
    (0xB15844, 0x35FFFF49, NOP, 0x35FFFF49, 0x35FFFF49),                        # cbnz w9, 0xb1582c
    (0x1595EE4, 0x395B3288, b(0x1595EE4, V1_PAIR_CHECK), 0x395B3288, 0x395B3288),  # ldrb w8, [x20, #0x6cc]
    (0x1597624, 0x395A4268, b(0x1597624, V1_FORCE), b(0x1597624, V2_FORCE), b(0x1597624, V2_FORCE)),  # ldrb w8, [x19, #0x690]
    (0xB2C050, 0xB9405261, 0xB9405261, b(0xB2C050, V2_MODE), b(0xB2C050, V2_MODE)),       # ldr w1, [x19, #0x50]
]

CAVE_V1 = (
    0x395B3288, 0x395B3269, 0x35000068, 0x34000229, 0x14000002, 0x35000209, 0x90007C08,
    0xF942ED08, 0xF9400108, 0x52818F09, 0x72A00029, 0xB8696909, 0x7100613F, 0x54000101,
    0x90007C08, 0xF9456108, 0xF9400108, 0xB4000088, 0xB9441D08, 0x34000048, 0x1416A3AF,
    0x1416A3A8,
    0x395A4268, 0x35000108, 0x395A4288, 0x350000C8, 0x395B3268, 0x35000088, 0x395B3288,
    0x35000048, 0x1416A97B, 0x1416A96E)
CAVE_DEVELIFIED = (
    0x9100E10A, 0xF9001909, 0x3D800900, 0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0,
    0x94000790, 0x394063E8, 0x36000068, 0xF94017E0, 0x9438AAC9, 0x910043F8, 0x91002314,
    0xB0FF9E21, 0x0F030480, 0x52800028, 0x91030821, 0xAA1403E0, 0xA901FFFF, 0xF90017FF,
    0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B403, 0x90FF9CE8, 0x3DC3ED00, 0x52A80008,
    0xB90043E8, 0x3D800FE0, 0xF94002E8, 0xF94002A9)
# v2: cave_mode (0xfed000, 17 words) + cave_force (0xfed044, 12 words);
# the last 3 words keep their develified bytes.
CAVE_V2_CODE = (
    0xB9405261, 0x90007C08, 0xF942ED08, 0xF9400108, 0x52818F09, 0x72A00029, 0xB8696909,
    0x7100613F, 0x54000101, 0x90007C08, 0xF9456108, 0xF9400108, 0xB4000088, 0xB9441D08,
    0x34000048, 0x2A1F03E1, 0x17ECFC05,
    0x395A4268, 0x35000148, 0x395A4288, 0x35000108, 0x90007C08, 0xF9456108, 0xF9400108,
    0xB4000068, 0xB9441D08, 0x35000048, 0x1416A97E, 0x1416A971)
CAVE_V2 = CAVE_V2_CODE + CAVE_DEVELIFIED[len(CAVE_V2_CODE):]
# v3 (tools/asm/rr3_omp_contact.s): v2 with bit 0 only at the two field 6 reads.
V3_MODE_TEST, V3_FORCE_TEST = 14, 26                   # cave word indexes
CAVE_V3_CODE = list(CAVE_V2_CODE)
assert CAVE_V3_CODE[V3_MODE_TEST] == 0x34000048 and CAVE_V3_CODE[V3_FORCE_TEST] == 0x35000048
CAVE_V3_CODE[V3_MODE_TEST] = 0x36000048                # cbz w8, +8  -> tbz w8, #0, +8
CAVE_V3_CODE[V3_FORCE_TEST] = 0x37000048               # cbnz w8, +8 -> tbnz w8, #0, +8
CAVE_V3_CODE = tuple(CAVE_V3_CODE)
CAVE_V3 = CAVE_V3_CODE + CAVE_DEVELIFIED[len(CAVE_V3_CODE):]
assert len(CAVE_V1) == len(CAVE_DEVELIFIED) == len(CAVE_V2) == len(CAVE_V3) == 32 and CAVE + 4 * 32 == CAVE_END
assert CAVE + 4 * 17 == V2_FORCE


def image(version):
    """[(address, word)] for develified (0) or a version."""
    cave = (CAVE_DEVELIFIED, CAVE_V1, CAVE_V2, CAVE_V3)[version]
    return ([(a, words[version]) for a, *words in SITES]
            + [(CAVE + 4 * i, w) for i, w in enumerate(cave)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def version_of(d):
    """0 develified, 1-3 patched, None unrecognised."""
    for v in (0,) + VERSIONS:
        if all(struct.unpack_from("<I", d, a)[0] == w for a, w in image(v)):
            return v
    return None


def write(d, version):
    for a, w in image(version):
        struct.pack_into("<I", d, a, w)


def state(d):
    return {0: "develified (OMP opponents are always ghosted)",
            1: "patched v1 (pair loop / pair check for network cars when the server's StartMatch "
               "reply sets field 6; in game, opponents stay ghosted)",
            2: "patched v2 (OMP opponents solid and colliding, hits at the 45% scale, when the "
               "server's StartMatch reply sets field 6; lagging players stay ghosted; ghosted "
               "otherwise)",
            3: "patched v3 (as v2, with bit 0 of the StartMatch reply's field 6 only: bit 1 "
               "(slipstream) and bit 2 (session room) leave contact off)"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    v = version_of(d)
    return None if v is None else "" if v == 0 else f"omp-contact@v{v}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--version", type=int, choices=VERSIONS, default=VERSION,
                   help=f"write this version (default {VERSION}; 2 = any field 6 bit, 1 = b57's v1, for testing)")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("unexpected bytes at the sites (0xb15808, 0xb15828, 0xb15844, 0x1595ee4, "
                 "0x1597624, 0xb2c050) or the cave (0xfed000): not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    write(d, 0 if a.restore else a.version)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
