#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_build_tag.py on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_build_tag_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_build_tag as tool  # noqa: E402


def main():
    d = u.round_trip(tool, u.args(tag="PRR i01-alpha"), "build-tag=PRR i01-alpha")
    u.c.patch(tool, d, ["build-tag"], u.args(tag="PRR i01-alpha"))
    u.c.patch(tool, d, ["build-tag"], u.args(tag="PRR i02-alpha"))     # re-tag
    assert u.c.contents(tool, d) == "build-tag=PRR i02-alpha"
    for bad in ("", "a;b", "x" * 128, None):
        u.refuses(lambda: tool.check_tag(bad), f"tag {bad!r}")
    u.foreign(tool)
    print("rr3_ios_build_tag_test: OK")


if __name__ == "__main__":
    main()
