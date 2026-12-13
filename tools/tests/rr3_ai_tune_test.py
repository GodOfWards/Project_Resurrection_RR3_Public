#!/usr/bin/env python3
"""Checks tools/rr3_ai_tune.py on the develified library (#1549, phase A):
- develified reads as develified, `contents()` gives '';
- each part alone changes only its own words; the default parts give
  `ai-tune=a1:0.8+menu+a2+a3:1.5+a4+a5:4+a6:1+a7:0.05`; option values are
  read back by `check`; values that can't be written are refused;
- `--restore` gives the develified bytes back exactly;
- in an emulator (unicorn):
  - a1: the AI block gives E + (1 - E) x skill/100 (float32, exactly 1.0
    at skill 100) for E 0.70 / 0.80 / 0.90, skill 0..120;
  - a1: the player's brake-assist path (0xbd410c) still gives develified's
    0.5 + 0.5 x s0/100, bit for bit, through the cave, and lands on 0xbd4184;
  - a4: blocked -> 2 (lift) unless the decision was 1 or the car is
    reversing out of a stuck spot (state 1): then 1; not blocked: unchanged;
    develified gives 1 whenever blocked;
  - a5: the step is 2 x k / divisor; a7: the two shares add up to 1.0.

Usage: python3 tools/tests/rr3_ai_tune_test.py (needs unicorn)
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

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn import arm64_const as A

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_ai_tune as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_ai_tune.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
DATA, STACK = 0x40000000, 0x41000000
fails = []


def ok(cond, what):
    print(("ok: " if cond else "FAIL: ") + what)
    if not cond:
        fails.append(what)


def run_tool(*args):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)


def patched(dev, tmp, name, *args):
    out = os.path.join(tmp, name)
    r = run_tool("patch", DEVELIFIED, out, *args)
    if r.returncode:
        return None, r
    return T.load(out), r


def diff_words(a, b):
    return {i for i in range(0, min(len(a), len(b)), 4) if a[i:i + 4] != b[i:i + 4]}


def emu(lib):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    size = (len(lib) + 0xFFFF) & ~0xFFFF
    mu.mem_map(0, size)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(DATA, 0x10000)
    mu.mem_map(STACK, 0x10000)
    mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0x8000)
    mu.reg_write(A.UC_ARM64_REG_CPACR_EL1, 0x300000)   # FP/SIMD on
    return mu


def s_reg(mu, n, v=None):
    reg = getattr(A, f"UC_ARM64_REG_S{n}")
    if v is None:
        return struct.unpack("<I", struct.pack("<I", mu.reg_read(reg) & 0xFFFFFFFF))[0]
    mu.reg_write(reg, struct.unpack("<I", struct.pack("<f", v))[0])


def main():
    dev = T.load(DEVELIFIED)
    ok(T.state(dev).startswith("develified") and T.contents(dev) == "", "develified reads as develified, contents ''")

    with tempfile.TemporaryDirectory() as tmp:
        # each part alone: only its own words change
        for part in T.PARTS:
            d, _ = patched(dev, tmp, part + ".so", "--parts", part)
            want = {a for a, _, _ in T.sites(part)}
            ok(d is not None and diff_words(dev, d) == want,
               f"part {part} alone changes only its {len(want)} word(s)")
            others = [p for p in T.PARTS if p != part and T.part_state(d, p) != "develified"]
            ok(T.part_state(d, part) not in ("develified", None) and not others, f"part {part} reads back alone")

        d, _ = patched(dev, tmp, "default.so")
        ok(T.contents(d) == "ai-tune=a1:0.8+menu+a2+a3:1.5+a4+a5:4+a6:1+a7:0.05",
           f"default contents {T.contents(d)!r}")
        ok(T.part_state(d, "a1b") == "develified", "a1b is not in the default parts")

        d, _ = patched(dev, tmp, "vals.so", "--easy", "0.7", "--follow-window", "2.0", "--stagger-div", "8",
                       "--deadzone", "1.5", "--dodge", "0.1")
        ok(T.contents(d) == "ai-tune=a1:0.7+menu+a2+a3:2+a4+a5:8+a6:1.5+a7:0.1", f"option values read back: {T.contents(d)!r}")

        for bad in (["--follow-window", "1.1"], ["--follow-window", "6"], ["--deadzone", "1.1"],
                    ["--easy", "1.2"], ["--dodge", "0.6"], ["--parts", "a9"]):
            d2, r = patched(dev, tmp, "bad.so", *bad)
            ok(d2 is None and r.returncode != 0, f"refused: {' '.join(bad)}")

        full, _ = patched(dev, tmp, "full.so", "--parts", ",".join(T.PARTS))
        back = os.path.join(tmp, "back.so")
        r = run_tool("patch", os.path.join(tmp, "full.so"), back, "--restore")
        ok(r.returncode == 0 and T.load(back) == dev, "--restore gives the develified bytes back")
        r = run_tool("check", os.path.join(tmp, "full.so"))
        ok(r.returncode == 0 and "a1b" in r.stdout, "check reads every part")

        # a1: the AI block, E + (1 - E) x skill / 100
        for e in (0.70, 0.80, 0.90):
            lib, _ = patched(dev, tmp, f"e{e}.so", "--parts", "a1", "--easy", str(e))
            mu = emu(lib)
            good = True
            for skill in list(range(0, 121, 5)) + [85, 97, 100]:
                s_reg(mu, 0, float(skill))
                mu.emu_start(T.A1_BLOCK, T.A1_NEXT)
                got = struct.unpack("<f", struct.pack("<I", s_reg(mu, 8)))[0]
                want = T.f32(e) + skill * T.f32((1 - T.f32(e)) / 100)
                good &= abs(got - want) < 2e-7 and mu.reg_read(A.UC_ARM64_REG_PC) == T.A1_NEXT
                if skill == 100:
                    good &= got == 1.0
            ok(good, f"a1 E={e}: factor = E + (1-E) x skill/100, exactly 1.0 at 100")

        # a1: the brake-assist path through the cave equals develified bit for bit
        lib, _ = patched(dev, tmp, "a1.so", "--parts", "a1")
        mu_new, mu_dev = emu(lib), emu(dev)
        good = True
        for s0 in (0.0, 30.0, 60.0, 61.0, 100.0, 140.0):
            for mu in (mu_new, mu_dev):
                s_reg(mu, 0, s0)
                mu.emu_start(T.ASSIST, T.A1_NEXT)
            good &= s_reg(mu_new, 8) == s_reg(mu_dev, 8) and mu_new.reg_read(A.UC_ARM64_REG_PC) == T.A1_NEXT
        ok(good, "a1: brake assist (0xbd410c -> cave) unchanged, lands on 0xbd4184")

        # a4: decision after the blocked check
        lib, _ = patched(dev, tmp, "a4.so", "--parts", "a4")
        good_new, good_dev = True, True
        for blocked in (0, 1):
            for dec in (0, 1, 2):
                for st in (0, 1, 2):
                    res = {}
                    for name, l in (("new", lib), ("dev", dev)):
                        mu = emu(l)
                        ai8 = DATA + 0x100                      # x22 = AI+8
                        mu.mem_write(ai8 + 0x20, bytes([blocked]))
                        mu.mem_write(ai8 + 0xFC, struct.pack("<I", st))
                        mu.reg_write(A.UC_ARM64_REG_X22, ai8)
                        mu.reg_write(A.UC_ARM64_REG_X21, DATA + 0x800)
                        mu.mem_write(DATA + 0x800 + 0x58, struct.pack("<Q", DATA + 0x1000))
                        mu.reg_write(A.UC_ARM64_REG_X3, DATA + 0x1000)
                        mu.reg_write(A.UC_ARM64_REG_X0, blocked)   # w0 = the byte, read at 0xbccd88
                        mu.reg_write(A.UC_ARM64_REG_X23, dec)
                        mu.emu_start(0xBCCDA0, 0xBCCDB4)
                        res[name] = (mu.reg_read(A.UC_ARM64_REG_X23) & 0xFFFFFFFF, mu.reg_read(A.UC_ARM64_REG_X3))
                    want_new = dec if not blocked else (1 if st == 1 or dec == 1 else 2)
                    want_dev = 1 if blocked else dec
                    good_new &= res["new"] == (want_new, DATA + 0x1000)
                    good_dev &= res["dev"][0] == want_dev
        ok(good_new, "a4: blocked -> 2 (lift); stuck reverse or decision 1 -> 1; not blocked unchanged; x3 kept")
        ok(good_dev, "a4: develified gives 1 (full brake) whenever blocked")

        # a5: step = 2 x k / divisor
        for div in (2, 4, 8):
            lib, _ = patched(dev, tmp, f"a5{div}.so", "--parts", "a5", "--stagger-div", str(div))
            mu = emu(lib)
            good = True
            for k in (1, 2, 3, 7, 42):
                mu.reg_write(A.UC_ARM64_REG_X8, k)
                mu.emu_start(0x135A240, 0x135A248)
                got = struct.unpack("<f", struct.pack("<I", s_reg(mu, 0)))[0]
                good &= got == 2 * k / div
            ok(good, f"a5 /{div}: step = 2 x k / {div}")

    # a7 and the fmov parts, from the words
    for a in (0.025, 0.05, 0.1, 0.2):
        ws = T.a7_words(a)
        v = T.a7_value(ws)
        ok(v is not None and abs(v - a) < 1e-6, f"a7 {a}: shares add up to 1.0, read back {v}")
    ok(T.a7_words(0.025) == T.A7_DEVELIFIED, "a7 0.025 gives the develified words")
    ok(T.sites("a3", 5.0)[0][2] == 0x1E229000 and T.sites("a6", 0.25 + 0.75)[0][2] == 0x1E3E1001,
       "fmov encoder: 5.0 and -1.0 match the lib's own words")

    print("all ok" if not fails else f"{len(fails)} FAILED")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
