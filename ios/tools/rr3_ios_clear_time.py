#!/usr/bin/env python3
"""Clear your own time from the debug menu on iOS (RealRacing3 14.0.1).
The iOS twin of tools/rr3_clear_time.py v1 (issue #639). Every byte:
ios/docs/details/ios-patch-details.md, section 51.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-15): clear-time v1 (= Android v1). Not tested on an
iPhone.

Two debug menu entries in the PRR category (kept by rr3_ios_debug_menu.py
trim, whose list keeps "PRR|"):
  PRR|Clear my time (tap)  static entry 43 (i00 "Career|Win tapped event",
                           same length): arms EA's tapped-event byte.
  PRR|Clear ALL my times   static entry 142 (i00 "OMP|Display p2p timing"):
                           arms it too, plus "all" (entry 142's own byte).
The next event tapped in a career event list opens EA's "Are you sure?"
popup with our message; Yes resets the phone's best (m_bestRaceTime = -1;
completion is kept) on that event or on every event, saves the game,
appends an order to <Documents>/prr_clear.dat and disarms. Every Cloudcell
request header then carries "rrclear:<event or all>:<nonce>" for each order
less than 24 h old; tools/rr3_cc_server.py (v5.90 on) removes the time and
ghost on the server once per nonce. EA's own "Win tapped event" and
"complete this series" cheats are gone with this patch.

  0x102586d8e  label of entry 43 -> "PRR|Clear my time (tap)"  (Android 0x45ac01)
  0x102587761  label of entry 142 -> "PRR|Clear ALL my times"  (Android 0x3fe97d)
  0x1002bbbd0  entry 43 handler: adrp x8 -> b arm_one           (Android 0xa69ef4)
  0x1002c27cc  entry 142 handler: adrp x8 -> b arm_all          (Android 0xa717c8)
  0x10027c43c  tap handler, the popup message: add x1, x1, #0x991
               -> bl pick_msg                                   (Android 0xdca5c0)
  0x1002815d8  the popup's Yes (EA's operator()): sub sp, sp, #0x150
               -> b clear_cb                                    (Android 0xdcded0)
  0x10037adc8  series list tap handler: ldrb w19, [x8] -> mov w19, #0
                                                                (Android 0xed88b4)
  0x10170c8a0  PackBlobHeader: ldr x0, [x8, #0x30] -> b rrclear_hdr
               (after rr3_ios_prr_secret.py's hook 0x10170c89c, which
               returns here)                                    (Android 0x1d04b28)
  0x102b4f800  920 bytes of new code (ios/tools/asm/rr3_ios_clear_time.s),
               this tool's cave 0x102b4f800..0x102b4fc00 (written whole:
               the rest stays zero).

File format (prr_clear.dat, as Android's): text lines
"<event id or all> <16 hex> <unix time>"; tools/rr3_clear_time.py show
reads it.

Usage:
  rr3_ios_clear_time.py check EXE
  rr3_ios_clear_time.py patch IN OUT [--restore]
  rr3_ios_clear_time.py words BIN   (the CODE bytes from the assembled code, for maintainers)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "clear-time"
VERSION = "1.0"
REQUIRES = []                          # the cave needs nothing from another tool

CAVE = 0x102B4F800
CAVE_END = 0x102B4FC00                 # ..0x102b4f800 is debug-menu trim@v12/@v13's list, 0x102b4fc00.. omp-contact's
ARM_ONE, ARM_ALL, PICK_MSG, CLEAR_CB, RRCLEAR_HDR = (
    0x102B4F800, 0x102B4F820, 0x102B4F840, 0x102B4F858, 0x102B4F994)
TAPPED = 0x103250894                   # entry 43's byte (EA's "Win tapped event")
ALL = 0x1032508C1                      # entry 142's byte ("all")
# ios/tools/asm/rr3_ios_clear_time.s linked at 0x102b4f800 (build line in that file).
CODE = bytes.fromhex(
    "083800b0085122912900805209010039083800b0080523911f010039fe715e17"
    "083800b0085122912900805209010039083800b00805239109010039c0035fd6"
    "103800b011066339e11400105100003441160030c0035fd6ff8305d1f35313a9"
    "f55b14a9fd7b15a9fd430591080440f9140840f9083541f913c12791083800b0"
    "1505633916008012f5000035e00313aae10314aa559f7d97a00200b4160800b9"
    "13000014690640f96a4200913f010aebe0010054363100b92b0540f9cb0000b4"
    "e9030baa2b0140f92bffffb4e9030baafdffff172b0940f96c0140f99f0109eb"
    "e9030baa40feff54fbffff17083800d008813a91000140f91fd76b97e0830091"
    "010180d23b86dc97e0c3009169000094e0c3009161130050b387dc97600200b4"
    "f60300aa000080d2a48fdc97e81340f9f5000035890240b9e90300f9e80700f9"
    "e00b00f90110003004000014e80300f9e00700f901100030e00316aaa887dc97"
    "e00316aa8587dc97083800b0085122911f010039083800b0080523911f010039"
    "fd7b55a9f55b54a9f35353a9ff830591c0035fd6ff8308d1fd7b04a9fd030191"
    "e81300f9e083049142000094e0830491a10e00108c87dc97200700b4e01700f9"
    "000080d27d8fdc97e01b00f9ff1f00f9e0430191010a8052e21740f97687dc97"
    "200500b4e8830291e80300f9e8c30291e80700f9e8630391e80b00f9e0430191"
    "210b0050ba8ddc971f0c007121feff54e81b40f9e96f40f9080109cb09308ad2"
    "2900a0f21f0109eb42fdff54e8830291e80300f9e8c30291e80700f9e0930391"
    "810780d282090010198ddc971f2400710bfcff541fec0071ccfbff54e0e300b9"
    "02100011e00313aae18303918359af97e81f40f908050091e81f00f91f4100f1"
    "83faff54e01740f93c87dc97e81f40f9680000b5e0830491b78cdc97e81340f9"
    "fd7b44a9ff830891001940f97ef3ae17ffc300d1fd7b02a9fd830091e00f00f9"
    "71436a97e00300f9e00f40f9012080d2a2050050f68cdc97fd7b42a9ffc30091"
    "c0035fd6436c65617220796f757220626573742074696d65206f6e2074686973"
    "206576656e742c206865726520616e64206f6e6c696e653f00436c6561722041"
    "4c4c20796f757220626573742074696d65732c206865726520616e64206f6e6c"
    "696e653f00257520253031366c6c7820256c640a00616c6c20253031366c6c78"
    "20256c640a0025313573202533397320256c64007272636c6561723a25733a25"
    "73006100720025732f7072725f636c6561722e6461740000"
)
assert len(CODE) == 920 and CAVE + len(CODE) <= CAVE_END


def b(src, dst, link=False):
    """b / bl from src to dst, little-endian bytes."""
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (((dst - src) >> 2) & 0x3FFFFFF))


def label(s, n):
    """s as n bytes, NUL included (the initializer copies the old length)."""
    assert len(s) == n - 1
    return s.encode() + bytes(1)


SITES = [
    (0x102586D8E, label("Career|Win tapped event", 24), label("PRR|Clear my time (tap)", 24)),
    (0x102587761, label("OMP|Display p2p timing", 23), label("PRR|Clear ALL my times", 23)),
    (0x1002BBBD0, bytes.fromhex("a87c01b0"), b(0x1002BBBD0, ARM_ONE)),          # adrp x8, 0x103250000
    (0x1002C27CC, bytes.fromhex("687c01d0"), b(0x1002C27CC, ARM_ALL)),          # adrp x8, 0x103250000
    (0x10027C43C, bytes.fromhex("21442691"), b(0x10027C43C, PICK_MSG, True)),   # add x1, x1, #0x991
    (0x1002815D8, bytes.fromhex("ff4305d1"), b(0x1002815D8, CLEAR_CB)),         # sub sp, sp, #0x150
    (0x10037ADC8, bytes.fromhex("13014039"), bytes.fromhex("13008052")),        # ldrb w19, [x8] -> mov w19, #0
    (0x10170C8A0, bytes.fromhex("001940f9"), b(0x10170C8A0, RRCLEAR_HDR)),      # ldr x0, [x8, #0x30]
    (CAVE, bytes(CAVE_END - CAVE), CODE + bytes(CAVE_END - CAVE - len(CODE))),
]
PARTS = {"clear-time": c.Part(SITES)}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "words":
        print(open(sys.argv[2], "rb").read().hex())
        sys.exit(0)
    sys.exit(c.main(sys.modules[__name__]))
