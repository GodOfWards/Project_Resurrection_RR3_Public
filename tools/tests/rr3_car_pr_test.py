#!/usr/bin/env python3
"""Checks tools/rr3_car_pr.py v1 (issue #719) on the 540 car files in
game/vehicles/data and the develified lib:
- the lib still has the instructions the formula was read from (the loader
  storing minPR / maxPR at desc+0x64c / +0x650, the PR function loading
  them, the performance type at desc+0x70);
- every car file passes the layout check (the PR floats followed by exactly
  the loader's remaining fields), its id is the file's id, and the ids are
  the 540 of tables/car-index.csv;
- 465 Legacy and 75 Power2 cars; maxPR > stockPR for every car;
- the #705 muscle cars: 119 3.4, 122 3.4, 123 1.9, 124 0.2;
- lib_pr() follows 0xca4400 (0.1 floor, +0.01 nudge, f = 1 gives maxPR);
- `table` writes tables/car-pr.csv exactly as committed.
It does not prove the showroom shows these values; only Tom's check does.

Usage: python3 tools/tests/rr3_car_pr_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "vehicles/data")  # #1350: every game/ file it reads
import csv
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_car_pr as P  # noqa: E402
import rr3_nct  # noqa: E402

INDEX = os.path.join(HERE, "..", "..", "tables", "car-index.csv")
TABLE = os.path.join(HERE, "..", "..", "tables", "car-pr.csv")
# (address, instruction word) in the develified lib; .text file offset == address
LIB_WORDS = [
    (0xc65cf4, 0xbd064e80),  # str  s0, [x20, #0x64c]   CarDesc::load minPR
    (0xc65d10, 0xbd065280),  # str  s0, [x20, #0x650]   maxPR
    (0xc64d3c, 0xb9007288),  # str  w8, [x20, #0x70]    performance type
    (0xca447c, 0xbd464c00),  # ldr  s0, [x0, #0x64c]    PR function
    (0xca4480, 0xbd465001),  # ldr  s1, [x0, #0x650]
]
FAILS = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main():
    lib = rr3_nct.read_lib(P.LIB)
    for a, w in LIB_WORDS:
        got = struct.unpack_from("<I", lib, a)[0]
        check(got == w, f"lib {a:#x} = {w:#010x} (got {got:#010x})")

    files = P.car_files(P.DATA)
    with open(INDEX, newline="") as f:
        ids = {int(r["car_id"]) for r in csv.DictReader(f)}
    check(set(files) == ids and len(ids) == 540, f"540 car files = car-index ids ({len(files)})")
    cars, errors = {}, []
    for cid, path in files.items():
        try:
            d = P.load(path, lib)
            if d["car_id"] != cid:
                errors.append(f"{cid}: id {d['car_id']}")
            cars[cid] = d
        except ValueError as e:
            errors.append(f"{cid}: {e}")
    check(not errors, f"every file passes the layout check {errors[:3]}")
    perf = [d["perf"] for d in cars.values()]
    check(perf.count("Legacy") == 465 and perf.count("Power2") == 75,
          f"465 Legacy, 75 Power2 ({perf.count('Legacy')}, {perf.count('Power2')})")
    check(all(d["max_pr"] > d["stock_pr"] > 0 for d in cars.values()), "0 < stock PR < max PR")
    for cid, want in ((119, "3.4"), (122, "3.4"), (123, "1.9"), (124, "0.2")):
        check(P.fmt(cars[cid]["stock_pr"]) == want, f"{cid} stock PR {want}")
    check(abs(P.lib_pr(3.4, 19.0) - 3.41) < 1e-6, "lib_pr stock = minPR + 0.01")
    check(abs(P.lib_pr(0.05, 9.8) - 0.11) < 1e-6, "lib_pr floor 0.1")
    check(abs(P.lib_pr(3.4, 19.0, 1.0) - 19.01) < 1e-6, "lib_pr f=1 = maxPR + 0.01")

    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "car-pr.csv")
        P.main(["table", "--out", out])
        check(open(out).read() == open(TABLE).read(), "table output = tables/car-pr.csv")
    print("FAILED" if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
