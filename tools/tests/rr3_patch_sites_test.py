#!/usr/bin/env python3
"""Checks the code cave part of tools/rr3_patch_sites.py (issue #158):
- `cave_use` takes the used ranges out of a cave: overlapping, touching and
  outside ranges, a fully used cave;
- `requires_errors` fails a tool that writes in a cave without declaring its
  `requires`, and passes a declared one or a cave with no requirement;
- `cave_errors` passes tables/lib-code-caves.csv on the develified lib and
  catches a wrong size, wrong develified bytes, a cave outside its section, an
  unaligned code cave and two overlapping caves;
- `caves` on the real tables prints the free space known on 2026-10-27
  (after rr3_username.py v4, which took most of the padding cave, and
  rr3_debug_menu.py settings v4).
It does not check that a cave is dead; that is the `checked` column's job.

Usage: python3 tools/tests/rr3_patch_sites_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_patch_sites as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_patch_sites.py")


def row(tool, s, e, patch="p"):
    return {"tool": tool, "patch": patch, "start": f"0x{s:x}", "end": f"0x{e:x}", "bytes": e - s}


cave = {"start": "0x1000", "end": "0x1100", "requires": "a.py x"}

# Free ranges: the gaps between used ranges, overlaps merged, outside ignored.
rows = [row("a.py", 0x1000, 0x1010), row("a.py", 0x1008, 0x1020), row("b.py", 0x1020, 0x1030),
        row("c.py", 0x1080, 0x10a0), row("d.py", 0xf00, 0x1000), row("d.py", 0x1100, 0x1200)]
used, free = T.cave_use(cave, rows)
assert [r["tool"] for r in used] == ["a.py", "a.py", "b.py", "c.py"], used
assert free == [(0x1030, 0x1080), (0x10a0, 0x1100)], free
assert T.cave_use(cave, [row("a.py", 0xff0, 0x1110)])[1] == []
assert T.cave_use(cave, [])[1] == [(0x1000, 0x1100)]
assert T.cave_use(cave, [row("a.py", 0x1040, 0x1050)])[1] == [(0x1000, 0x1040), (0x1050, 0x1100)]

# Requirements: b.py writes in the cave without declaring "a.py x".
bad = T.requires_errors(rows, [cave], {"a.py": ["a.py x"], "c.py": ["a.py x"]})
assert len(bad) == 1 and bad[0].startswith("b.py p writes in cave 0x1000-0x1100"), bad
assert T.requires_errors(rows, [cave], {t: ["a.py x"] for t in ("a.py", "b.py", "c.py")}) == []
assert T.requires_errors(rows, [dict(cave, requires="")], {}) == []
two = dict(cave, requires="a.py x; e.py y")
assert len(T.requires_errors([row("a.py", 0x1000, 0x1004)], [two], {"a.py": ["a.py x"]})) == 1

# The caves table against the develified lib.
develified = gzip.open(T.DEVELIFIED).read()
caves = T.read_caves()
assert caves and T.cave_errors(caves, develified) == [], T.cave_errors(caves, develified)
c0 = caves[0]
assert {c["kind"] for c in caves} <= set(T.SECTION)


def errors(**change):
    return T.cave_errors([dict(c0, **change)], develified)


assert any("size" in b for b in errors(size=str(int(c0["size"]) + 4)))
assert any("develified bytes" in b for b in errors(develified_sha256="0" * 64))
assert any("not inside .rodata" in b for b in errors(kind="data"))
assert any("kind" in b for b in errors(kind="text"))
s = int(c0["start"], 16)
assert any("4-byte" in b for b in errors(start=f"0x{s + 2:x}", size=str(int(c0["size"]) - 2)))
assert any("overlap" in b for b in T.cave_errors([c0, c0], develified))
assert T.requires_errors(T.read_table(), caves, T.tool_requires()) == []

# `caves` on the real tables (lib-patch-sites.csv as of 2026-10-27, username v4, settings v4).
out = subprocess.run([sys.executable, TOOL, "caves"], capture_output=True, text=True, check=True).stdout
for line in ("free 0xe2f700-0xe2f70c  12 bytes", "free 0x109b6b0-0x109b6c4  20 bytes",
             "free 0x1ac0b3c-0x1ac0b40  4 bytes", "free 0x1ac0ff0-0x1ac1000  16 bytes"):
    assert line in out, out
assert subprocess.run([sys.executable, TOOL, "caves", "--kind", "data"], capture_output=True, text=True,
                      check=True).stdout == ""

print("ok: rr3_patch_sites.py caves, cave checks and requirements")
