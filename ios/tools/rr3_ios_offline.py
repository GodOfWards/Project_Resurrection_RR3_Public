#!/usr/bin/env python3
"""Offline mode on iOS (RealRacing3 14.0.1). The iOS twin of
tools/rr3_offline.py v1 (issue #309). Every byte:
ios/docs/details/ios-patch-details.md, section "offline".

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-19): accepts debug-menu settings v5 or later (v7/v8:
AI Skill Dead survives profile saves, #911); no byte changed.
Version 1.0 (2026-11-10, issue #309): offline v1 (= Android v1, hooks
H1..H4; Android's H5 has no iOS twin, see below). Not tested on an iPhone.

With the debug menu entry PRR|Offline (restart): ON (rr3_ios_debug_menu.py
settings v5: the __DATA byte 0x103251cb0 of static entry 196, = Android
GOT 0x1f6e5e0, kept in Documents/debug_menu_settings.dat and set at start),
the game stops trying to reach any server from the next start, and nothing
waits on a timeout:

  H1 0x1016c67f0  CC_AssetManager_Class::StartListDownload
                  `ldrb w8, [x20, #0x21]` -> bl h1: the request's load-only
                  byte reads 1, so EA's "Asset download skipped - load
                  only!" path runs (no download, no per-asset error).
                  Assets already on the phone work. (Android 0x1cd59b0)
  H2 0x101731e70  cc::HttpRequestManager::BeginPostLocked, after its
                  shutting-down check, `mov x20, x1` -> bl h2: every
                  Cloudcell request's URL (syncs, /time, packs, /assetman/)
                  becomes http://127.0.0.1:1/. iOS sends it with
                  NSURLSession (AppleHttpRequestWorker); the closed loopback
                  port refuses at once, nothing leaves the phone, and the
                  request fails once, as on a phone with no network.
                  (Android 0x1ce1c5c)
  H3 0x1017113a0  cc::ConnectionTypeManager::GetConnectionType (interface
                  thunk 0x10171137c, vtable 0x102c62268 +0x18), `mov x0,
                  x20` -> b h3: returns 1 (no network) whatever
                  SCNetworkReachability reported, so EA's own offline
                  screens, prompts and browser/news block follow.
                  (Android 0x1cf53a8)
  H4 0x1009a61b8  OMP master connect 0x1009a619c ("ConnectInternet"),
                  `mov x20, x1` -> bl h4: the host is 127.0.0.1, so the UDP
                  hello never leaves the phone (rr3_ios_omp.py's host table,
                  host string and port words stay). (Android 0xbb0f00)
  0x102b53200     192 bytes of new code (ios/tools/asm/rr3_ios_offline.s),
                  this tool's slot 0x102b53200..0x102b53300 of the __TEXT
                  gap.

With the byte 0 every hook does what the game did.

Left out: Android's H5 (cached MAC getter, so attest-dex's Java PrrAttest
never starts): iOS has no attest dex, no GetDeviceMacAddress and nothing
that sends /prr/attest (ios/analysis/ios-attestation.md), so there is
nothing to stop. Not covered either (as Android): the SDKs' own traffic
(Firebase, ads, Helpshift, ...) and the OMP master's DNS lookup at start.

Needs rr3_ios_debug_menu.py settings v5 or later (the menu entry and the flag):
`patch` refuses a file without it (`--restore` does not need it).

Usage:
  rr3_ios_offline.py check EXE
  rr3_ios_offline.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402
import rr3_ios_debug_menu as dm  # noqa: E402  (settings v5: the offline flag)

NAME = "offline"
VERSION = "1.1"
REQUIRES = ["debug-menu settings v5"]

# The flag byte the new code is linked for (entry 196's handler 0x1002bc3e4
# flips it), from rr3_ios_debug_menu.py settings v5.
OFFLINE_FLAG = dm.OFFLINE_FLAG
assert OFFLINE_FLAG == 0x103251CB0, "debug-menu moved the offline flag: relink asm/rr3_ios_offline.s"

CAVE = 0x102B53200
CAVE_END = 0x102B53300             # was 0x102b53800; 0x102b53300.. is rr3_ios_lts_filter.py's (2026-11-12)
# ios/tools/asm/rr3_ios_offline.s linked for 0x102b53200 (build line in that file)
CODE = bytes.fromhex(
    "88864039e93700d029c172394900003428008052c0035fd6f40301aae93700d0"
    "29c17239e90100342a9c4039aa0038362c0840f96a0280d22a0c00f904000014"
    "2c4000916a0280522a9c0039ad020010aa2d40a98a2d00a9aa1140b98a1100b9"
    "c0035fd6e00314aae93700d029c172394900003420008052fd7b41a9f44fc2a8"
    "c0035fd6f40301aae93700d029c172394900003414010010c0035fd61f2003d5"
    "687474703a2f2f3132372e302e302e313a312f003132372e302e302e31000000")
assert len(CODE) == 192 and CAVE + len(CODE) <= CAVE_END
SITES = [
    (0x1016C67F0, bytes.fromhex("88864039"), bytes.fromhex("84325294")),   # H1 ldrb w8,[x20,#0x21] -> bl 0x102b53200 (h1)
    (0x101731E70, bytes.fromhex("f40301aa"), bytes.fromhex("ea845094")),   # H2 mov x20,x1 -> bl 0x102b53218 (h2)
    (0x1017113A0, bytes.fromhex("e00314aa"), bytes.fromhex("b1075114")),   # H3 mov x0,x20 -> b 0x102b53264 (h3)
    (0x1009A61B8, bytes.fromhex("f40301aa"), bytes.fromhex("33b48694")),   # H4 mov x20,x1 -> bl 0x102b53284 (h4)
    (CAVE, bytes(len(CODE)), CODE),
]


def settings_v5(d):
    """True when the file has rr3_ios_debug_menu.py settings v5 or later (v6 =
    v5 plus rr3_ios_graphics.py's save/load hooks, v7 = v5 with AI Skill Dead
    kept over profile saves, v8 = v7 plus those hooks; the same PRR|Offline
    entry and flag in all of them)."""
    return (dm.settings_version(d) or 0) >= 5


class Offline(c.Part):
    def apply(self, d, args, restore):
        if not restore and not settings_v5(d):
            raise SystemExit("offline needs rr3_ios_debug_menu.py settings v5 or later (the PRR|Offline entry "
                             "and its flag): patch the debug menu first")
        super().apply(d, args, restore)


PARTS = {"offline": Offline(SITES)}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    """`patches` entry: 'offline' (v1; only revisions carry @vN), '' none, None unrecognised."""
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
