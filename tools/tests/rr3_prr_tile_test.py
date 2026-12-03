#!/usr/bin/env python3
"""Checks tools/rr3_prr_tile.py on the develified library (issue #1141):
- develified reads as develified, `contents()` gives '';
- the stub words match tools/asm/rr3_prr_tile.s when llvm-mc and ld.lld
  are installed (skipped otherwise);
- `patch` changes only 0xa5f2d0 and 0xa5f370..0xa5f3ac, `contents()` gives
  prr-tile@v1, `check` reads it as patched;
- emulator (unicorn), the tap handler 0xa5f2f8 with button 0x6914533d:
  - develified, reward not taken yet (+0x270 = 0): the reward block runs
    (first call 0x996ffc);
  - develified, reward taken (+0x270 = 1): RedirectToPlayStore (0x12ba8b4);
  - patched, both cases: 0x1cbc61c is called with a libc++ std::string
    holding https://site.example.org; neither the reward nor 0x12ba8b4
    runs; the handler returns to its caller with sp and x19..x29
    unchanged (its stack-guard check passes);
  - another button id: nothing is called, in both libraries;
- emulator, the layout hook 0xa5f280: develified hides the ribbon only when
  tip 161 is set; patched hides it in both cases;
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte;
- --url (#1354): the default output is byte for byte the one before the
  option (sha256 pinned); a 27-character URL (the limit) is written with
  its length in the capacity and size movs, `check` reads it back, and the
  emulator opens it from the tile; 28 characters, no scheme or a space
  are refused and OUT is not written; a shorter URL over a longer one
  leaves zeros after it.
It does not open a browser; only a test in game does (#259).

Usage: python3 tools/tests/rr3_prr_tile_test.py (needs unicorn)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import hashlib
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
import rr3_prr_tile as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_prr_tile.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_prr_tile.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

THIS, BTN, TLS, BRIDGE, CHAR, VT, STACK, RET = (
    0x10000000, 0x10100000, 0x10200000, 0x10300000, 0x10400000, 0x10500000, 0x10600000, 0x10800000)
WIDGET = 0x10900000
BUTTON = 0x6914533D
GUARD = 0x1122334455667788
SAVED = [getattr(A, f"UC_ARM64_REG_X{i}") for i in range(19, 30)]

DYNCAST = 0x1E17C80                   # __dynamic_cast (returns the publisher here)
CANARY_FAIL = 0x1E17B70               # __stack_chk_fail
REWARD_FIRST = 0x996FFC               # first call of the reward block
FIND_CHILD = VT + 0x100               # this->vtable[+0x30] in the layout hook
TIP = 0x152C25C                       # tip seen? (Character+0x478, 161)
HIDE = 0x10BD714                      # widget SetVisible


# sha256 of `patch DEVELIFIED OUT` before --url existed (#1354): the default stays byte for byte.
DEFAULT_SHA256 = "e5b7d9a857dc837f7a14d46b6315f1b296eeeec52c3920f0439a1f9b8ea9ebbf"
URL27 = "https://rr3.example.org/abc"


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def machine(lib):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    # the handler, and every function it may reach (hooked before they run)
    for base in (0xA5F000, 0x1CBC000, 0x1E17000, 0x996000, 0x12BA000, 0x152C000, 0x10BD000,
                 0x469000):                             # .rodata "DenominationQuantity"
        mu.mem_map(base, 0x2000)
        mu.mem_write(base, bytes(lib[base:base + 0x2000]))
    for base in (THIS, BTN, TLS, BRIDGE, CHAR, VT, STACK, RET, WIDGET):
        mu.mem_map(base, 0x10000)
    mu.mem_map(0x1F6D000, 0x1000)                       # GOT page (zero in the file)
    mu.mem_write(0x1F6D5A8, struct.pack("<Q", BRIDGE))  # -> Platform bridge pointer
    mu.mem_write(BRIDGE, struct.pack("<Q", BRIDGE + 0x100))
    mu.mem_write(0x1F6D5D8, struct.pack("<Q", CHAR))    # -> Character pointer
    mu.mem_write(CHAR, struct.pack("<Q", CHAR + 0x1000))
    mu.mem_write(TLS + 0x28, struct.pack("<Q", GUARD))
    mu.reg_write(A.UC_ARM64_REG_TPIDR_EL0, TLS)
    mu.mem_write(VT + 0x30, struct.pack("<Q", FIND_CHILD))
    mu.mem_write(THIS, struct.pack("<Q", VT))
    mu.mem_write(FIND_CHILD, struct.pack("<I", 0xD65F03C0))   # never runs (hooked)
    mu.mem_write(RET, struct.pack("<I", 0xD65F03C0))
    return mu


def go(lib, start, setup, tip=0):
    mu = machine(lib)
    sp = STACK + 0x8000
    mu.reg_write(A.UC_ARM64_REG_SP, sp)
    for i, r in enumerate(SAVED):
        mu.reg_write(r, 0x5A5A0000 + i)
    mu.reg_write(A.UC_ARM64_REG_X30, RET)
    setup(mu)
    seen = {"calls": [], "url": None, "back": False, "hide": None}

    def ret(mu, x0=None):
        if x0 is not None:
            mu.reg_write(A.UC_ARM64_REG_X0, x0)
        mu.reg_write(A.UC_ARM64_REG_PC, mu.reg_read(A.UC_ARM64_REG_X30))

    def hook(mu, addr, size, _):
        if addr == RET:
            seen["back"] = True
            mu.emu_stop()
        elif addr == DYNCAST:
            ret(mu, mu.reg_read(A.UC_ARM64_REG_X0))
        elif addr == OPEN:
            s = mu.reg_read(A.UC_ARM64_REG_X0)
            cap, n, data = struct.unpack("<QQQ", mu.mem_read(s, 24))
            assert cap & 1 and cap > n, (cap, n)
            seen["url"] = bytes(mu.mem_read(data, n + 1))
            seen["calls"].append("open")
            ret(mu)
        elif addr == FIND_CHILD:
            ret(mu, WIDGET)
        elif addr == TIP:
            ret(mu, tip)
        elif addr == HIDE:
            seen["hide"] = (mu.reg_read(A.UC_ARM64_REG_X0), mu.reg_read(A.UC_ARM64_REG_W1))
            ret(mu)
        elif addr in (T.REDIRECT, REWARD_FIRST, CANARY_FAIL):
            seen["calls"].append({T.REDIRECT: "redirect", REWARD_FIRST: "reward",
                                  CANARY_FAIL: "canary"}[addr])
            mu.emu_stop()
    OPEN = T.OPEN_EXT
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(start, 0, count=400)
    seen["regs_ok"] = (mu.reg_read(A.UC_ARM64_REG_SP) == sp
                       and all(mu.reg_read(r) == 0x5A5A0000 + i for i, r in enumerate(SAVED)))
    return seen


def tap(lib, taken, button=BUTTON):
    def setup(mu):
        mu.mem_write(THIS + 0x270, bytes([taken]))
        mu.mem_write(BTN + 0x34, struct.pack("<I", button))
        mu.reg_write(A.UC_ARM64_REG_X0, THIS)
        mu.reg_write(A.UC_ARM64_REG_W1, 1)              # event type 1 (press)
        mu.reg_write(A.UC_ARM64_REG_X2, BTN)
    return go(lib, T.HANDLER, setup)


def layout(lib, tip):
    def setup(mu):
        mu.reg_write(A.UC_ARM64_REG_X0, THIS)
    s = go(lib, 0xA5F280, setup, tip)
    return s


def main():
    dev = bytes(T.load(DEVELIFIED))
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    if shutil.which("llvm-mc") and shutil.which("ld.lld"):
        with tempfile.TemporaryDirectory() as t:
            o, e = os.path.join(t, "t.o"), os.path.join(t, "t.elf")
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run(["ld.lld", "-Ttext=0xa5f370", "--defsym=OPEN_EXT=0x1cbc61c",
                            "--defsym=EXIT=0xa5f534", "-e", "prr_tile", "-o", e, o], check=True)
            elf = open(e, "rb").read()
            words = struct.pack(f"<{len(T.STUB_V1) - 1}I", *T.STUB_V1[:-1])
            assert words in elf, "stub words differ from tools/asm/rr3_prr_tile.s"
    else:
        print("llvm-mc / ld.lld not found: asm rebuild skipped")

    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, out)
        new = open(out, "rb").read()
        diff = [i for i in range(len(dev)) if dev[i] != new[i]] if len(dev) == len(new) else None
        allowed = set(range(T.TAG_TBZ, T.TAG_TBZ + 4)) | set(range(T.STUB, T.STUB_END))
        assert diff is not None and set(diff) <= allowed and len(diff) > 0, "changes outside the sites"
        assert T.version_of(new) == 1 and T.contents(new) == "prr-tile@v1"
        assert "patched v1" in run("check", out).stdout

        url = T.URL.encode() + b"\0"
        s = tap(dev, 0)
        assert s["calls"] == ["reward"], s
        s = tap(dev, 1)
        assert s["calls"] == ["redirect"], s
        for taken in (0, 1):
            s = tap(new, taken)
            assert s["calls"] == ["open"] and s["url"] == url and s["back"] and s["regs_ok"], (taken, s)
        for lib in (dev, new):
            s = tap(lib, 0, button=0x12345678)
            assert s["calls"] == [] and s["back"] and s["regs_ok"], s

        assert layout(dev, 0)["hide"] is None
        assert layout(dev, 1)["hide"] == (WIDGET, 0)
        assert layout(new, 0)["hide"] == (WIDGET, 0)
        assert layout(new, 1)["hide"] == (WIDGET, 0)

        gz = os.path.join(t, "p.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == new
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.TAG_TBZ, 0xD503201F)
        badp = os.path.join(t, "bad.so")
        open(badp, "wb").write(bad)
        run("check", badp, ok=False)
        back = os.path.join(t, "back.so")
        run("patch", out, back, "--restore")
        assert open(back, "rb").read() == dev

        # --url (#1354)
        assert hashlib.sha256(new).hexdigest() == DEFAULT_SHA256, "default output changed"
        assert len(URL27) == T.URL_MAX == 27
        u = os.path.join(t, "u.so")
        run("patch", DEVELIFIED, u, "--url", URL27)
        lib = open(u, "rb").read()
        assert {i for i in range(len(dev)) if dev[i] != lib[i]} <= allowed
        assert T.version_of(lib) == 1 and T.url_of(lib) == URL27 and T.contents(lib) == "prr-tile@v1 url=" + URL27   # #1358
        assert f"opens {URL27}," in run("check", u).stdout
        stub = struct.unpack_from("<15I", lib, T.STUB)
        assert stub[1] == 0xD2800008 | (((27 + 1 + 15) & ~15) | 1) << 5 and stub[2] == 0xD280000A | 27 << 5
        for taken in (0, 1):
            s = tap(lib, taken)
            assert s["calls"] == ["open"] and s["url"] == URL27.encode() + b"\0" and s["back"] and s["regs_ok"], s
        short = os.path.join(t, "short.so")
        run("patch", u, short, "--url", "http://a.io")          # over a longer URL: zeros after it
        lib = open(short, "rb").read()
        assert T.url_of(lib) == "http://a.io" and lib[T.URL_AT + 11:T.STUB_END] == bytes(T.URL_SIZE - 11)
        s = tap(lib, 0)
        assert s["url"] == b"http://a.io\0" and s["regs_ok"], s
        for bad_url in (URL27 + "x", "rr3.example.org", "https://rr3.example.org/a b", "https://", "http:///"):
            no = os.path.join(t, "no.so")
            r = run("patch", DEVELIFIED, no, "--url", bad_url, ok=False)
            assert "--url" in r.stderr and not os.path.exists(no), (bad_url, r.stderr)
        run("patch", short, back, "--restore")
        assert open(back, "rb").read() == dev
    print("all checks passed")


if __name__ == "__main__":
    main()
