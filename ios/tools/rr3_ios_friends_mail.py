#!/usr/bin/env python3
"""Keep "someone beat your time" mail for every event on iOS (RealRacing3
14.0.1). The iOS twin of tools/rr3_friends_mail.py (issue #163). Every
byte: ios/docs/details/ios-patch-details.md section 22.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-06, issue #399). Not tested on an iPhone.

The mail reader 0x100624c04 (its sender just before it sends subsync 10459,
`mov w2,#0x28db`, and builds a callback holding 0x100624c04) keeps a mail
only when the event has an entry in RacerManager's friends map (RM+0x100;
Android +0xf8) or a res_<event>.pld file (loader 0x100624728, the only one
using "res_%d.pld", 7 callers as on Android). As on Android, the reader's
own lookup is skipped and the map getter 0x100620284(RM, event, create = 1)
(= Android 0x1351d90; same body, every path returns entry+0x28) is called
instead of the file loader:

  0x100624cfc  ldr x9,[x22]        -> mov w2,#1          (c90240f9 -> 22008052)
  0x100624d00  cbz x9,0x100624d34  -> b 0x100624d34      (a90100b4 -> 0d000014)
  0x100624d3c  bl 0x100624728      -> bl 0x100620284     (7bfeff97 -> 52edff97)

x0 = x19 (RM) and x1 = x21 (event) are set at 0x100624d34/0x100624d38;
nothing between writes w2. The reader reloads x22 (the map) from [sp,#8]
for each mail, so the getter's result replacing it changes nothing there.

Usage:
  rr3_ios_friends_mail.py check EXE
  rr3_ios_friends_mail.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "friends-mail"
VERSION = "1.0"
PARTS = {"friends-mail": c.Part([
    (0x100624CFC, bytes.fromhex("c90240f9"), bytes.fromhex("22008052")),   # mov w2,#1
    (0x100624D00, bytes.fromhex("a90100b4"), bytes.fromhex("0d000014")),   # b 0x100624d34
    (0x100624D3C, bytes.fromhex("7bfeff97"), bytes.fromhex("52edff97")),   # bl 0x100620284
])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
