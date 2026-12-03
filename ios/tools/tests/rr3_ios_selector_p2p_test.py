#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_selector_p2p.py (the iOS port of
tools/rr3_selector_p2p.py v3, v2 and v1) on a synthetic file, then runs the
game's own code around every site in an arm64 emulator (unicorn), with
the original words (read from the i00 file, written below) and with the
hooks. No game file needed.

- the tool: i00 bytes read as original; v3 (default) gives
  'selector-p2p@v3', `--version 2` 'selector-p2p@v2', `--version 1`
  'selector-p2p'; patching v1 or v2 again gives exactly v3; --restore
  gives the original bytes back; a file with one site overwritten, or a
  half-patched one (F missing in v3), is refused; the hooks reach their
  cave labels; the embedded code is what the asm file builds for each
  version (when llvm-mc and ld.lld are installed);
- v3 builders (same runs as below): without the marker, every slot
  (-1, -7, 0, 1, 5, 9, ...) and leftover (near-misses 0x5e1d00ff,
  0x5e1f0001 included) gives the original event, same registers, no
  track asked; with the marker 0x5e1e0000 | laps, any slot gives
  -1000 + env * 100 - 4096 * track - 16 * laps, [mp+0x120] holds the laps
  again, builder 1's w21 (slot % 10) is the original slot -1 run's,
  builder 2's x27 is -1 (the slot load is skipped), other callee-saved
  registers as in the original slot -1 run;
- v3 F (0x100a6019c, the selector start's tail call) with the matchmaking
  0x100450074 stubbed: the stub sees x0 = omp and [mp+0x120] = 0x5e1e0000
  | laps; afterwards [mp+0x120] holds the laps whether a builder consumed
  the marker or not; the stub's x0 comes back, callee-saved registers and
  sp unchanged; a null mp is left alone; original and v2 reach the stub
  with [mp+0x120] untouched; the marker the stub saw, fed to builder 1
  with a leftover OMP slot 5, gives the selector event;
- builder 1 (0x1004501a0..0x1004501f0) and builder 2 (0x10045067c..
  0x1004506a4) with the track getter 0x100029548 and the env getter
  0x100454188 stubbed (both clobber x1..x17): an OMP slot (>= 0) gives the
  original event and never asks for the track; slot -1 gives the original
  -1000 + leftover, v1 -1000 - 1024 * track, v2 -1000 - 4096 * track -
  16 * (laps & 0xff), env * 100 on top; the getter gets the holder
  0x103250cf8; callee-saved registers and sp as in the original run (but
  the event register); builder 2's `ldrsw x27, [x0, #0x4c8]` still reads
  the slot (x0 put back);
- P2P start (0x100a600d0..0x100a600e8): v2 and v3 store this+0x10 at mp+0x120
  (mp = [[game+0x47a0]+0x188]), x0 = game + 0xa50 as before; a null mp is
  left alone; then builder 1 gives the v2 event for those laps;
- mode properties, screen UI (leaf 0x100a60f10) and ImGui UI
  (0x100a61030..0x100a61178), for all 31 mode indexes: v2 turns the laps
  slider byte on for P2P (mode 24) only, every other byte as in the
  original run; v1 = original; v3 = v2;
- v2 keys for tracks 0..300 and laps 1..99 are distinct and at least 16
  apart (MP's +-1 merge, #280).
It does not show the holder holds the picked track, or this+0x10 holds the
slider's laps, when the join is built, or that the matchmaking call runs
its builder synchronously; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_selector_p2p_test.py (needs unicorn)
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_selector_p2p as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_selector_p2p.s")

# the game's words (i00), address -> code
GAME_CODE = {
    0x1004501A0: bytes.fromhex(                 # builder 1, up to `madd w20, w0, w8, w9`
        "167001b0d6823991c80240f908d163f908c540f9142141b968ca84b9e9cc8c52"
        "c9ccac72097d299b2afd7fd329fd62d329010a0b5801805235a1181beb0f0094"
        "880c8052097d8052a952091b1424081b"),
    0x100450680: bytes.fromhex(                 # builder 2, up to `mov x21, x0`
        "177001b0f7823991e80240f908d163f916c540f9da2241b91bc884b9bb0e0094"
        "f50300aa"),
    0x100A6019C: bytes.fromhex("b6bfe717"),     # selector start, tail call to the matchmaking (F)
    0x100A600D0: bytes.fromhex(                 # selector start, mode 24 test and E
        "9a3f01b05a833991480340f93f60007101060054004129919451f497"),
    0x100A60F10: bytes.fromhex(                 # screen mode properties (leaf)
        "080c80b9e9ca00f029011191287968b81f0500718d0100541f0900710419547a"
        "c00000541f41007101020054a9ca00f0205d45fd000800fd2920805209400079"
        "0b000014a80000341f050071e10000541f400079030000141f400079e8008052"
        "081400b90d0000141f4000791f450071290080522821c81a09e880524900a072"
        "0801090a0499407a800000541f6001391f880039c0035fd62800805208600139"
        "c0035fd6"),
    0x100A61030: bytes.fromhex(                 # ImGui selector setup, mode properties
        "681680b9e9ca00d029011191287968b81f050071ed0100541f09007100010054"
        "1f510071c00000541f41007101030054a9ca00d0205d45fd600e00fd29208052"
        "695200791f4500718902005409000014a80000341f050071a10100547f520079"
        "030000147f520079e8008052681e00b9280080526882013968c24039e003271e"
        "1f05007120020054300000147f5200791f450071e8feff54290080522821c81a"
        "09e880524900a0721f01096a20feff547f8201397faa003968c24039e003271e"
        "1f05007121040054883f019008613d91000140f9613640b902008052d1eef097"
        "f40300aa00c00c910c21d7970000221e88820d9189c20d910091400d2081404d"
        "88e20d910091404d28c700d00175c33d00dc216e00d4206e00d8307e486aa852"
        "0101271e0028211ea899995288d9a7720101271e2800805268e200390008211e"
        "7f4200b9604600bd606600bd0869a852"),
}
MODES = [16, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 18, 22, 23, 24, 25, 26, 27,
         28, 29, 20, 21, 19, 30]                # 0x1023bf440, i00
MODE_TABLE, D0_CONST = 0x1023BF440, 0x1023B7AB8
GAMEPTR, TRACK_ID, ENV, MATCH = 0x103251E60, 0x100029548, 0x100454188, 0x100450074
F_SITE = 0x100A6019C
B1_START, B1_END = 0x1004501A0, 0x1004501F0
B2_START, B2_END = 0x100450680, 0x1004506A4
E_START, E_END = 0x100A600D0, 0x100A600E8
C_FN, D_START, D_END = 0x100A60F10, 0x100A61030, 0x100A61178
STOP = 0x100AF0000
HEAP, STK = 0x50000000, 0x60000000
GAME, MID, MP, OMP, CFG = HEAP, HEAP + 0x8000, HEAP + 0x9000, HEAP + 0xA000, HEAP + 0xB000

for a, w in ((T.SITE_A, T.ORIG_A), (T.SITE_B, T.ORIG_B), (T.SITE_C, T.ORIG_C), (T.SITE_D, T.ORIG_D),
             (T.SITE_E, T.ORIG_E), (T.SITE_F, T.ORIG_F)):
    base = max(k for k in GAME_CODE if k <= a)
    assert GAME_CODE[base][a - base:a - base + 4] == w, hex(a)


def x(mu, i):
    return mu.reg_read(getattr(R, f"UC_ARM64_REG_X{i}"))


def setx(mu, i, v):
    mu.reg_write(getattr(R, f"UC_ARM64_REG_X{i}"), v & 0xFFFFFFFFFFFFFFFF)


def s32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


class M:
    """The game's code with the bytes of version v (0 original)."""

    def __init__(self, v, track=0, env=0):
        self.track, self.env, self.calls = track, env, []
        self.consume = False                     # the matchmaking stub plays a builder: marker -> laps
        self.seen = None
        mu = self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        pages = {a & ~0xFFF for a in (TRACK_ID, ENV, MODE_TABLE, D0_CONST, GAMEPTR, T.HOLDER, T.CAVE, STOP)}
        for a, code in GAME_CODE.items():
            pages |= {p & ~0xFFF for p in range(a, a + len(code) + 0x1000, 0x1000)}
        for p in sorted(pages):
            mu.mem_map(p, 0x1000)
        for a, code in GAME_CODE.items():
            mu.mem_write(a, code)
        img = T.image(v)
        for a, w in img.items():
            if a != T.CAVE:
                mu.mem_write(a, w)
        mu.mem_write(T.CAVE, img[T.CAVE])
        for a in (TRACK_ID, ENV, MATCH):
            mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
        mu.mem_write(MODE_TABLE, struct.pack("<31i", *MODES))
        mu.mem_write(D0_CONST, struct.pack("<ii", 5, 7))
        mu.mem_map(HEAP, 0x10000)
        mu.mem_map(STK - 0x10000, 0x10000)
        mu.mem_write(GAMEPTR, struct.pack("<Q", GAME))
        mu.mem_write(GAME + 0x47A0, struct.pack("<Q", MID))
        mu.mem_write(MID + 0x188, struct.pack("<Q", MP))
        mu.mem_write(T.HOLDER, struct.pack("<ii", 0x7777, 0x1234))       # "encrypted": the stub decodes
        mu.hook_add(UC_HOOK_CODE, self.hook)

    def hook(self, mu, addr, size, ud):
        if addr == TRACK_ID:
            assert x(mu, 0) == T.HOLDER, hex(x(mu, 0))
            self.calls.append("TRACK_ID")
            r = (self.track & 0xFFFFFFFF) | 0xBAD0000000000000                # junk high half
        elif addr == ENV:
            self.calls.append("ENV")
            r = self.env & 0xFFFFFFFF
        elif addr == MATCH:
            self.calls.append("MATCH")
            v = struct.unpack("<i", mu.mem_read(MP + 0x120, 4))[0]
            self.seen = (x(mu, 0), v)
            if self.consume:
                mu.mem_write(MP + 0x120, struct.pack("<i", v & 0xFF))
            r = 0x0DDBA11
        else:
            return
        for i in range(1, 18):
            setx(mu, i, 0x5A5A0000 + i)                                     # a call clobbers these
        setx(mu, 0, r)

    def regs(self, start):
        mu = self.mu
        for i in range(0, 30):
            setx(mu, i, 0xC0DE0000 + i)
        mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x200)
        setx(mu, 30, STOP)

    def snap(self):
        return {i: x(self.mu, i) for i in range(19, 30)} | {"sp": self.mu.reg_read(R.UC_ARM64_REG_SP)}

    def builder1(self, slot, leftover):
        mu = self.mu
        mu.mem_write(OMP + 0x4C8, struct.pack("<i", slot))
        mu.mem_write(MP + 0x120, struct.pack("<i", leftover))
        self.regs(B1_START)
        setx(mu, 19, OMP)
        self.calls = []
        mu.emu_start(B1_START, B1_END)
        return s32(x(mu, 20)), self.snap()

    def builder2(self, slot, leftover):
        mu = self.mu
        mu.mem_write(OMP + 0x4C8, struct.pack("<i", slot))
        mu.mem_write(MP + 0x120, struct.pack("<i", leftover))
        self.regs(B2_START)
        setx(mu, 19, OMP)
        setx(mu, 0, OMP)                         # mov x19, x0 at 0x10045067c
        self.calls = []
        mu.emu_start(B2_START, B2_END)
        return s32(x(mu, 26)), self.snap()

    def start_p2p(self, laps):
        mu = self.mu
        mu.mem_write(CFG + 0x10, struct.pack("<i", laps))
        self.regs(E_START)
        setx(mu, 0, CFG)
        setx(mu, 1, 0x18)
        mu.emu_start(E_START, E_END)
        assert mu.reg_read(R.UC_ARM64_REG_PC) == E_END
        assert x(mu, 0) == GAME + 0xA50 and x(mu, 8) == GAME, (hex(x(mu, 0)), hex(x(mu, 8)))
        return struct.unpack("<i", mu.mem_read(MP + 0x120, 4))[0], self.snap()

    def matchmaking(self, value):
        """F's site with x30 = STOP (the selector start's caller), x0 = omp."""
        mu = self.mu
        mu.mem_write(MP + 0x120, struct.pack("<i", value))
        self.regs(F_SITE)
        setx(mu, 0, OMP)
        setx(mu, 30, STOP)
        self.calls = []
        before = self.snap()
        mu.emu_start(F_SITE, STOP)
        assert mu.reg_read(R.UC_ARM64_REG_PC) == STOP and self.calls == ["MATCH"], self.calls
        assert x(mu, 0) == 0x0DDBA11, hex(x(mu, 0))
        assert self.snap() == before, "callee-saved registers or sp changed"
        return struct.unpack("<i", mu.mem_read(MP + 0x120, 4))[0]

    def screen_modes(self, index):
        mu = self.mu
        mu.mem_write(CFG, bytes(range(0x40, 0xA0)))
        mu.mem_write(CFG + 0xC, struct.pack("<i", index))
        self.regs(C_FN)
        setx(mu, 0, CFG)
        mu.emu_start(C_FN, STOP)
        assert mu.reg_read(R.UC_ARM64_REG_PC) == STOP
        return bytes(mu.mem_read(CFG, 0x60)), self.snap()

    def imgui_modes(self, index):
        mu = self.mu
        mu.mem_write(CFG, bytes(range(0x40, 0xB0)))
        mu.mem_write(CFG + 0x14, struct.pack("<i", index))
        mu.mem_write(CFG + 0x30, b"\0")          # skip the car-stat block after the modes
        self.regs(D_START)
        setx(mu, 19, CFG)
        mu.emu_start(D_START, D_END)
        assert mu.reg_read(R.UC_ARM64_REG_PC) == D_END
        return bytes(mu.mem_read(CFG, 0x70)), self.snap()


def key(track, laps, env=0):
    return s32(-1000 + env * 100 - (track * 4096 + (laps & 0xFF) * 16))


def tool_checks():
    want = {1: "selector-p2p", 2: "selector-p2p@v2", 3: "selector-p2p@v3"}
    d = u.round_trip(T, u.args(version=None), want[3])
    orig = bytes(d)
    for v in (1, 2):
        c.patch(T, d, ["selector-p2p"], u.args(version=v))
        assert c.contents(T, d) == want[v]
        changed = [i for i in range(len(orig)) if orig[i] != d[i]]
        code = {1: T.CODE_V1, 2: T.CODE_V2}[v]
        sites = (T.SITE_A, T.SITE_B) if v == 1 else (T.SITE_A, T.SITE_B, T.SITE_C, T.SITE_D, T.SITE_E)
        assert all(c.off(T.CAVE) <= i < c.off(T.CAVE) + len(code)
                   or any(c.off(s) <= i < c.off(s) + 4 for s in sites) for i in changed), v
        c.patch(T, d, ["selector-p2p"], u.args(version=3))
        d3 = c.fake([T])
        c.patch(T, d3, ["selector-p2p"], u.args(version=3))
        assert bytes(d) == bytes(d3), f"v{v} -> v3 is not v3"
        c.patch(T, d, ["selector-p2p"], u.args(version=v), restore=True)
        assert bytes(d) == orig
    u.foreign(T)
    for v, site in ((3, T.SITE_F), (3, T.SITE_C), (3, T.CAVE + 0x100), (2, T.SITE_C), (2, T.CAVE + 0x40)):
        d = c.fake([T])                                        # half-patched files are refused
        c.patch(T, d, ["selector-p2p"], u.args(version=v))
        c.put(d, site, T.ORIGINAL.get(site, bytes(4))[:4])
        assert c.contents(T, d) is None, (v, hex(site))
        u.refuses(lambda: c.patch(T, d, ["selector-p2p"], u.args(version=3)), "half-patched")
    # the hooks reach the right cave labels
    for v, hooks in ((3, ((T.SITE_A, T.A3, 0x94), (T.SITE_B, T.B3, 0x94), (T.SITE_C, T.C3, 0x14),
                          (T.SITE_D, T.D3, 0x14), (T.SITE_E, T.E3, 0x94), (T.SITE_F, T.F3, 0x14))),
                     (2, ((T.SITE_A, T.A2, 0x94), (T.SITE_B, T.B2, 0x94), (T.SITE_C, T.C2, 0x14),
                          (T.SITE_D, T.D2, 0x14), (T.SITE_E, T.E2, 0x94)))):
        for at, to, op in hooks:
            w = struct.unpack("<I", T.image(v)[at])[0]
            off = (w & 0x3FFFFFF) - (1 << 26 if w & 0x2000000 else 0)
            assert w >> 24 & 0xFC == op and at + 4 * off == to, (v, hex(at))
    # the code is what the asm file builds
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        tmp = tempfile.mkdtemp()
        syms = {"p2p_a": T.A3, "p2p_b": T.B3, "p2p_c": T.C3, "p2p_d": T.D3, "p2p_e": T.E3, "p2p_f": T.F3}
        for v, code in ((3, T.CODE_V3), (2, T.CODE_V2), (1, T.CODE_V1)):
            o, e, b = (os.path.join(tmp, f"p{v}.{s}") for s in ("o", "elf", "bin"))
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM, "-o", o]
                           + (["--defsym", f"V{v}=1"] if v < 3 else []), check=True)
            subprocess.run([tools[1], "--no-relax", "-Ttext=0x102b52a00", f"--defsym=HOLDER={T.HOLDER:#x}",
                            f"--defsym=TRACK_ID={T.TRACK_ID:#x}", "--defsym=C_BACK=0x100a60f7c",
                            "--defsym=D_BACK=0x100a610c0", f"--defsym=GAMEPTR={T.GAMEPTR:#x}",
                            f"--defsym=MATCH={T.MATCH:#x}", "-e", "p2p_a", "-o", e, o], check=True)
            subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, b], check=True)
            assert open(b, "rb").read() == code, f"v{v}: embedded code differs from the asm file"
            if v == 3:
                nm = shutil.which("llvm-nm")
                if nm:
                    out = subprocess.run([nm, e], check=True, capture_output=True, text=True).stdout
                    got = {ln.split()[2]: int(ln.split()[0], 16) for ln in out.splitlines()
                           if ln.split()[-1].startswith("p2p_")}
                    assert got == syms, got
        shutil.rmtree(tmp)
    else:
        print("  (llvm-mc / ld.lld not found: asm rebuild not checked)")


def builder_checks():
    for track in (0, 1, 37, 300):
        for env in (0, 1, 3):
            m0, m1, m2 = M(0, track, env), M(1, track, env), M(2, track, env)
            # OMP races: the original event, no track asked
            for slot in (0, 1, 5, 9, 12, 2147483647):
                for leftover in (0, 7, -5):
                    e0, s0 = m0.builder1(slot, leftover)
                    for m in (m1, m2):
                        e, s = m.builder1(slot, leftover)
                        assert (e, s) == (e0, s0) and "TRACK_ID" not in m.calls, (slot, leftover)
                    want = s32((slot % 10) * 1000 + env * 100 + leftover)
                    assert e0 == want, (e0, want)
                    e0, s0 = m0.builder2(slot, leftover)
                    for m in (m1, m2):
                        assert m.builder2(slot, leftover) == (e0, s0) and "TRACK_ID" not in m.calls
                        assert s32(x(m.mu, 27)) == slot and s32(x(m.mu, 21)) == env
            # the selector: slot -1
            for slot in (-1, -7):
                for laps in (1, 3, 99, 0x1FF, -1717590329):
                    e0, s0 = m0.builder1(slot, laps)
                    base = (slot - int(slot / 10) * 10) * 1000 + env * 100
                    assert e0 == s32(base + laps)
                    e1, s1 = m1.builder1(slot, laps)
                    e2, s2 = m2.builder1(slot, laps)
                    assert e1 == s32(base - 1024 * track), (e1, track)
                    assert e2 == s32(base - 4096 * track - 16 * (laps & 0xFF)), (e2, track, laps)
                    for s in (s1, s2):
                        assert {k: v for k, v in s.items() if k != 20} == {k: v for k, v in s0.items() if k != 20}
                    b0, t0 = m0.builder2(slot, laps)
                    b1, t1 = m1.builder2(slot, laps)
                    b2, t2 = m2.builder2(slot, laps)
                    assert b0 == s32(laps) and b1 == s32(-1024 * track)
                    assert b2 == s32(-4096 * track - 16 * (laps & 0xFF))
                    for t, m in ((t1, m1), (t2, m2)):
                        assert {k: v for k, v in t.items() if k != 26} == {k: v for k, v in t0.items() if k != 26}
                        assert s32(x(m.mu, 27)) == slot, "x0 not put back before 0x100450698"


def v3_builder_checks():
    for track in (0, 1, 37, 300):
        for env in (0, 1, 3):
            m0, m3 = M(0, track, env), M(3, track, env)
            # without the marker: the original, whatever the slot
            for slot in (-1, -7, 0, 1, 5, 9, 12, 2147483647):
                for leftover in (0, 7, -5, 3, 24, -29, -976, 8191124, -1717589329, 0x5E1D00FF,
                                 0x5E1F0001, 0x5E1E0000 - 1):
                    leftover = s32(leftover)
                    want = m0.builder1(slot, leftover)
                    assert m3.builder1(slot, leftover) == want and "TRACK_ID" not in m3.calls, (slot, leftover)
                    assert struct.unpack("<i", m3.mu.mem_read(MP + 0x120, 4))[0] == leftover
                    want = m0.builder2(slot, leftover)
                    assert m3.builder2(slot, leftover) == want and "TRACK_ID" not in m3.calls, (slot, leftover)
            # with the marker: the selector event, whatever the slot
            for slot in (-1, -7, 0, 1, 5, 6, 9, 2147483647):
                for laps in (1, 3, 99, 0xFF):
                    mark = s32(T.MARK | laps)
                    _, r0 = m0.builder1(-1, 0)                    # the original's slot -1 run
                    e, r = m3.builder1(slot, mark)
                    assert e == key(track, laps, env), (e, track, laps, env, slot)
                    assert "TRACK_ID" in m3.calls
                    assert struct.unpack("<i", m3.mu.mem_read(MP + 0x120, 4))[0] == laps, "marker not off"
                    assert x(m3.mu, 21) == x(m0.mu, 21), "builder 1 slot % 10 not the slot -1 one"
                    assert {k: v for k, v in r.items() if k != 20} == {k: v for k, v in r0.items() if k != 20}
                    _, t0 = m0.builder2(-1, 0)
                    e, t = m3.builder2(slot, mark)
                    assert e == s32(-4096 * track - 16 * laps), (e, track, laps)
                    assert struct.unpack("<i", m3.mu.mem_read(MP + 0x120, 4))[0] == laps
                    assert s32(x(m3.mu, 27)) == -1 and s32(x(m3.mu, 21)) == env
                    assert {k: v for k, v in t.items() if k != 26} == {k: v for k, v in t0.items() if k != 26}


def f_checks():
    for laps in (1, 3, 42, 99):
        for consume in (False, True):
            m = M(3, track=26)
            m.consume = consume
            after = m.matchmaking(laps)
            assert m.seen == (OMP, s32(T.MARK | laps)), m.seen
            assert after == laps, (after, laps)
            # what the builder gets inside the call: the selector event, whatever slot is left
            e, _ = m.builder1(5, m.seen[1])
            assert e == key(26, laps), e
        for v in (0, 1, 2):
            m = M(v)
            assert m.matchmaking(laps) == laps and m.seen == (OMP, laps), (v, m.seen)
    m = M(3)
    m.mu.mem_write(MID + 0x188, bytes(8))                                   # no mp: nothing written
    m.matchmaking(7)
    assert m.seen[0] == OMP


def start_checks():
    for laps in (1, 3, 42, 99):
        m0, m1, m2, m3 = M(0, track=12), M(1, track=12), M(2, track=12), M(3, track=12)
        for m in (m0, m1, m2, m3):
            m.mu.mem_write(MP + 0x120, struct.pack("<i", -1717590329))     # a leftover
        r0, s0 = m0.start_p2p(laps)
        r1, s1 = m1.start_p2p(laps)
        r2, s2 = m2.start_p2p(laps)
        r3, s3 = m3.start_p2p(laps)
        assert r0 == r1 == -1717590329 and r2 == r3 == laps and s0 == s1 == s2 == s3
        # then the join: builder 1 reads those laps
        e, _ = m2.builder1(-1, struct.unpack("<i", m2.mu.mem_read(MP + 0x120, 4))[0])
        assert e == key(12, laps), (e, key(12, laps))
    for v in (2, 3):
        m = M(v)
        m.mu.mem_write(MID + 0x188, bytes(8))                               # no mp: nothing written
        m.start_p2p(5)


def mode_checks():
    for i, mode in enumerate(MODES):
        o, so = M(0).screen_modes(i)
        p1, s1 = M(1).screen_modes(i)
        p2, s2 = M(2).screen_modes(i)
        assert M(3).screen_modes(i) == (p2, s2), i
        assert p1 == o and s1 == so == s2, i
        want = bytearray(o)
        if mode == 24:
            assert o[0x20] == 0 and o[0x21] == 0
            want[0x20] = 1
        assert p2 == bytes(want), (i, mode, o.hex(), p2.hex())
        o, so = M(0).imgui_modes(i)
        p1, s1 = M(1).imgui_modes(i)
        p2, s2 = M(2).imgui_modes(i)
        assert M(3).imgui_modes(i) == (p2, s2), i
        assert p1 == o and s1 == so and s2 == so, i
        want = bytearray(o)
        if mode == 24:
            assert o[0x28] == 0 and o[0x29] == 0
            want[0x28] = 1
        assert p2 == bytes(want), (i, mode)
    on = [MODES[i] for i in range(31) if M(2).screen_modes(i)[0][0x20] == 1]
    assert 24 in on, on


def key_checks():
    ks = sorted(key(t, n) for t in range(301) for n in range(1, 100))
    assert len(set(ks)) == len(ks) and min(b - a for a, b in zip(ks, ks[1:])) >= 16
    assert max(ks) < -1000


def main():
    tool_checks()
    builder_checks()
    v3_builder_checks()
    f_checks()
    start_checks()
    mode_checks()
    key_checks()
    print("rr3_ios_selector_p2p_test: all checks passed")


main()
