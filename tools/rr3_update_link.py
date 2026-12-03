#!/usr/bin/env python3
"""The game's update popups open our download page, in libRealRacing3.so
(v14.0.1, arm64, develified build). Issue #783; research in
analysis/update-required.md (section 9). Guide: docs/update-link.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The game's two update popups end in the store redirect 0x12babbc, which
calls Java AppPromptManager.OpenStorePage(): the Play Store app on RR3's
own package page (fixed in the dex, nothing the server can change):
  - Update Now on "NEW UPDATE AVAILABLE" (CC `--update-callout`, 10715);
  - OK on "Update Required" (10790; CC never sends it).

v1 (`update-link@v1`): both open https://site.example.org/update in the
phone's browser instead (Tom, 2026-11-16: "use /update"). The site
redirects /update to the current download page, so the target can change
without a build.

  0x13c1574  b  0x12babbc  -> b  0xfed480   (Update Now; the version is
                                             still stored just before)
  0x13c117c  bl 0x12babbc  -> bl 0xfed480   (Update Required OK)

Cave 0xfed480..0xfed4cc (19 words, tools/asm/rr3_update_link.s): a libc++
std::string over the URL, then 0x1cbc61c (opens it in the phone's
browser and copies the string; the call rr3_community.py makes). In the
free end of the dead benchmark table filler 0xfec9c4..0xfede6c
(tables/lib-code-caves.csv, requires nothing), after #639's 0xfed080..0xfed480.

--url (#1354): any other http(s) URL of at most 31 characters, in the
same 32-byte slot (zero-padded); the code builds the libc++ string's
capacity and size from its length (cave_words). Same patch version: the
default URL gives the same bytes. `check` reads the URL back.

Usage:
  rr3_update_link.py check LIB
  rr3_update_link.py patch IN OUT [--url URL] [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

import rr3_url_slot as U

VERSION = 1
REQUIRES = []                         # the cave needs nothing switched off first

URL = "https://site.example.org/update"
CAVE = 0xFED480                       # update_link
STORE = 0x12BABBC                     # the game's store redirect
OPEN_EXT = 0x1CBC61C                  # opens a URL in the phone's browser


def b(at, to, link=False):
    return (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF)


# (address, develified word, v1 word)
SITES = [
    (0x13C1574, b(0x13C1574, STORE), b(0x13C1574, CAVE)),              # Update Now
    (0x13C117C, b(0x13C117C, STORE, True), b(0x13C117C, CAVE, True)),  # Update Required OK
]

CAVE_V1 = (
    0xA9BD7BFD, 0x910003FD, 0x10000129, 0xD2800628, 0xD28003EA, 0xA9012BE8, 0xF90013E9,
    0x910043E0, 0x94333C5F, 0xA8C37BFD, 0xD65F03C0,
    0x70747468, 0x2F2F3A73, 0x33727270, 0x7665642E, 0x30366C65, 0x74656E2E, 0x6470752F,
    0x00657461)
CAVE_DEVELIFIED = (
    0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B2F5,
    0xF0FF9CC8, 0x3DC20D00, 0x52A80008, 0xB90043E8, 0x3D800FE0, 0xF94002E8, 0xF94002A9,
    0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109)
CAVE_END = CAVE + 4 * len(CAVE_V1)    # 0xfed4cc
URL_AT, URL_SIZE = CAVE + 11 * 4, 32  # the URL slot: the cave's last 8 words
URL_MAX = URL_SIZE - 1
assert len(CAVE_V1) == len(CAVE_DEVELIFIED) == 19 and URL_AT + URL_SIZE == CAVE_END
assert CAVE_V1[8] == b(CAVE + 8 * 4, OPEN_EXT, True)


def cave_words(url=URL):
    """The cave for a URL (checked): code, then the URL slot. The string's
    capacity word is ((len + 1 + 16) & ~15) | 1 and its size len, as the
    asm's `mov x8` / `mov x10` (tools/asm/rr3_update_link.s)."""
    raw = U.check_url(url, URL_MAX)
    n = len(raw)
    return (CAVE_V1[:3] + (U.movz_x(8, ((n + 1 + 16) & ~15) | 1), U.movz_x(10, n))
            + CAVE_V1[5:11] + U.words(U.slot(raw, URL_SIZE)))


assert cave_words() == CAVE_V1            # the default URL: v1's words


def image(version, url=URL):
    """[(address, word)] for develified (0) or a version (url: the URL it opens)."""
    cave = CAVE_DEVELIFIED if version == 0 else cave_words(url)
    return ([(a, dev if version == 0 else new) for a, dev, new in SITES]
            + [(CAVE + 4 * i, w) for i, w in enumerate(cave)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def url_of(d):
    """The URL in the cave's slot, or None when the slot holds no usable one."""
    url = U.read(d, URL_AT, URL_SIZE)
    try:
        return url if url is not None and U.check_url(url, URL_MAX) else None
    except ValueError:
        return None


def version_of(d):
    """0 develified, 1 patched (any URL), None unrecognised."""
    url = url_of(d) or URL
    for v in (0, 1):
        if all(struct.unpack_from("<I", d, a)[0] == w for a, w in image(v, url)):
            return v
    return None


def write(d, version, url=URL):
    for a, w in image(version, url):
        struct.pack_into("<I", d, a, w)


def state(d):
    return {0: "develified (the update popups open the Play Store)",
            1: f"patched v1 (the update popups open {url_of(d)})"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised;
    a URL other than PRR's is added as ' url=URL' (#1358)."""
    c = {0: "", 1: "update-link@v1"}.get(version_of(d))
    url = url_of(d)
    return c if not c or url in (None, URL) else f"{c} url={url}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--url", default=URL,
                   help=f"the page the update popups open (default {URL}; http(s), at most {URL_MAX} characters)")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    a = ap.parse_args()
    if a.cmd == "patch":
        try:
            U.check_url(a.url, URL_MAX, "--url")
        except ValueError as e:
            sys.exit(str(e))

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("unexpected bytes at the sites (0x13c1574, 0x13c117c) or the cave (0xfed480): "
                 "not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    write(d, 0 if a.restore else VERSION, a.url)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
