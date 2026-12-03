#!/usr/bin/env python3
"""Shared code for the iOS patch tools (ios/tools/rr3_ios_*.py).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The target is the decrypted `Payload/RealRacing3.app/RealRacing3` of the
14.0.1 IPA (thin arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5,
build i00 in ios/tables/builds.csv). __TEXT is at vmaddr 0x100000000 with
file offset 0, so file offset = address - 0x100000000. Any change breaks
the code signature: the IPA is re-signed after patching.

Each tool is one feature, like the Android tools in tools/. A tool lists
its parts in PARTS: name -> Part. A Part knows its sites, reads its state
from the bytes ("original", "patched" or something else) with an optional
detail (a host, a mode, a version), writes or restores itself, and can
plant its original bytes in a synthetic file for the tests. A tool's
contents() gives its entry of the `patches` column for
ios/tools/rr3_ios_build.py, in the Android tools' format: NAME alone, or
NAME=part+part, a part's option after `=`, a revision as `@v2`, a custom
URL as ` url=URL` (#1366).
"""
import argparse
import hashlib
import struct
import sys

BASE = 0x100000000
ORIGINAL_MD5 = "07616e0d167ff131019fb0cb305e37e5"
MACHO_ARM64 = b"\xcf\xfa\xed\xfe" + struct.pack("<I", 0x0100000C)

MOV_W8_1 = struct.pack("<I", 0x52800028)
MOV_W0_1 = struct.pack("<I", 0x52800020)
NOP = struct.pack("<I", 0xD503201F)


def off(addr):
    return addr - BASE


def get(d, addr, n):
    return bytes(d[off(addr):off(addr) + n])


def put(d, addr, b):
    d[off(addr):off(addr) + len(b)] = b


def is_target(d):
    return bytes(d[:8]) == MACHO_ARM64


class Part:
    """A part made of fixed (address, original, patched) byte sites."""

    def __init__(self, sites, versions=None):
        self.sites = sites
        self.versions = versions or {}      # optional {label: sites} of older revisions

    def state(self, d):
        st = set()
        for a, old, new in self.sites:
            cur = get(d, a, len(old))
            st.add("original" if cur == old else "patched" if cur == new else "unknown")
        if len(st) == 1:
            return st.pop(), None
        return "mixed", None

    def apply(self, d, args, restore):
        for a, old, new in self.sites:
            put(d, a, old if restore else new)

    def plant(self, d):
        for a, old, _ in self.sites:
            put(d, a, old)

    def end(self):
        return max(a + len(old) for a, old, _ in self.sites)


class StringPart:
    """A NUL-terminated string replaced in place (a host name)."""

    def __init__(self, addr, orig, maxlen, exact=False, opt="--host"):
        self.addr, self.orig, self.maxlen, self.exact, self.opt = addr, orig, maxlen, exact, opt

    def state(self, d):
        cur = get(d, self.addr, len(self.orig) + 1)
        if cur == self.orig + b"\0":
            return "original", None
        text = cur.split(b"\0")[0]
        if cur[len(self.orig)] == 0 and text and all(0x21 <= c < 0x7f for c in text) \
                and not any(cur[len(text):]):
            return "patched", text.decode()
        return "unknown", None

    def write(self, d, text, restore):
        if restore:
            put(d, self.addr, self.orig)
            return
        b = check_host(text, self.maxlen, self.exact, self.opt)
        put(d, self.addr, b + b"\0" * (len(self.orig) - len(b)))

    def plant(self, d):
        put(d, self.addr, self.orig + b"\0")

    def end(self):
        return self.addr + len(self.orig) + 1


def check_host(host, n, exact=False, opt="--host"):
    if host is None:
        raise SystemExit(f"{opt} is needed")
    b = host.encode("ascii", "replace")
    if exact and len(b) != n:
        raise SystemExit(f"{opt} must be exactly {n} characters, got {len(b)}")
    if not 1 <= len(b) <= n:
        raise SystemExit(f"{opt} must be 1..{n} characters, got {len(b)}")
    if any(not 0x21 <= c < 0x7f for c in b) or any(ch in host for ch in "/:%"):
        raise SystemExit(f"{opt}: a bare host name (no scheme, port, path or %)")
    return b


def states(tool, d):
    """{part: (state, detail)} for every part of a tool."""
    return {p: tool.PARTS[p].state(d) for p in tool.PARTS}


def contents(tool, d):
    """The tool's `patches` entry: '' none of it, None unrecognised bytes."""
    s = states(tool, d)
    if any(st not in ("original", "patched") for st, _ in s.values()):
        return None
    on = [(p, det) for p, (st, det) in s.items() if st == "patched"]
    if not on:
        return ""
    if len(tool.PARTS) == 1:
        det = on[0][1]
        return tool.NAME + ((det if det.startswith(("@", " ")) else f"={det}") if det else "")
    if len(on) == len(tool.PARTS) and getattr(tool, "ALL_AS_NAME", False):
        return tool.NAME
    # a detail starting with "@" is a revision: "sync@v2=HOST:PORT" (as Android);
    # one starting with " " is added as it is: "prr-tile@v1 url=URL" (#1366, as Android's #1358)
    return tool.NAME + "=" + "+".join(p + ((det if det.startswith(("@", " ")) else f"={det}") if det else "")
                                      for p, det in on)


def patch(tool, d, parts, args, restore=False):
    """Check every named part is original or ours, then write or restore."""
    for p in parts:
        st, _ = tool.PARTS[p].state(d)
        if st not in ("original", "patched"):
            raise SystemExit(f"{tool.NAME} {p}: sites are {st}; not the expected binary")
    for p in parts:
        tool.PARTS[p].apply(d, args, restore)


def plant(tools, d):
    """Write every tool's original bytes into a synthetic file (tests)."""
    for t in tools:
        for part in t.PARTS.values():
            part.plant(d)


def fake(tools):
    """A synthetic thin arm64 Mach-O big enough for every site (tests)."""
    end = max(part.end() for t in tools for part in t.PARTS.values())
    d = bytearray(off(end) + 64)
    d[:8] = MACHO_ARM64
    plant(tools, d)
    return d


def main(tool, argv=None):
    """`check EXE` and `patch IN OUT [--parts ...] [--restore]` for a tool."""
    ap = argparse.ArgumentParser(description=tool.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("exe")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--parts", default=",".join(tool.DEFAULT_PARTS),
                   help="comma-separated: " + ", ".join(tool.PARTS))
    p.add_argument("--restore", action="store_true", help="write the original bytes back")
    if hasattr(tool, "add_args"):
        tool.add_args(p)
    a = ap.parse_args(argv)

    path = a.exe if a.cmd == "check" else a.inp
    d = bytearray(open(path, "rb").read())
    if not is_target(d):
        raise SystemExit("not a thin arm64 Mach-O")
    md5 = hashlib.md5(d).hexdigest()
    print(f"{path}: md5 {md5}{' (i00, clean 14.0.1)' if md5 == ORIGINAL_MD5 else ''}")
    if a.cmd == "check":
        for part, (st, det) in states(tool, d).items():
            print(f"  {tool.NAME} {part:10} {st}{f' ({det})' if det and st == 'patched' else ''}")
        return 0
    parts = [x.strip() for x in a.parts.split(",") if x.strip()]
    bad = [x for x in parts if x not in tool.PARTS]
    if bad:
        raise SystemExit(f"unknown part(s): {', '.join(bad)}; choose from {', '.join(tool.PARTS)}")
    patch(tool, d, parts, a, a.restore)
    open(a.out, "wb").write(d)
    print(f"{a.out}: md5 {hashlib.md5(d).hexdigest()}  {contents(tool, d) or '(none of ' + tool.NAME + ')'}")
    print("Re-sign the IPA before installing.")
    return 0


if __name__ == "__main__":
    sys.exit("a helper module: run one of the ios/tools/rr3_ios_*.py tools")
