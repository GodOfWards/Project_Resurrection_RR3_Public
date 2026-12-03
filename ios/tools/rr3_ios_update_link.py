#!/usr/bin/env python3
"""The game's update popups open our download page, on iOS (RealRacing3
14.0.1). The iOS twin of tools/rr3_update_link.py v1 (issue #783; Android
research analysis/update-required.md section 9; Android guide
docs/update-link.md). Every byte and how each twin was found:
ios/docs/details/ios-patch-details.md section 58.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-19): `patches` entry `update-link@v1` (as Android's)
with the default URL, `update-link@v1 url=URL` with another one (since
2026-12-02, #1366, as Android's #1358; was `update-link@v1=URL`, which
`check` no longer prints). `--url` is checked as Android's (a host, no
?/# rules: tools/rr3_url_slot.py check_url) and still refuses ';'. Not
tested on an iPhone.

The game's two update popups end in the store redirect 0x1005ebd1c
(Android 0x12babbc): the AppPromptManager's App Store page, nothing the
server can change:
  - Update Now on "NEW UPDATE AVAILABLE" (CC `--update-callout`, 10715);
  - OK on "Update Required" (10790; CC never sends it).

v1 (`update-link@v1`): both open a URL in the phone's browser instead.
`--url`, default https://site.example.org/ios/ (the site's iOS page with
both IPAs; Tom, 2026-11-19). Android opens https://site.example.org/update.

  0x1007245b8  b  0x1005ebd1c -> b  0x102b52000  (Update Now; the version
                                    is still stored just before;
                                    Android 0x13c1574)
  0x10072419c  bl 0x1005ebd1c -> bl 0x102b52000  (Update Required OK;
                                    Android 0x13c117c)

Cave 0x102b52000 (this tool's slot 0x102b52000..0x102b52100, zeros in
i00): 48 bytes of code (ios/tools/asm/rr3_ios_update_link.s), a libc++
std::string over the URL, then cc::LaunchExternalBrowser 0x10170a87c
(Android 0x1cbc61c), then the URL and a NUL (at most 207 characters). No
flag bytes.

Usage:
  rr3_ios_update_link.py check EXE
  rr3_ios_update_link.py patch IN OUT [--url URL] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import rr3_url_slot as U  # noqa: E402  (tools/: the URL checks shared with Android)

NAME = "update-link"
VERSION = "1.0"
REQUIRES = []                          # the cave needs nothing from another tool

URL = "https://site.example.org/ios/"  # default (Tom, 2026-11-19)
CAVE = 0x102B52000
CAVE_END = 0x102B52100                 # end of this tool's slot (rrtv-link follows)
STORE = 0x1005EBD1C                    # the game's store redirect
EXT = 0x10170A87C                      # cc::LaunchExternalBrowser(const std::string&)
NOW = 0x1007245B8                      # b  STORE (Update Now)
REQUIRED = 0x10072419C                 # bl STORE (Update Required OK)
LEN_AT = 0xC                           # mov x10, #LEN
MAX_URL = CAVE_END - CAVE - 0x30 - 1   # 207


def branch(at, to, link=False):
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF))


def mov_x10(n):
    return struct.pack("<I", 0xD2800000 | n << 5 | 10)


# ios/tools/asm/rr3_ios_update_link.s linked at 0x102b52000 (build line there);
# the word at LEN_AT is the URL's size, written by code().
CODE = bytes.fromhex(
    "fd7bbda9fd03009149010010aa0380d2082080d2080141b2e92b01a9e81300f9"
    "e043009116e2ae97fd7bc3a8c0035fd6")
assert len(CODE) == 0x30 and CODE[LEN_AT:LEN_AT + 4] == mov_x10(len(URL))
assert CODE[0x24:0x28] == branch(CAVE + 0x24, EXT, True)

SITES = [
    (NOW, branch(NOW, STORE), branch(NOW, CAVE)),
    (REQUIRED, branch(REQUIRED, STORE, True), branch(REQUIRED, CAVE, True)),
]


def check_url(url):
    try:
        b = U.check_url(url, MAX_URL, "--url")
    except ValueError as e:
        raise SystemExit(str(e))
    if b";" in b:
        raise SystemExit(f"--url: no ';': {url!r}")
    return b


def cave(url):
    b = check_url(url)
    body = CODE[:LEN_AT] + mov_x10(len(b)) + CODE[LEN_AT + 4:] + b + b"\0"
    return body + bytes(CAVE_END - CAVE - len(body))


class Link:
    def __init__(self):
        self.sites = SITES

    def _url(self, d):
        blob = c.get(d, CAVE, CAVE_END - CAVE)
        text = blob[0x30:].split(b"\0")[0]
        try:
            url = text.decode("ascii")
            return url if blob == cave(url) else None
        except (UnicodeDecodeError, SystemExit):
            return None

    def state(self, d):
        sites = {"original" if c.get(d, a, 4) == old else "patched" if c.get(d, a, 4) == new else "unknown"
                 for a, old, new in SITES}
        blank = c.get(d, CAVE, CAVE_END - CAVE) == bytes(CAVE_END - CAVE)
        if sites == {"original"} and blank:
            return "original", None
        url = self._url(d)
        if sites == {"patched"} and url:
            return "patched", "@v1" if url == URL else f"@v1 url={url}"
        return "unknown", None

    def apply(self, d, a, restore):
        for at, old, new in SITES:
            c.put(d, at, old if restore else new)
        c.put(d, CAVE, bytes(CAVE_END - CAVE) if restore else cave(getattr(a, "url", None) or URL))

    def plant(self, d):
        for at, old, _ in SITES:
            c.put(d, at, old)
        c.put(d, CAVE, bytes(CAVE_END - CAVE))

    def end(self):
        return CAVE_END


PARTS = {"update-link": Link()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--url", default=URL,
                   help=f"the page Update Now / Update Required OK open (default {URL}; at most {MAX_URL} characters)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
