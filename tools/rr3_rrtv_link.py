#!/usr/bin/env python3
"""Real Racing TV's VIEW CONTENT opens a link in the phone's browser, in
libRealRacing3.so (v14.0.1, arm64, develified build). Issue #888;
research in analysis/rrtv-view-content.md. Guide: docs/rrtv-link.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The "REAL RACING TV" popup (RealRacingTvItemHighlightPopup, CC's news
answer 10748) shows VIEW CONTENT for content items (type 2). Its click
reaches the RRTV web helper 0xa648a4, which opens YouTube for videos
(type 0/1, item string 2 = video id) but returns at once for content:

  0xa649f8  cmp  w8, #2
  0xa649fc  b.eq 0xa64a94          ; content: return 1, nothing opens

v1 (`rrtv-link@v1`): a content item whose string 2 is not empty opens
string 2 as a URL in the phone's browser (0x1cbc61c, the call
rr3_community.py and rr3_update_link.py make). The server sends the URL
per item (CC `--news` message key `url`). Empty string 2: as before.

  0xa649fc  b.eq 0xa64a94  ->  b 0xfed5d0

Cave 0xfed5d0..0xfed5fc (11 words), in the free end of the dead benchmark
table filler 0xfec9c4..0xfede6c (tables/lib-code-caves.csv, requires
nothing), after omp-classpos@v1.

v2 (`rrtv-link@v2`, issue #918, 2026-11-25): v1 handed rr3:// links to
Android too; Android brought them back into RR3 through
UnpackAssetsActivity, the game was paused and resumed within ~0.25 s, lost
its GL context and crashed (b61-stable). v2 gives an rr3:// string 2 to
the game itself, as the debug menu's "Main Menu > Enter Deep Link" does:
0xcd8768 parses it, 0x14c7a7c(0x10ab9c4(), cmd, params, 0) stores the
command for the main menu (MultiplayerInvite = case 13 = the game's invite
popup 0xf790ac). Other URLs open in the phone's browser as in v1.

  0xa649fc  b.eq 0xa64a94  ->  b 0x987cd4

Cave 0x987cd4..0x987d94 (48 words), in the zero padding between .eh_frame
and .text (0x9876c4..0x988000, requires nothing), after debug-menu
settings@v9. v2 leaves v1's cave as develified. Source of both:
tools/asm/rr3_rrtv_link.s.

Usage:
  rr3_rrtv_link.py check LIB
  rr3_rrtv_link.py patch IN OUT [--version 1|2] [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 2
VERSIONS = (1, 2)
REQUIRES = []                         # the cave needs nothing switched off first

SITE = 0xA649FC                       # b.eq 0xa64a94 after cmp w8 (item type), #2
CAVE = 0xFED5D0                       # rrtv_link v1
CAVE2 = 0x987CD4                      # rrtv_link v2
VIDEO = 0xA64A00                      # the helper's video path (after the b.eq)
DONE = 0xA64A94                       # the helper's "return 1"
OPEN_EXT = 0x1CBC61C                  # opens a URL in the phone's browser
PARSE_LINK = 0xCD8768                 # "rr3://<cmd>/<params>" -> cmd, params (v2)
MAIN_MENU = 0x10AB9C4                 # the MainMenuManager (v2)
DISPATCH = 0x14C7A7C                  # main-menu deep-link dispatcher (v2)
OP_DELETE = 0x1E17B50                 # operator delete (v2)


def b(at, to, link=False):
    return (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF)


SITE_DEVELIFIED = 0x540004C0          # b.eq 0xa64a94
SITE_V1 = b(SITE, CAVE)

CAVE_V1 = (
    0x54000040, b(CAVE + 4, VIDEO), 0x394002A8, 0x37000068, 0xD341FD08, 0x14000002,
    0xF94006A8, 0xB4000068, 0xAA1503E0, b(CAVE + 36, OPEN_EXT, True), b(CAVE + 40, DONE))
CAVE_DEVELIFIED = (
    0x910043F8, 0x91002314, 0xD0FFA041, 0x0F030480, 0x52800028, 0x910DEC21,
    0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0)
CAVE_END = CAVE + 4 * len(CAVE_V1)    # 0xfed5fc
assert len(CAVE_V1) == len(CAVE_DEVELIFIED) == 11
assert SITE_DEVELIFIED == 0x54000000 | (((DONE - SITE) >> 2) << 5)   # b.eq DONE

SITE_V2 = b(SITE, CAVE2)
CAVE_V2 = (                           # tools/asm/rr3_rrtv_link.s, linked at 0x987cd4
    0x54000040, b(CAVE2 + 4, VIDEO), 0x394002A8, 0x37000088, 0xD341FD09, 0x910006AA,
    0x14000003, 0xF94006A9, 0xF9400AAA, 0xB40004C9, 0xF100193F, 0x54000443,
    0xB940014B, 0x528E4E4C, 0x72A7466C, 0x6B0C017F, 0x540003A1, 0x7940094B,
    0x5285E5EC, 0x6B0C017F, 0x54000321, 0xD10103FF, 0xA9007FFF, 0xF9000BFF,
    0xA901FFFF, 0xF90017FF, 0xAA1503E0, 0x910003E1, 0x910063E2, b(CAVE2 + 116, PARSE_LINK, True),
    b(CAVE2 + 120, MAIN_MENU, True), 0x910003E1, 0x910063E2, 0x2A1F03E3, b(CAVE2 + 136, DISPATCH, True),
    0x394003E8, 0x36000068, 0xF9400BE0, b(CAVE2 + 152, OP_DELETE, True), 0x394063E8,
    0x36000068, 0xF94017E0, b(CAVE2 + 168, OP_DELETE, True), 0x910103FF, 0x14000003,
    0xAA1503E0, b(CAVE2 + 184, OPEN_EXT, True), b(CAVE2 + 188, DONE))
CAVE2_END = CAVE2 + 4 * len(CAVE_V2)  # 0x987d94
assert len(CAVE_V2) == 48 and CAVE2_END <= 0x988000


def image(version):
    """[(address, word)] for develified (0) or a version. Every image lists
    the site and both caves (develified bytes where a version doesn't
    write), so v1 and v2 replace each other cleanly."""
    old = CAVE_V1 if version == 1 else CAVE_DEVELIFIED
    new = CAVE_V2 if version == 2 else (0,) * len(CAVE_V2)        # zero padding when unused
    site = {0: SITE_DEVELIFIED, 1: SITE_V1, 2: SITE_V2}[version]
    return ([(SITE, site)] + [(CAVE + 4 * i, w) for i, w in enumerate(old)]
            + [(CAVE2 + 4 * i, w) for i, w in enumerate(new)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def version_of(d):
    """0 develified, 1 or 2 patched, None unrecognised."""
    for v in (0,) + VERSIONS:
        if all(struct.unpack_from("<I", d, a)[0] == w for a, w in image(v)):
            return v
    return None


def write(d, version):
    for a, w in image(version):
        struct.pack_into("<I", d, a, w)


def state(d):
    return {0: "develified (VIEW CONTENT opens nothing)",
            1: "patched v1 (VIEW CONTENT opens the item's URL, string 2, in the phone's browser; rr3:// too)",
            2: "patched v2 (VIEW CONTENT: rr3:// links go to the game itself, others to the phone's browser)"
            }.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    return {0: "", 1: "rrtv-link@v1", 2: "rrtv-link@v2"}.get(version_of(d))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    p.add_argument("--version", type=int, choices=VERSIONS, default=VERSION,
                   help=f"write this version (default {VERSION}; 1 = rr3:// to Android, crashes, #918)")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("unexpected bytes at the site (0xa649fc) or the caves (0xfed5d0, 0x987cd4): "
                 "not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    write(d, 0 if a.restore else a.version)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
