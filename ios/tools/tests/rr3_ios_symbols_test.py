#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_symbols.py on a made-up Mach-O (no game file):
a hand-built export trie with a reachable root, an orphaned subtree (its
parent lost) and a re-export; the rebuilt table holds the orphan's names
with "?" for the lost prefix, their addresses (+0x100000000), no re-export,
and the CSV header.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_symbols_test.py
"""
import csv
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_symbols as S  # noqa: E402


def uleb(v):
    out = b""
    while True:
        b = v & 0x7F
        v >>= 7
        out += bytes([b | (0x80 if v else 0)])
        if not v:
            return out


def trie():
    """root -> "_main" (0x1000); orphan subtree: "ZN2cc3FooEv" (0x2000) -> children
    "a" (0x3000), "b" (re-export)."""
    t = bytearray(512)
    def put(at, term, kids):
        b = b""
        if term is None:
            b += b"\0"
        elif term == "re":
            body = uleb(8) + uleb(1) + b"\0"
            b += uleb(len(body)) + body
        else:
            body = uleb(0) + uleb(term)
            b += uleb(len(body)) + body
        b += bytes([len(kids)])
        for lab, off in kids:
            b += lab + b"\0" + uleb(off)
        t[at:at + len(b)] = b
    put(0, None, [(b"_main", 32)])
    put(32, 0x1000, [])
    put(64, 0x2000, [(b"a", 128), (b"b", 160)])       # orphan: nothing points to 64
    put(128, 0x3000, [])
    put(160, "re", [])
    # the lost parent of 64 (as in RR3): its label "Z" + NUL + offset 64 are still there,
    # but the bytes before them no longer parse as a node
    t[200:205] = b"\xff\xff" + b"Z\x00" + bytes([64])
    return bytes(t)


def macho(tr):
    hdr = struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, 2, 1, 48, 0, 0)
    off = 32 + 48
    cmd = struct.pack("<II", S.LC_DYLD_INFO_ONLY, 48) + struct.pack("<10I", 0, 0, 0, 0, 0, 0, 0, 0, off, len(tr))
    return hdr + cmd + tr


def main():
    d = macho(trie())
    assert S.export_trie(d) == (80, 512)
    rows = set(S.rebuild(d))
    assert (0x100002000, "?") in rows and (0x100003000, "?a") in rows, rows
    assert not any(n.endswith("b") for _, n in rows), "re-export skipped"
    with tempfile.TemporaryDirectory() as tmp:
        exe, out = os.path.join(tmp, "x"), os.path.join(tmp, "s.csv")
        open(exe, "wb").write(d)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            assert S.main([exe, "--out", out]) == 0
        r = list(csv.reader(open(out)))
        assert r[0] == ["address", "symbol", "demangled"] and ["0x100003000", "?a", ""] in r, r
    print("rr3_ios_symbols_test: OK")


if __name__ == "__main__":
    main()
