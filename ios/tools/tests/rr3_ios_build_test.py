#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_build.py on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_build_test.py
"""
import csv
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import rr3_ios_build as b  # noqa: E402
import ios_test_util as u  # noqa: E402
import rr3_ios_debug_menu as menu  # noqa: E402
import rr3_ios_cc_local as cc  # noqa: E402
import rr3_ios_tt_laps as laps  # noqa: E402
import rr3_ios_build_tag as tag  # noqa: E402


def fake():
    return u.c.fake(b.TOOLS)


def main():
    with tempfile.TemporaryDirectory() as d:
        table = os.path.join(d, "builds.csv")
        clean = os.path.join(d, "RealRacing3")
        open(clean, "wb").write(fake())
        assert b.patches_of(b.load(clean)) == ""
        b.main(["--table", table, "add", clean, "--name", "base", "--status", "base"])

        x = fake()
        u.c.patch(cc, x, ["cdn"], u.args(cdn_host="cdn-assets-01.example.org"))
        u.c.patch(menu, x, ["menu"], u.args(menu_version=1))   # i01: menu v1
        u.c.patch(laps, x, ["tt-laps"], u.args(laps="best"))
        u.c.patch(tag, x, ["build-tag"], u.args(tag="PRR i01-alpha"))
        exe = os.path.join(d, "RealRacing3-i01-alpha")
        open(exe, "wb").write(x)
        want = "tt-laps=best@v3; debug-menu=menu; cc-local=cdn=cdn-assets-01.example.org; build-tag=PRR i01-alpha"
        assert b.patches_of(b.load(exe)) == want, b.patches_of(b.load(exe))

        # read from an IPA too
        ipa = os.path.join(d, "x.ipa")
        with zipfile.ZipFile(ipa, "w") as z:
            z.writestr("Payload/RealRacing3.app/RealRacing3", bytes(x))
            z.writestr("Payload/RealRacing3.app/Info.plist", b"x")
        assert b.patches_of(b.load(ipa)) == want

        b.main(["--table", table, "add", exe, "--name", "alpha", "--base", "i00"])
        rows = list(csv.DictReader(open(table)))
        assert [r["build"] for r in rows] == ["i00", "i01"], rows
        assert rows[1]["patches"] == want and rows[1]["base"] == "i00" and rows[1]["status"] == "untested"

        for argv, why in ((["add", exe, "--name", "again"], "duplicate"),
                          (["add", clean + "x", "--name", "nobase", "--base", "i09"], "missing file/base")):
            try:
                if why == "missing file/base":
                    open(clean + "x", "wb").write(fake() + b"\0")
                b.main(["--table", table] + argv)
            except SystemExit:
                pass
            else:
                raise AssertionError(f"{why} accepted")

        bad = fake()
        u.c.put(bad, menu.PARTS["menu"].sites[0][0], b"\1\2\3\4")
        try:
            b.patches_of(bad)
        except SystemExit:
            pass
        else:
            raise AssertionError("unknown bytes guessed")
    print("rr3_ios_build_test: OK")


if __name__ == "__main__":
    main()
