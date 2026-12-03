#!/usr/bin/env python3
"""Player secret for the Project Resurrection website login on iOS
(RealRacing3 14.0.1). The iOS twin of tools/rr3_prr_secret.py (issues
#163, #220): a secret of 32 random bytes, made once and kept in
<app>/Documents/prr_secret.dat (the same 32-byte file as Android:
`tools/rr3_prr_secret.py show` / `write` work on it), sent as
"rrsecret:<64 lowercase hex>" in every Cloudcell request header. Every
byte: ios/docs/details/ios-patch-details.md section 24.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-06, issue #399). Not tested on an iPhone.

  0x10170c89c  in the header writer cc::sync::ManagerV34::PackBlobHeader
               0x10170c4d8 (= Android 0x1d04b24: the start of the DeviceInfo
               vfunc +0x80 string), `ldr x8,[x21]` (a80240f9) -> `b 0x102b50800`
  0x102b50800  372 bytes (ios/tools/asm/rr3_ios_prr_secret.s): read the file
               (exactly 32 bytes) or make a new secret with arc4random_buf
               (stub 0x1022711f0; Android: getrandom) and write it; append the
               string; the replaced `ldr`; `b 0x10170c8a0`.
               Slot 0x102b50800..0x102b50980 (0x102b50c00 until 2026-11-26;
               the tail went to rr3_ios_debug_menu.py settings v11/v12's new
               song paths at 0x102b50980; the code ends 0x102b50974, 0x102b50974..0x102b50980 stays zero).
Header order as Android's: ..., +0x78 string, rrsecret, +0x80 string,
rrname (rr3_ios_username.py), auth block.

Usage:
  rr3_ios_prr_secret.py check EXE
  rr3_ios_prr_secret.py patch IN OUT [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "prr-secret"
VERSION = "1.0"
HOOK = 0x10170C89C
CAVE = 0x102B50800
CODE = bytes.fromhex(
    "fd7ba6a9fd030091e083029140000094e0830291a10a0070f383dc97a00100b4"
    "e00b00f9e30300aae0830091210080d2220480d2fb83dc97e00f00f9e00b40f9"
    "ce83dc97e00f40f91f8000f1a0020054e0830091010480d26682dc97e0830291"
    "61080050e083dc97c00400b4e00b00f9e30300aae0830091210080d2020480d2"
    "0c84dc97e00f00f9e00b40f9bb83dc9780030035e00f40f91f8000f121030054"
    "28098052e84f00b9c9040010280140f9e82b00f928214039e86301392c250091"
    "e9830091ea6701910b0480d22d154038ae7d04538e696e384e150038ad0d0012"
    "8d696d384d1500386b0500f101ffff54e00313aae1330191a2098052df55af97"
    "fd7bdaa8a80240f9e6efae17ffc300d1fd7b02a9fd830091e00f00f9da3f6a97"
    "e00300f9e00f40f9012080d2620100305f89dc97fd7b42a9ffc30091c0035fd6"
    "72727365637265743a3031323334353637383961626364656625732f7072725f"
    "7365637265742e64617400726200776200000000")
SLOT_END = 0x102B50980                 # was 0x102b50c00; 0x102b50980.. holds debug-menu's new song paths
assert len(CODE) == 372 and CAVE + len(CODE) <= SLOT_END - 0xC   # 0x102b50974..0x102b50980 stays zero
PARTS = {"prr-secret": c.Part([
    (HOOK, bytes.fromhex("a80240f9"), bytes.fromhex("d90f5114")),   # ldr x8,[x21] -> b 0x102b50800
    (CAVE, bytes(len(CODE)), CODE),
])}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
