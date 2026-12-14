#!/usr/bin/env python3
"""Checks tools/rr3_brand_paints.py v1.

Without game files: brand and model from a livery group name, hue words and
the hue order, the livery list reader on a made-up list.

With your own game files (game/develified-libRealRacing3.so.gz and
game/vehicles/data/ with custom.paints.nct, custom.paintpacks.nct and
liveries/, from .depot; checked with the files of 2026-12-14): 50 brand tabs,
869 paints; EA's 31 paints and 5 packs kept byte for byte at the start; every
new pack name ends in NUL; every new paint is gloss, named at least 31
characters (the buy code's substr(name, 30)), id from -1000 down, in its
brand's pack; a second build on the output is refused.

Usage: python3 tools/tests/rr3_brand_paints_test.py
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_brand_paints as B  # noqa: E402
from needs_game import need_game  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_brand_paints.py")
ROOT = os.path.join(HERE, "..", "..")

assert B.brand_model("2021_lotus_emira") == ("LOTUS", "EMIRA")
assert B.brand_model("2024_f1_mclaren_mcl38") == ("F1", "MCLAREN MCL38")
assert B.brand_model("2022_formula_e_s08_jaguar") == ("FORMULA E", "S08 JAGUAR")
assert B.brand_model("2013_astonmartin_db9") == ("ASTON MARTIN", "DB9")
assert B.hue_word((10, 46, 24)) == "DARK GREEN" and B.hue_word((243, 243, 243)) == "WHITE"
order = sorted([(0, 0, 255), (255, 0, 0), (20, 20, 20), (0, 255, 0), (160, 8, 24)], key=B.hue_key)
assert order == [(20, 20, 20), (160, 8, 24), (255, 0, 0), (0, 255, 0), (0, 0, 255)], order


def s(t):
    t = t.encode(); return struct.pack("<I", len(t)) + t


def record(rgb):
    return (s("01_x.livery") + s("") + struct.pack("<I", 0) + bytes(4) + s("") + s("") + b"\1" + s("") + s("")
            + bytes(3) + struct.pack("<I", rgb[0] << 8 | rgb[1] << 16 | rgb[2] << 24) + struct.pack("<II", 0, 0))


lst = (s("2021_lotus_emira") + struct.pack("<I", 1) + struct.pack("<I", 7) + s("tex") + struct.pack("<II", 0, 0)
       + struct.pack("<I", 2) + record((10, 46, 24)) + record((248, 176, 40)))
assert B.livery_colours(lst) == ("2021_lotus_emira", [(10, 46, 24), (248, 176, 40)])
print("made-up data: ok")

need_game("develified-libRealRacing3.so.gz", "vehicles/data/custom.paints.nct", "vehicles/data/liveries")
import rr3_nct  # noqa: E402
data = os.path.join(ROOT, "game", "vehicles", "data")
lib = rr3_nct.read_lib(os.path.join(ROOT, "game", "develified-libRealRacing3.so.gz"))
P = rr3_nct.crypt(open(os.path.join(data, "custom.paints.nct"), "rb").read(), lib)
K = rr3_nct.crypt(open(os.path.join(data, "custom.paintpacks.nct"), "rb").read(), lib)
pa, ka, rows = B.build(data, lib)
assert len({r[0] for r in rows}) == 50 and len(rows) == 869, (len({r[0] for r in rows}), len(rows))
assert pa[8:len(P)] == P[8:] and ka[8:len(K)] == K[8:]                 # EA's records untouched
r = B.Reader(pa); r.u32(); n = r.u32(); new = []
for _ in range(n):
    i = r.i32(); key, name, rgb, mat, sw = (r.str() for _ in range(5)); tail = r.b[r.take(28):r.p]
    if i <= B.PAINT_ID0:
        new.append((i, key, name, mat, struct.unpack_from("<i", tail, 16)[0]))
assert len(new) == 869 and all(len(x[2]) >= 31 and x[1] == B.GLOSS_KEY and x[3] == B.GLOSS_MAT for x in new)
assert sorted(x[0] for x in new) == list(range(B.PAINT_ID0 - 868, B.PAINT_ID0 + 1))
r = B.Reader(ka); r.u32(); n = r.u32(); names = []
for _ in range(n):
    pid = r.i32(); nm = r.str(); r.take(32); names.append((pid, nm))
assert all(nm.endswith("\0") for pid, nm in names if pid >= B.PACK_ID0) and len(names) == 5 + 50
assert {x[4] for x in new} == {pid for pid, _ in names if pid >= B.PACK_ID0}
d = tempfile.mkdtemp()
out = os.path.join(d, "out")
assert subprocess.run([sys.executable, TOOL, "build", data, out]).returncode == 0
os.makedirs(os.path.join(d, "again", "liveries"))
for f in ("custom.paints.nct", "custom.paintpacks.nct"):
    os.replace(os.path.join(out, "vehicles", "data", f), os.path.join(d, "again", f))
import shutil  # noqa: E402
for f in os.listdir(os.path.join(data, "liveries"))[:3]:
    shutil.copy(os.path.join(data, "liveries", f), os.path.join(d, "again", "liveries", f))
r = subprocess.run([sys.executable, TOOL, "build", os.path.join(d, "again"), os.path.join(d, "o2")], capture_output=True, text=True)
assert r.returncode != 0 and "already" in r.stderr, r.stderr
print("game files: ok")
