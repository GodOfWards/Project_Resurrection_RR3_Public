#!/usr/bin/env python3
"""Checks tools/rr3_cloud_sync.py on the develified library (issue #1097,
part 1 of #979):
- develified reads as develified, `contents()` gives '';
- the cave words match tools/asm/rr3_cloud_sync.s when llvm-mc and ld.lld
  are installed (skipped otherwise);
- `patch` changes only 0x1ce849c, 0xccef94, 0x12ad1e0 and the cave
  0x987d94..0x987e38; `contents()` gives cloud-sync=timer+startcheck+pause;
  each part alone changes only its own words; `--restore` gives back the
  develified library byte for byte; a gzipped OUT reads back the same;
  unexpected bytes are refused;
- emulator (unicorn), part timer, Upload's check run from 0x1ce8498 with
  force and corrupt 0: develified goes ahead at last + 43,200 s and not
  before; patched at last + 14,400 s and not before;
- emulator, part startcheck, run from 0xccef8c: on a phone (Android TV
  global 0) develified leaves the prompt flag as it was, patched sets it
  to 1; a failed load ([x20+8] != 0) leaves it in both;
- emulator, part pause, run from 0x12ad1e0 with a fake Cloudcell (the
  global behind GOT 0x1f6d5d0), GameSaveManager and sync wrapper:
  - now >= last + 300: Upload(gsm, 1, 1, 0, 1, &f) with f's pointer
    (+0x20) zero, then SendSync on [cc+0x210];
  - now < last + 300 (299 s, 0 s): no Upload, no sync;
  - Upload refused (returns 0): no sync;
  - no Cloudcell, no GameSaveManager: nothing called; no sync wrapper:
    Upload only;
  - every case ends at 0x12ad1e4 with x8 = [x19+0x58] (the replaced ldr),
    sp and x19..x29 unchanged although the stubs clobber x0..x18;
  - develified: straight to 0x12ad1e4, nothing called.
It does not upload anything; only a test in game does (#259).

Usage: python3 tools/tests/rr3_cloud_sync_test.py (needs unicorn)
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
import rr3_cloud_sync as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_cloud_sync.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_cloud_sync.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

OBJ, STACK, STUBS = 0x10000000, 0x10400000, 0x20000000
APP, CC, GSM, WRAP = OBJ, OBJ + 0x1000, OBJ + 0x3000, OBJ + 0x5000
CC_VT, GSM_VT, WRAP_VT, CC_PTR = OBJ + 0x6000, OBJ + 0x7000, OBJ + 0x8000, OBJ + 0x9000
GET_GSM, NOW, UPLOAD, SYNC = STUBS, STUBS + 0x10, STUBS + 0x20, STUBS + 0x30
SAVED = [getattr(A, f"UC_ARM64_REG_X{i}") for i in range(19, 30)]
LAST = 1_800_000_000                  # [gsm+0x180], seconds


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def dbl(x):
    return struct.unpack("<Q", struct.pack("<d", float(x)))[0]


def emu(lib, pages):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in pages:
        mu.mem_map(base, 0x2000)
        mu.mem_write(base, bytes(lib[base:base + 0x2000]))
    mu.mem_map(STACK, 0x10000)
    mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0x8000)
    return mu


def pause(lib, now, upload_ok=True, cc=True, gsm=True, wrap=True):
    """Run from 0x12ad1e0. Returns (calls, end ok, registers ok)."""
    mu = emu(lib, (0x12AC000, 0x987000, 0x1F6C000))
    mu.mem_map(OBJ, 0x10000)
    mu.mem_map(STUBS, 0x1000)
    mu.mem_write(T.CC_SLOT, struct.pack("<Q", CC_PTR))           # GOT entry -> the global
    mu.mem_write(CC_PTR, struct.pack("<Q", CC if cc else 0))     # the global -> Cloudcell
    mu.mem_write(CC, struct.pack("<Q", CC_VT))
    mu.mem_write(CC + 0x210, struct.pack("<Q", WRAP if wrap else 0))
    mu.mem_write(CC_VT + 0x50, struct.pack("<Q", GET_GSM))
    mu.mem_write(CC_VT + 0x168, struct.pack("<Q", NOW))
    mu.mem_write(GSM, struct.pack("<Q", GSM_VT))
    mu.mem_write(GSM + 0x180, struct.pack("<I", LAST))
    mu.mem_write(GSM_VT + 0x38, struct.pack("<Q", UPLOAD))
    mu.mem_write(WRAP, struct.pack("<Q", WRAP_VT))
    mu.mem_write(WRAP_VT + 0x20, struct.pack("<Q", SYNC))
    mu.mem_write(APP + 0x58, struct.pack("<Q", 0xABCDEF0123))
    for i, r in enumerate(SAVED):
        mu.reg_write(r, 0x5A5A0000 + i)
    mu.reg_write(A.UC_ARM64_REG_X19, APP)
    sp = mu.reg_read(A.UC_ARM64_REG_SP)
    calls, seen = [], {"end": False}
    x = lambda n: mu.reg_read(getattr(A, f"UC_ARM64_REG_X{n}"))   # noqa: E731

    def ret(x0=None):
        for n in range(19):                                         # caller-saved: clobber
            mu.reg_write(getattr(A, f"UC_ARM64_REG_X{n}"), 0xDEAD0000 + n)
        if x0 is not None:
            mu.reg_write(A.UC_ARM64_REG_X0, x0)
        mu.reg_write(A.UC_ARM64_REG_PC, x(30))

    def hook(mu, addr, size, _):
        if addr == GET_GSM:
            assert x(0) == CC
            calls.append("gsm")
            ret(GSM if gsm else 0)
        elif addr == NOW:
            assert x(0) == CC
            calls.append("now")
            ret()
            mu.reg_write(A.UC_ARM64_REG_D0, dbl(now))
        elif addr == UPLOAD:
            f = x(5)
            args = (x(0), x(1) & 0xFFFFFFFF, x(2) & 0xFFFFFFFF, x(3) & 0xFFFFFFFF, x(4) & 0xFFFFFFFF)
            empty = struct.unpack("<Q", mu.mem_read(f + 0x20, 8))[0] == 0
            assert STACK <= f < sp and f + 0x28 <= sp, hex(f)
            calls.append(("upload",) + args + (empty,))
            ret(1 if upload_ok else 0)
        elif addr == SYNC:
            assert x(0) == WRAP
            calls.append("sync")
            ret()
        elif addr == T.BACK:
            seen["end"] = x(8) == 0xABCDEF0123
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(T.PAUSE, 0, count=500)
    regs = [0x5A5A0000 + i for i in range(11)]
    regs[0] = APP
    regs_ok = (mu.reg_read(A.UC_ARM64_REG_SP) == sp
               and all(mu.reg_read(r) == regs[i] for i, r in enumerate(SAVED)))
    return calls, seen["end"], regs_ok


def timer(lib, elapsed):
    """Upload's interval check from 0x1ce8498 (force, corrupt 0). True = goes ahead."""
    mu = emu(lib, (0x1CE8000,))
    mu.mem_map(OBJ, 0x10000)
    mu.mem_write(OBJ + 0x180, struct.pack("<I", LAST))
    mu.reg_write(A.UC_ARM64_REG_X19, OBJ)
    mu.reg_write(A.UC_ARM64_REG_X22, 0)
    mu.reg_write(A.UC_ARM64_REG_X20, 0)
    mu.reg_write(A.UC_ARM64_REG_D0, dbl(LAST + elapsed))
    end = {}

    def hook(mu, addr, size, _):
        if addr in (0x1CE84B8, 0x1CE84D0):
            end["at"] = addr
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(0x1CE8498, 0, count=20)
    return end["at"] == 0x1CE84D0


def startcheck(lib, tv, load_status=0):
    """From 0xccef8c after a save load. Returns the prompt flag afterwards (was 0)."""
    mu = emu(lib, (0xCCE000, 0x12AC000, 0x1F78000))
    mu.mem_map(OBJ, 0x10000)
    mu.mem_write(0x1F78E88, struct.pack("<Q", OBJ + 0x100))        # GOT -> Android TV global
    mu.mem_write(OBJ + 0x100, bytes([tv]))
    mu.mem_write(OBJ + 0x208, struct.pack("<I", load_status))      # [x20+8]
    mu.reg_write(A.UC_ARM64_REG_X20, OBJ + 0x200)
    mu.reg_write(A.UC_ARM64_REG_X19, OBJ + 0x300)                  # the flag byte
    done = {}

    def hook(mu, addr, size, _):
        if addr == 0xCCEFA4:
            done["ok"] = True
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(0xCCEF8C, 0, count=20)
    assert done
    return mu.mem_read(OBJ + 0x300, 1)[0]


def main():
    dev = bytes(T.load(DEVELIFIED))
    assert T.contents(dev) == ""

    if shutil.which("llvm-mc") and shutil.which("ld.lld"):
        with tempfile.TemporaryDirectory() as t:
            o, e = os.path.join(t, "c.o"), os.path.join(t, "c.elf")
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run(["ld.lld", f"-Ttext={T.CAVE:#x}", f"--defsym=CC_SLOT={T.CC_SLOT:#x}",
                            f"--defsym=BACK={T.BACK:#x}", "-e", "cloud_sync", "-o", e, o], check=True)
            words = struct.pack(f"<{len(T.CAVE_V1)}I", *T.CAVE_V1)
            assert words in open(e, "rb").read(), "cave words differ from tools/asm/rr3_cloud_sync.s"
    else:
        print("llvm-mc / ld.lld not found: asm rebuild skipped")

    def changed(a, b):
        assert len(a) == len(b)
        return {i for i in range(len(a)) if a[i] != b[i]}

    own = {"timer": set(range(T.TIMER, T.TIMER + 4)),
           "startcheck": set(range(T.START, T.START + 4)),
           "pause": set(range(T.PAUSE, T.PAUSE + 4)) | set(range(T.CAVE, T.CAVE_END))}
    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, out)
        new = open(out, "rb").read()
        diff = changed(dev, new)
        assert diff and diff <= own["timer"] | own["startcheck"] | own["pause"], "changes outside the sites"
        assert T.contents(new) == "cloud-sync=timer+startcheck+pause"
        assert run("check", out).stdout.count("patched v1") == 3
        for part in T.PARTS:
            one = os.path.join(t, part + ".so")
            run("patch", DEVELIFIED, one, "--parts", part)
            d1 = open(one, "rb").read()
            assert changed(dev, d1) and changed(dev, d1) <= own[part], part
            assert T.contents(d1) == "cloud-sync=" + part

        # timer
        assert not timer(dev, 43199) and timer(dev, 43200)
        assert not timer(new, 14399) and timer(new, 14400) and timer(new, 43200)
        # start check
        assert startcheck(dev, 0) == 0 and startcheck(dev, 1) == 1
        assert startcheck(new, 0) == 1 and startcheck(new, 1) == 1
        assert startcheck(dev, 0, 5) == 0 and startcheck(new, 0, 5) == 0
        # pause
        up = ("upload", GSM, 1, 1, 0, 1, True)
        assert pause(new, LAST + 301) == (["gsm", "now", up, "sync"], True, True)
        assert pause(new, LAST + 300) == (["gsm", "now", up, "sync"], True, True)
        assert pause(new, LAST + 86400) == (["gsm", "now", up, "sync"], True, True)
        assert pause(new, LAST + 299) == (["gsm", "now"], True, True)
        assert pause(new, LAST) == (["gsm", "now"], True, True)
        assert pause(new, LAST + 301, upload_ok=False) == (["gsm", "now", up], True, True)
        assert pause(new, LAST + 301, cc=False) == ([], True, True)
        assert pause(new, LAST + 301, gsm=False) == (["gsm"], True, True)
        assert pause(new, LAST + 301, wrap=False) == (["gsm", "now", up], True, True)
        assert pause(dev, LAST + 301) == ([], True, True)

        gz = os.path.join(t, "p.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == new
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.PAUSE, 0xD503201F)
        badp = os.path.join(t, "bad.so")
        open(badp, "wb").write(bad)
        run("check", badp, ok=False)
        run("patch", badp, os.path.join(t, "x.so"), "--parts", "pause", ok=False)
        run("patch", badp, os.path.join(t, "x.so"), "--parts", "timer")          # other parts still work
        back = os.path.join(t, "back.so")
        run("patch", out, back, "--restore")
        assert open(back, "rb").read() == dev
    print("all checks passed")


if __name__ == "__main__":
    main()
