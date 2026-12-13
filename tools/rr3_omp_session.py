#!/usr/bin/env python3
"""OMP session rooms (Practice and Qualy runs), in libRealRacing3.so
(v14.0.1, arm64, develified build). Issue #1524 (S10 step 1); research in
analysis/race-sessions.md §7, §8 and §9. Guide: docs/omp-session.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The switch ("session run"): bit 2 of the StartMatch 10626 reply's field 6
(`omp+0x41c`), which CC sets in a session's Practice and Qualy runs only,
and the game mode is OMP (0x18). Bit 0 of the same field is contact
(omp-contact@v3, which reads bit 0 only: required), bit 1 slipstream.
Without bit 2 every hook runs the develified code. Untested in game.

v1 (`omp-session@v1`, 2026-12-09):

  0xf7add0  b.lt 0xf7ae10      -> b cave_check5  StartMatch check 5: a run
            may start with this phone alone (§7.1)
  0x10046dc cmp w25, w8        -> b cave_forfeit  no forfeit end and no 30 s
            finish timer when the others are gone or finished; the 15 s
            idle disqualification stays (§7.2)
  0x1002e1c ldrb w9,[x20,#1]   -> b cave_mark  a corner cut or an off-track
            marks the lap (penalty object +0x2 = 1); wall damage alone
            doesn't (§8.3, decision 15)
  0x102dc70 ldr w8,[x19,#0x64] -> b cave_void  a marked lap (and the next)
            never becomes the local car's best, so msg 54 and 14 never send
            it (§8.5)
  0x10041bc strh wzr,[x0]      -> str wzr,[x0]  the penalty object's ctor
            also clears the mark bytes +0x2..+0x3 (§8.4; no cave)
  0xf2b5f0  adrp x22, GOT      -> b cave_pay  the OMP race-end payout pays
            0 R$ and 0 fame (§9, decision 21)

Cave 0x987ec0..0x988000 (80 words, all of its free part;
tools/asm/rr3_omp_session.s), the zero padding before .text
(tables/lib-code-caves.csv 0x9876c4..0x988000, requires nothing).

Usage:
  rr3_omp_session.py check LIB
  rr3_omp_session.py patch IN OUT [--restore]
IN may be develified or v1 at these sites, gzipped or not, and must have
omp-contact@v3 (rr3_omp_contact.py patch first); OUT is written
uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

VERSION = 1
VERSIONS = (1,)
REQUIRES = ["rr3_omp_contact.py v3"]  # bit 0 only; the cave itself needs nothing switched off
CONTACT_MIN = 3

CAVE = 0x987EC0
CAVE_END = 0x988000
CHECK5, FORFEIT, MARK, VOID, PAY = 0x987EC0, 0x987ED4, 0x987F20, 0x987F54, 0x987FD4


def b(at, to):
    return 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF)


# (address, develified word, v1 word)
SITES = [
    (0xF7ADD0, 0x5400020B, b(0xF7ADD0, CHECK5)),      # b.lt 0xf7ae10
    (0x10046DC, 0x6B08033F, b(0x10046DC, FORFEIT)),   # cmp w25, w8
    (0x1002E1C, 0x39400689, b(0x1002E1C, MARK)),      # ldrb w9, [x20, #0x1]
    (0x102DC70, 0xB9406668, b(0x102DC70, VOID)),      # ldr w8, [x19, #0x64]
    (0x10041BC, 0x7900001F, 0xB900001F),              # strh wzr, [x0] -> str wzr, [x0]
    (0xF2B5F0, 0xD0008216, b(0xF2B5F0, PAY)),         # adrp x22, 0x1f6d000
]

# cave_check5, cave_forfeit, cave_mark, cave_void, cave_pay (tools/asm/rr3_omp_session.s)
CAVE_V1 = (
    0x5400008A, 0xB9441E69, 0x37100049, 0x1417CBD1, 0x1417CBC1, 0xD000AF29, 0xF942ED29,
    0xF9400129, 0x52818F0A, 0x72A0002A, 0xB86A692A, 0x7100615F, 0x54000101, 0xD000AF29,
    0xF9456129, 0xF9400129, 0xB4000089, 0xB9441D29, 0x36100049, 0x1419F208, 0x6B08033F,
    0x54000040, 0x1419F1F7, 0x1419F1F2, 0xD000AF2A, 0xF945614A, 0xF940014A, 0xB400010A,
    0xB9441D4B, 0x361000CB, 0x39400689, 0x35000048, 0x35000069, 0x5280002B, 0x39000A8B,
    0x39400689, 0x1419EBB4, 0xD000AF28, 0xF942ED08, 0xF9400108, 0x52818F09, 0x72A00029,
    0xB8696909, 0x7100613F, 0x540002E1, 0xD000AF2A, 0xF945614A, 0xF940014A, 0xB400026A,
    0xB9441D4A, 0x3610022A, 0x5281B109, 0x72A00029, 0xF8696908, 0xB40001A8, 0xF941B109,
    0xB4000169, 0x3940092A, 0x3400012A, 0xF941010B, 0xEB13017F, 0x540000C1, 0x7100055F,
    0x1A9F17EA, 0x531F794A, 0x3900092A, 0x141A972F, 0xB9406668, 0x141A9729, 0xD000AF36,
    0xF94562C8, 0xF9400108, 0xB40000E8, 0xB9441D08, 0x361000A8, 0x2A1F03F7, 0x2A1F03F9,
    0xB9403E6A, 0x14168DA0, 0x14168D7E)
CAVE_DEVELIFIED = (0,) * len(CAVE_V1)             # zero padding
assert CAVE + 4 * len(CAVE_V1) == CAVE_END
assert [CAVE + 4 * i for i in (0, 5, 24, 37, 69)] == [CHECK5, FORFEIT, MARK, VOID, PAY]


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


def has_contact_v3(d):
    """True when omp-contact@v3 (or later) is in the lib (its contents())."""
    import rr3_omp_contact as contact
    c = contact.contents(d)
    return bool(c) and int(c.split("@v")[1]) >= CONTACT_MIN


def write(d, version):
    for a, w in image(version):
        struct.pack_into("<I", d, a, w)


def state(d):
    return {0: "develified (no OMP session rooms)",
            1: "patched v1 (with bit 2 of the StartMatch reply's field 6 in OMP: a run starts "
               "with one phone, no forfeit end or 30 s finish timer, cut and off-track laps "
               "never become the best, no R$ or fame)"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    v = version_of(d)
    return None if v is None else "" if v == 0 else f"omp-session@v{v}"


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
        sys.exit("unexpected bytes at the sites (0xf7add0, 0x10046dc, 0x1002e1c, 0x102dc70, "
                 "0x10041bc, 0xf2b5f0) or the cave (0x987ec0): not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    if not a.restore and not has_contact_v3(d):
        sys.exit("needs omp-contact@v3 (contact on bit 0 only; with v2 the session bit 2 would "
                 "turn contact on): rr3_omp_contact.py patch IN OUT (v3) first")
    write(d, 0 if a.restore else VERSION)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
