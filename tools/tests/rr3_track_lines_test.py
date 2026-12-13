#!/usr/bin/env python3
"""Checks tools/rr3_track_lines.py v1 (issue #1565 part 2), with no game
data and no network (hand-made .spline files and a local zip):
- parse_spline reads the header, every section by its count, with and
  without nascar_spline, and stops before trailing padding (zeros or
  junk); refuses a wrong magic, a version other than 10, a missing
  start_spline and a truncated file;
- to_dm: spline x 10/16, rounded half away from zero, no flip;
- node_row: edge points square to travel, + = right (clockwise), for
  travel along +x, -x, +y and a diagonal;
- match: <folder>-<sub> -> Tracks/<Folder>/<sub>/<folder>.spline, case
  folded, the four aliases, garage/renderscene-rs/tutorial skipped, any
  layout or .spline that does not match reported;
- build / check from a local zip: the table is written, check passes on
  it and fails (exit 1) on a changed value, a missing layout and an
  unmatched layout.
It does not check the real files; `check` against devel's zip does.

Usage: python3 tools/tests/rr3_track_lines_test.py
"""
import contextlib
import csv
import io
import os
import struct
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_track_lines as t  # noqa: E402

fails = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


def raises(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    return False


def pt(x, y, d=0, left=-80, right=80, dist=0):
    return struct.pack("<iiihhhhhI", x, y, -1, d, left, right, left - 16, right + 16, dist)


def spline(sections, version=10, magic=0xFFFF, pad_to=None, junk=False):
    md5 = b"0123456789abcdef0123456789abcdef"
    b = struct.pack("<HHI", magic, version, len(md5)) + md5 + struct.pack("<H", len(sections))
    for name, points in sections:
        b += struct.pack("<I", len(name)) + name.encode() + struct.pack("<H", len(points)) + b"".join(points)
    if pad_to:
        fill = bytes((i * 37 + 11) % 256 for i in range(pad_to - len(b))) if junk else b"\0" * (pad_to - len(b))
        b += fill
    return b


# a square loop: travel +x, +y, -x, -y (dir: angle = 180 - d*360/65536)
D_PX, D_PY, D_NX, D_NY = -32768, 16384, 0, -16384
START = [pt(0, 0, D_PX), pt(160, 0, D_PY), pt(160, 160, D_NX), pt(0, 160, D_NY)]
CENTRE = [pt(0, 0), pt(160, 160)]


def sections(nascar=True):
    s = [("centre_spline", CENTRE), ("start_spline", START), ("ai_spline", START)]
    return s + ([("nascar_spline", START)] if nascar else [])


# ---------------------------------------------------------------- parse

full = spline(sections(), pad_to=1024)
p = t.parse_spline(full)
check(p["version"] == 10 and p["md5"].startswith("0123"), "header: version 10 and md5 text")
check(p["order"] == ["centre_spline", "start_spline", "ai_spline", "nascar_spline"], "four sections in order")
check(len(p["splines"]["centre_spline"]) == 2 and len(p["splines"]["start_spline"]) == 4,
      "point counts per section (centre count differs from start)")
check(p["splines"]["start_spline"][1][:6] == (160, 0, -1, D_PY, -80, 80), "point fields")
check(p["end"] == len(spline(sections())), "sections end before the zero padding")

no_nascar = t.parse_spline(spline(sections(nascar=False), pad_to=1024))
check(no_nascar["order"] == ["centre_spline", "start_spline", "ai_spline"], "file without nascar_spline")
check(t.line_rows("a", no_nascar) == t.line_rows("a", p), "same node line with or without nascar_spline")

junk = t.parse_spline(spline(sections(nascar=False), pad_to=4096, junk=True))
check(t.line_rows("a", junk) == t.line_rows("a", p), "junk after the last section is ignored")

check(raises(t.parse_spline, spline(sections(), magic=0x1234)), "refuses a wrong magic")
check(raises(t.parse_spline, spline(sections(), version=11)), "refuses version 11")
check(raises(t.parse_spline, spline([("centre_spline", CENTRE), ("ai_spline", START)])), "refuses a file without start_spline")
check(raises(t.parse_spline, spline(sections())[:-5]), "refuses a truncated file")

# ---------------------------------------------------------------- dm

check([t.to_dm(v) for v in (16, 160, -16, 0, 1, -1, 4, -4, 12)] == [10, 100, -10, 0, 1, -1, 3, -3, 8],
      "to_dm: x 10/16, half away from zero (0.625 -> 1, 2.5 -> 3, 7.5 -> 8)")

# ---------------------------------------------------------------- edges

rows = t.line_rows("sq", p)
check(rows[0] == ["sq", 0, 0, 0, 0, 50, 0, -50], "travel +x: left edge at +y, right at -y")
check(rows[1] == ["sq", 1, 100, 0, 50, 0, 150, 0], "travel +y: left edge at -x, right at +x")
check(rows[2] == ["sq", 2, 100, 100, 100, 50, 100, 150], "travel -x: left edge at -y, right at +y")
check(rows[3] == ["sq", 3, 0, 100, 50, 100, -50, 100], "travel -y: left edge at +x, right at -x")
diag = t.node_row((0, 0, 0, 24576, -160, 320))       # 180 - 24576*360/65536 = 45 deg
check(diag == (0, 0, t.to_dm(-160 * 0.7071067811865476), t.to_dm(160 * 0.7071067811865476),
               t.to_dm(320 * 0.7071067811865476), t.to_dm(-320 * 0.7071067811865476)),
      "travel at 45 deg: unequal edges along the clockwise normal")

# ---------------------------------------------------------------- match

PFX = "com.ea.games.r3_row_mali/com.ea.games.r3_row/files/.depot/Tracks/"
paths = ["sebring/circuit/sebring.spline", "Bathurst/circuit/bathurst.spline",
         "Circuit_de_Catalunya/gp/catalunya.spline", "Dubai_Autodrome/oval/dubai.spline",
         "Brands_Hatch/indy/hatch.spline", "Laguna_Seca/circuit/seca.spline",
         "Spare/x/spare.spline"]
entries = [(PFX + q, 8, 0, 0, 0, 0) for q in paths]
layouts = ["sebring-circuit", "bathurst-circuit", "catalunya-gp", "dubai-oval", "hatch-indy",
           "seca-circuit", "garage", "renderscene-rs", "tutorial", "monza-circuit"]
found, missing, extra = t.match(layouts, entries)
check(sorted(found) == sorted(layouts[:6]), "case-folded folders and the four aliases match")
check(found["catalunya-gp"][0].endswith("Circuit_de_Catalunya/gp/catalunya.spline"), "catalunya -> Circuit_de_Catalunya")
check(missing == ["monza-circuit"], "a layout with no .spline is reported (garage etc. skipped)")
check(extra == [PFX + "Spare/x/spare.spline"], "a .spline with no layout is reported")
_, miss2, _ = t.match(["catalunya-gp"], [(PFX + "catalunya/gp/catalunya.spline", 8, 0, 0, 0, 0)])
check(miss2 == ["catalunya-gp"], "no guessing: catalunya does not match a folder the alias does not name")

# ---------------------------------------------------------------- build / check

def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = t.main(list(argv))
    return code, out.getvalue()


with tempfile.TemporaryDirectory() as tmp:
    zpath = os.path.join(tmp, "data.zip")
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr(PFX + "sebring/circuit/sebring.spline", full, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr(PFX + "Laguna_Seca/circuit/seca.spline",
                   spline(sections(nascar=False), pad_to=2048, junk=True), compress_type=zipfile.ZIP_STORED)
    names = os.path.join(tmp, "track-names.csv")
    with open(names, "w") as f:
        f.write("track_id,layout,time\n202,sebring-circuit,noon\n21,seca-circuit,noon\n3,garage,\n")
    table = os.path.join(tmp, "track-lines.csv")
    code, out = run("build", "--src", zpath, "--names", names, "--out", table)
    with open(table, newline="") as f:
        got = list(csv.reader(f))
    check(code == 0 and got[0] == t.HEADER and len(got) == 9, "build: header + 4 nodes x 2 layouts")
    check(got[1] == ["sebring-circuit", "0", "0", "0", "0", "50", "0", "-50"], "build: rows sorted by layout, dm values")
    code, out = run("check", "--src", zpath, "--names", names, "--table", table)
    check(code == 0 and "ok: 2 layouts, 8 nodes" in out, "check passes on the built table")

    got[3][4] = str(int(got[3][4]) + 1)
    bad = os.path.join(tmp, "bad.csv")
    with open(bad, "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(got)
    code, out = run("check", "--src", zpath, "--names", names, "--table", bad)
    check(code == 1 and "sebring-circuit: 1 rows differ (first node 2)" in out, "check fails on a changed value")

    with open(bad, "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([r for r in got if r[0] != "sebring-circuit"])
    code, out = run("check", "--src", zpath, "--names", names, "--table", bad)
    check(code == 1 and "sebring-circuit: missing from the table" in out, "check fails on a missing layout")

    with open(names, "a") as f:
        f.write("26,monza-circuit,noon\n")
    code, out = run("check", "--src", zpath, "--names", names, "--table", table)
    check(code == 1 and "no .spline for layout monza-circuit" in out, "check fails on an unmatched layout")

    code, out = run("fetch", zpath, os.path.join(tmp, "out"), "--names", names)
    check(sorted(os.listdir(os.path.join(tmp, "out"))) == ["sebring-circuit.spline", "seca-circuit.spline"]
          and open(os.path.join(tmp, "out", "sebring-circuit.spline"), "rb").read() == full,
          "fetch extracts each .spline as <layout>.spline")

print(f"\n{len(fails)} failed" if fails else "\nall ok")
sys.exit(1 if fails else 0)
