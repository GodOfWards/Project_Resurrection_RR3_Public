#!/usr/bin/env python3
"""No crash when VP is added to a round with an empty listener, in
libRealRacing3.so (v14.0.1, arm64, develified build). Issue #648, v1.
Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Based on PhilouFox's mod (Discord, 2026-11-13); re-made by Project
Resurrection as our own patch. A mod's tool, so it lives in tools/mods/
(tools/mods/README.md); same rules as every patch tool.

RoundState's add-VP routine 0x9b4848 (this, amount, type) adds the amount
to VP Other (+0x98, type 1) or VP Permanent (+0x80, type 0), then calls
every listener in its std::list of std::function at this+8. An empty
std::function went to 0x9b4980, `bl` std::__throw_bad_function_call: the
game crashed. That is what happens when the debug menu's Championships >
Season > Round > Add VP is tapped (0xa81aa8, PhilouFox's report). v1
skips an empty listener and goes on with the next one:

  0x9b494c  cbz x0, 0x9b4980  -> cbz x0, 0x9b495c   (b40001a0 -> b4000080)

Every VP award goes through 0x9b4848 (series rewards 0x9d3fd8, the round
hub 0xa316e8, EventMapScreen 0xb882a4, the debug menu 0xa81aa8, the ImGui
inspector 0x9b43e4). A non-empty listener is called exactly as before.

Research: analysis/philoufox-lib.md. Guide: docs/add-vp.md.

Usage:
  rr3_vp_listener.py check LIB
  rr3_vp_listener.py patch IN OUT [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 1

# (site, develified word, patched word)
SITES = [
    (0x9B494C, 0xB40001A0, 0xB4000080),   # cbz x0, 0x9b4980 (throw) -> cbz x0, 0x9b495c (next listener)
]


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def state(d):
    """0 develified, 1 patched (v1), None unrecognised."""
    words = [struct.unpack_from("<I", d, s)[0] for s, _, _ in SITES]
    if words == [o for _, o, _ in SITES]:
        return 0
    if words == [n for _, _, n in SITES]:
        return 1
    return None


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised.
    v1 is 'vp-listener' (only revisions carry @vN)."""
    s = state(d)
    return None if s is None else ("vp-listener" if s else "")


def describe(d):
    return {0: "develified", 1: f"patched v{VERSION}"}.get(state(d), "unrecognised")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--restore", action="store_true", help="put the develified instruction back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("vp-listener: unexpected bytes: not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(f"vp-listener (adding VP skips an empty listener instead of crashing): {describe(d)}")
        return
    for site, develified, patched in SITES:
        struct.pack_into("<I", d, site, develified if a.restore else patched)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: vp-listener {describe(d)}")


if __name__ == "__main__":
    main()
