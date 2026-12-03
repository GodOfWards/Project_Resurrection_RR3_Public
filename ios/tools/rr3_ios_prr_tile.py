#!/usr/bin/env python3
"""The main-menu NFS No Limits tile opens our site, on iOS (RealRacing3
14.0.1). The iOS twin of tools/rr3_prr_tile.py v1 (issue #1141; Android
research analysis/nfs-promo-tile.md; guide docs/prr-tile.md). Every byte
and how each twin was found: ios/docs/details/ios-patch-details.md
section 71.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-26): `patches` entry `prr-tile@v1`, as Android's.
Not tested on an iPhone. `--url` (2026-12-02, #1366, as Android's
rr3_prr_tile.py --url): another site, at most 27 characters (the stub's
28-byte slot, its zero included); the string and the stub's
`mov x10, #len` are made from it, the default bytes are unchanged, and
`patches` reads `prr-tile@v1 url=URL` (the default stays `prr-tile@v1`).
Not a new patch version.

The tile is the main menu's banner type 10, NFSCrossPromotion (iOS: built
at 0x1001fc340..0x1001fc354, 0x258 bytes, ctor 0x100b4ae28, layout
early_access_track/nfs_ad.xml; Android ctor 0xa5f174). Its tap handler
0x100b4afa4 (Android 0xa5f2f8) takes button 0x6914533d; on the first tap
(byte +0x250 clear, tutorial tip 161) it credits 50 gold, sends analytics,
pushes a popup, sets tip 161 and hides the ribbon; then every tap calls
0x1001e4128 (the twin of Android's Java RedirectToPlayStore): [UIApplication
openURL:] on https://apps.apple.com/in/app/need-for-speed-no-limits-game/
id883393043 (CFString 0x102d07bc0, data 0x10257b7f6).

v1 (`prr-tile@v1`, = Android v1: no reward, phone browser, plain site):
  0x100b4b00c..0x100b4b04c  the reward check and the start of the reward
                    block -> prr_tile (16 words, ios/tools/asm/rr3_ios_prr_tile.s):
                    a libc++ long std::string over https://site.example.org
                    on the handler's frame (sp+0x70), cc::LaunchExternalBrowser
                    0x10170a87c (opens it in the phone's browser; the call
                    rr3_ios_update_link.py makes), then b 0x100b4b1b0, the
                    handler's exit, past the App Store call.
  0x100b4af7c       cbz w0, 0x100b4af94 -> nop, in the layout hook
                    0x100b4af30 (Android 0xa5f2d0): the ribbon IMG_NFS_AD_TAG
                    is always hidden (0x100500d1c(tag, 0)).
In place, no code cave, no flags (REQUIRES is empty). The tile's picture is
game data (atlas common/maintainance), not here: on iPhones it needs our
asset update (ios-patch-details section 71, "The picture").

Usage:
  rr3_ios_prr_tile.py check EXE
  rr3_ios_prr_tile.py patch IN OUT [--url URL] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import rr3_ios_common as c  # noqa: E402
import rr3_url_slot as U  # noqa: E402  (tools/: the URL checks shared with Android)

NAME = "prr-tile"
VERSION = "1.0"
REQUIRES = []                          # in place: no cave, nothing to switch off

URL = "https://site.example.org"
HANDLER = 0x100B4AFA4                  # NFSCrossPromotion tap handler (Android 0xa5f2f8)
STUB = 0x100B4B00C                     # prr_tile (was the reward check and the reward's first words)
EXIT = 0x100B4B1B0                     # the handler's exit (restore, ret)
STORE = 0x1001E4128                    # openURL: the NFS App Store page (called at 0x100b4b1ac)
EXT = 0x10170A87C                      # cc::LaunchExternalBrowser(const std::string&)
TAG_CBZ = 0x100B4AF7C                  # layout hook: hide the ribbon only if tip 161 is set

# ios/tools/asm/rr3_ios_prr_tile.s linked at 0x100b4b00c (build line there).
STUB_V1 = bytes.fromhex(
    "29010010" "0a0380d2" "080480d2" "080141b2" "e92b07a9" "e84300f9" "e0c30191" "15fe2e94"
    "61000014" "68747470" "733a2f2f" "70727233" "2e646576" "656c3630" "2e6e6574" "00000000")
STUB_I00 = bytes.fromhex(              # ldrb w8,[x19,#0x250]; tbnz w8,#0,0x100b4b1ac; adrp x22 ..
    "68424939e80c0037363801d0d6823991d40240f998028052f81f0239992e8d52"
    "992eaf72f98300b928d30090086106910001c03de003803de01f803dff130239")
assert len(STUB_V1) == len(STUB_I00) == 64
assert STUB_V1[36:36 + len(URL) + 1] == URL.encode() + b"\0"
assert STUB_V1[:4] == struct.pack("<I", 0x10000009 | (36 >> 2) << 5)          # adr x9, url (+36)
assert STUB_V1[4:8] == struct.pack("<I", 0xD280000A | len(URL) << 5)          # mov x10, #24
URL_AT, URL_SIZE = 36, 28              # the URL slot in the stub (its zero included)
URL_MAX = URL_SIZE - 1                 # 27, as Android's


def _b(at, to, link=False):
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF))


assert STUB_V1[28:32] == _b(STUB + 28, EXT, True) and STUB_V1[32:36] == _b(STUB + 32, EXIT)
assert STUB_I00[4:8] == bytes.fromhex("e80c0037")              # tbnz w8, #0, 0x100b4b1ac (bl STORE)

def check_url(url):
    """url as bytes (SystemExit with the reason if the stub can't take it)."""
    try:
        return U.check_url(url, URL_MAX, "--url")
    except ValueError as e:
        raise SystemExit(str(e))


def stub(url=URL):
    """The stub's 64 bytes for url: STUB_V1 with url's length and string."""
    raw = check_url(url)
    return (STUB_V1[:4] + struct.pack("<I", U.movz_x(10, len(raw))) + STUB_V1[8:URL_AT]
            + U.slot(raw, URL_SIZE))


assert stub() == STUB_V1


def sites(url=URL):
    return [
        (TAG_CBZ, bytes.fromhex("c0000034"), c.NOP),           # cbz w0, 0x100b4af94 -> nop
        (STUB, STUB_I00, stub(url)),
    ]


SITES = sites()


def url_of(d):
    """The URL a patched stub opens (None when the slot isn't one)."""
    url = U.read(d, c.off(STUB) + URL_AT, URL_SIZE)
    try:
        return url if url and c.get(d, STUB, 64) == stub(url) else None
    except SystemExit:
        return None


class Tile(c.Part):
    """One revision so far; `check` names it `@v1` as Android's contents() does,
    with ` url=URL` for a site other than PRR's (#1366, as Android's #1358)."""

    def state(self, d):
        st, _ = super().state(d)
        if st == "original":
            return st, None
        url = url_of(d)
        if url and all(c.get(d, a, len(n)) == n for a, _, n in sites(url)):
            return "patched", "@v1" + ("" if url == URL else f" url={url}")
        return "unknown" if st == "patched" else st, None

    def apply(self, d, a, restore):
        new = sites(getattr(a, "url", None) or URL)          # checks the URL first
        for at, o, n in new:
            c.put(d, at, o if restore else n)


PARTS = {"prr-tile": Tile(SITES)}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--url", default=URL,
                   help=f"the page the tile opens (default {URL}; at most {URL_MAX} characters)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
