#!/usr/bin/env python3
"""Race Selector P2P mode on iOS (RealRacing3 14.0.1): phones meet only with
the same track (v1) and the same laps (v2), and a selector race never lands
in an OMP room (v3). The iOS twin of tools/rr3_selector_p2p.py v3
(`selector-p2p@v3`, issues #469, #689); same events, so MP and CC treat an
iPhone's room like an Android phone's. Every byte:
ios/docs/details/ios-patch-details.md (selector-p2p section).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-13, issue #689): Android v3 (default), v2 and v1.
Version 1.0 (2026-11-10, issue #469): Android v2 and v1. The revisions in
`contents()` follow Android's numbering (@v3 = Android v3), not the tool's
version. Not tested on an iPhone.

The selector's P2P mode (mode 24, 0x100a600dc `cmp w1, #0x18` in the
selector start 0x100a6009c) puts the picked track in the track holder
0x103250cf8 and tail-calls the OMP matchmaking 0x100450074(omp) at
0x100a6019c. Its two event builders (0x10045015c, 0x100450658) compute

    event = ([omp+0x4c8] % 10) * 1000 + env * 100 + [mp+0x120]

with mp = [[game+0x47a0]+0x188] (game = [0x103251e60]). The selector has
slot -1 (until an OMP race in the same session leaves it set, #689) and
nothing sets [mp+0x120]: -1000 + a leftover, any track meets any track.

v3, as Android v3 (cave 0x102b52a00, 320 bytes,
ios/tools/asm/rr3_ios_selector_p2p.s):

  0x1004501b4  ldr w20, [x8, #0x120]   142141b9 -> bl 0x102b52a00  (A3, builder 1)
  0x100450694  ldr w26, [x22, #0x120]  da2241b9 -> bl 0x102b52a54  (B3, builder 2)
  0x100a60f78  strh wzr, [x0, #0x20]   1f400079 -> b  0x102b52aac  (C, screen UI)
  0x100a610bc  strh wzr, [x19, #0x28]  7f520079 -> b  0x102b52abc  (D, ImGui UI)
  0x100a600e4  add x0, x8, #0xa50      00412991 -> bl 0x102b52acc  (E, P2P start)
  0x100a6019c  b 0x100450074           b6bfe717 -> b  0x102b52ae8  (F, its matchmaking call)
  0x102b52a00  zeros -> 320 bytes of code (CODE_V3)

F: marker on ([mp+0x120] = 0x5e1e0000 | (laps & 0xff)), the matchmaking
call, marker off (back to the laps) whatever happened. A3/B3: with the
marker, -(track * 4096 + laps * 16) instead of [mp+0x120], marker off, and
slot -1 whatever slot is left, so the event is -1000 + env * 100 -
4096 * track - 16 * laps (the same number v2 and Android v2/v3 send);
without it, as the original. C/D: the lap slider is on in mode 24. E: P2P
start copies the slider's laps (this+0x10) into [mp+0x120] (iOS adds a
null check on mp; F too).

Differences from Android: iOS tail-calls the matchmaking (F is entered with
b, keeps the caller's x30 in its own frame); iOS loads the slot just after
the hooked load, so with the marker A3/B3 skip that load (return to lr + 4)
and set x8 / x27 to -1 themselves; B3 puts x0 back; the holder and the game
pointer are plain globals (no GOT).

v2 (`selector-p2p@v2`, `--version 2`): A/B test slot < 0 instead of the
marker, no F; at 0x102b52a00 (184 bytes: A 0x102b52a00, B 0x102b52a3c,
C 0x102b52a7c, D 0x102b52a8c, E 0x102b52a9c). v1 (`selector-p2p`,
`--version 1`): A and B only, -(track * 1024), at 0x102b52a00 / 0x102b52a30
(100 bytes). `check` recognises both; `patch` turns either into v3.

Usage:
  rr3_ios_selector_p2p.py check EXE
  rr3_ios_selector_p2p.py patch IN OUT [--version 1|2|3] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "selector-p2p"
VERSION = "1.1"
REQUIRES = []                         # the cave needs nothing switched off first
LATEST = 3

SITE_A, ORIG_A = 0x1004501B4, bytes.fromhex("142141b9")     # ldr w20, [x8, #0x120]
SITE_B, ORIG_B = 0x100450694, bytes.fromhex("da2241b9")     # ldr w26, [x22, #0x120]
SITE_C, ORIG_C = 0x100A60F78, bytes.fromhex("1f400079")     # strh wzr, [x0, #0x20]
SITE_D, ORIG_D = 0x100A610BC, bytes.fromhex("7f520079")     # strh wzr, [x19, #0x28]
SITE_E, ORIG_E = 0x100A600E4, bytes.fromhex("00412991")     # add x0, x8, #0xa50
SITE_F, ORIG_F = 0x100A6019C, bytes.fromhex("b6bfe717")     # b 0x100450074 (matchmaking)
CAVE, CAVE_END = 0x102B52A00, 0x102B52E00                   # the coordinator's slot
HOLDER = 0x103250CF8                  # the selector's track holder (encrypted int)
TRACK_ID = 0x100029548                # encrypted-int getter (= Android 0x991c8c)
GAMEPTR = 0x103251E60                 # the game global
MATCH = 0x100450074                   # OMP matchmaking (= Android 0xf76084)
MARK = 0x5E1E0000                     # v3 marker: [mp+0x120] = MARK | laps during F's call

# ios/tools/asm/rr3_ios_selector_p2p.s linked at 0x102b52a00 (build line there)
CODE_V3 = bytes.fromhex(
    "142141b9897e08530ac08352ca0ba0723f010a6b40000054c0035fd6941e0012"
    "142101b9fd7bbfa9fd030091e03700d000e03391c55a5397946e1c539432000b"
    "f403144b08008092fd7bc1a8de130091c0035fd6da2241b9497f08530ac08352"
    "ca0ba0723f010a6b40000054c0035fd65a1f0012da2201b9fd7bbfa9fd030091"
    "e03700d000e03391b05a53975a6f1c535a33000bfa031a4b1b008092e00313aa"
    "fd7bc1a8de130091c0035fd61f610071e9179f1a0940007931397c171f610071"
    "e9179f1a695200797e397c17091040b90ad163f94ac540f94a0000b4492101b9"
    "00412991c0035fd6fd7bbfa9fd030091e93700f0293147f929d163f929c540f9"
    "a90000b42a2141b94a1d0012cac3ab722a2101b958f56397e93700f0293147f9"
    "29d163f929c540f9890000b42a2141b94a1d00122a2101b9fd7bc1a8c0035fd6")
# the same file with --defsym V2=1
CODE_V2 = bytes.fromhex(
    "142141b969ca84b94900f8b7c0035fd6fd7bbfa9fd030091e03700d000e03391"
    "ca5a5397941e0012946e1c539432000bf403144bfd7bc1a8c0035fd6da2241b9"
    "69ca84b94900f8b7c0035fd6fd7bbfa9fd030091e03700d000e03391bb5a5397"
    "5a1f00125a6f1c535a33000bfa031a4be00313aafd7bc1a8c0035fd61f610071"
    "e9179f1a094000793d397c171f610071e9179f1a695200798a397c17091040b9"
    "0ad163f94ac540f94a0000b4492101b900412991c0035fd6")
# the same file with --defsym V1=1
CODE_V1 = bytes.fromhex(
    "142141b969ca84b94900f8b7c0035fd6fd7bbfa9fd030091e03700d000e03391"
    "ca5a5397f42b004bfd7bc1a8c0035fd6da2241b969ca84b94900f8b7c0035fd6"
    "fd7bbfa9fd030091e03700d000e03391be5a5397fa2b004be00313aafd7bc1a8"
    "c0035fd6")
A3, B3, C3, D3, E3, F3 = CAVE, CAVE + 0x54, CAVE + 0xAC, CAVE + 0xBC, CAVE + 0xCC, CAVE + 0xE8
A2, B2, C2, D2, E2 = CAVE, CAVE + 0x3C, CAVE + 0x7C, CAVE + 0x8C, CAVE + 0x9C
A1, B1 = CAVE, CAVE + 0x30
CAVE_LEN = len(CODE_V3)
assert CAVE_LEN == 320 and len(CODE_V2) == 184 and len(CODE_V1) == 100 and CAVE + CAVE_LEN <= CAVE_END
assert CODE_V3[0:4] == ORIG_A and CODE_V3[0x54:0x58] == ORIG_B and CODE_V3[0xE0:0xE4] == ORIG_E
assert CODE_V2[0:4] == ORIG_A and CODE_V2[0x3C:0x40] == ORIG_B and CODE_V2[0xB0:0xB4] == ORIG_E
assert CODE_V1[0:4] == ORIG_A and CODE_V1[0x30:0x34] == ORIG_B


def bl(at, to):
    return struct.pack("<I", 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF))


def b(at, to):
    return struct.pack("<I", 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF))


ORIGINAL = {SITE_A: ORIG_A, SITE_B: ORIG_B, SITE_C: ORIG_C, SITE_D: ORIG_D, SITE_E: ORIG_E,
            SITE_F: ORIG_F, CAVE: bytes(CAVE_LEN)}
assert ORIG_F == b(SITE_F, MATCH)


def image(v):
    """{address: bytes} for the original (0) or a version."""
    if v == 0:
        return dict(ORIGINAL)
    if v == 1:
        return {**ORIGINAL, SITE_A: bl(SITE_A, A1), SITE_B: bl(SITE_B, B1),
                CAVE: CODE_V1 + bytes(CAVE_LEN - len(CODE_V1))}
    if v == 2:
        return {**ORIGINAL, SITE_A: bl(SITE_A, A2), SITE_B: bl(SITE_B, B2), SITE_C: b(SITE_C, C2),
                SITE_D: b(SITE_D, D2), SITE_E: bl(SITE_E, E2), CAVE: CODE_V2 + bytes(CAVE_LEN - len(CODE_V2))}
    return {SITE_A: bl(SITE_A, A3), SITE_B: bl(SITE_B, B3), SITE_C: b(SITE_C, C3),
            SITE_D: b(SITE_D, D3), SITE_E: bl(SITE_E, E3), SITE_F: b(SITE_F, F3), CAVE: CODE_V3}


def version_of(d):
    """0 original, 1..3 patched, None unrecognised."""
    for v in (0, 1, 2, 3):
        if all(c.get(d, a, len(w)) == w for a, w in image(v).items()):
            return v
    return None


class P2P:
    def __init__(self):
        # (address, original, latest) for every address any version writes
        self.sites = [(a, ORIGINAL[a], w) for a, w in image(LATEST).items()]

    def state(self, d):
        v = version_of(d)
        if v is None:
            return "unknown", None
        if v == 0:
            return "original", None
        return "patched", None if v == 1 else f"@v{v}"

    def apply(self, d, a, restore):
        v = 0 if restore else (getattr(a, "version", None) or LATEST)
        if v not in (0, 1, 2, 3):
            raise SystemExit("--version must be 1, 2 or 3")
        for at, w in image(v).items():
            c.put(d, at, w)

    def plant(self, d):
        for at, w in ORIGINAL.items():
            c.put(d, at, w)

    def end(self):
        return max(a + len(w) for a, w in ORIGINAL.items())


PARTS = {"selector-p2p": P2P()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--version", type=int, choices=(1, 2, 3), default=LATEST,
                   help="1: track only (Android v1); 2: track and laps, lap slider on (Android v2); "
                        "3 (default): as 2, never an OMP room (Android v3)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
