#!/usr/bin/env python3
"""Let Time Trial run more than one lap on iOS (RealRacing3 14.0.1). The
iOS twin of tools/rr3_tt_laps.py. Every byte:
ios/docs/details/ios-patch-details.md section 9.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-06, issue #399): best v3 (= Android best v5, issue
#5): Watch Replay plays once and ends. Version 1.0 (2026-11-04): split out
of ios/tools/rr3_ios_patch.py v1.8 (its part laps, same bytes; best was
v2).

--laps {2,3,5,9,17,unlimited,reset,best}. The lap-timing tick 0x1004aa53c
(TimeTrialMode+0x1b0, fields 0x20 lower than Android's):
  N / unlimited  0x1004aa5b4 `tbnz w8,#31,0x1004aa5f8` -> `tbz w8,#k,...`:
                 finish after 2**k + 1 laps (unlimited k = 30).
  reset          0x1004aa5b4 -> `b 0x1004aa640`: the timer restarts every lap.
  best (v3)      = Android best v5: as v2, and first: when the timing object's
                 Watch Replay flag (+0x13c; Android +0x15c; stored by the
                 constructor at 0x1004aa79c, read on restart at 0x1004aa640)
                 is set, the lap finishes as usual, so a replay plays once
                 and ends. 160 bytes; keeps the lap time in w20 (the tick
                 0x1004aa538 saves x20 and never uses it), so no stack. Not
                 tested on an iPhone.
  best v2        = Android best v4: 0x1004aa5b4 stays; 0x1004aa5dc `mov w8,#2`
                 -> `b 0x102341700`, a 168-byte cave in the __TEXT gap: an
                 invalid lap restarts; a lap that beats the stored best (or
                 none stored) finishes as usual; a slower one clears the
                 node times and restarts. Confirmed (i02, 2026-11-05).
                 `--best-version 2` writes it.
  best v1        (build i01) read the event at game+0x11680 instead of
                 +0x10680 and crashed at the first finish line. `check`
                 recognises it; `patch` writes v3. The cave area is
                 compared and cleared over 168 bytes (the longest), so a
                 shorter version leaves no old bytes behind.

Usage:
  rr3_ios_tt_laps.py check EXE
  rr3_ios_tt_laps.py patch IN OUT --laps MODE [--best-version 1|2|3] [--restore]
"""
import struct
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "tt-laps"
VERSION = "1.1"
SITE = 0x1004AA5B4
ORIG = 0x37F80228                       # tbnz w8, #31, 0x1004aa5f8
RESET = 0x14000023                      # b 0x1004aa640
LAPS = {"2": 0, "3": 1, "5": 2, "9": 3, "17": 4, "unlimited": 30}
HOOK = 0x1004AA5DC
HOOK_ORIG = bytes.fromhex("48008052")   # mov w8, #2
HOOK_NEW = bytes.fromhex("495c7a14")    # b 0x102341700
CAVE = 0x102341700
CAVE_END = 0x102342000                  # __const starts here
EVENT_AT = 0x2C                         # mov w9, #<event offset low part>
BEST = {                                # best versions; patch writes the latest
    3: bytes.fromhex(                   # = Android v5 (tools/asm iOS listing: ios-patch-details.md section 9)
        "69f2443909030035692e44b93f0500318000005409008012692e04b914000014"
        "e00313aa26a38597f403002a68825df809d080522900a072016969f8410100b4"
        "00e11191066c9097a8d79d97c00000b4090840b93f0100716d0000549f02096b"
        "6a000054480080529ea3851768de40f9680100b4080940f9280100b4085d4091"
        "08211c91092940a90b0080123f010aeb620000542b4500b8fdffff17a9a38517"),
    2: bytes.fromhex(
        "692e44b93f0500318000005409008012692e04b918000014f50f1ff8e00313aa"
        "27a38597f503002a68825df809d080522900a072016969f8810100b400e11191"
        "076c9097a9d79d97000100b4090840b93f010071ad000054bf02096b6b000054"
        "f50741f804000014f50741f8480080529ca3851768de40f9680100b4080940f9"
        "280100b4085d409108211c91092940a90b0080123f010aeb620000542b4500b8"
        "fdffff17a7a38517"),
    1: bytes.fromhex(
        "692e44b93f0500318000005409008012692e04b918000014f50f1ff8e00313aa"
        "27a38597f503002a68825df809d082522900a072016969f8810100b400e11191"
        "076c9097a9d79d97000100b4090840b93f010071ad000054bf02096b6b000054"
        "f50741f804000014f50741f8480080529ca3851768de40f9680100b4080940f9"
        "280100b4085d409108211c91092940a90b0080123f010aeb620000542b4500b8"
        "fdffff17a7a38517"),
}
BEST_LATEST = max(BEST)
CAVE_LEN = max(len(v) for v in BEST.values())          # 168: compare / clear over the longest
assert len(BEST[3]) == 160 and BEST[3][:4] == bytes.fromhex("69f24439")    # ldrb w9, [x19, #0x13c]
assert BEST[2][EVENT_AT:EVENT_AT + 4] == bytes.fromhex("09d08052")      # mov w9, #0x680
assert BEST[1][EVENT_AT:EVENT_AT + 4] == bytes.fromhex("09d08252")      # mov w9, #0x1680 (wrong)


def word(mode):
    if mode == "reset":
        return RESET
    if mode not in LAPS:
        raise SystemExit("--laps: one of 2, 3, 5, 9, 17, unlimited, reset, best")
    return (ORIG & ~(1 << 24) & ~(31 << 19)) | (LAPS[mode] << 19)        # tbz w8, #k


class Laps:
    def state(self, d):
        w = struct.unpack("<I", c.get(d, SITE, 4))[0]
        h, cave = c.get(d, HOOK, 4), c.get(d, CAVE, CAVE_LEN)
        if w == ORIG and h == HOOK_NEW:
            for v, code in BEST.items():
                if cave == code + bytes(CAVE_LEN - len(code)):
                    return "patched", f"best@v{v}"
            return "unknown", None
        if h != HOOK_ORIG or any(cave):
            return "unknown", None
        if w == ORIG:
            return "original", None
        for mode in list(LAPS) + ["reset"]:
            if w == word(mode):
                return "patched", mode
        return "unknown", None

    def apply(self, d, a, restore):
        c.put(d, HOOK, HOOK_ORIG)
        c.put(d, CAVE, bytes(CAVE_LEN))
        if restore or a.laps == "best":
            c.put(d, SITE, struct.pack("<I", ORIG))
            if not restore:
                v = getattr(a, "best_version", None) or BEST_LATEST
                if v not in BEST:
                    raise SystemExit(f"--best-version: one of {sorted(BEST)}")
                c.put(d, HOOK, HOOK_NEW)
                c.put(d, CAVE, BEST[v])
        else:
            if a.laps is None:
                raise SystemExit("--laps is needed")
            c.put(d, SITE, struct.pack("<I", word(a.laps)))

    def plant(self, d):
        c.put(d, SITE, struct.pack("<I", ORIG))
        c.put(d, HOOK, HOOK_ORIG)

    def end(self):
        return CAVE_END


PARTS = {"tt-laps": Laps()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--laps", help="2, 3, 5, 9, 17, unlimited, reset or best")
    p.add_argument("--best-version", type=int, choices=sorted(BEST), default=BEST_LATEST,
                   help=f"best: which version to write (default {BEST_LATEST})")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
