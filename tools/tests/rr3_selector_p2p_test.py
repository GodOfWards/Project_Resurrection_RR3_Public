#!/usr/bin/env python3
"""Checks tools/rr3_selector_p2p.py (v1, v2 and v3) on the develified
library (unicorn: `python3 -m pip install unicorn`):
- develified reads as develified, `contents()` gives '', 'selector-p2p'
  (v1), 'selector-p2p@v2' (v2) and 'selector-p2p@v3' (v3, the default);
- `patch` changes only the version's sites and cave bytes; v1 and v2
  patched again give exactly v3; `--restore` gives back the develified
  library byte for byte (caves 3 and 4 hold dead code, put back); a
  library with one site missing is refused;
- v3 (#689) builders: without the marker every slot and leftover gives the
  develified event and never asks for the track (a slot -1 join without
  the marker is the develified one); with [mp+0x120] = 0x5e1e0000 | laps
  every slot (-1, 0, 5, 6, a leftover OMP slot) and env gives
  -1000 + env * 100 - 4096 * track - 16 * laps, [mp+0x120] is laps
  again, builder 2 leaves x27 = -1 (its % 10 base), registers as in the
  develified run except those the hook defines (A: x9..x11 on the
  selector path);
- v3 F (0x9f5700): the matchmaking call 0xf76084 (stubbed) sees
  [mp+0x120] = 0x5e1e0000 | (old & 0xff) and x0 unchanged; after it
  [mp+0x120] is the laps whether the stub consumed the marker (a builder
  ran) or not (not connected); sp and callee-saved registers unchanged;
  develified and v2 call 0xf76084 with [mp+0x120] untouched;
- the lib's own event builder 0xf761e8..0xf76244 runs in an emulator (the
  track id getter 0x991c8c and the env getter 0xf7a4a8 stubbed): with an
  OMP slot (>= 0) patched and develified give the same event
  (slot * 1000 + env * 100 + [mp+0x120]); with slot -1 develified gives
  -1000 + the leftover, v1 gives -1000 - 1024 * track whatever the
  leftover, v2 gives -1000 - 4096 * track - 16 * laps with laps =
  [mp+0x120] & 0xff; env is added on top as before;
- the second builder 0xf766d4..0xf76708 loads the same values (w26, w27);
- right after the hook, x9..x11 (live at 0xf76210), sp and every
  callee-saved register but w20 are as in the develified run; at the end
  too, except the registers the builder computes from w20;
- v2 / v3 P2P start (0x9f5678..0x9f567c): [mp+0x120] gets the selector's
  laps (this+0x10), x0 = game + 0xa50 as before, x8, sp and callee-saved
  registers unchanged;
- v2 / v3 lap slider: the lib's mode-properties code for the screen UI
  (0x9f636c) and the ImGui UI (0x9f6494..) runs for all 31 mode indexes:
  the "laps slider on" byte is 1 for P2P (mode 24) and everything else
  is as in develified (the other slider byte stays as it was);
- MP keys: v2 events for tracks 0..300 and laps 1..99 are all distinct,
  at least 16 apart (MP's #280 merge), and far from 5000/5001/6000/6001.
It does not show the selector's track holder holds the picked track, or
the slider value is in this+0x10, when the join is built (inferred from
0x9f5664, 0xf7add4, 0xd98068); only a test in game does
(docs/details/selector-p2p-details.md).

Usage: python3 tools/tests/rr3_selector_p2p_test.py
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
import rr3_selector_p2p as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_selector_p2p.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

STACK, HEAP = 0x10000000, 0x20000000
GAME, MID, MP, OMP, HOLDER, GAMECELL = (HEAP + o for o in (0x0, 0x8000, 0x9000, 0xA000, 0xB000, 0xB100))
GOT_GAME = 0x1F6D5D8                    # -> cell holding the game pointer
A_START, A_END = 0xF761E8, 0xF76244     # builder 1, up to the madd that makes the event (w20)
A_HOOK = 0xF76210                       # x9..x11 are read after it
B_START, B_END = 0xF766D4, 0xF76708     # builder 2, up to mov w21, w0 (env)


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def reg(n):
    return getattr(R, f"UC_ARM64_REG_X{n}")


def machine(lib, slot, leftover, track, env):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    size = max(len(lib), 0x1F90000)
    mu.mem_map(0, (size + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(STACK, 0x10000)
    mu.mem_map(HEAP, 0x10000)
    q = lambda a, v: mu.mem_write(a, struct.pack("<Q", v))          # noqa: E731
    i = lambda a, v: mu.mem_write(a, struct.pack("<i", v))          # noqa: E731
    q(GOT_GAME, GAMECELL)
    q(GAMECELL, GAME)
    q(GAME + 0x54C0, MID)
    q(MID + 0x188, MP)
    i(MP + 0x120, leftover)
    i(OMP + 0x4C8, slot)
    q(T.GOT_TRACK, HOLDER)
    i(HOLDER, track)
    calls = []

    def hook(uc, a, size, _):
        if a == T.TRACK_ID:
            assert uc.reg_read(reg(0)) == HOLDER, hex(uc.reg_read(reg(0)))
            calls.append("track")
            for n in range(1, 18):                  # a real call may clobber these
                if n not in (16, 17):
                    uc.reg_write(reg(n), 0xDEAD0000 + n)
            uc.reg_write(reg(0), track & 0xFFFFFFFF)
        elif a == 0xF7A4A8:
            calls.append("env")
            uc.reg_write(reg(0), env)
        else:
            return
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
    mu.hook_add(UC_HOOK_CODE, hook, begin=T.TRACK_ID, end=T.TRACK_ID)
    mu.hook_add(UC_HOOK_CODE, hook, begin=0xF7A4A8, end=0xF7A4A8)
    sp = STACK + 0x8000
    mu.reg_write(R.UC_ARM64_REG_SP, sp)
    mu.reg_write(R.UC_ARM64_REG_X29, sp + 0x100)
    for n in range(19, 29):
        mu.reg_write(reg(n), 0x5A5A0000 + n)
    return mu, calls


def regs(mu):
    return {n: mu.reg_read(reg(n)) for n in range(0, 29)} | {"sp": mu.reg_read(R.UC_ARM64_REG_SP),
                                                              "fp": mu.reg_read(R.UC_ARM64_REG_X29)}


def builder_a(lib, slot, leftover, track, env=0, end=A_END):
    mu, calls = machine(lib, slot, leftover, track, env)
    mu.reg_write(reg(19), OMP)
    mu.emu_start(A_START, end)
    r = regs(mu)
    return struct.unpack("<i", struct.pack("<I", r[20] & 0xFFFFFFFF))[0], r, calls


def builder_b(lib, slot, leftover, track, env=0):
    mu, calls = machine(lib, slot, leftover, track, env)
    mu.reg_write(reg(0), OMP)
    mu.emu_start(B_START, B_END)
    r = regs(mu)
    s32 = lambda v: struct.unpack("<i", struct.pack("<I", v & 0xFFFFFFFF))[0]   # noqa: E731
    return s32(r[26]), s32(r[27]), r, calls


def omp_event(slot, part, env):
    """The builders' formula (C remainder for a negative slot)."""
    rem = slot - int(slot / 10) * 10
    return rem * 1000 + env * 100 + part


def s32(v):
    return struct.unpack("<i", struct.pack("<I", v & 0xFFFFFFFF))[0]


def selector_part(version, leftover, track):
    if version == 1:
        return -1024 * track
    return s32(-(track * 4096 + (leftover & 0xFF) * 16))


MODE_TABLE = 0x1F80B20                   # .data VA (file + 0x2000), 31 ints
SENT = 0x8                               # return address that stops the emulator


def mode_props(lib, idx, imgui):
    """Run the lib's mode-properties code; return the two slider bytes."""
    mu, _ = machine(lib, 0, 0, 0, 0)
    mu.mem_write(MODE_TABLE, bytes(lib[MODE_TABLE - 0x2000:MODE_TABLE - 0x2000 + 31 * 4]))
    obj = HEAP + 0xC000
    mu.mem_write(obj, bytes(0x100))
    if imgui:
        mu.reg_write(reg(19), obj)
        mu.mem_write(obj + 0x14, struct.pack("<i", idx))
        mu.mem_write(obj + 0x28, b"\x55\x55")
        stop = []
        mu.hook_add(UC_HOOK_CODE, lambda uc, a, s_, u: (stop.append(a), uc.emu_stop()), begin=0x9F64E4,
                    end=0x9F64E4)
        mu.hook_add(UC_HOOK_CODE, lambda uc, a, s_, u: (stop.append(a), uc.emu_stop()), begin=0x9F6538,
                    end=0x9F6538)
        mu.emu_start(0x9F6494, 0x9F6600)
        assert stop, idx
        return bytes(mu.mem_read(obj + 0x28, 2))
    mu.reg_write(reg(0), obj)
    mu.mem_write(obj + 0xC, struct.pack("<i", idx))
    mu.mem_write(obj + 0x20, b"\x55\x55")
    mu.reg_write(R.UC_ARM64_REG_LR, SENT)
    mu.emu_start(0x9F636C, SENT)
    return bytes(mu.mem_read(obj + 0x20, 2))


MARK = 0x5E1E0000


def matchmake(lib, old, consume):
    """0x9f5700..0x9f5704 (F in v3): the call to 0xf76084, stubbed. The
    stub records [mp+0x120] and x0; consume = a builder ran (it leaves
    the laps there, as A3/B3 do). Returns (seen at the call, after, regs
    before, regs after, x0 seen)."""
    mu, _ = machine(lib, 5, s32(old), 0, 0)
    seen = []

    def stub(uc, a, size, _):
        v = struct.unpack("<I", uc.mem_read(MP + 0x120, 4))[0]
        seen.append((v, uc.reg_read(reg(0))))
        if consume and (v >> 8) == T.MARK:
            uc.mem_write(MP + 0x120, struct.pack("<I", v & 0xFF))
        for n in range(1, 18):
            if n not in (16, 17):
                uc.reg_write(reg(n), 0xDEAD0000 + n)
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
    mu.hook_add(UC_HOOK_CODE, stub, begin=T.MATCHMAKE, end=T.MATCHMAKE)
    mu.reg_write(reg(23), GAMECELL)                  # [x23] = game (0x9f566c)
    mu.reg_write(reg(0), OMP)
    before = regs(mu)
    mu.emu_start(T.SITE_F, T.SITE_F + 4)
    after = struct.unpack("<I", mu.mem_read(MP + 0x120, 4))[0]
    assert len(seen) == 1, seen
    return seen[0][0], after, before, regs(mu), seen[0][1]


def p2p_start(lib, laps):
    """0x9f5678..0x9f567c: the P2P branch's first instruction (E in v2)."""
    mu, _ = machine(lib, -1, 0x7777, 0, 0)
    this = HEAP + 0xD000
    mu.mem_write(this + 0x10, struct.pack("<i", laps))
    mu.reg_write(reg(0), this)
    mu.reg_write(reg(8), GAME)
    mu.emu_start(0x9F5678, 0x9F567C)
    r = regs(mu)
    return s32(struct.unpack("<I", mu.mem_read(MP + 0x120, 4))[0]), r


# --- the tool ---------------------------------------------------------------------
d = tempfile.mkdtemp()
dev, v1, v2, v3, v1to3, v2to3, back, half = (os.path.join(d, n) for n in (
    "dev.so", "v1.so", "v2.so", "v3.so", "v1to3.so", "v2to3.so", "back.so", "half.so"))
develified = gzip.open(DEVELIFIED).read()
open(dev, "wb").write(develified)
assert "develified" in run("check", dev).stdout
assert T.contents(bytearray(develified)) == ""
run("patch", dev, v1, "--version", "1")
run("patch", dev, v2, "--version", "2")
run("patch", dev, v3)
run("patch", v1, v1to3)
run("patch", v2, v2to3)
libs = {1: open(v1, "rb").read(), 2: open(v2, "rb").read(), 3: open(v3, "rb").read()}
assert open(v1to3, "rb").read() == libs[3] and open(v2to3, "rb").read() == libs[3]
assert [T.contents(bytearray(libs[v])) for v in (1, 2, 3)] == ["selector-p2p", "selector-p2p@v2", "selector-p2p@v3"]
words = lambda *a: set(i for x in a for i in range(x, x + 4))                     # noqa: E731
cave = lambda a, n: set(range(a, a + n))                                          # noqa: E731
allowed = {1: words(T.SITE_A, T.SITE_B) | cave(T.CAVE, 96),
           2: words(T.SITE_A, T.SITE_B, T.SITE_C, T.SITE_D, T.SITE_E) | cave(T.CAVE, T.CAVE_LEN)
           | cave(T.CAVE2, T.CAVE2_LEN),
           3: words(T.SITE_A, T.SITE_B, T.SITE_C, T.SITE_D, T.SITE_E, T.SITE_F) | cave(T.CAVE, 88)
           | cave(T.CAVE2, T.CAVE2_LEN) | cave(T.CAVE3, T.CAVE3_LEN) | cave(T.CAVE4, T.CAVE4_LEN)}
for v, lib in libs.items():
    diff = [i for i in range(len(develified)) if develified[i] != lib[i]]
    assert diff and set(diff) <= allowed[v], (v, [hex(i) for i in diff if i not in allowed[v]][:5])
    run("patch", {1: v1, 2: v2, 3: v3}[v], back, "--restore")
    assert open(back, "rb").read() == develified
h = bytearray(libs[3])
struct.pack_into("<I", h, T.SITE_F, T.image(0)[0][T.SITE_F])
assert T.contents(h) is None                                       # v3 without F: refused
h = bytearray(libs[2])
struct.pack_into("<I", h, T.SITE_E, T.SITE_E_DEVELIFIED)
open(half, "wb").write(h)
assert T.contents(h) is None
run("check", half, ok=False)

for version, patched in ((1, libs[1]), (2, libs[2])):
    # --- builder 1 in the emulator -------------------------------------------------
    for slot, leftover, track, env in ((6, 1, 26, 0), (5, 1, 72, 0), (6, 0, 26, 3), (0, 7, 9, 0)):
        ed, rd, cd = builder_a(develified, slot, leftover, track, env)
        ep, rp, cp = builder_a(patched, slot, leftover, track, env)
        assert ed == ep == omp_event(slot, leftover, env), (version, slot, ed, ep)
        assert "track" not in cp, cp                                # OMP races don't ask for the track
    for leftover in (0, -29, -1717589329, 24, 3, 10, 99):
        for track in (0, 26, 72, 133):
            for env in (0, 3):
                ed, rd, cd = builder_a(develified, -1, leftover, track, env)
                ep, rp, cp = builder_a(patched, -1, leftover, track, env)
                assert ed == omp_event(-1, leftover, env) and "track" not in cd, (ed, leftover)
                assert ep == s32(-1000 + env * 100 + selector_part(version, leftover, track)), (version, ep)
                assert cp == ["track", "env"], cp
                for k in [19, 21, 22, 23, 24, 25, 26, 27, 28, "sp", "fp"]:
                    assert rd[k] == rp[k], (k, hex(rd[k]), hex(rp[k]))
                _, rd, _ = builder_a(develified, -1, leftover, track, env, end=A_HOOK + 4)
                _, rp, _ = builder_a(patched, -1, leftover, track, env, end=A_HOOK + 4)
                for k in [9, 10, 11, 19, 21, 22, 23, 24, 25, 26, 27, 28, "sp", "fp"]:   # right after the hook
                    assert rd[k] == rp[k], (k, hex(rd[k]), hex(rp[k]))

    # --- builder 2 in the emulator -------------------------------------------------
    for slot, leftover, track in ((6, 1, 26), (-1, -29, 26), (-1, 0, 72), (-1, 5, 0), (-1, 7, 26)):
        pd, sd, rd, cd = builder_b(develified, slot, leftover, track)
        pp, sp_, rp, cp = builder_b(patched, slot, leftover, track)
        assert sd == sp_ == slot and pd == leftover
        assert pp == (leftover if slot >= 0 else selector_part(version, leftover, track)), (version, pp)
        assert cp == (["env"] if slot >= 0 else ["track", "env"]), cp
        for k in [19, 20, 22, 23, 24, 25, 27, 28, "sp", "fp"]:
            assert rd[k] == rp[k], (k, hex(rd[k]), hex(rp[k]))

# --- v3: the builders follow the marker, not the slot (#689) -------------------------
v3lib = libs[3]
for slot in (-1, 0, 1, 5, 6, 9):
    for env in (0, 3):
        for track, laps in ((26, 5), (0, 1), (72, 3), (133, 99), (24, 0)):
            # no marker: as develified, whatever the slot (a leftover, laps, garbage)
            for leftover in (laps, 0, -29, -1717589329, 0x5E1D00FF, 0x5E1F0001):
                ed, rd, cd = builder_a(develified, slot, leftover, track, env)
                ep, rp, cp = builder_a(v3lib, slot, leftover, track, env)
                assert ed == ep and "track" not in cp, (slot, leftover, ed, ep)
                _, rd2, _ = builder_a(develified, slot, leftover, track, env, end=A_HOOK + 4)
                _, rp2, _ = builder_a(v3lib, slot, leftover, track, env, end=A_HOOK + 4)
                for k in [9, 10, 11, 19, 21, 22, 23, 24, 25, 26, 27, 28, "sp", "fp"]:
                    assert rd2[k] == rp2[k], (k, hex(rd2[k]), hex(rp2[k]))
                pd, sd, rd, cd = builder_b(develified, slot, leftover, track, env)
                pp, sp_, rp, cp = builder_b(v3lib, slot, leftover, track, env)
                assert (pd, sd) == (pp, sp_) and cp == ["env"], (slot, leftover, pp, sp_)
            # the marker: the selector's event for any slot
            marked = MARK | laps
            want = s32(-1000 + env * 100 - 4096 * track - 16 * laps)
            ep, rp, cp = builder_a(v3lib, slot, marked, track, env)
            assert ep == want and cp == ["track", "env"], (slot, track, laps, env, ep, want)
            ed, rd, _ = builder_a(develified, slot, laps, track, env)
            for k in [19, 21, 22, 23, 24, 25, 26, 27, 28, "sp", "fp"]:
                if k != 21:                                      # w21 = slot % 10: -1 now
                    assert rd[k] == rp[k], (k, hex(rd[k]), hex(rp[k]))
            assert s32(rp[21]) == -1, hex(rp[21])
            mu, _ = machine(v3lib, slot, marked, track, env)
            mu.reg_write(reg(19), OMP)
            mu.emu_start(A_START, A_END)
            assert struct.unpack("<I", mu.mem_read(MP + 0x120, 4))[0] == laps    # the marker is gone
            pp, sp_, rp, cp = builder_b(v3lib, slot, marked, track, env)
            assert sp_ == -1 and cp == ["track", "env"], (slot, sp_, cp)
            assert omp_event(sp_, pp, env) == want, (slot, pp, want)
            pd, _, rd, _ = builder_b(develified, slot, laps, track, env)
            for k in [19, 20, 22, 23, 24, 25, 28, "sp", "fp"]:
                assert rd[k] == rp[k], (k, hex(rd[k]), hex(rp[k]))

# --- v3: F marks the matchmaking call and always unmarks after it ---------------------
for old in (0, 1, 5, 99, 0x7777, 0x5E1E0005, -29):
    for consume in (True, False):
        o32 = old & 0xFFFFFFFF
        seen, after, rb, ra, x0 = matchmake(v3lib, o32, consume)
        assert seen == MARK | (o32 & 0xFF) and x0 == OMP, (hex(seen), hex(x0))
        assert after == o32 & 0xFF, (hex(old), consume, hex(after))
        for k in [19, 20, 21, 22, 23, 24, 25, 26, 27, 28, "sp", "fp"]:
            assert rb[k] == ra[k], (k, hex(rb[k]), hex(ra[k]))
        for lib in (develified, libs[2]):                         # no builder hook there: nothing consumed
            seen, after, _, _, x0 = matchmake(lib, o32, False)
            assert seen == after == o32 and x0 == OMP, (hex(seen), hex(after))

# --- v2 / v3: P2P start stores the laps ----------------------------------------------
for laps in (1, 3, 5, 10, 99):
    kept, rd = p2p_start(develified, laps)
    for lib in (libs[2], libs[3]):
        got, rp = p2p_start(lib, laps)
        assert kept == 0x7777 and got == laps, (kept, got)
        assert rp[0] == rd[0] == GAME + 0xA50
        for k in [8, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, "sp", "fp"]:
            assert rd[k] == rp[k], (k, hex(rd[k]), hex(rp[k]))
    assert p2p_start(libs[1], laps)[0] == 0x7777                       # v1 leaves it alone

# --- v2: lap slider on in P2P mode ----------------------------------------------------
modes = struct.unpack("<31i", develified[MODE_TABLE - 0x2000:MODE_TABLE - 0x2000 + 31 * 4])
assert modes.count(T.P2P_MODE) == 1
for imgui in (False, True):
    for idx, mode in enumerate(modes):
        before = mode_props(develified, idx, imgui)
        after = mode_props(libs[2], idx, imgui)
        assert mode_props(libs[1], idx, imgui) == before and mode_props(libs[3], idx, imgui) == after
        if mode == T.P2P_MODE:
            assert before == b"\x00\x00" and after == b"\x01\x00", (imgui, before, after)
        else:
            assert after == before, (imgui, idx, mode, before, after)

# --- MP keys ------------------------------------------------------------------------
events = sorted(-1000 + selector_part(2, laps, t) for t in range(301) for laps in range(1, 100))
assert len(set(events)) == len(events)
assert all(b - a >= 16 for a, b in zip(events, events[1:]))
assert all(e < -1000 for e in events)

print("all checks passed")
