#!/usr/bin/env python3
"""Time Trials cost no drive points on iOS (RealRacing3 14.0.1). The iOS
twin of tools/rr3_drive_cost.py. Every byte:
ios/docs/details/ios-patch-details.md section 9.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-04): split out of ios/tools/rr3_ios_patch.py v1.8
(its part drive, same bytes). The event's drive-point cost 0x1000d4538
(Android 0xc68c88: same checks, 18 callers) -> `mov w0, wzr; ret`.

Usage:
  rr3_ios_drive_cost.py check EXE
  rr3_ios_drive_cost.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "free-drives"
VERSION = "1.0"
PARTS = {"free-drives": c.Part([(0x1000D4538, bytes.fromhex("ffc300d1f44f01a9"),
                                 bytes.fromhex("e0031f2ac0035fd6"))])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
