#!/usr/bin/env python3
"""Checks tools/rr3_browser_links.py (v1) on the develified library
(unicorn: `python3 -m pip install unicorn`). Part of Project
Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
supported by Electronic Arts.

- develified reads as develified, `contents()` gives '' and
  'browser-rr3@v1'; `patch` changes only the site and the cave slice;
  patching twice gives the same bytes; `--restore` gives back the
  develified library byte for byte; a library with the site changed is
  refused;
- the lib's own LoadShouldStartCallback (0x1cbbaa0) runs in an emulator
  with a fake browser (no hook at +0x60, close slot at vtable +0x50) and
  the parser 0xcd8768, MainMenuManager getter 0x10ab9c4, dispatcher
  0x14c7a7c and operator delete stubbed:
  - an rr3:// link (short and long libc++ strings) calls the parser with
    the URL and two empty strings, the dispatcher with the manager, those
    two strings and 0, frees exactly the heap strings the parser made,
    closes the browser once, and returns 0 with sp and every callee-saved
    register as on entry (the function's own epilogue and stack guard);
  - https://, close://, externalbrowser://, "", "rr3:/", "rr3:x//",
    "rr3//" and "RR3://" (upper case is not ours) reach 0x1cbbaec with
    x8 = 0x1fc6000 and the same registers as the develified lib, calling
    none of the stubs (the original code goes on from there).
It does not show the dispatcher opens the invite popup from the browser
(the debug menu's Enter Deep Link does the same calls) or that the UI
thread is safe for it; only a test in game does (#492).

Usage: python3 tools/tests/rr3_browser_links_test.py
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
import rr3_browser_links as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_browser_links.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

FUNC, BACK, RET_FALSE = 0x1CBBAA0, 0x1CBBAEC, 0x1CBBE60
PARSE, MAIN_MENU, DISPATCH, OP_DELETE = 0xCD8768, 0x10AB9C4, 0x14C7A7C, 0x1E17B50
STACK, HEAP, TLS = 0x10000000, 0x20000000, 0x30000000
BROWSER, VTABLE, URL, MGR = HEAP, HEAP + 0x100, HEAP + 0x200, HEAP + 0x300
CLOSE, DONE = 0x40000000, 0x40000100          # fake close slot, return address
STRS = HEAP + 0x1000                          # heap strings the fake parser makes
CALLEE = [19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29]


def run_tool(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def reg(n):
    return getattr(R, f"UC_ARM64_REG_X{n}")


def put_string(mu, at, s, heap_at):
    """A libc++ std::string at `at`: short (<= 22 bytes) inline, else long at heap_at."""
    b = s.encode()
    if len(b) <= 22:
        mu.mem_write(at, bytes([len(b) << 1]) + b + bytes(23 - len(b)))
    else:
        mu.mem_write(heap_at, b + b"\0")
        mu.mem_write(at, struct.pack("<QQQ", ((len(b) + 16) & ~15) | 1, len(b), heap_at))


def get_string(mu, at):
    flag = mu.mem_read(at, 1)[0]
    if flag & 1:
        size, data = struct.unpack("<QQ", bytes(mu.mem_read(at + 8, 16)))
        return bytes(mu.mem_read(data, size)).decode(), data
    return bytes(mu.mem_read(at + 1, flag >> 1)).decode(), None


def run_callback(lib, url, stop_at_back=False):
    """Run 0x1cbbaa0(browser, ?, url). Returns (calls, regs, w0)."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    size = (max(len(lib), 0x1FD0000) + 0xFFF) & ~0xFFF
    mu.mem_map(0, size)
    mu.mem_write(0, bytes(lib))
    for base in (STACK, HEAP, TLS, CLOSE & ~0xFFF):
        mu.mem_map(base, 0x10000)
    mu.reg_write(R.UC_ARM64_REG_TPIDR_EL0, TLS)
    mu.mem_write(TLS + 0x28, struct.pack("<Q", 0x5AFEC0DE5AFEC0DE))   # stack guard
    mu.mem_write(BROWSER, struct.pack("<Q", VTABLE) + bytes(0x80))     # +0x60 = 0: no hook
    mu.mem_write(VTABLE + 0x50, struct.pack("<Q", CLOSE))
    put_string(mu, URL, url, HEAP + 0x800)
    sp = STACK + 0x8000
    mu.reg_write(R.UC_ARM64_REG_SP, sp)
    for n in CALLEE:
        mu.reg_write(reg(n), 0x1111 * (n + 1))
    mu.reg_write(reg(0), BROWSER)
    mu.reg_write(reg(1), 0xDEAD)
    mu.reg_write(reg(2), URL)
    mu.reg_write(reg(30), DONE)
    calls = []
    made = []

    def ret(uc):
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(reg(30)))

    def hook(uc, addr, _size, _data):
        if addr == PARSE:
            u, _ = get_string(uc, uc.reg_read(reg(0)))
            c, p = uc.reg_read(reg(1)), uc.reg_read(reg(2))
            assert get_string(uc, c) == ("", None) and get_string(uc, p) == ("", None), "outputs not empty"
            rest = u[len("rr3://"):]
            cmd, _, params = rest.partition("/")
            put_string(uc, c, cmd, STRS)
            put_string(uc, p, params, STRS + 0x400)
            made.extend(at for x, at in ((cmd, STRS), (params, STRS + 0x400)) if len(x.encode()) > 22)
            calls.append(("parse", u))
            ret(uc)
        elif addr == MAIN_MENU:
            calls.append(("main_menu",))
            uc.reg_write(reg(0), MGR)
            ret(uc)
        elif addr == DISPATCH:
            calls.append(("dispatch", uc.reg_read(reg(0)), get_string(uc, uc.reg_read(reg(1)))[0],
                          get_string(uc, uc.reg_read(reg(2)))[0], uc.reg_read(R.UC_ARM64_REG_W3)))
            ret(uc)
        elif addr == OP_DELETE:
            calls.append(("delete", uc.reg_read(reg(0))))
            ret(uc)
        elif addr == CLOSE:
            calls.append(("close", uc.reg_read(reg(0))))
            ret(uc)
        elif addr == BACK and stop_at_back:
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(FUNC, DONE, count=5000)
    regs = {n: mu.reg_read(reg(n)) for n in CALLEE + [8]}
    regs["sp"] = mu.reg_read(R.UC_ARM64_REG_SP)
    regs["pc"] = mu.reg_read(R.UC_ARM64_REG_PC)
    return calls, regs, mu.reg_read(R.UC_ARM64_REG_W0), made, sp


def main():
    if not os.path.exists(DEVELIFIED):
        sys.exit(f"missing {DEVELIFIED}")
    dev = T.load(DEVELIFIED)
    assert T.version_of(dev) == 0 and T.contents(dev) == ""
    with tempfile.TemporaryDirectory() as d:
        out, again, back = (os.path.join(d, f) for f in ("p.so", "p2.so", "r.so"))
        run_tool("patch", DEVELIFIED, out)
        lib = T.load(out)
        assert T.version_of(lib) == 1 and T.contents(lib) == "browser-rr3@v1"
        assert "patched v1" in run_tool("check", out).stdout
        diff = [i for i in range(len(dev)) if dev[i] != lib[i]] if len(dev) == len(lib) else None
        allowed = set(range(T.SITE, T.SITE + 4)) | set(range(T.CAVE, T.CAVE + 4 * len(T.CAVE_V1)))
        assert diff is not None and set(diff) <= allowed and T.SITE in diff, "changed outside site/cave"
        run_tool("patch", out, again)
        assert T.load(again) == lib, "patching twice must give the same bytes"
        run_tool("patch", out, back, "--restore")
        assert T.load(back) == dev, "--restore must give the develified library back"
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.SITE, 0xD503201F)
        open(os.path.join(d, "bad.so"), "wb").write(bad)
        run_tool("check", os.path.join(d, "bad.so"), ok=False)

    # rr3:// links: dispatched, freed, browser closed, return false
    for url, cmd, params, longs in [
            ("rr3://MultiplayerInvite/1.2.3.4:62001:5:6:6001:1", "MultiplayerInvite", "1.2.3.4:62001:5:6:6001:1", 1),
            ("rr3://STORE/", "STORE", "", 0),
            ("rr3://g/x", "g", "x", 0)]:
        calls, regs, w0, made, sp = run_callback(lib, url)
        assert len(made) == longs, (url, made)
        names = [c[0] for c in calls]
        assert names[:3] == ["parse", "main_menu", "dispatch"] and names[-1] == "close", (url, calls)
        assert calls[0] == ("parse", url)
        assert calls[2] == ("dispatch", MGR, cmd, params, 0), (url, calls[2])
        assert sorted(c[1] for c in calls if c[0] == "delete") == sorted(made), (url, calls, made)
        assert names.count("close") == 1 and calls[-1][1] == BROWSER
        assert regs["pc"] == DONE and w0 == 0, (url, hex(regs["pc"]), w0)
        assert regs["sp"] == sp and all(regs[n] == 0x1111 * (n + 1) for n in CALLEE), (url, regs)
    # a long cmd and a long params: both freed
    long_cmd = "MULTIPLAYERINVITE" + "X" * 10
    calls, regs, w0, made, sp = run_callback(lib, f"rr3://{long_cmd}/{'9' * 30}")
    assert sorted(c[1] for c in calls if c[0] == "delete") == [STRS, STRS + 0x400] and w0 == 0, calls

    # anything else: back to 0x1cbbaec as the develified lib, no stubs called
    for url in ["https://site.example.org/dashboard/", "close://",
                "externalbrowser://site.example.org/dashboard/#join=rr3://x", "", "rr3:/", "rr3:x//",
                "rr3//abc", "RR3://STORE/", "https://site.example.org/dashboard/?" + "a" * 60]:
        c1, r1, _, _, _ = run_callback(lib, url, stop_at_back=True)
        c0, r0, _, _, _ = run_callback(dev, url, stop_at_back=True)
        assert c1 == [] and c0 == [], (url, c1)
        assert r1["pc"] == BACK and r0["pc"] == BACK, (url, hex(r1["pc"]))
        assert r1[8] == 0x1FC6000 and r1 == r0, (url, r1, r0)
    print("ok")


if __name__ == "__main__":
    main()
