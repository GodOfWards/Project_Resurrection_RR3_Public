#!/usr/bin/env python3
"""Cloud save kept in step between phones, in libRealRacing3.so (v14.0.1,
arm64, develified build). Issue #1097 (part 1 of #979: D3, D4, D14);
research in analysis/member-link.md sections 2 and 4. Guide:
docs/cloud-sync.md (every byte: docs/details/cloud-sync-details.md).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

v1 (`cloud-sync=timer+startcheck+pause`), three parts:

  timer       the automatic upload every 4 h instead of 12 h (D3):
              0x1ce849c  mov w9, #0xa8c0 (43,200 s) -> mov w9, #0x3840 (14,400 s)
              in GameSaveManager::Upload (0x1ce842c). Never 0: the upload's
              own syncs would trigger it again, in a loop.
  startcheck  the cloud list (47) after every start, as on Android TV (D4):
              0xccef94  bl 0x12acf1c (is Android TV) -> mov w0, #1
              so m_bPromptToDownloadCloudSave is set on every save load.
  pause       an upload when the game goes to the background (D3), skipped
              when the last upload is under 5 minutes old (D14):
              0x12ad1e0  ldr x8, [x19, #0x58] -> b 0x987d94
              right after the pause save (0x1405348). The cave
              0x987d94..0x987e38 (41 words; tools/asm/rr3_cloud_sync.s)
              runs the Settings button's Upload(1, 1, 0, 1) with an empty
              callback and sends the sync, then the replaced ldr and
              b 0x12ad1e4. In the zero padding between .eh_frame and .text
              (0x9876c4..0x988000, tables/lib-code-caves.csv, requires
              nothing), after rrtv-link@v2.

Usage:
  rr3_cloud_sync.py check LIB
  rr3_cloud_sync.py patch IN OUT [--parts timer,startcheck,pause] [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 1
REQUIRES = []                         # the cave needs nothing switched off first
PARTS = ("timer", "startcheck", "pause")

TIMER = 0x1CE849C                     # mov w9, #interval in GameSaveManager::Upload
START = 0xCCEF94                      # bl 0x12acf1c (Android TV) after a save load
PAUSE = 0x12AD1E0                     # ldr x8, [x19, #0x58] after the pause save
CAVE = 0x987D94
BACK = 0x12AD1E4
CC_SLOT = 0x1F6D5D0                   # GOT entry: address of the Cloudcell pointer
INTERVAL = 14400                      # 4 h (EA: 43,200 s = 12 h)
SKIP = 300                            # D14: no pause upload within 5 minutes


def b(at, to):
    return 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF)


def movz_w9(imm):
    return 0x52800009 | (imm << 5)


TIMER_DEVELIFIED = movz_w9(43200)     # 0x52951809
TIMER_V1 = movz_w9(INTERVAL)          # 0x52870809
START_DEVELIFIED = 0x941777E2         # bl 0x12acf1c
START_V1 = 0x52800020                 # mov w0, #1
PAUSE_DEVELIFIED = 0xF9402E68         # ldr x8, [x19, #0x58]
PAUSE_V1 = b(PAUSE, CAVE)
assert TIMER_DEVELIFIED == 0x52951809 and TIMER_V1 == 0x52870809
assert START_DEVELIFIED == 0x94000000 | (((0x12ACF1C - START) >> 2) & 0x3FFFFFF)

CAVE_V1 = (                           # tools/asm/rr3_cloud_sync.s, linked at 0x987d94
    0xD10103FF, 0xA9035FF6, 0xD000AF28, 0xF942E908, 0xF9400116, 0xB4000416,
    0xF94002C8, 0xF9402908, 0xAA1603E0, 0xD63F0100, 0xB4000360, 0xAA0003F7,
    0xF94002C8, 0xF940B508, 0xAA1603E0, 0xD63F0100, 0xB94182E8, 0x1104B108,
    0x1E630101, 0x1E612000, 0x54000224, 0xF90013FF, 0xF94002E8, 0xF9401D08,
    0xAA1703E0, 0x52800021, 0x52800022, 0x2A1F03E3, 0x52800024, 0x910003E5,
    0xD63F0100, 0x360000C0, 0xF9410AC0, 0xB4000080, 0xF9400008, 0xF9401108,
    0xD63F0100, 0xA9435FF6, 0x910103FF, PAUSE_DEVELIFIED, b(CAVE + 160, BACK))
CAVE_END = CAVE + 4 * len(CAVE_V1)    # 0x987e38
assert len(CAVE_V1) == 41 and CAVE_END <= 0x988000
assert CAVE_V1[17] == 0x11000108 | (SKIP << 10)   # add w8, w8, #300


def image(part, on):
    """[(address, word)] of a part, develified (on=False) or v1."""
    if part == "timer":
        return [(TIMER, TIMER_V1 if on else TIMER_DEVELIFIED)]
    if part == "startcheck":
        return [(START, START_V1 if on else START_DEVELIFIED)]
    cave = CAVE_V1 if on else (0,) * len(CAVE_V1)               # zero padding when unused
    return [(PAUSE, PAUSE_V1 if on else PAUSE_DEVELIFIED)] + [(CAVE + 4 * i, w) for i, w in enumerate(cave)]


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def word(d, a):
    return struct.unpack_from("<I", d, a)[0]


def part_state(d, part):
    """0 develified, 1 patched (v1), None unrecognised."""
    for on in (False, True):
        if all(word(d, a) == w for a, w in image(part, on)):
            return int(on)
    return None


def write(d, part, on):
    for a, w in image(part, on):
        struct.pack_into("<I", d, a, w)


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised.
    e.g. cloud-sync=timer+startcheck+pause (only revisions carry @vN)."""
    st = {p: part_state(d, p) for p in PARTS}
    if None in st.values():
        return None
    on = [p for p in PARTS if st[p]]
    return "cloud-sync=" + "+".join(on) if on else ""


DESCRIBE = {
    "timer": ("develified (automatic upload every 12 h)", "patched v1 (automatic upload every 4 h)"),
    "startcheck": ("develified (cloud list once per save on phones)", "patched v1 (cloud list after every start)"),
    "pause": ("develified (no upload on pause)", "patched v1 (upload on pause, skipped within 5 minutes)"),
}


def describe(d):
    return {p: ("unrecognised" if part_state(d, p) is None else DESCRIBE[p][part_state(d, p)]) for p in PARTS}


def parse_parts(s):
    parts = [p for p in s.split(",") if p]
    bad = [p for p in parts if p not in PARTS]
    if bad or not parts:
        sys.exit(f"--parts: choose from {', '.join(PARTS)}")
    return parts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--parts", default=",".join(PARTS),
                   help="comma-separated: timer, startcheck, pause (default all three)")
    p.add_argument("--restore", action="store_true", help="put the develified bytes of these parts back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    st = describe(d)
    if a.cmd == "check":
        for part in PARTS:
            print(f"{part}: {st[part]}")
        if "unrecognised" in st.values():
            sys.exit("unexpected bytes at a site (0x1ce849c, 0xccef94, 0x12ad1e0) or the cave "
                     "(0x987d94): not the v14.0.1 develified build?")
        return
    parts = parse_parts(a.parts)
    bad = [x for x in parts if st[x] == "unrecognised"]
    if bad:
        sys.exit(f"unexpected bytes for part(s) {', '.join(bad)}: not the v14.0.1 develified build?")
    for part in parts:
        write(d, part, not a.restore)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    for part, s in describe(d).items():
        print(f"{a.out}: {part}: {s}")


if __name__ == "__main__":
    main()
