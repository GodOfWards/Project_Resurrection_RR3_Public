#!/usr/bin/env python3
"""Room and invite popups without a restart, in libRealRacing3.so (v14.0.1,
arm64, develified build). Issue #1109; research in analysis/custom-rooms.md
section 8. Guide: docs/news-poll.md (every byte:
docs/details/news-poll-details.md).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

v1 (`news-poll@v1`): each time the in-game browser closes, the game asks
the server for its news (10748) at once and lets one more news popup show
this session, so a room or invite popup queued on the site shows on the
next front-end frame, not at the next game start.

  0x14c43c4  ldr w8, [x20, #0x38] -> bl 0x987e38
             in MainMenuManager::Update (0x14c4370, every front-end frame,
             game thread)
  cave 0x987e38..0x987ec0 (34 words; tools/asm/rr3_news_poll.s), in the
             zero padding between .eh_frame and .text (0x9876c4..0x988000,
             tables/lib-code-caves.csv, requires nothing), after
             cloud-sync's pause cave. It reads WebBrowserManager+0x101
             (browser open) and keeps "seen open" in one runtime byte at
             0x1fc7b00 (zero-filled tail of the last RW page; not written
             by this tool). On open -> closed: news+0xd4 = 0,
             RequestNews(news, 1) (0x118c6ec), popup latch
             [[mgr+0x7fd8]+0x1e8]+0x20 = 0. Then the replaced ldr, ret.

Usage:
  rr3_news_poll.py check LIB
  rr3_news_poll.py patch IN OUT [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 1
VERSIONS = (1,)
REQUIRES = []                         # the cave needs nothing switched off first

HOOK = 0x14C43C4                      # ldr w8, [x20, #0x38] in MainMenuManager::Update
CAVE = 0x987E38
CORE_SLOT = 0x1F6D5D0                 # GOT: address of the Cloudcell core pointer
NEWS_SLOT = 0x1F6DAB8                 # GOT: address of the news room manager pointer
REQUEST_NEWS = 0x118C6EC              # RequestNews(news, force)
FLAG = 0x1FC7B00                      # runtime byte, "browser seen open"


def bl(at, to):
    return 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF)


HOOK_DEVELIFIED = 0xB9403A88          # ldr w8, [x20, #0x38]
HOOK_V1 = bl(HOOK, CAVE)

CAVE_V1 = (                           # tools/asm/rr3_news_poll.s, linked at 0x987e38
    0xA9BF7BFD, 0x910003FD, 0xD000AF20, 0xF942E800, 0xF9400000, 0xB4000340,
    0xF9400008, 0xF9401908, 0xD63F0100, 0xB40002C0, 0x39440409, 0x9000B20A,
    0x912C014A, 0x3940014B, 0x34000089, 0x5280002B, 0x3900014B, 0x1400000E,
    0x340001AB, 0x3900015F, 0xD000AF20, 0xF9455C00, 0xF9400000, 0xB4000080,
    0xB900D41F, 0x52800021, 0x94201213, 0xB4000095, 0xF940F6A0, 0xB4000040,
    0x3900801F, 0xA8C17BFD, HOOK_DEVELIFIED, 0xD65F03C0)
CAVE_END = CAVE + 4 * len(CAVE_V1)    # 0x987ec0
assert len(CAVE_V1) == 34 and CAVE_END <= 0x988000
assert CAVE_V1[26] == bl(CAVE + 26 * 4, REQUEST_NEWS)


def image(version):
    """[(address, word)] for develified (0) or a version."""
    if version == 0:
        return [(HOOK, HOOK_DEVELIFIED)] + [(CAVE + 4 * i, 0) for i in range(len(CAVE_V1))]
    return [(HOOK, HOOK_V1)] + [(CAVE + 4 * i, w) for i, w in enumerate(CAVE_V1)]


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


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    return {0: "", 1: "news-poll@v1"}.get(version_of(d))


def state(d):
    return {0: "develified (news popups only at game start)",
            1: "patched v1 (browser close asks for news and allows one more popup)"}.get(version_of(d))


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
    if version_of(d) is None:
        sys.exit("unexpected bytes at 0x14c43c4 or in the cave 0x987e38..0x987ec0: "
                 "not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(f"news-poll: {state(d)}")
        return
    write(d, 0 if a.restore else VERSION)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: news-poll: {state(d)}")


if __name__ == "__main__":
    main()
