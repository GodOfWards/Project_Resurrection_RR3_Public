#!/usr/bin/env python3
"""Checks tools/mods/rr3_gearbox.py (v3, issue #955) on the develified
library (unicorn: `python3 -m pip install unicorn`):
- tool: develified reads as develified, `contents()` gives ''; `patch`
  (all parts, and each part alone) changes only its sites and the cave
  0x1151cc4..0x1152138, `contents()` names the parts, `check` reads it;
  `--restore` gives back the develified lib byte for byte, also part by
  part (the cave goes back with the last part); a wrong word is refused;
  a gzipped OUT reads back the same; `problems()` flags zones without mode
  and mode without zones; v1 (b61) and v2 (b62) (`--version 1|2`) read
  as themselves with a warning, `patch` upgrades them to the same bytes
  as a fresh v3, and `--restore` gives develified back;
- the cave words match tools/asm/rr3_gearbox.s (rebuilt when llvm-mc,
  ld.lld and llvm-objcopy are installed; skipped otherwise);
- emulator runs of the lib's own code at each hook (the cave, and the
  lib's GetControlMethod 0x10b2c04, IsTiltMethod 0x12f0ee0 and ChangeGear
  0x15a7df0 run for real; the switch setter, dynamic_cast, the screen's
  find-by-id, the over-rev calls, doc dir, snprintf and fopen / fread /
  fwrite / fclose are stubs; a stub scrambles x0..x18 as a real call may):
  * zones (from 0xb1db08 to 0xb1db0c): for every method 0..10, a grid of
    points incl. every zone edge (two screen sizes), the zone decision is
    the reference's (Tilt A/C/C flipped: x >= 80%, up y < 50%; Tilt B:
    29% <= x < 71%, up 42% <= y < 70%, down 70% <= y < 98%); a zone touch
    gets x21 = 0, any other keeps the hit widget; Wheel A/B, Buttons and
    the gamepad methods never; switch off, a drag race listener or a hit
    on another widget: never; x19..x28 (but x21) and sp kept;
  * shifts: up calls ChangeGear(+1) (the real one moves the requested
    gear) below the top gear, not at it; down copies the input update's
    over-rev check (the stubs see the same calls and arguments as the
    lib's own block 0xc29588..0xc295dc, and the decision is that block's
    w22), not from neutral; no shift outside mode 2, while reversing, with
    a shift under way or no car (the touch still gets no pedal);
  * mode: the input update from 0xc29370 (after its input-callback exit)
    to 0xc294b4, through the mode test at 0xc29378/0xc2937c and the write
    at 0xc294b0 (the bindings check 0x115c5bc is a stub: unbound, touch),
    starting from mode 0 (a race start: Auto), 2 and 7, for car 0 (the
    player) and another car (AI): develified ends with 0; v3 ends with 2
    only for car 0 with the flag on and a tilt method, else 0 (AI cars
    always 0; no game object: 0); v2 ends with 2 for the AI car too (the
    b62-stable bug: the bots can't move); v1 ends with 0 from mode 0 even
    with Manual on (the b61-stable bug);
  * screen size: GOT 0x1f6df18 -> the variable at 0x1fb5c10 -> the screen
    object (+8 width, +0xc height), as the game reads it (0x13b913c,
    0x10b22e8); NULL screen: no zone; v1 (one load short, the second b61
    bug) never sees a zone;
  * flag and file: the first user reads files/doc/gearbox.dat once (path
    from the doc dir), "RRGB", version >= 1, manual; no file / other magic
    / version 0 = Auto; the flag word (tweakable 0x267's value) becomes
    0x80000000 | manual, so the lib's one reader (>= 1 -> gear report)
    stays off; a reset to 0 reads the file again;
  * switch setup (0xd9de84): the original setter call, then the new
    switch set from the flag; no switch in the GUI (EA's file) or a widget
    that isn't a switch: only the original call;
  * switch handler (0xd9e298): event 3 on 0x520aea0e stores the switch's
    state in the flag, writes the 12-byte file and leaves at 0xd9e590;
    another id or event goes on at 0xd9e29c with w1 = the id;
- gui part: make_gui on a file shaped like EA's (the lines of PhilouFox's
  diff at their line numbers) gives PhilouFox's lines exactly (+1057
  bytes); with EA's real file in game/gui/DisplayMenu.gui, `gui` writes a
  file with PhilouFox's md5 (skipped when the file is not there).
It does not drive a car; only a test in game does (docs/gearbox.md).

Usage: python3 tools/tests/rr3_gearbox_test.py (needs unicorn)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from fractions import Fraction

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn import arm64_const as A

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "mods"))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_gearbox as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "mods", "rr3_gearbox.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_gearbox.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
EA_GUI = os.path.join(HERE, "..", "..", "game", "gui", "DisplayMenu.gui")
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731

# Made-up memory.
G, TWK, SCR, CAR, TR, STACK, HEAP, STUBS, CELLS = (
    0x20000000, 0x21000000, 0x22000000, 0x23000000, 0x23100000, 0x24000000, 0x25000000,
    0x26000000, 0x27000000)
AICAR, AITR = 0x23200000, 0x23300000      # another car of the race (an AI car)
SCREEN, VTABLE, OLD_SWITCH, NEW_SWITCH, OTHER_WIDGET, BRAKE, GAS = (
    HEAP, HEAP + 0x1000, HEAP + 0x2000, HEAP + 0x3000, HEAP + 0x4000, HEAP + 0x5000, HEAP + 0x6000)
DOC = HEAP + 0x8000
FIND = STUBS                          # the screen's find-by-id (vtable +0x28)
TYPE_SRC, TYPE_SWITCH = 0x29000100, 0x29000200   # what the two GOT type entries hold
GOT_G, GOT_TWK, GOT_SCR, GOT_SRC, GOT_SW = 0x1F6D5D8, 0x1F6D670, 0x1F6DF18, 0x1F6DC98, 0x1F71790
BIND = 0x115C5BC                      # the input update's bindings check (stub: unbound)
CODE = [(0xB1D000, 0x2000), (0xC28000, 0x2000), (0xD9D000, 0x2000), (0x1084000, 0x1000),
        (0x10B2000, 0x1000), (0x12A5000, 0x1000), (0x12F0000, 0x2000), (0x1151000, 0x2000),
        (0x115C000, 0x1000),
        (0x15A4000, 0x4000), (0x1E17000, 0x3000), (0x404000, 0x1000), (0x42E000, 0x1000),
        (0x1F6D000, 0x2000), (0x1F71000, 0x1000)]
DATA = {G: 0x20000, TWK: 0x20000, SCR: 0x1000, CAR: 0x1000, TR: 0x1000, HEAP: 0x10000, STUBS: 0x1000,
        CELLS: 0x1000, AICAR: 0x1000, AITR: 0x1000}
STUB_ADDRS = [T.SET_SWITCH, T.DYNCAST, T.RPM_A, T.RPM_B, T.RPM_C, T.DOC_DIR, T.SNPRINTF,
              T.FOPEN, T.FWRITE, T.FREAD, T.FCLOSE, FIND, BIND]
TILT = {0, 2, 8, 9}


class Emu:
    """One emulator per lib; every run starts from fresh data memory."""

    def __init__(self, lib):
        self.lib = lib
        mu = self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        for base, size in CODE:
            mu.mem_map(base, size)
            mu.mem_write(base, bytes(lib[base:base + size]))
        for base, size in DATA.items():
            mu.mem_map(base, size)
        mu.mem_map(STACK, 0x100000)
        mu.mem_write(STUBS, struct.pack("<I", 0xD65F03C0))     # ret, never reached
        self.files = {}
        self.stop_at = set()
        mu.hook_add(UC_HOOK_CODE, self.hook)

    def reset(self):
        mu = self.mu
        for base, size in DATA.items():
            if base != STUBS:
                mu.mem_write(base, b"\0" * size)
        for got, cell, val in ((GOT_G, CELLS, G), (GOT_TWK, CELLS + 8, TWK), (GOT_SCR, CELLS + 0x10, SCR),
                               (GOT_SRC, None, TYPE_SRC), (GOT_SW, None, TYPE_SWITCH)):
            if cell is None:
                mu.mem_write(got, struct.pack("<Q", val))
            else:
                mu.mem_write(got, struct.pack("<Q", cell))
                mu.mem_write(cell, struct.pack("<Q", val))
        # Tweakable 0x267: value at +0x12088, its pointer at +0x12090 (to itself).
        mu.mem_write(TWK + T.FLAG_PTR, struct.pack("<Q", TWK + T.FLAG_VALUE))
        mu.mem_write(DOC, b"/data/files/doc/\0")
        mu.mem_write(SCREEN, struct.pack("<Q", VTABLE))
        mu.mem_write(VTABLE + 0x28, struct.pack("<Q", FIND))
        self.calls = []
        self.handles = {}
        self.gui_has_switch = True
        self.new_switch_is_switch = True
        self.rpm = (1000.0, 0.5, 5000.0)       # what RPM_A, RPM_B, RPM_C return in s0
        self.stopped = None

    # -- memory helpers
    def w32(self, a, v):
        self.mu.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

    def r32(self, a):
        return struct.unpack("<I", bytes(self.mu.mem_read(a, 4)))[0]

    def w64(self, a, v):
        self.mu.mem_write(a, struct.pack("<Q", v))

    def cstr(self, a):
        out = b""
        while True:
            c = bytes(self.mu.mem_read(a + len(out), 1))
            if c == b"\0":
                return out.decode()
            out += c

    def flag_word(self):
        return self.r32(TWK + T.FLAG_VALUE)

    # -- stubs
    def ret(self, x0=None):
        mu = self.mu
        for i in range(1, 19):
            mu.reg_write(X(i), 0xBAD00000 + i)
        if x0 is not None:
            mu.reg_write(X(0), x0)
        mu.reg_write(A.UC_ARM64_REG_PC, mu.reg_read(X(30)))

    def hook(self, mu, addr, size, _):
        if addr in self.stop_at:
            self.stopped = addr
            mu.emu_stop()
            return
        if addr == T.CHANGE_GEAR:      # the real one runs; only noted
            self.calls.append(("gear", mu.reg_read(X(0)), mu.reg_read(X(1)) & 0xFFFFFFFF))
            return
        if addr not in STUB_ADDRS:
            return
        x = [mu.reg_read(X(i)) for i in range(4)]
        if addr == T.SET_SWITCH:
            self.calls.append(("set", x[0], x[1] & 0xFFFFFFFF, x[2] & 0xFFFFFFFF))
            self.ret()
        elif addr == BIND:
            self.calls.append(("bind", x[0]))
            self.ret(0)
        elif addr == FIND:
            self.calls.append(("find", x[0], x[1] & 0xFFFFFFFF, x[2] & 0xFFFFFFFF, x[3] & 0xFFFFFFFF))
            hit = x[1] & 0xFFFFFFFF == T.SWITCH_ID and self.gui_has_switch
            self.ret(NEW_SWITCH if hit else 0)
        elif addr == T.DYNCAST:
            self.calls.append(("cast", x[0], x[1], x[2], x[3]))
            assert (x[1], x[2], x[3]) == (TYPE_SRC, TYPE_SWITCH, 0), [hex(v) for v in x]
            ok = x[0] in (OLD_SWITCH, NEW_SWITCH) and (x[0] != NEW_SWITCH or self.new_switch_is_switch)
            self.ret(x[0] if ok else 0)
        elif addr in (T.RPM_A, T.RPM_B, T.RPM_C):
            k = (T.RPM_A, T.RPM_B, T.RPM_C).index(addr)
            self.calls.append(("rpm" + "ABC"[k], x[0], x[1] & 0xFFFFFFFF, x[2] & 0xFFFFFFFF))
            self.ret()
            mu.reg_write(A.UC_ARM64_REG_S0, struct.unpack("<I", struct.pack("<f", self.rpm[k]))[0])
        elif addr == T.DOC_DIR:
            self.ret(DOC)
        elif addr == T.SNPRINTF:
            fmt, arg = self.cstr(x[2]), self.cstr(x[3])
            assert fmt.count("%s") == 1 and "%" not in fmt.replace("%s", "")
            s = fmt.replace("%s", arg).encode()[:x[1] - 1] + b"\0"
            mu.mem_write(x[0], s)
            self.ret(len(s) - 1)
        elif addr == T.FOPEN:
            path, mode = self.cstr(x[0]), self.cstr(x[1])
            self.calls.append(("fopen", path, mode))
            if mode == "r" and path not in self.files:
                self.ret(0)
            else:
                h = 0x7000 + len(self.handles) + 1
                self.handles[h] = [path, mode, 0, b""]
                self.ret(h)
        elif addr == T.FREAD:
            h = self.handles[x[3]]
            data = self.files[h[0]][h[2]:h[2] + x[1] * x[2]]
            h[2] += len(data)
            mu.mem_write(x[0], data)
            self.calls.append(("fread", x[1], x[2]))
            self.ret(len(data) // max(x[1], 1))
        elif addr == T.FWRITE:
            h = self.handles[x[3]]
            h[3] += bytes(mu.mem_read(x[0], x[1] * x[2]))
            self.calls.append(("fwrite", x[1], x[2]))
            self.ret(x[2])
        elif addr == T.FCLOSE:
            h = self.handles.pop(x[0])
            if h[1] == "w":
                self.files[h[0]] = h[3]
            self.calls.append(("fclose",))
            self.ret(0)

    def run(self, start, stops, regs, sp_frame=None):
        mu = self.mu
        sp = STACK + 0x80000
        mu.reg_write(A.UC_ARM64_REG_SP, sp)
        saved = {i: 0x5A5A0000 + i for i in range(19, 29)}
        saved.update({k: v for k, v in regs.items() if k >= 19})
        for i in range(0, 31):
            mu.reg_write(X(i), regs.get(i, saved.get(i, 0xC0DE0000 + i)))
        mu.reg_write(A.UC_ARM64_REG_X29, regs.get(29, STACK + 0x90000))
        mu.reg_write(A.UC_ARM64_REG_X30, regs.get(30, 0xDEAD0))
        self.stop_at = set(stops)
        self.stopped = None
        mu.emu_start(start, 0, count=20000)
        assert self.stopped in stops, f"stopped at {mu.reg_read(A.UC_ARM64_REG_PC):#x}, not {stops}"
        return {i: mu.reg_read(X(i)) for i in range(0, 29)}, mu.reg_read(A.UC_ARM64_REG_SP), sp, saved


FILE = "/data/files/doc/gearbox.dat"
RECORD = lambda manual, magic=b"RRGB", version=1: magic + struct.pack("<II", version, manual)  # noqa: E731
HIT_NONE = 0


def f32(v):
    return struct.unpack("<I", struct.pack("<f", v))[0]


def race(emu, method, flag=1, W=2340, H=1080, car=True, mode=2, gear=2, count=6, requested=None,
         reverse=0, limit=7000.0, drag=False, hit=BRAKE):
    """Race state in fresh memory. flag: 0/1 = already read, None = not read yet."""
    emu.reset()
    emu.w32(G + 0x10CA4 + 0x9C, -1)               # no override
    emu.w32(G + 0x10CA4 + 0x14, method)
    emu.w32(SCR + 8, W)
    emu.w32(SCR + 0xC, H)
    if flag is not None:
        emu.w32(TWK + T.FLAG_VALUE, 0x80000000 | flag)
    l = G + 0x10560
    emu.w64(l, HEAP + 0x9000)
    emu.w64(l + 8, HEAP + 0x9008 if drag else HEAP + 0x9000)
    emu.w64(l + 0x18, BRAKE)
    emu.w64(l + 0x20, GAS)
    emu.w64(l + 0xB0, hit)
    if car:
        emu.w64(G + 0x5508, CAR)
    emu.w64(CAR + 0x450, TR)
    emu.mu.mem_write(CAR + 0x80C, bytes([reverse]))
    emu.w32(TR + 0x28, count)
    emu.w32(TR + 0x2C, gear)
    emu.w32(TR + 0x54, gear if requested is None else requested)
    emu.w32(TR + 0x2A0, mode)
    emu.w32(TR + 0xA4, f32(limit))


def touch(emu, x, y):
    """OnTouchBegin from 0xb1db08 to 0xb1db0c: (x21, ChangeGear deltas)."""
    hit = struct.unpack("<Q", bytes(emu.mu.mem_read(G + 0x10560 + 0xB0, 8)))[0]
    regs, sp1, sp0, saved = emu.run(0xB1DB08, [0xB1DB0C],
                                    {19: HEAP + 0xA000, 20: G, 21: 0x1234, 23: G + 0x10560, 24: y, 25: x})
    assert sp1 == sp0, "sp changed"
    want = {**saved, 19: HEAP + 0xA000, 20: G, 23: G + 0x10560, 24: y, 25: x}
    for i in range(19, 29):
        if i != 21:
            assert regs[i] == want[i], f"x{i} changed: {regs[i]:#x}"
    gears = [c[2] for c in emu.calls if c[0] == "gear"]
    assert all(c[1] == TR for c in emu.calls if c[0] == "gear")
    assert regs[21] in (hit, 0), hex(regs[21])
    return regs[21], [d - (1 << 32) if d >> 31 else d for d in gears]


def ref_zone(m, x, y, W, H):
    fx, fy = Fraction(x, W), Fraction(y, H)
    if m == 2:
        if not Fraction(29, 100) <= fx < Fraction(71, 100):
            return None
        if Fraction(42, 100) <= fy < Fraction(70, 100):
            return "up"
        if Fraction(70, 100) <= fy < Fraction(98, 100):
            return "down"
        return None
    if m in (0, 8, 9):
        if fx < Fraction(80, 100):
            return None
        return "up" if fy < Fraction(1, 2) else "down"
    return None


def edges(n, pcts):
    out = {0, 1, n // 2, n - 1}
    for p in pcts:
        e = -(-p * n // 100)                       # first pixel at or past p%
        out |= {e - 1, e, e + 1}
    return sorted(v for v in out if 0 <= v < n)


def check_zones(emu, patched):
    n = 0
    for W, H in ((2340, 1080), (1001, 563)):
        xs = edges(W, (29, 71, 80))
        ys = edges(H, (42, 50, 70, 98))
        for m in range(11):
            for x in xs:
                for y in ys:
                    race(emu, m, W=W, H=H)
                    x21, gears = touch(emu, x, y)
                    z = ref_zone(m, x, y, W, H) if patched else None
                    assert (x21 == 0) == (z is not None), (m, x, y, W, H, z)
                    assert gears == {None: [], "up": [1], "down": [-1]}[z], (m, x, y, gears)
                    n += 1
    return n


def zone_points(m, W=2340, H=1080):
    """(up point, down point, outside point) for a tilt method."""
    if m == 2:
        return (W // 2, H * 55 // 100), (W // 2, H * 80 // 100), (W // 10, H // 2)
    return (W * 9 // 10, H // 4), (W * 9 // 10, H * 3 // 4), (W // 2, H // 2)


def check_shifts(emu):
    up, down, out = zone_points(0)
    # The pedal widgets and nothing: eligible; another widget: never.
    for hit in (HIT_NONE, BRAKE, GAS):
        race(emu, 0, hit=hit)
        assert touch(emu, *up) == (0, [1])
    race(emu, 0, hit=OTHER_WIDGET)
    assert touch(emu, *up) == (OTHER_WIDGET, [])
    race(emu, 0, hit=BRAKE)
    assert touch(emu, *out) == (BRAKE, [])
    # Switch off, drag race listener: never; nothing read from the file.
    for kw in ({"flag": 0}, {"drag": True}):
        race(emu, 0, hit=BRAKE, **kw)
        assert touch(emu, *up) == (BRAKE, []), kw
    # Up: the real ChangeGear moves the requested gear; not at the top.
    race(emu, 0, gear=2, count=6)
    assert touch(emu, *up) == (0, [1]) and emu.r32(TR + 0x54) == 3
    race(emu, 0, gear=5, count=6)
    assert touch(emu, *up) == (0, [])
    race(emu, 0, gear=-1, count=6)                 # neutral -> 1st
    assert touch(emu, *up) == (0, [1]) and emu.r32(TR + 0x54) == 0
    # Down: the over-rev check, not from neutral; 1st -> neutral is allowed.
    for gear, rpm_c, limit, ok in ((3, 5000.0, 7000.0, True), (3, 7000.0, 7000.0, False),
                                   (3, 9000.0, 7000.0, False), (0, 100.0, 7000.0, True),
                                   (-1, 100.0, 7000.0, False)):
        race(emu, 0, gear=gear, limit=limit)
        emu.rpm = (1234.0, 0.25, rpm_c)
        x21, gears = touch(emu, *down)
        assert x21 == 0 and gears == ([-1] if ok else []), (gear, rpm_c, gears)
        rpm = [c for c in emu.calls if c[0].startswith("rpm")]
        if gear == -1:
            assert rpm == []
        else:
            assert rpm[0][:2] == ("rpmA", TR) and rpm[1:] == [
                ("rpmB", TR, gear & 0xFFFFFFFF, 0), ("rpmC", TR, (gear - 1) & 0xFFFFFFFF, 0)], rpm
            if ok:
                assert emu.r32(TR + 0x54) == (gear - 1) & 0xFFFFFFFF
            # The lib's own check (0xc29588..0xc29610) on the same state: w22.
            race(emu, 0, gear=gear, limit=limit)
            emu.rpm = (1234.0, 0.25, rpm_c)
            regs, _, _, _ = emu.run(0xC29588, [0xC29610], {19: CAR, 23: TR})
            game = [c for c in emu.calls if c[0].startswith("rpm")]
            assert game[0][:2] == rpm[0][:2] and game[1:] == rpm[1:], (game, rpm)
            assert (regs[22] & 1) == ok, (gear, rpm_c, regs[22])
    # No shift outside mode 2, reversing, with a shift under way, or no car;
    # the touch still gets no pedal.
    for kw in ({"mode": 0}, {"mode": 1}, {"reverse": 1}, {"requested": 3}, {"car": False}):
        race(emu, 0, **kw)
        assert touch(emu, *up) == (0, []), kw
        race(emu, 0, **kw)
        assert touch(emu, *down) == (0, []), kw
    # Every tilt method shifts both ways; the others never.
    for m in range(11):
        u, dn, o = zone_points(m)
        race(emu, m)
        assert touch(emu, *u) == ((0, [1]) if m in TILT else (BRAKE, [])), m
        race(emu, m)
        assert touch(emu, *dn) == ((0, [-1]) if m in TILT else (BRAKE, [])), m
        race(emu, m)
        assert touch(emu, *o) == (BRAKE, []), m
    # No screen object yet (the variable at 0x1fb5c10 is NULL): no zone.
    race(emu, 0)
    emu.w64(CELLS + 0x10, 0)
    assert touch(emu, *up) == (BRAKE, [])
    # A gamepad override (+0x9c) is the method GetControlMethod returns.
    race(emu, 0)
    emu.w32(G + 0x10CA4 + 0x9C, 6)
    assert touch(emu, *up) == (BRAKE, [])


def mode_run(emu, start, car=CAR, tr=TR):
    """The input update from 0xc29370 to 0xc294b4 for `car` (CAR = car 0,
    the player; AICAR = another car) with the mode at `start`: the mode it
    ends with."""
    emu.w64(car + 0x450, tr)
    emu.w32(tr + 0x2A0, start)
    n = len(emu.calls)
    regs, sp1, sp0, saved = emu.run(0xC29370, [0xC294B4], {19: car, 20: 16})
    assert sp1 == sp0 and all(regs[i] == saved[i] for i in range(21, 29)), "callee-saved changed"
    assert regs[19] == car and regs[20] == 16
    binds = [c for c in emu.calls[n:] if c[0] == "bind"]
    assert binds == ([] if start == 0 and emu.r32(tr + 0x2A0) == 0 else [("bind", car + 0x710)]), binds
    return emu.r32(tr + 0x2A0)


def check_mode(emu, version):
    """version: 0 develified, 1, 2 or 3; the player's car and an AI car."""
    for m in range(11):
        for flag in (0, 1):
            for start in (0, 2, 7):
                for player in (True, False):
                    race(emu, m, flag=flag)
                    manual = flag and m in TILT
                    want = 2 if manual and (version == 2 or (version == 3 and player)
                                            or (version == 1 and start)) else 0
                    got = mode_run(emu, start) if player else mode_run(emu, start, AICAR, AITR)
                    assert got == want, (version, m, flag, start, player)
                    assert not [c for c in emu.calls if c[0] == "fopen"]      # already read
    # No game object yet: Auto (v3 checks G before anything reads it).
    if version in (0, 3):
        race(emu, 0)
        emu.w64(CELLS, 0)
        assert mode_run(emu, 0) == 0


def check_file(emu):
    fopens = lambda: [c for c in emu.calls if c[0] == "fopen"]  # noqa: E731
    cases = [(None, 0), (RECORD(1), 1), (RECORD(0), 0), (RECORD(7), 1), (RECORD(1, b"RRDM"), 0),
             (RECORD(1, version=0), 0), (RECORD(1, version=2), 1), (b"RRGB", 0), (RECORD(1)[:8], 0)]
    for data, manual in cases:
        emu.files = {} if data is None else {FILE: data}
        race(emu, 0, flag=None)
        assert emu.flag_word() == 0
        assert mode_run(emu, 0) == 2 * manual, data
        assert fopens() == [("fopen", FILE, "r")], emu.calls
        assert emu.flag_word() == 0x80000000 | manual
        # The lib's one reader: >= 1 means a gear report; ours is negative.
        assert struct.unpack("<i", struct.pack("<I", emu.flag_word()))[0] < 1
        emu.calls = []
        assert mode_run(emu, 0) == 2 * manual and fopens() == []      # read once
        emu.w32(TWK + T.FLAG_VALUE, 0)                                 # reset: read again
        assert mode_run(emu, 0) == 2 * manual and fopens() == [("fopen", FILE, "r")]
    # Before the tweakables exist: Auto, no file read.
    emu.files = {FILE: RECORD(1)}
    race(emu, 0, flag=None)
    emu.w64(CELLS + 8, 0)
    assert mode_run(emu, 0) == 0 and fopens() == []
    # The first touch reads the file too.
    race(emu, 0, flag=None)
    assert touch(emu, *zone_points(0)[0]) == (0, [1]) and len(fopens()) == 1


def setup_run(emu, state=1):
    regs, sp1, sp0, saved = emu.run(0xD9DE84, [0xD9DE88], {0: OLD_SWITCH, 1: state, 2: 0, 19: SCREEN})
    assert sp1 == sp0 and regs[19] == SCREEN and all(regs[i] == saved[i] for i in range(20, 29))
    return [c for c in emu.calls if c[0] in ("set", "find", "cast")]


def check_setup(emu, patched):
    for file_manual in (None, 0, 1):
        for state in (0, 1):
            race(emu, 0, flag=None)
            emu.files = {} if file_manual is None else {FILE: RECORD(file_manual)}
            calls = setup_run(emu, state)
            want = [("set", OLD_SWITCH, state, 0)]
            if patched:
                want += [("find", SCREEN, T.SWITCH_ID, 0, 0), ("cast", NEW_SWITCH, TYPE_SRC, TYPE_SWITCH, 0),
                         ("set", NEW_SWITCH, file_manual or 0, 0)]
            assert calls == want, (calls, want)
    if patched:
        race(emu, 0, flag=1)
        emu.gui_has_switch = False                 # EA's DisplayMenu.gui
        assert setup_run(emu) == [("set", OLD_SWITCH, 1, 0), ("find", SCREEN, T.SWITCH_ID, 0, 0)]
        race(emu, 0, flag=1)
        emu.new_switch_is_switch = False           # that id on another kind of widget
        assert [c[0] for c in setup_run(emu)] == ["set", "find", "cast"]


def handler_run(emu, widget, wid, event, state):
    emu.w32(widget + 0x34, wid)
    emu.mu.mem_write(widget + 0x2A1, bytes([state]))
    regs, sp1, sp0, _ = emu.run(0xD9E298, [0xD9E590, 0xD9E29C], {0: widget, 19: SCREEN, 20: event})
    assert sp1 == sp0
    return emu.stopped, regs[1] & 0xFFFFFFFF


def check_handler(emu, patched):
    for flag in (0, 1):
        for state in (0, 1):
            for event in (0, 1, 3):
                race(emu, 0, flag=flag)
                emu.files = {}
                at, w1 = handler_run(emu, NEW_SWITCH, T.SWITCH_ID, event, state)
                if patched and event == 3:
                    assert at == 0xD9E590, hex(at)
                    assert emu.flag_word() == 0x80000000 | state
                    assert emu.files == {FILE: RECORD(state)}, emu.files
                    assert [c[0] for c in emu.calls if c[0].startswith("f")] == ["fopen", "fwrite", "fclose"]
                    assert ("fopen", FILE, "w") in emu.calls and ("fwrite", 1, 12) in emu.calls
                else:
                    assert (at, w1) == (0xD9E29C, T.SWITCH_ID) and emu.files == {}
                    assert emu.flag_word() == 0x80000000 | flag
    # Other switches: on at 0xd9e29c with their id, nothing stored.
    for wid in (0x520AE747, 0x520AEA0F, 0x520AEA0E ^ 0x10000):
        race(emu, 0, flag=0)
        emu.files = {}
        assert handler_run(emu, OLD_SWITCH, wid, 3, 1) == (0xD9E29C, wid) and emu.files == {}
    if patched:
        race(emu, 0, flag=0)
        emu.files = {}
        emu.new_switch_is_switch = False
        assert handler_run(emu, NEW_SWITCH, T.SWITCH_ID, 3, 1)[0] == 0xD9E590
        assert emu.files == {} and emu.flag_word() == 0x80000000
        # Turned on: the next race's mode reads the new flag, no file read.
        race(emu, 0, flag=0)
        emu.files = {}
        handler_run(emu, NEW_SWITCH, T.SWITCH_ID, 3, 1)
        emu.calls = []
        assert mode_run(emu, 2) == 2 and not [c for c in emu.calls if c[0] == "fopen"]


def run_tool(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def changed(a, b, block=0x10000):
    """Offsets where a and b differ (same length)."""
    out = set()
    for s in range(0, len(a), block):
        if a[s:s + block] != b[s:s + block]:
            out |= {i for i in range(s, min(s + block, len(a))) if a[i] != b[i]}
    return out


def check_tool(dev, t):
    assert T.contents(dev) == "" and T.parts_on(dev) == [] and T.problems(dev) == []
    assert "develified" in run_tool("check", DEVELIFIED).stdout
    sites = {p: {a + i for a, _, _ in T.SITES[p] for i in range(4)} for p in T.PARTS}
    cave = set(range(T.CAVE, T.CAVE_END))
    out = os.path.join(t, "p.so")
    for parts in (None, "switch", "zones", "mode", "zones,mode", "switch,zones"):
        args = ["patch", DEVELIFIED, out] + ([] if parts is None else ["--parts", parts])
        r = run_tool(*args)
        on = list(T.PARTS) if parts is None else parts.split(",")
        new = open(out, "rb").read()
        assert len(new) == len(dev)
        diff = changed(dev, new)
        allowed = cave | set().union(*(sites[p] for p in on))
        assert diff <= allowed, parts
        assert all(new[a:a + 4] != dev[a:a + 4] for p in on for a, _, _ in T.SITES[p]), parts
        assert len(diff & cave) > 900, "cave not written"
        assert T.contents(new) == "gearbox@v3=" + "+".join(p for p in T.PARTS if p in on), T.contents(new)
        assert ("warning" in r.stdout) == bool(T.problems(new)), r.stdout
        assert "patched v3" in run_tool("check", out).stdout
    # The two incomplete combinations are flagged; the full one is not.
    for parts, n in (("zones", 1), ("mode", 1), ("switch", 0), ("zones,mode", 0)):
        run_tool("patch", DEVELIFIED, out, "--parts", parts)
        assert len(T.problems(open(out, "rb").read())) == n, parts
    # Restore: all, then part by part (the cave goes with the last part).
    full, back = os.path.join(t, "full.so"), os.path.join(t, "back.so")
    run_tool("patch", DEVELIFIED, full)
    run_tool("patch", full, back, "--restore")
    assert open(back, "rb").read() == dev
    run_tool("patch", full, back, "--restore", "--parts", "switch,zones")
    b = open(back, "rb").read()
    assert T.contents(b) == "gearbox@v3=mode" and T.cave_version(b) == 3
    run_tool("patch", back, back, "--restore", "--parts", "mode")
    assert open(back, "rb").read() == dev
    # gz output; wrong bytes and unknown parts refused.
    gz = os.path.join(t, "p.so.gz")
    run_tool("patch", DEVELIFIED, gz)
    assert gzip.open(gz).read() == open(full, "rb").read()
    bad = bytearray(open(full, "rb").read())
    struct.pack_into("<I", bad, 0xB1DB08, 0xD503201F)
    open(out, "wb").write(bad)
    assert "unexpected bytes" in run_tool("check", out, ok=False).stderr
    bad = bytearray(dev)
    struct.pack_into("<I", bad, T.CAVE + 0x100, 0)
    open(out, "wb").write(bad)
    assert T.contents(bytes(bad)) is None
    run_tool("patch", out, os.path.join(t, "x.so"), ok=False)
    run_tool("patch", DEVELIFIED, out, "--parts", "paddles", ok=False)
    # v1 (b61): read, upgraded by `patch`, restored by `--restore`.
    v1 = os.path.join(t, "v1.so")
    run_tool("patch", DEVELIFIED, v1, "--version", "1")
    b1 = open(v1, "rb").read()
    assert changed(dev, b1) <= set(range(0x1151D34, T.CAVE_END)) | {
        a + i for ss in T.VERSIONS[1][2].values() for a, _, _ in ss for i in range(4)}
    assert dev[0xC29378:0xC2937C] == b1[0xC29378:0xC2937C]          # v1 has no 0xc29378 site
    assert T.contents(b1) == "gearbox=switch+zones+mode" and T.cave_version(b1) == 1
    assert any("v1 never sets manual" in x for x in T.problems(b1))
    r = run_tool("check", v1).stdout
    assert "patched v1" in r, r
    run_tool("patch", v1, out)
    assert open(out, "rb").read() == open(full, "rb").read(), "v1 -> v2 differs from a fresh v2"
    run_tool("patch", v1, back, "--restore")
    assert open(back, "rb").read() == dev
    run_tool("patch", v1, back, "--restore", "--parts", "switch")
    assert T.contents(open(back, "rb").read()) == "gearbox@v3=zones+mode"
    # v2 (b62): read, upgraded, restored.
    v2 = os.path.join(t, "v2.so")
    run_tool("patch", DEVELIFIED, v2, "--version", "2")
    b2 = open(v2, "rb").read()
    assert T.contents(b2) == "gearbox@v2=switch+zones+mode" and T.cave_version(b2) == 2
    assert any("AI cars" in x for x in T.problems(b2))
    assert "patched v2" in run_tool("check", v2).stdout
    run_tool("patch", v2, out)
    assert open(out, "rb").read() == open(full, "rb").read(), "v2 -> v3 differs from a fresh v3"
    run_tool("patch", v2, back, "--restore")
    assert open(back, "rb").read() == dev
    return open(full, "rb").read(), b1, b2


def check_asm():
    tools = ("llvm-mc", "ld.lld", "llvm-objcopy")
    if not all(shutil.which(x) for x in tools):
        print("llvm-mc / ld.lld / llvm-objcopy not found: asm rebuild skipped")
        return
    syms = {"GOT_PAGE": 0x1F6D000, "GOT2_PAGE": 0x1F71000, "SET_SWITCH": T.SET_SWITCH,
            "DYNCAST": T.DYNCAST, "GET_METHOD": T.GET_METHOD, "IS_TILT": T.IS_TILT,
            "CHANGE_GEAR": T.CHANGE_GEAR, "RPM_A": T.RPM_A, "RPM_B": T.RPM_B, "RPM_C": T.RPM_C,
            "DOC_DIR": T.DOC_DIR, "SNPRINTF": T.SNPRINTF, "FOPEN": T.FOPEN, "FWRITE": T.FWRITE,
            "FREAD": T.FREAD, "FCLOSE": T.FCLOSE, "MODE_W": T.MODE_W, "MODE_R": T.MODE_R,
            "HANDLER_DONE": T.HANDLER_DONE, "HANDLER_BACK": T.HANDLER_BACK}
    with tempfile.TemporaryDirectory() as t:
        o, e, b = (os.path.join(t, n) for n in ("g.o", "g.elf", "g.bin"))
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
        subprocess.run(["ld.lld", f"-Ttext={T.CAVE:#x}", *[f"--defsym={k}={v:#x}" for k, v in syms.items()],
                        "-e", "gb_setup", "-o", e, o], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, b], check=True)
        nm = subprocess.run(["llvm-nm", e], capture_output=True, text=True).stdout if shutil.which("llvm-nm") else ""
        data = open(b, "rb").read()
    assert data == struct.pack(f"<{len(T.CAVE_WORDS)}I", *T.CAVE_WORDS), "cave words differ from rr3_gearbox.s"
    for name, at in (("gb_setup", T.GB_SETUP), ("gb_handler", T.GB_HANDLER), ("gb_mode", T.GB_MODE),
                     ("gb_mode_pre", T.GB_MODE_PRE),
                     ("gb_zones", T.GB_ZONES)):
        assert not nm or f"{at:016x}" in [ln.split()[0] for ln in nm.splitlines() if ln.endswith(" " + name)], name


# `diff ea.xml philoufox.xml` of the decrypted files (2026-11-19, #955):
# EA's line N -> PhilouFox's lines (his 68 is followed by 6 new lines).
PHILOU_DIFF = {
    17: ('\t\t\t\t\t<GuiTransform x="0.3663" xRel="true" xAspect="false" y="-0.22" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="0.3663" xRel="true" xAspect="false" y="-0.27" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    20: ('\t\t\t\t\t<GuiTransform x="-0.294871" xRel="true" xAspect="false" y="0.135" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="-0.294871" xRel="true" xAspect="false" y="-0.03" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    23: ('\t\t\t\t\t<GuiTransform x="0.0351288" xRel="true" xAspect="false" y="0.135" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="0.0351288" xRel="true" xAspect="false" y="-0.03" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    26: ('\t\t\t\t\t<GuiTransform x="0.367471" xRel="true" xAspect="false" y="0.135" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="0.367471" xRel="true" xAspect="false" y="-0.03" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    29: ('\t\t\t\t\t<GuiTransform x="0.0339578" xRel="true" xAspect="false" y="-0.22" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="0.0339578" xRel="true" xAspect="false" y="-0.27" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    32: ('\t\t\t\t\t<GuiTransform x="-0.294871" xRel="true" xAspect="false" y="-0.22" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="-0.294871" xRel="true" xAspect="false" y="-0.27" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    35: ('\t\t\t\t\t<GuiTransform x="0.33" xRel="true" xAspect="false" y="0.25" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="0.33" xRel="true" xAspect="false" y="0.09" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    38: ('\t\t\t\t\t<GuiTransform x="0" xRel="true" xAspect="false" y="0.25" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="0" xRel="true" xAspect="false" y="0.09" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    41: ('\t\t\t\t\t<GuiTransform x="0.33" xRel="true" xAspect="false" y="-0.1" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="0.33" xRel="true" xAspect="false" y="-0.155" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    44: ('\t\t\t\t\t<GuiTransform x="0" xRel="true" xAspect="false" y="-0.1" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="0" xRel="true" xAspect="false" y="-0.155" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    47: ('\t\t\t\t\t<GuiTransform x="-0.33" xRel="true" xAspect="false" y="-0.1" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="-0.33" xRel="true" xAspect="false" y="-0.155" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
    68: ('\t\t\t\t\t<GuiTransform x="-0.33" xRel="true" xAspect="false" y="0.25" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         [
          '\t\t\t\t\t<GuiTransform x="-0.33" xRel="true" xAspect="false" y="0.09" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
          '\t\t\t\t</GuiSwitch>',
          '\t\t\t\t<GuiLabel type="11" id="1376446991" text="Transmission" font="Conduit_Medium" r="255" g="255" b="255" editor_only_text="false" anchor="8" wrapped="false" forceUppercase="false" wrapMode="WordWrap" leading="1" scrolling="false" anchorInBox="true" bestFit="true" bestFitLineCount="0" bestFitResizeRect="false" measureWithLineHeight="false" strike_through="false" rotation="0" style="">',
          '\t\t\t\t\t<GuiTransform x="0.0351288" xRel="true" xAspect="false" y="0.24" yRel="true" yAspect="false" width="0.25" widthRel="true" widthAspect="false" height="0.07" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
          '\t\t\t\t</GuiLabel>',
          '\t\t\t\t<GuiSwitch type="127" id="1376446990" id_string="SWITCH_MANUAL_GEARBOX" OnLabel="Auto" OffLabel="Manual" sound="menu_click_toggle">',
          '\t\t\t\t\t<GuiTransform x="0" xRel="true" xAspect="false" y="0.36" yRel="true" yAspect="false" width="0.180556" widthRel="true" widthAspect="false" height="0.120643" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />',
         ]),
}


def check_gui(t):
    # A file shaped like EA's: PhilouFox's diff lines at their line numbers.
    ea = ['<?xml version="1.0" encoding="utf-8"?>'] + [f"\t\t<Filler n=\"{i}\" />" for i in range(2, 90)]
    for n, (old, _) in PHILOU_DIFF.items():
        ea[n - 1] = old
    ea[66] = '\t\t\t\t<GuiSwitch type="127" id="1376446280" id_string="SWITCH_AUTO_CONTRAST" OnLabel="GAMETEXT_OFF" ' \
             'OffLabel="GAMETEXT_ON" sound="menu_click_toggle">'
    ea[68] = "\t\t\t\t</GuiSwitch>"
    want = []
    for i, line in enumerate(ea, 1):
        want += PHILOU_DIFF[i][1] if i in PHILOU_DIFF else [line]
    ea_xml, want_xml = "\n".join(ea) + "\n", "\n".join(want) + "\n"
    got = T.make_gui(ea_xml)
    assert got == want_xml, "make_gui differs from PhilouFox's diff"
    assert len(got) - len(ea_xml) == 42041 - 40984
    for bad in (ea_xml.replace('y="-0.22"', 'y="-0.2"', 1), ea_xml.replace("\t\t\t\t</GuiSwitch>", "", 1), got):
        try:
            T.make_gui(bad)
        except ValueError:
            continue
        raise AssertionError("make_gui took a file that isn't EA's")
    if os.path.exists(EA_GUI):
        r = subprocess.run([sys.executable, TOOL, "gui", t], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        dst = os.path.join(t, "gui", "processed", "DisplayMenu.gui")
        assert T.OURS_GUI_MD5["v1"] in r.stdout and "ours" in run_tool("gui-check", dst).stdout
        assert "EA's" in run_tool("gui-check", EA_GUI).stdout
        print("gui: EA's DisplayMenu.gui -> PhilouFox's file, byte for byte")
    else:
        print("game/gui/DisplayMenu.gui not found: real-file gui test skipped")
    r = subprocess.run([sys.executable, TOOL, "gui", t, "--gui", TOOL], capture_output=True, text=True)
    assert r.returncode and "not EA's" in r.stderr


def main():
    dev = bytes(T.load(DEVELIFIED))
    with tempfile.TemporaryDirectory() as t:
        new, v1, v2 = check_tool(dev, t)
        check_asm()
        check_gui(t)
    emu1 = Emu(v1)
    check_mode(emu1, 1)
    check_mode(Emu(v2), 2)                  # b62: AI cars in manual too
    # v1's zones read the screen size one pointer short: never a zone (b61).
    race(emu1, 0)
    assert touch(emu1, *zone_points(0)[0]) == (BRAKE, [])
    for lib, patched in ((dev, False), (new, True)):
        emu = Emu(lib)
        n = check_zones(emu, patched)
        check_mode(emu, 3 if patched else 0)
        check_setup(emu, patched)
        check_handler(emu, patched)
        if patched:
            check_shifts(emu)
            check_file(emu)
        print(f"{'patched' if patched else 'develified'}: {n} touches, mode, switch setup and handler ok")
    print("rr3_gearbox_test: all checks passed")


if __name__ == "__main__":
    main()
