#!/usr/bin/env python3
"""Checks tools/rr3_tombstone.py (issue #904) on made-up tombstones,
encoded here with AOSP tombstone.proto's field numbers (no phone file):

- signal, negative signal code (SI_TKILL -6), fault address, abort
  message, cause, pid/tid, the crashing thread first, map entries;
- a frame in libRealRacing3.so inside a patch site is marked with the tool
  and its patches (a made-up table, and the repo's own table for a
  Time Trial laps address); a frame outside and a frame in another library
  are not;
- --all-threads prints the other thread too;
- a crash zip (tombstone.pb + report.txt) reads like the .pb, --report
  prints the report's header and not its logcat; a zip without a tombstone
  and a file that isn't a protobuf are refused;
- log_buffers (field 18), if a file still has them, are counted, not printed.

Usage: python3 tools/tests/rr3_tombstone_test.py
"""
import contextlib
import io
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_tombstone as T  # noqa: E402


def varint(v):
    v &= (1 << 64) - 1
    out = b""
    while True:
        b = v & 0x7f
        v >>= 7
        if v:
            out += bytes([b | 0x80])
        else:
            return out + bytes([b])


def vi(f, v):
    return varint(f << 3) + varint(v)


def ld(f, b):
    if isinstance(b, str):
        b = b.encode()
    return varint(f << 3 | 2) + varint(len(b)) + b


def frame(rel_pc, file, fn="", off=0, bid=""):
    return (vi(1, rel_pc) + vi(2, 0x7000000000 + rel_pc) + vi(3, 0x7fff0000) + (ld(4, fn) if fn else b"")
            + (vi(5, off) if off else b"") + ld(6, file) + (ld(8, bid) if bid else b""))


LIBPATH = "/data/app/~~x/com.ea.games.r3_row-y/base.apk!libRealRacing3.so"
crashed = (vi(1, 4321) + ld(2, "GLThread 12") + ld(7, "some note")
           + ld(4, frame(0x1ac0b50, LIBPATH, bid="2de55b89"))
           + ld(4, frame(0x102ea8c, LIBPATH))
           + ld(4, frame(0x5000, "/apex/com.android.runtime/lib64/bionic/libc.so", "abort", 164)))
other = vi(1, 4300) + ld(2, "main") + ld(4, frame(0x1000, "/system/lib64/libutils.so"))
sig = vi(1, 6) + ld(2, "SIGABRT") + vi(3, -6) + ld(4, "SI_TKILL") + vi(8, 1) + vi(9, 0xdead)
TOMB = (vi(1, 1) + ld(2, "samsung/a32/a32:13/TP1A/1:user/release-keys") + ld(4, "2026-11-18 11:22:29+0100")
        + vi(5, 4300) + vi(6, 4321) + vi(7, 10234) + ld(9, "com.ea.games.r3_row") + ld(10, sig)
        + ld(14, "assertion failed") + ld(15, ld(1, "null pointer dereference"))
        + ld(16, vi(1, 4321) + ld(2, crashed)) + ld(16, vi(1, 4300) + ld(2, other)) + vi(20, 77))

d = tempfile.mkdtemp()
table = os.path.join(d, "sites.csv")
with open(table, "w") as f:
    f.write("tool,patch,start,end,bytes\nrr3_x.py,a,0x1ac0b40,0x1ac0bd0,144\nrr3_x.py,b,0x1ac0b40,0x1ac0bd0,144\n"
            "rr3_y.py,c,0x1ac0b50,0x1ac0b54,4\nrr3_z.py,d,0x1ac0bd0,0x1ac0bd4,4\n")
pb = os.path.join(d, "tombstone.pb")
with open(pb, "wb") as f:
    f.write(TOMB)


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            code = T.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


tb = T.parse(TOMB)
assert tb["signal"] == {"number": 6, "name": "SIGABRT", "code": -6, "code_name": "SI_TKILL", "has_fault": True,
                        "fault": 0xdead}, tb["signal"]
assert tb["pid"] == 4300 and tb["tid"] == 4321 and tb["arch"] == "arm64" and tb["uptime"] == 77
assert sorted(tb["threads"]) == [4300, 4321] and len(tb["threads"][4321]["frames"]) == 3

code, out = run(pb, "--table", table)
assert code == 0, out
assert "signal 6 (SIGABRT), code -6 (SI_TKILL), fault addr 0xdead" in out, out
assert "pid: 4300, tid: 4321, name: GLThread 12  >>> com.ea.games.r3_row <<<" in out, out
assert "Abort message: 'assertion failed'" in out and "Cause: null pointer dereference" in out
assert "  NOTE: some note" in out
assert ("  #00 pc 0000000001ac0b50  " + LIBPATH + " (BuildId: 2de55b89)\n"
        "        <- PATCH SITE: rr3_x.py (a, b); rr3_y.py (c)\n") in out, out
assert "  #01 pc 000000000102ea8c  " + LIBPATH + "\n  #02" in out, "outside the made-up table: no mark"
assert "  #02 pc 0000000000005000  /apex/com.android.runtime/lib64/bionic/libc.so (abort+164)" in out
assert "patch sites: 1 frame(s) inside a lib patch site" in out
assert '"main"' not in out, "other threads only with --all-threads"
code, out = run(pb, "--table", table, "--all-threads")
assert 'backtrace (tid 4300, "main"):' in out and "libutils.so" in out, out
assert out.index('(tid 4321, "GLThread 12", crashed)') < out.index('(tid 4300, "main")'), "crashed thread first"

# the repo's own table: 0x102ea8c is rr3_tt_laps.py's laps site
code, out = run(pb)
assert code == 0 and "  #01 pc 000000000102ea8c  " + LIBPATH + "\n        <- PATCH SITE: " in out, out
assert "rr3_tt_laps.py (" in out
code, out = run(pb, "--table", os.path.join(d, "none.csv"))
assert "patch sites: not checked" in out

# a crash zip
z = os.path.join(d, "rr3-crash-20261118-112229.zip")
with zipfile.ZipFile(z, "w") as zf:
    zf.writestr("report.txt", "Project Resurrection crash report (log-dex v1)\nreason CRASH_NATIVE (5)\n"
                "\n--- logcat of pid 4300 ---\nsecret line\n")
    zf.writestr("tombstone.pb", TOMB)
code, out = run(z, "--table", table, "--report")
assert code == 0 and out.startswith("Project Resurrection crash report (log-dex v1)\nreason CRASH_NATIVE (5)\n\n"), out
assert "secret line" not in out and "PATCH SITE: rr3_x.py" in out
assert run(z, "--table", table)[1] == run(pb, "--table", table)[1]
z2 = os.path.join(d, "rr3-crash-low-memory.zip")
with zipfile.ZipFile(z2, "w") as zf:
    zf.writestr("report.txt", "reason LOW_MEMORY (3)\n")
code, out = run(z2)
assert code and "no tombstone.pb" in str(code), code
bad = os.path.join(d, "bad.pb")
with open(bad, "wb") as f:
    f.write(b"\x0a\x50not a tombstone")
code, out = run(bad)
assert code and "not a tombstone protobuf" in str(code), code

# log buffers left in a file are counted, not printed
with open(pb, "wb") as f:
    f.write(TOMB + ld(18, ld(1, "main") + ld(2, ld(6, "Token: abc"))))
code, out = run(pb, "--table", table)
assert "(the file also holds 1 log buffer(s), not printed)" in out and "Token" not in out, out

print("rr3_tombstone_test: ok")
