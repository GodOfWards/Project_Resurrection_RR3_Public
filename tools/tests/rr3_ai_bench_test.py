#!/usr/bin/env python3
"""Checks tools/rr3_ai_bench.py on the develified library (#1435):
- develified reads as develified, `contents()` gives '';
- the v1..v6 cave words match tools/asm/rr3_ai_bench.s assembled
  with V=1, 2, 3, 4, 5, 6 and linked at 0xfee444, when llvm-mc and ld.lld are
  installed (skipped otherwise);
- `patch --version 1` changes only v1's ten sites and the cave
  0xfee444..0xfee514; `contents()` gives ai-bench@v1, `check` reads it;
- `patch` (v2) changes only v1's sites, the two new sites 0xfec160,
  0xfec164 and the cave 0xfee444..0xfee550, and is v1 everywhere else;
  `contents()` gives ai-bench@v2 (`--version 2`);
- `patch --version 3` changes only 0xb0896c, 0xb08970, 0x14c10c8, 0xb157e0, the
  two new sites 0xb09b14, 0x1016d50 and the cave 0xfee444..0xfee638; every
  other v1/v2 site is develified; `contents()` gives ai-bench@v3;
- `patch --version 4` = v3 plus the four sites 0xbcdb24, 0x155c46c,
  0x102c820, 0xf1c450 and the cave 0xfee638..0xfee694, nothing else;
  `contents()` gives ai-bench@v4;
- `patch --version 5` = v4 plus the site 0xb0aed0, bench_lap's car id chain
  0xfee574..0xfee5a0 and the cave 0xfee694..0xfee81c, nothing else;
  `contents()` gives ai-bench@v5;
- `patch` (v6) = v5 plus the site 0xc2816c and the cave 0xfee81c..0xfeea40,
  nothing else; `contents()` gives ai-bench@v6;
- emulator (unicorn), from the real call sites:
  - game_DoSetupGameMode 0xb0896c..0xb08974: develified answers the
    static's flag (0 here); v1 answers 1 and stores it only for event
    18130 in a race that is not OMP (mode 0x18); 0 for another event, an
    OMP race or no current event; v3 stores the same flag but always
    answers 0 (the race's own mode is built);
  - the mode's fopen at 0xfec214 ("laptimes.csv", "a"): develified opens
    the relative name; v1 opens "<doc dir>ai_bench_laptimes.csv", and
    "/dev/null" when that fails (v1 and v2); v3 is develified there;
  - the pair loop start 0xb157e0: develified goes on to 0xb157e4 with
    x23 = 0; v1 does the same with the flag clear and jumps past the loop
    (0xb158b0) with the flag set (v1, v2, v3);
  - the mode's slot 45 at 0xfec160, x19 = a fake mode: develified and v1
    store 1 at mode+0x1b8 and call nothing; v2 also calls 0xf166dc(mode, 4),
    0x12ed244(mode, 1, 0), 0xf1ac0c(mode) in that order; all reach 0xfec168
    with x19 and x23 kept; v3 is develified there;
  - race set-up stats branch 0xb09b0c..: develified and v3 with the flag
    clear go to 0xb09bb8 (upgrades) when [game+0x113b0] == -1, else to
    0xb09b18 (base stats); v3 with the flag set always goes to 0xb09b18;
  - the lap-crossing hook 0x1016d50, x19 = fake timing, x8 = fake timer:
    develified and v3 with the flag clear only load x0 = [x19], write
    nothing; v3 with the flag set appends "car id, car index, lap, lap ms"
    to "<doc dir>ai_bench_laptimes.csv" (lap ms from timer vfunc +0x20,
    car id from the garage list, -1 with no current car), closes the file,
    and reaches 0x1016d54 with x0 = [x19] and x19, x20, x22 kept;
    v4 the same as v3 at every v3 site; v5 writes each car's own id
    ([[[[car+0x278]]+0x4938]], car = [game+0x5508] + 0xaa0 * index) and
    -1 when the car array, [car+0x278], the CarAppearance or the desc is
    null;
  - (v4) 0xbcdb24 (CarAi1pt5): develified, v3 and v4 with the flag clear
    call 0xbcecd0 with x30 = 0xbcdb28; v4 with the flag set reaches
    0xbcdb34 without calling it;
  - (v4) 0x155c46c (CarAiClassic): the same with 0x155c5a0, 0x155c470 and
    0x155c540;
  - (v4) 0x102c820 (slipstream suggestion): w0 bit 0 clear -> 0x102cde8 in
    every case; w0 bit 0 set -> 0x102c824 (develified, v4 flag clear) or
    0x102cde8 (v4 flag set);
  - (v4) 0xf1c450 ("is slipstream on?"): develified and v4 with the flag
    clear run the function (sp - 0x40, on at 0xf1c454); v4 with the flag
    set returns 0 to x30 with sp unchanged;
  - (v5) the OPPONENTS hook 0xb0aed0..0xb0aed4, x22 = the player's desc:
    develified, v4 and v5 with the flag clear or car index 0 give x1 =
    x22 and open nothing; v5 with the flag set reads
    "<doc dir>ai_bench_pool.txt" (fread in parts, a number across two
    parts too): digits make ids, any other byte separates them, `#` to
    the end of the line is a comment, the first 64 ids count; ids
    0xc5c558 doesn't know are dropped; AI car i gets valid desc
    (i - 1) % n with s8 = 0, s12 = -1; no file (/dev/null), an empty
    file or no valid id leave x22, s8, s12 as they were; the file is
    closed; x0, x8, x9, x19..x28 and sp are kept;
  - (v6) Car::setPerformance's entry 0xc2816c..0xc28170, x1 = a holder of
    a fake stats object (vtable slot +0x70 hooked, desc with a car id at
    +0x4a8): develified, v5 and v6 with the flag clear run the stp only
    and open nothing; v6 with the flag set reads
    "<doc dir>ai_bench_bop.txt" and, when the car's id is on a line, calls
    slot +0x70 once with (stats, {4, top speed, 0-60, braking, grip});
    numbers like -2, +1.5, .5, -0.25; separators ',', spaces, tabs, ';',
    '%', CR/LF; `#` comments; a number across two fread parts; missing
    values 0, values after the fifth ignored; clamped to -50..+50; the last
    line for an id counts; a lone '-' is no number; a car not listed, an
    empty file, no file (/dev/null), a null stats object or desc: no call;
    the AI kind's real slot (0x12f5928, `ret`) runs too; the file is
    closed; x0, x1, x19..x29 kept, sp - 0x20 with x29, x30 stored as the
    replaced stp does;
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte, from
  v1..v6; v6 patched from v1..v5 gives v6; `--version 5` from v6 gives
  v5, `--version 4` from v5 gives v4, `--version 3` from v4 gives v3.
It does not run a race; only a test in game does (#1435).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_ai_bench_test.py (needs unicorn)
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

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn import arm64_const as A

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_ai_bench as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_ai_bench.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_ai_bench.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

FLAG, GUARD = 0x1FA0530, 0x1FA0528
DOC_DIR, SNPRINTF, FOPEN = 0x12A57F0, 0x1E19830, 0x1E17CE0
FWRITE, FCLOSE, GAME_GOT = 0x1E17D80, 0x1E17CF0, 0x1F6D5D8
TIMING, TIMER, GARAGE, VFUNC = 0x30600000, 0x30700000, 0x30800000, 0x30900000
CARS, DESCS = 0x30A00000, 0x30B00000                 # v5: car array, car descs (+ manager)
FREAD, FIND_CAR, CARS_GOT = 0x1E17EA0, 0xC5C558, 0x1F6D678
MGR, PLAYER_DESC = DESCS + 0xF0000, DESCS + 0xF8000
STATS, ADD_MOD, AI_KIND_ADD = 0x30C00000, 0x30C80000, 0x12F5928   # v6: stats object, its slot +0x70
RACE_PHASE, NOTIFY, RACE_START = 0xF166DC, 0x12ED244, 0xF1AC0C
MODE = 0x30500000
BACK = 0x30200800                    # a mapped return address (strings page) for x30
GAME, EVENT, STR, STACK = 0x30000000, 0x30100000, 0x30200000, 0x30400000
DOC = "/storage/emulated/0/Android/data/com.ea.games.r3_row/files/doc/"


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def machine(lib):
    """The lib's image mapped at its addresses, plus game, event, strings and stack pages."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    size = (len(lib) + 0xFFF) & ~0xFFF
    mu.mem_map(0, size)
    mu.mem_write(0, bytes(lib))
    if FLAG >= size:
        mu.mem_map(FLAG & ~0xFFF, 0x1000)
    mu.mem_write(GUARD, b"\x01")                       # the static is already set up
    mu.mem_write(FLAG, b"\x00")
    for base in (GAME, EVENT, STR, MODE, TIMING, TIMER, GARAGE, VFUNC, CARS, DESCS, STATS):
        mu.mem_map(base, 0x100000)
    mu.mem_map(STACK - 0x10000, 0x20000)
    mu.reg_write(A.UC_ARM64_REG_SP, STACK)
    return mu


def cstr(mu, a):
    out = b""
    while True:
        c = bytes(mu.mem_read(a, 1))
        if c == b"\0":
            return out.decode()
        out += c
        a += 1


def ret(mu, x0):
    mu.reg_write(A.UC_ARM64_REG_X0, x0)
    mu.reg_write(A.UC_ARM64_REG_PC, mu.reg_read(A.UC_ARM64_REG_X30))


def setup_answer(lib, mode, event_id):
    mu = machine(lib)
    mu.mem_write(GAME + 0x10C78, struct.pack("<I", mode))
    mu.mem_write(GAME + 0x113A0, struct.pack("<Q", EVENT if event_id is not None else 0))
    if event_id is not None:
        mu.mem_write(EVENT, struct.pack("<I", event_id))
    mu.reg_write(A.UC_ARM64_REG_X19, GAME)
    mu.emu_start(0xB0896C, 0xB08974, count=60)
    return mu.reg_read(A.UC_ARM64_REG_W0), bytes(mu.mem_read(FLAG, 1))[0]


def fopen_calls(lib, results):
    """Run the fopen call at 0xfec214 with "laptimes.csv", "a"; fopen answers results in turn."""
    mu = machine(lib)
    mu.mem_write(STR, b"laptimes.csv\0")
    mu.mem_write(STR + 0x40, b"a\0")
    mu.mem_write(STR + 0x80, DOC.encode() + b"\0")
    calls, answers = [], list(results)

    def hook(mu, addr, size, _):
        if addr == DOC_DIR:
            ret(mu, STR + 0x80)
        elif addr == SNPRINTF:
            buf, n, fmt = (mu.reg_read(r) for r in (A.UC_ARM64_REG_X0, A.UC_ARM64_REG_X1, A.UC_ARM64_REG_X2))
            text = cstr(mu, fmt) % (cstr(mu, mu.reg_read(A.UC_ARM64_REG_X3)), cstr(mu, mu.reg_read(A.UC_ARM64_REG_X4)))
            mu.mem_write(buf, text.encode()[:n - 1] + b"\0")
            ret(mu, len(text))
        elif addr == FOPEN:
            calls.append((cstr(mu, mu.reg_read(A.UC_ARM64_REG_X0)), cstr(mu, mu.reg_read(A.UC_ARM64_REG_X1))))
            ret(mu, answers.pop(0))
    mu.hook_add(UC_HOOK_CODE, hook, begin=DOC_DIR, end=DOC_DIR)
    mu.hook_add(UC_HOOK_CODE, hook, begin=SNPRINTF, end=SNPRINTF)
    mu.hook_add(UC_HOOK_CODE, hook, begin=FOPEN, end=FOPEN)
    mu.reg_write(A.UC_ARM64_REG_X0, STR)
    mu.reg_write(A.UC_ARM64_REG_X1, STR + 0x40)
    mu.emu_start(0xFEC214, 0xFEC218, count=200)
    return calls, mu.reg_read(A.UC_ARM64_REG_X0)


def pairs_exit(lib, flag):
    mu = machine(lib)
    mu.mem_write(FLAG, bytes([flag]))
    mu.reg_write(A.UC_ARM64_REG_X23, 0x1234)
    stops = {}

    def hook(mu, addr, size, _):
        stops["at"] = addr
        mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook, begin=0xB157E4, end=0xB157E4)
    mu.hook_add(UC_HOOK_CODE, hook, begin=0xB158B0, end=0xB158B0)
    mu.emu_start(0xB157E0, 0xFFFFFFFF, count=20)
    return stops.get("at"), mu.reg_read(A.UC_ARM64_REG_X23)


def race_start(lib):
    """Run 0xfec160..0xfec168 with x19 = a fake mode; the three start calls
    return at once. Answer (calls, mode+0x1b8, x19 and x23 at 0xfec168)."""
    mu = machine(lib)
    mu.mem_write(MODE + 0x1B8, struct.pack("<I", 0))
    mu.reg_write(A.UC_ARM64_REG_X19, MODE)
    mu.reg_write(A.UC_ARM64_REG_X23, 0x5A5A)
    calls = []
    regs = (A.UC_ARM64_REG_X0, A.UC_ARM64_REG_X1, A.UC_ARM64_REG_X2)

    def hook(mu, addr, size, _):
        x0, x1, x2 = (mu.reg_read(r) for r in regs)
        if addr == RACE_PHASE:
            calls.append((addr, x0, x1 & 0xFFFFFFFF))
        elif addr == NOTIFY:
            calls.append((addr, x0, x1 & 0xFFFFFFFF, x2))
        else:
            calls.append((addr, x0))
        for r in (A.UC_ARM64_REG_X0, A.UC_ARM64_REG_X1, A.UC_ARM64_REG_X2, A.UC_ARM64_REG_X8):
            mu.reg_write(r, 0xDEAD)                  # a callee may clobber the scratch registers
        ret(mu, 0)
    for f in (RACE_PHASE, NOTIFY, RACE_START):
        mu.hook_add(UC_HOOK_CODE, hook, begin=f, end=f)
    mu.emu_start(0xFEC160, 0xFEC168, count=60)
    assert mu.reg_read(A.UC_ARM64_REG_PC) == 0xFEC168
    state = struct.unpack("<I", bytes(mu.mem_read(MODE + 0x1B8, 4)))[0]
    return calls, state, mu.reg_read(A.UC_ARM64_REG_X19), mu.reg_read(A.UC_ARM64_REG_X23)


def stats_path(lib, flag, slot):
    """Run 0xb09b0c.. with [game+0x113b0] = slot; answer where it goes:
    0xb09b18 (base stats) or 0xb09bb8 (the garage car's upgrades)."""
    mu = machine(lib)
    mu.mem_write(FLAG, bytes([flag]))
    mu.mem_write(GAME + 0x113B0, struct.pack("<i", slot))
    mu.reg_write(A.UC_ARM64_REG_X20, GAME + 0x10BB8)
    stops = {}

    def hook(mu, addr, size, _):
        stops["at"] = addr
        mu.emu_stop()
    for a in (0xB09B18, 0xB09BB8):
        mu.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)
    mu.emu_start(0xB09B0C, 0xFFFFFFFF, count=20)
    return stops.get("at")


def lap_hook(lib, flag, car_index=3, lap_index=1, lap_ms=61234, car_id=1147, no_car=False,
             own_id=336, null=None):
    """Run 0x1016d50..0x1016d54 as the lap-crossing code would. The garage
    car (v3, v4) has car_id; the car at car_index has its own desc with
    own_id (v5), unless null names a link set to 0: "array", "app_ptr",
    "app" or "desc".
    Answer (x0 at 0x1016d54, kept x19/x20/x22, files opened, bytes written, closes)."""
    mu = machine(lib)
    mu.mem_write(FLAG, bytes([flag]))
    mu.mem_write(TIMING, struct.pack("<Q", 0xC0FFEE))           # [x19]: the observer
    mu.mem_write(TIMER, struct.pack("<Q", VFUNC))               # timer vtable
    mu.mem_write(VFUNC + 0x20, struct.pack("<Q", VFUNC + 0x100))  # +0x20: last lap ms
    mu.mem_write(GAME_GOT, struct.pack("<Q", GAME + 0x80000))   # GOT -> &game pointer
    mu.mem_write(GAME + 0x80000, struct.pack("<Q", GAME))
    mu.mem_write(GAME + 0xCD8, struct.pack("<i", -1 if no_car else 2))
    mu.mem_write(GAME + 0xAE8, struct.pack("<QQ", GARAGE, GARAGE + 24 * 5))
    mu.mem_write(GARAGE + 24 * 2, struct.pack("<Q", GARAGE + 0x1000))
    mu.mem_write(GARAGE + 0x1000 + 0x40, struct.pack("<I", car_id))
    car = CARS + 0xAA0 * car_index
    links = {"array": (GAME + 0x5508, CARS), "app_ptr": (car + 0x278, DESCS + 0x100),
             "app": (DESCS + 0x100, DESCS + 0x10000), "desc": (DESCS + 0x10000 + 0x4938, DESCS + 0x200)}
    for name, (at, to) in links.items():
        mu.mem_write(at, struct.pack("<Q", 0 if name == null else to))
    mu.mem_write(DESCS + 0x200, struct.pack("<I", own_id))
    mu.mem_write(STR + 0x80, DOC.encode() + b"\0")
    mu.reg_write(A.UC_ARM64_REG_X19, TIMING)
    mu.reg_write(A.UC_ARM64_REG_X20, car_index)
    mu.reg_write(A.UC_ARM64_REG_X22, lap_index)
    mu.reg_write(A.UC_ARM64_REG_X8, TIMER)
    opened, written, closed = [], [], []
    R = lambda r: mu.reg_read(r)  # noqa: E731

    def hook(mu, addr, size, _):
        if addr == VFUNC + 0x100:
            assert R(A.UC_ARM64_REG_X0) == TIMER
            ret(mu, lap_ms)
        elif addr == DOC_DIR:
            ret(mu, STR + 0x80)
        elif addr == SNPRINTF:
            buf, n, fmt = R(A.UC_ARM64_REG_X0), R(A.UC_ARM64_REG_X1), cstr(mu, R(A.UC_ARM64_REG_X2))
            if fmt.count("%") == 2:
                args = (cstr(mu, R(A.UC_ARM64_REG_X3)), cstr(mu, R(A.UC_ARM64_REG_X4)))
            else:
                args = tuple(struct.unpack("<i", struct.pack("<I", R(r) & 0xFFFFFFFF))[0]
                             for r in (A.UC_ARM64_REG_X3, A.UC_ARM64_REG_X4, A.UC_ARM64_REG_X5, A.UC_ARM64_REG_X6))
            text = fmt % args
            mu.mem_write(buf, text.encode()[:n - 1] + b"\0")
            ret(mu, len(text))
        elif addr == FOPEN:
            opened.append((cstr(mu, R(A.UC_ARM64_REG_X0)), cstr(mu, R(A.UC_ARM64_REG_X1))))
            ret(mu, 0x7000)
        elif addr == FWRITE:
            assert R(A.UC_ARM64_REG_X1) == 1 and R(A.UC_ARM64_REG_X3) == 0x7000
            written.append(bytes(mu.mem_read(R(A.UC_ARM64_REG_X0), R(A.UC_ARM64_REG_X2))).decode())
            ret(mu, R(A.UC_ARM64_REG_X2))
        elif addr == FCLOSE:
            closed.append(R(A.UC_ARM64_REG_X0))
            for r in (A.UC_ARM64_REG_X0, A.UC_ARM64_REG_X1, A.UC_ARM64_REG_X8, A.UC_ARM64_REG_X9):
                mu.reg_write(r, 0xDEAD)              # a callee may clobber the scratch registers
            ret(mu, 0)
    for f in (VFUNC + 0x100, DOC_DIR, SNPRINTF, FOPEN, FWRITE, FCLOSE):
        mu.hook_add(UC_HOOK_CODE, hook, begin=f, end=f)
    mu.emu_start(0x1016D50, 0x1016D54, count=400)
    assert mu.reg_read(A.UC_ARM64_REG_PC) == 0x1016D54
    kept = tuple(mu.reg_read(r) for r in (A.UC_ARM64_REG_X19, A.UC_ARM64_REG_X20, A.UC_ARM64_REG_X22))
    assert kept == (TIMING, car_index, lap_index), kept
    assert mu.reg_read(A.UC_ARM64_REG_SP) == STACK
    return mu.reg_read(A.UC_ARM64_REG_X0), opened, written, closed


def stop_at(lib, flag, start, stops, regs=()):
    """Run from start until one of stops; answer (stop address, x30, sp, w0)."""
    mu = machine(lib)
    mu.mem_write(FLAG, bytes([flag]))
    for r, v in regs:
        mu.reg_write(r, v)
    mu.reg_write(A.UC_ARM64_REG_X30, BACK)
    seen = {}

    def hook(mu, addr, size, _):
        seen["at"] = addr
        mu.emu_stop()
    for a in stops:
        mu.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)
    mu.emu_start(start, 0xFFFFFFFF, count=20)
    return (seen.get("at"), mu.reg_read(A.UC_ARM64_REG_X30), mu.reg_read(A.UC_ARM64_REG_SP),
            mu.reg_read(A.UC_ARM64_REG_X0) & 0xFFFFFFFF)


def scan_call(lib, flag, site, callee, past):
    """v4 stub_a / stub_b: answer (callee, x30) when the follow scan is called,
    (past, None) when both scans are skipped."""
    at, x30, _, _ = stop_at(lib, flag, site, (callee, past, site + 4))
    assert at in (callee, past), hex(at or 0)
    return (at, x30) if at == callee else (at, None)


def slip_branch(lib, flag, w0):
    """v4 stub_c: where 0x102c820 goes for this w0."""
    at, _, _, _ = stop_at(lib, flag, 0x102C820, (0x102C824, 0x102CDE8), ((A.UC_ARM64_REG_X0, w0),))
    return at


def slip_on(lib, flag):
    """v4 stub_d: ("runs", sp at 0xf1c454) or ("returns", w0, sp at the return)."""
    at, _, sp, w0 = stop_at(lib, flag, 0xF1C450, (0xF1C454, BACK), ((A.UC_ARM64_REG_X0, 0x5555),))
    if at == 0xF1C454:
        return "runs", sp
    assert at == BACK, hex(at or 0)
    return "returns", w0, sp


def pool_run(lib, flag, car_index, pool=None, known=(), x22=PLAYER_DESC):
    """Run 0xb0aed0..0xb0aed4 (OPPONENTS) as 0xb0a584 would, x22 = x22.
    pool: the bytes of files/doc/ai_bench_pool.txt, None = no file.
    known: the car ids 0xc5c558 finds (desc = DESCS + 0x10 * id).
    fread hands out at most 100 bytes a call, so ids cross parts.
    Answer (x1, s8, s12 as floats, files opened, ids looked up, closes)."""
    mu = machine(lib)
    mu.mem_write(FLAG, bytes([flag]))
    mu.mem_write(CARS_GOT, struct.pack("<Q", MGR + 0x100))        # GOT -> &manager
    mu.mem_write(MGR + 0x100, struct.pack("<Q", MGR))
    mu.mem_write(STR + 0x80, DOC.encode() + b"\0")
    saved = {r: 0x1000 + r for r in (A.UC_ARM64_REG_X19, A.UC_ARM64_REG_X20, A.UC_ARM64_REG_X21,
                                     A.UC_ARM64_REG_X23, A.UC_ARM64_REG_X24, A.UC_ARM64_REG_X25,
                                     A.UC_ARM64_REG_X26, A.UC_ARM64_REG_X27, A.UC_ARM64_REG_X28)}
    saved[A.UC_ARM64_REG_X19] = car_index
    saved[A.UC_ARM64_REG_X20] = GAME
    live = {A.UC_ARM64_REG_X0: GAME + 0x1F390, A.UC_ARM64_REG_X8: CARS, A.UC_ARM64_REG_X9: 0xAA0}
    for r, v in list(saved.items()) + list(live.items()):
        mu.reg_write(r, v)
    mu.reg_write(A.UC_ARM64_REG_X22, x22)
    mu.reg_write(A.UC_ARM64_REG_S8, struct.unpack("<I", struct.pack("<f", 25.0))[0])
    mu.reg_write(A.UC_ARM64_REG_S12, struct.unpack("<I", struct.pack("<f", 0.5))[0])
    mu.reg_write(A.UC_ARM64_REG_X30, BACK)
    opened, looked, closed = [], [], []
    data = {"left": None}
    R = lambda r: mu.reg_read(r)  # noqa: E731

    def clobber():
        for r in (A.UC_ARM64_REG_X1, A.UC_ARM64_REG_X2, A.UC_ARM64_REG_X3, A.UC_ARM64_REG_X8,
                  A.UC_ARM64_REG_X9, A.UC_ARM64_REG_X10, A.UC_ARM64_REG_X11, A.UC_ARM64_REG_X16):
            mu.reg_write(r, 0xDEAD)                  # a callee may clobber the scratch registers

    def hook(mu, addr, size, _):
        if addr == DOC_DIR:
            clobber()
            ret(mu, STR + 0x80)
        elif addr == SNPRINTF:
            buf, n, fmt = R(A.UC_ARM64_REG_X0), R(A.UC_ARM64_REG_X1), cstr(mu, R(A.UC_ARM64_REG_X2))
            text = fmt % (cstr(mu, R(A.UC_ARM64_REG_X3)), cstr(mu, R(A.UC_ARM64_REG_X4)))
            mu.mem_write(buf, text.encode()[:n - 1] + b"\0")
            clobber()
            ret(mu, len(text))
        elif addr == FOPEN:
            name = cstr(mu, R(A.UC_ARM64_REG_X0))
            opened.append((name, cstr(mu, R(A.UC_ARM64_REG_X1))))
            if name == "/dev/null":
                data["left"] = b""
                h = 0x7100
            elif pool is None:
                h = 0
            else:
                data["left"] = bytes(pool)
                h = 0x7000
            clobber()
            ret(mu, h)
        elif addr == FREAD:
            buf, size, n, h = (R(r) for r in (A.UC_ARM64_REG_X0, A.UC_ARM64_REG_X1,
                                              A.UC_ARM64_REG_X2, A.UC_ARM64_REG_X3))
            assert size == 1 and h in (0x7000, 0x7100), (size, hex(h))
            part, data["left"] = data["left"][:min(n, 100)], data["left"][min(n, 100):]
            mu.mem_write(buf, part)
            clobber()
            ret(mu, len(part))
        elif addr == FCLOSE:
            closed.append(R(A.UC_ARM64_REG_X0))
            clobber()
            ret(mu, 0)
        elif addr == FIND_CAR:
            assert R(A.UC_ARM64_REG_X0) == MGR and R(A.UC_ARM64_REG_X2) & 0xFFFFFFFF == 0
            cid = R(A.UC_ARM64_REG_X1) & 0xFFFFFFFF
            looked.append(cid)
            clobber()
            ret(mu, DESCS + 0x10 * cid if cid in known else 0)
    for f in (DOC_DIR, SNPRINTF, FOPEN, FREAD, FCLOSE, FIND_CAR):
        mu.hook_add(UC_HOOK_CODE, hook, begin=f, end=f)
    mu.emu_start(0xB0AED0, 0xB0AED4, count=100000)
    assert mu.reg_read(A.UC_ARM64_REG_PC) == 0xB0AED4
    assert mu.reg_read(A.UC_ARM64_REG_SP) == STACK
    for r, v in list(saved.items()) + list(live.items()):
        assert mu.reg_read(r) == v, (r, hex(mu.reg_read(r)), hex(v))
    x1 = mu.reg_read(A.UC_ARM64_REG_X1)
    assert mu.reg_read(A.UC_ARM64_REG_X22) == x1
    f = lambda r: struct.unpack("<f", struct.pack("<I", mu.reg_read(r) & 0xFFFFFFFF))[0]  # noqa: E731
    return x1, f(A.UC_ARM64_REG_S8), f(A.UC_ARM64_REG_S12), opened, looked, closed


def bop_run(lib, flag, car_id, bop=None, null=None, add=ADD_MOD):
    """Run 0xc2816c..0xc28170 (Car::setPerformance's entry) as a caller would:
    x0 = a car, x1 = a holder of a stats object whose slot +0x70 is add and
    whose desc ([stats+0x4a8]) has car_id. bop: the bytes of
    files/doc/ai_bench_bop.txt, None = no file. null: "stats" or "desc" set
    to 0. fread hands out at most 100 bytes a call.
    Answer (modifiers added as (type, 4 floats), files opened, closes)."""
    mu = machine(lib)
    mu.mem_write(FLAG, bytes([flag]))
    mu.mem_write(STR + 0x80, DOC.encode() + b"\0")
    holder, obj, vt, desc = STATS + 0x10000, STATS + 0x20000, STATS + 0x30000, STATS + 0x40000
    mu.mem_write(holder, struct.pack("<Q", 0 if null == "stats" else obj))
    mu.mem_write(obj, struct.pack("<Q", vt))
    mu.mem_write(vt + 0x70, struct.pack("<Q", add))
    mu.mem_write(obj + 0x4A8, struct.pack("<Q", 0 if null == "desc" else desc))
    mu.mem_write(desc, struct.pack("<I", car_id))
    saved = {r: 0x2000 + r for r in (A.UC_ARM64_REG_X19, A.UC_ARM64_REG_X20, A.UC_ARM64_REG_X21,
                                     A.UC_ARM64_REG_X22, A.UC_ARM64_REG_X23, A.UC_ARM64_REG_X24,
                                     A.UC_ARM64_REG_X25, A.UC_ARM64_REG_X26, A.UC_ARM64_REG_X27,
                                     A.UC_ARM64_REG_X28)}
    saved[A.UC_ARM64_REG_X0] = CARS + 0xAA0
    saved[A.UC_ARM64_REG_X1] = holder
    for r, v in saved.items():
        mu.reg_write(r, v)
    mu.reg_write(A.UC_ARM64_REG_X29, 0x2929)
    mu.reg_write(A.UC_ARM64_REG_X30, BACK)
    added, opened, closed = [], [], []
    data = {"left": None}
    R = lambda r: mu.reg_read(r)  # noqa: E731

    def clobber():
        for r in (A.UC_ARM64_REG_X1, A.UC_ARM64_REG_X2, A.UC_ARM64_REG_X3, A.UC_ARM64_REG_X8,
                  A.UC_ARM64_REG_X9, A.UC_ARM64_REG_X10, A.UC_ARM64_REG_X11, A.UC_ARM64_REG_X16):
            mu.reg_write(r, 0xDEAD)                  # a callee may clobber the scratch registers

    def hook(mu, addr, size, _):
        if addr == DOC_DIR:
            clobber()
            ret(mu, STR + 0x80)
        elif addr == SNPRINTF:
            buf, n, fmt = R(A.UC_ARM64_REG_X0), R(A.UC_ARM64_REG_X1), cstr(mu, R(A.UC_ARM64_REG_X2))
            text = fmt % (cstr(mu, R(A.UC_ARM64_REG_X3)), cstr(mu, R(A.UC_ARM64_REG_X4)))
            mu.mem_write(buf, text.encode()[:n - 1] + b"\0")
            clobber()
            ret(mu, len(text))
        elif addr == FOPEN:
            name = cstr(mu, R(A.UC_ARM64_REG_X0))
            opened.append((name, cstr(mu, R(A.UC_ARM64_REG_X1))))
            if name == "/dev/null":
                data["left"], h = b"", 0x7100
            elif bop is None:
                h = 0
            else:
                data["left"], h = bytes(bop), 0x7000
            clobber()
            ret(mu, h)
        elif addr == FREAD:
            buf, size, n, h = (R(r) for r in (A.UC_ARM64_REG_X0, A.UC_ARM64_REG_X1,
                                              A.UC_ARM64_REG_X2, A.UC_ARM64_REG_X3))
            assert size == 1 and h in (0x7000, 0x7100), (size, hex(h))
            part, data["left"] = data["left"][:min(n, 100)], data["left"][min(n, 100):]
            mu.mem_write(buf, part)
            clobber()
            ret(mu, len(part))
        elif addr == FCLOSE:
            closed.append(R(A.UC_ARM64_REG_X0))
            clobber()
            ret(mu, 0)
        elif addr == ADD_MOD:
            assert R(A.UC_ARM64_REG_X0) == obj, hex(R(A.UC_ARM64_REG_X0))
            added.append(struct.unpack("<I4f", bytes(mu.mem_read(R(A.UC_ARM64_REG_X1), 20))))
            clobber()
            ret(mu, 0)
    for f in (DOC_DIR, SNPRINTF, FOPEN, FREAD, FCLOSE, ADD_MOD):
        mu.hook_add(UC_HOOK_CODE, hook, begin=f, end=f)
    mu.emu_start(0xC2816C, 0xC28170, count=200000)
    assert mu.reg_read(A.UC_ARM64_REG_PC) == 0xC28170
    assert mu.reg_read(A.UC_ARM64_REG_SP) == STACK - 0x20
    assert struct.unpack("<QQ", bytes(mu.mem_read(STACK - 0x20, 16))) == (0x2929, BACK)
    for r, v in saved.items():
        assert mu.reg_read(r) == v, (r, hex(mu.reg_read(r)), hex(v))
    assert mu.reg_read(A.UC_ARM64_REG_X30) == BACK
    return added, opened, closed


def main():
    dev = T.load(DEVELIFIED)
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    if shutil.which("llvm-mc") and shutil.which("ld.lld"):
        with tempfile.TemporaryDirectory() as d:
            for v, want in ((1, T.CAVE_V1), (2, T.CAVE_V2), (3, T.CAVE_V3), (4, T.CAVE_V4),
                            (5, T.CAVE_V5), (6, T.CAVE_V6)):
                o, e = os.path.join(d, "b.o"), os.path.join(d, "b.elf")
                subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", f"--defsym=V={v}",
                                ASM, "-o", o], check=True)
                subprocess.run(["ld.lld", "-Ttext=0xfee444", "--defsym=GETTER=0xfeb2b8",
                                "--defsym=DOC_DIR=0x12a57f0", "--defsym=SNPRINTF=0x1e19830",
                                "--defsym=FOPEN=0x1e17ce0", "--defsym=FLAG=0x1fa0530",
                                "--defsym=PAIRS_GO=0xb157e4", "--defsym=PAIRS_SKIP=0xb158b0",
                                "--defsym=RACE_PHASE=0xf166dc", "--defsym=NOTIFY=0x12ed244",
                                "--defsym=RACE_START=0xf1ac0c",
                                "--defsym=STOCK_GO=0xb09b18", "--defsym=STOCK_UPG=0xb09bb8",
                                "--defsym=GAME_GOT=0x1f6d5d8", "--defsym=FWRITE=0x1e17d80",
                                "--defsym=FCLOSE=0x1e17cf0",
                                "--defsym=FOLLOW_1PT5=0xbcecd0", "--defsym=AFTER_SCANS_1PT5=0xbcdb34",
                                "--defsym=FOLLOW_CLASSIC=0x155c5a0", "--defsym=AFTER_SCANS_CLASSIC=0x155c540",
                                "--defsym=SLIP_GO=0x102c824", "--defsym=SLIP_LINE=0x102cde8",
                                "--defsym=SLIP_ON_GO=0xf1c454",
                                "--defsym=FREAD=0x1e17ea0", "--defsym=FIND_CAR=0xc5c558",
                                "--defsym=CARS_GOT=0x1f6d678", "--defsym=SETPERF_GO=0xc28170",
                                "-e", "bench_setup", "-o", e, o], check=True)
                out = os.path.join(d, "t.bin")
                subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, out], check=True)
                raw = open(out, "rb").read()
                raw += b"\0" * (-len(raw) % 4)
                words = struct.unpack(f"<{len(raw) // 4}I", raw)
                assert tuple(words) == want, (v, [hex(w) for w in words])
        print("ok: v1..v6 cave words match tools/asm/rr3_ai_bench.s (V=1..6) linked at 0xfee444")
    else:
        print("skipped: llvm-mc / ld.lld not installed")

    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "v1.so")
        run("patch", DEVELIFIED, out, "--version", "1")
        v1 = T.load(out)
        assert len(dev) == len(v1), "length changed"
        v1_sites = {s[0] for s in T.SITES[:10]}
        changed = {i & ~3 for i in range(len(dev)) if dev[i] != v1[i]}
        allowed = v1_sites | {T.CAVE + 4 * k for k in range(len(T.CAVE_V1))}
        assert changed <= allowed and v1_sites <= changed, sorted(map(hex, changed - allowed))
        assert T.contents(v1) == "ai-bench@v1" and "patched v1" in run("check", out).stdout
        print("ok: --version 1 writes v1: only the ten sites and the cave 0xfee444..0xfee514")

        out2 = os.path.join(d, "v2.so")
        assert "patched v2" in run("patch", DEVELIFIED, out2, "--version", "2").stdout
        v2 = T.load(out2)
        assert len(dev) == len(v2), "length changed"
        new_sites = {0xFEC160, 0xFEC164}
        changed = {i & ~3 for i in range(len(dev)) if dev[i] != v2[i]}
        allowed = v1_sites | new_sites | {T.CAVE + 4 * k for k in range(len(T.CAVE_V2))}
        assert changed <= allowed and v1_sites | new_sites <= changed, sorted(map(hex, changed - allowed))
        diff_v1 = {i & ~3 for i in range(len(v1)) if v1[i] != v2[i]}
        assert diff_v1 <= new_sites | {T.START + 4 * k for k in range(len(T.BENCH_START))}, sorted(map(hex, diff_v1))
        assert T.contents(v2) == "ai-bench@v2" and "patched v2" in run("check", out2).stdout
        print("ok: v2 = v1 + the sites 0xfec160, 0xfec164 + bench_start 0xfee514..0xfee550, nothing else")

        out3 = os.path.join(d, "v3.so")
        assert "patched v3" in run("patch", DEVELIFIED, out3, "--version", "3").stdout
        v3 = T.load(out3)
        assert len(dev) == len(v3), "length changed"
        v3_sites = {0xB0896C, 0xB08970, 0x14C10C8, 0xB157E0, 0xB09B14, 0x1016D50}
        changed = {i & ~3 for i in range(len(dev)) if dev[i] != v3[i]}
        allowed = v3_sites | {T.CAVE + 4 * k for k in range(len(T.CAVE_V3))}
        assert changed <= allowed and v3_sites <= changed, sorted(map(hex, changed - allowed))
        for a, *_ in T.SITES:
            if a not in v3_sites:
                assert v3[a:a + 4] == dev[a:a + 4], hex(a)
        assert T.contents(v3) == "ai-bench@v3" and "patched v3" in run("check", out3).stdout
        print("ok: v3 changes only 0xb0896c, 0xb08970, 0x14c10c8, 0xb157e0, 0xb09b14, 0x1016d50 and the cave "
              "0xfee444..0xfee638; EA's mode sites are develified")

        out4 = os.path.join(d, "v4.so")
        assert "patched v4" in run("patch", DEVELIFIED, out4, "--version", "4").stdout
        v4 = T.load(out4)
        assert len(dev) == len(v4), "length changed"
        v4_new = {0xBCDB24, 0x155C46C, 0x102C820, 0xF1C450}
        diff_v3 = {i & ~3 for i in range(len(v3)) if v3[i] != v4[i]}
        assert diff_v3 <= v4_new | {T.STUB_A + 4 * k for k in range(len(T.V4_STUBS))}, sorted(map(hex, diff_v3))
        assert v4_new <= diff_v3
        assert T.contents(v4) == "ai-bench@v4" and "patched v4" in run("check", out4).stdout
        print("ok: v4 = v3 + the sites 0xbcdb24, 0x155c46c, 0x102c820, 0xf1c450 + the cave "
              "0xfee638..0xfee694, nothing else")

        out5 = os.path.join(d, "v5.so")
        assert "patched v5" in run("patch", DEVELIFIED, out5, "--version", "5").stdout
        v5 = T.load(out5)
        assert len(dev) == len(v5), "length changed"
        diff_v4 = {i & ~3 for i in range(len(v4)) if v4[i] != v5[i]}
        allowed = ({0xB0AED0} | {T.V5_LAP_ID + 4 * k for k in range(len(T.V5_LAP))}
                   | {T.POOL + 4 * k for k in range(len(T.V5_POOL))})
        assert diff_v4 <= allowed and 0xB0AED0 in diff_v4, sorted(map(hex, diff_v4 - allowed))
        assert T.contents(v5) == "ai-bench@v5" and "patched v5" in run("check", out5).stdout
        print("ok: v5 = v4 + the site 0xb0aed0 + bench_lap's id chain 0xfee574..0xfee5a0 + the cave "
              "0xfee694..0xfee81c, nothing else")

        out6 = os.path.join(d, "v6.so")
        assert "patched v6" in run("patch", DEVELIFIED, out6).stdout
        v6 = T.load(out6)
        assert len(dev) == len(v6), "length changed"
        diff_v5 = {i & ~3 for i in range(len(v5)) if v5[i] != v6[i]}
        allowed = {0xC2816C} | {T.BOP + 4 * k for k in range(len(T.V6_BOP))}
        assert diff_v5 <= allowed and 0xC2816C in diff_v5, sorted(map(hex, diff_v5 - allowed))
        assert T.contents(v6) == "ai-bench@v6" and "patched v6" in run("check", out6).stdout
        print("ok: v6 = v5 + the site 0xc2816c + the cave 0xfee81c..0xfeea40, nothing else")

        for mode, ev in ((2, 18130), (0x18, 18130), (2, 1145), (2, None), (13, 18130)):
            assert setup_answer(dev, mode, ev) == (0, 0), (mode, ev)
            want = 1 if (ev == 18130 and mode != 0x18) else 0
            for lib in (v1, v2):
                assert setup_answer(lib, mode, ev) == (want, want), (mode, ev, setup_answer(lib, mode, ev))
            for lib in (v3, v4, v5, v6):
                assert setup_answer(lib, mode, ev) == (0, want), (mode, ev, setup_answer(lib, mode, ev))
        print("ok: setup: develified keeps the flag (0); v1, v2 = 1 only for event 18130 outside OMP, stored; "
              "v3 stores the same flag and answers 0")

        for lib in (dev, v3, v4, v5, v6):
            calls, x0 = fopen_calls(lib, [0x5000])
            assert calls == [("laptimes.csv", "a")] and x0 == 0x5000, calls
        for lib in (v1, v2):
            calls, x0 = fopen_calls(lib, [0x5000])
            assert calls == [(DOC + "ai_bench_laptimes.csv", "a")] and x0 == 0x5000, calls
            calls, x0 = fopen_calls(lib, [0, 0x6000])
            assert calls == [(DOC + "ai_bench_laptimes.csv", "a"), ("/dev/null", "a")] and x0 == 0x6000, calls
        print("ok: fopen: develified relative name; v1, v2 files/doc/ai_bench_laptimes.csv, /dev/null if it fails")

        assert pairs_exit(dev, 0) == (0xB157E4, 0) and pairs_exit(dev, 1) == (0xB157E4, 0)
        for lib in (v1, v2, v3, v4, v5, v6):
            assert pairs_exit(lib, 0) == (0xB157E4, 0)
            assert pairs_exit(lib, 1)[0] == 0xB158B0
        print("ok: pair loop: develified always runs; v1, v2, v3 skip it while the flag is set")

        for lib in (dev, v1, v3, v4, v5, v6):
            assert race_start(lib) == ([], 1, MODE, 0x5A5A), race_start(lib)
        calls, state, x19, x23 = race_start(v2)
        assert calls == [(RACE_PHASE, MODE, 4), (NOTIFY, MODE, 1, 0), (RACE_START, MODE)], calls
        assert (state, x19, x23) == (1, MODE, 0x5A5A), (state, hex(x19), hex(x23))
        print("ok: race start: develified, v1 only set mode+0x1b8 = 1; v2 also calls 0xf166dc(mode, 4), "
              "0x12ed244(mode, 1, 0), 0xf1ac0c(mode) in order, then 0xfec168")

        for lib, flag in ((dev, 0), (dev, 1), (v1, 1), (v2, 1), (v3, 0), (v4, 0), (v5, 0), (v6, 0)):
            assert stats_path(lib, flag, -1) == 0xB09BB8 and stats_path(lib, flag, 0) == 0xB09B18, (flag,)
        for lib in (v3, v4, v5, v6):
            assert stats_path(lib, 1, -1) == 0xB09B18 and stats_path(lib, 1, 0) == 0xB09B18
        print("ok: stats: develified, v3 flag clear: upgrades when [game+0x113b0] == -1; "
              "v3 flag set: always base stats (0xb09b18)")

        for lib, flag in ((dev, 0), (dev, 1), (v2, 1), (v3, 0), (v4, 0), (v5, 0), (v6, 0)):
            assert lap_hook(lib, flag) == (0xC0FFEE, [], [], []), lap_hook(lib, flag)
        for lib in (v3, v4):
            x0, opened, written, closed = lap_hook(lib, 1)
            assert x0 == 0xC0FFEE, hex(x0)
            assert opened == [(DOC + "ai_bench_laptimes.csv", "a")], opened
            assert written == ["1147, 3, 2, 61234\n"] and closed == [0x7000], (written, closed)
            _, _, written, _ = lap_hook(lib, 1, car_index=42, lap_index=0, lap_ms=59001, no_car=True)
            assert written == ["-1, 42, 1, 59001\n"], written
        for lib in (v5, v6):
            x0, opened, written, closed = lap_hook(lib, 1)
            assert x0 == 0xC0FFEE and opened == [(DOC + "ai_bench_laptimes.csv", "a")], (hex(x0), opened)
            assert written == ["336, 3, 2, 61234\n"] and closed == [0x7000], (written, closed)
        _, _, written, _ = lap_hook(v5, 1, car_index=42, lap_index=0, lap_ms=59001, own_id=591, no_car=True)
        assert written == ["591, 42, 1, 59001\n"], written
        for null in ("array", "app_ptr", "app", "desc"):
            _, _, written, closed = lap_hook(v5, 1, null=null)
            assert written == ["-1, 3, 2, 61234\n"] and closed == [0x7000], (null, written)
        print("ok: lap hook: develified, v3 flag clear only load x0 = [x19]; v3 flag set appends "
              "'car id, car index, lap, lap ms' to files/doc/ai_bench_laptimes.csv, closes it, x0 = [x19]; "
              "v5 writes each car's own id, -1 when a link is null")

        gt4 = b"# PRR_GT4_2018_19 + 591\n336 333 334 337 369 335 591\n"
        ids = (336, 333, 334, 337, 369, 335, 591)
        everyone = set(range(1, 2000))
        for lib, flag, idx in ((dev, 0, 1), (dev, 1, 1), (v4, 1, 1), (v5, 0, 1), (v5, 1, 0)):
            x1, s8, s12, opened, looked, closed = pool_run(lib, flag, idx, gt4, everyone)
            assert (x1, s8, s12, opened, looked, closed) == (PLAYER_DESC, 25.0, 0.5, [], [], []), (flag, idx)
        x1, _, _, _, _, _ = pool_run(v6, 1, 9, gt4, everyone)
        assert x1 == DESCS + 0x10 * ids[1], hex(x1)
        for i in range(1, 43):
            x1, s8, s12, opened, looked, closed = pool_run(v5, 1, i, gt4, everyone)
            assert x1 == DESCS + 0x10 * ids[(i - 1) % 7] and (s8, s12) == (0.0, -1.0), (i, hex(x1))
            assert opened == [(DOC + "ai_bench_pool.txt", "r")] and looked == list(ids), (opened, looked)
            assert closed == [0x7000], closed
        print("ok: pool: develified, v4, v5 flag clear or car 0 keep x22 (no file read); "
              "v5 AI car i (1..42) gets GT4 pool id (i - 1) % 7, s8 = 0, s12 = -1, file closed")

        mixed = (b"336,333\n334\t337   # 999 888, comment\r\n369;335\r\n"
                 + b"#" + b"x" * 150 + b" 777\n" + b" " * 96 + b"591")     # 591 at 299..301: across two fread parts
        _, _, _, _, looked, _ = pool_run(v5, 1, 1, mixed, everyone)
        assert looked == list(ids), looked
        long = b" ".join(str(100 + k).encode() for k in range(70))
        x1, _, _, _, looked, _ = pool_run(v5, 1, 65, long, everyone)
        assert looked == list(range(100, 164)) and x1 == DESCS + 0x10 * 100, (looked, hex(x1))
        x1, _, _, _, _, _ = pool_run(v5, 1, 64, long, everyone)
        assert x1 == DESCS + 0x10 * 163, hex(x1)
        print("ok: pool file: spaces, commas, tabs, CR/LF, ';' separate; '#' comments to the end of the line; "
              "an id across two fread parts; the first 64 ids only (car 65 -> the first)")

        x1, s8, s12, _, looked, _ = pool_run(v5, 1, 2, b"1 336 2 333 3", {336, 333})
        assert looked == [1, 336, 2, 333, 3] and x1 == DESCS + 0x10 * 333 and (s8, s12) == (0.0, -1.0)
        x1, _, _, _, _, _ = pool_run(v5, 1, 3, b"1 336 2 333 3", {336, 333})
        assert x1 == DESCS + 0x10 * 336, hex(x1)
        for pool, known in ((b"1 2 3", set()), (b"", everyone), (b"# 336 333\n  ,,\n", everyone)):
            x1, s8, s12, opened, looked, closed = pool_run(v5, 1, 5, pool, known)
            assert (x1, s8, s12) == (PLAYER_DESC, 25.0, 0.5) and closed == [0x7000], (pool, hex(x1))
            assert opened == [(DOC + "ai_bench_pool.txt", "r")]
        x1, s8, s12, opened, looked, closed = pool_run(v5, 1, 5, None, everyone)
        assert (x1, s8, s12, looked) == (PLAYER_DESC, 25.0, 0.5, []), hex(x1)
        assert opened == [(DOC + "ai_bench_pool.txt", "r"), ("/dev/null", "r")] and closed == [0x7100], opened
        print("ok: pool: unknown ids are dropped (n counts the valid ones); no valid id, an empty file, "
              "comments only or no file (/dev/null) keep x22, s8, s12")

        for site, callee, back, past in ((0xBCDB24, 0xBCECD0, 0xBCDB28, 0xBCDB34),
                                         (0x155C46C, 0x155C5A0, 0x155C470, 0x155C540)):
            for lib, flag in ((dev, 0), (dev, 1), (v3, 1), (v4, 0), (v5, 0), (v6, 0)):
                assert scan_call(lib, flag, site, callee, past) == (callee, back), (hex(site), flag)
            for lib in (v4, v5, v6):
                assert scan_call(lib, 1, site, callee, past) == (past, None), hex(site)
        print("ok: scans: develified, v3, v4 flag clear call the follow scan (x30 = the next instruction); "
              "v4 flag set goes past both scans (0xbcdb34, 0x155c540) without calling it")

        for lib, flag in ((dev, 0), (dev, 1), (v4, 0), (v5, 0)):
            assert slip_branch(lib, flag, 0) == 0x102CDE8 and slip_branch(lib, flag, 1) == 0x102C824, flag
        for lib in (v4, v5):
            assert slip_branch(lib, 1, 0) == 0x102CDE8 and slip_branch(lib, 1, 1) == 0x102CDE8
        print("ok: slipstream suggestion: w0 bit 0 clear -> 0x102cde8; set -> 0x102c824, "
              "or 0x102cde8 (racing line) with v4's flag set")

        for lib, flag in ((dev, 0), (dev, 1), (v3, 1), (v4, 0), (v5, 0)):
            assert slip_on(lib, flag) == ("runs", STACK - 0x40), (flag,)
        assert slip_on(v4, 1) == slip_on(v5, 1) == slip_on(v6, 1) == ("returns", 0, STACK)
        print("ok: 'is slipstream on?': develified, v4 flag clear run 0xf1c450 (on at 0xf1c454, sp - 0x40); "
              "v4 flag set returns 0 at once")

        bop = b"# hypercars, 499P slower\n570, -2, 2, 2, -2\n"
        for lib, flag in ((dev, 0), (dev, 1), (v5, 0), (v5, 1), (v6, 0)):
            assert bop_run(lib, flag, 570, bop) == ([], [], []), (flag,)
        added, opened, closed = bop_run(v6, 1, 570, bop)
        assert added == [(4, -2.0, 2.0, 2.0, -2.0)], added
        assert opened == [(DOC + "ai_bench_bop.txt", "r")] and closed == [0x7000], (opened, closed)
        added, opened, closed = bop_run(v6, 1, 559, bop)
        assert added == [] and closed == [0x7000], added
        print("ok: bop: develified, v5, v6 flag clear run the stp only; v6 flag set adds "
              "{4, -2, 2, 2, -2} for 570 through slot +0x70, nothing for 559; file closed")

        mixed = (b"# id, top speed, 0-60, braking, grip\r\n"
                 b"559\t+1.5 ; -0.25%  .5,-3   # comment 570, 9, 9, 9, 9\r\n"
                 b"563, 1, 2\n"                                  # missing values: 0
                 b"567 1 2 3 4 5 6 7\n"                          # extras ignored
                 b"605 75 -120 - 4 50.0\n"                       # clamped; a lone '-' is no number
                 b"#" + b"x" * 120 + b"\n"
                 b"570, 1, 1, 1, 1\n" + b" " * 40 + b"570, -2.125, 0, 0, 0.75")  # last line counts, across parts, no LF
        for cid, want in ((559, (1.5, -0.25, 0.5, -3.0)), (563, (1.0, 2.0, 0.0, 0.0)),
                          (567, (1.0, 2.0, 3.0, 4.0)), (605, (50.0, -50.0, 4.0, 50.0)),
                          (570, (-2.125, 0.0, 0.0, 0.75))):
            added, _, closed = bop_run(v6, 1, cid, mixed)
            assert added == [(4, *want)] and closed == [0x7000], (cid, added)
        for cid in (9, 120, 0):
            assert bop_run(v6, 1, cid, mixed)[0] == [], cid
        print("ok: bop file: +/-/. numbers, ',', tabs, ';', '%', CR/LF; '#' comments; missing values 0; "
              "extras ignored; clamped to -50..+50; last line counts; a line across fread parts, no final LF")

        for f in (b"", b"# 570, -2, 2, 2, -2\n", b"5700, 1, 1, 1, 1\n"):
            added, opened, closed = bop_run(v6, 1, 570, f)
            assert added == [] and closed == [0x7000], (f, added)
        added, opened, closed = bop_run(v6, 1, 570, None)
        assert added == [] and opened == [(DOC + "ai_bench_bop.txt", "r"), ("/dev/null", "r")], opened
        assert closed == [0x7100], closed
        for null in ("stats", "desc"):
            assert bop_run(v6, 1, 570, bop, null=null) == ([], [], []), null
        assert bop_run(v6, 1, 570, bop, add=AI_KIND_ADD)[2] == [0x7000]
        print("ok: bop: empty file, comments only, another id, no file (/dev/null), null stats or desc: "
              "no modifier; the AI kind's slot +0x70 (ret) runs")

        gz = os.path.join(d, "v6.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == bytes(v6)
        up = os.path.join(d, "up.so")
        run("patch", out, up, "--version", "2")
        assert open(up, "rb").read() == bytes(v2), "v1 -> v2 differs from develified -> v2"
        for src in (out, out2, out3, out4, out5):
            run("patch", src, up)
            assert open(up, "rb").read() == bytes(v6), src + " -> v6 differs from develified -> v6"
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.SITES[0][0], 0)
        badp = os.path.join(d, "bad.so")
        open(badp, "wb").write(bad)
        assert "unexpected bytes" in run("check", badp, ok=False).stderr
        back = os.path.join(d, "back.so")
        run("patch", out6, up, "--version", "5")
        assert open(up, "rb").read() == bytes(v5), "v6 -> v5 differs from develified -> v5"
        run("patch", out5, up, "--version", "4")
        assert open(up, "rb").read() == bytes(v4), "v5 -> v4 differs from develified -> v4"
        run("patch", out4, up, "--version", "3")
        assert open(up, "rb").read() == bytes(v3), "v4 -> v3 differs from develified -> v3"
        for src in (out, out2, out3, out4, out5, out6):
            run("patch", src, back, "--restore")
            assert open(back, "rb").read() == bytes(dev), src
        print("ok: gzip out, v1 -> v2, v1..v5 -> v6, v6 -> v5, v5 -> v4, v4 -> v3, unexpected bytes refused, "
              "--restore gives develified back from v1..v6")
    print("all ok")


if __name__ == "__main__":
    main()
