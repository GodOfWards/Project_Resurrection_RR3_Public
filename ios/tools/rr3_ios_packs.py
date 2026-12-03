#!/usr/bin/env python3
"""How much of RR3 iOS's downloadable assets can be served from Android's
(PowerVR) packs: compare every iOS asset list with the Android lists.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.6 (2026-11-09, issue #544): `cache` writes the game's list of
downloaded files, asset_list_base.txtCache.txt, for exactly the files in a
folder that will be the phone's Library/Caches, each md5-checked against
the iOS lists. A list whose files are all named there counts as complete,
so the start-up download check (analysis/asset-download.md 14) has
nothing left to ask for those lists.
Version 1.5 (2026-11-07, issue #400): `--fill-guard PREFIX,...`: an entry
is filled only if the same file exists under every guard folder in the
iOS lists, so no device that keeps a guard size falls back to zeros.
Version 1.4 (2026-11-07, issue #400): `build --fill PREFIX,...` writes a
missing entry under those folders as zeros of its download size, so a list
whose only gaps are GUI sizes an iPhone never asks for is still written.
Version 1.3 (2026-11-07, issue #400): `pick` takes from a full iOS asset
set only the files a needs table lists (md5-checked) into a small zip, so
only those go to devel's box.
Version 1.2 (2026-11-07, issue #400): Android pack bodies are found by
their md5, not by the header's path hash (devel's packs carry 0xDEADBEEF
there, so v1.1 took nothing from them).
Version 1.1 (2026-11-05, issue #299): `build` writes the iOS packs.
Version 1.0: `coverage` (reads lists only).

Why: an iPhone downloads a car or track as the pack
/rr3/live/<list name>/<md5 of the list file>.bin. The iOS lists are
shorter than Android's (the 1.3 GB IPA already holds much of the content,
e.g. Laguna Seca), so their md5s differ and devel's server answers 404,
although many of the files are the same bytes: iOS and Android's PowerVR
data both use .pvr textures (same CRCs seen by the iOS dev, 2026-11-05).

A list line is `path<TAB>md5<TAB>download size<TAB>unpacked size`; the md5
is of the file as downloaded (often FMASZ1 + zlib), so lists are compared
with lists, not with files on a phone (which are stored unpacked). An iOS
entry is "covered" when an Android list has the same path with the same
md5 and download size: then its exact bytes are inside that Android
list's pack (analysis/asset-download.md 4.1), and a later step can cut
them out and write the iOS pack under the iOS md5.

  rr3_ios_packs.py coverage --ios IPA|DIR --android APK|DIR [--csv OUT]
                            [--list NAME]...
  rr3_ios_packs.py build --ios IPA|DIR --android-lists DIR --out DIR
                         [--depot DIR]... [--packs DIR] [--ipa IPA]
                         [--list NAME]... [--dry-run] [--csv OUT]
                         [--fill PREFIX,...] [--fill-guard PREFIX,...]
                         [--filled-csv OUT]
  rr3_ios_packs.py pick --need CSV --from ZIP|DIR [--from ...] --out ZIP
                        [--csv OUT]
  rr3_ios_packs.py cache --ios IPA|DIR --files DIR --out FILE
                         [--client N | --like CACHE] [--list NAME]...
                         [--size-only] [--csv OUT]

IPA / APK: the .ipa or .apk itself (lists are read from inside it, any
folder, names asset_list_*.txt), or a folder with the lists. The report
names, per iOS list: entries, covered, other md5 (same path, different
bytes: needs iOS data), missing (path not in any Android list), and the
Android lists that hold its covered entries. --csv writes one line per iOS
entry. Exit code 0.

build: writes OUT/rr3/live/<iOS list>/<md5 of the iOS list>.bin for every
iOS list whose entries were all found, the pack format of
analysis/asset-download.md 4.1 (per entry: u32 djb2(path) % 0x106d643d,
u32 length, body; in list order). A list with any entry not found is not
written (reported instead). For each entry the body is looked for in turn:
  1. --depot DIRs (unpacked files, e.g. an Android install's files/.depot):
     the iOS path, and for `.ios.atlas` the `.android.atlas` beside it
     converted (texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds" ->
     ".ptc.pvr");
  2. --packs DIR (devel's Android packs, any *.bin under it): every pack is
     walked by its own entry headers (u32 hash, u32 length) and every body
     indexed by its md5 (the header hash isn't used: devel's packs carry
     0xDEADBEEF there); an Android atlas body is also indexed under the md5
     of its iOS conversion (unpacked, converted, packed again).
     --android-lists is not needed (accepted, ignored);
  3. --ipa: the IPA's own copy (Payload/*.app/res/<path>).
An unpacked file becomes a body as is (download size == unpacked size) or
as b"FMASZ1" + zlib level 6 (reproduces EA's bodies, 1,000/1,000 tested).
**Every body is checked against the iOS list md5**; only a match is used.
--dry-run finds everything and reports, writing nothing. --csv: one line
per entry not found. Exit code 0; 1 if no list could be built.

--fill (v1.4), e.g. gui_assets/480x320,gui_assets/960x640: an entry not
found whose path is under one of these folders is written as its header
and download size of zero bytes, never md5-checked. The game reads a pack
by byte ranges of the entries it keeps (analysis/asset-download.md 9.3)
and an iPhone keeps only its own GUI size (2048x1536: the install record
of an ipa.store iPhone, 2026-11-07), so the offsets stay right and the
zeros are never read. If a device does ask for one, its md5 check fails
for that file only. --filled-csv lists every filled entry (ios_list, path,
md5): those packs must be rebuilt (same name, other bytes) if the real
files turn up.

--fill-guard (v1.5), e.g. gui_assets/960x640: an entry under a --fill
folder is filled only if, for every guard folder, the same file (same
path after the size folder) is in some iOS list. A device keeps the
largest size that fits its screen and falls back to a smaller one only
where that size is missing (ios/analysis/ios-binary.md); iPhones SE, 8,
XR and 11 keep 960x640, so a 480x320 file with no 960x640 twin would be
loaded by them. An unguarded entry stays not found (its list isn't
written) and is counted in the report.

pick: --need is a CSV with columns path, md5, download_size,
unpacked_size (ios/tables/ios-missing-assets.csv: what build couldn't
find). --from is an iOS asset set, a zip or a folder, any layout: a file
counts for a needed /path when its name ends with that path (e.g.
<uuid>/Library/Caches/gui_assets/... or res/gui_assets/...). A file is
taken only if it, or FMASZ1 + zlib 6 of it (or its unpacked form if it is
FMASZ1), has the needed md5. Taken files go into --out, a zip of unpacked
files at their list paths without the leading "/" (unzip it and give the
folder to build as --depot). The first --from wins for a path. --csv
writes the rows still not found (same columns, usable as the next
--need). Reported: needed, taken, other version (path found, md5
differs), not found, by top folder / GUI size. Exit code 0.

cache (v1.6): --files is the folder that will be the phone's
<app container>/Library/Caches (files unpacked at their list paths, as
iOS keeps them; e.g. an unzipped `pick` zip plus the packs' contents).
Every entry of every iOS list (or --list) is looked for there at its list
path; it is named in the cache only if the file, or FMASZ1 + zlib 6 of it,
has the list's md5 (as `pick`). --size-only accepts a file of the right
unpacked size without the md5 check (faster, weaker: a wrong version of
the right size would be named). Format (lib: writer SaveCacheList
0x1cd64b4, reader LoadCacheList 0x1cd1440; Android, seen): u32
0xa4f6f39d, u32 4, the client number and "\n", then one "path<TAB>md5\n"
per file, sorted by path. The game compares the client-number line as
text with its own; on a mismatch it logs "Incorrect Asset cache version"
and purges. The number is taken from --client, else from --like (an
existing asset_list_base.txtCache.txt, e.g. from a working iPhone), else
from the iOS lists' own header (the lists carry the same line); the iOS
value is not confirmed (Android 14.0.1: 7469). The game trusts this file,
not the disk: never put it on a phone without the files it names.
Reported: per list complete or not; entries named, missing, other version;
the complete lists' download size. --csv: one row per entry not named
(ios_list, path, md5, download_size, status). Exit code 0; 1 if nothing
could be named.
"""
import argparse
import csv
import hashlib
import os
import re
import struct
import sys
import zipfile
import zlib

NAME = "packs"
VERSION = "1.6"
LIST_RE = re.compile(r"(^|/)(asset_list_[^/]+)\.txt$")
MD5_RE = re.compile(r"[0-9a-fA-F]{32}")
HASH_MOD = 0x106D643D
FMASZ = b"FMASZ1"
ZLEVEL = 6
ATLAS_MAX = 1 << 20          # Android pack bodies this small are checked for atlases
ATLAS_ANDROID = b'texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds"'
ATLAS_IOS = b'texture_formats=".ptc.pvr"'


def asset_hash(path):
    """Pack entry hash (lib 0x1cd0c00, = rr3_cc_server.asset_hash): djb2 over
    the signed bytes, 32-bit, mod 0x106d643d."""
    h = 5381
    for c in path.encode():
        h = (h * 33 + (c - 256 if c > 127 else c)) & 0xFFFFFFFF
    return h % HASH_MOD


def to_ios_atlas(data):
    return data.replace(ATLAS_ANDROID, ATLAS_IOS)


def unpack(body):
    return zlib.decompress(body[len(FMASZ):]) if body.startswith(FMASZ) else body


def bodies(data, dl, un):
    """The candidate body (or bodies, when the sizes are unknown) for an
    unpacked file. Sizes are checked first, so a wrong file costs nothing:
    a plain body must be dl bytes; a compressed one must unpack to un bytes
    (and is only compressed then)."""
    if dl is not None and un is not None:
        if dl == un:
            return [data] if len(data) == dl else []
        return [FMASZ + zlib.compress(data, ZLEVEL)] if len(data) == un else []
    return [data, FMASZ + zlib.compress(data, ZLEVEL)]


def parse_list(data):
    """[(path, md5, download size, unpacked size)] from a list file's bytes.
    Lines that aren't `/path<TAB>md5...` are skipped (a header, if any)."""
    out = []
    for line in data.split(b"\n"):
        parts = line.rstrip(b"\r").decode("latin-1").split("\t")
        if len(parts) < 2 or not parts[0].startswith("/") or not MD5_RE.fullmatch(parts[1]):
            continue
        num = [int(x) if x.isdigit() else None for x in parts[2:4]]
        num += [None] * (2 - len(num))
        out.append((parts[0], parts[1].lower(), num[0], num[1]))
    return out


CACHE_MAGIC = 0xA4F6F39D
CACHE_FORMAT = 4
CACHE_HEAD = struct.pack("<II", CACHE_MAGIC, CACHE_FORMAT)


def header_version(data):
    """The client-number line after the 8-byte header of a list or cache
    file, or None when the file has no header."""
    if not data.startswith(CACHE_HEAD):
        return None
    line = data[8:data.find(b"\n", 8)] if b"\n" in data[8:] else b""
    return line.decode("latin-1").strip() or None


def read_lists(src, versions=None):
    """{list name: (md5 of the list file, entries)} from an .ipa/.apk/zip or
    a folder (searched recursively). On a duplicate name the first is kept.
    versions (v1.6): a dict that gets {list name: header version}."""
    lists = {}

    def add(name, data):
        m = LIST_RE.search(name)
        if m and m.group(2) not in lists:
            lists[m.group(2)] = (hashlib.md5(data).hexdigest(), parse_list(data))
            if versions is not None:
                versions[m.group(2)] = header_version(data)

    if os.path.isdir(src):
        for root, _dirs, files in os.walk(src):
            for f in sorted(files):
                if LIST_RE.search(f):
                    with open(os.path.join(root, f), "rb") as fh:
                        add(f, fh.read())
    elif zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as z:
            for n in sorted(z.namelist()):
                if LIST_RE.search(n):
                    add(n, z.read(n))
    else:
        raise SystemExit(f"{src}: not a folder or a zip (.ipa/.apk)")
    if not lists:
        raise SystemExit(f"{src}: no asset_list_*.txt found")
    return lists


def index(lists):
    """path -> {(md5, download size): [list names]}"""
    idx = {}
    for name, (_md5, entries) in lists.items():
        for path, md5, dl, _un in entries:
            idx.setdefault(path, {}).setdefault((md5, dl), []).append(name)
    return idx


def classify(entry, idx):
    """('covered', [android lists]) / ('other md5', []) / ('missing', [])."""
    path, md5, dl, _un = entry
    seen = idx.get(path)
    if not seen:
        return "missing", []
    if (md5, dl) in seen:
        return "covered", seen[(md5, dl)]
    for (m, _d), names in seen.items():
        if m == md5:            # same bytes, size field differs: still the same file
            return "covered", names
    return "other md5", []


def coverage(ios, android, only=None):
    """Per iOS list: dict(name, md5, entries, covered, other, missing,
    bytes, covered_bytes, sources) and the per-entry rows."""
    idx = index(android)
    report, rows = [], []
    for name in sorted(ios):
        if only and name not in only:
            continue
        md5, entries = ios[name]
        r = dict(name=name, md5=md5, entries=len(entries), covered=0, other=0, missing=0,
                 bytes=0, covered_bytes=0, sources=set())
        for e in entries:
            st, src = classify(e, idx)
            dl = e[2] or 0
            r["bytes"] += dl
            if st == "covered":
                r["covered"] += 1
                r["covered_bytes"] += dl
                r["sources"].update(src)
            elif st == "other md5":
                r["other"] += 1
            else:
                r["missing"] += 1
            rows.append((name, e[0], e[1], e[2], st, " ".join(sorted(set(src)))))
        report.append(r)
    return report, rows


def mb(n):
    return f"{n / 1e6:.1f} MB"


class Sources:
    """Where build looks for an entry's bytes (see the module docstring)."""

    def __init__(self, depots=(), packs=None, android_lists=None, ipa=None):
        self.depots = [d.rstrip("/") for d in depots]
        self.packs = packs
        self.ipa = zipfile.ZipFile(ipa) if ipa else None
        self.ipa_res = None
        if self.ipa:
            names = [n for n in self.ipa.namelist() if re.search(r"^Payload/[^/]+\.app/res/", n)]
            self.ipa_res = re.match(r"^Payload/[^/]+\.app/res", names[0]).group(0) if names else None
            self.ipa_names = set(names)
        self.by_md5 = {}                  # body md5 -> (pack file, offset of the body, length, atlas kind)
        self.pack_files = self.pack_entries = 0
        if packs:
            self.index_packs(packs)
        self.counts = {}

    def index_packs(self, packs):
        """Walk every *.bin pack under packs by its own headers (u32 path hash,
        u32 length, body) and index every body by its md5, which is what an
        iOS list names. The header hash is not used: devel's packs carry
        0xDEADBEEF there (box, 2026-11-07), not djb2(path). A small Android
        atlas body is also indexed under the md5s of its iOS conversion
        (plain and FMASZ1 + zlib 6). A pack whose headers run past its end is
        indexed up to the last good entry."""
        for root, _dirs, files in os.walk(packs):
            for fn in sorted(files):
                if not fn.endswith(".bin"):
                    continue
                pack = os.path.join(root, fn)
                size = os.path.getsize(pack)
                self.pack_files += 1
                if self.pack_files % 100 == 0:
                    print(f"... {self.pack_files} packs indexed", file=sys.stderr, flush=True)
                with open(pack, "rb") as f:
                    off = 0
                    while off + 8 <= size:
                        f.seek(off)
                        _h, n = struct.unpack("<II", f.read(8))
                        if off + 8 + n > size:
                            break
                        body = f.read(n)
                        self.pack_entries += 1
                        self.by_md5.setdefault(hashlib.md5(body).hexdigest(), (pack, off + 8, n, None))
                        if n <= ATLAS_MAX:
                            self._index_atlas(body, (pack, off + 8, n))
                        off += 8 + n

    def _index_atlas(self, body, where):
        try:
            data = unpack(body)
        except zlib.error:
            return
        if ATLAS_ANDROID not in data:
            return
        conv = to_ios_atlas(data)
        for kind, b in (("atlas plain", conv), ("atlas fmasz", FMASZ + zlib.compress(conv, ZLEVEL))):
            self.by_md5.setdefault(hashlib.md5(b).hexdigest(), where + (kind,))

    def _depot(self, path):
        for d in self.depots:
            f = d + path
            if os.path.isfile(f):
                with open(f, "rb") as fh:
                    yield fh.read()

    def _pack(self, md5):
        """The body for this md5 from the Android packs, or None."""
        hit = self.by_md5.get(md5)
        if not hit:
            return None
        pack, off, n, kind = hit
        with open(pack, "rb") as f:
            f.seek(off)
            body = f.read(n)
        if len(body) != n:
            return None
        if kind:
            conv = to_ios_atlas(unpack(body))
            body = conv if kind == "atlas plain" else FMASZ + zlib.compress(conv, ZLEVEL)
        return body

    def find(self, path, md5, dl, un):
        """(body, source) whose md5 is the list's, or (None, None)."""
        atlas = path.endswith(".ios.atlas")
        twin = path[:-len(".ios.atlas")] + ".android.atlas" if atlas else None

        def ok(body):
            return hashlib.md5(body).hexdigest() == md5

        for data in self._depot(path):
            for b in bodies(data, dl, un):
                if ok(b):
                    return b, "depot"
        if atlas:
            for data in self._depot(twin):
                for b in bodies(to_ios_atlas(data), dl, un):
                    if ok(b):
                        return b, "depot atlas"
        body = self._pack(md5)
        if body is not None and ok(body):
            return body, "android pack atlas" if self.by_md5[md5][3] else "android pack"
        if self.ipa_res and self.ipa_res + path in self.ipa_names:
            for b in bodies(self.ipa.read(self.ipa_res + path), dl, un):
                if ok(b):
                    return b, "ipa"
        return None, None


def fill_prefixes(spec):
    """'gui_assets/480x320,/gui_assets/960x640/' -> ('/gui_assets/480x320/', ...)"""
    return tuple("/" + x.strip().strip("/") + "/" for x in (spec or "").split(",") if x.strip().strip("/"))


def guarded(path, fill, guard, paths):
    """True if path (under one of the fill folders) has a twin under every
    guard folder in paths."""
    for f in fill:
        if path.startswith(f):
            rest = path[len(f):]
            return all(g + rest in paths for g in guard)
    return False


def build(ios, src, out, only=None, dry=False, fill=(), guard=()):
    """Per iOS list: dict(name, md5, entries, found, missing [(path, md5)],
    sources {source: n}, written path or None, bytes, filled [(path,
    md5)]). Entries are written
    to <pack>.tmp as they are found (a list can be large); the .tmp becomes
    the pack only when every entry was found, else it is deleted."""
    report = []
    names = [n for n in sorted(ios) if not only or n in only]
    paths = {e[0] for _m, entries in ios.values() for e in entries} if guard else set()
    for i, name in enumerate(names):
        if i % 50 == 0:
            print(f"... {i}/{len(names)} lists", file=sys.stderr, flush=True)
        md5, entries = ios[name]
        r = dict(name=name, md5=md5, entries=len(entries), found=0, missing=[], sources={},
                 written=None, bytes=0, filled=[], unguarded=[])
        f = os.path.join(out, "rr3", "live", name, md5 + ".bin")
        tmp = None
        if not dry and entries:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            tmp = open(f + ".tmp", "wb")
        try:
            for path, m, dl, un in entries:
                body, how = src.find(path, m, dl, un)
                if body is None and dl is not None and path.startswith(fill or ("\0",)):
                    if guard and not guarded(path, fill, guard, paths):
                        r["unguarded"].append((path, m))
                    else:
                        body, how = bytes(dl), "filled"
                        r["filled"].append((path, m))
                if body is None:
                    r["missing"].append((path, m))
                    continue
                r["found"] += how != "filled"
                r["sources"][how] = r["sources"].get(how, 0) + 1
                r["bytes"] += 8 + len(body)
                if tmp and not r["missing"]:
                    tmp.write(struct.pack("<II", asset_hash(path), len(body)) + body)
        finally:
            if tmp:
                tmp.close()
        if tmp:
            if r["missing"]:
                os.remove(f + ".tmp")
                try:
                    os.rmdir(os.path.dirname(f))
                except OSError:
                    pass
            else:
                os.replace(f + ".tmp", f)
                r["written"] = f
        report.append(r)
    return report


def cmd_build(a):
    ios = read_lists(a.ios)
    src = Sources(a.depot or (), a.packs, a.android_lists, a.ipa)
    if a.packs:
        print(f"packs indexed: {src.pack_files} files, {src.pack_entries} entries, "
              f"{len(src.by_md5)} md5s", flush=True)
    fill, guard = fill_prefixes(a.fill), fill_prefixes(a.fill_guard)
    if guard and not fill:
        raise SystemExit("--fill-guard needs --fill")
    report = build(ios, src, a.out, set(a.list) if a.list else None, a.dry_run, fill, guard)
    done = [r for r in report if not r["missing"] and r["entries"]]
    for r in report:
        if r["missing"]:
            print(f"incomplete {r['name']}: {r['found']}/{r['entries']} found, missing "
                  + ", ".join(p for p, _ in r["missing"][:3]) + (" ..." if len(r["missing"]) > 3 else ""))
    srcs = {}
    for r in report:
        for k, v in r["sources"].items():
            srcs[k] = srcs.get(k, 0) + v
    verb = "complete (dry run, nothing written)" if a.dry_run else "written"
    print(f"{len(done)} of {len(report)} iOS lists {verb}, {mb(sum(r['bytes'] for r in done))}; "
          f"entries found {sum(r['found'] for r in report)}/{sum(r['entries'] for r in report)} "
          f"by source {srcs}; not found {sum(len(r['missing']) for r in report)}"
          + ("" if a.dry_run else f"; packs under {os.path.join(a.out, 'rr3', 'live')}"))
    if fill:
        nf = [r for r in done if r["filled"]]
        print(f"filled with zeros ({', '.join(fill)}): {sum(len(r['filled']) for r in report)} entries; "
              f"{len(nf)} of the complete lists hold filled entries")
    if guard:
        ug = [r for r in report if r["unguarded"]]
        print(f"not filled, no twin under {', '.join(guard)}: {sum(len(r['unguarded']) for r in ug)} entries "
              f"in {len(ug)} lists: " + ", ".join(r["name"] for r in ug[:5]) + (" ..." if len(ug) > 5 else ""))
    if a.filled_csv:
        with open(a.filled_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ios_list", "path", "md5"])
            for r in report:
                for p, m in r["filled"]:
                    w.writerow([r["name"], p, m])
        print(f"wrote {a.filled_csv}")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ios_list", "path", "md5"])
            for r in report:
                for p, m in r["missing"]:
                    w.writerow([r["name"], p, m])
        print(f"wrote {a.csv}")
    return 0 if done else 1


def read_need(path):
    """{list path: (md5, download size, unpacked size, csv row)} from a needs CSV."""
    need = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            num = [int(r[k]) if (r.get(k) or "").isdigit() else None
                   for k in ("download_size", "unpacked_size")]
            need[r["path"]] = (r["md5"].lower(), num[0], num[1], r)
    return need


def iter_files(src):
    """(name with "/" separators, function returning the bytes) of every
    file in a zip or under a folder."""
    if os.path.isdir(src):
        for root, _dirs, files in os.walk(src):
            for fn in files:
                full = os.path.join(root, fn)
                yield full.replace(os.sep, "/"), (lambda full=full: open(full, "rb").read())
    elif zipfile.is_zipfile(src):
        z = zipfile.ZipFile(src)
        for info in z.infolist():
            if not info.is_dir():
                yield info.filename.replace("\\", "/"), (lambda info=info: z.read(info))
    else:
        raise SystemExit(f"{src}: not a folder or a zip")


def match_need(name, need):
    """The needed list path that name ends with, or None."""
    i = name.find("/")
    while i != -1:
        if name[i:] in need:
            return name[i:]
        i = name.find("/", i + 1)
    return None


def pick_file(data, md5, dl, un):
    """The unpacked file whose body has this md5, or None."""
    forms = [data]
    if data.startswith(FMASZ):
        try:
            forms.append(unpack(data))
        except zlib.error:
            pass
    for x in forms:
        if hashlib.md5(x).hexdigest() == md5:
            return unpack(x) if x.startswith(FMASZ) else x
        for b in bodies(x, dl, un):
            if hashlib.md5(b).hexdigest() == md5:
                return x
    return None


def group(path):
    s = path.split("/")
    return "/".join(s[:3]) if len(s) > 2 and s[1] == "gui_assets" else "/".join(s[:2])


def pick(need, sources, out):
    """Copy the needed files found in sources into the zip out. Returns
    (taken {path: source name}, other {path}) ."""
    taken, other = {}, set()
    with zipfile.ZipFile(out + ".tmp", "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zo:
        for src in sources:
            for name, read in iter_files(src):
                p = match_need(name, need)
                if not p or p in taken:
                    continue
                md5, dl, un, _row = need[p]
                got = pick_file(read(), md5, dl, un)
                if got is None:
                    other.add(p)
                    continue
                zo.writestr(p.lstrip("/"), got)
                taken[p] = name
    os.replace(out + ".tmp", out)
    return taken, other - set(taken)


def cmd_pick(a):
    need = read_need(a.need)
    taken, other = pick(need, a.src, a.out)
    rows = {}
    for p in need:
        g = rows.setdefault(group(p), [0, 0, 0, 0])
        g[0] += 1
        g[1 if p in taken else 2 if p in other else 3] += 1
    print(f"{'group':28} {'needed':>7} {'taken':>7} {'other':>7} {'missing':>7}")
    for g, (n, t, o, m) in sorted(rows.items()):
        print(f"{g[:28]:28} {n:7} {t:7} {o:7} {m:7}")
    left = [p for p in need if p not in taken]
    print(f"needed {len(need)}, taken {len(taken)}, other version {len(other)}, "
          f"not found {len(left) - len(other)}; wrote {a.out} ({os.path.getsize(a.out) / 1e6:.1f} MB)")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            cols = list(next(iter(need.values()))[3].keys()) if need else ["path", "md5"]
            w = csv.DictWriter(f, cols)
            w.writeheader()
            for p in sorted(left):
                w.writerow(need[p][3])
        print(f"wrote {a.csv} ({len(left)} rows)")
    return 0


def read_cache(path):
    """(client-number line, {path: md5}) of an asset_list_base.txtCache.txt."""
    data = open(path, "rb").read()
    v = header_version(data)
    if v is None:
        raise SystemExit(f"{path}: not a cache list (no 0x{CACHE_MAGIC:08x} / {CACHE_FORMAT} header)")
    return v, {e[0]: e[1] for e in parse_list(data[8:])}


def cache_bytes(version, named):
    """The file SaveCacheList writes: header, version line, sorted lines."""
    out = [CACHE_HEAD, f"{version}\n".encode()]
    out += [f"{p}\t{m}\n".encode("latin-1") for p, m in sorted(named.items(), key=lambda x: x[0].encode("latin-1"))]
    return b"".join(out)


def check_file(files, path, md5, dl, un, size_only=False):
    """'ok', 'missing' or 'other' for one list entry under the files folder."""
    full = os.path.join(files, *path.lstrip("/").split("/"))
    if not os.path.isfile(full):
        return "missing"
    if size_only:
        return "ok" if un is None or os.path.getsize(full) == un else "other"
    with open(full, "rb") as f:
        return "ok" if pick_file(f.read(), md5, dl, un) is not None else "other"


def cache(ios, files, only=None, size_only=False):
    """({path: md5} to name, per-list report, rows of entries not named).
    A path is checked once; if lists disagree on its md5, the md5 the file
    matches is named."""
    named, seen, report, rows = {}, {}, [], []
    for name in sorted(ios):
        if only and name not in only:
            continue
        _md5, entries = ios[name]
        r = dict(name=name, entries=len(entries), ok=0, missing=0, other=0, bytes=0)
        for path, md5, dl, un in entries:
            key = (path, md5)
            if key not in seen:
                seen[key] = check_file(files, path, md5, dl, un, size_only)
            st = seen[key]
            r["ok" if st == "ok" else st] += 1
            r["bytes"] += dl or 0
            if st == "ok":
                named[path] = md5
            else:
                rows.append((name, path, md5, dl, st))
        report.append(r)
    return named, report, rows


def cmd_cache(a):
    versions = {}
    ios = read_lists(a.ios, versions)
    if a.client:
        version, why = str(a.client), "--client"
    elif a.like:
        version, why = read_cache(a.like)[0], f"--like {a.like}"
    else:
        found = sorted({v for v in versions.values() if v})
        if len(found) != 1:
            raise SystemExit(f"the iOS lists' header versions are {found or 'missing'}: give --client or --like")
        version, why = found[0], "the iOS lists' header"
    if not version.isdigit():
        raise SystemExit(f"client number {version!r} ({why}) is not a number")
    named, report, rows = cache(ios, a.files, set(a.list) if a.list else None, a.size_only)
    complete = [r for r in report if r["ok"] == r["entries"]]
    for r in report:
        if r["ok"] != r["entries"]:
            print(f"incomplete {r['name'][:60]:60} {r['ok']}/{r['entries']} named, "
                  f"{r['missing']} missing, {r['other']} other version")
    print(f"lists: {len(report)}, complete {len(complete)} ({mb(sum(r['bytes'] for r in complete))}); "
          f"entries named {sum(r['ok'] for r in report)}, missing {sum(r['missing'] for r in report)}, "
          f"other version {sum(r['other'] for r in report)}; "
          f"{'size only (md5 not checked)' if a.size_only else 'md5-checked'}")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ios_list", "path", "md5", "download_size", "status"])
            w.writerows(rows)
        print(f"wrote {a.csv} ({len(rows)} rows)")
    if not named:
        print("nothing to name: no cache written")
        return 1
    data = cache_bytes(version, named)
    with open(a.out + ".tmp", "wb") as f:
        f.write(data)
    os.replace(a.out + ".tmp", a.out)
    print(f"wrote {a.out}: client {version} ({why}), {len(named)} files, {len(data)} bytes. "
          f"Put it in Library/Caches/ only together with these files.")
    return 0


def cmd_coverage(a):
    ios, android = read_lists(a.ios), read_lists(a.android)
    report, rows = coverage(ios, android, set(a.list) if a.list else None)
    print(f"iOS lists: {len(ios)} ({a.ios}); Android lists: {len(android)} ({a.android})")
    print(f"{'iOS list':48} {'entries':>7} {'covered':>7} {'other':>6} {'missing':>7}  size  [Android lists]")
    full = 0
    for r in report:
        ok = r["covered"] == r["entries"]
        full += ok
        src = ", ".join(sorted(r["sources"]))
        print(f"{r['name'][:48]:48} {r['entries']:7} {r['covered']:7} {r['other']:6} {r['missing']:7}  "
              f"{mb(r['bytes'])}{'  FULL' if ok else ''}  [{src[:80]}]")
    te = sum(r["entries"] for r in report)
    tc = sum(r["covered"] for r in report)
    tb = sum(r["bytes"] for r in report)
    tcb = sum(r["covered_bytes"] for r in report)
    print(f"total: {len(report)} iOS lists, {full} fully covered; entries {tc}/{te} covered "
          f"({100 * tc / te if te else 0:.1f}%), {mb(tcb)} of {mb(tb)}; "
          f"other md5 {sum(r['other'] for r in report)}, missing {sum(r['missing'] for r in report)}")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ios_list", "path", "md5", "download_size", "status", "android_lists"])
            w.writerows(rows)
        print(f"wrote {a.csv} ({len(rows)} rows)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("coverage", help="compare the iOS lists with the Android lists")
    p.add_argument("--ios", required=True, help=".ipa or a folder with the iOS asset_list_*.txt")
    p.add_argument("--android", required=True, help=".apk or a folder with the Android asset_list_*.txt")
    p.add_argument("--csv", help="write one line per iOS entry here")
    p.add_argument("--list", action="append", help="only this iOS list (name without .txt); repeatable")
    p = sub.add_parser("build", help="write the iOS packs from Android data")
    p.add_argument("--ios", required=True, help=".ipa or a folder with the iOS asset_list_*.txt")
    p.add_argument("--android-lists", help="folder (or .apk) with the Android lists of the --packs")
    p.add_argument("--depot", action="append", help="folder of unpacked files (files/.depot); repeatable")
    p.add_argument("--packs", help="folder holding rr3/live/<list>/<md5>.bin (Android packs)")
    p.add_argument("--ipa", help="the .ipa, for its own copies of files")
    p.add_argument("--out", required=True, help="output folder (gets rr3/live/...)")
    p.add_argument("--list", action="append", help="only this iOS list (name without .txt); repeatable")
    p.add_argument("--dry-run", action="store_true", help="find and report, write nothing")
    p.add_argument("--csv", help="write the entries not found here")
    p.add_argument("--fill", help="comma-separated folders whose missing entries are written as zeros, "
                   "e.g. gui_assets/480x320,gui_assets/960x640")
    p.add_argument("--fill-guard", help="comma-separated folders: fill an entry only if the same file is "
                   "listed under each (e.g. gui_assets/960x640)")
    p.add_argument("--filled-csv", help="write the entries filled with zeros here")
    p = sub.add_parser("pick", help="take only the needed files from a full iOS asset set")
    p.add_argument("--need", required=True, help="CSV: path, md5, download_size, unpacked_size")
    p.add_argument("--from", dest="src", action="append", required=True,
                   help="iOS asset set: a zip or a folder; repeatable")
    p.add_argument("--out", required=True, help="zip to write (unpacked files at their list paths)")
    p.add_argument("--csv", help="write the rows still not found here")
    p = sub.add_parser("cache", help="write asset_list_base.txtCache.txt for the files in a folder")
    p.add_argument("--ios", required=True, help=".ipa or a folder with the iOS asset_list_*.txt")
    p.add_argument("--files", required=True, help="the folder that will be the phone's Library/Caches")
    p.add_argument("--out", required=True, help="cache file to write (asset_list_base.txtCache.txt)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--client", type=int, help="client-number line (default: the iOS lists' header)")
    g.add_argument("--like", help="an existing asset_list_base.txtCache.txt: take its client number")
    p.add_argument("--list", action="append", help="only this iOS list (name without .txt); repeatable")
    p.add_argument("--size-only", action="store_true", help="check sizes only, not md5s (faster, weaker)")
    p.add_argument("--csv", help="write the entries not named here")
    a = ap.parse_args(argv)
    return {"coverage": cmd_coverage, "build": cmd_build, "pick": cmd_pick, "cache": cmd_cache}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
