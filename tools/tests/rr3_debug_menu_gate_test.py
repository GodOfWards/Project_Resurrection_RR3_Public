#!/usr/bin/env python3
"""Checks tools/rr3_debug_menu.py part `menu` v2 (issue #635), part
`nophysfix` (#635 / #613), part `nowin` (#606 A8) and part `noplayerai`
(#635). Runs the lib's own code in an arm64 emulator
(unicorn: `python3 -m pip install unicorn`) on the develified lib patched
with `--parts menu,nophysfix,nowin,noplayerai` (and with `--menu-version 1`
for v1).
- The corner-tap release handler (0x10e8dbc) runs for real from its start,
  with the cheats-allowed object stubbed (the two vfuncs it calls) and a
  made-up protector, game object and OMP object in memory. Its result is
  seen through the tap counter (+0x260): it moves only when the gate lets
  the tap count. The third tap's 0x10e8aa0 is a stub.
- Gate cases: menus (no game mode), a career race (mode 2, career stream),
  a career Time Trial (mode 18), the Race Selector's Time Trial (mode 18,
  event 18130), a Race Selector race in another mode, online multiplayer
  (mode 24), an LTS race (stream type 7: WTT, TTC, Seasons), an LTS Time
  Trial, an OMP match (OMP state 3..8) while in the menus, OMP states 0, 2
  and 9, null event, null stream pointers.
- v1: every case counts the tap (no block), as before.
- nophysfix: the toggle body 0x14e935c returns at once; the flag byte
  (GOT 0x1f6f2e0) is untouched; on the develified lib it flips.
- nowin: the Win button's action 0x14e889c returns at its first
  instruction with nothing called; on the develified lib it goes on to its
  callees (stubbed) and the close call 0x10f796c.
- noplayerai: the Player AI body 0x14e8df8 returns at its first
  instruction with nothing called; on the develified lib it toggles
  tweakable 46 (0x146007c with w0 = 46, stubbed) and posts its two events.
It does not show any screen; only a test in game does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_debug_menu_gate_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_debug_menu as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
TOOL = os.path.join(HERE, "..", "rr3_debug_menu.py")
TEXT_END = 0x1E19AE0                  # first LOAD segment (VA == file offset)
GOT_PAGE = 0x1F6D000
GOT_SETTINGS, GOT_GAME, GOT_OMP, GOT_FIXFLAG = 0x1F6D5D0, 0x1F6D5D8, 0x1F6DAC0, 0x1F6F2E0
RELEASE, SHOW_INPUT, TOGGLE = 0x10E8DBC, 0x10E8AA0, 0x14E935C
WIN, WIN_CALLEES = 0x14E889C, (0xF95024, 0xF88194, 0xFD6430, 0x1169310, 0x10F796C)
PLAYER_AI, TWEAK_TOGGLE = 0x14E8DF8, 0x146007C
PLAYER_AI_CALLEES = (TWEAK_TOGGLE, 0x10E9650, 0x10E939C, 0x10F76F0, 0x1E17B70)
STACK, HEAP, DONE = 0x30000000, 0x40000000, 0x50000000
# made-up objects in HEAP
SETTINGS_HOLDER, SETTINGS_OBJ, CHEATS_OBJ = HEAP + 0x100, HEAP + 0x200, HEAP + 0x1000
VT_HOLDER, VT_CHEATS, STUB80, STUB20 = HEAP + 0x300, HEAP + 0x400, HEAP + 0x500, HEAP + 0x504
PROT, GAME, OMP, EVENT, TIER, STREAM, FLAG = (HEAP + 0x2000, HEAP + 0x10000, HEAP + 0x3000,
                                             HEAP + 0x4000, HEAP + 0x5000, HEAP + 0x6000, HEAP + 0x7000)
failed = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failed.append(what)


def q(uc, a, v):
    uc.mem_write(a, struct.pack("<Q", v))


def w(uc, a, v):
    uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))


def emu(d):
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0, (TEXT_END + 0xFFF) & ~0xFFF)
    uc.mem_write(0, bytes(d[:TEXT_END]))
    uc.mem_map(GOT_PAGE, 0x4000)                      # GOT pages (filled below; .got is not in the file's text)
    uc.mem_map(STACK, 0x100000)
    uc.mem_map(HEAP, 0x40000)
    uc.mem_map(DONE, 0x1000)
    # [[GOT 0x1f6d5d0]+0x28] vfunc 0x80 -> obj, its vfunc 0x20 -> cheats object (+0x561 = 0: never allowed)
    q(uc, GOT_SETTINGS, SETTINGS_HOLDER)
    q(uc, SETTINGS_HOLDER, SETTINGS_OBJ)
    q(uc, SETTINGS_OBJ + 0x28, SETTINGS_OBJ + 0x40)
    q(uc, SETTINGS_OBJ + 0x40, VT_HOLDER)
    q(uc, VT_HOLDER + 0x80, STUB80)
    q(uc, CHEATS_OBJ, VT_CHEATS)
    q(uc, VT_CHEATS + 0x20, STUB20)
    uc.mem_write(STUB80, struct.pack("<II", 0, 0))    # filled by hooks
    q(uc, GOT_GAME, HEAP + 0x8000)                    # -> game pointer slot
    q(uc, GOT_OMP, HEAP + 0x8008)                     # -> OMP pointer slot
    q(uc, GOT_FIXFLAG, FLAG)

    def hook(uc, addr, size, _):
        if addr == STUB80:
            uc.reg_write(R.UC_ARM64_REG_X0, CHEATS_OBJ)
        elif addr == STUB20:
            uc.reg_write(R.UC_ARM64_REG_X0, CHEATS_OBJ)
        elif addr == SHOW_INPUT:
            uc.reg_write(R.UC_ARM64_REG_X0, 1)
        else:
            return
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
    for a in (STUB80, STUB20, SHOW_INPUT):
        uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)
    return uc


def call(uc, fn, *args):
    for i, a in enumerate(args):
        uc.reg_write(R.UC_ARM64_REG_X0 + i, a)
    uc.reg_write(R.UC_ARM64_REG_SP, STACK + 0x80000)
    uc.reg_write(R.UC_ARM64_REG_LR, DONE)
    uc.emu_start(fn, DONE, count=10000)
    return uc.reg_read(R.UC_ARM64_REG_X0)


def setup(uc, omp_state=None, mode=None, event_id=1234, stream_type=0, event=True, tier=True, stream=True):
    q(uc, HEAP + 0x8008, OMP if omp_state is not None else 0)
    if omp_state is not None:
        w(uc, OMP + 0x4CC, omp_state)
    q(uc, HEAP + 0x8000, GAME)
    q(uc, GAME + 0x10D88, HEAP + 0x9000 if mode is not None else 0)
    w(uc, GAME + 0x10C78, mode if mode is not None else 0)
    q(uc, GAME + 0x113A0, EVENT if event else 0)
    w(uc, EVENT, event_id)
    q(uc, EVENT + 0x130, TIER if tier else 0)
    q(uc, TIER + 0x108, STREAM if stream else 0)
    w(uc, STREAM + 0x30, stream_type)


def tap_counts(d, **kw):
    """One corner tap after an armed counter: True if the gate let it count."""
    uc = emu(d)
    setup(uc, **kw)
    uc.mem_write(PROT + 0x258, b"\x01")             # touch was in a corner
    w(uc, PROT + 0x260, 0)                          # armed by an earlier tap
    q(uc, PROT + 0x250, HEAP + 0xA000)
    call(uc, RELEASE, PROT)
    cnt, = struct.unpack("<i", uc.mem_read(PROT + 0x260, 4))
    return cnt == 1


CASES = [
    # (name, kwargs, blocked by v2)
    ("menus, no race", dict(), False),
    ("menus, stale WTT event, no game mode", dict(stream_type=7), False),
    ("career race (mode 2)", dict(mode=2), False),
    ("career Time Trial (mode 18)", dict(mode=18), True),
    ("Race Selector Time Trial (mode 18, event 18130)", dict(mode=18, event_id=18130), False),
    ("Race Selector race, mode 0 (event 18130)", dict(mode=0, event_id=18130), False),
    ("online multiplayer (mode 24)", dict(mode=24), True),
    ("online multiplayer, no event (mode 24)", dict(mode=24, event=False), True),
    ("LTS race (mode 2, stream type 7)", dict(mode=2, stream_type=7), True),
    ("WTT / TTC Time Trial (mode 18, stream type 7)", dict(mode=18, stream_type=7), True),
    ("OMP match state 3, in the menus", dict(omp_state=3), True),
    ("OMP match state 8", dict(omp_state=8, mode=2), True),
    ("OMP state 0", dict(omp_state=0), False),
    ("OMP state 2 (not a match yet)", dict(omp_state=2), False),
    ("OMP state 9", dict(omp_state=9), False),
    ("race, null event (mode 2)", dict(mode=2, event=False), False),
    ("race, null tier (mode 2)", dict(mode=2, tier=False), False),
    ("race, null stream (mode 2)", dict(mode=2, stream=False), False),
]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        dev = os.path.join(tmp, "develified.so")
        v1 = os.path.join(tmp, "v1.so")
        v2 = os.path.join(tmp, "v2.so")
        subprocess.run([sys.executable, TOOL, "patch", LIB, dev, "--parts", "menu,nophysfix,nowin,noplayerai", "--restore"],
                       check=True, capture_output=True)
        subprocess.run([sys.executable, TOOL, "patch", LIB, v1, "--parts", "menu", "--menu-version", "1"],
                       check=True, capture_output=True)
        subprocess.run([sys.executable, TOOL, "patch", LIB, v2, "--parts", "menu,nophysfix,nowin,noplayerai"],
                       check=True, capture_output=True)
        d0, d1, d2 = T.load(dev), T.load(v1), T.load(v2)
    check(T.menu_version(d0) == 0 and T.menu_version(d1) == 1 and T.menu_version(d2) == 2,
          "check: menu develified / v1 / v2 recognised")
    check(T.contents(d1) == "debug-menu=menu", "contents(): v1 is debug-menu=menu")
    want = "debug-menu=menu@v2+nophysfix+nowin+noplayerai"
    check(T.contents(d2) == want, f"contents(): {want}")

    check(not tap_counts(d0), "develified: a corner tap never counts (cheats not allowed)")
    for name, kw, blocked in CASES:
        check(tap_counts(d1, **kw), f"v1, {name}: tap counts")
        got = tap_counts(d2, **kw)
        check(got == (not blocked), f"v2, {name}: {'blocked' if blocked else 'tap counts'}")

    for d, flips, what in ((d0, True, "develified"), (d2, False, "nophysfix")):
        uc = emu(d)
        uc.mem_write(FLAG, b"\x00")
        call(uc, TOGGLE, HEAP)
        flag = uc.mem_read(FLAG, 1)[0]
        check(flag == (1 if flips else 0), f"{what}: Fix Physics Steps toggle {'sets' if flips else 'leaves'} the flag")

    for d, patched, what in ((d0, False, "develified"), (d2, True, "nowin")):
        uc = emu(d)
        q(uc, HEAP + 0x8000, GAME)
        uc.mem_write(GOT_PAGE + 0x720, struct.pack("<Q", HEAP + 0x8000))   # GOT 0x1f6d720 -> some object
        q(uc, GOT_PAGE + 0x738, HEAP + 0x8010)                              # GOT 0x1f6d738 -> object, +0xe0 = 0
        q(uc, HEAP + 0x8010, HEAP + 0xB000)
        steps, called = [0], []

        def count(uc, addr, size, _):
            steps[0] += 1
        uc.hook_add(UC_HOOK_CODE, count, begin=WIN, end=WIN + 0x88)

        def stub(uc, addr, size, _):
            called.append(addr)
            uc.reg_write(R.UC_ARM64_REG_X0, 0)
            uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
        for a in WIN_CALLEES:
            uc.hook_add(UC_HOOK_CODE, stub, begin=a, end=a)
        call(uc, WIN, HEAP + 0x9000)
        if patched:
            check(steps[0] == 1 and not called, f"{what}: Win returns at once, nothing called ({steps[0]} step(s))")
        else:
            check(0x10F796C in called, f"{what}: Win runs its body (calls {[hex(c) for c in called]})")

    for d, patched, what in ((d0, False, "develified"), (d2, True, "noplayerai")):
        uc = emu(d)
        extra = 0x1F71000                                    # GOT page of 0x1f713c8 (event vtable)
        try:
            uc.mem_map(extra, 0x1000)
        except Exception:
            pass
        tls = HEAP + 0xC000                                  # stack guard: tpidr_el0 + 0x28
        uc.reg_write(R.UC_ARM64_REG_TPIDR_EL0, tls)
        q(uc, tls + 0x28, 0x1234567890)
        q(uc, GOT_PAGE + 0x670, HEAP + 0x8020)               # GOT 0x1f6d670 -> tweakables table pointer
        q(uc, HEAP + 0x8020, HEAP + 0xD000)
        q(uc, GOT_PAGE + 0xC88, HEAP + 0x8028)               # GOT 0x1f6dc88 -> game pointer
        q(uc, 0x1F6F4A8, HEAP + 0x8030)                      # GOT 0x1f6f4a8 -> ResumeGame vtable (made up)
        q(uc, 0x1F713C8, HEAP + 0x8038)                      # GOT 0x1f713c8 -> TweakableUpdate vtable (made up)
        steps, called = [0], []

        def count(uc, addr, size, _):
            steps[0] += 1
        uc.hook_add(UC_HOOK_CODE, count, begin=PLAYER_AI, end=PLAYER_AI + 0xb8)

        def stub(uc, addr, size, _):
            called.append((addr, uc.reg_read(R.UC_ARM64_REG_X0) & 0xFFFFFFFF))
            uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
        for a in PLAYER_AI_CALLEES:
            uc.hook_add(UC_HOOK_CODE, stub, begin=a, end=a)
        call(uc, PLAYER_AI, HEAP + 0x9000)
        addrs = [a for a, _ in called]
        if patched:
            check(steps[0] == 1 and not called,
                  f"{what}: Player AI returns at once, nothing called ({steps[0]} step(s))")
        else:
            check((TWEAK_TOGGLE, 46) in called and 0x10E939C in addrs and 0x1E17B70 not in addrs,
                  f"{what}: Player AI toggles tweakable 46 and posts its events "
                  f"({[(hex(a), x) for a, x in called]})")

    if failed:
        sys.exit(f"{len(failed)} check(s) failed")
    print("all checks passed")


if __name__ == "__main__":
    main()
