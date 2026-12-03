#!/usr/bin/env python3
"""Checks tools/rr3_rrtv_link.py on the develified library (issues #888,
#918):
- develified reads as develified, `contents()` gives '';
- the v2 cave words match tools/asm/rr3_rrtv_link.s when llvm-mc and
  ld.lld are installed (skipped otherwise);
- `patch` (v2) changes only the site word 0xa649fc and the cave
  0x987cd4..0x987d94, `contents()` gives rrtv-link@v2; `patch --version 1`
  changes only the site and 0xfed5d0..0xfed5fc and gives rrtv-link@v1;
  v1 -> v2 and v2 -> v1 give the same bytes as from develified;
- emulator, v2, content items: rr3://MultiplayerInvite/... (short and long
  form) calls the parser 0xcd8768 with x0 = string 2, then the manager
  getter 0x10ab9c4, then the dispatcher 0x14c7a7c with x0 = the manager,
  the parsed cmd and params and w3 = 0, frees the long-form strings
  (operator delete), never calls 0x1cbc61c, and returns through 0xa64a94;
  https://... calls only 0x1cbc61c; "rr3:/" (too short) and "RR3://" go
  to 0x1cbc61c (exact lowercase prefix only); empty opens nothing; video
  and live reach 0xa64a00; sp and x19..x29 unchanged;
- emulator (unicorn), v1, run from 0xa649f4 (the helper loads the item type)
  with x21 = the item's string 2 (libc++ std::string, helper+0x58):
  - develified, content (type 2) with a URL: reaches 0xa64a94, opens nothing;
  - patched, content with a short-form and a long-form URL: calls
    0x1cbc61c with x0 = string 2 (reads back as the URL), then 0xa64a94;
  - patched, content with an empty string 2: 0xa64a94, opens nothing;
  - patched, video and live (type 0/1): reaches the video path 0xa64a00;
  - sp and x19..x29 unchanged in every case;
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte.
It does not open a browser or the invite popup; only a test in game does (#259).

Usage: python3 tools/tests/rr3_rrtv_link_test.py (needs unicorn)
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
import rr3_rrtv_link as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_rrtv_link.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_rrtv_link.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

HELPER, HEAP, STACK = 0x10000000, 0x10100000, 0x10400000
HEAP2, MGR = 0x10200000, 0x13370000                # stub-made strings; the fake MainMenuManager
INVITE = "rr3://MultiplayerInvite/203.0.113.9:62001:123456:3000000000:6001:1"   # long form
STORE = "rr3://STORE/"                             # short form
SAVED = [getattr(A, f"UC_ARM64_REG_X{i}") for i in range(19, 30)]
SHORT = "https://site.example.org"            # 24 > 22: libc++ long form
TINY = "https://x.y/z"                         # 13: short form


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def put_string(mu, at, s):
    """A libc++ std::string at `at` holding s (short form when it fits)."""
    raw = s.encode()
    if len(raw) <= 22:
        mu.mem_write(at, bytes([len(raw) << 1]) + raw + b"\0" * (23 - len(raw)))
    else:
        mu.mem_write(HEAP, raw + b"\0")
        mu.mem_write(at, struct.pack("<QQQ", (len(raw) + 16) & ~15 | 1, len(raw), HEAP))


def read_string(mu, at):
    b0 = mu.mem_read(at, 1)[0]
    if b0 & 1:
        _, n, data = struct.unpack("<QQQ", mu.mem_read(at, 24))
        return bytes(mu.mem_read(data, n)).decode()
    return bytes(mu.mem_read(at + 1, b0 >> 1)).decode()


def write_string(mu, at, s, heap):
    """A libc++ std::string at `at`, as the real parser would make it."""
    raw = s.encode()
    if len(raw) <= 22:
        mu.mem_write(at, bytes([len(raw) << 1]) + raw + b"\0" * (23 - len(raw)))
    else:
        mu.mem_write(heap, raw + b"\0")
        mu.mem_write(at, struct.pack("<QQQ", (len(raw) + 16) & ~15 | 1, len(raw), heap))


def go(lib, item_type, url, calls=None):
    """Run the helper from 0xa649f4. Returns (where it ended, opened URL or
    None, registers ok). calls (a list) gets the v2 stub calls in order."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in (0xA64000, 0xFED000, 0x1CBC000, 0x987000):
        mu.mem_map(base, 0x2000)
        mu.mem_write(base, bytes(lib[base:base + 0x2000]))
    for base in (0xCD8000, 0x10AB000, 0x14C7000, 0x1E17000):    # stubs: never executed
        mu.mem_map(base, 0x2000)
    for base in (HELPER, HEAP, HEAP2, STACK):
        mu.mem_map(base, 0x10000)
    calls = [] if calls is None else calls
    sp = STACK + 0x8000
    mu.reg_write(A.UC_ARM64_REG_SP, sp)
    for i, r in enumerate(SAVED):
        mu.reg_write(r, 0x5A5A0000 + i)
    mu.reg_write(A.UC_ARM64_REG_X19, HELPER)
    mu.reg_write(A.UC_ARM64_REG_X21, HELPER + 0x58)
    mu.mem_write(HELPER + 0x30, struct.pack("<I", item_type))
    put_string(mu, HELPER + 0x58, url)
    seen = {"end": None, "url": None}

    def ret():
        mu.reg_write(A.UC_ARM64_REG_PC, mu.reg_read(A.UC_ARM64_REG_X30))

    def hook(mu, addr, size, _):
        x0, x1, x2 = (mu.reg_read(r) for r in (A.UC_ARM64_REG_X0, A.UC_ARM64_REG_X1, A.UC_ARM64_REG_X2))
        if addr == T.PARSE_LINK:
            assert x0 == HELPER + 0x58 and read_string(mu, x1) == "" and read_string(mu, x2) == ""
            calls.append(("parse", read_string(mu, x0)))
            cmd, _, params = read_string(mu, x0)[len("rr3://"):].partition("/")
            write_string(mu, x1, cmd, HEAP2)
            write_string(mu, x2, params, HEAP2 + 0x400)
            ret()
        elif addr == T.MAIN_MENU:
            calls.append(("menu",))
            mu.reg_write(A.UC_ARM64_REG_X0, MGR)
            ret()
        elif addr == T.DISPATCH:
            calls.append(("dispatch", x0, read_string(mu, x1), read_string(mu, x2),
                          mu.reg_read(A.UC_ARM64_REG_X3) & 0xFFFFFFFF))
            ret()
        elif addr == T.OP_DELETE:
            calls.append(("delete", x0))
            ret()
        elif addr == T.OPEN_EXT:
            assert seen["url"] is None, "opened twice"
            assert mu.reg_read(A.UC_ARM64_REG_X0) == HELPER + 0x58
            seen["url"] = read_string(mu, mu.reg_read(A.UC_ARM64_REG_X0))
            mu.reg_write(A.UC_ARM64_REG_PC, mu.reg_read(A.UC_ARM64_REG_X30))   # return from it
        elif addr in (T.DONE, T.VIDEO):
            seen["end"] = addr
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(0xA649F4, 0, count=300)
    regs = [0x5A5A0000 + i for i in range(11)]
    regs[0], regs[2] = HELPER, HELPER + 0x58
    regs_ok = (mu.reg_read(A.UC_ARM64_REG_SP) == sp
               and all(mu.reg_read(r) == regs[i] for i, r in enumerate(SAVED)))
    return seen["end"], seen["url"], regs_ok


def main():
    dev = bytes(T.load(DEVELIFIED))
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    if shutil.which("llvm-mc") and shutil.which("ld.lld"):
        with tempfile.TemporaryDirectory() as t:
            o, e = os.path.join(t, "r.o"), os.path.join(t, "r.elf")
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run(["ld.lld", "-Ttext=0x987cd4", "--defsym=OPEN_EXT=0x1cbc61c",
                            "--defsym=VIDEO=0xa64a00", "--defsym=DONE=0xa64a94",
                            "--defsym=PARSE_LINK=0xcd8768", "--defsym=MAIN_MENU=0x10ab9c4",
                            "--defsym=DISPATCH=0x14c7a7c", "--defsym=OP_DELETE=0x1e17b50",
                            "-e", "rrtv_link", "-o", e, o], check=True)
            elf = open(e, "rb").read()
            words = struct.pack(f"<{len(T.CAVE_V2)}I", *T.CAVE_V2)
            assert words in elf, "v2 cave words differ from tools/asm/rr3_rrtv_link.s"
    else:
        print("llvm-mc / ld.lld not found: asm rebuild skipped")

    def changed(a, b):
        assert len(a) == len(b)
        return {i for i in range(len(a)) if a[i] != b[i]}

    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, out, "--version", "1")
        new = open(out, "rb").read()
        allowed = set(range(T.SITE, T.SITE + 4)) | set(range(T.CAVE, T.CAVE_END))
        diff = changed(dev, new)
        assert diff and diff <= allowed, "v1: changes outside the sites"
        assert T.version_of(new) == 1 and T.contents(new) == "rrtv-link@v1"
        assert "patched v1" in run("check", out).stdout

        # v2 (the default)
        out2 = os.path.join(t, "p2.so")
        run("patch", DEVELIFIED, out2)
        new2 = open(out2, "rb").read()
        diff = changed(dev, new2)
        assert diff and diff <= set(range(T.SITE, T.SITE + 4)) | set(range(T.CAVE2, T.CAVE2_END)), \
            "v2: changes outside the sites"
        assert T.version_of(new2) == 2 and T.contents(new2) == "rrtv-link@v2"
        assert "patched v2" in run("check", out2).stdout
        up, down = os.path.join(t, "up.so"), os.path.join(t, "down.so")
        run("patch", out, up)                                       # v1 -> v2
        run("patch", out2, down, "--version", "1")                  # v2 -> v1
        assert open(up, "rb").read() == new2 and open(down, "rb").read() == new

        calls = []
        assert go(new2, 2, INVITE, calls) == (T.DONE, None, True)
        cmd = ("dispatch", MGR, "MultiplayerInvite", INVITE.split("/", 3)[3], 0)
        assert calls == [("parse", INVITE), ("menu",), cmd, ("delete", HEAP2 + 0x400)], calls  # params: long
        calls = []
        assert go(new2, 2, STORE, calls) == (T.DONE, None, True)
        assert calls == [("parse", STORE), ("menu",), ("dispatch", MGR, "STORE", "", 0)], calls  # short: no frees
        long_cmd = "rr3://" + "C" * 30 + "/x"
        calls = []
        assert go(new2, 2, long_cmd, calls) == (T.DONE, None, True)
        assert calls[-1] == ("delete", HEAP2) and len(calls) == 4, calls                   # cmd long, params short
        for other in (SHORT, TINY, "rr3:/", "RR3://STORE/", "rr3:x//"):
            calls = []
            assert go(new2, 2, other, calls) == (T.DONE, other, True), other
            assert calls == [], (other, calls)
        assert go(new2, 2, "") == (T.DONE, None, True)
        assert go(new2, 0, "abc") == (T.VIDEO, None, True)
        assert go(new2, 1, INVITE) == (T.VIDEO, None, True)
        assert go(new, 2, STORE) == (T.DONE, STORE, True)            # v1: rr3:// went to Android

        assert go(dev, 2, SHORT) == (T.DONE, None, True)
        assert go(dev, 2, "") == (T.DONE, None, True)
        assert go(dev, 0, "abc") == (T.VIDEO, None, True)
        assert go(new, 2, SHORT) == (T.DONE, SHORT, True)
        assert go(new, 2, TINY) == (T.DONE, TINY, True)
        assert go(new, 2, "") == (T.DONE, None, True)
        assert go(new, 0, "abc") == (T.VIDEO, None, True)
        assert go(new, 1, SHORT) == (T.VIDEO, None, True)

        gz = os.path.join(t, "p.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == new2
        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.SITE, 0xD503201F)
        badp = os.path.join(t, "bad.so")
        open(badp, "wb").write(bad)
        run("check", badp, ok=False)
        back = os.path.join(t, "back.so")
        run("patch", out, back, "--restore")
        assert open(back, "rb").read() == dev
        run("patch", out2, back, "--restore")
        assert open(back, "rb").read() == dev
    print("all checks passed")


if __name__ == "__main__":
    main()
