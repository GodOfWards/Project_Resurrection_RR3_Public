#!/usr/bin/env python3
"""Horizon Tilt in the bonnet views: turn on, per car, the flag that lets
the bonnet cameras (BONNET and BONNET_HIGH) roll the picture with the
device, as the cockpit, chase and bumper views already do. Changes the car
appearance file `vehicles/data/carappearances.appearances.nct`; no lib
patch. v1. Research: analysis/camera.md (Horizon Tilt section).

With tilt steering and Horizon Tilt on, the race camera rolls the picture
by the device's tilt so the horizon stays level (0x133c8e4, roll at
cam+0x690). Whether a view may roll is decided per frame by 0xb18638,
whose only view-dependent part is 0x1347148(cam, view). For the four
car-mounted views that function reads one bit of a u32 flags word of the
car's appearance record (`[[[[cam+0x6a0]+0x278]]+0x4938]+0x670`, +0x190):

    bit 0  BUMPER available        bit 1  BUMPER horizon tilt
    bit 2  BUMPER_HIGH available   bit 3  BUMPER_HIGH horizon tilt
    bit 4  BONNET available        bit 5  BONNET horizon tilt
    bit 6  BONNET_HIGH available   bit 7  BONNET_HIGH horizon tilt

(availability: view switch 0x134091c and 0x133b3ac; tilt: 0x1347148 reads
bit 5 for BONNET, bit 7 for BONNET_HIGH, bit 3 for BUMPER_HIGH and bit 0,
not bit 1, for BUMPER; bits 0 and 1 are both set for every car, so that
makes no difference.) In EA's file (version 23, 540 cars, 2026-12-14) every
car has the bumper tilt bits and none has the bonnet tilt bits, so the
bonnet views never roll. This tool sets bits 5 and 7 in every record;
`--restore` clears them again (EA's file has none set, so that gives EA's
file back byte for byte). Nothing else in the file changes.

Usage:
  rr3_bonnet_tilt.py check FILE
  rr3_bonnet_tilt.py patch IN OUT [--restore] [--lib LIB]
FILE/IN: `carappearances.appearances.nct` as on the phone
(`.depot/vehicles/data/`) or decrypted. OUT is written encrypted like IN.
The .nct key comes from the develified lib (--lib). Keep the original.
"""
import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_nct  # noqa: E402

VERSION = "1"
LIB = os.path.join(HERE, "..", "game", "develified-libRealRacing3.so.gz")
FORMAT = 23                       # the only version the parser 0xc5dbb8 accepts
TILT = 1 << 5 | 1 << 7            # BONNET, BONNET_HIGH horizon tilt
KNOWN = 0xFF                      # the eight per-view bits; any other bit = unknown data


class Reader:
    def __init__(self, b):
        self.b, self.p = b, 0

    def take(self, n):
        if self.p + n > len(self.b):
            raise ValueError(f"file ends at {len(self.b)}, wanted {n} bytes at {self.p}")
        self.p += n
        return self.p - n

    def u32(self):
        return struct.unpack_from("<I", self.b, self.take(4))[0]

    def skip(self, n):
        self.take(n)

    def string(self):
        self.take(self.u32())


def flag_offsets(b):
    """Offsets of every record's flags word, read as the loader 0xc59310
    and the record parser 0xc5dbb8 read the file. Raises ValueError."""
    r = Reader(b)
    if r.u32() != FORMAT:
        raise ValueError(f"version {struct.unpack_from('<I', b)[0]}, expected {FORMAT}")
    offs = []
    for _ in range(r.u32()):
        r.u32()                         # appearance id
        r.string()                      # name
        r.skip(10 * 4 + 2 + 9 * 4)      # 10 u32, 2 bools, 9 u32
        r.string()
        for _ in range(r.u32()):        # list of strings
            r.string()
        r.skip(8)
        if r.u32():                     # optional block of 8 u32
            r.skip(32)
        for _ in range(4):
            r.string()
        r.skip(4 + 3 + 4 + 3 + 4 + 8)   # u32, 3 u8, f32, 3 u8, f32, 2 u32
        offs.append(r.p)                # flags, stored at record +0x190
        r.skip(4 + 16)                  # flags, 4 more u32 (+0x194..+0x1a0)
    if r.p != len(b):
        raise ValueError(f"{len(b) - r.p} bytes left after the last record")
    return offs


def flags(b):
    return [struct.unpack_from("<I", b, o)[0] for o in flag_offsets(b)]


def state(b):
    """'off' (EA), 'on' (patched), or None: mixed or unknown bits."""
    try:
        fs = flags(b)
    except ValueError:
        return None
    if not fs or any(f & ~KNOWN for f in fs):
        return None
    on = sum(1 for f in fs if f & TILT == TILT)
    off = sum(1 for f in fs if not f & TILT)
    return "on" if on == len(fs) else "off" if off == len(fs) else None


def apply(b, restore=False):
    d = bytearray(b)
    for o in flag_offsets(b):
        f = struct.unpack_from("<I", d, o)[0]
        struct.pack_into("<I", d, o, f & ~TILT if restore else f | TILT)
    return bytes(d)


def load(path, lib):
    raw = open(path, "rb").read()
    if raw[:4] == struct.pack("<I", FORMAT):
        return raw, False
    return rr3_nct.crypt(raw, rr3_nct.read_lib(lib)), True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", default=LIB, help="develified lib for the .nct key")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("file")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--restore", action="store_true", help="clear the bonnet tilt bits (EA's file)")
    a = ap.parse_args()

    b, encrypted = load(a.file if a.cmd == "check" else a.inp, a.lib)
    st = state(b)
    if st is None:
        sys.exit("not a version 23 car appearance file with the known flags "
                 "(wrong key, other game version, or mixed bonnet tilt bits)")
    n = len(flag_offsets(b))
    if a.cmd == "check":
        print(f"{n} cars, bonnet horizon tilt {st}" + (" (EA)" if st == "off" else f" (bonnet-tilt v{VERSION})"))
        return
    out = apply(b, a.restore)
    if encrypted:
        out = rr3_nct.crypt(out, rr3_nct.read_lib(a.lib))
    with open(a.out, "wb") as f:
        f.write(out)
    print(f"{a.out}: {n} cars, bonnet horizon tilt {'off' if a.restore else 'on'}")


if __name__ == "__main__":
    main()
