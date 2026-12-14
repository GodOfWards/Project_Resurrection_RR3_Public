#!/usr/bin/env python3
"""Checks tools/rr3_factory_wheels.py v1.

Without game files: the M3G writer on made-up objects (sections, sizes in the
header, Adler-32 checksums) reads back; a changed byte fails the checksum.

With your own game files (game/develified-libRealRacing3.so.gz and
game/vehicles/ copied from .depot/vehicles: data/, wheels/wheel_sports1/ and
the car folders; checked with the files of 2026-12-14):
- EA's wheel_sports1_wheels.m3g reads and writes back byte for byte;
- `build` makes 422 wheels in 51 brand tabs (55 cars skipped); every model has
  the catalogue layout (122 objects, the 15 LOD_A..E _c1_ meshes), every mesh
  material index in the 2-name list and every name length right; every icon
  is one vector path (no embedded image); every catalogue wheel reads back,
  EA's wheels in the STANDARD tab, the new ones priced like RACING, icons set,
  names padded; every pack name ends in NUL; the icon list lines match the
  files (md5, size).
In game (Tab S6 Lite, PRR b57, 2026-12-14): the same files fit, buy and race
on other cars, F1 too; icons show.

Usage: python3 tools/tests/rr3_factory_wheels_test.py
"""
import hashlib
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_factory_wheels as F  # noqa: E402
from needs_game import need_game  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_factory_wheels.py")
ROOT = os.path.join(HERE, "..", "..")

hdr = (0, struct.pack("<BBB", 1, 0, 0) + struct.pack("<II", 0, 0) + b"test\0")
objs = [hdr, (20, bytes(range(30))), (14, b"LOD_A_WHEEL_c1_mm_wheel\0" + bytes(5)), (24, struct.pack("<I", 1) + b"m\0")]
b = F.m3g_write(objs)
back = F.m3g_read(b)
assert [t for t, _ in back] == [0, 20, 14, 24] and back[1:] == objs[1:]
assert struct.unpack_from("<II", back[0][1], 3) == (len(b), len(b))
bad = bytearray(b); bad[-10] ^= 1
try:
    F.m3g_read(bytes(bad)); raise AssertionError("bad checksum accepted")
except ValueError:
    pass
print("made-up data: ok")

need_game("develified-libRealRacing3.so.gz", "vehicles/data/custom.wheels.nct", "vehicles/wheels/wheel_sports1")
import rr3_nct  # noqa: E402
from rr3_customisation_unlock import parse_wheels  # noqa: E402
veh = os.path.join(ROOT, "game", "vehicles")
lib = rr3_nct.read_lib(os.path.join(ROOT, "game", "develified-libRealRacing3.so.gz"))
t = open(os.path.join(veh, "wheels", "wheel_sports1", "wheel_sports1_wheels.m3g"), "rb").read()
assert F.m3g_write(F.m3g_read(t)) == t

out = os.path.join(tempfile.mkdtemp(), "out")
r = subprocess.run([sys.executable, TOOL, "build", veh, out], capture_output=True, text=True)
assert r.returncode == 0 and "422 wheels in 51 brand tabs, 55 cars skipped" in r.stdout, r.stdout + r.stderr
wheels_dir = os.path.join(out, "vehicles", "wheels")
for w in os.listdir(wheels_dir):
    objs = F.m3g_read(open(os.path.join(wheels_dir, w, f"{w}_wheels.m3g"), "rb").read())
    mats = F.materials(objs)
    names = []
    for ty, o in objs:
        if ty == 14:
            n = F.mesh_name(o); names.append(n)
            at = o.index(n.encode() + b"\0")
            assert struct.unpack_from("<I", o, at - 4)[0] < len(mats) and struct.unpack_from("<I", o, F.NAME_LEN_AT)[0] == len(n)
    assert len(objs) == 122 and names == [f"LOD_{l}_{k}".replace("_mm_", "_c1_mm_") for l in F.LODS for k in F.KINDS], w
    svg = open(os.path.join(out, "vector_images", "rim_icon_f_" + w[len("wheel_f_"):] + ".svg"), "rb").read()
    assert b"<image" not in svg and svg.count(b"<path") == 1
cat = parse_wheels(rr3_nct.crypt(open(os.path.join(out, "vehicles", "data", "custom.wheels.nct"), "rb").read(), lib))[1]
ea = parse_wheels(rr3_nct.crypt(open(os.path.join(veh, "data", "custom.wheels.nct"), "rb").read(), lib))[1]
assert all(x["nums"][4] == F.STD_PACK for x in cat[:len(ea)])
new = cat[len(ea):]
assert len(new) == 422 and all(x["icon"] and len(x["name"]) >= F.LABEL_MIN and x["for_sale"] and x["nums"][2:4] == [6, 24] for x in new)
pk = rr3_nct.crypt(open(os.path.join(out, "vehicles", "data", "custom.wheelpacks.nct"), "rb").read(), lib)
assert struct.unpack_from("<I", pk, 4)[0] == 52 and pk.count(b"\0\xff\xff\xff\xff") == 52
for line in open(os.path.join(out, "asset_list_vector_images.add.txt")):
    path, md5, n1, n2 = line.rstrip("\n").split("\t")
    b = open(os.path.join(out, path.lstrip("/")), "rb").read()
    assert hashlib.md5(b).hexdigest() == md5 and int(n1) == int(n2) == len(b)
print("game files: ok")
