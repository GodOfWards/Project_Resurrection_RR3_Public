#!/usr/bin/env python3
"""Checks tools/rr3_car_unlocks.py v1 on Tom's 540 car files
(game/vehicles/data, from .depot/vehicles/data on 2026-11-10; issue #600):
- every file reads as CarDesc::load reads it (version 0x47) and the ids
  are the 540 of tables/car-index.csv;
- on 2026-11-10: 56 cars carry a date, 51 sale-expired, 3 WRC cars not
  revealed (572, 587, 589), 2 open (300, 586), none "never"; 320 cars have
  a locking requirement;
- `patch --parts dates` writes the 54 hiding cars, only their three 8-byte
  dates change (expired sale end and future reveal to 0), size kept, file
  still encrypted;
- `patch --parts locks` only empties the requirement string (u32 length 0),
  for every type or only the chosen --lock-types; a mixed string is kept;
- the default patch writes 326 files and, laid over the originals, leaves
  no car hidden by a date or locked by a requirement;
- `--cars` limits the cars; a decrypted input is written back decrypted;
  bad parts, lock types and car ids are refused.
It does not show a car in the game; only a test in game does.

Usage: python3 tools/tests/rr3_car_unlocks_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "vehicles/data")  # #1350: every game/ file it reads
import csv
import glob
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_car_unlocks as U  # noqa: E402
import rr3_nct  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_car_unlocks.py")
DATA = os.path.join(HERE, "..", "..", "game", "vehicles", "data")
INDEX = os.path.join(HERE, "..", "..", "tables", "car-index.csv")
NOW = "2026-11-10"
NOW_TS = 1762732800
WRC = {572, 587, 589}


def run(*args, ok=True):
    p = subprocess.run([sys.executable, TOOL, "--now", NOW, *args], capture_output=True, text=True)
    if ok and p.returncode:
        raise AssertionError(f"{args}: {p.stderr}")
    if not ok:
        assert p.returncode, f"{args} should fail"
    return p.stdout


def written(out):
    return {os.path.basename(p): p for p in glob.glob(os.path.join(out, "vehicles", "data", "*"))}


def main():
    lib = rr3_nct.read_lib(U.LIB)
    cars, _ = U.load_dir(DATA, U.LIB)
    by_name = {c.name: c for c in cars}
    by_id = {c.c["id"]: c for c in cars}
    index = {int(r["car_id"]) for r in csv.DictReader(open(INDEX))}
    assert len(cars) == 540 and set(by_id) == index, "car ids differ from car-index.csv"

    states = {i: U.state(c.c, NOW_TS) for i, c in by_id.items()}
    dated = [i for i, c in by_id.items() if c.c["avail"] or c.c["expire"] or c.c["reveal"]]
    assert len(dated) == 56
    assert sum(s == "sale expired" for s in states.values()) == 51
    assert {i for i, s in states.items() if s == "not revealed yet"} == WRC
    assert {i for i, s in states.items() if s == "open (date passed)"} == {300, 586}
    assert not any(c.c["avail"] == -1 for c in cars)
    hidden = {i for i, s in states.items() if s not in ("open", "open (date passed)")}
    assert len(hidden) == 54
    locked = {i for i, c in by_id.items() if U.clears(c.c["requirement"], U.LOCK_TYPES)}
    assert len(locked) == 320
    assert U.clears("ROUND:2022_ROUND_02;QUEST:X^GAMETEXT_Y", U.LOCK_TYPES)
    assert not U.clears("ROUND:2022_ROUND_02;QUEST:X^GAMETEXT_Y", ["ROUND"])
    assert not U.clears("NOTLOCKED:^GAMETEXT_Y", U.LOCK_TYPES)
    assert not U.clears("", U.LOCK_TYPES)

    tmp = tempfile.mkdtemp()
    try:
        # dates only
        out = os.path.join(tmp, "dates")
        run("patch", DATA, out, "--parts", "dates")
        w = written(out)
        assert {by_name[n].c["id"] for n in w} == hidden, "dates: wrong car set"
        for n, p in w.items():
            car = by_name[n]
            new = rr3_nct.crypt(open(p, "rb").read(), lib)
            old = car.data
            assert len(new) == len(old)
            diff = [i for i in range(len(old)) if old[i] != new[i]]
            spans = [car.c[k + "_at"] for k in ("avail", "expire", "reveal")]
            assert all(any(s <= i < s + 8 for s in spans) for i in diff), f"{n}: bytes outside the dates"
            c = U.parse(new)
            assert U.state(c, NOW_TS) in ("open", "open (date passed)"), n
            assert c["expire"] == 0 and c["reveal"] <= NOW_TS and c["requirement"] == car.c["requirement"]

        # locks only, every type
        out = os.path.join(tmp, "locks")
        run("patch", DATA, out, "--parts", "locks")
        w = written(out)
        assert {by_name[n].c["id"] for n in w} == locked
        for n, p in w.items():
            car = by_name[n]
            new = rr3_nct.crypt(open(p, "rb").read(), lib)
            at, req = car.c["req_at"], car.c["requirement"].encode("latin1")
            assert new == car.data[:at] + b"\0\0\0\0" + car.data[at + 4 + len(req):], f"{n}: not only the string"
            c = U.parse(new)
            assert c["requirement"] == "" and (c["avail"], c["expire"], c["reveal"]) == \
                (car.c["avail"], car.c["expire"], car.c["reveal"])

        # locks, two types only
        out = os.path.join(tmp, "some")
        run("patch", DATA, out, "--parts", "locks", "--lock-types", "PRIZEONLY,GAUNTLET")
        ids = {by_name[n].c["id"] for n in written(out)}
        want = {i for i, c in by_id.items() if U.clears(c.c["requirement"], ["PRIZEONLY", "GAUNTLET"])}
        assert ids == want and len(ids) == 20

        # default: both parts, over the originals nothing is hidden or locked
        out = os.path.join(tmp, "all")
        assert "wrote 326 car file(s)" in run("patch", DATA, out)
        merged = os.path.join(tmp, "merged")
        shutil.copytree(DATA, merged)
        for n, p in written(out).items():
            shutil.copy(p, os.path.join(merged, n))
        assert "hidden by a date: 0; with a locking requirement: 0" in run("check", merged)

        # --cars, decrypted input
        out = os.path.join(tmp, "one")
        run("patch", DATA, out, "--cars", "572,2")
        assert [by_name[n].c["id"] for n in written(out)] == [572]
        dec = os.path.join(tmp, "dec")
        os.makedirs(dec)
        car = by_id[188]
        with open(os.path.join(dec, car.name[:-4]), "wb") as f:
            f.write(car.data)
        out = os.path.join(tmp, "decout")
        run("patch", dec, out)
        (p,) = written(out).values()
        assert p.endswith(".bin") and U.parse(open(p, "rb").read())["expire"] == 0

        # refusals
        run("patch", DATA, os.path.join(tmp, "x"), "--parts", "price", ok=False)
        run("patch", DATA, os.path.join(tmp, "x"), "--lock-types", "NOTLOCKED", ok=False)
        run("patch", DATA, os.path.join(tmp, "x"), "--cars", "9999", ok=False)
    finally:
        shutil.rmtree(tmp)
    print("rr3_car_unlocks_test: OK (540 cars, 54 dated, 320 locked, 326 written)")


if __name__ == "__main__":
    main()
