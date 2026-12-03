#!/usr/bin/env python3
"""Checks tools/rr3_offline.py v1 (issue #309). Part of Project
Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
supported by Electronic Arts.

1. The tool: `patch` refuses a lib without rr3_debug_menu.py settings v5;
   on top of it, `check` and `contents()` read "offline"; `--restore` gives
   the settings-v5 lib back byte for byte.
2. Each hook of the patched lib runs in an arm64 emulator (unicorn:
   `python3 -m pip install unicorn`) from its site, with the PRR|Offline
   byte (behind GOT 0x1f6e5e0) 0 and 1:
   H1 0x1cd59b0  w8 = the request's load-only byte, or 1 when offline;
   H2 0x1ce1c5c  x21 = x0; offline, the queued request's URL (libc++ string
                 at +0x10, long and short) becomes http://127.0.0.1:1/;
                 online it is untouched;
   H3 0x1cf53a8  returns the state (w19), or 1 when offline; x19/x20 and sp
                 restored as the getter's own epilogue does;
   H4 0xbb0f00   x20 = the host (x1), or "127.0.0.1" when offline; x8 (the
                 stack cookie) untouched;
   H5 0x1cbfefc  a cached MAC (x8 != 0) returns it (0x1cc0030); none: online
                 calls Java (0x1cbff00), offline returns the empty cache.
It does not show what the game does with a refused request; only a test
in game does (issue #259).

Usage: python3 tools/tests/rr3_offline_test.py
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
TOOLS = os.path.join(HERE, "..")
sys.path.insert(0, TOOLS)
import rr3_offline as O  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(TOOLS, "..", "game", "develified-libRealRacing3.so.gz")
tmp = tempfile.mkdtemp()
dm5, off, back, bare = (os.path.join(tmp, n) for n in ("dm5.so", "off.so", "back.so", "bare.so"))


def tool(*args, ok=True):
    r = subprocess.run([sys.executable] + list(args), capture_output=True, text=True)
    assert (r.returncode == 0) == ok, (args, r.stdout, r.stderr)
    return r.stdout + r.stderr


# 1. the tool
tool(os.path.join(TOOLS, "rr3_debug_menu.py"), "patch", LIB, dm5, "--limited")
assert "needs rr3_debug_menu.py settings v5" in tool(os.path.join(TOOLS, "rr3_offline.py"), "patch", LIB, bare,
                                                     ok=False)
tool(os.path.join(TOOLS, "rr3_offline.py"), "patch", dm5, off)
assert "patched v1" in tool(os.path.join(TOOLS, "rr3_offline.py"), "check", off)
assert O.contents(O.load(off)) == "offline" and O.contents(O.load(dm5)) == ""
assert O.contents(bytearray(gzip.open(LIB).read())) == ""
tool(os.path.join(TOOLS, "rr3_offline.py"), "patch", off, back, "--restore")
assert open(back, "rb").read() == open(dm5, "rb").read()

# 2. the hooks
lib = open(off, "rb").read()
mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
size = (len(lib) + 0xFFF) & ~0xFFF
mu.mem_map(0, size)
mu.mem_write(0, lib)                     # code segment: file offset == address
FLAG = 0x70000000                        # the PRR|Offline byte
mu.mem_map(FLAG, 0x1000)
mu.mem_write(0x1F6E5E0, struct.pack("<Q", FLAG))
STK = 0x80000000
mu.mem_map(STK - 0x10000, 0x10000)
HEAP = 0x60000000
mu.mem_map(HEAP, 0x10000)
END = 0xDEAD0000
mu.mem_map(END, 0x1000)


def reg(n):
    return getattr(R, "UC_ARM64_REG_" + n)


def run(start, stops, regs, flag):
    mu.mem_write(FLAG, bytes([flag]))
    mu.reg_write(reg("SP"), STK - 0x100)
    mu.reg_write(reg("X30"), END)
    for k, v in regs.items():
        mu.reg_write(reg(k), v)
    hit = []

    def stop(uc, addr, size, u):
        if addr in stops:
            hit.append(addr)
            uc.emu_stop()
    h = mu.hook_add(1 << 2, stop)        # UC_HOOK_CODE
    mu.emu_start(start, END, count=200)
    mu.hook_del(h)
    pc = hit[0] if hit else mu.reg_read(reg("PC"))
    return pc, {k: mu.reg_read(reg(k)) for k in ("X0", "X8", "X19", "X20", "X21", "SP")}


def cstr(a):
    b = bytes(mu.mem_read(a, 64))
    return b[:b.index(b"\0")].decode()


# H1
REQ = HEAP
for loadonly in (0, 1):
    for flag in (0, 1):
        mu.mem_write(REQ + 0x21, bytes([loadonly]))
        pc, r = run(0x1CD59B0, {0x1CD59B4}, {"X20": REQ, "X8": 7}, flag)
        assert pc == 0x1CD59B4 and r["X8"] & 0xFF == (loadonly | flag), (loadonly, flag, r)

# H2: long URL (heap text), short URL (inside the string)
URL = "http://servers.example.org:62002/rr3/live/CC_Sync.php"
Q, TEXT = HEAP + 0x1000, HEAP + 0x2000
for flag in (0, 1):
    cap = 64
    mu.mem_write(Q + 0x10, struct.pack("<QQQ", cap | 1, len(URL), TEXT))
    mu.mem_write(TEXT, URL.encode() + b"\0" + b"Z" * 8)
    pc, r = run(0x1CE1C5C, {0x1CE1C60}, {"X0": 0x1234, "X1": Q}, flag)
    assert pc == 0x1CE1C60 and r["X21"] == 0x1234 and r["X0"] == 0x1234
    cap_, n, text = struct.unpack("<QQQ", mu.mem_read(Q + 0x10, 24))
    want = "http://127.0.0.1:1/" if flag else URL
    assert (cap_, text) == (cap | 1, TEXT) and n == len(want) and cstr(TEXT) == want, (flag, n, cstr(TEXT))
    short = "http://a.b/time"                                        # 15 chars: libc++ short string
    mu.mem_write(Q + 0x10, bytes([len(short) << 1]) + short.encode() + b"\0" * (23 - len(short)))
    run(0x1CE1C5C, {0x1CE1C60}, {"X0": 1, "X1": Q}, flag)
    head = bytes(mu.mem_read(Q + 0x10, 24))
    got = head[1:1 + (head[0] >> 1)].decode()
    assert got == ("http://127.0.0.1:1/" if flag else short) and head[1 + (head[0] >> 1)] == 0, (flag, head)

# H3: the getter's frame: [sp] = x20, x19 saved by its prologue
for flag in (0, 1):
    mu.reg_write(reg("SP"), STK - 0x100)
    sp = STK - 0x200
    mu.mem_write(sp, struct.pack("<QQ", 0xAAAA, 0xBBBB))

    def h3(flag=flag, sp=sp):
        mu.mem_write(FLAG, bytes([flag]))
        mu.reg_write(reg("SP"), sp)
        mu.reg_write(reg("X30"), END)
        mu.reg_write(reg("X19"), 6)
        mu.emu_start(0x1CF53A8, END, count=50)
        return (mu.reg_read(reg("X0")) & 0xFFFFFFFF, mu.reg_read(reg("X19")), mu.reg_read(reg("X20")),
                mu.reg_read(reg("SP")))
    assert h3() == ((1 if flag else 6), 0xBBBB, 0xAAAA, sp + 0x20), (flag, h3())

# H4
HOST = HEAP + 0x3000
mu.mem_write(HOST, b"servers.example.org\0")
for flag in (0, 1):
    pc, r = run(0xBB0F00, {0xBB0F04}, {"X1": HOST, "X8": 0xC00C1E}, flag)
    assert pc == 0xBB0F04 and r["X8"] == 0xC00C1E
    assert cstr(r["X20"]) == ("127.0.0.1" if flag else "servers.example.org"), (flag, cstr(r["X20"]))
    assert (r["X20"] == HOST) == (not flag)

# H5
for cached in (0, 12):
    for flag in (0, 1):
        pc, _ = run(0x1CBFEFC, {0x1CBFF00, 0x1CC0030}, {"X8": cached}, flag)
        java = not cached and not flag
        assert pc == (0x1CBFF00 if java else 0x1CC0030), (cached, flag, hex(pc))

print("all checks passed")
