#!/usr/bin/env python3
"""The asset download folder ends in `/`, as on Android, so the update
list is found, on iOS (RealRacing3 14.0.1). Issue #401 option (a) (Tom,
2026-11-23). No Android twin: Android's folder already ends in `/`.
Every byte and the checks: ios/docs/details/ios-patch-details.md
section 60.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-23): `patches` entry `asset-path@v1`. Not tested on
an iPhone.

Cloudcell init 0x10013d548 sets the AssetManager's download folder from
NSSearchPathForDirectoriesInDomains(NSCachesDirectory)[0] (0x1005e091c):
`.../Library/Caches`, no trailing `/` (SetAssetsDownloadPath, AM vfunc
+0x48 0x1016c254c, called at 0x10013f384). The 10449 md5 check 0x1016c4454
writes the update list as folder + name + ".tmp" with no `/` between
(`.../Library/Cachesasset_list_updates.txt.tmp`), while LoadAssetList
looks for it as folder + "/" + name (AM vfunc +0xf0 0x1016c3b80): "Asset
List not found", so iPhones never download our update. Android's folder
is `<files>/.depot/`, with the `/`, so the same code works there.

v1 (`asset-path@v1`): one `bl` into new code that appends "/" to the
caller's folder string just before the setter.

  0x10013f380  add x1, sp, #0xf0  ->  bl 0x102b4eb60

Cave 0x102b4eb60..0x102b4eb8c (10 words + "/", ios/tools/asm/
rr3_ios_asset_path.s) in this tool's slot 0x102b4eb60..0x102b4ec00 after
__eh_frame (zeros in i00 and i13). No flag bytes.

Usage:
  rr3_ios_asset_path.py check EXE
  rr3_ios_asset_path.py patch IN OUT [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "asset-path"
VERSION = "1.0"
REQUIRES = []                          # the cave needs nothing from another tool

SITE = 0x10013F380                     # add x1, sp, #0xf0 (before blr x8 = SetAssetsDownloadPath)
CAVE = 0x102B4EB60
CAVE_END = 0x102B4EC00                 # end of this tool's slot (Simon's toast follows)
APPEND = 0x102270968                   # stub: std::string::append(const char*)

SITE_I00 = bytes.fromhex("e1c30391")   # add x1, sp, #0xf0


def bl(at, to):
    return struct.pack("<I", 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF))


# ios/tools/asm/rr3_ios_asset_path.s linked at 0x102b4eb60 (build line there).
CODE = bytes.fromhex(
    "fd7bbea9fd030091e02301a9e0430491c10000107d87dc97e02341a9e1430491"
    "fd7bc2a8c0035fd62f000000")
assert len(CODE) == 44 and CAVE + len(CODE) <= CAVE_END
assert CODE[0x14:0x18] == bl(CAVE + 0x14, APPEND) and CODE[0x28:0x2A] == b"/\0"
assert CODE[0x1C:0x20] == bytes.fromhex("e1430491")       # add x1, sp, #0x110 (the caller's sp+0xf0)

SITES = [
    (SITE, SITE_I00, bl(SITE, CAVE)),
    (CAVE, bytes(len(CODE)), CODE),
]


class AssetPath(c.Part):
    """One revision so far; `check` names it `@v1`."""

    def state(self, d):
        st, _ = super().state(d)
        return st, "@v1" if st == "patched" else None


PARTS = {"asset-path": AssetPath(SITES)}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
