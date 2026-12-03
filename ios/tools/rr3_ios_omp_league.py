#!/usr/bin/env python3
"""OMP league from the server, on iOS (RealRacing3 14.0.1). The iOS twin
of tools/rr3_omp_league.py v3 (issues #961, #1109; Android guide
docs/omp-league.md). Every byte and how each twin was found:
ios/docs/details/ios-patch-details.md section 64.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-26): `patches` entry `omp-league@v3` (`@v2`, `@v1`
with --version), as Android's. Not tested on an iPhone.

The game numbers OMP leagues 1 = A, 2 = B, anything else = C. i00 always
plays league 1: Race Now sets the phone's league mp+0x120 to 1. With this
patch the phone takes its league from the server (10536 field 32, the OMP
schedule's +0x1a8), and every screen shows the same current track.

v1 (`omp-league@v1`), two sites:
  0x1007c3284  mov w8, #1 -> bl league_from_server  (Race Now; Android
               0x14ca1d0): field 32 when 1..3, else 1.
  0x10044e560  add w9, w21, w22 -> add w9, w21, #1  (the current race
               0x10044e468; Android 0xf7426c): (flag + 1 + t / period) % 3
               for every league.
v2 (`omp-league@v2`): v1 plus
  0x100450d1c  ldr w20, [x8, #0x120] -> bl league_for_entry (the car-list
               choice 0x100450b3c every OMP entry calls before car select;
               Android 0xf76e18): field 32 when 1..3 (stored in mp+0x120
               too), else mp+0x120.
v3 (`omp-league@v3`, default): v2 plus
  0x100452ef8  adrp x8, 0x103287000 -> bl sync_on_invite (the OMP invite
               handler 0x100452eb8; Android 0xf790e8): SyncData(sched, 1)
               (0x10044f3d4), as the debug menu's Force Schedule Sync, then
               the moved adrp.

Cave 0x102b52540..0x102b525b0 (ios/tools/asm/rr3_ios_omp_league.s; v1 32
bytes, v2 48, v3 32), the first part of the space given to the league
ports (0x102b52540..0x102b52a00, the unused tail of community's old
slot); rr3_ios_omp_leaguecard.py follows at 0x102b525b0. No flag bytes.

Usage:
  rr3_ios_omp_league.py check EXE
  rr3_ios_omp_league.py patch IN OUT [--version 1|2|3] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "omp-league"
VERSION = "1.0"
REQUIRES = []                          # the caves need nothing from another tool
VERSIONS = (1, 2, 3)
LATEST = 3

RACE_NOW = 0x1007C3284                 # mov w8, #1 before str w8, [x24, #0x120]
ROTATION = 0x10044E560                 # add w9, w21, w22 (flag + league) in 0x10044e468
ENTRY = 0x100450D1C                    # v2: ldr w20, [x8, #0x120] in 0x100450b3c
INVITE = 0x100452EF8                   # v3: adrp x8, 0x103287000 in the invite handler 0x100452eb8
CAVE = 0x102B52540                     # v1: league_from_server
CAVE2 = 0x102B52560                    # v2: league_for_entry
CAVE3 = 0x102B52590                    # v3: sync_on_invite
CAVE_END = 0x102B525B0                 # end of this tool's slot (the league card follows)
SCHED = 0x103250CF0                    # &the OMP schedule object pointer
SYNC_DATA = 0x10044F3D4                # OnlineMultiplayerSchedule::SyncData(sched, force)


def bl(at, to):
    return struct.pack("<I", 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF))


def w(x):
    return struct.pack("<I", x)


# ios/tools/asm/rr3_ios_omp_league.s linked as its build line says.
CODE1 = bytes.fromhex("e80240f9a80000b408a941b9090500513f0900714900005428008052c0035fd6")
CODE2 = bytes.fromhex("ea3700d04a7946f90a0100b44ba941b96a0500515f09007188000054f4030b2a"
                      "142101b9c0035fd6142141b9c0035fd6")
CODE3 = bytes.fromhex("fd7bbfa9e83700d0007946f9210080528df36397fd7bc1a8a83900b0c0035fd6")
assert (len(CODE1), len(CODE2), len(CODE3)) == (32, 48, 32)
assert CAVE + len(CODE1) == CAVE2 and CAVE2 + len(CODE2) == CAVE3 and CAVE3 + len(CODE3) == CAVE_END
assert CODE3[16:20] == bl(CAVE3 + 16, SYNC_DATA)

# address: (i00, v1, v2, v3)
SITES = {
    RACE_NOW: (w(0x52800028), bl(RACE_NOW, CAVE), bl(RACE_NOW, CAVE), bl(RACE_NOW, CAVE)),
    ROTATION: (w(0x0B1602A9), w(0x110006A9), w(0x110006A9), w(0x110006A9)),   # add w9, w21, #1
    ENTRY: (w(0xB9412114), w(0xB9412114), bl(ENTRY, CAVE2), bl(ENTRY, CAVE2)),
    INVITE: (w(0xB00171A8), w(0xB00171A8), w(0xB00171A8), bl(INVITE, CAVE3)),
    CAVE: (bytes(32), CODE1, CODE1, CODE1),
    CAVE2: (bytes(48), bytes(48), CODE2, CODE2),
    CAVE3: (bytes(32), bytes(32), bytes(32), CODE3),
}


def image(v):
    """{address: bytes} for i00 (0) or a version."""
    return {a: ws[v] for a, ws in SITES.items()}


def version_of(d):
    for v in (0,) + VERSIONS:
        if all(c.get(d, a, len(b)) == b for a, b in image(v).items()):
            return v
    return None


class League:
    def __init__(self):
        # (address, original, latest) for every address any version writes
        self.sites = [(a, ws[0], ws[LATEST]) for a, ws in SITES.items()]

    def state(self, d):
        v = version_of(d)
        if v is None:
            return "unknown", None
        return ("original", None) if v == 0 else ("patched", f"@v{v}")

    def apply(self, d, a, restore):
        v = 0 if restore else (getattr(a, "version", None) or LATEST)
        if v not in (0,) + VERSIONS:
            raise SystemExit("--version must be 1, 2 or 3")
        for at, b in image(v).items():
            c.put(d, at, b)

    def plant(self, d):
        for at, b in image(0).items():
            c.put(d, at, b)

    def end(self):
        return max(a + len(ws[0]) for a, ws in SITES.items())


PARTS = {"omp-league": League()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--version", type=int, choices=VERSIONS, default=LATEST,
                   help="3 (default): v2 + the invite popup forces a 10536 sync (Android v3); "
                        "2: v1 + invites and matchmaking use the schedule's league; "
                        "1: Race Now's league from the server and one track rotation")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
