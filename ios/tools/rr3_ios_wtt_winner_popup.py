#!/usr/bin/env python3
"""WTT/TTC "WINNER" popup (EA's "contact us to determine your prize
eligibility") on iOS (RealRacing3 14.0.1). The iOS twin of
tools/rr3_wtt_winner_popup.py v1 (issue #596). Every byte:
ios/docs/details/ios-patch-details.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-13). Same parts, same words and same `patches` entry
as Android v1 (`wtt-winner=link+hide`). No code cave. Not tested on an
iPhone.

The notification builder adds one "Winner - [competitionName]"
notification (type 0x13) for every event id in the LTS prize list (LTS
+0xa8, filled by subsync 10781); opening it builds the popup whose CONTACT
US NOW button opens a URL. CC v5.76+ lists every WTT a member has a time
in, so every participant gets the popup.

Parts (default: both):
- link: the popup's default URL, the C string at 0x10257b91e (79-byte
  slot: EA's Winner-Instructions PDF, 78 characters + NUL; only reference
  0x1001e61c0, the popup constructor, = Android 0x3daea9 / 0xabf2dc),
  becomes LINK_URL, NUL-padded to the end of the slot. 0x10257b96d (the
  next string, `TTC_WinnerURL`) is not touched. A `TTC_WinnerURL` server
  variable would still win (read right after, 0x1001e61d8).
- hide: no winner notification. In the notification builder's tail
  (= Android 0xd4cf10..0xd4cf44), 0x100202c64 `b.eq 0x100202c94` (skip the
  loop when the prize list [x8+0xa8]..[x8+0xb0] is empty) becomes
  `b 0x100202c94`, so the loop that calls 0x10020280c with type 0x13 and
  GAMETEXT_MENU_NOTIFICATION_BAR_TTC_WINNER (0x10257cec7, only reference
  0x100202c68) never runs. 0x100202c94 is the function's epilogue. The
  prize list itself, and with it the gold, is unchanged.

  0x10257b91e  "https://media.contentapi.ea.com/content/dam/eacom/APAC/
               Winner-Instructions.pdf\\0" -> LINK_URL + NULs (79 bytes)
  0x100202c64  b.eq 0x100202c94 -> b 0x100202c94   (80010054 -> 0c000014)

Usage:
  rr3_ios_wtt_winner_popup.py check EXE
  rr3_ios_wtt_winner_popup.py patch IN OUT [--parts link,hide] [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "wtt-winner"
VERSION = "1.0"

LINK_URL = b"https://www.youtube.com/watch?v=dQw4w9WgXcQ"     # as Android v1
LINK_AT, LINK_SLOT = 0x10257B91E, 79                          # ..0x10257b96c
LINK_ORIGINAL = b"https://media.contentapi.ea.com/content/dam/eacom/APAC/Winner-Instructions.pdf\0"
LINK_PATCHED = LINK_URL.ljust(LINK_SLOT, b"\0")
assert len(LINK_ORIGINAL) == LINK_SLOT and len(LINK_URL) < LINK_SLOT

HIDE_AT = 0x100202C64
HIDE_ORIGINAL = bytes.fromhex("80010054")       # b.eq 0x100202c94
HIDE_PATCHED = bytes.fromhex("0c000014")        # b    0x100202c94

PARTS = {
    "link": c.Part([(LINK_AT, LINK_ORIGINAL, LINK_PATCHED)]),
    "hide": c.Part([(HIDE_AT, HIDE_ORIGINAL, HIDE_PATCHED)]),
}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
