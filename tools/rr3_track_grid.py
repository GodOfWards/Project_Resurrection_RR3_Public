#!/usr/bin/env python3
"""Grid spots per track: how many cars a race can place (issue #1112).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

A race puts each car on a location of the track's event file
(`.depot/gamemodes/<layout>[_<mode>].evt`) whose key `gridPosition`
equals the car's grid place (1 = pole). A place with no such location
is skipped and the car starts at the origin, in the air
(analysis/mp-player-limit.md). OMP and Race Selector P2P
(P2PMultiplayerMode) load the plain `<layout>.evt`; `_mp.evt` is split
screen's (4 spots), `_drag`, `_hillclimb`, `_speedsnap` the other modes'.

.evt format (not encrypted; read from the files, matches v6.3.0
`CustomEventLocation::CustomEventLocation(Reader&)`): locations until
the end of the file, each a u16 pair count, that many (key, value)
NUL-terminated strings, then 6 float32 (position x, y, z, rotation x,
y, z).

  fetch SRC OUT     extract every gamemodes/*.evt of a game data zip
                    (an https URL, read with byte ranges, or a local
                    file) into folder OUT
  show FILE         one line per location of one .evt
  count FILE...     grid spots per .evt file (and gaps, duplicates)
  census DIR        grid spots per track id, from the plain <layout>.evt
                    in DIR and the track file names in --tracks
                    (default analysis/track-music.csv); --csv OUT writes
                    the table (tables/track-grid-spots.csv)

v1 (2026-11-25): fetch, show, count, census.
"""
import argparse
import csv
import io
import os
import re
import struct
import sys
import time
import urllib.request
import zlib

VERSION = 1
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DEFAULT_TRACKS = os.path.join(REPO, "analysis", "track-music.csv")
GRID_KEY = "gridPosition"
UA = "prr-tools"                    # generic client name, nothing personal
TIMEOUT_S = 120                     # per HTTP request
RETRIES = 4                         # a range answered without 206 is tried again
TIMES = ("dawn", "morning", "noon", "afternoon", "sunset", "night")
SOURCE_ZIP = "https://rr3-upload.example.org/asset_zips/com.ea.games.r3_row_mali.zip"


# ---------------------------------------------------------------- .evt

def parse_evt(data):
    """[(dict of key -> value, (x, y, z, rx, ry, rz))] of one .evt."""
    locs, p = [], 0
    while p < len(data):
        if p + 2 > len(data):
            raise ValueError(f"truncated pair count at {p}")
        (n,), p = struct.unpack_from("<H", data, p), p + 2
        kv = {}
        for _ in range(n):
            k_end = data.index(b"\0", p)
            v_end = data.index(b"\0", k_end + 1)
            kv[data[p:k_end].decode("utf-8")] = data[k_end + 1:v_end].decode("utf-8")
            p = v_end + 1
        if p + 24 > len(data):
            raise ValueError(f"truncated transform at {p}")
        locs.append((kv, struct.unpack_from("<6f", data, p)))
        p += 24
    return locs


def grid_places(locs):
    """Sorted grid places of the locations that have one (ints)."""
    return sorted(int(kv[GRID_KEY]) for kv, _ in locs if GRID_KEY in kv)


def summary(places):
    """(spots, seats, gaps, duplicates). seats = the room size that puts
    every car on a spot: places 1..seats all present."""
    have = set(places)
    seats = 0
    while seats + 1 in have:
        seats += 1
    top = max(places) if places else 0
    gaps = [i for i in range(1, top + 1) if i not in have]
    dups = sorted({x for x in places if places.count(x) > 1})
    return len(places), seats, gaps, dups


# ---------------------------------------------------------------- zip

class Source:
    """Byte ranges of a zip: an https URL (HTTP Range) or a local file."""

    def __init__(self, src):
        self.src = src
        self.url = src.startswith("https://") or src.startswith("http://")
        self.size = None if self.url else os.path.getsize(src)

    def _get(self, rng):
        """(bytes, file size) of one range. Cloudflare sometimes answers a
        range with a plain 200 (whole file, 2026-11-25): that body is never
        read, the request is tried again (RETRIES times, 2, 4, 8 s apart)."""
        req = urllib.request.Request(self.src, headers={"User-Agent": UA, "Range": "bytes=" + rng})
        for attempt in range(RETRIES + 1):
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                if r.status == 206:
                    total = r.headers.get("Content-Range", "").rsplit("/", 1)[-1]
                    return r.read(), int(total) if total.isdigit() else None
                status = r.status
            if attempt < RETRIES:
                time.sleep(2 ** (attempt + 1))
        raise ValueError(f"no byte ranges from the server (HTTP {status}, {RETRIES + 1} tries)")

    def tail(self, n):
        """The last n bytes (or the whole file if smaller); sets size. The
        size comes from a 1-byte range's Content-Range: HEAD stalled and a
        suffix range got a plain 200 from Cloudflare (2026-11-25)."""
        if self.url:
            _, self.size = self._get("0-0")
            if self.size is None:
                raise ValueError("server sent no file size (Content-Range)")
        n = min(n, self.size)
        return self.read(self.size - n, self.size)

    def read(self, start, end):
        """Bytes start..end-1."""
        if self.url:
            data, _ = self._get(f"{start}-{end - 1}")
        else:
            with open(self.src, "rb") as f:
                f.seek(start)
                data = f.read(end - start)
        if len(data) != end - start:
            raise ValueError(f"short read {start}..{end}: {len(data)} bytes")
        return data


def central_directory(src):
    """[(name, method, crc, csize, usize, offset)] of every entry (zip64 too)."""
    tail = src.tail(70000)                      # EOCD + comment (<= 64 KiB) + zip64 records
    i = tail.rfind(b"PK\x05\x06")
    if i < 0:
        raise ValueError("no end of central directory: not a zip")
    cd_size, cd_off = struct.unpack_from("<II", tail, i + 12)
    j = tail.rfind(b"PK\x06\x06")
    if j >= 0:
        cd_size, cd_off = struct.unpack_from("<QQ", tail, j + 40)
    cd = src.read(cd_off, cd_off + cd_size)
    out, p = [], 0
    while p + 46 <= len(cd) and cd[p:p + 4] == b"PK\x01\x02":
        method, = struct.unpack_from("<H", cd, p + 10)
        crc, csize, usize = struct.unpack_from("<III", cd, p + 16)
        nlen, xlen, clen = struct.unpack_from("<HHH", cd, p + 28)
        off, = struct.unpack_from("<I", cd, p + 42)
        name = cd[p + 46:p + 46 + nlen].decode("utf-8", "replace")
        extra = cd[p + 46 + nlen:p + 46 + nlen + xlen]
        q = 0
        while q + 4 <= len(extra):
            hid, hlen = struct.unpack_from("<HH", extra, q)
            if hid == 1:                        # zip64: only the fields that overflowed, in order
                v, k = extra[q + 4:q + 4 + hlen], 0
                if usize == 0xFFFFFFFF:
                    usize, = struct.unpack_from("<Q", v, k); k += 8
                if csize == 0xFFFFFFFF:
                    csize, = struct.unpack_from("<Q", v, k); k += 8
                if off == 0xFFFFFFFF:
                    off, = struct.unpack_from("<Q", v, k); k += 8
            q += 4 + hlen
        out.append((name, method, crc, csize, usize, off))
        p += 46 + nlen + xlen + clen
    return out


def is_evt(name):
    return "/gamemodes/" in "/" + name and name.endswith(".evt")


def fetch(src_name, out_dir):
    """Extract every gamemodes/*.evt of the zip into out_dir; returns the
    file names. One range for all of them (they sit together in EA's zips)."""
    src = Source(src_name)
    entries = sorted((e for e in central_directory(src) if is_evt(e[0])), key=lambda e: e[5])
    if not entries:
        raise ValueError("no gamemodes/*.evt in the zip")
    start = entries[0][5]
    last = entries[-1]
    end = min(src.size, last[5] + 30 + 1024 + last[3] + 1024)     # header + name/extra slack
    blob = src.read(start, end)
    os.makedirs(out_dir, exist_ok=True)
    names = []
    for name, method, crc, csize, usize, off in entries:
        p = off - start
        if blob[p:p + 4] != b"PK\x03\x04":
            raise ValueError(f"{name}: no local header at {off}")
        nlen, xlen = struct.unpack_from("<HH", blob, p + 26)
        raw = blob[p + 30 + nlen + xlen:p + 30 + nlen + xlen + csize]
        if method == 8:
            data = zlib.decompress(raw, -15)
        elif method == 0:
            data = raw
        else:
            raise ValueError(f"{name}: compression method {method}")
        if len(data) != usize or zlib.crc32(data) != crc:
            raise ValueError(f"{name}: size or CRC mismatch")
        base = name.rsplit("/", 1)[-1]
        with open(os.path.join(out_dir, base), "wb") as f:
            f.write(data)
        names.append(base)
    return names


# ---------------------------------------------------------------- census

def track_layouts(path):
    """{track id: layout} from track file names <layout>[-<time>]-<id>.bin.nct
    (first column of analysis/track-music.csv)."""
    out = {}
    with open(path, newline="") as f:
        for row in csv.reader(f):
            if not row or not row[0].endswith(".bin.nct"):
                continue
            stem = row[0][:-len(".bin.nct")]
            m = re.match(r"(.+?)-(?:(%s)-)?(\d+)$" % "|".join(TIMES), stem)
            if m:
                out[int(m.group(3))] = m.group(1)
    return out


def census(evt_dir, tracks_path):
    """Rows (id, layout, evt, spots, seats, gaps, duplicates) per track id;
    spots None when the layout has no plain .evt."""
    rows = []
    for tid, layout in sorted(track_layouts(tracks_path).items()):
        fn = layout + ".evt"
        path = os.path.join(evt_dir, fn)
        if not os.path.exists(path):
            rows.append((tid, layout, "", None, None, [], []))
            continue
        with open(path, "rb") as f:
            spots, seats, gaps, dups = summary(grid_places(parse_evt(f.read())))
        rows.append((tid, layout, fn, spots, seats, gaps, dups))
    return rows


def write_csv(rows, out):
    with open(out, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["track_id", "layout", "evt", "grid_spots", "seats", "gaps", "duplicates"])
        for tid, layout, fn, spots, seats, gaps, dups in rows:
            w.writerow([tid, layout, fn, "" if spots is None else spots,
                        "" if seats is None else seats,
                        " ".join(map(str, gaps)), " ".join(map(str, dups))])


# ---------------------------------------------------------------- cli

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch", help="extract gamemodes/*.evt from a game data zip (URL or file)")
    p.add_argument("src", nargs="?", default=SOURCE_ZIP)
    p.add_argument("out")
    p = sub.add_parser("show", help="the locations of one .evt")
    p.add_argument("file")
    p = sub.add_parser("count", help="grid spots per .evt")
    p.add_argument("files", nargs="+")
    p = sub.add_parser("census", help="grid spots per track id")
    p.add_argument("dir")
    p.add_argument("--tracks", default=DEFAULT_TRACKS)
    p.add_argument("--csv")
    a = ap.parse_args(argv)

    if a.cmd == "fetch":
        names = fetch(a.src, a.out)
        print(f"{len(names)} .evt files in {a.out}")
    elif a.cmd == "show":
        with open(a.file, "rb") as f:
            for i, (kv, t) in enumerate(parse_evt(f.read())):
                pos = " ".join(f"{x:.1f}" for x in t[:3])
                print(f"{i:3}  ({pos})  " + "  ".join(f"{k}={v}" for k, v in kv.items()))
    elif a.cmd == "count":
        for fn in a.files:
            with open(fn, "rb") as f:
                spots, seats, gaps, dups = summary(grid_places(parse_evt(f.read())))
            extra = (f"  gaps {gaps}" if gaps else "") + (f"  duplicates {dups}" if dups else "")
            print(f"{os.path.basename(fn)}: {spots} spots, seats {seats}{extra}")
    elif a.cmd == "census":
        rows = census(a.dir, a.tracks)
        for tid, layout, fn, spots, seats, gaps, dups in rows:
            print(f"{tid:4}  {layout:28} " + ("no .evt" if spots is None else f"{seats:3} seats ({spots} spots)")
                  + (f"  gaps {gaps}" if gaps else "") + (f"  duplicates {dups}" if dups else ""))
        if a.csv:
            write_csv(rows, a.csv)
            print(f"wrote {a.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
