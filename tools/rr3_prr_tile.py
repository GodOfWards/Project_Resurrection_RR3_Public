#!/usr/bin/env python3
"""The main-menu NFS No Limits tile opens our site, in libRealRacing3.so
(v14.0.1, arm64, develified build). Issue #1141; research in
analysis/nfs-promo-tile.md. Guide: docs/prr-tile.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The main menu's first banner is always NFSCrossPromotion (banner type 10,
layout early_access_track/nfs_ad.xml). Tapping it (handler 0xa5f2f8,
button 0x6914533d) credits a one-time 50 gold (tip 161, hides the "EARN 50"
ribbon), then always calls Java Platform.RedirectToPlayStore(), a fixed
Need for Speed Play page.

v1 (`prr-tile@v1`, Tom 2026-11-26: drop the reward, phone browser, plain
site):
  0xa5f370..0xa5f3ac  the start of the reward block -> prr_tile (15 words,
                      tools/asm/rr3_prr_tile.s): a libc++ std::string over
                      https://site.example.org, 0x1cbc61c (opens it in the
                      phone's browser and copies the string; the call
                      rr3_update_link.py makes), then b 0xa5f534, the
                      handler's own exit, past RedirectToPlayStore.
  0xa5f2d0            tbz w0, #0, 0xa5f2e8 -> nop, in the layout hook
                      0xa5f280: the ribbon IMG_NFS_AD_TAG is always hidden.
In place, no code cave (REQUIRES is empty). The tile's picture is game
data (atlas common/maintainance), replaced by our asset update, not here
(docs/prr-tile.md).

--url (#1354): any other http(s) URL of at most 27 characters, in the
same 28-byte slot (zero-padded); the code builds the libc++ string's
capacity and size from its length (stub_words). Same patch version: the
default URL gives the same bytes. `check` reads the URL back.

Usage:
  rr3_prr_tile.py check LIB
  rr3_prr_tile.py patch IN OUT [--url URL] [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

import rr3_url_slot as U

VERSION = 1
REQUIRES = []                         # in place: no cave, nothing to switch off

URL = "https://site.example.org"
HANDLER = 0xA5F2F8                    # NFSCrossPromotion tap handler
STUB = 0xA5F370                       # prr_tile (was the reward block's first words)
EXIT = 0xA5F534                       # the handler's exit (stack guard, restore, ret)
REDIRECT = 0x12BA8B4                  # Platform.RedirectToPlayStore() via JNI
OPEN_EXT = 0x1CBC61C                  # opens a URL in the phone's browser
TAG_TBZ = 0xA5F2D0                    # layout hook: hide the ribbon only if tip 161 is set

NOP = 0xD503201F


def b(at, to, link=False):
    return (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF)


# (address, develified word, v1 word)
SITES = [(TAG_TBZ, 0x360000C0, NOP)]   # tbz w0, #0, 0xa5f2e8 -> nop

STUB_V1 = (
    0x10000109, 0xD2800428, 0xD280030A, 0xA9012BE8, 0xF90013E9, 0x910043E0, 0x944974A5,
    0x1400006A,
    0x70747468, 0x2F2F3A73, 0x33727270, 0x7665642E, 0x30366C65, 0x74656E2E, 0x00000000)
STUB_DEVELIFIED = (
    0x3949C268, 0x35000D88, 0xD000A878, 0xF942EF18, 0xD0FFD048, 0x910F8508, 0x3DC00100,
    0xF9400309, 0x528D2E9C, 0xD100E3BA, 0x5280051B, 0x72AF2E9C, 0xD10163A0, 0xD100E3A1,
    0x52800642)
STUB_END = STUB + 4 * len(STUB_V1)    # 0xa5f3ac
URL_AT, URL_SIZE = STUB + 8 * 4, 28   # the URL slot: the stub's last 7 words
URL_MAX = URL_SIZE - 1
assert len(STUB_V1) == len(STUB_DEVELIFIED) == 15 and URL_AT + URL_SIZE == STUB_END
assert STUB_V1[6] == b(STUB + 6 * 4, OPEN_EXT, True)
assert STUB_V1[7] == b(STUB + 7 * 4, EXIT)


def stub_words(url=URL):
    """The stub for a URL (checked): code, then the URL slot. The string's
    capacity word is ((len + 1 + 15) & ~15) | 1 and its size len, as the
    asm's `mov x8` / `mov x10` (tools/asm/rr3_prr_tile.s)."""
    raw = U.check_url(url, URL_MAX)
    n = len(raw)
    return (STUB_V1[:1] + (U.movz_x(8, ((n + 1 + 15) & ~15) | 1), U.movz_x(10, n))
            + STUB_V1[3:8] + U.words(U.slot(raw, URL_SIZE)))


assert stub_words() == STUB_V1            # the default URL: v1's words


def image(version, url=URL):
    """[(address, word)] for develified (0) or a version (url: the URL it opens)."""
    stub = STUB_DEVELIFIED if version == 0 else stub_words(url)
    return ([(a, dev if version == 0 else new) for a, dev, new in SITES]
            + [(STUB + 4 * i, w) for i, w in enumerate(stub)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def url_of(d):
    """The URL in the stub's slot, or None when the slot holds no usable one."""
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
    return {0: "develified (the NFS tile gives 50 gold once and opens the NFS Play page)",
            1: f"patched v1 (the NFS tile opens {url_of(d)}, no reward, ribbon hidden)"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised;
    a URL other than PRR's is added as ' url=URL' (#1358)."""
    c = {0: "", 1: "prr-tile@v1"}.get(version_of(d))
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
                   help=f"the page the tile opens (default {URL}; http(s), at most {URL_MAX} characters)")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    a = ap.parse_args()
    if a.cmd == "patch":
        try:
            U.check_url(a.url, URL_MAX, "--url")
        except ValueError as e:
            sys.exit(str(e))

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("unexpected bytes at 0xa5f2d0 or 0xa5f370..0xa5f3ac: "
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
