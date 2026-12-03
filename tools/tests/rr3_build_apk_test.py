#!/usr/bin/env python3
"""Checks tools/rr3_build.py's APK columns (issue #743: apk_md5,
apk_sha256, apk_size for CC's update rules) on a copy of tables/builds.csv
and made-up APKs (no game files):
- the real table has the three columns; apk_md5 is filled from the notes
  for the devel-signed public APKs b42, b55, b56, b57 only (#853 filled
  apk_sha256 and apk_size for b55, b56, b57);
- `apk bNN APK` writes the APK's md5, SHA-256 and size into that row
  only: every other line keeps its bytes;
- refused: an APK whose library is another build's, an unknown build, a
  file that isn't an APK; the table is unchanged;
- `add --apk` fills the three columns, and refuses an APK with another library.

Usage: python3 tools/tests/rr3_build_apk_test.py
"""
import argparse
import contextlib
import csv
import hashlib
import io
import os
import shutil
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_build as B  # noqa: E402

real = list(csv.DictReader(open(B.TABLE, newline="")))
assert list(real[0])[-3:] == ["apk_md5", "apk_sha256", "apk_size"] and list(real[0]) == B.FIELDS, list(real[0])
assert {r["build"] for r in real if r["apk_sha256"]} == {"b55", "b56", "b57"}
assert {r["build"]: r["apk_md5"][:8] for r in real if r["apk_md5"]} == \
    {"b42": "cf19aa94", "b55": "4e8e6a6c", "b56": "7b720a63", "b57": "af5bcf17"}
for r in real:
    if r["apk_md5"]:
        assert r["apk_md5"] in r["notes"], r["build"]        # copied from the row's own notes

d = tempfile.mkdtemp()
B.TABLE = os.path.join(d, "builds.csv")
shutil.copy(os.path.join(HERE, "..", "..", "tables", "builds.csv"), B.TABLE)
before = open(B.TABLE, newline="").read()
row = real[-1]
build = row["build"]


def apk(lib, name):
    """A made-up APK holding lib (bytes) whose md5 we pick by the row."""
    p = os.path.join(d, name)
    with zipfile.ZipFile(p, "w") as z:
        z.writestr(B.APK_LIB, lib)
        z.writestr("classes.dex", b"dex")
    return p


LIB = b"made-up library"
row_md5 = hashlib.md5(LIB).hexdigest()
# point the last row at the made-up library (in the copy only)
text = before.replace(row["lib_md5"], row_md5)
open(B.TABLE, "w", newline="").write(text)
good = apk(LIB, "good.apk")
data = open(good, "rb").read()
want_sha, want_md5 = hashlib.sha256(data).hexdigest(), hashlib.md5(data).hexdigest()


def run(fn, **kw):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            code = fn(argparse.Namespace(**kw))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


code, out = run(B.cmd_apk, build=build, apk=good)
assert code == 0 and f"apk md5 {want_md5}, sha256 {want_sha}, size {len(data)}" in out, (code, out)
after = open(B.TABLE, newline="").read()
a, b = text.split("\n"), after.split("\n")
changed = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
assert len(a) == len(b) and changed == [len(a) - 2], changed      # the last row only
r = {x["build"]: x for x in csv.DictReader(io.StringIO(after))}[build]
assert r["apk_md5"] == want_md5 and r["apk_sha256"] == want_sha and r["apk_size"] == str(len(data)), r
assert {k: v for k, v in r.items() if not k.startswith("apk_")} == \
    {k: v for k, v in {x["build"]: x for x in csv.DictReader(io.StringIO(text))}[build].items()
     if not k.startswith("apk_")}, "the other columns keep their values"

for kw, word in ((dict(build=build, apk=apk(b"another library", "other.apk")), "holds lib md5"),
                 (dict(build="b99", apk=good), "no build b99"),
                 (dict(build=build, apk=B.TABLE), "not an APK")):
    code, out = run(B.cmd_apk, **kw)
    assert word in str(code), (word, code)
    assert open(B.TABLE, newline="").read() == after, "refused: table unchanged"

# add --apk (no patch tools needed: --patches given)
LIB2 = b"made-up library 2"
lib2 = os.path.join(d, "lib2.so")
open(lib2, "wb").write(LIB2)
kw = dict(lib=lib2, name="apk-test", base=build, patches="none", version=None, status="untested",
          date="2026-11-16", pr=None, file=None, notes=None)
code, out = run(B.cmd_add, apk=good, **kw)
assert "holds another library" in str(code), code
code, out = run(B.cmd_add, apk=apk(LIB2, "two.apk"), **kw)
assert code == 0 and "APK:     md5 " in out, out
new = list(csv.DictReader(open(B.TABLE, newline="")))[-1]
two = open(os.path.join(d, "two.apk"), "rb").read()
assert new["name"] == "apk-test" and new["apk_md5"] == hashlib.md5(two).hexdigest() and new["apk_sha256"] == hashlib.sha256(two).hexdigest() \
    and new["apk_size"] == str(len(two)), new
print("rr3_build_apk_test: ok")
