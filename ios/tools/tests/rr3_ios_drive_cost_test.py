#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_drive_cost.py on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_drive_cost_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_drive_cost as tool  # noqa: E402


def main():
    u.round_trip(tool, u.args(), "free-drives")
    u.foreign(tool)
    print("rr3_ios_drive_cost_test: OK")


if __name__ == "__main__":
    main()
