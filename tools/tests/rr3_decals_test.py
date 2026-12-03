#!/usr/bin/env python3
"""Checks tools/rr3_decals.py v1 on EA's real catalogue
(game/vehicles/data/custom.decals.nct, md5 c4082864...):
- EA's file parses to 229 records and writes back byte for byte;
- ours: EA's records unchanged except Russia (170: i3 1 -> 0), plus
  Colombia at 176 (Flags pack, EA's image path, before Turkey) and the
  new flags at 1000.. right after Romania (181), ids unique, every new
  record a copy of Austria's (155) with its own name and image path;
- --only keeps Colombia and Russia and limits the new flags;
- images: EA's DDS header byte for byte, 699,178 bytes unpacked, the
  three .dds.z names hold the same bytes, the .pvr.z the same pixels in a
  PVR v2 RGBA4444 header; a 3:2 flag fills rows 86..426 bottom-up as
  EA's Colombia does, rows outside are alpha 0; the chequered flag
  alternates;
- every new flag has a PNG in tools/flags/ with a row in SOURCES.csv
  (or is a racing flag drawn by the tool), and no PNG is unused;
- build gives the same bytes twice; check names EA's and ours;
- refused: an unknown --only flag.
It does not show what the game draws; only a test in game does.
Needs numpy and Pillow.

Usage: python3 tools/tests/rr3_decals_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "vehicles/data/custom.decals.nct")  # #1350: every game/ file it reads
import contextlib
import hashlib
import io
import os
import struct
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_decals as d  # noqa: E402

LIB = d.load_lib()
EA = d.load_ea(LIB)


def run(*args):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        try:
            rc = d.main(list(args))
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue()


def test_ea():
    version, recs = d.parse(EA)
    assert version == 11 and len(recs) == 229
    assert d.serialise(version, recs) == EA
    flags = [x for x in recs if x["packId"] == d.FLAGS_PACK_ID]
    assert len(flags) == 27, len(flags)
    assert [x["id"] for x in recs if x["i3"]] == [d.RUSSIA_ID]


def test_catalogue():
    keys = [k for k, _ in d.NEW_FLAGS]
    _, ea = d.parse(EA)
    _, ours = d.parse(d.our_catalogue(EA, keys))
    assert len(ours) == 229 + 1 + len(keys)
    ids = [x["id"] for x in ours]
    assert len(set(ids)) == len(ids)
    by = {x["id"]: x for x in ours}
    for x in ea:
        y = by[x["id"]]
        if x["id"] == d.RUSSIA_ID:
            assert y["i3"] == 0 and dict(y, i3=1) == x
        else:
            assert y == x, x["id"]
    col = by[d.COLOMBIA_ID]
    assert col["image"] == "vehicles/decals/flags/flag_colombia.pvr" and col["packId"] == 13
    assert ids.index(176) == ids.index(175) + 1 and ids.index(177) == ids.index(176) + 1
    start = ids.index(d.ROMANIA_ID) + 1
    assert ids[start:start + len(keys)] == list(range(1000, 1000 + len(keys)))
    tmpl = by[d.TEMPLATE_ID]
    for n, k in enumerate(keys):
        y = by[1000 + n]
        assert y["image"] == "vehicles/decals/flags/flag_%s.pvr" % k
        assert y["name"] == "GAMETEXT_CUSTOMISATION_VINYL_NAME_FLAG_" + k.upper()
        assert dict(y, id=tmpl["id"], name=tmpl["name"], image=tmpl["image"]) == tmpl
    _, few = d.parse(d.our_catalogue(EA, ["argentina", "racing_green"]))
    assert len(few) == 229 + 1 + 2 and {1000, 1001} <= {x["id"] for x in few}
    assert [x["i3"] for x in few if x["id"] == d.RUSSIA_ID] == [0]


def test_images():
    from PIL import Image
    img = Image.new("RGBA", (300, 200), (10, 200, 30, 255))
    files = d.flag_files(d.fit(img))
    dds = d.unz(files[".etc.dds.z"])
    assert files[".etc.dds.z"] == files[".atc.dds.z"] == files[".dxt.dds.z"]
    assert len(dds) == 699178 and dds[:128] == d.dds_header()
    # EA's header fields (flag_usa.etc.dds, Tom's phone 2026-11-23)
    assert struct.unpack_from("<7I", dds, 4) == (124, 135175, 512, 512, 0, 0, 10)
    assert struct.unpack_from("<2I4s5I", dds, 76) == (32, 65, b"\0\0\0\0", 16, 61440, 3840, 240, 15)
    assert struct.unpack_from("<I", dds, 108)[0] == 4198408
    pvr = d.unz(files[".ptc.pvr.z"])
    assert pvr[44:48] == b"PVR!" and pvr[52:] == dds[128:]
    a = np.frombuffer(dds, "<u2", 512 * 512, 128).reshape(512, 512)
    rows = np.where((a & 15).max(1) > 0)[0]
    assert (rows[0], rows[-1]) == (86, 426), rows[[0, -1]]
    assert ((a[:86] & 15) == 0).all() and ((a[427:] & 15) == 0).all()
    assert (d.decode_flag(files[".ptc.pvr.z"]) == d.decode_flag(files[".etc.dds.z"])).all()
    top = d.decode_flag(files[".etc.dds.z"])
    assert tuple(top[256, 256]) == (17, 204, 34, 255)         # 10,200,30 rounded to 4 bits (x17)
    ch = np.asarray(d.draw_racing("racing_chequered"))
    sq = 512 // 12
    assert ch[5, 5, 0] == 0 and ch[5, 5 + sq, 0] == 255


def test_sources():
    rows = {r["key"]: r for r in d.sources()}
    for k, _ in d.NEW_FLAGS:
        if k in d.RACING:
            continue
        assert k in rows, "no SOURCES.csv row for " + k
        assert os.path.exists(os.path.join(d.FLAG_DIR, k + ".png")), k
        assert rows[k]["source"].startswith("https://commons.wikimedia.org/"), k
        assert rows[k]["licence"], k
    pngs = {f[:-4] for f in os.listdir(d.FLAG_DIR) if f.endswith(".png")}
    assert pngs == {k for k, _ in d.NEW_FLAGS if k not in d.RACING}, pngs ^ {k for k, _ in d.NEW_FLAGS}


def test_build_and_check():
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        assert run("build", t1)[0] == 0 and run("build", t2)[0] == 0
        for root, _, files in os.walk(t1):
            for f in files:
                p1 = os.path.join(root, f)
                p2 = os.path.join(t2, os.path.relpath(p1, t1))
                assert open(p1, "rb").read() == open(p2, "rb").read(), f
        n = sum(len(fs) for _, _, fs in os.walk(os.path.join(t1, d.FLAG_PATH)))
        assert n == 4 * len(d.NEW_FLAGS), n
        rc, out = run("check", d.EA_DECALS, os.path.join(t1, d.DECALS_PATH))
        assert "EA's custom.decals.nct" in out and "ours, v1" in out, out
        rc, out = run("check", os.path.join(t1, d.FLAG_PATH, "flag_argentina.ptc.pvr.z"))
        assert "flag image" in out, out
    assert run("build", "/nonexistent-out", "--only", "atlantis")[0] != 0


def main():
    for t in (test_ea, test_catalogue, test_images, test_sources, test_build_and_check):
        t()
        print("ok", t.__name__)
    print("all ok")


if __name__ == "__main__":
    main()
