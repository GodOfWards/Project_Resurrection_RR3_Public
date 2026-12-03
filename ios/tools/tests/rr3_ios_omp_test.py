#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_omp.py on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_omp_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_omp as tool  # noqa: E402

A = u.args(mp_host="servers.example.org", mp_port=62000)


def main():
    u.round_trip(tool, A, "omp=nosocial+host=servers.example.org:62000+stock+nolevel")
    # v1.1: stock (= Android stock v2); its cave follows debug-menu settings, inside the gap
    import rr3_ios_debug_menu as dm
    assert tool.STOCK_CAVE >= dm.SETTINGS_CAVE + 420
    sites = tool.PARTS["stock"].sites
    w = int.from_bytes(sites[0][2], "little")
    assert w >> 26 == 0x25 and sites[0][0] + ((w & 0x3FFFFFF) << 2) == tool.STOCK_CAVE, "hook -> cave"
    code = sites[-1][2]
    def bl_target(k):
        x = int.from_bytes(code[4 * k:4 * k + 4], "little")
        assert x >> 26 == 0x25, k
        off = x & 0x3FFFFFF
        return tool.STOCK_CAVE + 4 * k + ((off - (1 << 26)) if off & (1 << 25) else off) * 4
    bls = [k for k in range(len(code) // 4) if int.from_bytes(code[4 * k:4 * k + 4], "little") >> 26 == 0x25]
    assert [bl_target(k) for k in bls] == [0x1007830D0, 0x1000EB7CC, 0x10078462C], [hex(bl_target(k)) for k in bls]
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["stock"], A)
    assert u.c.contents(tool, d) == "omp=stock"
    d = u.c.fake([tool])
    after = u.c.get(d, tool.HOST.addr + 27, 4)
    u.c.patch(tool, d, tool.DEFAULT_PARTS, A)
    assert u.c.contents(tool, d) == "omp=nosocial+host=servers.example.org:62000", "stock isn't a default part"
    assert tool.PARTS["host"].table(d) == [tool.HOST.addr] * 12, "every table entry -> HOST"
    assert u.c.get(d, tool.HOST.addr + 27, 4) == after, "the next string (159.153.46.7) is untouched"
    for kw, why in ((dict(mp_host="x" * 27, mp_port=1), "27-char host"),
                    (dict(mp_host="a.b", mp_port=0), "port 0"),
                    (dict(mp_host=None, mp_port=1), "no host")):
        u.refuses(lambda: u.c.patch(tool, u.c.fake([tool]), ["host"], u.args(**kw)), why)
    u.foreign(tool)
    print("rr3_ios_omp_test: OK")


if __name__ == "__main__":
    main()
