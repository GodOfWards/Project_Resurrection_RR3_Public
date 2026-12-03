#!/usr/bin/env python3
"""Upload the Time Trial ghost of competition events (WTT, TTC) right
after the run on iOS (RealRacing3 14.0.1). The iOS twin of
tools/rr3_comp_ghost.py v1 (issue #392; Android research:
analysis/leaderboard-ghosts.md 3.3). Every byte:
ios/docs/details/ios-patch-details.md section 27.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-06, issue #399). Not tested on an iPhone.

At the Time Trial finish (0x1004d8c70 = Android 0x10455b0) the game tests
the event stream with the competition test 0x1000eb7cc (0x1004d8f54,
result in w22) and branches:
  0x1004d9030  cbz w22, 0x1004d903c   ; normal Time Trial -> queue
  0x1004d9034  bl  0x1003eb638        ; competition: hold one ghost (= 0xf4e898)
  0x1004d9038  b   0x1004d9040
  0x1004d903c  bl  0x1003eb4e8        ; queue it, save ughd.bin (= 0xf4e708)
then 0x1004d90a4 `bl 0x1003ebbfc` (= 0xf4ee58) sends the queued ghosts
(10695 -> PUT -> 10694). The held ghost is only sent by 0x1003eb790
(= 0xf4ea14) for a registered competition, never for WTT.
The patch: 0x1004d9030 `cbz w22,...` (76000034) -> `b 0x1004d903c`
(03000014). Every Time Trial finish queues and uploads its ghost.

Usage:
  rr3_ios_comp_ghost.py check EXE
  rr3_ios_comp_ghost.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "comp-ghost"
VERSION = "1.0"
PARTS = {"comp-ghost": c.Part([
    (0x1004D9030, bytes.fromhex("76000034"), bytes.fromhex("03000014")),   # cbz w22 -> b 0x1004d903c
])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
