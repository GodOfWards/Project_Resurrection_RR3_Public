#!/usr/bin/env python3
"""Open paints, wheels and vinyls for every car (game data only, no lib
change). v1. Guide: docs/customisation-unlock.md.

Three parts, each a file in `vehicles/data/`:

  part `cars`: the car files `<id>_<year>_<make>_<model>.bin.nct`. CarDesc::load
    reads five u32 booleans just before the `CAR_MANUFACTURER_*` string:
    +0x328 paints (respray catalogue), +0x329 wheels, +0x32a tyres,
    +0x32b ride height, +0x32c (unknown, set with the others on every car that
    has all four). 0 hides that part of the editor for the car (257 of 540 cars
    have no paints: F1, NASCAR, Formula E, GT3/GT4, some road Ferraris;
    analysis/livery-sharing.md 5.3, analysis/car-paint-flags.csv). This part
    sets all five to 1.

  part `wheels`: `custom.wheels.nct` (version 12). A wheel record can be tied
    to cars (u32 + car id list, e.g. the Hyundai rims, car 143) or be a reward
    only (not for sale, `reward` flag; the BBS, HRE, Fifteen52 and Racing29
    wheels of the 2021-2023 Seasons rounds). This part opens every wheel to
    every car and puts the reward wheels on sale at the price of the RACING
    wheels (read from the file). The round name stays, so they keep their
    trophy badge.

  part `vinyls`: `custom.decals.nct` (version 11, rr3_decals.py's reader).
    Vinyls can have a date window (Halloween 15/10-3/11, Christmas 1-31/12,
    St Patrick's Day 10-25/3), be tied to a car (Porsche Cayman pack, car 172;
    Hyundai logo, car 143) or be flagged. This part makes every record
    available all year on every car (dates 1/1-1/1, cars "0", i2 = i3 = 0).

Tested in game (Galaxy Tab S6 Lite, PRR b57, 2026-12-14): every part, the
files copied into `.depot/vehicles/data/`.

Usage:
  rr3_customisation_unlock.py check DIR
  rr3_customisation_unlock.py patch DIR OUT [--parts cars,wheels,vinyls]

DIR holds the game files as on the phone (`.depot/vehicles/data/`, encrypted)
or decrypted. `patch` writes only the files it changes to OUT/vehicles/data/
under their own names, encrypted like the input, ready for CC's asset update.
The .nct key comes from the develified lib (--lib). Keep the originals: the
old values are not stored, so going back means putting them back.
"""
import argparse
import glob
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_nct  # noqa: E402
import rr3_decals  # noqa: E402

VERSION = "1"
LIB = os.path.join(HERE, "..", "game", "develified-libRealRacing3.so.gz")
PARTS = ("cars", "wheels", "vinyls")
CAR_FORMAT = 0x47
CAR_NAME = re.compile(r"^\d+_\d{4}_.+\.bin(\.nct)?$")
MAKER = b"CAR_MANUFACTURER_"
WHEELS_FORMAT, DECALS_FORMAT = 12, 11
RACING_PACK = 2                     # custom.wheelpacks.nct: GAMETEXT_CUSTOMISATION_WHEELS_RACING
ALWAYS = (1, 1, 1, 1)               # day, month, day, month: the value of every always-on vinyl


# --- car files -----------------------------------------------------------

def car_flags_at(b):
    """Offset of the five u32 (+0x328..+0x32c) in a decrypted car file."""
    if struct.unpack_from("<I", b, 0)[0] != CAR_FORMAT:
        raise ValueError("not a version 0x47 car file")
    i = b.find(MAKER)
    if i < 24 or b.find(MAKER, i + 1) != -1:
        raise ValueError("no single CAR_MANUFACTURER_ string")
    n = struct.unpack_from("<I", b, i - 4)[0]
    if not 0 < n < 64 or not b[i:i + n].isascii():
        raise ValueError("bad CAR_MANUFACTURER_ string")
    at = i - 4 - 20
    if any(v not in (0, 1) for v in struct.unpack_from("<5I", b, at)):
        raise ValueError("customisation flags are not booleans")
    return at


def car_flags(b):
    return list(struct.unpack_from("<5I", b, car_flags_at(b)))


def open_car(b):
    out = bytearray(b)
    struct.pack_into("<5I", out, car_flags_at(b), 1, 1, 1, 1, 1)
    return bytes(out)


# --- wheel catalogue -----------------------------------------------------

class Reader:
    def __init__(self, b):
        self.b, self.p = b, 0

    def take(self, n):
        if self.p + n > len(self.b):
            raise ValueError(f"file ends at {len(self.b)}, wanted {n} bytes at {self.p}")
        self.p += n
        return self.p - n

    def i32(self):
        return struct.unpack_from("<i", self.b, self.take(4))[0]

    def u8(self):
        return self.b[self.take(1)]

    def str(self):
        n = self.i32()
        return self.b[self.take(n):self.p].decode("latin-1")


WHEEL_FIELDS = ("id", "model", "pack", "name", "nums", "icon", "colour1", "colour2",
                "car_locked", "u2", "cars", "for_sale", "reward", "card", "round")


def parse_wheels(b):
    """custom.wheels.nct, as the loader 0xc59600 and the record parser 0xc9a0d8 read it."""
    r = Reader(b)
    ver, n = r.i32(), r.i32()
    if ver != WHEELS_FORMAT:
        raise ValueError(f"wheels version {ver}, expected {WHEELS_FORMAT}")
    recs = []
    for _ in range(n):
        recs.append(dict(id=r.i32(), model=r.str(), pack=r.str(), name=r.str(),
                         nums=[r.i32() for _ in range(6)], icon=r.str(), colour1=r.str(),
                         colour2=r.str(), car_locked=r.i32(), u2=r.i32(), cars=r.str(),
                         for_sale=r.u8(), reward=r.u8(), card=r.str(), round=r.str()))
    if r.p != len(b):
        raise ValueError(f"{len(b) - r.p} bytes left after {n} wheels")
    return ver, recs


def serialise_wheels(ver, recs):
    def s(v):
        v = v.encode("latin-1")
        return struct.pack("<I", len(v)) + v
    out = [struct.pack("<ii", ver, len(recs))]
    for x in recs:
        out.append(struct.pack("<i", x["id"]) + s(x["model"]) + s(x["pack"]) + s(x["name"])
                   + struct.pack("<6i", *x["nums"]) + s(x["icon"]) + s(x["colour1"]) + s(x["colour2"])
                   + struct.pack("<ii", x["car_locked"], x["u2"]) + s(x["cars"])
                   + bytes([x["for_sale"], x["reward"]]) + s(x["card"]) + s(x["round"]))
    return b"".join(out)


def wheel_locked(x):
    return bool(x["car_locked"] or x["cars"] != "0" or not x["for_sale"] or x["reward"])


def open_wheels(b):
    ver, recs = parse_wheels(b)
    racing = [x["nums"][2:4] for x in recs if x["nums"][4] == RACING_PACK and x["for_sale"] and not x["reward"]]
    if not racing:
        raise ValueError("no RACING wheel on sale to take the price from")
    for x in recs:
        if not wheel_locked(x):
            continue
        if x["reward"] and x["nums"][2:4] == [0, 0]:
            x["nums"][2:4] = racing[0]
        x.update(car_locked=0, cars="0", for_sale=1, reward=0)
    return serialise_wheels(ver, recs)


# --- vinyl catalogue -----------------------------------------------------

def vinyl_locked(x):
    return x["dates"] != ALWAYS or x["cars"] != "0" or x["i2"] or x["i3"]


def open_vinyls(b):
    ver, recs = rr3_decals.parse(b)
    if ver != DECALS_FORMAT:
        raise ValueError(f"decals version {ver}, expected {DECALS_FORMAT}")
    for x in recs:
        x.update(dates=ALWAYS, cars="0", i2=0, i3=0)
    return rr3_decals.serialise(ver, recs)


# --- files ---------------------------------------------------------------

class File:
    def __init__(self, path, lib_bytes, plain_magic):
        self.path, self.name = path, os.path.basename(path)
        raw = open(path, "rb").read()
        self.encrypted = raw[:4] != plain_magic
        self.data = rr3_nct.crypt(raw, lib_bytes) if self.encrypted else raw


def load(d, lib, parts):
    lib_bytes = rr3_nct.read_lib(lib)
    files = {}
    if "cars" in parts:
        cars = [File(p, lib_bytes, struct.pack("<I", CAR_FORMAT))
                for p in sorted(glob.glob(os.path.join(d, "*"))) if CAR_NAME.match(os.path.basename(p))]
        if not cars:
            sys.exit(f"no car files (<id>_<year>_..._.bin[.nct]) in {d}")
        files["cars"] = cars
    for part, stem, fmt in (("wheels", "custom.wheels", WHEELS_FORMAT), ("vinyls", "custom.decals", DECALS_FORMAT)):
        if part in parts:
            p = next((os.path.join(d, stem + e) for e in (".nct", ".bin", "") if os.path.exists(os.path.join(d, stem + e))), None)
            if not p:
                sys.exit(f"no {stem}.nct in {d}")
            files[part] = [File(p, lib_bytes, struct.pack("<I", fmt))]
    return files, lib_bytes


def counts(files):
    out = {}
    try:
        if "cars" in files:
            out["cars"] = sum(1 for f in files["cars"] if car_flags(f.data) != [1] * 5)
        if "wheels" in files:
            out["wheels"] = sum(1 for x in parse_wheels(files["wheels"][0].data)[1] if wheel_locked(x))
        if "vinyls" in files:
            out["vinyls"] = sum(1 for x in rr3_decals.parse(files["vinyls"][0].data)[1] if vinyl_locked(x))
    except ValueError as e:
        sys.exit(f"unexpected file: {e}")
    return out


def cmd_check(args):
    files, _ = load(args.dir, args.lib, PARTS)
    c = counts(files)
    print(f"{len(files['cars'])} car files, {c['cars']} with part of the editor hidden; "
          f"{c['wheels']} wheels locked; {c['vinyls']} vinyls locked")


def cmd_patch(args):
    parts = [p for p in args.parts.split(",") if p]
    if not parts or any(p not in PARTS for p in parts):
        sys.exit(f"--parts: choose from {','.join(PARTS)}")
    files, lib_bytes = load(args.dir, args.lib, parts)
    counts(files)                                   # refuses unknown files before writing anything
    out = os.path.join(args.out, "vehicles", "data")
    os.makedirs(out, exist_ok=True)
    fn = {"cars": open_car, "wheels": open_wheels, "vinyls": open_vinyls}
    n = 0
    for part in parts:
        for f in files[part]:
            b = fn[part](f.data)
            if b == f.data:
                continue
            with open(os.path.join(out, f.name), "wb") as o:
                o.write(rr3_nct.crypt(b, lib_bytes) if f.encrypted else b)
            n += 1
    print(f"customisation-unlock v{VERSION} ({'+'.join(parts)}): wrote {n} file(s) to {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lib", default=LIB, help="develified lib for the .nct key")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("dir")
    p = sub.add_parser("patch")
    p.add_argument("dir")
    p.add_argument("out")
    p.add_argument("--parts", default=",".join(PARTS))
    a = ap.parse_args()
    {"check": cmd_check, "patch": cmd_patch}[a.cmd](a)


if __name__ == "__main__":
    main()
