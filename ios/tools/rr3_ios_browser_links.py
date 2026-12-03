#!/usr/bin/env python3
"""rr3:// links in the game's own browser go to the game, on iOS
(RealRacing3 14.0.1). The iOS twin of tools/rr3_browser_links.py v1
(issue #492, #427). Every byte: ios/docs/details/ios-patch-details.md,
section "browser-rr3".

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-10, i07): `browser-rr3@v1` = Android v1. Not tested on
an iPhone.

The iOS browser's link check is the same C++ as Android's:
cc::WebBrowserManager::LoadShouldStartCallback(int, const std::string&)
(0x101709d8c; = Android 0x1cbbaa0), bound as a std::function by
WebBrowserManager::InitialiseBrowser (0x101708f84) and reached from the
Objective-C WebView delegate through cc::ui::WebBrowser's callback
(0x1017309ec). After an optional hook (this+0x40), close:// closes the
browser (vtable +0x50), externalbrowser://X opens X outside, anything else
loads in the WebView. v1: right after the hook check, a link starting with
rr3:// is handed to the game exactly as the debug menu's "Main Menu >
Enter Deep Link" does (its callback 0x1002cd410):

    0x100144888(url, &cmd, &params)       parse rr3://<cmd>/<params>
    0x1007c0e6c(0x100074d44(), &cmd, &params, 0)
                                          main-menu dispatcher; its lookup
                                          (0x10024da28) upper-cases cmd;
                                          MULTIPLAYERINVITE = 13

then the browser closes as for close:// and the callback returns false
(not loaded). Other links are unchanged. One addition to Android v1: no
dispatch when the manager getter returns 0 (no game object).

  0x101709dc4  adrp x8, 0x1032eb000 (08df00d0) -> b 0x102b52e00 (0f245114)
  0x102b52e00  188 bytes (ios/tools/asm/rr3_ios_browser_links.s) in the
               zero tail of the r-x __TEXT segment (cave slot
               0x102b52e00..0x102b52ec0; 0x102b53200 until 2026-11-26, when
               the unused tail went to mods/rr3_ios_gearbox.py); needs no
               other tool.

Usage:
  rr3_ios_browser_links.py check EXE
  rr3_ios_browser_links.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "browser-rr3"
VERSION = "1.0"
REQUIRES = []                          # the cave needs nothing from another tool
SITE = 0x101709DC4
SITE_ORIG = bytes.fromhex("08df00d0")  # adrp x8, 0x1032eb000
SITE_V1 = bytes.fromhex("0f245114")    # b 0x102b52e00
CAVE = 0x102B52E00
CAVE_END = 0x102B52EC0                 # was 0x102b53200; 0x102b52ec0.. is mods/rr3_ios_gearbox.py's
# ios/tools/asm/rr3_ios_browser_links.s linked at 0x102b52e00 (build line in that file).
CODE_V1 = bytes.fromhex(
    "6b5e4039681d0013690640f96a0240f91f01007129b18b9a4ab1939a3f1900f1"
    "a30400544b0140b94c4e8e526c46a7727f010c6b010400544b094079ece58552"
    "7f010c6b81030054ff7f00a9ff0b00f9ffff01a9ff1700f9e00313aae1030091"
    "e263009189c65797b7875497a00000b4e1030091e2630091e3031f2afcb77197"
    "e85f403968003836e00340f91f78dc97e8bf403968003836e00f40f91b78dc97"
    "880240f9082940f9e00314aa00013fd683dcae17c83c00b0c4dbae17")
assert len(CODE_V1) == 188 and CAVE + len(CODE_V1) <= CAVE_END


class Browser(c.Part):
    """One revision so far; `check` names it `@v1` as Android's contents() does."""

    def state(self, d):
        st, _ = super().state(d)
        return st, "@v1" if st == "patched" else None


PARTS = {"browser-rr3": Browser([
    (SITE, SITE_ORIG, SITE_V1),
    (CAVE, bytes(len(CODE_V1)), CODE_V1),
])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
