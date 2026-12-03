#!/usr/bin/env python3
"""Build the live dashboard page: the live file's lines before its first
line-start <style> (devel's front matter and comment), then
dashboard-part.html (the repo page's <style> block and its body from
<div id="prr"> to the last </script>), then anything after the live file's
last line-start </script>. Usage: build-dashboard.py LIVE PART OUT

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Make PART from tools/prr_site/index.html with --part: its line-start <style>
to </style>, then <div id="prr"> to the last </script> (the file's own top
comment mentions those tags, so only line starts count; 2026-11-18). The
check looks for that comment's text in PART only: devel's header on the
live page is a copy of it and is kept (2026-11-29)."""
import sys

if len(sys.argv) == 4 and sys.argv[1] == "--part":
    src = open(sys.argv[2]).read().split("\n")
    st = next(i for i, l in enumerate(src) if l == "<style>")
    se = next(i for i, l in enumerate(src) if i > st and l == "</style>")
    dv = next(i for i, l in enumerate(src) if l == '<div id="prr">')
    sc = max(i for i, l in enumerate(src) if l == "</script>")
    body = "\n".join(src[st:se + 1] + src[dv:sc + 1]) + "\n"
    assert body.count('<div id="prr">') == 1 and "results and friends page (issues" not in body
    open(sys.argv[3], "w").write(body)
    print(f"part: style {st + 1}-{se + 1}, body {dv + 1}-{sc + 1} -> {sys.argv[3]}")
    sys.exit(0)
live, part, out = sys.argv[1:4]
text = open(live).read()
lines = text.split("\n")
st = next(i for i, l in enumerate(lines) if l == "<style>")
ends = [i for i, l in enumerate(lines) if l == "</script>"]
tail = lines[ends[-1] + 1:] if ends else []
new = "\n".join(lines[:st]) + "\n" + open(part).read() + "\n".join(tail)
assert new.count('<div id="prr">') == 1, "expected one <div id=prr>"
assert "results and friends page (issues" not in open(part).read(), "repo comment text leaked in"
open(out, "w").write(new)
print(f"kept {st} header line(s) and {len(tail)} trailing line(s); {new.count(chr(10))} lines written to {out}")
