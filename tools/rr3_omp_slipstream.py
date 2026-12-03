#!/usr/bin/env python3
"""OMP slipstream switched on by the server per match, in libRealRacing3.so
(v14.0.1, arm64, develified build). Issue #1254; research in
analysis/omp-nascar-mode.md. Guide: docs/omp-slipstream.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Every game mode answers "is slipstream on?" (vtable slot +0x68), asked
every frame by the car physics and the slipstream code (GameModeHelper
0xf1c450). In OMP the answer (0x1005e84) is only onlinemp.dat's
enable_slipstreaming (omp+0x3df, 0 in our file), one value for every OMP
race. v1 (`omp-slipstream@v1`) also answers yes when bit 1 of the
StartMatch 10626 reply's field 6 (omp+0x41c) is set, so our CC can turn
slipstream on per match (the NASCAR league, Tom 2026-11-30). Bit 0 of the
same field is contact (omp-contact@v2, which treats any field 6 != 0 as
contact: CC never sends bit 1 without bit 0).

  0x1005e90  ldrb w0,[x8,#0x3df] -> b 0xfee430
  0xfee430   ldrb w9,[x8,#0x3df]; ldr w0,[x8,#0x41c]; ubfx w0,w0,#1,#1;
             orr w0,w0,w9; ret            (tools/asm/rr3_omp_slipstream.s)

Cave 0xfee430..0xfee444 (5 words), the start of the free part of the dead
benchmark filler 0xfedf4c..0xfeeb98 (tables/lib-code-caves.csv, requires
nothing).

Usage:
  rr3_omp_slipstream.py check LIB
  rr3_omp_slipstream.py patch IN OUT [--restore]
IN may be develified or v1, gzipped or not; OUT is written uncompressed
(or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 1
VERSIONS = (1,)
REQUIRES = []                         # the cave needs nothing switched off first

SITE = 0x1005E90
CAVE = 0xFEE430
CAVE_END = 0xFEE444


def b(at, to):
    return 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF)


# (address, develified word, v1 word)
SITES = [(SITE, 0x394F7D00, b(SITE, CAVE))]        # ldrb w0, [x8, #0x3df]
CAVE_DEVELIFIED = (0xFD0013E8, 0xB90003E8, 0x9417AF0D, 0xFD0013E8, 0xA95CA668)
CAVE_V1 = (0x394F7D09, 0xB9441D00, 0x53010400, 0x2A090000, 0xD65F03C0)
assert CAVE + 4 * len(CAVE_V1) == CAVE_END == CAVE + 4 * len(CAVE_DEVELIFIED)


def image(version):
    """[(address, word)] for develified (0) or a version."""
    cave = (CAVE_DEVELIFIED, CAVE_V1)[version]
    return ([(a, words[version]) for a, *words in SITES]
            + [(CAVE + 4 * i, w) for i, w in enumerate(cave)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def version_of(d):
    """0 develified, 1 patched, None unrecognised."""
    for v in (0,) + VERSIONS:
        if all(struct.unpack_from("<I", d, a)[0] == w for a, w in image(v)):
            return v
    return None


def write(d, version):
    for a, w in image(version):
        struct.pack_into("<I", d, a, w)


def state(d):
    return {0: "develified (OMP slipstream only from onlinemp.dat enable_slipstreaming)",
            1: "patched v1 (OMP slipstream also when the server's StartMatch reply sets bit 1 "
               "of field 6)"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    v = version_of(d)
    return None if v is None else "" if v == 0 else f"omp-slipstream@v{v}"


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
        sys.exit("unexpected bytes at 0x1005e90 or the cave (0xfee430): not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    write(d, 0 if a.restore else VERSION)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
