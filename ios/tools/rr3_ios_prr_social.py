#!/usr/bin/env python3
"""Our account in the game's Facebook slot on iOS (RealRacing3 14.0.1).
The iOS twin of tools/rr3_prr_social.py v1 (issues #220 part 3, #163
option B, analysis/social-login.md): on the first Cloudcell reply of each
game start (and whenever the member id changes) the Facebook user becomes
id "prr:<member id>", name = the leaderboard username
(<Documents>/leaderboard_username.dat from rr3_ios_username.py; empty
without one), token "" (v1.1; v1.0: "prr", "prr:<member>", <name>, ""). Every byte: ios/docs/details/ios-patch-details.md
section 26.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-06, issues #403, #278): = Android v3. Adds v2's
friends sync gate (0x10061f350 `b.ne 0x10061f378` -> `b`, so 10472 goes
out with no social ids) and v3's string order: the setter takes (id,
name, token, fourth) (its log's first %s is the network name), so v1 set
id "prr", name "prr:<member>" and the username as token; now id
"prr:<member>", name = the username, "", "" (three code words).
`--social-version 1|2` writes the older ones (`check` knows all three:
`prr-social`, `prr-social@v2`, `prr-social@v3`).
Version 1.0 (2026-11-06, issue #399): = Android v1. Not tested on an
iPhone.

  0x10172cf2c  cc::auth::LegacyManager::UnpackAuthenticationData (= Android
               0x1cfb838), the member id store `str w21,[x22]` (d50200b9)
               -> `bl 0x102b51000`
  0x102b51000  388 bytes (ios/tools/asm/rr3_ios_prr_social.s): the replaced
               store; member 1 (guest) -> return; else the game's setter
               0x1016e9cc4 on the Facebook manager with the four strings.
  0x10061f350  RacerManager friends sync 0x10061f230 (= Android 0x1350ca4):
               `b.ne 0x10061f378` -> `b 0x10061f378` (v2: 10472 with no
               social ids, on the first visit, after 600 s or forced).
  0x1016fdf28  FacebookManager::IsLoggedIn, `ldr x0,[x19,#8]` -> `b 0x1016fdf44`
               (the worker's GetSessionValid is not asked: "prr" stays in)
  0x10170fd44, 0x10170fa04, 0x10171008c  AppleFacebookWorker LoadFriendVector,
               PermissionCheck, LoadAvatarUrl: first 5 words -> fail at once
               (the game's own failure path; no Facebook SDK call).

Usage:
  rr3_ios_prr_social.py check EXE
  rr3_ios_prr_social.py patch IN OUT [--social-version 1|2|3] [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "prr-social"
VERSION = "1.1"
HOOK = 0x10172CF2C
CAVE = 0x102B51000
CODE_V1 = bytes.fromhex(
    "d50200b9bf06007141000054c0035fd6ffc306d1fd7b01a9fd430091ff7f03a9"
    "ff7f04a9ff7f05a9ff7f06a9ff7f07a9ff7f08a94909001028014079e8630079"
    "28094039e8cb003968008052e81f0139e803152ae80300f9e0230191e10280d2"
    "e20309aa9287dc97e07f0139063e6a97e00300f9e0c30291012080d222070070"
    "8b87dc97e0c30291a1070070d681dc97400400b4e01300f9e30300aae0430291"
    "210080d2820380d2de81dc97e01700f9e01340f9b181dc97e01740f91f7000f1"
    "c1020054e89340b9494a8a52a9caa9721f01096b21020054e89740b91f050071"
    "cb010054e89b40b9090d00513f35007148010054e8df01390a0080d2eb730291"
    "69696a38eb83019169692a384a0500915f0108eb43ffff54a83900d008c13f91"
    "080140f9002540f9080040f9080940f900013fd6e00000b400a002d1e1c30091"
    "e2230191e3830191e4e30191de62ae97fd7b41a9ffc30691c0035fd67072723a"
    "25750025732f6c6561646572626f6172645f757365726e616d652e6461740072"
    "62000000")
# v1.1 / Android v3 (#403): x1..x3 before the setter = id, name, token
CODE = bytes.fromhex(
    "d50200b9bf06007141000054c0035fd6ffc306d1fd7b01a9fd430091ff7f03a9"
    "ff7f04a9ff7f05a9ff7f06a9ff7f07a9ff7f08a94909001028014079e8630079"
    "28094039e8cb003968008052e81f0139e803152ae80300f9e0230191e10280d2"
    "e20309aa9287dc97e07f0139063e6a97e00300f9e0c30291012080d222070070"
    "8b87dc97e0c30291a1070070d681dc97400400b4e01300f9e30300aae0430291"
    "210080d2820380d2de81dc97e01700f9e01340f9b181dc97e01740f91f7000f1"
    "c1020054e89340b9494a8a52a9caa9721f01096b21020054e89740b91f050071"
    "cb010054e89b40b9090d00513f35007148010054e8df01390a0080d2eb730291"
    "69696a38eb83019169692a384a0500915f0108eb43ffff54a83900d008c13f91"
    "080140f9002540f9080040f9080940f900013fd6e00000b400a002d1e1230191"
    "e2830191e3e30191e4e30191de62ae97fd7b41a9ffc30691c0035fd67072723a"
    "25750025732f6c6561646572626f6172645f757365726e616d652e6461740072"
    "62000000")
assert len(CODE) == len(CODE_V1) == 388 and CAVE + len(CODE) <= 0x102B51400
assert sum(a != b for a, b in zip(CODE, CODE_V1)) <= 12          # three words
# ldr x8,[x0,#8] ; mov w9,#1 ; strb w9,[x8,#0x12] ; str xzr,[x0,#8] ; ret
FAIL = bytes.fromhex("080440f929008052094900391f0400f9c0035fd6")
BASE = [
    (HOOK, bytes.fromhex("d50200b9"), bytes.fromhex("35905094")),         # str w21,[x22] -> bl 0x102b51000
    (0x1016FDF28, bytes.fromhex("600640f9"), bytes.fromhex("07000014")),  # ldr x0,[x19,#8] -> b 0x1016fdf44
    (0x10170FD44, bytes.fromhex("ff0301d1f65701a9f44f02a9fd7b03a9fdc30091"), FAIL),   # LoadFriendVector
    (0x10170FA04, bytes.fromhex("f44fbea9fd7b01a9fd430091f30300aa080040f9"), FAIL),   # PermissionCheck
    (0x10171008C, bytes.fromhex("ff8301d1f65703a9f44f04a9fd7b05a9fd430191"), FAIL),   # LoadAvatarUrl
]
GATE = (0x10061F350, bytes.fromhex("41010054"), bytes.fromhex("0a000014"))  # b.ne 0x10061f378 -> b
LATEST = 3


def sites(v):
    """The (address, original, patched) sites of version v (1..3)."""
    code = CODE if v >= 3 else CODE_V1
    return BASE + [(CAVE, bytes(len(code)), code)] + ([GATE] if v >= 2 else [])


class Social:
    def __init__(self):
        self.sites = sites(LATEST)                  # every address any version writes
        self.sites_all = BASE + [(CAVE, bytes(len(CODE)), CODE), GATE]

    def state(self, d):
        if all(c.get(d, a, len(o)) == o for a, o, _ in self.sites_all):
            return "original", None
        for v in (3, 2, 1):
            ss = sites(v)
            if all(c.get(d, a, len(n)) == n for a, _, n in ss) and (v >= 2 or c.get(d, GATE[0], 4) == GATE[1]):
                return "patched", None if v == 1 else f"@v{v}"
        return "unknown", None

    def apply(self, d, a, restore):
        v = getattr(a, "social_version", None) or LATEST
        if v not in (1, 2, 3):
            raise SystemExit("--social-version must be 1, 2 or 3")
        for at, o, _ in self.sites_all:
            c.put(d, at, o)
        if not restore:
            for at, _, n in sites(v):
                c.put(d, at, n)

    def plant(self, d):
        for at, o, _ in self.sites_all:
            c.put(d, at, o)

    def end(self):
        return max(at + len(o) for at, o, _ in self.sites_all)


PARTS = {"prr-social": Social()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--social-version", type=int, choices=(1, 2, 3), default=LATEST,
                   help=f"1 = v1.0's bytes (Android v1), 2 = + the 10472 gate (Android v2), "
                        f"3 = + the setter's strings in the right slots (Android v3; default {LATEST})")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
