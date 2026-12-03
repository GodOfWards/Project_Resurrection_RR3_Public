#!/usr/bin/env python3
"""Make an APK zip that Windows PowerShell edited readable by Android again.

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Why (b59, 2026-11-19): docs/build-pc.md edits develified.apk with .NET's
ZipArchive in Update mode. For entries it copies unchanged, Windows
PowerShell 5.1 keeps general-purpose flag bit 3 ("a data descriptor follows
the data") but writes no data descriptor. develified.apk has 751 such
entries (classes.dex among them). Android then refuses the APK at start:
"Failed to extract 'classes.dex' ... Inconsistent information", and the
game closes at once. Termux's `zip` is not affected.

The local headers already hold the right CRC and sizes, so this tool
clears bit 3 in the local header and the central directory of every entry
that has the flag, no descriptor after its data, and local CRC and sizes
equal to the central directory's. Any other entry is left as it is and
counted. It checks every entry's CRC afterwards.

Run it on the UNSIGNED zip, then zipalign and apksigner (signing covers the
zip bytes). v1.

Usage:
  rr3_apk_zipfix.py check APK       count entries with the stray flag
  rr3_apk_zipfix.py fix IN OUT      write OUT with the flag cleared
"""
import argparse
import struct
import sys
import zipfile

VERSION = "1"


def scan(d):
    """Yield (cd_pos, local_pos, flag, fixable) for every entry with bit 3."""
    eocd = d.rfind(b"PK\x05\x06")
    if eocd < 0:
        raise SystemExit("not a zip (no end of central directory)")
    cd_size, cd_off = struct.unpack("<II", d[eocd + 12:eocd + 20])
    p = cd_off
    while p < cd_off + cd_size:
        if d[p:p + 4] != b"PK\x01\x02":
            raise SystemExit(f"bad central directory entry at {p:#x}")
        flag, = struct.unpack("<H", d[p + 8:p + 10])
        crc, cs, us = struct.unpack("<III", d[p + 16:p + 28])
        nl, el, cl = struct.unpack("<HHH", d[p + 28:p + 34])
        lo, = struct.unpack("<I", d[p + 42:p + 46])
        if flag & 8:
            lcrc, lcs, lus = struct.unpack("<III", d[lo + 14:lo + 26])
            lnl, lel = struct.unpack("<HH", d[lo + 26:lo + 30])
            end = lo + 30 + lnl + lel + cs
            has_dd = d[end:end + 4] in (b"PK\x07\x08", struct.pack("<I", crc))
            yield p, lo, flag, (not has_dd and (lcrc, lcs, lus) == (crc, cs, us))
        p += 46 + nl + el + cl


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("apk")
    f = sub.add_parser("fix")
    f.add_argument("inp")
    f.add_argument("out")
    a = ap.parse_args()
    if a.cmd == "check":
        d = open(a.apk, "rb").read()
        rows = list(scan(d))
        bad = sum(1 for r in rows if r[3])
        print(f"stray data-descriptor flag: {bad} entries" +
              (f"; {len(rows) - bad} with a real descriptor" if len(rows) > bad else "") +
              ("  -> run fix before signing" if bad else "  (ok)"))
        sys.exit(1 if bad else 0)
    d = bytearray(open(a.inp, "rb").read())
    fixed = kept = 0
    for p, lo, flag, ok in list(scan(bytes(d))):
        if ok:
            lflag, = struct.unpack("<H", d[lo + 6:lo + 8])
            struct.pack_into("<H", d, lo + 6, lflag & ~8)
            struct.pack_into("<H", d, p + 8, flag & ~8)
            fixed += 1
        else:
            kept += 1
    open(a.out, "wb").write(d)
    bad = zipfile.ZipFile(a.out).testzip()
    print(f"cleared bit 3 on {fixed} entries, left {kept}; testzip: {'ok' if bad is None else 'BAD ' + bad}")
    sys.exit(0 if bad is None else 1)


if __name__ == "__main__":
    main()
