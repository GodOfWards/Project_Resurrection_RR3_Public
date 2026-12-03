#!/usr/bin/env python3
"""Seasons round reward tiers never read as claimed on iOS (RealRacing3
14.0.1). Simon's edit in i14-beta (2026-11-22), made into a tool. Every
byte: ios/docs/details/ios-patch-details.md section 63.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-25). Not tested on an iPhone by us. Simon's Roundhub
unlock for i14 (with his championships.bin edit, section 62; Simon: "Enables
all roundhub from the 19th November with a 50 year expiration"). Superseded
by Android's served championships.bin (tools/rr3_championships.py v3
`open`, every round live 2026-11-01 -> 2037-01-01; iPhones get it with
rr3_ios_asset_path.py). Tom, 2026-11-25: stay with the Android version, so
this is left out of new builds. The tool is kept so `patches` reads i14.

What the code does (read from i13 and from the Android twin):
a round's progress object keeps the ids of the reward tiers already
claimed in a list at +0x50..+0x58; 0x100ab5e38 (= Android 0x9b50b4) says
whether an id is in that list. Two functions in ChampionshipLogic.cpp ask
it, and the patch makes both get "no" (`bl 0x100ab5e38` -> `mov w0, #0`):

  0x100aaed70  in TierState 0x100aaed4c (= Android 0x9ac0e8, call 0x9ac10c):
               (progress, round, tier) -> bits 4 claimed, 2 locked (round
               VP below the tier's threshold), 1 timed out (round start +
               tier's time < now). Bit 4 is never set.
  0x100aaee90  in NextTier 0x100aaee34 (= Android 0x9ac1c4, call 0x9ac220):
               the first tier that is neither claimed nor timed out
               (claimed ones are passed over and reported as the previous
               tier). It now returns the first tier not timed out, claimed
               or not.

So a tier claimed in EA's time shows as claimable again. Claiming still
refuses a second claim: the claim function 0x100ab57ac (= Android
0x9b4984, "Reward already claimed!") checks the list itself, without
0x100ab5e38. No other caller of 0x100ab5e38 is changed. Android: no tool
writes this patch.

Usage:
  rr3_ios_champ_claim.py check EXE
  rr3_ios_champ_claim.py patch IN OUT [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "champ-claim"
VERSION = "1.0"
IN_LIST = 0x100AB5E38                            # "is this tier id in the claimed list"
TIER_STATE = 0x100AAED4C
NEXT_TIER = 0x100AAEE34
MOV_W0_0 = bytes.fromhex("00008052")            # mov w0, #0


def bl(at, to):
    return struct.pack("<I", 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF))


SITES = [
    (0x100AAED70, bl(0x100AAED70, IN_LIST), MOV_W0_0),   # in TierState
    (0x100AAEE90, bl(0x100AAEE90, IN_LIST), MOV_W0_0),   # in NextTier
]
assert [o.hex() for _a, o, _n in SITES] == ["321c0094", "ea1b0094"]


class ChampClaim(c.Part):
    """One revision so far; `check` names it `@v1`."""

    def state(self, d):
        st, _ = super().state(d)
        return st, "@v1" if st == "patched" else None


PARTS = {"champ-claim": ChampClaim(SITES)}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
