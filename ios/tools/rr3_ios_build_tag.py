#!/usr/bin/env python3
"""Put our build tag in RR3 iOS (RealRacing3 14.0.1), so Settings shows
`14.0.1 [PRR i01-alpha]` and subsync 68 sends it to the server. The iOS
twin of tools/rr3_build_tag.py. Every byte:
ios/docs/details/ios-patch-details.md section 8.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-04): split out of ios/tools/rr3_ios_patch.py v1.8
(its part tag, same bytes). Confirmed on an iPhone with i01 (2026-11-04:
the tag shows).

GetBuildNoFromFile 0x1005f3b50 (reads `hbn` into the caller's 128-byte
buffer x1) -> `mov x0,x1; adr x1,TAG; mov x2,#0x80; b _memcpy (0x1022725b8)`,
then TAG padded with NULs to 128 bytes (max 127 characters, no ';').
The tag: `PRR iNN-CHANNEL` (docs/builds.md "iOS builds").

Usage:
  rr3_ios_build_tag.py check EXE
  rr3_ios_build_tag.py patch IN OUT --tag "PRR i01-alpha" [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "build-tag"
VERSION = "1.0"
SITE = 0x1005F3B50
TAG_LEN = 0x80
STUB = bytes.fromhex("e00301aa61000010021080d297fa7114")
ORIG = bytes.fromhex(
    "ff4301d1f65702a9f44f03a9fd7b04a9fd030191f30301aa286501f008a12d91"
    "08fddf0868040036286501f008816d391f05007141020054e0fd00d000781891"
    "e80300912100805261c20c94f50b40b9bf02027108108052b432881ae10340f9"
    "e00313aae20314aa80fa71947f6a3438e0030091fdc20c94d5000034fd7b44a9"
    "f44f43a9f65742a9ff430191c0035fd6")
assert len(ORIG) == len(STUB) + TAG_LEN


def check_tag(tag):
    b = (tag or "").encode("ascii", "replace")
    if not 1 <= len(b) < TAG_LEN or any(not 0x20 <= ch < 0x7f or ch == 0x3b for ch in b):
        raise SystemExit(f"--tag: 1..{TAG_LEN - 1} printable ASCII characters, no ';'")
    return b


class Tag:
    def state(self, d):
        cur = c.get(d, SITE, len(ORIG))
        if cur == ORIG:
            return "original", None
        if cur[:16] == STUB:
            t = cur[16:].split(b"\0")[0]
            if t and not any(cur[16 + len(t):]) and all(0x20 <= ch < 0x7f and ch != 0x3b for ch in t):
                return "patched", t.decode()
        return "unknown", None

    def apply(self, d, a, restore):
        if restore:
            c.put(d, SITE, ORIG)
        else:
            t = check_tag(a.tag)
            c.put(d, SITE, STUB + t + b"\0" * (TAG_LEN - len(t)))

    def plant(self, d):
        c.put(d, SITE, ORIG)

    def end(self):
        return SITE + len(ORIG)


PARTS = {"build-tag": Tag()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--tag", help='e.g. "PRR i01-alpha"')


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
