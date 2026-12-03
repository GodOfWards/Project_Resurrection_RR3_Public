#!/usr/bin/env python3
"""OMP league from the server, in libRealRacing3.so (v14.0.1, arm64,
develified build). Issue #961 stage 1 (research #927,
analysis/omp-card-leagues.md). Guide: docs/omp-league.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The lib numbers OMP leagues 1 = A, 2 = B, anything else = C (payout
0xf7f71c, car lists, lap words). Develified always plays league 1: Race
Now sets the phone's league mp+0x120 to the constant 1. With this patch
the phone takes its league from the server, and every screen shows the
same current track whatever the league.

v1 (`omp-league@v1`), two sites:

  0x14ca1d0  mov w8, #1          -> bl 0xfed84c   Race Now: the league is
             10536 field 32 (OMP schedule +0x1a8, which rr3_cc_server.py
             v6.35+ sets to the player's league in the lib's numbering)
             when it is 1..3, else 1 (as develified). MemberStatus 10548
             (0x14ca204) reports it to the server as before.
  0xf7426c   add w9, w9, w21     -> add w9, w9, #1   the current race
             (0xf74168) ignores the league: (flag + 1 + t / period) % 3,
             the rule the server's StartMatch uses. Without it a phone in
             league 2 showed another current track on car select and the
             pit lane than the race used (#961 side finding).

v2 (`omp-league@v2`; #961, Tom 2026-11-25: an invite race in
the host's league, "option B"; analysis/mp-invites.md section 6): v1 plus
one site, so every OMP entry picks its car list by the schedule's league:

  0xf76e18   ldr w20, [x9, #0x120] -> bl 0x1584674 (league_for_entry):
             0xf76bf8, which matchmaking (0xf766ac), the host's invite
             room (0xf76198) and the invited friend's CONFIRM (0xf79e38)
             all call before car select, chose car list 1 / 2 / other by
             the phone's league mp+0x120. Only Race Now set that first, so
             an invite used whatever the last race left (CC's StartMatch
             league after an OMP race, 0 = C after a Race Selector race).
             Now: the schedule's +0x1a8 (10536 field 32, or the league
             card's last tap) when it is 1..3, stored in mp+0x120 too; else
             mp+0x120 as before. With CC's invite league switch the friend's
             next 10536 brings the host's league.

v3 (`omp-league@v3`, default; #1109, Tom 2026-11-25, for b62;
analysis/custom-rooms.md section 7): v2 plus one site, so opening an
invite link forces a 10536 schedule sync before CONFIRM:

  0xf790e8   adrp x8, 0x1f6d000 -> bl 0x1b4ff48 (sync_on_invite): the OMP
             invite handler 0xf790ac (the CONFIRM popup for an
             rr3://MultiplayerInvite link, from the deep link 0x14c2e20 and
             0xf78f60) never synced, so car select used the car lists of the
             phone's last sync. Now it calls
             OnlineMultiplayerSchedule::SyncData([[GOT 0x1f6dac0]], 1)
             (0xf753d4; force = send at once), as the debug menu's OMP >
             Force Schedule Sync does (0xe4e5b0), then redoes the moved adrp.
             The reply (a room's car group, field 32's league) has to land
             before the player taps CONFIRM; there is no wait.

Cave 0xfed84c..0xfed86c (8 words, tools/asm/rr3_omp_league.s), in the
free end of the dead benchmark table filler 0xfec9c4..0xfede6c
(tables/lib-code-caves.csv, requires nothing), after rr3_debug_menu.py
settings-v7 (0xfed800..0xfed84c). v2's cave 0x1584674..0x15846a0 (11
words, same file, section .prr_entry) is in the free end of the
unreferenced physics-state compare routine 0x1583704..0x15846a8
(tables/lib-code-caves.csv, requires nothing). v3's cave
0x1b4ff48..0x1b4ff6c (9 words, section .prr_sync) is in the free end of
the zero padding 0x1b4ff08..0x1b4ff80 after rr3_wtt.py wtt-v1
(tables/lib-code-caves.csv, requires nothing).

Usage:
  rr3_omp_league.py check LIB
  rr3_omp_league.py patch IN OUT [--version N] [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 3
VERSIONS = (1, 2, 3)
REQUIRES = []                         # the cave needs nothing switched off first

RACE_NOW = 0x14CA1D0                  # mov w8, #1 before str w8, [x22, #0x120]
ROTATION = 0xF7426C                   # add w9, w9, w21 (flag + league) in 0xf74168
CAVE = 0xFED84C                       # league_from_server
ENTRY = 0xF76E18                      # v2: ldr w20, [x9, #0x120] in 0xf76bf8
CAVE2 = 0x1584674                     # v2: league_for_entry
INVITE = 0xF790E8                     # v3: adrp x8, 0x1f6d000 in the invite handler 0xf790ac
CAVE3 = 0x1B4FF48                     # v3: sync_on_invite


def b(at, to, link=False):
    return (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF)


# (address, develified word, v1 word, v2 word, v3 word)
SITES = [
    (RACE_NOW, 0x52800028, b(RACE_NOW, CAVE, True), b(RACE_NOW, CAVE, True),
     b(RACE_NOW, CAVE, True)),                                                  # mov w8, #1 -> bl league_from_server
    (ROTATION, 0x0B150129, 0x11000529, 0x11000529, 0x11000529),                 # add w9, w9, w21 -> add w9, w9, #1
    (ENTRY, 0xB9412134, 0xB9412134, b(ENTRY, CAVE2, True), b(ENTRY, CAVE2, True)),  # v2: -> bl league_for_entry
    (INVITE, 0x90007FA8, 0x90007FA8, 0x90007FA8, b(INVITE, CAVE3, True)),       # v3: adrp x8 -> bl sync_on_invite
]

CAVE_V1 = (0xF9400308, 0xB40000A8, 0xB941A908, 0x51000509,
           0x7100093F, 0x54000049, 0x52800028, 0xD65F03C0)
CAVE_DEVELIFIED = (0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09,
                   0x3C808100, 0xA900FE9F, 0xF900029F, 0xF9400949)
CAVE_END = CAVE + 4 * len(CAVE_V1)    # 0xfed86c
assert len(CAVE_V1) == len(CAVE_DEVELIFIED) == 8
assert SITES[0][2] == 0x97EC8D9F and SITES[2][3] == 0x94183617
CAVE2_V2 = (0xF940010A, 0xB400010A, 0xB941A94B, 0x5100056A, 0x7100095F, 0x54000088,
            0x2A0B03F4, 0xB9012134, 0xD65F03C0, 0xB9412134, 0xD65F03C0)
CAVE2_DEVELIFIED = (0x90FF7600, 0x9122CC00, 0x97EC6CE7, 0x2A1F03F5, 0xBD4EDE80, 0xBD4EDE61,
                    0x1E212000, 0x54FFB580, 0xD0FF7740, 0x9124A000, 0x97EC6CDF)
CAVE2_END = CAVE2 + 4 * len(CAVE2_V2)  # 0x15846a0
assert len(CAVE2_V2) == len(CAVE2_DEVELIFIED) == 11 and CAVE2_END <= 0x15846A8
SYNC_DATA = 0xF753D4                  # OnlineMultiplayerSchedule::SyncData(sched, force)
SCHED_GOT = 0x1F6DAC0                 # GOT slot: &the OMP schedule object pointer
CAVE3_V3 = (0xA9BF7BFD, 0xD00020E8, 0xF9456108, 0xF9400100, 0x52800021,
            0x97D0951E, 0xA8C17BFD, 0xD00020E8, 0xD65F03C0)
CAVE3_DEVELIFIED = (0,) * 9
CAVE3_END = CAVE3 + 4 * len(CAVE3_V3)  # 0x1b4ff6c
assert CAVE3_END <= 0x1B4FF80 and SITES[3][4] == 0x942F5B98


def image(version):
    """[(address, word)] for develified (0) or a version (1, 2, 3)."""
    cave = CAVE_DEVELIFIED if version == 0 else CAVE_V1
    cave2 = CAVE2_V2 if version >= 2 else CAVE2_DEVELIFIED
    cave3 = CAVE3_V3 if version >= 3 else CAVE3_DEVELIFIED
    return ([(a, words[version]) for a, *words in SITES]
            + [(CAVE + 4 * i, w) for i, w in enumerate(cave)]
            + [(CAVE2 + 4 * i, w) for i, w in enumerate(cave2)]
            + [(CAVE3 + 4 * i, w) for i, w in enumerate(cave3)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def version_of(d):
    """0 develified, 1..3 patched, None unrecognised."""
    for v in (0,) + VERSIONS:
        if all(struct.unpack_from("<I", d, a)[0] == w for a, w in image(v)):
            return v
    return None


def write(d, version):
    for a, w in image(version):
        struct.pack_into("<I", d, a, w)


def state(d):
    return {0: "develified (OMP always plays league 1)",
            1: "patched v1 (OMP league from 10536 field 32; one track rotation for every league)",
            2: "patched v2 (OMP league from 10536 field 32 for Race Now, invites and matchmaking; "
               "one track rotation for every league)",
            3: "patched v3 (v2 + the invite popup forces a 10536 schedule sync)"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    return {0: "", 1: "omp-league@v1", 2: "omp-league@v2", 3: "omp-league@v3"}.get(version_of(d))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--version", type=int, choices=VERSIONS, default=VERSION,
                   help=f"write this version (default {VERSION}; 1 or 2 = the builds before, for testing)")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("unexpected bytes at the sites (0x14ca1d0, 0xf7426c, 0xf76e18, 0xf790e8) or the caves "
                 "(0xfed84c, 0x1584674, 0x1b4ff48): "
                 "not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    write(d, 0 if a.restore else a.version)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
