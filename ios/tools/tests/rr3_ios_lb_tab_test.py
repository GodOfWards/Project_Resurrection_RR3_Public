#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_lb_tab.py: synthetic round-trip, and with
RR3_IOS_EXE set to the i00 RealRacing3, the code around the site.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_lb_tab_test.py
     RR3_IOS_EXE=/path/to/i00 python3 ios/tools/tests/rr3_ios_lb_tab_test.py
"""
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_lb_tab as T  # noqa: E402

SETUP = 0x100254C84
CALL = 0x10025B890
# i00 0x10025b874..0x10025b894: ldr x0,[x19,#0x3b8]; ldr w6,[x19,#0x3c0];
# add x1..x5, x19, #...; bl 0x100254c84
AROUND = bytes.fromhex("60de41f966c243b961c20b9162621191636e1191647e1191658a1191fde4ff97")


def synthetic():
    d = u.round_trip(T, u.args(), "lb-global")
    orig = bytes(d)
    c.patch(T, d, list(T.PARTS), u.args())
    changed = [i for i in range(len(d)) if d[i] != orig[i]]
    assert changed and all(c.off(T.SITE) <= i < c.off(T.SITE) + 4 for i in changed), changed
    assert struct.unpack("<I", c.get(d, T.SITE, 4))[0] == 0x2A1F03E6   # Android's word
    u.foreign(T)


def real_bytes():
    exe = os.environ.get("RR3_IOS_EXE")
    if not exe:
        return "skipped (set RR3_IOS_EXE to the i00 RealRacing3)"
    d = bytearray(open(exe, "rb").read())
    assert c.get(d, T.SITE - 4, len(AROUND)) == AROUND
    w = struct.unpack("<I", c.get(d, CALL, 4))[0]
    assert w >> 26 == 0x25 and CALL + ((w & 0x3FFFFFF) - (1 << 26) if w & (1 << 25) else w & 0x3FFFFFF) * 4 == SETUP
    md5 = hashlib.md5(d).hexdigest()
    assert T.contents(d) == ""
    c.patch(T, d, list(T.PARTS), u.args())
    assert T.contents(d) == "lb-global"
    c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert hashlib.md5(d).hexdigest() == md5
    return f"checked against {os.path.basename(exe)} (md5 {md5})"


def main():
    synthetic()
    print("real bytes:", real_bytes())
    print("rr3_ios_lb_tab_test: OK")


if __name__ == "__main__":
    main()
