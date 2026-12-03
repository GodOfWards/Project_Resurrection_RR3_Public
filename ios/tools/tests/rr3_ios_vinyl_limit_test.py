#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_vinyl_limit.py (the iOS port of
tools/rr3_vinyl_limit.py v1).

Synthetic Mach-O (no game file): round trip (default 300 ->
'vinyl-limit=300'), --limit 51 / 500 / 1000 and re-patching, limits out
of 51..1000 refused, unknown bytes refused (value or the 16 bytes before
it), --restore gives the original bytes back.

With the real executable (optional, `RR3_IOS_I00=path/to/i00`): the
i00 md5 is 07616e0d...; the nine readers of 0x102347c10 are the
`adrp/add` pairs listed in the tool (the same nine as Android); patch ->
'vinyl-limit=300', only 4 bytes differ, --restore gives i00's md5 again.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_vinyl_limit_test.py
"""
import hashlib
import os
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_vinyl_limit as tool  # noqa: E402

c = u.c
READERS = [0x100235EAC, 0x100237164, 0x100237C68, 0x10023982C, 0x10023A344,
           0x1002F60A0, 0x1002F63C8, 0x1002F64D8, 0x1002F6634]


def readers(d):
    """Every adrp+add in __text that gives SITE (i00 layout)."""
    t0, ts = 0x4000, 0x226908C
    w = struct.unpack_from("<%dI" % (ts // 4), d, t0)
    found = []
    for i, ins in enumerate(w[:-1]):
        if ins & 0x9F000000 != 0x90000000:
            continue
        pc = c.BASE + t0 + i * 4
        imm = ((ins >> 29) & 3) | (((ins >> 5) & 0x7FFFF) << 2)
        imm -= (1 << 21) if imm & (1 << 20) else 0
        n = w[i + 1]
        if (pc & ~0xFFF) + (imm << 12) == tool.SITE & ~0xFFF and n & 0xFFC00000 == 0x91000000 \
                and (n >> 5) & 31 == ins & 31 and (n >> 10) & 0xFFF == tool.SITE & 0xFFF:
            found.append(pc)
    return found


def synthetic():
    u.round_trip(tool, u.args(limit=300), "vinyl-limit=300")
    d = c.fake([tool])
    for n in (51, 500, 1000, 300):
        c.patch(tool, d, ["vinyl-limit"], u.args(limit=n))
        assert c.contents(tool, d) == f"vinyl-limit={n}"
        assert struct.unpack("<i", c.get(d, tool.SITE, 4))[0] == n
    assert c.get(d, tool.SITE, 4) == bytes.fromhex("2c010000")
    for bad in (50, 0, -1, 1001, None):
        u.refuses(lambda: c.patch(tool, c.fake([tool]), ["vinyl-limit"], u.args(limit=bad)), f"limit {bad}")
    u.foreign(tool)
    d = c.fake([tool])
    c.put(d, tool.SITE - 4, b"\x01")                 # bytes before the value
    assert c.contents(tool, d) is None
    d = c.fake([tool])
    c.put(d, tool.SITE, struct.pack("<i", 2000))     # out of range: not ours
    assert c.contents(tool, d) is None


def real(path):
    d = bytearray(open(path, "rb").read())
    assert hashlib.md5(d).hexdigest() == c.ORIGINAL_MD5, "not i00"
    assert readers(d) == READERS, [hex(x) for x in readers(d)]
    assert c.contents(tool, d) == ""
    orig = bytes(d)
    c.patch(tool, d, ["vinyl-limit"], u.args(limit=tool.DEFAULT))
    assert c.contents(tool, d) == "vinyl-limit=300"
    o = c.off(tool.SITE)
    assert len(d) == len(orig) and d[:o] == orig[:o] and d[o + 4:] == orig[o + 4:]   # only the int32
    assert orig[o:o + 4] == bytes.fromhex("32000000") and d[o:o + 4] == bytes.fromhex("2c010000")
    c.patch(tool, d, ["vinyl-limit"], u.args(), restore=True)
    assert hashlib.md5(d).hexdigest() == c.ORIGINAL_MD5
    print("  real i00: nine readers found, patch/restore OK")


def main():
    synthetic()
    if os.environ.get("RR3_IOS_I00"):
        real(os.environ["RR3_IOS_I00"])
    print("rr3_ios_vinyl_limit_test: OK")


if __name__ == "__main__":
    main()
