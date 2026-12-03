#!/usr/bin/env python3
"""Checks tools/rr3_track_grid.py v1 (issue #1112):
- parse_evt reads a built .evt (pair counts, keys and values, 6 floats
  per location) and refuses a truncated one;
- summary: spots, seats (places 1..n all present), gaps, duplicates;
- fetch from a local zip (deflated and stored entries, a zip64 central
  directory) extracts only gamemodes/*.evt with the right bytes, and
  refuses a zip without any or with a bad CRC;
- over HTTP (a fake server): the size comes from a 1-byte range, a
  range answered with 200 is tried again and never read, and after
  RETRIES + 1 such answers the fetch is refused;
- track_layouts takes <layout>[-<time>]-<id>.bin.nct names;
- census: per track id from the plain <layout>.evt, a layout without a
  file has no count; --csv writes the table;
- on the real files in game/gamemodes/ (Mali zip, 2026-11-25): Spa 22
  seats, Bathurst 44, Daytona Speedway 43, Brands Hatch Indy 22, every
  _mp.evt 4 (split screen), every race track in
  analysis/track-music.csv has a plain .evt with no gaps, and
  tables/track-grid-spots.csv matches the census.
It does not show how the game places cars; only a test in game does.

Usage: python3 tools/tests/rr3_track_grid_test.py
"""
import contextlib
import csv
import io
import os
import struct
import sys
import tempfile
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_track_grid as g  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
REAL = os.path.join(REPO, "game", "gamemodes")
TABLE = os.path.join(REPO, "tables", "track-grid-spots.csv")
fails = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


def loc(pairs, xyz=(1.0, 2.0, 3.0, 0.0, 0.5, 0.0)):
    b = struct.pack("<H", len(pairs))
    for k, v in pairs:
        b += k.encode() + b"\0" + v.encode() + b"\0"
    return b + struct.pack("<6f", *xyz)


def evt(places, extra=()):
    b = b"".join(loc([("gridPosition", str(n)), ("locationType", "t"), ("lapOffset", "1")]) for n in places)
    return b + b"".join(loc(p) for p in extra)


# --- parse and summary
data = evt([1, 2, 3], extra=[[("locationType", "t"), ("intro", "0")]])
locs = g.parse_evt(data)
check(len(locs) == 4, "parse: 4 locations")
check(locs[0][0] == {"gridPosition": "1", "locationType": "t", "lapOffset": "1"}, "parse: keys and values")
check(locs[3][1] == (1.0, 2.0, 3.0, 0.0, 0.5, 0.0), "parse: transform floats")
check(g.grid_places(locs) == [1, 2, 3], "grid places")
try:
    g.parse_evt(data[:-3])
    check(False, "truncated .evt refused")
except ValueError:
    check(True, "truncated .evt refused")
check(g.summary([1, 2, 3]) == (3, 3, [], []), "summary: full")
check(g.summary([1, 2, 4, 4]) == (4, 2, [3], [4]), "summary: gap and duplicate")
check(g.summary([2, 3]) == (2, 0, [1], []), "summary: no pole = 0 seats")
check(g.summary([]) == (0, 0, [], []), "summary: none")

# --- fetch from a local zip
with tempfile.TemporaryDirectory() as tmp:
    zp = os.path.join(tmp, "data.zip")
    spa, mp = evt(range(1, 23)), evt(range(1, 5))
    with zipfile.ZipFile(zp, "w", allowZip64=True) as z:
        z.writestr("root/files/.depot/other/readme.txt", b"x" * 100, zipfile.ZIP_DEFLATED)
        z.writestr("root/files/.depot/gamemodes/spa-circuit.evt", spa, zipfile.ZIP_DEFLATED)
        z.writestr("root/files/.depot/gamemodes/spa-circuit_mp.evt", mp, zipfile.ZIP_STORED)
        z.writestr("root/files/.depot/gamemodes/notes.txt", b"y", zipfile.ZIP_DEFLATED)
    out = os.path.join(tmp, "out")
    names = g.fetch(zp, out)
    check(sorted(names) == ["spa-circuit.evt", "spa-circuit_mp.evt"], "fetch: only gamemodes/*.evt")
    check(open(os.path.join(out, "spa-circuit.evt"), "rb").read() == spa, "fetch: deflated bytes")
    check(open(os.path.join(out, "spa-circuit_mp.evt"), "rb").read() == mp, "fetch: stored bytes")

    # zip64 end records: rewrite the zip with a zip64 EOCD in front of the normal one
    raw = open(zp, "rb").read()
    e = raw.rfind(b"PK\x05\x06")
    n, cd_size, cd_off = struct.unpack_from("<HII", raw, e + 10)
    z64 = struct.pack("<4sQHHIIQQQQ", b"PK\x06\x06", 44, 45, 45, 0, 0, n, n, cd_size, cd_off)
    loc64 = struct.pack("<4sIQI", b"PK\x06\x07", 0, e, 1)
    eocd = raw[e:e + 16] + b"\xff\xff\xff\xff" + raw[e + 20:]
    zp64 = os.path.join(tmp, "data64.zip")
    open(zp64, "wb").write(raw[:e] + z64 + loc64 + eocd)
    check(sorted(g.fetch(zp64, os.path.join(tmp, "out64"))) == sorted(names), "fetch: zip64 central directory")

    nz = os.path.join(tmp, "none.zip")
    with zipfile.ZipFile(nz, "w") as z:
        z.writestr("a/b.txt", b"1")
    try:
        g.fetch(nz, os.path.join(tmp, "o2"))
        check(False, "fetch: zip without .evt refused")
    except ValueError:
        check(True, "fetch: zip without .evt refused")

    bad = bytearray(raw)
    i = bad.find(b"spa-circuit_mp.evt")         # first copy = local header; its data is stored
    bad[i + len(b"spa-circuit_mp.evt") + 2] ^= 0xFF
    bz = os.path.join(tmp, "bad.zip")
    open(bz, "wb").write(bytes(bad))
    try:
        g.fetch(bz, os.path.join(tmp, "o3"))
        check(False, "fetch: bad CRC refused")
    except ValueError:
        check(True, "fetch: bad CRC refused")

    # --- track names and census
    tracks = os.path.join(tmp, "tracks.csv")
    with open(tracks, "w") as f:
        f.write("track_file,music\nspa-circuit-noon-26.bin.nct,a\nspa-circuit-sunset-170.bin.nct,b\n"
                "garage-noon-58.bin.nct,c\nnew-layout-300.bin.nct,d\n")
    check(g.track_layouts(tracks) == {26: "spa-circuit", 170: "spa-circuit", 58: "garage", 300: "new-layout"},
          "track_layouts: names with and without a time of day")
    rows = g.census(out, tracks)
    check(rows[0] == (26, "spa-circuit", "spa-circuit.evt", 22, 22, [], []), "census: Spa from the plain .evt (22)")
    check(rows[1] == (58, "garage", "", None, None, [], []), "census: no .evt, no count")
    tab = os.path.join(tmp, "t.csv")
    with contextlib.redirect_stdout(io.StringIO()):
        g.main(["census", out, "--tracks", tracks, "--csv", tab])
    got = list(csv.reader(open(tab)))
    check(got[0][:5] == ["track_id", "layout", "evt", "grid_spots", "seats"] and len(got) == 5, "census --csv")

# --- HTTP ranges (fake urlopen)
class FakeResp:
    def __init__(self, status, body=b"", total=None):
        self.status, self.body = status, body
        self.headers = {"Content-Range": f"bytes 0-0/{total}"} if total is not None else {}
        self.read_called = False

    def read(self):
        self.read_called = True
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_server(blob, refuse_first):
    state = {"n": 0, "plain200": []}

    def urlopen(req, timeout=None):
        state["n"] += 1
        if state["n"] <= refuse_first:
            r = FakeResp(200, blob)
            state["plain200"].append(r)
            return r
        a, b = req.headers["Range"].split("=")[1].split("-")
        return FakeResp(206, blob[int(a):int(b) + 1], len(blob))
    return urlopen, state


real_urlopen, real_sleep = g.urllib.request.urlopen, g.time.sleep
g.time.sleep = lambda s: None
try:
    with tempfile.TemporaryDirectory() as tmp:
        zp = os.path.join(tmp, "h.zip")
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("r/gamemodes/spa-circuit.evt", evt(range(1, 23)), zipfile.ZIP_DEFLATED)
        blob = open(zp, "rb").read()
        g.urllib.request.urlopen, st = fake_server(blob, refuse_first=2)
        names = g.fetch("https://example.invalid/data.zip", os.path.join(tmp, "o"))
        check(names == ["spa-circuit.evt"], "http: fetch after two plain 200 answers")
        check(not any(r.read_called for r in st["plain200"]), "http: a 200 body is never read")
        g.urllib.request.urlopen, st = fake_server(blob, refuse_first=g.RETRIES + 1)
        try:
            g.fetch("https://example.invalid/data.zip", os.path.join(tmp, "o2"))
            check(False, "http: refused after RETRIES + 1 plain 200 answers")
        except ValueError:
            check(st["n"] == g.RETRIES + 1, "http: refused after RETRIES + 1 plain 200 answers")
finally:
    g.urllib.request.urlopen, g.time.sleep = real_urlopen, real_sleep

# --- the real files
if not os.path.isdir(REAL):
    print("SKIP real files: needs game/gamemodes; supply your own game files there")  # #1346
else:
    def seats(fn):
        return g.summary(g.grid_places(g.parse_evt(open(os.path.join(REAL, fn), "rb").read())))[1]
    check(seats("spa-circuit.evt") == 22, "real: Spa 22")
    check(seats("bathurst-circuit.evt") == 44, "real: Bathurst 44")
    check(seats("daytona-speedway.evt") == 43, "real: Daytona Speedway 43")
    check(seats("hatch-indy.evt") == 22, "real: Brands Hatch Indy 22")
    mps = [f for f in os.listdir(REAL) if f.endswith("_mp.evt")]
    check(len(mps) == 50 and all(seats(f) == 4 for f in mps), "real: every _mp.evt has 4 (split screen)")
    rows = g.census(REAL, g.DEFAULT_TRACKS)
    race = [r for r in rows if r[1] not in ("garage", "customization", "renderscene-rs", "tutorial")]
    check(all(r[3] is not None for r in race), "real: every race track has a plain .evt")
    check(all(not r[5] and not r[6] for r in race), "real: no gaps or duplicates")
    check(min(r[4] for r in race) >= 14, "real: smallest grid 14 or more")
    with tempfile.TemporaryDirectory() as tmp:
        tab = os.path.join(tmp, "t.csv")
        g.write_csv(rows, tab)
        check(os.path.exists(TABLE) and open(tab).read() == open(TABLE).read(),
              "tables/track-grid-spots.csv matches the census")

print("\n" + ("all ok" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
