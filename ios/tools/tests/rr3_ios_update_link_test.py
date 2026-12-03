#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_update_link.py (the iOS port of
tools/rr3_update_link.py v1, `update-link@v1`, issue #783) on a synthetic
file, then runs the game's own code at both sites in an arm64 emulator
(unicorn), with the original words (read from the i00 file, written below)
and with the patch. No game file needed.

- the tool: i00 bytes read as original; patching gives 'update-link@v1'
  (the default URL, its bytes pinned by sha256) or 'update-link@v1 url=URL'
  (`--url`, #1366; at the 207-character limit too); patching again,
  also with another URL, is fine; --restore gives the original bytes
  back; a file with a site overwritten or a broken cave is refused; bad
  URLs (no scheme, no host, spaces, ';', too long) are refused; the hooks reach the
  cave; the cave fills this tool's slot only; the embedded code is what the
  asm file builds (when llvm-mc, ld.lld and llvm-objcopy are installed);
- emulator, Update Now (0x1007245ac..0x1007245bc, entered from a made-up
  caller with x0 = the popup's function object): i00 stores the version
  ([x0+0x10] -> [[x0+8]+0xfc8]) and reaches the store redirect 0x1005ebd1c;
  patched stores the version, calls cc::LaunchExternalBrowser 0x10170a87c
  once with a long std::string whose data is the URL and whose size is its
  length, and returns to the caller with x19..x29 and sp kept;
- emulator, Update Required OK (the `bl` at 0x10072419c): patched returns
  to 0x1007241a0 the same way, for the default URL and a 207-character
  one.
It does not open a browser; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_update_link_test.py (needs unicorn)
"""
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
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_update_link as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_update_link.s")
GAME_CODE = {
    0x1007245AC: bytes.fromhex("080440f9091040b909c90fb9d91dfb17"),   # Update Now handler
    0x10072419C: bytes.fromhex("e01efb97f45f4039"),                   # bl store; ldrb w20,[sp,#0x17]
}
for a, old, _ in T.SITES:
    base = max(k for k in GAME_CODE if k <= a)
    assert GAME_CODE[base][a - base:a - base + 4] == old, hex(a)
CALLER, OBJ, HEAP, STK = 0x100AF0000, 0x20000000, 0x20100000, 0x20200000
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731


def emu(patched, url, start, ret):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    pages = sorted({a & ~0xFFFF for a in GAME_CODE} | {T.CAVE & ~0xFFFF, T.STORE & ~0xFFFF, T.EXT & ~0xFFFF,
                                                       CALLER & ~0xFFFF})
    for p in pages:
        mu.mem_map(p, 0x10000)
    for base in (OBJ, HEAP, STK):
        mu.mem_map(base, 0x10000)
    for a, w in GAME_CODE.items():
        mu.mem_write(a, w)
    if patched:
        for a, _, new in T.SITES:
            mu.mem_write(a, new)
        mu.mem_write(T.CAVE, T.cave(url))
    mu.mem_write(OBJ + 8, struct.pack("<Q", HEAP))
    mu.mem_write(OBJ + 0x10, struct.pack("<I", 7470))
    sp = STK + 0x8000
    mu.reg_write(A.UC_ARM64_REG_SP, sp)
    for i in range(19, 30):
        mu.reg_write(X(i), 0x5A5A0000 + i)
    mu.reg_write(X(0), OBJ)
    mu.reg_write(X(30), ret)
    got = {"ext": []}

    def hook(m, addr, size, _):
        if addr == T.EXT:
            s = m.reg_read(X(0))
            data, n, cap = struct.unpack("<QQQ", m.mem_read(s, 24))
            got["ext"].append((bytes(m.mem_read(data, n + 1)), n, cap))
            for i in range(1, 19):
                m.reg_write(X(i), 0xBAD00000 + i)
            m.reg_write(A.UC_ARM64_REG_PC, m.reg_read(X(30)))
        elif addr == T.STORE:
            got["store"] = True
            m.emu_stop()
        elif addr == ret:
            got.update(sp=m.reg_read(A.UC_ARM64_REG_SP), regs=[m.reg_read(X(i)) for i in range(19, 29)])
            m.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(start, 0, count=2000)
    got["version"] = struct.unpack("<I", mu.mem_read(HEAP + 0xFC8, 4))[0]
    got["sp0"] = sp
    return got


def check_open(g, url):
    assert g.get("store") is None and len(g["ext"]) == 1, g
    data, n, cap = g["ext"][0]
    assert data == url.encode() + b"\0" and n == len(url) and cap >> 63 == 1 and (cap & 0xFFFF) > n, g
    assert g["sp"] == g["sp0"] and g["regs"] == [0x5A5A0000 + i for i in range(19, 29)], g


DEFAULT_SHA256 = "626b34d0993de081cfff1e9fb12b5a54d2704deaed109b9f463383eb717e53b2"   # v1.0's bytes


def tool_test():
    u.round_trip(T, u.args(url=T.URL), "update-link@v1")
    assert u.default_sha256(T, u.args(url=T.URL)) == DEFAULT_SHA256, "default bytes changed"
    other = "https://example.org/rr3?x=1"
    d = u.round_trip(T, u.args(url=other), f"update-link@v1 url={other}")
    at_limit = "https://example.org/" + "a" * (T.MAX_URL - 20)
    assert len(at_limit) == T.MAX_URL == 207
    u.round_trip(T, u.args(url=at_limit), f"update-link@v1 url={at_limit}")
    u.refuses(lambda: T.cave(at_limit + "a"), "208 characters")
    u.foreign(T)
    c.patch(T, d, ["update-link"], u.args(url=other))
    c.patch(T, d, ["update-link"], u.args(url=T.URL))          # another URL over a patched file
    assert c.contents(T, d) == "update-link@v1"
    bad = bytearray(d)
    c.put(bad, T.CAVE + 0x30, b"X")                             # URL no longer matches the size word
    assert c.contents(T, bad) is None
    for url in ("site.example.org/ios/", "https://a b", "https://a;b", "https://" + "a" * 200, "https:///x",
                "https://"):
        try:
            T.cave(url)
        except SystemExit:
            continue
        raise AssertionError(f"accepted {url!r}")
    assert len(T.cave("https://" + "a" * (T.MAX_URL - 8))) == T.CAVE_END - T.CAVE
    for at, _, new in T.SITES:
        w = struct.unpack("<I", new)[0]
        assert w & 0x7C000000 == 0x14000000 and at + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == T.CAVE
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        with tempfile.TemporaryDirectory() as tmp:
            o, e, bn = (os.path.join(tmp, n) for n in ("u.o", "u.elf", "u.bin"))
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}", f"--defsym=EXT={T.EXT:#x}", "-e", "update_link",
                            "-o", e, o], check=True)
            subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
            built = open(bn, "rb").read()
            assert T.cave(T.URL).startswith(built.rstrip(b"\0") + b"\0"), "asm != embedded code"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
    print("  tool: round trips (default URL and --url), bad URLs and foreign bytes refused, "
          "hooks -> cave, asm = embedded code")


def emu_test():
    g = emu(False, T.URL, 0x1007245AC, CALLER)
    assert g.get("store") and g["version"] == 7470 and not g["ext"]
    long_url = "https://" + "b" * (T.MAX_URL - 8)
    for url in (T.URL, "https://site.example.org/update", long_url):
        g = emu(True, url, 0x1007245AC, CALLER)
        assert g["version"] == 7470
        check_open(g, url)
        g = emu(True, url, 0x10072419C, 0x1007241A0)
        check_open(g, url)
    print("  Update Now / Update Required OK: i00 -> store redirect; patched -> the browser with the URL, "
          "back to the caller")


def main():
    tool_test()
    emu_test()
    print("rr3_ios_update_link_test: OK")


if __name__ == "__main__":
    main()
