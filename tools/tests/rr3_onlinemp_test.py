#!/usr/bin/env python3
"""Checks tools/rr3_onlinemp.py v2 (issues #383, #1270) on the phone's real
game/data/onlinemp.dat.nct (md5 2ff21644...; 395 groups):
- parse + build gives the decrypted file back byte for byte;
- `apply` with tools/rr3-omp-groups.json adds PRR_L3_HYPERCAR (559, 563,
  567, 570, 605), PRR_NASCAR_NEXTGEN (524, 525, 526, 556, 557, 558) and
  PRR_L1_MODERN_MUSCLE (9, 273, 7; #705) and PRR_NASCAR_NEXTGEN_2023
  (556, 557, 558; #822) and PRR_MC_GT4_LMP3 (603, 598, 336, 333, 334, 337,
  335, 369; #327, the M4 GT4 added 2026-12-06) and PRR_LMP3 (603, 598; #1212) and the #1270 classes
  PRR_GT3_2018_19, PRR_GT4_2018_19, PRR_GTE_2016_18, PRR_LMP2 (569 alone),
  PRR_LMDH and the spare PRR_DPI_LMP2_2017_18 and PRR_GT3_2018_22 (319,
  321, 376, 377, 483; #1270 decision 5 update, 2026-12-06: the GT3 class
  now; PRR_GT3_2018_19 stays for phones and saved rooms) and the #1024
  rotation groups PRR_CLASSICS_67_92, PRR_CLASSICS_70S and PRR_F1_2020
  after EA's 395 groups;
  EA's groups and the settings block are unchanged; the file grows by exactly the new groups' bytes; the
  output is encrypted like the input; a second `apply` gives the same
  file; rr3_cc_server.py's omp_groups() reads it and load_schedule()
  accepts a schedule naming the group with an EA `ios_cars` group, and
  refuses it with no iOS group or a PRR_ one (CC v5.66);
- `add` replaces one of ours, `remove` drops it, `apply` drops ours that
  are no longer in the groups file;
- v2: a one-car group is accepted (add, apply) and read back by CC;
- refused: an EA key, a key without PRR_, a car id not in car-index.csv,
  0 or 21 cars, a car twice, removing a group that isn't ours, a file
  that isn't onlinemp.dat;
- a decrypted input is written back decrypted;
- `list` marks our groups.
It does not show that the game loads the file; only #383's test in game does.

Usage: python3 tools/tests/rr3_onlinemp_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("data/onlinemp.dat.nct")
import contextlib
import hashlib
import io
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_onlinemp as om  # noqa: E402

REAL = os.path.join(HERE, "..", "..", "game", "data", "onlinemp.dat.nct")
HYPER = [559, 563, 567, 570, 605]
NASCAR = [524, 525, 526, 556, 557, 558]
MUSCLE = [9, 273, 7]
NASCAR_2023 = [556, 557, 558]
MC_GT4_LMP3 = [603, 598, 336, 333, 334, 337, 335, 369]    # #327: M4 GT4 (369) added (Tom, 2026-12-06)
# #1270 classes (Tom, 2026-11-30): loan car first; stock PR spread <= 0.5 except LMDh (1.18) and GT3_22 (1.65)
GT3 = [319, 320, 321, 322, 376, 377, 414]          # shipped 2026-12-01; kept, no longer the GT3 class
# decision 5 update (Tom, 2026-12-06): five cars picked by AI lap times (#1433); stock PR
# spread 1.65, an exception to the 0.5 rule like LMDh
GT3_22 = [319, 321, 376, 377, 483]
GT4 = [334, 336, 333, 337, 369, 335]
GTE = [251, 214, 215, 265, 299]
LMP2 = [569]
LMDH = [567, 563, 559]
DPI_LMP2 = [323, 324, 325, 569]
# #1024 rotation groups (Tom, 2026-11-23): stock PR spread <= 0.5, loan car first
CLASSICS_67_92 = [125, 119, 122, 289, 468]
CLASSICS_70S = [126, 247, 255, 532, 124, 305]
F1_2020 = list(range(396, 406))
OURS = [("PRR_L3_HYPERCAR", HYPER), ("PRR_NASCAR_NEXTGEN", NASCAR), ("PRR_L1_MODERN_MUSCLE", MUSCLE),
        ("PRR_NASCAR_NEXTGEN_2023", NASCAR_2023), ("PRR_MC_GT4_LMP3", MC_GT4_LMP3), ("PRR_LMP3", [603, 598]),
        ("PRR_GT3_2018_19", GT3), ("PRR_GT4_2018_19", GT4), ("PRR_GTE_2016_18", GTE), ("PRR_LMP2", LMP2),
        ("PRR_LMDH", LMDH), ("PRR_DPI_LMP2_2017_18", DPI_LMP2), ("PRR_GT3_2018_22", GT3_22),
        ("PRR_CLASSICS_67_92", CLASSICS_67_92), ("PRR_CLASSICS_70S", CLASSICS_70S), ("PRR_F1_2020", F1_2020)]


def run(*args):
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(err):
        rc = om.main(list(args))
    return rc, out.getvalue(), err.getvalue()


def main():
    raw = open(REAL, "rb").read()
    assert hashlib.md5(raw).hexdigest().startswith("2ff21644"), "not the phone's onlinemp.dat.nct"
    d, enc = om.load(REAL)
    assert enc and d[:4] == b"RRCE"
    version, groups, tail = om.parse(d)
    assert version == 5 and len(groups) == 395 and tail[:4] == struct.pack("<I", 25), (version, len(groups))
    assert om.build(version, groups, tail) == d, "round trip changed the file"

    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "onlinemp.dat.nct")
        rc, msg, err = run("apply", REAL, out)
        assert rc == 0 and "PRR_L3_HYPERCAR" in msg and "PRR_NASCAR_NEXTGEN" in msg and "PRR_L1_MODERN_MUSCLE" in msg and "encrypted" in msg, (rc, msg, err)
        d2, enc2 = om.load(out)
        assert enc2
        v2, g2, tail2 = om.parse(d2)
        assert g2[:395] == groups and g2[395:] == OURS and len(g2) == 395 + len(OURS)
        assert tail2 == tail
        assert len(d2) == len(d) + sum(4 + len(k) + 4 + 4 * len(c) for k, c in OURS)
        again = os.path.join(t, "again.nct")
        assert run("apply", out, again)[0] == 0 and open(again, "rb").read() == open(out, "rb").read()

        plain = os.path.join(t, "onlinemp.dat")
        open(plain, "wb").write(d2)
        assert server.omp_groups(plain)["PRR_L3_HYPERCAR"] == HYPER
        assert server.omp_groups(plain)["PRR_NASCAR_NEXTGEN"] == NASCAR
        assert server.omp_groups(plain)["PRR_LMP2"] == LMP2          # v2: one car (#1270)
        assert {k: server.omp_groups(plain)[k] for k, _ in OURS} == dict(OURS)
        # a PRR_ week needs an EA group for iPhones (CC v5.66, #383)
        sched = dict(json.load(open(os.path.join(HERE, "..", "rr3-omp-schedule.example.json"))),
                     leagues=["OMP_V1130_TOURNAMENT_002", "PRR_NASCAR_NEXTGEN", "PRR_L3_HYPERCAR"],
                     ios_cars="OMP_V1130_TOURNAMENT_002")
        sp = os.path.join(t, "s.json")
        json.dump(sched, open(sp, "w"))
        cfg = server.load_schedule(sp, server.omp_groups(plain))
        assert cfg["leagues"][1:] == ["PRR_NASCAR_NEXTGEN", "PRR_L3_HYPERCAR"]
        for ios, why in (({}, "needs ios_cars or ios_leagues"),
                         ({"ios_cars": "PRR_L3_HYPERCAR"}, "iPhones don't have")):
            bad_s = {k: v for k, v in sched.items() if k != "ios_cars"}
            bad_s.update(ios)
            json.dump(bad_s, open(sp, "w"))
            try:
                server.load_schedule(sp, server.omp_groups(plain))
                raise AssertionError(f"PRR_ week accepted with {ios}")
            except ValueError as e:
                assert why in str(e), e

        # add (replace), remove, apply drops stale ones
        x = os.path.join(t, "x.nct")
        assert run("add", out, x, "--group", "PRR_TEST", "--cars", "559,563")[0] == 0
        assert run("add", x, x, "--group", "PRR_TEST", "--cars", "567,570,605")[0] == 0
        g = dict(om.parse(om.load(x)[0])[1])
        assert g["PRR_TEST"] == [567, 570, 605] and g["PRR_L3_HYPERCAR"] == HYPER and len(g) == 395 + len(OURS) + 1
        assert run("remove", x, x, "--group", "PRR_TEST")[0] == 0
        assert "PRR_TEST" not in dict(om.parse(om.load(x)[0])[1])
        assert run("add", out, x, "--group", "PRR_ONE", "--cars", "569")[0] == 0     # v2: 1 car
        assert dict(om.parse(om.load(x)[0])[1])["PRR_ONE"] == [569]
        assert run("add", out, x, "--group", "PRR_OLD", "--cars", "559,563")[0] == 0
        assert run("apply", x, x)[0] == 0
        assert [k for k, _ in om.parse(om.load(x)[0])[1] if k.startswith("PRR_")] == [k for k, _ in OURS]

        # refusals; nothing written
        bad = os.path.join(t, "bad.nct")
        for args, why in ((("add", REAL, bad, "--group", "LEAGUE_A_GTE_2016", "--cars", "559,563"), "EA's group"),
                          (("add", REAL, bad, "--group", "MY_GROUP", "--cars", "559,563"), "PRR_"),
                          (("add", REAL, bad, "--group", "PRR_X", "--cars", "559,99999"), "not in tables"),
                          (("add", REAL, bad, "--group", "PRR_X", "--cars", ","), "1-20"),
                          (("add", REAL, bad, "--group", "PRR_X", "--cars", ",".join(["559"] * 21)), "1-20"),
                          (("add", REAL, bad, "--group", "PRR_X", "--cars", "559,559"), "twice"),
                          (("add", REAL, bad, "--group", "PRR_X Y", "--cars", "559,563"), "PRR_"),
                          (("remove", REAL, bad, "--group", "PRR_L3_HYPERCAR"), "not one of our"),
                          (("remove", REAL, bad, "--group", "OMP_GT4"), "not one of our")):
            rc, _o, err = run(*args)
            assert rc == 1 and why in err and not os.path.exists(bad), (args, rc, err)
        junk = os.path.join(t, "junk.nct")
        open(junk, "wb").write(b"\x00" * 64)
        rc, _o, err = run("list", junk)
        assert rc == 1 and "not onlinemp.dat" in err, err
        try:
            om.set_groups(groups, {"OMP_GT4": [559, 563]}, om.car_names())
            raise AssertionError("EA's key accepted")
        except ValueError as e:
            assert "PRR_" in str(e) or "EA's" in str(e), e

        # decrypted in, decrypted out
        pin = os.path.join(t, "plain_in.dat")
        open(pin, "wb").write(d)
        pout = os.path.join(t, "plain_out.dat")
        rc, msg, _e = run("apply", pin, pout)
        assert rc == 0 and "decrypted" in msg and open(pout, "rb").read() == d2

        rc, msg, err = run("list", out)
        assert rc == 0 and "PRR_L3_HYPERCAR (ours): 559 2023 Porsche 963 LMDH" in msg and f"{len(OURS)} ours" in err
        assert "PRR_NASCAR_NEXTGEN (ours): 524 2022 Ford Mustang NASCAR" in msg
        assert "PRR_L1_MODERN_MUSCLE (ours): 9 2010 Ford Shelby GT500, 273 2017 Chevrolet Camaro SS, 7 2013 Chevrolet Camaro ZL1" in msg
        assert ("PRR_NASCAR_NEXTGEN_2023 (ours): 556 2023 Ford Mustang NASCAR, 557 2023 Toyota Camry NASCAR, "
                "558 2023 Chevrolet Camaro ZL1 NASCAR") in msg      # #822
        assert ("PRR_MC_GT4_LMP3 (ours): 603 2020 Ligier JS P320, 598 2020 Duqueine D08 LMP3, "
                "336 2018 Mercedes AMG GT4, 333 2019 Porsche 718 Cayman GT4 Clubsport, 334 2019 Aston Martin Vantage GT4, "
                "337 2018 Audi R8 LMS GT4, 335 2018 Chevrolet Camaro GT4R, 369 2018 BMW M4 GT4\n") in msg      # #327
        assert "PRR_LMP3 (ours): 603 2020 Ligier JS P320, 598 2020 Duqueine D08 LMP3" in msg       # #1212
        assert "PRR_LMP2 (ours): 569 2017 Oreca 07 LMP2\n" in msg                                 # #1270
        assert ("PRR_GT4_2018_19 (ours): 334 2019 Aston Martin Vantage GT4, 336 2018 Mercedes AMG GT4, "
                "333 2019 Porsche 718 Cayman GT4 Clubsport, 337 2018 Audi R8 LMS GT4, 369 2018 BMW M4 GT4, "
                "335 2018 Chevrolet Camaro GT4R") in msg
        assert "PRR_LMDH (ours): 567 2023 Acura ARX-06, 563 2023 BMW M Hybrid V8, 559 2023 Porsche 963 LMDH" in msg
        assert ("PRR_GT3_2018_22 (ours): 319 2018 Lamborghini Huracan GT3, 321 2018 Ferrari 488 GT3, "
                "376 2019 Porsche 911 GT3 R, 377 2019 McLaren 720S GT3, 483 2022 BMW M4 GT3") in msg   # #1270 dec. 5
        assert ("PRR_CLASSICS_67_92 (ours): 125 1972 Porsche 911 Carrera RS 2.7, 119 1967 Chevrolet Camaro SS, "
                "122 1967 Shelby Cobra GT500, 289 1990 Mercedes 190E 2.5-16 Evolution II, 468 1992 BMW M3 E30\n") in msg   # #1024
        assert "PRR_CLASSICS_70S (ours): 126 1974 Porsche 911 Targa, " in msg and ", 305 1969 Nissan 240Z (S30)\n" in msg
        assert "PRR_F1_2020 (ours): 396 2020 Formula 1 R.S. 20 (Renault), " in msg and "405 2020 Formula 1 FW43 (Williams)\n" in msg
    print("ok")


if __name__ == "__main__":
    main()
