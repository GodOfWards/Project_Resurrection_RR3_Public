#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_news_poll.py v1.0 (the iOS port of
tools/rr3_news_poll.py v1, `news-poll@v1`, issues #1585, #1109) on a
synthetic file, then runs the hooked frame in an arm64 emulator (unicorn).
No game file needed.

- the tool: i00 bytes read as original; patching gives 'news-poll@v1';
  patching again is fine; --restore gives the original bytes back; a file
  with the hook overwritten is refused; the hook is a `bl` to the cave;
  the cave stays in its slot 0x102341f00..0x102342000; the embedded code
  is what the asm file builds (when llvm-mc, ld.lld and llvm-objcopy are
  installed); no byte is shared with another iOS tool (every tool of
  rr3_ios_build.TOOLS patched with its defaults on one synthetic file);
- emulator: frames from 0x1007bdb88 (the hooked word in
  MainMenuManager::Update) to 0x1007bdb8c, with fakes for the Cloudcell
  core ([0x103287ff0], vfunc 0x30 -> the browser), the browser's open byte
  +0xa9, the news manager ([0x1031d1020]), RequestNews 0x1005d2d18 and the
  owner (x21) with its +0x1e8 helper:
  - i00: w8 = [x20+0x38], nothing else;
  - open: the flag byte 0x10332fb00 becomes 1, nothing called;
  - open, then closed: one RequestNews(news, 1) with news+0xd4 = 0 when
    called, the latch (helper+0x20) cleared, the flag back to 0; the next
    closed frame does nothing;
  - closed without open: nothing;
  - null core, browser, news manager, owner or helper: the steps that need
    it are skipped, no crash (null news: the latch is still cleared);
  - every frame: w8 = [x20+0x38], sp and x19..x29 kept although the stubs
    clobber x0..x18.
It does not open a browser or show a popup; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_news_poll_test.py (needs unicorn)
"""
import argparse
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
sys.path.insert(0, os.path.join(HERE, "..", "mods"))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_news_poll as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_news_poll.s")
AFTER = T.HOOK + 4                         # cmp w8, #3 (where the frame goes on)
DATA, STK = 0x20000000, 0x20200000
MGR, CORE, CORE_VT, WB, NEWS, OWNER, HELPER = (DATA + k * 0x1000 for k in range(7))
F_WB = 0x30000000                          # core vfunc 0x30
W8 = 0x1234                                # [mgr+0x38]
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731
EXTRA = {                                   # options some tools need (as in ios/tools/README.md)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "12", "--trim-version", "15"],
}


class Phone:
    """One emulator kept across frames (the flag byte lives on)."""

    def __init__(self, patched, core=True, wb=True, news=True, owner=True, helper=True):
        mu = self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        for p in sorted({a & ~0xFFFF for a in (T.HOOK, T.CAVE, T.CORE, T.NEWS, T.FLAG, T.REQUEST_NEWS,
                                               DATA, STK, F_WB)}):
            mu.mem_map(p, 0x10000)
        mu.mem_write(T.HOOK, T.HOOK_V1 if patched else T.HOOK_I00)
        mu.mem_write(AFTER, b"\x1f\x20\x03\xd5")                 # nop: never run (the hook stops here)
        if patched:
            mu.mem_write(T.CAVE, T.CODE_V1)
        mu.mem_write(T.CORE, struct.pack("<Q", CORE if core else 0))
        mu.mem_write(CORE, struct.pack("<Q", CORE_VT))
        mu.mem_write(CORE_VT + 0x30, struct.pack("<Q", F_WB))
        mu.mem_write(T.NEWS, struct.pack("<Q", NEWS if news else 0))
        mu.mem_write(NEWS + 0xD4, struct.pack("<I", 0x5000))      # last request time
        mu.mem_write(MGR + 0x38, struct.pack("<I", W8))
        mu.mem_write(OWNER + 0x1E8, struct.pack("<Q", HELPER if helper else 0))
        self.wb, self.owner = wb, owner
        self.calls = []
        mu.hook_add(UC_HOOK_CODE, self.hook)

    def ret(self, x0=None):
        for i in range(1, 19):
            self.mu.reg_write(X(i), 0xBAD00000 + i)
        if x0 is not None:
            self.mu.reg_write(X(0), x0)
        self.mu.reg_write(A.UC_ARM64_REG_PC, self.mu.reg_read(X(30)))

    def hook(self, m, addr, size, _):
        if addr == F_WB:
            assert m.reg_read(X(0)) == CORE
            self.calls.append("wb")
            self.ret(WB if self.wb else 0)
        elif addr == T.REQUEST_NEWS:
            t = struct.unpack("<I", m.mem_read(NEWS + 0xD4, 4))[0]
            self.calls.append(("news", m.reg_read(X(0)), m.reg_read(X(1)) & 0xFFFFFFFF, t))
            m.mem_write(NEWS + 0xD4, struct.pack("<I", 0x6000))   # as the real one: request time
            self.ret()
        elif addr == AFTER:
            self.end = (m.reg_read(X(8)) & 0xFFFFFFFF, m.reg_read(A.UC_ARM64_REG_SP),
                        [m.reg_read(X(i)) for i in range(19, 30)])
            m.emu_stop()

    def frame(self, open_):
        """One Update frame with the browser open or closed: (calls, latch, flag)."""
        mu = self.mu
        mu.mem_write(WB + 0xA9, bytes([1 if open_ else 0]))
        mu.mem_write(HELPER + 0x20, b"\x01")                     # a popup has shown
        sp = STK + 0x8000
        mu.reg_write(A.UC_ARM64_REG_SP, sp)
        regs = [0x5A5A0000 + i for i in range(19, 30)]
        regs[1] = MGR                                            # x20
        regs[2] = OWNER if self.owner else 0                     # x21
        for i, v in enumerate(regs):
            mu.reg_write(X(19 + i), v)
        for i in range(0, 19):
            mu.reg_write(X(i), 0xC0DE0000 + i)
        mu.reg_write(X(30), 0x5A5A001E)
        self.calls, self.end = [], None
        mu.emu_start(T.HOOK, 0, count=500)
        assert self.end == (W8, sp, regs), self.end
        latch = mu.mem_read(HELPER + 0x20, 1)[0]
        flag = mu.mem_read(T.FLAG, 1)[0]
        return self.calls, latch, flag


def emu_test():
    p = Phone(False)
    assert p.frame(True) == ([], 1, 0) and p.frame(False) == ([], 1, 0)
    p = Phone(True)
    assert p.frame(False) == (["wb"], 1, 0)                     # closed, never open: nothing
    assert p.frame(True) == (["wb"], 1, 1)                      # open: seen
    assert p.frame(True) == (["wb"], 1, 1)
    assert p.frame(False) == (["wb", ("news", NEWS, 1, 0)], 0, 0)   # just closed
    assert p.frame(False) == (["wb"], 1, 0)                     # once only
    assert p.frame(True) == (["wb"], 1, 1) and p.frame(False)[0] == ["wb", ("news", NEWS, 1, 0)]
    p = Phone(True, core=False)
    assert p.frame(True) == ([], 1, 0) and p.frame(False) == ([], 1, 0)
    p = Phone(True, wb=False)
    assert p.frame(True) == (["wb"], 1, 0) and p.frame(False) == (["wb"], 1, 0)
    p = Phone(True, news=False)
    assert p.frame(True) == (["wb"], 1, 1) and p.frame(False) == (["wb"], 0, 0)
    for kw in ({"owner": False}, {"helper": False}):
        p = Phone(True, **kw)
        assert p.frame(True) == (["wb"], 1, 1)
        assert p.frame(False) == (["wb", ("news", NEWS, 1, 0)], 1, 0), kw
    print("  emulator: i00 untouched; open sets the flag; open -> closed: one RequestNews(news, 1) with "
          "+0xd4 = 0 and the latch cleared, once; null core / browser / news / owner / helper skipped; "
          "w8, sp, x19..x29 kept")


def tool_test():
    u.round_trip(T, u.args(), "news-poll@v1")
    u.foreign(T)
    w = struct.unpack("<I", T.HOOK_V1)[0]
    assert w >> 26 == 0x25 and T.HOOK + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == T.CAVE
    assert T.CAVE == 0x102341F00 and T.CAVE + len(T.CODE_V1) <= T.CAVE_END == 0x102342000
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        with tempfile.TemporaryDirectory() as tmp:
            o, e, bn = (os.path.join(tmp, n) for n in ("n.o", "n.elf", "n.bin"))
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}", f"--defsym=CORE={T.CORE:#x}",
                            f"--defsym=NEWS={T.NEWS:#x}", f"--defsym=REQUEST_NEWS={T.REQUEST_NEWS:#x}",
                            f"--defsym=FLAG={T.FLAG:#x}", "-e", "news_poll", "-o", e, o], check=True)
            subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
            assert open(bn, "rb").read() == T.CODE_V1, "asm != embedded code"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
    print("  tool: round trip, foreign bytes refused, hook -> cave in its slot, asm = embedded code")


def overlap_test():
    """Every other iOS tool patched with its defaults: our bytes stay ours, theirs stay theirs."""
    import rr3_ios_build as B
    assert T in B.TOOLS, "rr3_ios_news_poll missing from rr3_ios_build.TOOLS"
    others = [t for t in B.TOOLS if t is not T]
    d = c.fake(B.TOOLS)
    skipped = []
    for t in others:
        ap = argparse.ArgumentParser()
        if hasattr(t, "add_args"):
            t.add_args(ap)
        ap.add_argument("--parts", default=",".join(t.DEFAULT_PARTS))
        a = ap.parse_args(EXTRA.get(t.NAME, []))
        try:
            c.patch(t, d, a.parts.split(","), a)
        except SystemExit as e:
            skipped.append(f"{t.NAME} ({e})")
    assert c.contents(T, d) == ""
    before = {t.NAME: c.contents(t, d) for t in others}
    c.patch(T, d, list(T.PARTS), u.args())
    assert c.contents(T, d) == "news-poll@v1"
    assert {t.NAME: c.contents(t, d) for t in others} == before
    c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert {t.NAME: c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools"
          + (f"; not patched here: {', '.join(skipped)}" if skipped else ""))


def main():
    tool_test()
    emu_test()
    overlap_test()
    print("rr3_ios_news_poll_test: OK")


if __name__ == "__main__":
    main()
