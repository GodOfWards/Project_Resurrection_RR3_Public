#!/usr/bin/env python3
"""Checks tools/rr3_update_link.py on the develified library (issue #783):
- develified reads as develified, `contents()` gives '';
- the cave words match tools/asm/rr3_update_link.s when llvm-mc and ld.lld
  are installed (skipped otherwise);
- `patch` changes only the 2 site words and the cave 0xfed480..0xfed4cc,
  `contents()` gives update-link@v1, `check` reads it as patched;
- emulator (unicorn), develified and patched:
  - Update Now (functor call 0x13c1568, "NEW UPDATE AVAILABLE"): both store
    the callout number at character+0xfc8; develified then goes to the
    store redirect 0x12babbc, patched calls 0x1cbc61c with a libc++
    std::string holding https://site.example.org/update and returns to
    the functor's caller with sp, x19..x29 unchanged;
  - Update Required OK (the `bl` at 0x13c117c): develified calls 0x12babbc,
    patched calls 0x1cbc61c with the same string and comes back to
    0x13c1180 with sp and callee-saved registers unchanged;
- a gzipped OUT reads back the same; unexpected bytes are refused;
- `patch --restore` gives back the develified library byte for byte;
- --url (#1354): the default output is byte for byte the one before the
  option (sha256 pinned); a 31-character URL (the limit) is written with
  its length in the capacity and size movs, `check` reads it back, and the
  emulator opens it from both popups; 32 characters, no scheme or a space
  are refused and OUT is not written; a shorter URL over a longer one
  leaves zeros after it.
It does not open a browser; only a test in game does (#259).

Usage: python3 tools/tests/rr3_update_link_test.py (needs unicorn)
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
import rr3_update_link as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_update_link.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_update_link.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

FUNCTOR, CHAR, STACK, RET = 0x10000000, 0x10100000, 0x10400000, 0x10800000
# sha256 of `patch DEVELIFIED OUT` before --url existed (#1354): the default stays byte for byte.
DEFAULT_SHA256 = "183ca5cce790c0d38090cf9195a004b0b4574b29552e94d4fd4a5afcea62ece1"
URL31 = "https://rr3.example.org/upd/abc"
SAVED = [getattr(A, f"UC_ARM64_REG_X{i}") for i in range(19, 30)]


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def machine(lib):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base in (0x13C1000, 0x12BA000, 0xFED000, 0x1CBC000):
        mu.mem_map(base, 0x2000)
        mu.mem_write(base, bytes(lib[base:base + 0x2000]))
    for base in (FUNCTOR, CHAR, STACK, RET):
        mu.mem_map(base, 0x10000)
    return mu


def go(lib, start, stop_ret, setup):
    """Run from start; stop at 0x12babbc (store), 0x1cbc61c (opener, then
    'return' from it to its caller) or stop_ret. Returns (what, url, regs ok)."""
    mu = machine(lib)
    sp = STACK + 0x8000
    mu.reg_write(A.UC_ARM64_REG_SP, sp)
    for i, r in enumerate(SAVED):
        mu.reg_write(r, 0x5A5A0000 + i)
    setup(mu)
    seen = {"what": None, "url": None}

    def hook(mu, addr, size, _):
        if addr == T.STORE:
            seen["what"] = "store"
            mu.emu_stop()
        elif addr == T.OPEN_EXT:
            s = mu.reg_read(A.UC_ARM64_REG_X0)
            cap, n, data = struct.unpack("<QQQ", mu.mem_read(s, 24))
            assert cap & 1 and cap > n, (cap, n)
            seen["url"] = bytes(mu.mem_read(data, n + 1))
            seen["what"] = "open"
            mu.reg_write(A.UC_ARM64_REG_PC, mu.reg_read(A.UC_ARM64_REG_X30))   # return from it
        elif addr == stop_ret:
            seen["what"] = seen["what"] or "returned"
            seen["back"] = True
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(start, stop_ret, count=200)
    if mu.reg_read(A.UC_ARM64_REG_PC) == stop_ret:      # unicorn stops before hooking `until`
        seen["what"] = seen["what"] or "returned"
        seen["back"] = True
    regs_ok = (mu.reg_read(A.UC_ARM64_REG_SP) == sp
               and all(mu.reg_read(r) == 0x5A5A0000 + i for i, r in enumerate(SAVED)))
    return seen, regs_ok, mu


def update_now(lib):
    def setup(mu):
        mu.mem_write(FUNCTOR, struct.pack("<QQI", 0, CHAR, 10057))       # vptr, character, number
        mu.reg_write(A.UC_ARM64_REG_X0, FUNCTOR)
        mu.reg_write(A.UC_ARM64_REG_X30, RET)
    seen, regs_ok, mu = go(lib, 0x13C1568, RET, setup)
    assert struct.unpack("<I", mu.mem_read(CHAR + 0xFC8, 4))[0] == 10057
    return seen, regs_ok


def required_ok(lib):
    def setup(mu):
        mu.reg_write(A.UC_ARM64_REG_X30, 0xDEAD)
    return go(lib, 0x13C117C, 0x13C1180, setup)[:2]


def main():
    dev = bytes(T.load(DEVELIFIED))
    assert T.version_of(dev) == 0 and T.contents(dev) == ""

    if shutil.which("llvm-mc") and shutil.which("ld.lld"):
        with tempfile.TemporaryDirectory() as t:
            o, e = os.path.join(t, "u.o"), os.path.join(t, "u.elf")
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run(["ld.lld", "-Ttext=0xfed480", "--defsym=OPEN_EXT=0x1cbc61c",
                            "-e", "update_link", "-o", e, o], check=True)
            elf = open(e, "rb").read()
            words = struct.pack(f"<{len(T.CAVE_V1)}I", *T.CAVE_V1)
            assert words in elf, "cave words differ from tools/asm/rr3_update_link.s"
    else:
        print("llvm-mc / ld.lld not found: asm rebuild skipped")

    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, out)
        new = open(out, "rb").read()
        diff = [i for i in range(len(dev)) if dev[i] != new[i]] if len(dev) == len(new) else None
        allowed = set()
        for a, _, _ in T.SITES:
            allowed |= set(range(a, a + 4))
        allowed |= set(range(T.CAVE, T.CAVE_END))
        assert diff is not None and set(diff) <= allowed and len(diff) > 0, "changes outside the sites"
        assert T.version_of(new) == 1 and T.contents(new) == "update-link@v1"
        assert "patched v1" in run("check", out).stdout

        url = T.URL.encode() + b"\0"
        s, ok = update_now(dev)
        assert s["what"] == "store", s
        s, ok = update_now(new)
        assert s["what"] == "open" and s["url"] == url and s.get("back") and ok, (s, ok)
        s, ok = required_ok(dev)
        assert s["what"] == "store", s
        s, ok = required_ok(new)
        assert s["what"] == "open" and s["url"] == url and s.get("back") and ok, (s, ok)

        gz = os.path.join(t, "p.so.gz")
        run("patch", DEVELIFIED, gz)
        assert gzip.decompress(open(gz, "rb").read()) == new
        bad = bytearray(dev)
        struct.pack_into("<I", bad, 0x13C1574, 0xD503201F)
        badp = os.path.join(t, "bad.so")
        open(badp, "wb").write(bad)
        run("check", badp, ok=False)
        back = os.path.join(t, "back.so")
        run("patch", out, back, "--restore")
        assert open(back, "rb").read() == dev

        # --url (#1354)
        assert hashlib.sha256(new).hexdigest() == DEFAULT_SHA256, "default output changed"
        assert len(URL31) == T.URL_MAX == 31
        u = os.path.join(t, "u.so")
        run("patch", DEVELIFIED, u, "--url", URL31)
        lib = open(u, "rb").read()
        diff = [i for i in range(len(dev)) if dev[i] != lib[i]]
        assert set(diff) <= allowed
        assert T.version_of(lib) == 1 and T.url_of(lib) == URL31 and T.contents(lib) == "update-link@v1 url=" + URL31   # #1358
        assert f"open {URL31})" in run("check", u).stdout
        cave = struct.unpack_from("<19I", lib, T.CAVE)
        assert cave[3] == 0xD2800008 | (((31 + 1 + 16) & ~15) | 1) << 5 and cave[4] == 0xD280000A | 31 << 5
        for s, ok in (update_now(lib), required_ok(lib)):
            assert s["what"] == "open" and s["url"] == URL31.encode() + b"\0" and s.get("back") and ok, (s, ok)
        short = os.path.join(t, "short.so")
        run("patch", u, short, "--url", "http://a.io")          # over a longer URL: zeros after it
        lib = open(short, "rb").read()
        assert T.url_of(lib) == "http://a.io" and lib[T.URL_AT + 11:T.CAVE_END] == bytes(T.URL_SIZE - 11)
        s, ok = update_now(lib)
        assert s["url"] == b"http://a.io\0" and ok, s
        import rr3_no_gplay as NG                                # #1358: a custom URL still counts
        assert NG.has_update_link(lib) and NG.has_update_link(new)
        q = os.path.join(t, "q.so")                             # quotes stay allowed (copied slot)
        run("patch", DEVELIFIED, q, "--url", 'https://a.io/"q\'')
        assert T.url_of(open(q, "rb").read()) == 'https://a.io/"q\''
        for bad_url in (URL31 + "x", "rr3.example.org/update", "https://rr3.example.org/a b", "https://",
                        "http:///update"):
            no = os.path.join(t, "no.so")
            r = run("patch", DEVELIFIED, no, "--url", bad_url, ok=False)
            assert "--url" in r.stderr and not os.path.exists(no), (bad_url, r.stderr)
        run("patch", short, back, "--restore")
        assert open(back, "rb").read() == dev
    print("all checks passed")


if __name__ == "__main__":
    main()
