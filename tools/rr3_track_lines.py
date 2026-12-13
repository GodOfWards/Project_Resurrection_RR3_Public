#!/usr/bin/env python3
"""Track lines from the track files: tables/track-lines.csv (issue #1565).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Every layout's `.depot/Tracks/<Folder>/<sub>/<folder>.spline` holds one
point per track node (the replay's `n`) with the road edges
(analysis/omp-replays.md section 9). This tool range-reads the 60
`.spline` files from devel's asset zip (reusing rr3_track_grid's Source
and central_directory) and writes one row per node of `start_spline`:

  layout, node, x, y, left_x, left_y, right_x, right_y

in replay decimetres (spline units are 1/16 m: dm = spline x 10/16,
rounded half away from zero, no flip). The edges are points: the node
moved square to its direction of travel by the edge offset (+ = right).
A track id finds its layout in tables/track-names.csv (column `layout`).

.spline (little-endian): u16 0xffff, u16 version (10), u32 length +
md5 hex text, u16 spline count, then per spline: u32 length + name, u16
point count, 26 bytes per point (i32 x, y, z; i16 direction, left edge,
right edge, left limit, right limit; u32 distance in 1/256 m). Sections
are read by their counts; bytes after the last one are ignored.

  build [--src ZIP] [--names CSV] [--out CSV]
                    write the table (default tables/track-lines.csv)
  check [--src ZIP] [--names CSV] [--table CSV]
                    rebuild in memory and compare with the table; exit 1
                    on any difference or unmatched layout
  layouts [--src ZIP] [--names CSV]
                    layout -> zip path, node count, and every layout or
                    .spline that does not match
  fetch [SRC] OUT   extract every .spline of the zip into folder OUT
                    (as <layout>.spline)
  show FILE         header, sections and the first nodes of one .spline

ZIP is an https URL (byte ranges) or a local file; default devel's Mali
zip (rr3_track_grid.SOURCE_ZIP).

v1 (2026-12-09): build, check, layouts, fetch, show.
"""
import argparse
import csv
import math
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rr3_track_grid import SOURCE_ZIP, Source, central_directory  # noqa: E402

VERSION = "1"
REPO = os.path.dirname(HERE)
DEFAULT_NAMES = os.path.join(REPO, "tables", "track-names.csv")
DEFAULT_TABLE = os.path.join(REPO, "tables", "track-lines.csv")
HEADER = ["layout", "node", "x", "y", "left_x", "left_y", "right_x", "right_y"]

SPLINE_VERSION = 10
NODE_SPLINE = "start_spline"
POINT = struct.Struct("<iiihhhhhI")         # 26 bytes
# Layout folder -> zip folder, where the names differ by more than case
# (checked against the zip listing, 2026-12-09).
ALIASES = {
    "catalunya": "Circuit_de_Catalunya",
    "dubai": "Dubai_Autodrome",
    "hatch": "Brands_Hatch",
    "seca": "Laguna_Seca",
}
# Layouts in track-names.csv that are not race tracks and have no .spline.
NO_SPLINE = {"garage", "renderscene-rs", "tutorial"}


# ---------------------------------------------------------------- .spline

def parse_spline(data):
    """{"version", "md5", "splines": {name: [point tuple]}, "order": [names],
    "end": offset after the last section}. A point is (x, y, z, dir, left,
    right, left_limit, right_limit, dist)."""
    def need(p, n, what):
        if p + n > len(data):
            raise ValueError(f"truncated {what} at {p}")

    need(0, 8, "header")
    magic, version, mlen = struct.unpack_from("<HHI", data, 0)
    if magic != 0xFFFF:
        raise ValueError(f"not a .spline (magic {magic:#06x})")
    if version != SPLINE_VERSION:
        raise ValueError(f"version {version}, expected {SPLINE_VERSION}")
    p = 8
    need(p, mlen + 2, "md5")
    md5 = data[p:p + mlen].decode("ascii", "replace")
    p += mlen
    count, = struct.unpack_from("<H", data, p)
    p += 2
    splines, order = {}, []
    for _ in range(count):
        need(p, 4, "name length")
        nlen, = struct.unpack_from("<I", data, p)
        p += 4
        need(p, nlen + 2, "name")
        name = data[p:p + nlen].decode("ascii", "replace")
        p += nlen
        n, = struct.unpack_from("<H", data, p)
        p += 2
        need(p, n * POINT.size, f"{name} points")
        splines[name] = [POINT.unpack_from(data, p + i * POINT.size) for i in range(n)]
        order.append(name)
        p += n * POINT.size
    if NODE_SPLINE not in splines:
        raise ValueError(f"no {NODE_SPLINE} (sections: {', '.join(order)})")
    return {"version": version, "md5": md5, "splines": splines, "order": order, "end": p}


def to_dm(v):
    """Spline units (1/16 m) -> replay dm, rounded half away from zero."""
    d = v * 10 / 16
    return int(math.floor(d + 0.5)) if d >= 0 else -int(math.floor(-d + 0.5))


def node_row(pt):
    """(x, y, left_x, left_y, right_x, right_y) in dm of one point. Travel
    angle = 180 deg - dir x 360/65536 from +x toward +y; right of travel
    is clockwise: (sin a, -cos a)."""
    x, y, _z, d, left, right = pt[:6]
    a = math.radians(180.0 - d * 360.0 / 65536.0)
    rx, ry = math.sin(a), -math.cos(a)
    return (to_dm(x), to_dm(y),
            to_dm(x + left * rx), to_dm(y + left * ry),
            to_dm(x + right * rx), to_dm(y + right * ry))


def line_rows(layout, parsed):
    """Table rows of one layout: [layout, node, x, y, lx, ly, rx, ry]."""
    return [[layout, i, *node_row(pt)] for i, pt in enumerate(parsed["splines"][NODE_SPLINE])]


# ---------------------------------------------------------------- mapping

def table_layouts(names_csv):
    """Sorted distinct layouts of track-names.csv."""
    with open(names_csv, newline="") as f:
        return sorted({r["layout"] for r in csv.DictReader(f) if r.get("layout")})


def spline_key(path):
    """(folder lower, sub lower) of a Tracks/<F>/<sub>/<f>.spline path whose
    file name is its folder's, else None."""
    parts = path.split("/")
    if len(parts) < 4 or parts[-4] != "Tracks" or not parts[-1].endswith(".spline"):
        return None
    folder, sub, fn = parts[-3], parts[-2], parts[-1][:-len(".spline")]
    return folder.lower(), sub.lower(), fn.lower()


def match(layouts, entries):
    """({layout: entry}, [layouts with no spline], [spline paths with no
    layout]). A layout <folder>-<sub> matches Tracks/<Folder>/<sub>/<folder>.spline
    (case-insensitive folder, ALIASES for four); NO_SPLINE layouts are
    skipped. Nothing is guessed: no match is reported, two are refused."""
    by_key = {}
    for e in entries:
        k = spline_key(e[0])
        if k:
            by_key.setdefault(k[:2], []).append((k[2], e))
    found, missing, used = {}, [], set()
    for lay in layouts:
        if lay in NO_SPLINE:
            continue
        folder, sep, sub = lay.partition("-")
        if not sep:
            missing.append(lay)
            continue
        cands = [e for fn, e in by_key.get((ALIASES.get(folder, folder).lower(), sub), [])
                 if fn == folder]
        if len(cands) != 1:
            if len(cands) > 1:
                raise ValueError(f"{lay}: {len(cands)} .spline files match")
            missing.append(lay)
            continue
        found[lay] = cands[0]
        used.add(cands[0][0])
    extra = sorted(e[0] for e in entries if spline_key(e[0]) and e[0] not in used)
    return found, missing, extra


# ---------------------------------------------------------------- zip

def read_entry(src, entry):
    """Bytes of one zip entry (stored or deflated), CRC checked."""
    name, method, crc, csize, usize, off = entry
    head = src.read(off, min(src.size, off + 30)) if src.size else src.read(off, off + 30)
    if head[:4] != b"PK\x03\x04":
        raise ValueError(f"{name}: no local header at {off}")
    nlen, xlen = struct.unpack_from("<HH", head, 26)
    start = off + 30 + nlen + xlen
    raw = src.read(start, start + csize)
    if method == 8:
        data = zlib.decompress(raw, -15)
    elif method == 0:
        data = raw
    else:
        raise ValueError(f"{name}: compression method {method}")
    if len(data) != usize or zlib.crc32(data) != crc:
        raise ValueError(f"{name}: size or CRC mismatch")
    return data


def load(src_name, names_csv):
    """(src, {layout: entry}, missing, extra) for a zip and track-names.csv."""
    src = Source(src_name)
    entries = [e for e in central_directory(src) if e[0].endswith(".spline")]
    if not entries:
        raise ValueError("no .spline files in the zip")
    found, missing, extra = match(table_layouts(names_csv), entries)
    return src, found, missing, extra


def build_rows(src, found, log=None):
    """All table rows, layouts sorted, nodes in order."""
    rows = []
    for lay in sorted(found):
        parsed = parse_spline(read_entry(src, found[lay]))
        r = line_rows(lay, parsed)
        if log:
            log(f"{lay:26} {len(r):5} nodes  {', '.join(parsed['order'])}")
        rows.extend(r)
    return rows


def write_table(rows, out):
    with open(out, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(rows)


def read_table(path):
    with open(path, newline="") as f:
        r = csv.reader(f)
        head = next(r, None)
        return head, [[row[0]] + [int(v) for v in row[1:]] for row in r]


def compare(want, head, have):
    """Lines describing the differences between built rows and a table."""
    out = []
    if head != HEADER:
        out.append(f"header {head}, expected {HEADER}")
    want_l = {}
    for r in want:
        want_l.setdefault(r[0], []).append(r)
    have_l = {}
    for r in have:
        have_l.setdefault(r[0], []).append(r)
    for lay in sorted(set(want_l) | set(have_l)):
        a, b = want_l.get(lay, []), have_l.get(lay, [])
        if not b:
            out.append(f"{lay}: missing from the table")
        elif not a:
            out.append(f"{lay}: in the table, not in the zip")
        elif len(a) != len(b):
            out.append(f"{lay}: {len(b)} nodes in the table, {len(a)} in the zip")
        else:
            bad = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
            if bad:
                out.append(f"{lay}: {len(bad)} rows differ (first node {a[bad[0]][1]})")
    return out


def report(missing, extra):
    for lay in missing:
        print(f"no .spline for layout {lay}")
    for path in extra:
        print(f".spline with no layout: {path}")


# ---------------------------------------------------------------- cli

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build", help="write tables/track-lines.csv")
    p.add_argument("--src", default=SOURCE_ZIP)
    p.add_argument("--names", default=DEFAULT_NAMES)
    p.add_argument("--out", default=DEFAULT_TABLE)
    p = sub.add_parser("check", help="compare the table with the zip")
    p.add_argument("--src", default=SOURCE_ZIP)
    p.add_argument("--names", default=DEFAULT_NAMES)
    p.add_argument("--table", default=DEFAULT_TABLE)
    p = sub.add_parser("layouts", help="layout -> .spline mapping")
    p.add_argument("--src", default=SOURCE_ZIP)
    p.add_argument("--names", default=DEFAULT_NAMES)
    p = sub.add_parser("fetch", help="extract every .spline into a folder")
    p.add_argument("src", nargs="?", default=SOURCE_ZIP)
    p.add_argument("out")
    p.add_argument("--names", default=DEFAULT_NAMES)
    p = sub.add_parser("show", help="one .spline file")
    p.add_argument("file")
    p.add_argument("--nodes", type=int, default=5)
    a = ap.parse_args(argv)

    if a.cmd == "show":
        with open(a.file, "rb") as f:
            data = f.read()
        parsed = parse_spline(data)
        print(f"version {parsed['version']}  md5 {parsed['md5']}  "
              f"{len(data)} bytes, sections end at {parsed['end']}")
        for name in parsed["order"]:
            print(f"  {name:14} {len(parsed['splines'][name]):5} points")
        for r in line_rows("", parsed)[:a.nodes]:
            print("  node {:4}  ({}, {})  left ({}, {})  right ({}, {})".format(*r[1:]))
        return 0

    src, found, missing, extra = load(a.src, a.names)
    if a.cmd == "layouts":
        for lay in sorted(found):
            print(f"{lay:26} {found[lay][0].split('/.depot/', 1)[-1]}")
        print(f"{len(found)} layouts matched")
        report(missing, extra)
        return 1 if missing or extra else 0
    if a.cmd == "fetch":
        os.makedirs(a.out, exist_ok=True)
        for lay in sorted(found):
            with open(os.path.join(a.out, lay + ".spline"), "wb") as f:
                f.write(read_entry(src, found[lay]))
        print(f"{len(found)} .spline files in {a.out}")
        report(missing, extra)
        return 1 if missing or extra else 0

    rows = build_rows(src, found, log=print if a.cmd == "build" else None)
    if a.cmd == "build":
        write_table(rows, a.out)
        print(f"wrote {a.out}: {len(found)} layouts, {len(rows)} nodes, "
              f"{os.path.getsize(a.out)} bytes")
        report(missing, extra)
        return 1 if missing or extra else 0
    # check
    head, have = read_table(a.table)
    diffs = compare(rows, head, have)
    for d in diffs:
        print(d)
    report(missing, extra)
    bad = bool(diffs or missing or extra)
    print(("DIFFERENT" if bad else "ok") + f": {len(found)} layouts, {len(rows)} nodes")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
