#!/usr/bin/env python3
"""Rebuild the symbol names left in RR3 iOS's export trie
(RealRacing3 14.0.1) and write ios/tables/ios-symbols.csv.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-06, issue #399). Research tool: reads the executable,
changes nothing.

The executable's export trie (LC_DYLD_INFO_ONLY export_off / export_size,
930 KB) reaches only 86 symbols from its root, but its old nodes are still
there with nothing pointing to them. This tool finds every node that
parses as a trie node (terminal size, flags, address, then child labels
and offsets, all inside the trie), keeps the ones no other node points to
as roots, and walks them. Each path from such a root gives a name whose
first characters (the labels of the lost upper nodes) are unknown: the
table writes them as "?". So "?ZN2cc10BinaryBlob8PackDataEPKvj" is the
mangled "__ZN2cc10BinaryBlob8PackDataEPKvj" and "?BJC_CLASS_$_Foo" is
"_OBJC_CLASS_$_Foo". Addresses are vmaddrs (file offset + 0x100000000 for
__TEXT). Re-exports are skipped.

Checked against addresses proven by other means (2026-11-06): hmac_sha256
0x1012b6c80, cc::BinaryBlob::PackData 0x101726078,
cc::social::MemberManager::GetMemberName 0x1016e6b88,
cc::sync::ManagerV34::PackBlobHeader 0x10170c4d8: all match. A name is a
lead, not a proof: confirm a function by its code before patching it.

Columns: address, symbol (with the "?"), demangled (for "?Z…" names,
"_Z…" through llvm-cxxfilt / c++filt when one is installed; else empty).

Usage:
  rr3_ios_symbols.py EXE [--out ios/tables/ios-symbols.csv]
"""
import argparse
import csv
import os
import re
import shutil
import struct
import subprocess
import sys

LC_DYLD_INFO_ONLY = 0x80000022
LC_DYLD_EXPORTS_TRIE = 0x80000033
BASE = 0x100000000
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "tables", "ios-symbols.csv")


def export_trie(d):
    """(file offset, size) of the export trie from the load commands."""
    if struct.unpack_from("<I", d, 0)[0] != 0xFEEDFACF:
        raise SystemExit("not a thin 64-bit Mach-O")
    ncmds = struct.unpack_from("<I", d, 16)[0]
    off = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", d, off)
        if cmd == LC_DYLD_INFO_ONLY:
            eo, es = struct.unpack_from("<II", d, off + 40)
            return eo, es
        if cmd == LC_DYLD_EXPORTS_TRIE:
            eo, es = struct.unpack_from("<II", d, off + 8)
            return eo, es
        off += size
    raise SystemExit("no export trie")


def uleb(t, p):
    r = s = 0
    while True:
        c = t[p]
        p += 1
        r |= (c & 0x7F) << s
        s += 7
        if c < 0x80 or s > 35:
            return r, p


def node(t, n):
    """(terminal address or 're' or None, [(label, child offset)]) or None."""
    try:
        ts, p = uleb(t, n)
        if ts > 30:
            return None
        term = None
        if ts:
            fl, q = uleb(t, p)
            term = "re" if fl & 8 else uleb(t, q)[0]
        p += ts
        cnt = t[p]
        p += 1
        if cnt > 80:
            return None
        kids = []
        for _ in range(cnt):
            e = t.index(b"\0", p, p + 4000)
            lab = t[p:e]
            if not lab or not all(32 < x < 127 for x in lab):
                return None
            p = e + 1
            c, p = uleb(t, p)
            if c >= len(t):
                return None
            kids.append((lab, c))
        if term is None and not kids:
            return None
        return term, kids
    except (IndexError, ValueError):
        return None


def rebuild(d):
    """Sorted [(address, name)] from the trie's orphaned nodes."""
    off, size = export_trie(d)
    t = d[off:off + size]
    cand = set()                         # child offsets that follow a label's NUL
    for m in re.finditer(rb"[\x21-\x7e]\x00([\x80-\xff]{0,3}[\x00-\x7f])", t):
        v, _ = uleb(t, m.start(1))
        if v < len(t):
            cand.add(v)
    nodes = {c: n for c in cand if (n := node(t, c))}
    pointed = {k for n in nodes.values() for _, k in n[1]}
    roots = [c for c in nodes if c not in pointed]
    out = set()
    for r in roots:
        stack = [(r, b"?")]
        while stack:
            n, pre = stack.pop()
            if n not in nodes:
                nodes[n] = node(t, n)
            if not nodes[n]:
                continue
            term, kids = nodes[n]
            if term not in (None, "re"):
                out.add((term + BASE, pre.decode("latin-1")))
            for lab, k in kids:
                stack.append((k, pre + lab))
    return sorted(out)


def demangle(names):
    tool = shutil.which("llvm-cxxfilt") or shutil.which("c++filt")
    if not tool:
        return {}
    todo = [n for n in names if n.startswith("?Z")]
    res = subprocess.run([tool], input="\n".join("_" + n[1:] for n in todo), capture_output=True, text=True).stdout
    return {n: dm for n, dm in zip(todo, res.split("\n")) if dm and dm != "_" + n[1:]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("exe")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    d = open(a.exe, "rb").read()
    rows = rebuild(d)
    dm = demangle([n for _, n in rows])
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["address", "symbol", "demangled"])
        for addr, n in rows:
            w.writerow([f"0x{addr:x}", n, dm.get(n, "")])
    print(f"{len(rows)} symbols ({len(dm)} demangled) -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
