#!/usr/bin/env python3
"""AI lap-time bench for a test-only build, in libRealRacing3.so (v14.0.1,
arm64, develified build). Issue #1435; research in analysis/ai-lap-bench.md.
Guide: docs/ai-bench.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

NOT FOR PUBLIC BUILDS: every Debug Race Selector race becomes a bench race.

EA left a benchmark game mode in the lib, AiPerformanceMeasuringMode
(constructor 0xfeb4a4), built instead of any race's own mode when a flag
(byte 0x1fa0530) is set. Nothing in the lib sets it. In that mode every car
(the player's too) is AI-driven at skill 100 (profile `Benchmark100`) and
each car's lap times are appended to a CSV file. v1 (`ai-bench@v1`):

  0xb0896c  bl 0xfeb2b8     -> bl 0xfee444 (bench_setup: flag = the race is
                               not OMP (mode 0x18) and its event is 18130,
                               every Debug Race Selector race)
  0xb08970  bl 0xfeb314     -> nop          (w0 already the answer)
  0x14c10c8 bl 0xfeb31c     -> nop          (EA's career stepper off: with
                               the flag set it starts career events by
                               itself and stops the app at the end)
  0xfec034  mov w25,#100.0  -> mov w25, wzr (cars at 0 % upgrades: stock)
  0xfec638  cmp w24,#0x2a   -> b 0xfec6b4   (no profile change: Benchmark100
                               runs until the race is left; the eight
                               GripTest profiles never start)
  0xfec214, 0xfec398, 0xfec458, 0xfec894  bl fopen -> bl 0xfee498
                               (bench_fopen: files/doc/ai_bench_<name>,
                               /dev/null if that fails; EA's names are
                               relative and would give fwrite a NULL)
  0xb157e0  mov x23, xzr    -> b 0xfee4e4   (bench_pairs: the car pair
                               collision loop is skipped while the flag is
                               set: no car-to-car contact)

Cave 0xfee444..0xfee514 (52 words, tools/asm/rr3_ai_bench.s), right after
omp-slipstream@v1, in the free part of the dead benchmark filler
0xfedf4c..0xfeeb98 (tables/lib-code-caves.csv, requires nothing).

Output: files/doc/ai_bench_laptimes.csv, one line per car per lap,
"event id, profile name, lap, car field +0xa90, lap ms" (EA's format).
Untested in game.

Usage:
  rr3_ai_bench.py check LIB
  rr3_ai_bench.py patch IN OUT [--restore]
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

NOP = 0xD503201F
CAVE = 0xFEE444
CAVE_END = 0xFEE514
SETUP, FOPEN_CAVE, PAIRS = CAVE, CAVE + 0x54, CAVE + 0xA0


def b(at, to):
    return 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF)


def bl(at, to):
    return 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF)


# (address, develified word, v1 word)
SITES = [
    (0xB0896C, 0x94138A53, bl(0xB0896C, SETUP)),          # bl 0xfeb2b8 (the mode's static)
    (0xB08970, 0x94138A69, NOP),                          # bl 0xfeb314 (its flag)
    (0x14C10C8, 0x97ECA895, NOP),                         # bl 0xfeb31c (career stepper)
    (0xFEC034, 0x52A85919, 0x2A1F03F9),                   # mov w25, #0x42c80000 -> mov w25, wzr
    (0xFEC638, 0x7100AB1F, b(0xFEC638, 0xFEC6B4)),        # cmp w24, #0x2a (profile end)
    (0xFEC214, 0x9438AEB3, bl(0xFEC214, FOPEN_CAVE)),     # bl fopen ("laptimes.csv")
    (0xFEC398, 0x9438AE52, bl(0xFEC398, FOPEN_CAVE)),     # bl fopen ("aiperformancepos.csv")
    (0xFEC458, 0x9438AE22, bl(0xFEC458, FOPEN_CAVE)),     # bl fopen ("performancenodebynode.csv")
    (0xFEC894, 0x9438AD13, bl(0xFEC894, FOPEN_CAVE)),     # bl fopen ("aidecisions.csv")
    (0xB157E0, 0xAA1F03F7, b(0xB157E0, PAIRS)),           # mov x23, xzr (pair loop start)
]
CAVE_DEVELIFIED = (
    0xEB09011F, 0x54000222, 0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9, 0x3DC002A0,
    0xF9000D09, 0x3C808100, 0xA900FEBF, 0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A,
    0xF9001909, 0x3D800900, 0xF900E66A, 0x14000008, 0x910003E1, 0xAA1403E0, 0x94000272,
    0x394023E8, 0x36000068, 0xF9400FE0, 0x9438A5AB, 0x910003F7, 0x910022F5, 0x90FFA321,
    0x0F030480, 0x52800028, 0x9131A421, 0xAA1503E0, 0xA900FFFF, 0xF9000FFF, 0xA902FFFF,
    0xFD0013E0, 0xB90003E8, 0x9417AEE5, 0xB0FF9CE8, 0x3DC33500, 0xB90033FF, 0x3D800BE0,
    0xA95CA668, 0xEB09011F, 0x54000222, 0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9,
    0x3DC002A0, 0xF9000D09, 0x3C808100)
CAVE_V1 = (                           # tools/asm/rr3_ai_bench.s, linked at 0xfee444
    0xA9BF7BFD, 0x910003FD, 0x97FFF39B, 0x52800009, 0x52818F08, 0x72A00028, 0xB8686A68,
    0x7100611F, 0x54000120, 0x52827408, 0x72A00028, 0xF8686A68, 0xB40000A8, 0xB9400108,
    0x5288DA4A, 0x6B0A011F, 0x1A9F17E9, 0x39000009, 0x2A0903E0, 0xA8C17BFD, 0xD65F03C0,
    0xA9AD7BFD, 0x910003FD, 0xA90107E0, 0x940ADCD3, 0xAA0003E3, 0xF9400BE4, 0x910083E0,
    0xD2802001, 0x10000222, 0x9438ACDD, 0x910083E0, 0xF9400FE1, 0x9438A606, 0xB5000080,
    0x500001C0, 0xF9400FE1, 0x9438A602, 0xA8D37BFD, 0xD65F03C0, 0xD0007D88, 0x3954C108,
    0x35000068, 0xAA1F03F7, 0x17EC9CBC, 0x17EC9CEE, 0x69617325, 0x6E65625F, 0x255F6863,
    0x642F0073, 0x6E2F7665, 0x006C6C75)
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
    return {0: "develified (EA's AI benchmark mode never runs)",
            1: "patched v1 (TEST BUILD ONLY: every Debug Race Selector race is an AI bench race, "
               "stock cars, no contact, lap times to files/doc/ai_bench_laptimes.csv)"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    v = version_of(d)
    return None if v is None else "" if v == 0 else f"ai-bench@v{v}"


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
        sys.exit("unexpected bytes at the sites (" + ", ".join(hex(s[0]) for s in SITES)
                 + ") or the cave (0xfee444): not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    write(d, 0 if a.restore else VERSION)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
