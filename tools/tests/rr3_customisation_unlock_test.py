#!/usr/bin/env python3
"""Checks tools/rr3_customisation_unlock.py v1.

Without game files (made-up files):
- part `cars` sets the five u32 before CAR_MANUFACTURER_ to 1 and changes
  nothing else; a car file of another version, with two maker strings or with
  a non-boolean flag is refused;
- part `wheels` opens a car-tied wheel to every car and puts a reward wheel on
  sale at the RACING price; a wheel on sale stays as it is; the file reads
  back to its end;
- part `vinyls` makes dated and car-tied vinyls always available;
- `patch` writes only the files it changes, decrypted in, decrypted out.

With your own game files (game/develified-libRealRacing3.so.gz and
game/vehicles/data/ copied from .depot/vehicles/data; checked with the files
of 2026-12-14): 540 car files, 295 with part of the editor hidden, 10 wheels
and 87 vinyls locked; after `patch` none, and only those files written
(295 + 2), still encrypted.

Usage: python3 tools/tests/rr3_customisation_unlock_test.py
"""
import glob
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_customisation_unlock as U  # noqa: E402
import rr3_decals  # noqa: E402
from needs_game import need_game  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_customisation_unlock.py")
ROOT = os.path.join(HERE, "..", "..")


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def car(flags, maker=b"CAR_MANUFACTURER_LOTUS"):
    return (struct.pack("<I", U.CAR_FORMAT) + bytes(range(40)) + struct.pack("<5I", *flags)
            + struct.pack("<I", len(maker)) + maker + b"\x07" * 30)


# --- cars
b = car([0, 1, 0, 0, 0])
o = U.open_car(b)
assert U.car_flags(o) == [1] * 5 and len(o) == len(b) and sum(x != y for x, y in zip(b, o)) == 4
for bad in (b"\x46" + b[1:], car([0] * 5) + b"CAR_MANUFACTURER_X", car([2, 0, 0, 0, 0])):
    try:
        U.car_flags(bad)
        raise AssertionError("accepted a bad car file")
    except ValueError:
        pass

# --- wheels
def wheel(i, pack, price, car_locked=0, cars="0", for_sale=1, reward=0, rnd=""):
    return dict(id=i, model=f"wheel_{i}", pack="P", name="N", nums=[0, 0, price[0], price[1], pack, 0], icon="",
                colour1="1,1,1", colour2="1,1,1", car_locked=car_locked, u2=0, cars=cars, for_sale=for_sale,
                reward=reward, card="", round=rnd)


ws = [wheel(1, 0, (4, 16)), wheel(2, U.RACING_PACK, (6, 24)), wheel(3, 4, (0, 0), car_locked=1, cars="143"),
      wheel(4, 5, (0, 0), for_sale=0, reward=1, rnd="2021_ROUND_8")]
wb = U.serialise_wheels(U.WHEELS_FORMAT, ws)
assert U.parse_wheels(wb)[1] == ws
_, wo = U.parse_wheels(U.open_wheels(wb))
assert wo[0] == ws[0] and wo[1] == ws[1]
assert (wo[2]["car_locked"], wo[2]["cars"], wo[2]["nums"][2:4]) == (0, "0", [0, 0])
assert (wo[3]["for_sale"], wo[3]["reward"], wo[3]["nums"][2:4], wo[3]["round"]) == (1, 0, [6, 24], "2021_ROUND_8")
assert not any(U.wheel_locked(x) for x in wo)

# --- vinyls
vs = [dict(id=i, pack="P", name="N", glyph="0x0041", image="", packId=15, i2=i2, i3=0, cars=c, i4=0, i5=1, dates=d)
      for i, (i2, c, d) in enumerate([(0, "0", (1, 1, 1, 1)), (0, "0", (15, 10, 3, 11)), (1, "143", (1, 1, 1, 1))])]
vb = rr3_decals.serialise(U.DECALS_FORMAT, vs)
_, vo = rr3_decals.parse(U.open_vinyls(vb))
assert not any(U.vinyl_locked(x) for x in vo) and vo[0] == vs[0]

# --- CLI on a made-up folder (decrypted files)
d = tempfile.mkdtemp()
src, out = os.path.join(d, "in"), os.path.join(d, "out")
os.makedirs(src)
open(os.path.join(src, "1_2021_lotus_emira.bin"), "wb").write(car([1] * 5))
open(os.path.join(src, "2_2019_f1_x.bin"), "wb").write(car([0] * 5))
open(os.path.join(src, "custom.wheels.bin"), "wb").write(wb)
open(os.path.join(src, "custom.decals.bin"), "wb").write(vb)
lib = os.path.join(ROOT, "game", "develified-libRealRacing3.so.gz")
if os.path.exists(lib):
    run("check", src)
    run("patch", src, out)
    got = sorted(os.listdir(os.path.join(out, "vehicles", "data")))
    assert got == ["2_2019_f1_x.bin", "custom.decals.bin", "custom.wheels.bin"], got
    assert open(os.path.join(out, "vehicles", "data", "custom.wheels.bin"), "rb").read() == U.open_wheels(wb)
    run("patch", src, out, "--parts", "paint", ok=False)
print("made-up files: ok")

# --- your own game files
need_game("develified-libRealRacing3.so.gz", "vehicles/data/custom.wheels.nct", "vehicles/data/custom.decals.nct")
import rr3_nct  # noqa: E402
data = os.path.join(ROOT, "game", "vehicles", "data")
files, lib_bytes = U.load(data, lib, U.PARTS)
assert len(files["cars"]) == 540, len(files["cars"])
assert U.counts(files) == {"cars": 295, "wheels": 10, "vinyls": 87}, U.counts(files)
out2 = os.path.join(d, "out2")
run("patch", data, out2)
written = glob.glob(os.path.join(out2, "vehicles", "data", "*"))
assert len(written) == 297, len(written)
files2, _ = U.load(os.path.join(out2, "vehicles", "data"), lib, U.PARTS)
assert U.counts(files2) == {"cars": 0, "wheels": 0, "vinyls": 0}
for f in written:                                     # still encrypted like EA's
    assert rr3_nct.crypt(open(f, "rb").read(), lib_bytes)[:4] != open(f, "rb").read()[:4]
print("game files: ok")
