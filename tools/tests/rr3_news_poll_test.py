#!/usr/bin/env python3
"""Checks tools/rr3_news_poll.py on the develified library (issue #1109,
analysis/custom-rooms.md 8.3):
- develified reads as develified, `contents()` gives '';
- the cave words match tools/asm/rr3_news_poll.s when llvm-mc and ld.lld
  are installed (skipped otherwise);
- `patch` changes only 0x14c43c4 and the cave 0x987e38..0x987ec0;
  `contents()` gives news-poll@v1; `--restore` gives back the develified
  library byte for byte; a gzipped OUT reads back the same; unexpected
  bytes are refused;
- emulator (unicorn), frames run from 0x14c43c4 to 0x14c43c8 with a fake
  Cloudcell core (the global behind GOT 0x1f6d5d0), WebBrowserManager,
  news manager (GOT 0x1f6dab8), RequestNews (0x118c6ec) and popup helper
  ([x21+0x1e8]); the runtime byte 0x1fc7b00 is kept between frames:
  - browser open: the byte becomes 1, nothing called, latch kept;
  - open then closed: one RequestNews(news, 1) with news+0xd4 = 0 at the
    call, the latch cleared, the byte back to 0; more closed frames:
    nothing more; open / closed again: one more request;
  - closed without open: nothing;
  - null core or browser: nothing, the byte kept; null news: no request,
    latch still cleared; null owner (x21) or helper: the request, no
    crash;
  - every frame ends at 0x14c43c8 with w8 = [x20+0x38] (the replaced ldr),
    sp and x19..x29 unchanged although the stubs clobber x0..x18;
  - develified: straight on, nothing called.
It sends nothing; only a test in game does (#259).

Usage: python3 tools/tests/rr3_news_poll_test.py (needs unicorn)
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
import rr3_news_poll as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_news_poll.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_news_poll.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

OBJ, STACK, STUBS = 0x10000000, 0x10400000, 0x20000000
MGR, CORE, WB, NEWS, OWNER, HELPER = (OBJ + 0x1000 * i for i in range(1, 7))
CORE_VT, CORE_PTR, NEWS_PTR = OBJ + 0x8000, OBJ + 0x9000, OBJ + 0x9100
GET_WB = STUBS
BACK = T.HOOK + 4
SAVED = [getattr(A, f"UC_ARM64_REG_X{i}") for i in range(19, 30)]
MGR_38 = 0x13572468                  # [mgr+0x38], what the replaced ldr loads


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


class Frames:
    """One emulator kept across frames, as the game keeps 0x1fc7b00."""

    def __init__(self, lib, core=True, wb=True, news=True, owner=True, helper=True):
        mu = self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        for base in (0x14C4000, 0x987000, 0x1F6D000):
            mu.mem_map(base, 0x2000)
            mu.mem_write(base, bytes(lib[base:base + 0x2000]))
        mu.mem_map(0x118C000, 0x1000)                # RequestNews' page (stubbed)
        mu.mem_map(0x1FC7000, 0x1000)                # zero-filled tail of the last RW page
        mu.mem_map(STACK, 0x10000)
        mu.mem_map(OBJ, 0x10000)
        mu.mem_map(STUBS, 0x1000)
        mu.mem_write(T.CORE_SLOT, struct.pack("<Q", CORE_PTR))
        mu.mem_write(CORE_PTR, struct.pack("<Q", CORE if core else 0))
        mu.mem_write(CORE, struct.pack("<Q", CORE_VT))
        mu.mem_write(CORE_VT + 0x30, struct.pack("<Q", GET_WB))
        mu.mem_write(T.NEWS_SLOT, struct.pack("<Q", NEWS_PTR))
        mu.mem_write(NEWS_PTR, struct.pack("<Q", NEWS if news else 0))
        mu.mem_write(MGR + 0x38, struct.pack("<I", MGR_38))
        mu.mem_write(OWNER + 0x1E8, struct.pack("<Q", HELPER if helper else 0))
        self.wb, self.owner = wb, owner
        self.calls = []
        mu.hook_add(UC_HOOK_CODE, self.hook)

    def x(self, n):
        return self.mu.reg_read(getattr(A, f"UC_ARM64_REG_X{n}"))

    def ret(self, x0=None):
        for n in range(19):                                         # caller-saved: clobber
            self.mu.reg_write(getattr(A, f"UC_ARM64_REG_X{n}"), 0xDEAD0000 + n)
        if x0 is not None:
            self.mu.reg_write(A.UC_ARM64_REG_X0, x0)
        self.mu.reg_write(A.UC_ARM64_REG_PC, self.x(30))

    def hook(self, mu, addr, size, _):
        if addr == GET_WB:
            assert self.x(0) == CORE
            self.calls.append("wb")
            self.ret(WB if self.wb else 0)
        elif addr == T.REQUEST_NEWS:
            d4 = struct.unpack("<I", mu.mem_read(NEWS + 0xD4, 4))[0]
            self.calls.append(("request", self.x(0), self.x(1) & 0xFFFFFFFF, d4))
            self.ret()
        elif addr == BACK:
            mu.emu_stop()

    def frame(self, open_):
        """Run 0x14c43c4 once. Returns (calls, ok): ok = ended at 0x14c43c8
        with w8 = [mgr+0x38], sp and x19..x29 as before."""
        mu = self.mu
        mu.mem_write(WB + 0x101, bytes([open_]))
        mu.mem_write(NEWS + 0xD4, struct.pack("<I", 1_800_000_000))
        mu.mem_write(HELPER + 0x20, b"\x01")                         # latch set (popup shown)
        regs = [0x5A5A0000 + i for i in range(11)]
        regs[1] = MGR                                                # x20
        regs[2] = OWNER if self.owner else 0                         # x21
        for r, v in zip(SAVED, regs):
            mu.reg_write(r, v)
        mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0x8000)
        self.calls = []
        mu.emu_start(T.HOOK, 0, count=200)
        ok = (mu.reg_read(A.UC_ARM64_REG_PC) == BACK
              and mu.reg_read(A.UC_ARM64_REG_X8) & 0xFFFFFFFF == MGR_38
              and mu.reg_read(A.UC_ARM64_REG_SP) == STACK + 0x8000
              and all(mu.reg_read(r) == v for r, v in zip(SAVED, regs)))
        return self.calls, ok

    def flag(self):
        return self.mu.mem_read(T.FLAG, 1)[0]

    def latch(self):
        return self.mu.mem_read(HELPER + 0x20, 1)[0]


def main():
    dev = bytes(T.load(DEVELIFIED))
    assert T.contents(dev) == ""

    if shutil.which("llvm-mc") and shutil.which("ld.lld"):
        with tempfile.TemporaryDirectory() as t:
            o, e = os.path.join(t, "n.o"), os.path.join(t, "n.elf")
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run(["ld.lld", f"-Ttext={T.CAVE:#x}", f"--defsym=CORE_SLOT={T.CORE_SLOT:#x}",
                            f"--defsym=NEWS_SLOT={T.NEWS_SLOT:#x}", f"--defsym=REQUEST_NEWS={T.REQUEST_NEWS:#x}",
                            f"--defsym=FLAG={T.FLAG:#x}", "-e", "news_poll", "-o", e, o], check=True)
            words = struct.pack(f"<{len(T.CAVE_V1)}I", *T.CAVE_V1)
            assert words in open(e, "rb").read(), "cave words differ from tools/asm/rr3_news_poll.s"
    else:
        print("llvm-mc / ld.lld not found: asm rebuild skipped")

    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, out)
        new = open(out, "rb").read()
        own = set(range(T.HOOK, T.HOOK + 4)) | set(range(T.CAVE, T.CAVE_END))
        diff = {i for i in range(len(dev)) if dev[i] != new[i]}
        assert diff and diff <= own, "changes outside the sites"
        assert T.contents(new) == "news-poll@v1"
        assert "patched v1" in run("check", out).stdout

        req = ("request", NEWS, 1, 0)
        f = Frames(new)
        assert f.frame(0) == (["wb"], True) and f.flag() == 0 and f.latch() == 1   # closed, never open
        assert f.frame(1) == (["wb"], True) and f.flag() == 1 and f.latch() == 1   # open
        assert f.frame(1) == (["wb"], True) and f.flag() == 1
        assert f.frame(0) == (["wb", req], True) and f.flag() == 0 and f.latch() == 0  # closed
        assert f.frame(0) == (["wb"], True) and f.latch() == 1                     # once only
        assert f.frame(1) == (["wb"], True) and f.frame(0) == (["wb", req], True)  # again
        assert f.latch() == 0

        f = Frames(new, core=False)
        assert f.frame(1) == ([], True) and f.flag() == 0
        f = Frames(new, wb=False)
        assert f.frame(1) == (["wb"], True) and f.flag() == 0
        f = Frames(new, news=False)
        assert f.frame(1) == (["wb"], True) and f.frame(0) == (["wb"], True)
        assert f.latch() == 0 and f.flag() == 0
        for kw in ({"owner": False}, {"helper": False}):
            f = Frames(new, **kw)
            assert f.frame(1) == (["wb"], True) and f.frame(0) == (["wb", req], True), kw
            assert f.latch() == 1 and f.flag() == 0

        f = Frames(dev)
        assert f.frame(1) == ([], True) and f.frame(0) == ([], True) and f.latch() == 1

        gz = os.path.join(t, "p.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == new
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.HOOK, 0xD503201F)
        badp = os.path.join(t, "bad.so")
        open(badp, "wb").write(bad)
        run("check", badp, ok=False)
        run("patch", badp, os.path.join(t, "x.so"), ok=False)
        back = os.path.join(t, "back.so")
        run("patch", out, back, "--restore")
        assert open(back, "rb").read() == dev
    print("all checks passed")


if __name__ == "__main__":
    main()
