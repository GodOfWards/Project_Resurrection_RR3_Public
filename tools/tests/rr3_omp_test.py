#!/usr/bin/env python3
"""Checks tools/rr3_omp.py part host on the develified library (no emulator):
- one host (--mp-host only, port 60000) writes the same bytes as before
  --mp-host2 / --mp-port existed: all 12 addends to 0x3c13e6, the second
  slot and the three port movs develified; `contents()` host=HOST;
- --mp-host2 points the odd table entries to 0x47ae0c and writes HOST2
  there; --mp-port rewrites only the three `mov wN, #0xea60` (register
  kept); `contents()` host=HOST/HOST2:PORT;
- a single-host patch over a two-host lib clears the second slot;
- --restore gives back the develified library byte for byte;
- too long hosts and bad ports are refused;
- part stock: only with --parts stock (not in the default parts). v2
  (issue #325, the default) writes the 3 hook words and its 38 cave words
  at 0x15844d4, `contents()` omp=stock@v2; `--stock-version 1` writes v1
  (3 + 19 words at 0x1584304), omp=stock; one version leaves the other's
  slice develified; v1 over v2 and v2 over v1 work; --restore --parts
  stock gives back the develified library;
- the stock hook and cave run in an emulator (unicorn) from 0x1311b84 to
  the `cbz x21` at 0x1311b90, with the copy 0x1551688, the reset 0x155354c
  and (v2) the competition check 0xc4080c stubbed, for both versions: OMP
  state 3..8 resets the record (x0 = record+0x348) and takes the "no
  tuning" path; states 0, 1, 2, 9 and no OMP object keep the upgrades and
  load the car's tuning pointer; v2 also resets when a game mode runs and
  0xc4080c says the event's stream (read through game+0x113a0, +0x130,
  +0x108, +0x10) is a competition, and not when there is no game, no mode,
  no event, or no competition; the copy always runs and x19 / x20 are kept.
- part nolevel: only with --parts nolevel; writes the one branch at
  0xa99cac (b.ge -> b) and nothing else; `contents()` omp=nolevel;
  --restore gives back the develified library.
It does not show that the game connects there, races stock or opens the
OMP card; only a test in game does.

Usage: python3 tools/tests/rr3_omp_test.py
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
import rr3_omp as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_omp.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def lib(path):
    return bytearray(open(path, "rb").read())


def changed(a, b):
    return {i & ~3 for i in range(len(a)) if a[i] != b[i]}


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, one, two, back, again = (os.path.join(d, n) for n in ("s.so", "1.so", "2.so", "b.so", "a.so"))
open(src, "wb").write(develified)
assert T.contents(bytearray(develified)) == ""

# One host, develified port: as before.
run("patch", src, one, "--parts", "host", "--mp-host", "198.51.100.8")
p = lib(one)
assert T.contents(p) == "omp=host=198.51.100.8"
assert all(struct.unpack_from("<q", p, e + 16)[0] == T.HOST_AT for e, _ in T.RELA)
assert p[T.HOST2_AT:T.HOST2_AT + len(T.HOST2_DEVELIFIED)] == T.HOST2_DEVELIFIED
assert all(p[s:s + 4] == develified[s:s + 4] for s, _ in T.PORT_SITES)

# Two hosts and a port.
run("patch", src, two, "--parts", "nosocial,host", "--mp-host", "rr3.example.org",
    "--mp-host2", "198.51.100.8", "--mp-port", "60100")
p = lib(two)
assert T.contents(p) == "omp=nosocial@v2+host=rr3.example.org/198.51.100.8:60100", T.contents(p)
adds = [struct.unpack_from("<q", p, e + 16)[0] for e, _ in T.RELA]
assert adds == [T.HOST2_AT if n % 2 else T.HOST_AT for n in range(12)]
assert p[T.HOST_AT:T.HOST_AT + 27] == b"rr3.example.org".ljust(27, b"\0")
assert p[T.HOST2_AT:T.HOST2_AT + 23] == b"198.51.100.8".ljust(23, b"\0")
for site, reg in T.PORT_SITES:
    w = struct.unpack_from("<I", p, site)[0]
    assert w == 0x52800000 | 60100 << 5 | reg and w & 0x1F == develified[site] & 0x1F, hex(w)
ports = {s for s, _ in T.PORT_SITES}
outside = {a for a in changed(develified, p) if a not in ports and not T.RELA[0][0] <= a < T.RELA[-1][0] + 24
           and not T.HOST_AT - 4 <= a < T.HOST_AT + 28 and not T.HOST2_AT - 4 <= a < T.HOST2_AT + 24}
assert outside == {s for s, _, _ in T.NOSOCIAL[2]}, sorted(map(hex, outside))

# Back to one host over a two-host lib.
run("patch", two, again, "--parts", "host", "--mp-host", "198.51.100.8")
assert T.contents(lib(again)) == "omp=nosocial@v2+host=198.51.100.8"
assert lib(again)[T.HOST2_AT:T.HOST2_AT + 23] == T.HOST2_DEVELIFIED

run("patch", two, back, "--restore")
assert bytes(lib(back)) == develified

run("patch", src, back, "--parts", "host", "--mp-host2", "h" * 23, ok=False)
run("patch", src, back, "--parts", "host", "--mp-host", "h" * 27, ok=False)
run("patch", src, back, "--parts", "host", "--mp-port", "70000", ok=False)
run("patch", src, back, "--parts", "host", "--mp-port", "0", ok=False)

# Part stock: opt-in, exactly its words, restorable.
stock = os.path.join(d, "st.so")
run("patch", src, back, "--parts", "nosocial")
assert T.stock_state(lib(back)) == 0, "stock written without --parts stock"
run("patch", src, stock, "--parts", "stock")
p2 = lib(stock)
assert T.contents(p2) == "omp=stock@v2", T.contents(p2)
want = {a for a, w in T.stock_words(2) if w != struct.unpack_from("<I", develified, a)[0]}
assert changed(develified, p2) == want and len(want) == 3 + 38, sorted(map(hex, changed(develified, p2)))
assert min(a for a in want if a > 0x1500000) == 0x15844D4 and max(want) < 0x158456C
stock1 = os.path.join(d, "st1.so")
run("patch", src, stock1, "--parts", "stock", "--stock-version", "1")
p1 = lib(stock1)
assert T.contents(p1) == "omp=stock", T.contents(p1)
want1 = {a for a, w in T.stock_words(1) if w != struct.unpack_from("<I", develified, a)[0]}
assert changed(develified, p1) == want1 and len(want1) == 3 + 19 and max(want1) < 0x1584350
run("patch", stock1, again, "--parts", "stock")                    # v1 -> v2
assert bytes(lib(again)) == bytes(p2)
run("patch", stock, again, "--parts", "stock", "--stock-version", "1")   # v2 -> v1
assert bytes(lib(again)) == bytes(p1)
run("patch", stock, back, "--parts", "stock", "--restore")
assert bytes(lib(back)) == develified
run("patch", stock, again, "--parts", "nosocial,host,stock", "--mp-host", "h")
assert T.contents(lib(again)) == "omp=nosocial@v2+host=h+stock@v2", T.contents(lib(again))

# The hook and cave in an emulator.
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

GOT = 0x1F6DAC0
GOT_GAME = 0x1F6D5D8
HEAP, STACK, RET = 0x4000000, 0x5000000, 0x6000000
STREAM = 4242


def emulate(state, omp=True, p=p2, game=None, competition=False):
    """game: None (no game object) or a dict of mode/event/s130/s108 present (True/False)."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    size = (len(p) + 0xFFFF) & ~0xFFFF
    mu.mem_map(0, max(size, 0x2000000))
    mu.mem_write(0, bytes(p))
    for base in (HEAP, STACK, RET):
        mu.mem_map(base, 0x100000)
    omp_obj, record, state_obj, tuning = HEAP, HEAP + 0x1000, HEAP + 0x3000, HEAP + 0x4000
    mu.mem_write(GOT, struct.pack("<Q", HEAP + 0x8000))          # GOT entry -> pointer cell
    mu.mem_write(HEAP + 0x8000, struct.pack("<Q", omp_obj if omp else 0))
    mu.mem_write(omp_obj + 0x4CC, struct.pack("<I", state))
    mu.mem_write(HEAP + 0x9000, struct.pack("<Q", state_obj))    # *x20 = car state
    mu.mem_write(state_obj + 0x10, struct.pack("<Q", tuning))
    g, ev, s1, s2 = HEAP + 0x20000, HEAP + 0x40000, HEAP + 0x41000, HEAP + 0x42000
    mu.mem_write(GOT_GAME, struct.pack("<Q", HEAP + 0x8800))
    mu.mem_write(HEAP + 0x8800, struct.pack("<Q", g if game is not None else 0))
    if game is not None:
        mu.mem_write(g + 0x10D88, struct.pack("<Q", HEAP + 0x43000 if game["mode"] else 0))
        mu.mem_write(g + 0x113A0, struct.pack("<Q", ev if game["event"] else 0))
        mu.mem_write(ev + 0x130, struct.pack("<Q", s1 if game["s130"] else 0))
        mu.mem_write(s1 + 0x108, struct.pack("<Q", s2 if game["s108"] else 0))
        mu.mem_write(s2 + 0x10, struct.pack("<I", STREAM))
    calls = []

    def hook(uc, addr, size, _):
        if addr in (0x1551688, 0x155354C, 0xC4080C):
            calls.append((addr, uc.reg_read(R.UC_ARM64_REG_X0), uc.reg_read(R.UC_ARM64_REG_X1)))
            if addr == 0xC4080C:
                assert uc.reg_read(R.UC_ARM64_REG_X0) & 0xFFFFFFFF == STREAM
                uc.reg_write(R.UC_ARM64_REG_X0, 1 if competition else 0)
            for r in (R.UC_ARM64_REG_X8, R.UC_ARM64_REG_X9, R.UC_ARM64_REG_X10):
                uc.reg_write(r, 0xDEAD)                              # callee may clobber x8..x17
            uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
        elif addr in (0x1311D18, 0x1311B94):
            uc.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x80000)
    mu.reg_write(R.UC_ARM64_REG_X0, record + 0x348)
    mu.reg_write(R.UC_ARM64_REG_X1, state_obj + 0x20)
    mu.reg_write(R.UC_ARM64_REG_X19, record)
    mu.reg_write(R.UC_ARM64_REG_X20, HEAP + 0x9000)
    mu.reg_write(R.UC_ARM64_REG_X21, 0x1234)
    mu.reg_write(R.UC_ARM64_REG_X30, RET)
    mu.emu_start(0x1311B84, RET, count=200)
    pc = mu.reg_read(R.UC_ARM64_REG_PC)
    regs = [mu.reg_read(r) for r in (R.UC_ARM64_REG_X19, R.UC_ARM64_REG_X20, R.UC_ARM64_REG_X21,
                                     R.UC_ARM64_REG_SP, R.UC_ARM64_REG_X30)]
    return pc, calls, regs, (record, tuning)


def stocked(r):
    pc, calls, (x19, x20, x21, sp, lr), (record, tuning) = r
    assert calls[0] == (0x1551688, record + 0x348, HEAP + 0x3000 + 0x20), calls
    assert x19 == record and x20 == HEAP + 0x9000 and sp == STACK + 0x80000 and lr == 0x1311B88, hex(lr)
    resets = [c for c in calls if c[0] == 0x155354C]
    if resets:
        assert resets == [(0x155354C, record + 0x348, resets[0][2])] and x21 == 0 and pc == 0x1311D18, hex(pc)
        return True
    assert x21 == tuning and pc == 0x1311B94, (calls, hex(pc))
    return False


for lib_ in (p1, p2):                       # the OMP rule, both versions
    for st in range(10):
        assert stocked(emulate(st, p=lib_)) == (3 <= st <= 8), (st, lib_ is p2)
    assert not stocked(emulate(4, omp=False, p=lib_)), "no OMP object"
ALL = dict(mode=True, event=True, s130=True, s108=True)
# v2: a competition race (WTT/TTC) with no OMP match is stock; anything missing is not
assert stocked(emulate(0, p=p2, game=ALL, competition=True))
assert stocked(emulate(0, omp=False, p=p2, game=ALL, competition=True))
assert not stocked(emulate(0, p=p2, game=ALL, competition=False))          # normal Time Trial
assert not stocked(emulate(0, p=p2, game=None, competition=True))         # no game object
for missing in ("mode", "event", "s130", "s108"):
    assert not stocked(emulate(0, p=p2, game=dict(ALL, **{missing: False}), competition=True)), missing
assert stocked(emulate(5, p=p2, game=ALL, competition=False))              # OMP match still wins
# v1 ignores competitions
assert not stocked(emulate(0, p=p1, game=ALL, competition=True))

# Part nolevel: opt-in, one word, restorable.
nl = os.path.join(d, "nl.so")
assert T.nolevel_state(lib(back)) == 0
run("patch", src, nl, "--parts", "nolevel")
p = lib(nl)
assert T.contents(p) == "omp=nolevel", T.contents(p)
assert changed(develified, p) == {0xA99CAC} and struct.unpack_from("<I", p, 0xA99CAC)[0] == 0x1400000D
run("patch", nl, back, "--parts", "nolevel", "--restore")
assert bytes(lib(back)) == develified
run("patch", nl, again, "--parts", "stock")
assert T.contents(lib(again)) == "omp=stock@v2+nolevel", T.contents(lib(again))

print("rr3_omp_test: ok")
