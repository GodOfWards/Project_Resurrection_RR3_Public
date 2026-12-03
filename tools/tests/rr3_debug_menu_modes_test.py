#!/usr/bin/env python3
"""Checks tools/rr3_debug_menu.py part `modes` (issue #40, v1): the Debug Race
Selector no longer offers Hot Laps (mode 11) or Online Multiplayer Tournament
(mode 12). Runs the lib's own code in an arm64 emulator (unicorn:
`python3 -m pip install unicorn`) on the develified lib and on the same lib
patched with `--parts modes`.
- Fill loop of DebugRaceSelectScreen (0xd98a60..0xd98adc): runs for real,
  with the real indexOf (0x9f53a0) on the real mode table in .data. Only the
  name getter (0x9f5194), the string constructor (0x15da06c) and the string
  assign (0x1c67638) are stubs. Develified: 31 entries, mode m at
  indexOf(m). Patched: 29 entries in table order, no mode 11 or 12, every
  other mode has the same name as develified, nothing written outside the
  29 entries, no string freed.
- modeAt (0x9f5624) for every index the screen and the ImGui combo use: never
  11 or 12; index 29 and 30 give 16 (Sandbox), the same mode as index 0.
- Saved index clamp (cave 0x1bac8f0, from the cfg loader's `bl fclose` at
  0x9f4e30): 0..28 kept, 29, 30, 31, -1 and 0x7fffffff become 0, fclose gets
  the file unchanged.
- The ImGui combo loops 29 entries; the screen's row vector is 29 entries.
It does not show the screen; only a test in game does.

Usage: python3 tools/tests/rr3_debug_menu_modes_test.py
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
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
TOOL = os.path.join(HERE, "..", "rr3_debug_menu.py")
TEXT_END = 0x1E19AE0                  # first LOAD segment (VA == file offset)
DATA_VA, DATA_OFF, DATA_FILE, DATA_MEM = 0x1F80880, 0x1F7E880, 0x146A0, 0x47219
TABLE_VA = 0x1F80B20
NAME, STRING, ASSIGN, DELETE, FCLOSE = 0x9F5194, 0x15DA06C, 0x1C67638, 0x1E17B50, 0x1E17CF0
INDEX_OF, MODE_AT = 0x9F53A0, 0x9F5624
FILL_START, FILL_END = 0xD98A60, 0xD98ADC
CAVE = 0x1BAC8F0
STACK, HEAP, DONE = 0x30000000, 0x40000000, 0x50000000
ENTRY = 40
failed = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failed.append(what)


def emu(d):
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0, (TEXT_END + 0xFFF) & ~0xFFF)
    uc.mem_write(0, bytes(d[:TEXT_END]))
    base = DATA_VA & ~0xFFF
    uc.mem_map(base, (DATA_VA + DATA_MEM - base + 0xFFF) & ~0xFFF)
    uc.mem_write(DATA_VA, bytes(d[DATA_OFF:DATA_OFF + DATA_FILE]))
    uc.mem_map(STACK, 0x100000)
    uc.mem_map(HEAP, 0x100000)
    uc.mem_map(DONE, 0x1000)
    return uc


def ret(uc, x0=None):
    if x0 is not None:
        uc.reg_write(R.UC_ARM64_REG_X0, x0)
    uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))


def call(uc, fn, *args):
    for i, a in enumerate(args):
        uc.reg_write(R.UC_ARM64_REG_X0 + i, a)
    uc.reg_write(R.UC_ARM64_REG_SP, STACK + 0x80000)
    uc.reg_write(R.UC_ARM64_REG_LR, DONE)
    uc.emu_start(fn, DONE, count=100000)
    return uc.reg_read(R.UC_ARM64_REG_X0)


def marker(mode):
    return 0x100000 + (mode << 8)     # low byte 0: a short string, never freed


def fill(d):
    """Run the screen's fill loop; {index: (mode at +0x18, name marker)}, problems."""
    uc = emu(d)
    vec = HEAP + 0x1000               # 31 entries fit; everything around it must stay untouched
    bad = []

    def hook(uc, addr, size, _):
        if addr == NAME:
            ret(uc, marker(uc.reg_read(R.UC_ARM64_REG_W0)))
        elif addr == STRING:          # string(x0 = sp, x1 = name): keep the name marker in it
            uc.mem_write(uc.reg_read(R.UC_ARM64_REG_X0), struct.pack("<Q", uc.reg_read(R.UC_ARM64_REG_X1)))
            ret(uc)
        elif addr == ASSIGN:          # entry(x0) = string(x1)
            e, s = uc.reg_read(R.UC_ARM64_REG_X0), uc.reg_read(R.UC_ARM64_REG_X1)
            if not vec <= e < vec + 31 * ENTRY or (e - vec) % ENTRY:
                bad.append(f"assign to 0x{e:x}, not an entry")
            else:
                uc.mem_write(e, bytes(uc.mem_read(s, 8)))
            ret(uc, e)
        elif addr == DELETE:
            bad.append("a string was freed")
            ret(uc)

    for a in (NAME, STRING, ASSIGN, DELETE):
        uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)

    def write(uc, access, addr, size, value, _):
        if HEAP <= addr < HEAP + 0x100000 and not vec <= addr < vec + 31 * ENTRY:
            bad.append(f"write at 0x{addr:x}, outside the vector")
    uc.hook_add(UC_HOOK_MEM_WRITE, write)

    uc.mem_write(HEAP, struct.pack("<QQ", vec, vec + 31 * ENTRY))     # x20 -> begin, end
    uc.reg_write(R.UC_ARM64_REG_X20, HEAP)
    uc.reg_write(R.UC_ARM64_REG_SP, STACK + 0x80000)
    uc.emu_start(FILL_START, FILL_END, count=200000)
    out = {}
    for i in range(31):
        name, = struct.unpack("<Q", uc.mem_read(vec + i * ENTRY, 8))
        mode, = struct.unpack("<I", uc.mem_read(vec + i * ENTRY + 0x18, 4))
        if name:
            out[i] = (mode, name)
    return out, bad


def main():
    with tempfile.TemporaryDirectory() as tmp:
        dev = os.path.join(tmp, "develified.so")
        out = os.path.join(tmp, "modes.so")
        subprocess.run([sys.executable, TOOL, "patch", LIB, dev, "--parts", "modes", "--restore"],
                       check=True, capture_output=True)
        subprocess.run([sys.executable, TOOL, "patch", LIB, out, "--parts", "modes"], check=True, capture_output=True)
        d0, d1 = T.load(dev), T.load(out)
    check(T.part_state(d0, "modes") == "develified" and T.part_state(d1, "modes") == "patched",
          "check: develified lib has no `modes`, patched lib has it")
    check(T.contents(d1) == "debug-menu=modes", "contents(): debug-menu=modes (v1, no @v)")

    table0 = struct.unpack_from("<31i", d0, TABLE_VA - DATA_VA + DATA_OFF)
    table1 = struct.unpack_from("<31i", d1, TABLE_VA - DATA_VA + DATA_OFF)
    check(sorted(table0) == list(range(31)), "develified table: every mode 0..30 once")
    check(list(table1[:29]) == [m for m in table0 if m not in (11, 12)] and table1[29:] == (16, 16),
          "patched table: develified order without 11 and 12, then 16, 16")

    dev_entries, bad0 = fill(d0)
    check(not bad0 and len(dev_entries) == 31, f"develified fill loop: 31 entries ({bad0 or 'clean'})")
    check(all(dev_entries[i][0] == m for i, m in enumerate(table0)), "develified: entry i holds mode table[i]")
    names = {m: n for m, n in dev_entries.values()}

    entries, bad1 = fill(d1)
    check(not bad1, f"patched fill loop: no write outside the entries, no string freed ({bad1 or 'clean'})")
    check(sorted(entries) == list(range(29)), f"patched: entries 0..28 filled, 29 and 30 not ({sorted(entries)})")
    modes = [entries[i][0] for i in sorted(entries)]
    check(modes == list(table1[:29]), "patched: entry i holds mode table[i]")
    check(11 not in modes and 12 not in modes, "patched: no Hot Laps (11), no Tournament (12)")
    check(all(entries[i][1] == names[entries[i][0]] for i in entries), "patched: every mode keeps its develified name")

    uc = emu(d1)
    at = [call(uc, MODE_AT, i) & 0xFFFFFFFF for i in range(31)]
    check(11 not in at and 12 not in at and at[29] == at[30] == 16, "modeAt(0..30): never 11 or 12; 29, 30 -> 16")
    check(all(call(uc, INDEX_OF, m) & 0xFFFFFFFF == table1.index(m) for m in range(31) if m not in (11, 12))
          and call(uc, INDEX_OF, 11) & 0xFFFFFFFF == 0xFFFFFFFF, "indexOf: every other mode found, 11 -> -1")

    hook, = struct.unpack_from("<I", d1, 0x9F4E30)
    check(hook == 0x94000000 | ((CAVE - 0x9F4E30) >> 2), "cfg loader 0x9f4e30: bl 0x1bac8f0")
    for v, want in [(0, 0), (12, 12), (28, 28), (29, 0), (30, 0), (31, 0), (-1, 0), (0x7FFFFFFF, 0)]:
        uc = emu(d1)
        seen = []
        uc.hook_add(UC_HOOK_CODE, lambda uc, a, s, _: (seen.append(uc.reg_read(R.UC_ARM64_REG_X0)), ret(uc)),
                    begin=FCLOSE, end=FCLOSE)
        cfg = HEAP + 0x100
        uc.mem_write(cfg + 0xC, struct.pack("<i", v))
        uc.mem_write(cfg + 0x8, struct.pack("<i", 7))              # track index: left alone
        uc.reg_write(R.UC_ARM64_REG_X19, cfg)
        call(uc, CAVE, 0x1234)
        got, = struct.unpack("<i", uc.mem_read(cfg + 0xC, 4))
        trk, = struct.unpack("<i", uc.mem_read(cfg + 0x8, 4))
        check(got == want and trk == 7 and seen == [0x1234], f"saved mode index {v} -> {got} (fclose got the file)")

    words = {a: struct.unpack_from("<I", d1, a)[0] for a in (0x9F6FF0, 0xD98A04, 0xD98A0C, 0xD98A20, 0xD98A28)}
    check(words[0x9F6FF0] == 0xF100777F, "ImGui combo: cmp x27, #29")
    check(words[0xD98A04] == 0xF100717F and words[0xD98A0C] == 0x528003A8
          and words[0xD98A20] == 0xF112215F and words[0xD98A28] == 0x91122135
          and 0x488 == 29 * ENTRY, "screen rows: vector sized to 29 entries of 40 bytes")

    if failed:
        sys.exit(f"{len(failed)} check(s) failed")
    print("all checks passed")


if __name__ == "__main__":
    main()
