#!/usr/bin/env python3
"""The VIP offer pops up after buying any (paid) car, in libRealRacing3.so
(v14.0.1, arm64, develified build). v1. Part of Project Resurrection's work
on Real Racing 3. Not affiliated with, endorsed or supported by Electronic
Arts.

Based on PhilouFox's mod (lib v15j, Discord, 2026-11-19: "the VIP option
always pop up when buying any car (except free ones) so the player can choose
VIP yes and receive the car without waiting or paying gold for fast
delivery"); re-made by Project Resurrection as our own patch. A mod's tool,
so it lives in tools/mods/ (tools/mods/README.md).

After a purchase, the car purchase screen's handler (0xd65758, vtable slot
+0x2f0 of five screen classes; args w1, w2) shows the VIP pop-up
(0x150e7b4) only if
  - the character's byte +0x1c was already set (w24, [sp+0x18]; 0x152c2d8,
    set to 1 after the first purchase at 0xd661ec),
  - the handler's second argument w2 ([sp+0x1c]) is 0,
  - game feature 0x21 is on (0xcfea60).
v1 drops the second condition:

  0xd66214  bic w20, w20, w8  -> nop   (0a280294 -> d503201f)

What w2 means was not traced (PhilouFox: free cars still get no pop-up, so
it isn't "free car"; inferred). Same bytes as PhilouFox's v15j.

Research: analysis/philoufox-lib.md. Guide: docs/vip-always.md.

Usage:
  rr3_vip_always.py check LIB
  rr3_vip_always.py patch IN OUT [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 1
NOP = 0xD503201F

# (site, develified word, patched word)
SITES = [
    (0xD66214, 0x0A280294, NOP),   # bic w20, w20, w8 (offer VIP only if w2 == 0) -> nop
]


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def state(d):
    """0 develified, 1 patched (v1), None unrecognised."""
    words = [struct.unpack_from("<I", d, s)[0] for s, _, _ in SITES]
    if words == [o for _, o, _ in SITES]:
        return 0
    if words == [n for _, _, n in SITES]:
        return 1
    return None


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised.
    v1 is 'vip-always' (only revisions carry @vN)."""
    s = state(d)
    return None if s is None else ("vip-always" if s else "")


def describe(d):
    return {0: "develified", 1: f"patched v{VERSION}"}.get(state(d), "unrecognised")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--restore", action="store_true", help="put the develified instruction back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("vip-always: unexpected bytes: not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(f"vip-always (the VIP offer pops up after buying any paid car): {describe(d)}")
        return
    for site, develified, patched in SITES:
        struct.pack_into("<I", d, site, develified if a.restore else patched)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: vip-always {describe(d)}")


if __name__ == "__main__":
    main()
