#!/usr/bin/env python3
"""Runs part `stock` of ios/tools/rr3_ios_omp.py v1.1 in an arm64 emulator
(unicorn: `python3 -m pip install unicorn`), with the game functions it
calls replaced by stubs (no game file). The hook (0x100ad0230..0x100ad0238)
runs inside a stand-in for the record fill and checks:
- the upgrade copy is always called with record+0x348 and the car's set;
- stock (reset on record+0x348, x21 = 0) during an OMP match (state 3..8)
  and in a running game mode whose event stream is a competition LTS;
- real (x21 = [[x20]]+0x10, no reset) with OMP state 0/2/9, no OMP object,
  no game object, no game mode, no event / +0x130 / +0x108, or a stream
  the competition test refuses (it gets the stream id in w0);
- x19, x20, sp, lr are kept.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_omp_stock_test.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_omp as M  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

HOOK = 0x100AD0230
COPY, RESET, IS_COMP = 0x1007830D0, 0x10078462C, 0x1000EB7CC
OMP_PTR, GAME_PTR = 0x103250CF0, 0x103251E60
RET = 0xDEAD0000
STK = 0x80000000
HEAP = 0x60000000
RECORD, STATE_PP, STATE, TUNING, SET = HEAP, HEAP + 0x1000, HEAP + 0x2000, HEAP + 0x3000, HEAP + 0x4000
OMP, GAME, EVENT, E130, E108 = HEAP + 0x5000, HEAP + 0x10000, HEAP + 0x40000, HEAP + 0x41000, HEAP + 0x42000
STREAM = 0x1234

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
for page in sorted({a & ~0xFFF for a in (HOOK, COPY, RESET, IS_COMP, OMP_PTR, GAME_PTR, M.STOCK_CAVE,
                                         M.STOCK_CAVE + 144, RET)}):
    mu.mem_map(page, 0x1000)
mu.mem_map(HEAP, 0x50000)
mu.mem_map(STK - 0x10000, 0x10000)
# a stand-in for the record fill around the hook, with a frame like the real one:
# stp x29,x30,[sp,#-16]! ; bl COPY ; ldr x8,[x20] ; ldr x21,[x8,#0x10] ; ldp x29,x30,[sp],#16 ; ret
mu.mem_write(HOOK - 4, struct.pack("<I", 0xA9BF7BFD) + bytes.fromhex("a8cbf297880240f9150940f9")
             + struct.pack("<II", 0xA8C17BFD, 0xD65F03C0))
for site, _old, new in M.PARTS["stock"].sites:
    mu.mem_write(site, new)
for a in (COPY, RESET, IS_COMP, RET):
    mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
calls = []
comp_answer = [1]


def hook(mu, addr, size, u):
    if addr == COPY:
        calls.append(("copy", mu.reg_read(R.UC_ARM64_REG_X0), mu.reg_read(R.UC_ARM64_REG_X1)))
        mu.reg_write(R.UC_ARM64_REG_X0, 0xBAD)          # clobber like a real call
        mu.reg_write(R.UC_ARM64_REG_X8, 0xBAD)
    elif addr == RESET:
        calls.append(("reset", mu.reg_read(R.UC_ARM64_REG_X0)))
    elif addr == IS_COMP:
        calls.append(("comp", mu.reg_read(R.UC_ARM64_REG_X0) & 0xFFFFFFFF))
        mu.reg_write(R.UC_ARM64_REG_X0, comp_answer[0])


mu.hook_add(UC_HOOK_CODE, hook)


def q(a, v):
    mu.mem_write(a, struct.pack("<Q", v))


def setup(omp_state=None, mode=0, event=True, e130=True, e108=True, comp=1, game=True):
    q(STATE_PP, STATE)
    q(STATE + 0x10, TUNING)
    q(OMP_PTR, OMP if omp_state is not None else 0)
    if omp_state is not None:
        mu.mem_write(OMP + 0x4CC, struct.pack("<I", omp_state))
    q(GAME_PTR, GAME if game else 0)
    q(GAME + 0x10070, mode)
    q(GAME + 0x10680, EVENT if event else 0)
    q(EVENT + 0x130, E130 if e130 else 0)
    q(E130 + 0x108, E108 if e108 else 0)
    mu.mem_write(E108 + 0x10, struct.pack("<I", STREAM))
    comp_answer[0] = comp


def run():
    calls.clear()
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(R.UC_ARM64_REG_X30, RET)
    mu.reg_write(R.UC_ARM64_REG_X0, RECORD + 0x348)
    mu.reg_write(R.UC_ARM64_REG_X1, SET)
    mu.reg_write(R.UC_ARM64_REG_X19, RECORD)
    mu.reg_write(R.UC_ARM64_REG_X20, STATE_PP)
    mu.reg_write(R.UC_ARM64_REG_X21, 0x5151)
    mu.emu_start(HOOK - 4, RET, count=10000)
    assert mu.reg_read(R.UC_ARM64_REG_X19) == RECORD and mu.reg_read(R.UC_ARM64_REG_X20) == STATE_PP
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
    assert calls[0] == ("copy", RECORD + 0x348, SET), calls
    return mu.reg_read(R.UC_ARM64_REG_X21), calls[1:]


def main():
    for st in range(3, 9):                              # OMP match in progress: stock
        setup(omp_state=st)
        x21, rest = run()
        assert x21 == 0 and rest == [("reset", RECORD + 0x348)], (st, rest)
    for st in (0, 2, 9):                                # OMP idle, no game mode: real
        setup(omp_state=st)
        x21, rest = run()
        assert x21 == TUNING and rest == [], (st, rest)
    setup(mode=0xAB)                                    # WTT / TTC game mode: stock
    x21, rest = run()
    assert x21 == 0 and rest == [("comp", STREAM), ("reset", RECORD + 0x348)], rest
    setup(mode=0xAB, comp=0)                            # other event: real
    x21, rest = run()
    assert x21 == TUNING and rest == [("comp", STREAM)], rest
    for kw in (dict(), dict(mode=0xAB, event=False), dict(mode=0xAB, e130=False),
               dict(mode=0xAB, e108=False), dict(mode=0xAB, game=False)):
        setup(**kw)
        x21, rest = run()
        assert x21 == TUNING and rest == [], (kw, rest)
    print("rr3_ios_omp_stock_test: all checks passed")


if __name__ == "__main__":
    main()
