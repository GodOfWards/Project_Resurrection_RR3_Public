#!/usr/bin/env python3
"""Checks tools/rr3_ai_bench.py on the develified library (#1435):
- develified reads as develified, `contents()` gives '';
- the v1 cave words match tools/asm/rr3_ai_bench.s, linked at 0xfee444,
  when llvm-mc and ld.lld are installed (skipped otherwise);
- `patch` changes only the ten sites and the cave 0xfee444..0xfee514;
  `contents()` gives ai-bench@v1, `check` reads it;
- emulator (unicorn), from the real call sites:
  - game_DoSetupGameMode 0xb0896c..0xb08974: develified answers the
    static's flag (0 here); v1 answers 1 and stores it only for event
    18130 in a race that is not OMP (mode 0x18); 0 for another event, an
    OMP race or no current event;
  - the mode's fopen at 0xfec214 ("laptimes.csv", "a"): develified opens
    the relative name; v1 opens "<doc dir>ai_bench_laptimes.csv", and
    "/dev/null" when that fails;
  - the pair loop start 0xb157e0: develified goes on to 0xb157e4 with
    x23 = 0; v1 does the same with the flag clear and jumps past the loop
    (0xb158b0) with the flag set;
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte.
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
    for base in (GAME, EVENT, STR):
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


def main():
    dev = T.load(DEVELIFIED)
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    if shutil.which("llvm-mc") and shutil.which("ld.lld"):
        with tempfile.TemporaryDirectory() as d:
            o, e = os.path.join(d, "b.o"), os.path.join(d, "b.elf")
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run(["ld.lld", "-Ttext=0xfee444", "--defsym=GETTER=0xfeb2b8",
                            "--defsym=DOC_DIR=0x12a57f0", "--defsym=SNPRINTF=0x1e19830",
                            "--defsym=FOPEN=0x1e17ce0", "--defsym=FLAG=0x1fa0530",
                            "--defsym=PAIRS_GO=0xb157e4", "--defsym=PAIRS_SKIP=0xb158b0",
                            "-e", "bench_setup", "-o", e, o], check=True)
            out = os.path.join(d, "t.bin")
            subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, out], check=True)
            raw = open(out, "rb").read()
            raw += b"\0" * (-len(raw) % 4)
            words = struct.unpack(f"<{len(raw) // 4}I", raw)
            assert tuple(words) == T.CAVE_V1, [hex(w) for w in words]
        print("ok: cave words match tools/asm/rr3_ai_bench.s linked at 0xfee444")
    else:
        print("skipped: llvm-mc / ld.lld not installed")

    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "v1.so")
        run("patch", DEVELIFIED, out)
        v1 = T.load(out)
        assert len(dev) == len(v1), "length changed"
        changed = {i & ~3 for i in range(len(dev)) if dev[i] != v1[i]}
        allowed = {s[0] for s in T.SITES} | {T.CAVE + 4 * k for k in range(len(T.CAVE_V1))}
        assert changed <= allowed and {s[0] for s in T.SITES} <= changed, sorted(map(hex, changed - allowed))
        assert T.contents(v1) == "ai-bench@v1" and "patched v1" in run("check", out).stdout
        print("ok: v1 changes only the ten sites and the cave 0xfee444..0xfee514")

        for mode, ev in ((2, 18130), (0x18, 18130), (2, 1145), (2, None), (13, 18130)):
            assert setup_answer(dev, mode, ev) == (0, 0), (mode, ev)
            want = 1 if (ev == 18130 and mode != 0x18) else 0
            assert setup_answer(v1, mode, ev) == (want, want), (mode, ev, setup_answer(v1, mode, ev))
        print("ok: setup: develified keeps the flag (0); v1 = 1 only for event 18130 outside OMP, stored")

        calls, x0 = fopen_calls(dev, [0x5000])
        assert calls == [("laptimes.csv", "a")] and x0 == 0x5000, calls
        calls, x0 = fopen_calls(v1, [0x5000])
        assert calls == [(DOC + "ai_bench_laptimes.csv", "a")] and x0 == 0x5000, calls
        calls, x0 = fopen_calls(v1, [0, 0x6000])
        assert calls == [(DOC + "ai_bench_laptimes.csv", "a"), ("/dev/null", "a")] and x0 == 0x6000, calls
        print("ok: fopen: develified relative name; v1 files/doc/ai_bench_laptimes.csv, /dev/null if it fails")

        assert pairs_exit(dev, 0) == (0xB157E4, 0) and pairs_exit(dev, 1) == (0xB157E4, 0)
        assert pairs_exit(v1, 0) == (0xB157E4, 0)
        assert pairs_exit(v1, 1)[0] == 0xB158B0
        print("ok: pair loop: develified always runs; v1 skips it while the flag is set")

        gz = os.path.join(d, "v1.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == bytes(v1)
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.SITES[0][0], 0)
        badp = os.path.join(d, "bad.so")
        open(badp, "wb").write(bad)
        assert "unexpected bytes" in run("check", badp, ok=False).stderr
        back = os.path.join(d, "back.so")
        run("patch", out, back, "--restore")
        assert open(back, "rb").read() == bytes(dev)
        print("ok: gzip out, unexpected bytes refused, --restore gives develified back")
    print("all ok")


if __name__ == "__main__":
    main()
