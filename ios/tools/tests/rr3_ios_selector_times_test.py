#!/usr/bin/env python3
"""Runs the iOS port of rr3_selector_times.py v3 (rr3_ios_selector_times.s,
linked for 0x102b50010, its v3 block for 0x102b50410) in an arm64 emulator
(unicorn), with the game functions and libc calls replaced by small Python
versions. The game's own code at the hook (0x100a60b04..0x100a60b28, read
from the i00 file) runs (9 words, written below) with the hook word, so
the call reaches START with the caller's lr. No game file needed.

Checks (the cases of tools/tests/rr3_selector_times_test.py, plus iOS ones):
- no file: first race on a track and car gets the game's "never raced"
  record (+0..+0x17 = -1, bCompleted 0, bPreviouslyCompleted 1);
- an entry written by v2 with 0 bests gets -1 when loaded; an entry with a
  time keeps it (v3);
- the leaderboard gate (v3): the game's own row-setup tail
  0x100254f00..0x100254f74 (i00 words below) runs with the hook word at
  0x100254f0c: event 18130 returns from the row setup without calling
  0x1003e8860, the forced store 0x100ab6074 or the reset 0x100ab5ff4; any
  other event calls 0x1003e8860 (same x0, w1) and goes on as the original
  (1: return; 0 and rank >= 0: store; 0, rank < 0: reset); the original
  word with event 18130 reaches the reset (the bug v3 fixes);
- the record left by a race is kept under its track and car and comes back
  when that track and car is picked again, also after other races;
- a second car on the same track has its own entry (issue #106: the third
  argument, the player skill, is the same for every car);
- a "restart" (new emulator, game memory gone): the file brings the
  records back; the file is Android's format (`rr3_selector_times.py list`
  reads it; header and entry bytes checked);
- a version 1 file is not read; event 18130 with no record yet; another
  event: nothing done; no current car (-1, past the list end, null
  instance): no swap, file unchanged; malloc failure: no swap; a full file
  (1024 entries): the old record is dropped, the new one still swaps in;
- START gets x0/x1 and the whole 64-bit x2, and returns to 0x100a60b28;
  callee-saved x19..x29, sp are back; no file left open; x18 never written;
- snprintf gets 256, "%s/race_selector_times.dat" and the Documents path
  as its variadic argument at [sp] (Apple arm64).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_selector_times_test.py (needs unicorn)
"""
import os
import struct
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..", "..", "..")
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_selector_times as A  # noqa: E402  (Android tool: list_file)
import rr3_ios_selector_times as T  # noqa: E402
from rr3_ios_common import BASE  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

CODE = T.CODE_V3
CAVE = 0x102B50010
SITE, CALLER, AFTER = 0x100A60B24, 0x100A60B04, 0x100A60B28
HOOK = 0x9483BD3B                             # bl 0x102b50010 at 0x100a60b24
GAMEPTR = 0x103251E60
STUBS = dict(START=0x100628228, TRACK_ID=0x100029548, RECMGR=0x10075C75C, REC_LOOKUP=0x100AB75E8,
             DOC_DIR=0x1005E0884, SNPRINTF=0x102272EAC, FOPEN=0x1022717E4, FWRITE=0x1022718B0,
             FREAD=0x102271820, FCLOSE=0x102271778, MALLOC=0x102272588, FREE=0x10227182C,
             SKILLMGR=0x10075C89C, SKILL=0x100641960)
BY = {v: k for k, v in STUBS.items()}
DIR = tempfile.mkdtemp()                      # no trailing '/', like the iOS getter
F = DIR + "/race_selector_times.dat"
GAME, EV, HEAP, STK, DOCS = 0x50000000, 0x60000000, 0x70000000, 0x80000000, 0x61000000
REC = EV + 0x800                              # event 18130's record (node+0x28)
SKILLV = 0xABCD000000000032                   # 64-bit x2: high half must reach START
CARS = [6, 382, 1]                            # garage index -> car id
# the game's code at 0x100a60b04..0x100a60b28 (i00): ldr x21,[x26] ; add x0,x21,#0x478 ;
# bl 0x10075c89c ; bl 0x100641960 ; mov x2,x0 ; add x8,x21,#0x12,lsl #12 ; add x0,x8,#0x30 ;
# mov x1,x19 ; bl 0x100628228 (START)
ORIG = bytes.fromhex("550340f9a0e2119164eff3979483ef97e20300aaa84a409100c10091e10313aac11def97")
assert ORIG[-4:] == bytes.fromhex("c11def97"), ORIG[-4:].hex()      # bl 0x100628228


def x(mu, i):
    return mu.reg_read(getattr(R, f"UC_ARM64_REG_X{i}"))


class Game:
    """One run of the game (a new one = a restart: memory gone, file kept)."""

    def __init__(self):
        mu = self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        for page in sorted({a & ~0xFFF for a in STUBS.values()} | {CALLER & ~0xFFF, GAMEPTR & ~0xFFF}):
            mu.mem_map(page, 0x1000)
        mu.mem_map(CAVE & ~0xFFF, 0x1000)
        mu.mem_write(CAVE, CODE)
        mu.mem_write(T.EXT, T.EXT_V3)             # v3: fix, sel_gate (same page)
        for a in STUBS.values():
            mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
        mu.mem_write(CALLER, ORIG[:-4] + struct.pack("<I", HOOK))
        mu.mem_map(GAME, 0x20000)
        mu.mem_write(GAMEPTR, struct.pack("<Q", GAME))
        for m in (EV, HEAP, DOCS):
            mu.mem_map(m, 0x40000 if m == HEAP else 0x1000)
        mu.mem_map(STK - 0x10000, 0x10000)
        mu.mem_write(DOCS, DIR.encode() + b"\0")
        garage = GAME + 0x10000
        for i, c in enumerate(CARS):
            inst = GAME + 0x18000 + 0x100 * i
            mu.mem_write(garage + 24 * i, struct.pack("<Q", inst))
            mu.mem_write(inst + 0x40, struct.pack("<i", c))
        mu.mem_write(GAME + 0xAE8, struct.pack("<QQ", garage, garage + 24 * len(CARS)))
        self.files, self.calls = {}, []
        self.rec_exists, self.malloc_fails = True, False
        mu.hook_add(UC_HOOK_CODE, self.hook)

    def rstr(self, a):
        b = b""
        while (c := bytes(self.mu.mem_read(a, 1))) != b"\0":
            b += c
            a += 1
        return b.decode()

    def hook(self, mu, addr, size, u):
        n = BY.get(addr)
        if not n:
            return
        a = [x(mu, i) for i in range(4)]
        self.calls.append(n)
        r = 0
        if n == "SKILLMGR":
            assert a[0] == GAME + 0x478
            r = 0x1234
        elif n == "SKILL":
            r = SKILLV
        elif n == "TRACK_ID":
            assert a[0] == EV + 8
            r = struct.unpack("<I", mu.mem_read(a[0], 4))[0] | 0xFFFF_FFFF_0000_0000  # junk high half
        elif n == "RECMGR":
            assert a[0] == GAME + 0x478
            r = 0x4321
        elif n == "REC_LOOKUP":
            assert a[0] == 0x4321 and a[1] == EV
            assert struct.unpack("<i", mu.mem_read(a[1], 4))[0] == 18130
            r = REC if self.rec_exists else 0
        elif n == "MALLOC":
            assert a[0] == 32 + 1024 * 64
            r = 0 if self.malloc_fails else HEAP
        elif n == "DOC_DIR":
            r = DOCS
        elif n == "SNPRINTF":                 # Apple arm64: the variadic argument is at [sp]
            sp = mu.reg_read(R.UC_ARM64_REG_SP)
            assert a[1] == 256 and self.rstr(a[2]) == "%s/race_selector_times.dat", self.rstr(a[2])
            doc = struct.unpack("<Q", mu.mem_read(sp, 8))[0]
            assert doc == DOCS, hex(doc)
            s = self.rstr(doc) + "/race_selector_times.dat"
            mu.mem_write(a[0], s.encode() + b"\0")
            r = len(s)
        elif n == "FOPEN":
            p, m = self.rstr(a[0]), self.rstr(a[1])
            assert p == F and m in ("rb", "wb"), (p, m)
            if m == "rb" and not os.path.exists(p):
                r = 0
            else:
                h = len(self.files) + 1
                self.files[h] = open(p, m)
                r = h
        elif n == "FREAD":
            d = self.files[a[3]].read(a[1] * a[2])
            mu.mem_write(a[0], d)
            r = len(d)
        elif n == "FWRITE":
            self.files[a[3]].write(bytes(mu.mem_read(a[0], a[1] * a[2])))
            r = a[2]
        elif n == "FCLOSE":
            self.files.pop(a[0]).close()
        elif n == "FREE":
            assert a[0] == HEAP
        elif n == "START":
            self.started = (a[0], a[1], a[2], x(mu, 30))
            return                            # its `ret` goes back to the caller
        mu.reg_write(R.UC_ARM64_REG_X0, r)

    def race(self, track, car, index=None, event=18130):
        mu = self.mu
        if index is None:
            index = CARS.index(car)
        mu.mem_write(GAME + 0xCD8, struct.pack("<i", index))
        mu.mem_write(EV, struct.pack("<i", event))
        mu.mem_write(EV + 8, struct.pack("<i", track))
        mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
        mu.reg_write(R.UC_ARM64_REG_X30, 0xDEAD0000)
        for i in range(18, 30):
            mu.reg_write(getattr(R, f"UC_ARM64_REG_X{i}"), 0x1000 + i)
        mu.reg_write(R.UC_ARM64_REG_X19, EV)      # the caller's event
        mu.reg_write(R.UC_ARM64_REG_X26, GAMEPTR)  # adrp x26 ; add #0xe60
        self.started, self.calls = None, []
        mu.emu_start(CALLER, AFTER)
        assert mu.reg_read(R.UC_ARM64_REG_PC) == AFTER
        assert self.started == (GAME + 0x12030, EV, SKILLV, AFTER), [hex(v) for v in self.started]
        want = {19: EV, 21: GAME, 26: GAMEPTR}    # x21 = game: the caller's own `ldr x21,[x26]`
        for i in range(18, 30):
            assert x(mu, i) == want.get(i, 0x1000 + i), f"x{i} = {x(mu, i):#x}"
        assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100, "sp"
        assert not self.files, "file left open"
        return self

    def best(self):
        return struct.unpack("<i", self.mu.mem_read(REC + 8, 4))[0]

    def setbest(self, v):
        self.mu.mem_write(REC + 8, struct.pack("<i", v))
        self.mu.mem_write(REC + 0x31, b"\1\0")

    def record(self):
        return bytes(self.mu.mem_read(REC, 56))


def entries():
    d = open(F, "rb").read()
    magic, ver, n, t, c = struct.unpack_from("<4sIIii", d)
    assert magic == b"RRST" and ver == 2 and d[20:32] == bytes(12) and len(d) == 32 + 64 * n
    return (t, c), {struct.unpack_from("<ii", d, 32 + 64 * i): d[40 + 64 * i:96 + 64 * i] for i in range(n)}


def main():
    # a version 1 file (keyed by skill) is not read
    open(F, "wb").write(struct.pack("<4sIIii12x", b"RRST", 1, 1, 5, 50) + struct.pack("<ii", 5, 50)
                        + struct.pack("<14i", 0, -1, 12345, *[0] * 11))
    g = Game()
    g.setbest(55555)
    assert g.race(5, 6).best() == -1                  # first race of (5, car 6): never raced
    rec = g.record()
    assert rec[0:0x18] == b"\xff" * 0x18 and rec[0x31:0x33] == b"\0\1"
    cur, e = entries()
    assert cur == (5, 6) and e == {}, (cur, e)        # the v1 file's entry is gone
    g.setbest(60000)
    assert g.race(7, 6).best() == -1
    g.setbest(90000)
    assert g.race(5, 6).best() == 60000
    assert g.race(5, 382).best() == -1                # other car, same track, same skill (#106)
    g.setbest(45000)
    assert g.race(5, 6).best() == 60000
    assert g.race(5, 382).best() == 45000
    g.setbest(70000)
    assert g.race(7, 6).best() == 90000
    cur, e = entries()
    assert cur == (7, 6) and set(e) == {(5, 6), (7, 6), (5, 382)}, (cur, e)
    assert struct.unpack_from("<i", e[(5, 382)], 8)[0] == 70000   # left by the last (5, 382) race
    assert struct.unpack_from("<i", e[(5, 6)], 8)[0] == 60000
    A.list_file(F)                                    # the Android tool reads the iOS file

    # no current car / not the selector event / malloc failure: no swap, file unchanged
    before = open(F, "rb").read()
    g.setbest(11111)
    for kw in (dict(index=-1), dict(index=len(CARS)), dict(event=18131)):
        assert g.race(5, 6, **kw).best() == 11111 and open(F, "rb").read() == before, kw
    assert "MALLOC" not in g.calls
    inst1 = struct.unpack("<Q", g.mu.mem_read(GAME + 0x10000 + 24, 8))[0]
    g.mu.mem_write(GAME + 0x10000 + 24, bytes(8))     # null car instance
    assert g.race(5, 382).best() == 11111 and open(F, "rb").read() == before
    g.mu.mem_write(GAME + 0x10000 + 24, struct.pack("<Q", inst1))
    g.malloc_fails = True
    assert g.race(5, 6).best() == 11111 and open(F, "rb").read() == before
    assert "FOPEN" not in g.calls and g.calls[-1] == "START"
    g.malloc_fails = False

    # restart: the game's save holds only the last record ((7, car 6), now 80000)
    g = Game()
    g.setbest(80000)
    assert g.race(5, 382).best() == 70000             # from the file
    g.setbest(44000)
    assert g.race(7, 6).best() == 80000
    assert g.race(5, 382).best() == 44000

    # no record yet in event 18130: nothing kept, the new key's record not written
    g.rec_exists = False
    g.race(9, 6)
    cur, e = entries()
    assert cur == (9, 6) and len(e) == 3

    # a full file (1024 entries): the old record is not kept, the new one still swaps in
    g.rec_exists = True
    body = b"".join(struct.pack("<ii", 1000 + i, 1) + struct.pack("<14i", 0, 0, 1000 + i, *[0] * 11)
                    for i in range(1024))
    open(F, "wb").write(struct.pack("<4sIIii12x", b"RRST", 2, 1024, 3, 3) + body)
    g.setbest(1)
    assert g.race(1500, 1).best() == 1500
    cur, e = entries()
    assert cur == (1500, 1) and len(e) == 1024 and (3, 3) not in e
    # a short (truncated) file is not read: starts empty
    open(F, "wb").write(open(F, "rb").read()[:32 + 64 * 10])
    assert g.race(1500, 1).best() == -1

    # a v2 file: (11, car 6) never raced under v2 (bests 0), (12, car 6) with a time
    def entry(t, c, words):
        return struct.pack("<ii14i", t, c, *words)
    open(F, "wb").write(struct.pack("<4sIIii12x", b"RRST", 2, 2, -1, -1)
                        + entry(11, 6, [0, -1, 0, 0, 0, -1, 2, 7469, 1, 0, 0, 0, 0, 0])
                        + entry(12, 6, [3, -1, 33333, 0, 40000, -1, 2, 7469, 1, 0, 0, 0, 0, 0]))
    g = Game()
    rec6 = lambda: list(struct.unpack("<6i", g.mu.mem_read(REC, 24)))   # noqa: E731
    g.race(11, 6)
    assert rec6() == [-1] * 6 and struct.unpack("<i", g.mu.mem_read(REC + 0x18, 4))[0] == 2
    g.race(12, 6)
    assert rec6() == [3, -1, 33333, -1, 40000, -1], rec6()
    gate()
    print("rr3_ios_selector_times_test: all checks passed")


# The game's code at 0x100254f00..0x100254f74 (i00), the end of the leaderboard row
# setup 0x100254e04 (= Android 0xda2954): mov x20,x0 ; bl 0x1003e7edc ; ldr w1,[x21] ;
# bl 0x1003e8860 (the hook) ; tbz w0,#0 ; epilogue/ret ; rank [x19+0x3d8] >= 0 -> b
# 0x100ab6074 (store) ; else bl 0x1001447d0 ; cbz -> ret ; b 0x100ab5ff4 (reset).
ROW, ROW_HOOK, ROW_END = 0x100254F00, 0x100254F0C, 0x100254F74
ROW_CODE = bytes.fromhex(
    "f40300aaf64b0694a10240b9554e0694a0000036fd7b42a9f44f41a9f657c3a8c0035fd668da43b96801f837"
    "634a44b9e00314aa01008052020080520400805225008052fd7b42a9f44f41a9f657c3a8498421141fbefb97"
    "e0fdff34e00314aa01008052fd7b42a9f44f41a9f657c3a821842114")
assert ROW_CODE[0xC:0x10] == T.ORIGINAL[T.GATE_SITE]
ROW_STUBS = dict(QUEUE=0x1003E7EDC, LB_PENDING=0x1003E8860, STORE=0x100AB6074, RESET=0x100AB5FF4,
                 CD8578=0x1001447D0)


def gate():
    """The row setup's end with the v3 hook (and once with the original word)."""
    assert T.GATE_SITE == ROW_HOOK and T.image(3)[ROW_HOOK] == T.bl(ROW_HOOK, T.SEL_GATE)
    by = {v: k for k, v in ROW_STUBS.items()}
    THIS, EVT, RECA, QUEUE, RET = 0x50000000, 0x50010000, 0x50020000, 0xBBBB0, 0x50030000

    def run(event, hook=True, pending=0, rank=-1, cd=1):
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        for page in sorted({a & ~0xFFF for a in ROW_STUBS.values()} | {ROW & ~0xFFF, CAVE & ~0xFFF}):
            mu.mem_map(page, 0x1000)
        mu.mem_write(CAVE, CODE)
        mu.mem_write(T.EXT, T.EXT_V3)             # v3: fix, sel_gate (same page)
        for a in ROW_STUBS.values():
            mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
        code = ROW_CODE if not hook else ROW_CODE[:0xC] + T.image(3)[ROW_HOOK] + ROW_CODE[0x10:]
        mu.mem_write(ROW, code)
        for m in (THIS, EVT, RECA, RET, STK - 0x10000):
            mu.mem_map(m, 0x10000)
        mu.mem_write(EVT, struct.pack("<i", event))
        mu.mem_write(THIS + 0x3D8, struct.pack("<i", rank))
        mu.mem_write(THIS + 0x448, struct.pack("<i", 77777))
        rec = b"\x11" * 56
        mu.mem_write(RECA, rec)
        sp = STK - 0x200
        # the row setup's frame: x22,x21 at [sp], x20,x19 at +0x10, x29,x30 at +0x20
        mu.mem_write(sp, struct.pack("<6Q", 0x22, 0x21, 0x20, 0x19, 0x29, RET))
        mu.reg_write(R.UC_ARM64_REG_SP, sp)
        mu.reg_write(R.UC_ARM64_REG_X0, RECA)
        mu.reg_write(R.UC_ARM64_REG_X19, THIS)
        mu.reg_write(R.UC_ARM64_REG_X21, EVT)
        calls = []

        def hk(mu, addr, size, u):
            n = by.get(addr)
            if not n:
                return
            a = [x(mu, i) for i in range(6)]
            calls.append(n)
            if n == "QUEUE":
                mu.reg_write(R.UC_ARM64_REG_X0, QUEUE)
            elif n == "LB_PENDING":
                assert a[0] == QUEUE and a[1] & 0xFFFFFFFF == event, [hex(v) for v in a]
                assert x(mu, 30) == ROW_HOOK + 4      # a tail call: returns to the row setup
                mu.reg_write(R.UC_ARM64_REG_X0, pending)
            elif n == "STORE":
                assert a[0] == RECA and a[1] == a[2] == a[4] == 0 and a[3] == 77777 and a[5] == 1
                assert x(mu, 30) == RET
            elif n == "RESET":
                assert a[0] == RECA and a[1] == 0 and x(mu, 30) == RET
            elif n == "CD8578":
                mu.reg_write(R.UC_ARM64_REG_X0, cd)
        mu.hook_add(UC_HOOK_CODE, hk)
        mu.emu_start(ROW, RET)
        assert mu.reg_read(R.UC_ARM64_REG_PC) == RET
        assert mu.reg_read(R.UC_ARM64_REG_SP) == sp + 0x30
        assert (x(mu, 19), x(mu, 20), x(mu, 21), x(mu, 22), x(mu, 29)) == (0x19, 0x20, 0x21, 0x22, 0x29)
        assert bytes(mu.mem_read(RECA, 56)) == rec   # the stubs don't write it
        return calls, x(mu, 0) & 0xFFFFFFFF

    # 18130: no sync at all, whatever the rank
    for rank in (-1, 3):
        calls, w0 = run(18130, rank=rank)
        assert calls == ["QUEUE"] and w0 == 1, (calls, w0)
    # other events: as the original
    assert run(4321, pending=1)[0] == ["QUEUE", "LB_PENDING"]
    assert run(4321, rank=3)[0] == ["QUEUE", "LB_PENDING", "STORE"]
    assert run(4321)[0] == ["QUEUE", "LB_PENDING", "CD8578", "RESET"]
    assert run(4321, cd=0)[0] == ["QUEUE", "LB_PENDING", "CD8578"]
    for kw in (dict(pending=1), dict(rank=3), dict(), dict(cd=0)):
        assert run(4321, **kw)[0] == run(4321, hook=False, **kw)[0], kw
    # without the gate, 18130 (no server row, rank -1) reaches the reset: the bug v3 fixes
    assert run(18130, hook=False)[0] == ["QUEUE", "LB_PENDING", "CD8578", "RESET"]


main()
