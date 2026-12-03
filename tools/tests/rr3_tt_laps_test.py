#!/usr/bin/env python3
"""Checks tools/rr3_tt_laps.py on the develified library
(unicorn: `python3 -m pip install unicorn`):
- develified reads as develified, `contents()` gives ''; each `--laps best
  --best-version N` (2..5) and the default (v5) reads back as `tt-laps=best@vN`
  and changes only the hook word 0x102eab4 and the cave bytes; `--best-version`
  without `--laps best` and a patched input are refused;
- the `best` cave runs in an emulator from the hook (0x102eab4) until it
  reaches the develified finish (0x102eab8) or the lap restart (0x102eb08),
  with the lap-time (0x102e5bc) and best-lookup (0x9bb760) calls stubbed
  (the manager getter 0x152dc60, `add x0, x0, #0x9f0; ret`, runs as is: the
  cave keeps the event in x1 across it):
  - Watch Replay flag (timing+0x15c) set: v5 takes the finish at once (no
    calls, validity field and node times untouched, x0 = [timing+0x60]) even
    when the viewer's best is faster or the lap is invalid; v4 restarts the
    lap there (the replay loop of issue #5);
  - flag clear: v5 ends where v4 ends in every case (new best, not a best,
    best equal, no stored best, best <= 0, no event, invalid lap), with the
    same validity field and node-time table, x0 = [timing+0x60] on the finish,
    and x21 = timing+0x70 on the restart (v5 recomputes it, v4 restores it);
    sp is unchanged at the exit.
It does not show that a replay then ends in game; only a test in game does
(docs/details/time-trial-laps-details.md).

Usage: python3 tools/tests/rr3_tt_laps_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_tt_laps as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_tt_laps.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

FINISH, RESTART = 0x102EAB8, 0x102EB08
LAP_MS, MGR_GET, LOOKUP = 0x102E5BC, 0x152DC60, 0x9BB760
STACK, DATA = 0x10000000, 0x20000000
GAME, TIMING, REC, EVENT, RECORD, RECORDER, RECORDING = (
    DATA, DATA + 0x20000, DATA + 0x21000, DATA + 0x22000, DATA + 0x23000, DATA + 0x24000, DATA + 0x30000)
NODES, NODE_COUNT = DATA + 0x50000, 8
MGR = GAME + 0x478 + 0x9F0                 # what 0x152dc60 returns
X0_FINISH, LAP = 0x60606060, 61_000


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def emulate(lib, replay=0, valid=-1, best=70_000, event=True, record=True):
    """Run from the hook to the finish or the restart. Returns a dict."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(STACK, 0x10000)
    mu.mem_map(DATA, 0x60000)
    w = lambda a, fmt, v: mu.mem_write(a, struct.pack(fmt, v))  # noqa: E731
    w(TIMING - 0x28, "<Q", GAME)                 # TT+0x188: game
    w(TIMING + 0x60, "<Q", X0_FINISH)
    w(TIMING + 0x15C, "<B", replay)              # Watch Replay flag
    w(TIMING + 0x44C, "<i", valid)               # TT+0x5fc validity
    w(TIMING + 0x1D8, "<Q", RECORDER)
    w(RECORDER + 0x10, "<Q", RECORDING)
    w(RECORDING + 0x17708, "<Q", NODES)
    w(RECORDING + 0x17710, "<Q", NODES + 4 * NODE_COUNT)
    mu.mem_write(NODES, struct.pack(f"<{NODE_COUNT}i", *range(1000, 1000 + NODE_COUNT)))
    w(GAME + 0x113A0, "<Q", EVENT if event else 0)
    w(RECORD + 8, "<i", best)
    calls = []

    def hook(uc, addr, size, _):
        if addr == MGR_GET:
            calls.append(addr)
            return
        if addr not in (LAP_MS, LOOKUP):
            return
        x0, x1 = uc.reg_read(R.UC_ARM64_REG_X0), uc.reg_read(R.UC_ARM64_REG_X1)
        calls.append(addr)
        if addr == LAP_MS:
            assert x0 == TIMING
            ret = LAP
        else:
            assert (x0, x1) == (MGR, EVENT), (hex(x0), hex(x1))
            ret = RECORD if record else 0
        for r in range(R.UC_ARM64_REG_X1, R.UC_ARM64_REG_X15 + 1):    # caller-saved: clobber
            uc.reg_write(r, 0xDEAD0000 + r)
        uc.reg_write(R.UC_ARM64_REG_X0, ret)
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))

    mu.hook_add(UC_HOOK_CODE, hook)
    end = []
    mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, _: (end.append(a), uc.emu_stop()), begin=FINISH, end=FINISH)
    mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, _: (end.append(a), uc.emu_stop()), begin=RESTART, end=RESTART)
    sp = STACK + 0x8000
    for r, v in ((R.UC_ARM64_REG_SP, sp), (R.UC_ARM64_REG_X19, TIMING), (R.UC_ARM64_REG_X21, TIMING + 0x70),
                 (R.UC_ARM64_REG_X20, TIMING + 0x128), (R.UC_ARM64_REG_X0, 0xBAD0)):
        mu.reg_write(r, v)
    mu.emu_start(T.HOOK, 0, count=2000)
    assert len(end) == 1, end
    assert mu.reg_read(R.UC_ARM64_REG_SP) == sp
    return {
        "end": "finish" if end[0] == FINISH else "restart",
        "x0": mu.reg_read(R.UC_ARM64_REG_X0),
        "x21": mu.reg_read(R.UC_ARM64_REG_X21),
        "valid": struct.unpack("<i", mu.mem_read(TIMING + 0x44C, 4))[0],
        "nodes": list(struct.unpack(f"<{NODE_COUNT}i", mu.mem_read(NODES, 4 * NODE_COUNT))),
        "calls": calls,
    }


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src = os.path.join(d, "develified.so")
open(src, "wb").write(develified)
assert T.contents(bytearray(develified)) == ""
assert T.BEST_LATEST == 5

libs = {}
for v in sorted(T.BEST):
    out = os.path.join(d, f"v{v}.so")
    run("patch", src, out, "--laps", "best", "--best-version", str(v))
    p = open(out, "rb").read()
    changed = {i & ~3 for i in range(len(p)) if develified[i] != p[i]}
    code = T.BEST[v][0]
    allowed = {T.HOOK} | set(range(T.CAVE, T.CAVE + len(code), 4))
    assert changed <= allowed and T.HOOK in changed, sorted(map(hex, changed - allowed))
    assert p[T.CAVE:T.CAVE + len(code)] == code
    assert T.contents(bytearray(p)) == f"tt-laps=best@v{v}", T.contents(bytearray(p))
    assert f"best v{v}" in run("check", out).stdout
    libs[v] = p
assert len(T.BEST[5][0]) == 164 and T.CAVE + 164 == 0x1AC0BE4
default = os.path.join(d, "default.so")
run("patch", src, default, "--laps", "best")
assert open(default, "rb").read() == libs[5]
run("patch", src, os.path.join(d, "x.so"), "--laps", "9", "--best-version", "5", ok=False)
run("patch", default, os.path.join(d, "x.so"), "--laps", "best", ok=False)

NODES0 = list(range(1000, 1000 + NODE_COUNT))
CLEARED = [-1] * NODE_COUNT

# Watch Replay: v5 always finishes, without touching anything.
for kw in ({"best": 50_000}, {"best": LAP}, {"best": 70_000}, {"valid": 0}, {"valid": 2}, {"record": False}):
    r = emulate(libs[5], replay=1, **kw)
    assert r["end"] == "finish" and r["calls"] == [] and r["x0"] == X0_FINISH, (kw, r)
    assert r["nodes"] == NODES0 and r["valid"] == kw.get("valid", -1), (kw, r)
    assert r["x21"] == TIMING + 0x70, r
# ...where v4 restarts the lap (the loop) when the viewer's best is faster.
r = emulate(libs[4], replay=1, best=50_000)
assert r["end"] == "restart" and r["nodes"] == CLEARED, r

# Not a replay: v5 behaves as v4.
CASES = [
    (dict(best=70_000), "finish", NODES0, -1),          # new best
    (dict(best=50_000), "restart", CLEARED, -1),        # slower than the best
    (dict(best=LAP), "restart", CLEARED, -1),           # equal: not a best
    (dict(best=0), "finish", NODES0, -1),               # no time yet
    (dict(best=-5), "finish", NODES0, -1),
    (dict(record=False), "finish", NODES0, -1),         # no record for the event
    (dict(event=False), "finish", NODES0, -1),          # no event
    (dict(valid=0, best=70_000), "restart", CLEARED, -1),   # off track
    (dict(valid=2), "restart", CLEARED, -1),            # damage
]
for kw, end, nodes, valid in CASES:
    for v in (4, 5):
        r = emulate(libs[v], **kw)
        assert (r["end"], r["nodes"], r["valid"]) == (end, nodes, valid), (v, kw, r)
        if end == "finish":
            assert r["x0"] == X0_FINISH, (v, kw, r)
        else:
            assert r["x21"] == TIMING + 0x70, (v, kw, hex(r["x21"]))
    assert emulate(libs[4], **kw)["calls"] == emulate(libs[5], **kw)["calls"], kw

print("rr3_tt_laps_test: ok")
