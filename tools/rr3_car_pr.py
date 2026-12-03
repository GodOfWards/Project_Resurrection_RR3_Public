#!/usr/bin/env python3
"""Stock PR (and fully upgraded PR) of every car, read from the car files.

Issue #719. The develified lib (0xca4400 / 0xca44d4) computes a car's PR as

    PR = minPR + (maxPR - minPR) * f      then max(PR, 0.1), +0.01 if PR > 0

minPR and maxPR are two floats in the car description file
(vehicles/data/<id>_*.bin.nct, read by CarDesc::load at 0xc64584 into
desc+0x64c / desc+0x650). f is the CarPerformance object's upgrade
progress (vtable slot 0x80):
  - Legacy cars (desc+0x70 == 1): 0x1555150, fitted upgrade stages over all
    stages, weighted per area;
  - Power2 cars (desc+0x70 == 2): 0x130aac8, 0.01 * (w10*a + w14*b + w15*c),
    a, b, c = fitted-parts fractions (0x1315988, 0x12ffed8, 0x1300964).
With no upgrades f = 0, so a stock car's PR is its minPR, and maxPR is the
fully upgraded PR. Untested in game until Tom checks showroom PRs (#719).
The +0.01 only guards the display against float rounding (3.4 is stored as
3.3999999); the table gives the stored values.

File layout used here (format 0x47): u32 format, u32 id, strings year, make,
model, u32, string class ("Prod", "Supercar", "Race"), u32 performance type
(1 Legacy, 2 Power2), ... the strings CAR_MANUFACTURER_*, CAR_NAME_* and
three more, then f32 minPR, f32 maxPR. A string is u32 length + bytes. Each
file is checked against the rest of the loader: after the two PR floats come
7 u32, 2 strings, 30 u32 and 2 strings, then the end of the file.

Usage:
  rr3_car_pr.py table [--data DIR] [--index CSV] [--out tables/car-pr.csv]
  rr3_car_pr.py show ID [ID ...] [--data DIR]
Options: --lib (default game/develified-libRealRacing3.so.gz, for the .nct key).
"""
import argparse
import csv
import glob
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_nct  # noqa: E402

VERSION = "1"
ROOT = os.path.join(HERE, "..")
LIB = os.path.join(ROOT, "game", "develified-libRealRacing3.so.gz")
DATA = os.path.join(ROOT, "game", "vehicles", "data")
INDEX = os.path.join(ROOT, "tables", "car-index.csv")
OUT = os.path.normpath(os.path.join(ROOT, "tables", "car-pr.csv"))
FORMAT = 0x47
PERF = {1: "Legacy", 2: "Power2"}
NAME = re.compile(r"^(\d+)_\d{4}_.+\.bin(\.nct)?$")
COLUMNS = ["car_id", "name", "class", "perf", "stock_pr", "max_pr", "file"]


class Reader:
    def __init__(self, b, p=0):
        self.b, self.p = b, p

    def u32(self):
        v = struct.unpack_from("<I", self.b, self.p)[0]
        self.p += 4
        return v

    def f32(self):
        v = struct.unpack_from("<f", self.b, self.p)[0]
        self.p += 4
        return v

    def string(self):
        n = self.u32()
        if n > len(self.b) - self.p:
            raise ValueError(f"string length {n} at {self.p - 4:#x} runs past the end")
        s = self.b[self.p:self.p + n].decode("latin-1")
        self.p += n
        return s


def parse(b):
    """Return the fields of one decrypted car file; raises ValueError."""
    r = Reader(b)
    fmt, car_id = r.u32(), r.u32()
    if fmt != FORMAT:
        raise ValueError(f"format {fmt:#x}, expected {FORMAT:#x}")
    year, make, model = r.string(), r.string(), r.string()
    r.u32()                      # desc+0x50
    cls = r.string()             # desc+0x58
    perf = r.u32()               # desc+0x70
    q = b.find(b"CAR_MANUFACTURER_")
    if q < 4:
        raise ValueError("no CAR_MANUFACTURER_ string")
    r = Reader(b, q - 4)
    keys = [r.string() for _ in range(5)]   # manufacturer, name, 3 more (+0x690 last)
    pr_at = r.p
    lo, hi = r.f32(), r.f32()
    # rest of the loader after the PR floats (0xc65d18..0xc66270)
    for _ in range(7):
        r.u32()
    r.string(), r.string()
    for _ in range(30):
        r.u32()
    r.string(), r.string()
    if r.p != len(b):
        raise ValueError(f"layout check: stopped at {r.p:#x}, file is {len(b):#x} bytes")
    return {"car_id": car_id, "year": year, "make": make, "model": model, "class": cls,
            "perf": PERF.get(perf, str(perf)), "stock_pr": lo, "max_pr": hi,
            "manufacturer_key": keys[0], "name_key": keys[1], "pr_offset": pr_at}


def lib_pr(lo, hi, f=0.0):
    """The lib's PR for upgrade progress f (0 = stock), as computed at 0xca4400."""
    pr = lo + f * (hi - lo) if hi - lo > 0 else 0.0
    pr = max(pr, 0.1) if hi - lo > 0 else 0.0
    return pr + 0.01 if pr > 0 else pr


def fmt(v):
    return f"{round(v, 3):g}"


def car_files(data):
    out = {}
    for path in glob.glob(os.path.join(data, "*.bin*")):
        m = NAME.match(os.path.basename(path))
        if m:
            out[int(m.group(1))] = path
    return out


def load(path, lib):
    b = open(path, "rb").read()
    if b[:4] != struct.pack("<I", FORMAT):
        b = rr3_nct.crypt(b, lib)
    return parse(b)


def read_index(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="") as f:
        return {int(r["car_id"]): r["name"] for r in csv.DictReader(f)}


def rows(data, index, lib):
    names = read_index(index)
    out = []
    for cid, path in sorted(car_files(data).items()):
        d = load(path, lib)
        if d["car_id"] != cid:
            raise ValueError(f"{path}: id {d['car_id']} in the file")
        out.append({"car_id": cid,
                    "name": names.get(cid) or f"{d['year']} {d['make']} {d['model']}",
                    "class": d["class"], "perf": d["perf"],
                    "stock_pr": fmt(d["stock_pr"]), "max_pr": fmt(d["max_pr"]),
                    "file": os.path.basename(path).replace(".nct", "")})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lib", default=LIB)
    ap.add_argument("--data", default=DATA)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table")
    t.add_argument("--index", default=INDEX)
    t.add_argument("--out", default=OUT)
    s = sub.add_parser("show")
    s.add_argument("ids", nargs="+", type=int)
    a = ap.parse_args(argv)
    lib = rr3_nct.read_lib(a.lib)
    if a.cmd == "table":
        rs = rows(a.data, a.index, lib)
        with open(a.out, "w", newline="") as f:
            w = csv.DictWriter(f, COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(rs)
        n = {p: sum(r["perf"] == p for r in rs) for p in PERF.values()}
        print(f"car-pr v{VERSION}: wrote {len(rs)} cars to {a.out} "
              f"({n['Legacy']} Legacy, {n['Power2']} Power2)")
        return 0
    files = car_files(a.data)
    for cid in a.ids:
        if cid not in files:
            print(f"{cid}: no car file", file=sys.stderr)
            return 1
        d = load(files[cid], lib)
        print(f"{cid}\t{d['year']} {d['make']} {d['model']}\t{d['class']}\t{d['perf']}\t"
              f"stock PR {fmt(d['stock_pr'])}\tmax PR {fmt(d['max_pr'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
