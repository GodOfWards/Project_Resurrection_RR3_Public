#!/usr/bin/env python3
"""OMP live position per class, in libRealRacing3.so (v14.0.1, arm64,
develified build). Issue #831 (#327 decision D4); research in
analysis/online-multiplayer.md, "Live race position per class" (#795).
Guide: docs/omp-class-position.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

In a multiclass OMP race, the HUD position ("3rd") shows the player's
place among the cars of their own class instead of the whole grid. The
class of each player comes from the MP server, one number per roster slot
in LOBBY_SETTINGS (msg 6). With no class sent (every slot 0, today's MP
and every room that isn't multiclass) the HUD shows the overall position,
as develified. Career and every other mode are unchanged.

v1 (`omp-classpos@v1`):

  0x1017b30  bl 0xf6fef8  -> bl 0xfed4cc   (the ranking's HUD position call,
                                           StandardHud::SetPosition)

Cave 0xfed4cc..0xfed5d0 (65 words, tools/asm/rr3_omp_classpos.s): if the
game mode is OMP (0x18) and the MP game object exists, it builds a class
per car from the roster (slot -> car index through 0x12e7e4c) and calls
the setter with 1 + the number of same-class cars ahead; otherwise it
calls the setter unchanged. The overall rank (R+0x28), the sort, event 10,
results and payouts stay overall. In the free end of the dead benchmark
table filler 0xfec9c4..0xfede6c (tables/lib-code-caves.csv, requires
nothing), after #783's update-link (0xfed480..0xfed4cc).

CLASS_FIELD (#831 Q1, final 2026-11-23): the roster slot field the class
is read from, 0x2e4 (msg 6 flag bit 11, no reader in the lib). MP sends
the class there (v0.35 and later). Tested in b58 alpha.

Usage:
  rr3_omp_classpos.py check LIB
  rr3_omp_classpos.py patch IN OUT [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 1
REQUIRES = []                         # the cave needs nothing switched off first

# The roster slot field carrying the class (#831 Q1): 0x2e4, msg 6 bit 11
# (final, Tom 2026-11-23). Keep tools/asm/rr3_omp_classpos.s's CLASS_FIELD
# (--defsym) and the iOS tool the same.
CLASS_FIELD = 0x2E4

HOOK = 0x1017B30                      # bl SETPOS in the ranking 0x10177e4
CAVE = 0xFED4CC                       # classpos
SETPOS = 0xF6FEF8                     # StandardHud::SetPosition(hud, car, pos, n)
LOOKUP = 0x12E7E4C                    # mp slot -> car index (-1: none)


def b(at, to, link=False):
    return (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF)


def ldr_class():
    """ldr w9, [x23, #CLASS_FIELD]"""
    assert CLASS_FIELD % 4 == 0 and 0 <= CLASS_FIELD < 0x308
    return 0xB9400000 | (CLASS_FIELD >> 2) << 10 | 23 << 5 | 9


# (address, develified word, v1 word)
SITES = [(HOOK, b(HOOK, SETPOS, True), b(HOOK, CAVE, True))]

CLASS_AT = 35                         # index of the CLASS_FIELD load in the cave
CAVE_V1 = (
    0x90007C09, 0xF942ED29, 0xF9400129, 0x52818F0A, 0x72A0002A, 0xB86A692A, 0x7100615F,
    0x54000721, 0xF96A612A, 0xB40006EA, 0xF940C54A, 0xB40006AA, 0xA9B17BFD, 0x910003FD,
    0xA90107E0, 0xA9025BE3, 0xA90363F7, 0xAA0A03F6, 0x910103E9, 0x528002CA, 0xF800853F,
    0x7100054A, 0x54FFFFC1, 0x910562D7, 0x52800578, 0x394712E8, 0x34000188, 0xAA1603E0,
    0xAA1703E1, 0x940BEA43, 0xB9401A68, 0x6B08001F, 0x540000C2, 0x7100AC1F, 0x54000082,
    ldr_class(), 0x910103EA, 0xB8205949, 0x910C22F7, 0x71000718, 0x54FFFE21, 0x910103EA,
    0xB8747AA8, 0x2A1F03EC, 0x7100AD1F, 0x54000042, 0xB868594C, 0x52800022, 0xAA1F03EB,
    0xEB14017F, 0x54000142, 0xB86B7AA8, 0x9100056B, 0x2A1F03E9, 0x7100AD1F, 0x54000042,
    0xB8685949, 0x6B0C013F, 0x1A821442, 0x17FFFFF6, 0xA94107E0, 0xA9425BE3, 0xA94363F7,
    0xA8CF7BFD, 0x17FE0A4B)
CAVE_DEVELIFIED = (
    0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100, 0xA900FE9F, 0xF900029F, 0xF9400949,
    0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF90002EA, 0x14000008, 0x910043E1,
    0xAA1303E0, 0x94000655, 0x394063E8, 0x36000068, 0xF94017E0, 0x9438A98E, 0x910043F8,
    0x91002314, 0x90FFA541, 0x0F030480, 0x52800028, 0x91338021, 0xAA1403E0, 0xA901FFFF,
    0xF90017FF, 0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B2C8, 0x90FF9CE8, 0x3DC22100,
    0x52A80008, 0xB90043E8, 0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222,
    0xB94013E9, 0x9100830A, 0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100,
    0xA900FE9F, 0xF900029F, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900,
    0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0, 0x94000628, 0x394063E8, 0x36000068,
    0xF94017E0, 0x9438A961)
CAVE_END = CAVE + 4 * len(CAVE_V1)    # 0xfed5d0
assert len(CAVE_V1) == len(CAVE_DEVELIFIED) == 65
assert CAVE_V1[29] == b(CAVE + 29 * 4, LOOKUP, True)
assert CAVE_V1[-1] == b(CAVE_END - 4, SETPOS)


def image(version):
    """[(address, word)] for develified (0) or a version."""
    cave = CAVE_DEVELIFIED if version == 0 else CAVE_V1
    return ([(a, dev if version == 0 else new) for a, dev, new in SITES]
            + [(CAVE + 4 * i, w) for i, w in enumerate(cave)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def version_of(d):
    """0 develified, 1 patched, None unrecognised."""
    for v in (0, 1):
        if all(struct.unpack_from("<I", d, a)[0] == w for a, w in image(v)):
            return v
    return None


def write(d, version):
    for a, w in image(version):
        struct.pack_into("<I", d, a, w)


def state(d):
    return {0: "develified (the OMP HUD shows the overall position)",
            1: f"patched v1 (the OMP HUD shows the position in the player's class, "
               f"class from roster slot +{CLASS_FIELD:#x})"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    return {0: "", 1: "omp-classpos@v1"}.get(version_of(d))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("unexpected bytes at the site (0x1017b30) or the cave (0xfed4cc): "
                 "not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    write(d, 0 if a.restore else VERSION)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
