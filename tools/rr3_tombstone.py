#!/usr/bin/env python3
"""Read a native crash tombstone from the game log (issue #904).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

log-dex (tools/rr3_log_dex.py, docs/game-log.md) saves Android's
tombstone, a protobuf file, as tombstone.pb inside the player's
rr3-crash-<time>.zip (Android 12+). This prints it the way `logcat -b
crash` shows a crash: signal, fault address, abort message, causes and
the crashing thread's backtrace. Every frame in libRealRacing3.so whose
address falls inside a lib patch site (tables/lib-patch-sites.csv) is
marked with the tool and patch(es) that write there, so a crash in one of
our patches shows at once. The table lists every variant of every tool;
which of them are in the player's build is in tables/builds.csv.

Python only, no outside packages. The field numbers are AOSP's
system/core/debuggerd/proto/tombstone.proto (Android 12 to 15): Tombstone
arch 1, build_fingerprint 2, timestamp 4, pid 5, tid 6, uid 7,
command_line 9, signal_info 10, abort_message 14, causes 15, threads 16
(map), log_buffers 18 (log-dex leaves it out), process_uptime 20.
Not checked against a real tombstone from a phone yet.

Usage:
  rr3_tombstone.py FILE                (tombstone.pb, or the rr3-crash-*.zip)
  rr3_tombstone.py FILE --all-threads  (every thread's backtrace)
  rr3_tombstone.py FILE --table PATH   (another lib-patch-sites.csv)
  rr3_tombstone.py FILE --report       (a zip: also print its report.txt)
"""
import argparse
import csv
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "..", "tables", "lib-patch-sites.csv")
LIB = "libRealRacing3.so"
ARCH = {0: "arm", 1: "arm64", 2: "x86", 3: "x86_64", 4: "riscv64"}


# ---------- protobuf (wire format only) ----------

def _varint(b, i):
    v = s = 0
    while True:
        if i >= len(b) or s > 63:
            raise ValueError("bad varint")
        c = b[i]
        i += 1
        v |= (c & 0x7f) << s
        s += 7
        if c < 0x80:
            return v, i


def fields(b):
    """{field number: [values]}: ints for varint/fixed, bytes for length-delimited."""
    out = {}
    i = 0
    while i < len(b):
        key, i = _varint(b, i)
        f, t = key >> 3, key & 7
        if t == 0:
            v, i = _varint(b, i)
        elif t == 1:
            if i + 8 > len(b):
                raise ValueError("short fixed64")
            v, i = int.from_bytes(b[i:i + 8], "little"), i + 8
        elif t == 5:
            if i + 4 > len(b):
                raise ValueError("short fixed32")
            v, i = int.from_bytes(b[i:i + 4], "little"), i + 4
        elif t == 2:
            n, i = _varint(b, i)
            if i + n > len(b):
                raise ValueError("short field")
            v, i = bytes(b[i:i + n]), i + n
        else:
            raise ValueError(f"wire type {t}")
        out.setdefault(f, []).append(v)
    return out


def _one(m, f, default=None):
    return m[f][-1] if f in m else default


def _str(m, f):
    v = _one(m, f, b"")
    return v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v)


def _int32(m, f):
    v = _one(m, f, 0)
    v &= (1 << 64) - 1
    return v - (1 << 64) if v >= 1 << 63 else v


# ---------- the tombstone ----------

def parse(data):
    t = fields(data)
    sig = fields(_one(t, 10, b""))
    threads = {}
    for entry in t.get(16, []):
        e = fields(entry)
        th = fields(_one(e, 2, b""))
        frames = []
        for fr in th.get(4, []):
            f = fields(fr)
            frames.append({"rel_pc": _one(f, 1, 0), "pc": _one(f, 2, 0), "function": _str(f, 4),
                           "function_offset": _one(f, 5, 0), "file": _str(f, 6),
                           "file_map_offset": _one(f, 7, 0), "build_id": _str(f, 8)})
        tid = _int32(th, 1) or _one(e, 1, 0)
        threads[tid] = {"id": tid, "name": _str(th, 2), "frames": frames,
                        "notes": [x.decode("utf-8", "replace") for x in th.get(7, [])]}
    return {
        "arch": ARCH.get(_one(t, 1, 0), str(_one(t, 1, 0))),
        "fingerprint": _str(t, 2), "timestamp": _str(t, 4),
        "pid": _one(t, 5, 0), "tid": _one(t, 6, 0), "uid": _one(t, 7, 0),
        "command_line": [x.decode("utf-8", "replace") for x in t.get(9, [])],
        "uptime": _one(t, 20, 0),
        "signal": {"number": _int32(sig, 1), "name": _str(sig, 2), "code": _int32(sig, 3),
                   "code_name": _str(sig, 4), "has_fault": bool(_one(sig, 8, 0)), "fault": _one(sig, 9, 0)},
        "abort": _str(t, 14),
        "causes": [_str(fields(c), 1) for c in t.get(15, [])],
        "threads": threads,
        "log_buffers": len(t.get(18, [])),
    }


def read_table(path=TABLE):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((int(r["start"], 16), int(r["end"], 16), r["tool"], r["patch"]))
    return rows


def sites_at(rows, addr):
    """{tool: [patches]} whose site holds addr (start <= addr < end)."""
    hit = {}
    for start, end, tool, patch in rows:
        if start <= addr < end and patch not in hit.setdefault(tool, []):
            hit[tool].append(patch)
    return hit


def frame_line(n, f, rows):
    name = f["file"] or "?"
    s = f"  #{n:02d} pc {f['rel_pc']:016x}  {name}"
    if f["file_map_offset"]:
        s += f" (offset 0x{f['file_map_offset']:x})"
    if f["function"]:
        s += f" ({f['function']}+{f['function_offset']})"
    if f["build_id"]:
        s += f" (BuildId: {f['build_id']})"
    if LIB in name and rows is not None:
        hit = sites_at(rows, f["rel_pc"])
        if hit:
            s += "\n        <- PATCH SITE: " + "; ".join(f"{t} ({', '.join(p)})" for t, p in sorted(hit.items()))
    return s


def show(tb, rows, all_threads=False):
    out = []
    out.append(f"Build fingerprint: '{tb['fingerprint']}'")
    out.append(f"Timestamp: {tb['timestamp']}")
    out.append(f"Process uptime: {tb['uptime']}s")
    out.append(f"ABI: '{tb['arch']}'")
    crashed = tb["threads"].get(tb["tid"], {"name": "?", "frames": [], "notes": []})
    out.append(f"pid: {tb['pid']}, tid: {tb['tid']}, name: {crashed['name']}  >>> "
               f"{' '.join(tb['command_line']) or '?'} <<<")
    out.append(f"uid: {tb['uid']}")
    s = tb["signal"]
    line = f"signal {s['number']} ({s['name'] or '?'}), code {s['code']} ({s['code_name'] or '?'})"
    line += f", fault addr 0x{s['fault']:x}" if s["has_fault"] else ", fault addr --------"
    out.append(line)
    if tb["abort"]:
        out.append(f"Abort message: '{tb['abort']}'")
    for c in tb["causes"]:
        out.append(f"Cause: {c}")
    order = [tb["tid"]] + ([t for t in sorted(tb["threads"]) if t != tb["tid"]] if all_threads else [])
    hits = 0
    for tid in order:
        th = tb["threads"].get(tid)
        if th is None:
            continue
        out.append("")
        out.append(f"backtrace (tid {tid}, \"{th['name']}\"{', crashed' if tid == tb['tid'] else ''}):")
        for note in th["notes"]:
            out.append(f"  NOTE: {note}")
        for n, f in enumerate(th["frames"]):
            fl = frame_line(n, f, rows)
            hits += "PATCH SITE" in fl
            out.append(fl)
    out.append("")
    if rows is None:
        out.append("patch sites: not checked (no table)")
    elif hits:
        out.append(f"patch sites: {hits} frame(s) inside a lib patch site (marked above); "
                   "check which of those patches the player's build has (tables/builds.csv)")
    else:
        out.append("patch sites: no frame inside a lib patch site")
    if tb["log_buffers"]:
        out.append(f"(the file also holds {tb['log_buffers']} log buffer(s), not printed)")
    return "\n".join(out) + "\n"


def load(path, report=False):
    """The tombstone bytes from a .pb or a crash zip (and report.txt, if asked)."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            rep = z.read("report.txt").decode("utf-8", "replace") if report and "report.txt" in names else None
            if "tombstone.pb" not in names:
                raise SystemExit(f"{path}: no tombstone.pb in it (not a native crash, or Android 11): "
                                 + ", ".join(names))
            return z.read("tombstone.pb"), rep
    with open(path, "rb") as f:
        return f.read(), None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="tombstone.pb or an rr3-crash-*.zip")
    ap.add_argument("--all-threads", action="store_true", help="every thread's backtrace")
    ap.add_argument("--table", default=TABLE, help="lib-patch-sites.csv (default: the repo's)")
    ap.add_argument("--report", action="store_true", help="a zip: print its report.txt first")
    args = ap.parse_args(argv)
    data, rep = load(args.file, args.report)
    try:
        tb = parse(data)
    except ValueError as e:
        raise SystemExit(f"{args.file}: not a tombstone protobuf ({e})")
    rows = read_table(args.table) if args.table and os.path.isfile(args.table) else None
    if rep:
        sys.stdout.write(rep.split("\n--- logcat")[0].rstrip("\n") + "\n\n")
    sys.stdout.write(show(tb, rows, args.all_threads))
    return 0


if __name__ == "__main__":
    sys.exit(main())
