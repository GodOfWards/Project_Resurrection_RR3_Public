#!/usr/bin/env python3
"""Thicker tyre smoke: raise the opacity of the smoke particle textures
(game data only, no lib change).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The smoke puffs are drawn from two textures (docs/smoke-texture.md):

  particle_smoke.rgb.pvr.z         alpha 0..156, mean 42
  particle_smoke_thick.rgb.pvr.z   alpha 0..254, mean 85

Both are 64x64 RGBA8888 in a PVR v2 container (header 52 bytes, pixel
format 0x12 OGL_RGBA_8888, no mips), wrapped as 4-byte little-endian size
+ zlib (level 9). The colour is light grey/white; the alpha channel sets
how solid each pixel is. This tool changes only the alpha bytes; header,
colour and size stay as they are.

For each alpha a (0..255):  a' = min(255, round(255 * (a/255)^gamma * gain))
  --gain G    multiplies every alpha (1.0 = unchanged). Raises the whole
              puff; values already near 255 clip.
  --gamma P   < 1 thickens the faint edges more than the core (1.0 =
              unchanged). Use it on the thick texture, whose core is
              already at 254.
  a = 0 stays 0, so the puff's outline does not grow.

  info FILE...                      size, format, alpha range and mean
  boost IN OUT [--gain G] [--gamma P]
                                    write a boosted copy of IN
  presets IN_DIR OUT_DIR            both textures at the medium and strong
                                    presets, in OUT_DIR/medium and
                                    OUT_DIR/strong, under their own names

Version 1. Untested in game.
"""
import argparse
import os
import struct
import sys
import zlib

VERSION = "1"

HEADER = 52
PVR_MAGIC = b"PVR!"
FMT_RGBA8888 = 0x12

NAMES = ("particle_smoke.rgb.pvr.z", "particle_smoke_thick.rgb.pvr.z")

# name -> (gain, gamma). Chosen on the alpha numbers only; untested in game.
PRESETS = {
    "medium": {"particle_smoke.rgb.pvr.z": (1.35, 0.85),
               "particle_smoke_thick.rgb.pvr.z": (1.0, 0.8)},
    "strong": {"particle_smoke.rgb.pvr.z": (1.4, 0.75),
               "particle_smoke_thick.rgb.pvr.z": (1.0, 0.6)},
}


def unwrap(data):
    """4-byte size + zlib -> PVR bytes."""
    if len(data) < 6:
        raise ValueError("too short for a .z file")
    size, = struct.unpack("<I", data[:4])
    raw = zlib.decompress(data[4:])
    if len(raw) != size:
        raise ValueError("size prefix %d, zlib gives %d" % (size, len(raw)))
    return raw


def wrap(raw):
    return struct.pack("<I", len(raw)) + zlib.compress(raw, 9)


def parse(raw):
    """PVR v2 RGBA8888 -> (header dict, pixel bytes). Refuses other formats."""
    if len(raw) < HEADER or raw[44:48] != PVR_MAGIC:
        raise ValueError("not a PVR v2 file")
    (hsize, height, width, mips, flags, dsize, bpp,
     rm, gm, bm, am, _magic, surfaces) = struct.unpack("<13I", raw[:HEADER])
    if hsize != HEADER:
        raise ValueError("PVR header size %d, expected %d" % (hsize, HEADER))
    if flags & 0xff != FMT_RGBA8888 or bpp != 32 or am != 0xff000000:
        raise ValueError("not RGBA8888 (format 0x%x, %d bpp); this tool only "
                         "changes uncompressed .rgb.pvr textures" % (flags & 0xff, bpp))
    if HEADER + dsize != len(raw):
        raise ValueError("data size %d does not match file (%d)" % (dsize, len(raw) - HEADER))
    return ({"width": width, "height": height, "mips": mips, "flags": flags,
             "surfaces": surfaces}, raw[HEADER:])


def curve(gain, gamma):
    t = []
    for a in range(256):
        v = 255.0 * (a / 255.0) ** gamma * gain if a else 0.0
        t.append(max(0, min(255, int(round(v)))))
    return bytes(t)


def boost(raw, gain, gamma):
    if gain <= 0 or gamma <= 0:
        raise ValueError("gain and gamma must be > 0")
    parse(raw)
    px = bytearray(raw[HEADER:])
    px[3::4] = bytes(px[3::4]).translate(curve(gain, gamma))
    return raw[:HEADER] + bytes(px)


def stats(px):
    a = px[3::4]
    return min(a), max(a), sum(a) / len(a)


def describe(path):
    raw = unwrap(open(path, "rb").read())
    h, px = parse(raw)
    lo, hi, mean = stats(px)
    return "%dx%d RGBA8888, %d mips, alpha %d..%d mean %.1f" % (
        h["width"], h["height"], h["mips"], lo, hi, mean)


def cmd_info(a):
    rc = 0
    for f in a.files:
        try:
            print("%s: %s" % (f, describe(f)))
        except (ValueError, zlib.error, OSError) as e:
            print("%s: %s" % (f, e))
            rc = 1
    return rc


def write_boosted(src, dst, gain, gamma):
    raw = unwrap(open(src, "rb").read())
    out = boost(raw, gain, gamma)
    data = wrap(out)
    if unwrap(data) != out:
        raise ValueError("round trip failed")
    d = os.path.dirname(dst)
    if d:
        os.makedirs(d, exist_ok=True)
    open(dst, "wb").write(data)
    lo, hi, mean = stats(raw[HEADER:])
    lo2, hi2, mean2 = stats(out[HEADER:])
    print("%s: alpha %d..%d mean %.1f -> %d..%d mean %.1f (gain %g, gamma %g)" % (
        dst, lo, hi, mean, lo2, hi2, mean2, gain, gamma))


def cmd_boost(a):
    write_boosted(a.inp, a.out, a.gain, a.gamma)
    return 0


def cmd_presets(a):
    for preset, table in PRESETS.items():
        for name in NAMES:
            src = os.path.join(a.in_dir, name)
            if not os.path.exists(src):
                print("missing %s" % src)
                return 1
            gain, gamma = table[name]
            write_boosted(src, os.path.join(a.out_dir, preset, name), gain, gamma)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Thicker tyre smoke textures (v%s)" % VERSION)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("info")
    s.add_argument("files", nargs="+")
    s.set_defaults(fn=cmd_info)
    s = sub.add_parser("boost")
    s.add_argument("inp")
    s.add_argument("out")
    s.add_argument("--gain", type=float, default=1.0)
    s.add_argument("--gamma", type=float, default=1.0)
    s.set_defaults(fn=cmd_boost)
    s = sub.add_parser("presets")
    s.add_argument("in_dir")
    s.add_argument("out_dir")
    s.set_defaults(fn=cmd_presets)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except (ValueError, zlib.error, OSError) as e:
        print("error: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
