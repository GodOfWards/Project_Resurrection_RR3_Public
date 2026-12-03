#!/usr/bin/env python3
"""Livery editor on iOS (RealRacing3 14.0.1): raise the vinyl (decal
layer) limit per car from 50. The iOS twin of tools/rr3_vinyl_limit.py v1
(issue #601). Every byte: ios/docs/details/ios-patch-details.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-13). Same revision as Android v1 (no `@v` in the
entry). Not tested on an iPhone.

The limit is one read-only int32 in __TEXT,__const, 0x102347c10 = 50
(file offset 0x2347c10), as Android's .rodata 0x4c66a0. iOS reads it
directly (`adrp x, 0x102347000; add x, x, #0xc10; ldr w, [x]`; no GOT),
at nine places, the same nine as Android:
- 0x100237c68, 0x10023982c, 0x10023a344: the three "add vinyl" paths,
  `limit <= count` (`cmp x9, x8, asr #6; b.ls`) -> GAMETEXT_OUT_OF_LAYERS_
  TITLE/MSG ("LAYERS LIMIT REACHED") at 0x100237d4c, 0x100239ad4,
  0x10023a538 (Android 0xd847fc, 0xd8634c, 0xd86cd4);
- 0x100237164: the "count / limit" counter text (to_string, "/",
  to_string(limit); Android 0xd83d58);
- 0x100235eac: the layer bar, `limit` slot widgets, slot height = bar
  height x 0.05 (Android 0xd82570);
- 0x1002f60a0, 0x1002f63c8, 0x1002f64d8, 0x1002f6634: debug menu
  Customisation|Add Decals Current Car and Opponents Max Decals
  (Android 0xe3c808, 0xe3d03c, 0xe3d1d8, 0xe3d39c).
No other adrp/add/ldr in __text reaches it and no pointer holds it. A
vinyl is 64 bytes on iOS (`asr #6`; 52 on Android); every compare is
32/64-bit.

This patch writes a new value there (default 300, `--limit N`, 51..1000;
Tom, 2026-11-10, as Android):

  0x102347c10  .word 50  ->  .word 300   (32000000 -> 2c010000)

The 16 bytes before it (two 1.0f pairs, 0000803f...) are checked so a
foreign layout is refused. Nothing else is changed (Android leaves the
decal texture cache of 50 as is too). No code cave used.

Usage:
  rr3_ios_vinyl_limit.py check EXE
  rr3_ios_vinyl_limit.py patch IN OUT [--limit N] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "vinyl-limit"
VERSION = "1.0"
SITE = 0x102347C10              # __TEXT,__const int32, the vinyl limit
ORIGINAL = 50
DEFAULT = 300
LOW, HIGH = ORIGINAL + 1, 1000
BEFORE = bytes.fromhex("000000000000803f000000000000803f")   # i00 bytes at SITE-16


def check_limit(n):
    if n is None or not LOW <= n <= HIGH:
        raise SystemExit(f"--limit must be {LOW}..{HIGH}")
    return n


class Limit:
    addr = SITE

    def value(self, d):
        if c.get(d, SITE - len(BEFORE), len(BEFORE)) != BEFORE:
            return None
        return struct.unpack("<i", c.get(d, SITE, 4))[0]

    def state(self, d):
        n = self.value(d)
        if n == ORIGINAL:
            return "original", None
        if n is not None and LOW <= n <= HIGH:
            return "patched", str(n)
        return "unknown", None

    def apply(self, d, a, restore):
        n = ORIGINAL if restore else check_limit(getattr(a, "limit", DEFAULT))
        c.put(d, SITE, struct.pack("<i", n))

    def plant(self, d):
        c.put(d, SITE - len(BEFORE), BEFORE + struct.pack("<i", ORIGINAL))

    def end(self):
        return SITE + 4


PARTS = {"vinyl-limit": Limit()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--limit", type=int, default=DEFAULT,
                   help=f"vinyls per car, {LOW}..{HIGH} (default {DEFAULT})")


def contents(d):
    """`patches` entry: '' original, None unrecognised, e.g. vinyl-limit=300."""
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
