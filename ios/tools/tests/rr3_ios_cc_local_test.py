#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_cc_local.py v1.2 on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_cc_local_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_cc_local as tool  # noqa: E402

ALL = u.args(host="servers.example.org", port=62002, cdn_host="cdn-assets-01.example.org",
             fallback_host="cdn-assets-01.example.org")


def main():
    u.round_trip(tool, ALL, "cc-local=sync@v2=servers.example.org:62002+cdn=cdn-assets-01.example.org"
                            "+fallback=cdn-assets-01.example.org+https")
    # v1.1 (#299): sync v2 also moves /time; v1 (i01..i03) is still recognised and writable
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["sync"], u.args(host="servers.example.org", port=62002, sync_version=1))
    assert u.c.contents(tool, d) == "cc-local=sync=servers.example.org:62002", u.c.contents(tool, d)
    assert u.c.get(d, tool.TIME_AT, 4) == tool.LDR_W4_X22, "v1 leaves /time"
    u.c.patch(tool, d, ["sync"], u.args(host="servers.example.org", port=62002))   # v1 -> v2
    assert u.c.contents(tool, d) == "cc-local=sync@v2=servers.example.org:62002"
    assert u.c.get(d, tool.TIME_AT, 4) == tool.movz_w4(62002), "v2 moves /time to the sync port"
    u.c.put(d, tool.TIME_AT, tool.movz_w4(1))
    assert u.c.contents(tool, d) is None, "/time on another port: not guessed"
    d = u.c.fake([tool])
    u.c.put(d, tool.TIME_AT, tool.movz_w4(62002))
    assert u.c.contents(tool, d) is None, "/time moved without the syncs: not guessed"
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["cdn"], u.args(cdn_host="short.example"))
    assert u.c.contents(tool, d) == "cc-local=cdn=short.example"
    assert u.c.get(d, tool.CDN.addr + 25, 1) == b"\0", "the original terminator stays"
    for kw, why in ((dict(host="x" * 24, port=1), "24-char sync host (Live format holds 23)"),
                    (dict(host="a.b", port=None), "sync without port"),
                    (dict(host="a.b", port=70000), "port 70000"),
                    (dict(host="https://a.b", port=1), "a scheme in the host")):
        u.refuses(lambda: u.c.patch(tool, u.c.fake([tool]), ["sync"], u.args(**kw)), why)
    u.refuses(lambda: u.c.patch(tool, u.c.fake([tool]), ["fallback"], u.args(fallback_host="short.example")),
              "fallback host not 25 characters")
    u.refuses(lambda: u.c.patch(tool, u.c.fake([tool]), ["cdn"], u.args(cdn_host="x" * 26)), "26-char CDN host")
    # v1.2 (#1015): part https, every port but 80 (3 instructions of the constructor 0x1016e2754)
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["sync", "https"], u.args(host="servers.example.org", port=62002))
    assert u.c.contents(tool, d) == "cc-local=sync@v2=servers.example.org:62002+https", u.c.contents(tool, d)
    assert u.c.get(d, 0x1016E2844, 12) == bytes.fromhex("df420171e8079f1ae903951a")
    u.c.patch(tool, d, ["https"], u.args(), restore=True)
    assert u.c.contents(tool, d) == "cc-local=sync@v2=servers.example.org:62002", "https restored alone"
    assert u.c.get(d, 0x1016E2844, 12) == bytes.fromhex("dfee0671e8179f1ae913951a")
    u.c.put(d, 0x1016E2848, bytes.fromhex("e8079f1a"))
    assert u.c.contents(tool, d) is None, "https half written: not guessed"
    u.refuses(lambda: u.c.patch(tool, d, ["https"], u.args()), "https over mixed bytes")
    print("rr3_ios_cc_local_test: OK")


if __name__ == "__main__":
    main()
