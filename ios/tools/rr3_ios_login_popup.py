#!/usr/bin/env python3
"""No "PLEASE LOG IN" pop-up when a Time Trial leaderboard opens, on iOS
(RealRacing3 14.0.1). The iOS twin of tools/rr3_login_popup.py. Every
byte: ios/docs/details/ios-patch-details.md section 10.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-04): split out of ios/tools/rr3_ios_patch.py v1.8
(its part popup, same bytes). 0x10027cb38, after the logged-in check
0x1003c752c: `tbnz w0,#0,0x10027ccf4` -> `b 0x10027ccf4`.

Usage:
  rr3_ios_login_popup.py check EXE
  rr3_ios_login_popup.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "no-login-popup"
VERSION = "1.0"
PARTS = {"no-login-popup": c.Part([(0x10027CB38, bytes.fromhex("e00d0037"), bytes.fromhex("6f000014"))])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
