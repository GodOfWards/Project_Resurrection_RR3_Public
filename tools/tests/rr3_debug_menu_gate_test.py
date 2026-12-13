#!/usr/bin/env python3
"""Checks tools/rr3_debug_menu.py part `menu` v2 (issue #635), v3
(issue #1498 A1(b): ImGui hidden in the same races) and v4 (#1498: no
Tweakables menu in them either), part
`nophysfix` (#635 / #613), part `nowin` (#606 A8) and part `noplayerai`
(#635). Runs the lib's own code in an arm64 emulator
(unicorn: `python3 -m pip install unicorn`) on the develified lib patched
with `--parts menu,nophysfix,nowin,noplayerai` (and with `--menu-version 1`
for v1, `--menu-version 2` for v2, `--menu-version 3` for v3).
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
- v3: the same tap results as v2 (its menu_gate is rewritten shorter).
  ImGui: the lib's own reads of the ImGui switch run for real, from the
  GOT loads to the branch that uses them: main menu bar 0x10fa094..
  0x10fa0c4, per-window begin 0x10fa564..0x10fa588 (x0, x1, s0, s1 must
  survive: window id, flags, size), and the touch handler 0xcd5e6c from
  its start (its two earlier checks stubbed false): it must reach 0xcd5ef0
  (the game takes the touch) or return. With the switch (byte 0x1fa2ba9)
  or the second flag (0x1fa2ba8) on: drawn / touches dropped wherever the
  menu is allowed, hidden / touches kept wherever v2 blocks the menu (the
  touch handler reads the switch only). v2 and develified: ImGui shown in
  every case.
- v4: the same tap and ImGui results as v3. The Tweakables toggle 0x13bd268
  runs for real on the game object (operator new, the menu constructor
  0x14e2b60 and the unique_ptr reset 0x1058e98 stubbed): in a race (state
  +0x1c0 = 1) it creates the menu where the menu is allowed and not where
  v2 blocks it; out of a race (state 2) never; with a menu open it closes
  it in every case. v3 and develified create it in every race.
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
GOT_IMGUI, GOT_IMGUI2, GOT_IMGUI_X21 = 0x1F6E7A0, 0x1F76030, 0x1F76028   # -> 0x1fa2ba9, 0x1fa2ba8, 0x1fa2bac
BAR_FROM, BAR_TO = 0x10FA094, 0x10FA0C4              # menu bar: GOT loads .. `cbz w8`
WIN_FROM, WIN_TO = 0x10FA564, 0x10FA588              # window begin: GOT loads .. `cbz w8`
INPUT, INPUT_GAME = 0xCD5E6C, 0xCD5EF0               # touch handler; past the ImGui check
INPUT_STUBS = (0x13833CC, 0xE3B0E8)                  # its two earlier checks (return false)
TWEAK, TWEAK_NEW, TWEAK_CTOR, TWEAK_RESET = 0x13BD268, 0x1E17B40, 0x14E2B60, 0x1058E98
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
IMGUI_BYTES = HEAP + 0x38000                          # +0 second flag, +1 switch, +4 x21's target
INPUT_OBJ = HEAP + 0x38100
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
    uc.mem_map(GOT_IMGUI2 & ~0xFFF, 0x1000)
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
    q(uc, GOT_IMGUI, IMGUI_BYTES + 1)
    q(uc, GOT_IMGUI2, IMGUI_BYTES)
    q(uc, GOT_IMGUI_X21, IMGUI_BYTES + 4)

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


def run(uc, start, stop, regs=None):
    uc.reg_write(R.UC_ARM64_REG_SP, STACK + 0x80000)
    uc.reg_write(R.UC_ARM64_REG_LR, DONE)
    for r, v in (regs or {}).items():
        uc.reg_write(r, v)
    uc.emu_start(start, stop, count=10000)


def imgui(d, switch=1, flag2=0, **kw):
    """(menu bar drawn, window begin draws, x0/x1/s0/s1 kept, game takes the touch)."""
    uc = emu(d)
    setup(uc, **kw)
    uc.mem_write(IMGUI_BYTES, bytes([flag2, switch]))
    run(uc, BAR_FROM, BAR_TO, {R.UC_ARM64_REG_X20: HEAP + 0xC000, R.UC_ARM64_REG_X29: STACK + 0x80100})
    bar = uc.reg_read(R.UC_ARM64_REG_W8) != 0
    uc = emu(d)
    setup(uc, **kw)
    uc.mem_write(IMGUI_BYTES, bytes([flag2, switch]))
    keep = {R.UC_ARM64_REG_X0: 0x2A, R.UC_ARM64_REG_X1: HEAP + 0x1234,
            R.UC_ARM64_REG_D0: 0x4321, R.UC_ARM64_REG_D1: 0x8765, R.UC_ARM64_REG_X29: STACK + 0x80100}
    run(uc, WIN_FROM, WIN_TO, {**keep, R.UC_ARM64_REG_X25: HEAP + 0xC000})
    win = uc.reg_read(R.UC_ARM64_REG_W8) != 0
    kept = all(uc.reg_read(r) == v for r, v in keep.items())
    uc = emu(d)
    setup(uc, **kw)
    uc.mem_write(IMGUI_BYTES, bytes([flag2, switch]))
    q(uc, INPUT_OBJ + 0x60, INPUT_OBJ + 0x100)
    q(uc, INPUT_OBJ + 0x100 + 0x17F8, INPUT_OBJ + 0x2000)
    q(uc, GOT_PAGE + 0x840, INPUT_OBJ + 0x3000)      # GOT 0x1f6d840 -> some object pointer
    reached = []

    def stub(uc, addr, size, _):
        if addr == INPUT_GAME:
            reached.append(addr)
            uc.emu_stop()
            return
        uc.reg_write(R.UC_ARM64_REG_X0, 0)
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
    for a in (*INPUT_STUBS, INPUT_GAME):
        uc.hook_add(UC_HOOK_CODE, stub, begin=a, end=a)
    run(uc, INPUT, DONE, {R.UC_ARM64_REG_X0: INPUT_OBJ})
    return bar, win, kept, bool(reached)


def tweakables(d, state=1, open_menu=False, **kw):
    """Run the Tweakables toggle on the game object: 'created', 'closed' or 'nothing'."""
    uc = emu(d)
    setup(uc, **kw)
    w(uc, GAME + 0x1C0, state)
    q(uc, GAME + 0x1800, HEAP + 0x30000 if open_menu else 0)
    called = []

    def stub(uc, addr, size, _):
        called.append((addr, uc.reg_read(R.UC_ARM64_REG_X1)))
        uc.reg_write(R.UC_ARM64_REG_X0, HEAP + 0x31000)
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
    for a in (TWEAK_NEW, TWEAK_CTOR, TWEAK_RESET):
        uc.hook_add(UC_HOOK_CODE, stub, begin=a, end=a)
    call(uc, TWEAK, GAME)
    if TWEAK_CTOR in [a for a, _ in called]:
        return "created"
    if (TWEAK_RESET, 0) in called:
        return "closed"
    return "nothing"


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
        v3 = os.path.join(tmp, "v3.so")
        v4 = os.path.join(tmp, "v4.so")
        subprocess.run([sys.executable, TOOL, "patch", LIB, dev, "--parts", "menu,nophysfix,nowin,noplayerai", "--restore"],
                       check=True, capture_output=True)
        subprocess.run([sys.executable, TOOL, "patch", LIB, v1, "--parts", "menu", "--menu-version", "1"],
                       check=True, capture_output=True)
        subprocess.run([sys.executable, TOOL, "patch", LIB, v2, "--parts", "menu,nophysfix,nowin,noplayerai",
                        "--menu-version", "2"], check=True, capture_output=True)
        subprocess.run([sys.executable, TOOL, "patch", LIB, v3, "--parts", "menu,nophysfix,nowin,noplayerai",
                        "--menu-version", "3"], check=True, capture_output=True)
        subprocess.run([sys.executable, TOOL, "patch", LIB, v4, "--parts", "menu,nophysfix,nowin,noplayerai"],
                       check=True, capture_output=True)
        d0, d1, d2, d3, d4 = T.load(dev), T.load(v1), T.load(v2), T.load(v3), T.load(v4)
    check(T.menu_version(d0) == 0 and T.menu_version(d1) == 1 and T.menu_version(d2) == 2
          and T.menu_version(d3) == 3 and T.menu_version(d4) == 4,
          "check: menu develified / v1 / v2 / v3 / v4 recognised")
    check(T.contents(d1) == "debug-menu=menu", "contents(): v1 is debug-menu=menu")
    want = "debug-menu=menu@v2+nophysfix+nowin+noplayerai"
    check(T.contents(d2) == want, f"contents(): {want}")
    want = "debug-menu=menu@v3+nophysfix+nowin+noplayerai"
    check(T.contents(d3) == want, f"contents(): {want}")
    want = "debug-menu=menu@v4+nophysfix+nowin+noplayerai"
    check(T.contents(d4) == want, f"contents(): {want} (the default)")

    check(not tap_counts(d0), "develified: a corner tap never counts (cheats not allowed)")
    for name, kw, blocked in CASES:
        check(tap_counts(d1, **kw), f"v1, {name}: tap counts")
        got = tap_counts(d2, **kw)
        check(got == (not blocked), f"v2, {name}: {'blocked' if blocked else 'tap counts'}")
        got = tap_counts(d3, **kw)
        check(got == (not blocked), f"v3, {name}: {'blocked' if blocked else 'tap counts'}")
        got = tap_counts(d4, **kw)
        check(got == (not blocked), f"v4, {name}: {'blocked' if blocked else 'tap counts'}")

    # ImGui: (switch, second flag) on in every case; both off shows nothing anywhere
    for name, kw, blocked in CASES:
        for d, what, hides in ((d0, "develified", False), (d2, "v2", False), (d3, "v3", blocked),
                               (d4, "v4", blocked)):
            for sw, f2, which in ((1, 0, "switch"), (0, 1, "second flag")):
                bar, win, kept, game = imgui(d, switch=sw, flag2=f2, **kw)
                ok = bar == win == (not hides) and game == (hides or not sw) and kept   # touches: switch only
                check(ok, f"{what}, ImGui {which} on, {name}: "
                          f"{'hidden, touches to the game' if hides else 'drawn'}"
                          f"{'' if hides else ', touches to ImGui' if sw else ', touches to the game'}"
                          f" (bar {bar}, window {win}, game touch {game}, regs kept {kept})")
        bar, win, kept, game = imgui(d3, switch=0, flag2=0, **kw)
        check(not bar and not win and game and kept, f"v3, ImGui off, {name}: nothing drawn, touches to the game")

    # Tweakables toggle (pause panel button, keyboard debug keys)
    for name, kw, blocked in CASES:
        for d, what, shut in ((d0, "develified", False), (d3, "v3", False), (d4, "v4", blocked)):
            got = tweakables(d, state=1, **kw)
            want = "nothing" if shut else "created"
            check(got == want, f"{what}, Tweakables toggle in a race, {name}: {want} (got {got})")
            got = tweakables(d, state=1, open_menu=True, **kw)
            check(got == "closed", f"{what}, Tweakables toggle with the menu open, {name}: closed (got {got})")
        got = tweakables(d4, state=2, **kw)
        check(got == "nothing", f"v4, Tweakables toggle out of a race (state 2), {name}: nothing (got {got})")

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
