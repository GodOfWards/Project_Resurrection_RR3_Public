#!/usr/bin/env python3
"""Bring back EA's Weekly Time Trials on iOS (RealRacing3 14.0.1).

wtt@v2 (the default, Simon's i14-beta revision): only the WTTs move to a new
start date while the records load; plain LTS, Seasons LTS and Time Trial
Competitions (TTC) keep EA's dates. wtt@v1 (`--version 1`) moves all four,
as Android's tools/rr3_wtt.py v2 (same shifts, cutoffs and date rules; this
tool reuses that module's date code). Every byte:
ios/docs/details/ios-patch-details.md sections 18 (v1) and 61 (v2).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-25): wtt@v2, Simon's WTT-only revision (i14-beta,
2026-11-22): on his iPhone, moving plain and Seasons LTS brought up a
274 MB download screen at start-up and moving TTC a 74 MB one; WTT only
starts without one. Version 1.0 (2026-11-06, issue #399): wtt@v1. Not
tested on an iPhone by us. The game also needs our events.dat /
championships.bin (CC's asset update; iPhones get it only with
rr3_ios_asset_path.py, #401) for the records after EA's last.

One part. Hook in the LTS parser 0x1000df704 (= Android 0xc32f70):
  0x1000dfa58  `sub x11, x19, x25` (6b0219cb) -> `bl CAVE`
  v2: 0x102341e34  144 bytes (ios/tools/asm/rr3_ios_wtt.s): community LTS
      and end = 0 kept; WTT (sub type 2 + flag) moved by SHIFT_WTT; plain
      LTS, Seasons LTS and TTC (sub type 2 without the flag, its own block)
      by 0; records ending after EA's last (ours) kept; then the replaced
      `sub`.
  v1: 0x102341da0  124 bytes (ios/tools/asm/rr3_ios_wtt_v1.s): the same
      without the TTC block; Seasons LTS (sub type 0 with a round) moved by
      SHIFT_ROUND, other sub type 0 and 2 by SHIFT_LTS.
Options: --start (a Tuesday; WTT week 1, default 2026-11-17); with
--version 1 also --lts-start and --round-start (default 2026-11-17).
`patches` entry: wtt@v2=2026-11-17 (v1: wtt=2026-11-17+lts=2026-11-17+rounds=2026-11-17).

Usage:
  rr3_ios_wtt.py check EXE
  rr3_ios_wtt.py patch IN OUT [--start YYYY-MM-DD] [--restore]
  rr3_ios_wtt.py patch IN OUT --version 1 [--start ...] [--lts-start ...] [--round-start ...]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, "..", "..", "tools"))
import rr3_ios_common as c  # noqa: E402
import rr3_wtt as A  # noqa: E402   Android's dates, cutoffs and checks

NAME = "wtt"
VERSION = "1.1"
SITE = 0x1000DFA58
SITE_ORIG = bytes.fromhex("6b0219cb")            # sub x11, x19, x25
END = 0x102342000                                # end of the zero gap after __objc_stubs

# v1: ios/tools/asm/rr3_ios_wtt_v1.s with the default dates (2026-11-17 for all three)
CAVE_V1 = 0x102341DA0
TEMPLATE_V1 = list(struct.unpack("<31I", bytes.fromhex(
    "7f07007180030054e92f40f9490300b47f0b007101010054e84f40b9a80100340a6088d2"
    "0af0a1f208188dd20828adf20c000014e8dfc6394800f836e8d740f9880000b40a7093d2"
    "ca60a1f2030000140a009cd24a83a2f2081087d2e828adf23f0108eb8c00005473020a8b"
    "29010a8be92f00f96b0219cbc0035fd6")))
# v2: ios/tools/asm/rr3_ios_wtt.s, built with the same SHIFT_* as v1's template
# (the tool writes 0 for round, LTS and TTC). v1's cave has only 128 zero bytes
# before debug-menu `modes` (0x102341e20..0x102341e34), so v2 sits after it.
CAVE_V2 = 0x102341E34
TEMPLATE_V2 = list(struct.unpack("<36I", bytes.fromhex(
    "7f07007180030054e92f40f9490300b47f0b007101010054e84f40b9080300340a6088d2"
    "0af0a1f208188dd20828adf20c000014e8dfc6394800f836e8d740f9880000b40a7093d2"
    "ca60a1f2030000140a009cd24a83a2f2081087d2e828adf23f0108eb8c00005473020a8b"
    "29010a8be92f00f96b0219cbc0035fd60a009cd24a83a2f2081087d2e828adf2f5ffff17")))
assert TEMPLATE_V2[:31] == TEMPLATE_V1[:7] + [0x34000308] + TEMPLATE_V1[8:]   # only `cbz w8` retargeted
IMM = {"wtt": (8, 10), "cutoff_wtt": (10, 8), "round": (17, 10), "lts": (20, 10), "cutoff_lts": (22, 8),
       "ttc": (31, 10), "cutoff_ttc": (33, 8)}
REV = {1: (CAVE_V1, TEMPLATE_V1), 2: (CAVE_V2, TEMPLATE_V2)}
CAVE_V1_LEN, CAVE_V2_LEN = 4 * len(TEMPLATE_V1), 4 * len(TEMPLATE_V2)
assert CAVE_V1 + CAVE_V1_LEN <= 0x102341E20 and CAVE_V2 + CAVE_V2_LEN <= END
# the current revision, for tests and other tools' overlap checks
CAVE, CAVE_LEN = CAVE_V2, CAVE_V2_LEN


def bl(at, to):
    return struct.pack("<I", 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF))


def cave_words(wtt, lts, rnd, ttc=None, version=2):
    """The cave's words; v1 has no TTC block (TTC takes the LTS shift)."""
    w = list(REV[version][1])
    vals = [("wtt", wtt), ("cutoff_wtt", A.CUTOFF), ("round", rnd), ("lts", lts), ("cutoff_lts", A.CUTOFF_LTS)]
    if version == 2:
        vals += [("ttc", lts if ttc is None else ttc), ("cutoff_ttc", A.CUTOFF_LTS)]
    for name, value in vals:
        k, rd = IMM[name]
        w[k:k + 2] = A.mov32(rd, value)
    return w


_DEF = (A.shift_for(A.DEFAULT_START),
        A.day_shift_for(A.DEFAULT_START, A.FIRST_LTS, A.CUTOFF_LTS, "--lts-start"),
        A.day_shift_for(A.DEFAULT_START, A.FIRST_ROUND, A.LAST_ROUND_END, "--round-start"))
# The templates are the default-date builds; cave_words with those dates must give them back.
assert cave_words(*_DEF, version=1) == TEMPLATE_V1 and cave_words(*_DEF, version=2) == TEMPLATE_V2


class Wtt:
    def shifts(self, d):
        """None (original), (version, wtt, lts, round) if ours, False otherwise."""
        site = c.get(d, SITE, 4)
        caves = {v: c.get(d, at, 4 * len(t)) for v, (at, t) in REV.items()}
        if site == SITE_ORIG and not any(any(b) for b in caves.values()):
            return None
        for v, (at, t) in REV.items():
            other = caves[3 - v]
            if site != bl(SITE, at) or any(other):
                continue
            w = list(struct.unpack("<%dI" % len(t), caves[v]))
            wtt, rnd, lts = A.imm32(w, 8), A.imm32(w, 17), A.imm32(w, 20)
            if wtt % A.WEEK:
                continue
            if v == 1 and w == cave_words(wtt, lts, rnd, version=1) and not lts % A.DAY and not rnd % A.DAY:
                return 1, wtt, lts, rnd
            if v == 2 and w == cave_words(wtt, 0, 0, 0, version=2):   # v2 writes 0 for the rest
                return 2, wtt, 0, 0
        return False

    def state(self, d):
        s = self.shifts(d)
        if s is None:
            return "original", None
        if s is False:
            return "unknown", None
        v, wtt, lts, rnd = s
        if v == 2:
            return "patched", f"@v2={A.start_for(wtt)}"
        return "patched", (f"{A.start_for(wtt)}+lts={A.start_for(lts, A.FIRST_LTS)}"
                           f"+rounds={A.start_for(rnd, A.FIRST_ROUND)}")

    def apply(self, d, a, restore):
        for at, t in REV.values():                  # either revision's cave back to zero
            c.put(d, at, bytes(4 * len(t)))
        if restore:
            c.put(d, SITE, SITE_ORIG)
            return
        version = int(getattr(a, "version", None) or 2)
        if version not in REV:
            raise SystemExit("--version: 1 or 2")
        wtt = A.shift_for(getattr(a, "start", None) or A.DEFAULT_START)
        if version == 2:
            if getattr(a, "lts_start", None) or getattr(a, "round_start", None):
                raise SystemExit("--lts-start / --round-start are for --version 1 (v2 moves only the WTTs)")
            words = cave_words(wtt, 0, 0, 0, version=2)
        else:
            lts = A.day_shift_for(getattr(a, "lts_start", None) or A.DEFAULT_START, A.FIRST_LTS, A.CUTOFF_LTS,
                                  "--lts-start")
            rnd = A.day_shift_for(getattr(a, "round_start", None) or A.DEFAULT_START, A.FIRST_ROUND,
                                  A.LAST_ROUND_END, "--round-start")
            words = cave_words(wtt, lts, rnd, version=1)
        at = REV[version][0]
        c.put(d, at, struct.pack("<%dI" % len(words), *words))
        c.put(d, SITE, bl(SITE, at))

    def plant(self, d):
        c.put(d, SITE, SITE_ORIG)
        for at, t in REV.values():
            c.put(d, at, bytes(4 * len(t)))

    def end(self):
        return CAVE_V2 + CAVE_V2_LEN


PARTS = {"wtt": Wtt()}
DEFAULT_PARTS = ["wtt"]


def add_args(p):
    p.add_argument("--version", type=int, choices=sorted(REV),
                   help="revision to write (default 2, WTT only; 1 also moves LTS, Seasons and TTC)")
    p.add_argument("--start", help=f"WTT week 1, a Tuesday (default {A.DEFAULT_START})")
    p.add_argument("--lts-start", help=f"--version 1: plain LTS and TTC start (default {A.DEFAULT_START})")
    p.add_argument("--round-start", help=f"--version 1: Seasons LTS start (default {A.DEFAULT_START})")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
