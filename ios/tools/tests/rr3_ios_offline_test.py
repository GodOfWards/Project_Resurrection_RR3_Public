#!/usr/bin/env python3
"""Tests ios/tools/rr3_ios_offline.py v1.0 on a synthetic file, and runs its
new code (hooks H1..H4) in an arm64 emulator (unicorn: `python3 -m pip
install unicorn`) with the offline flag 0 and 1:
- H1: the load-only byte is read as is (flag 0) or as 1 (flag 1);
- H2: x20 = the request, x0 kept; flag 1 turns the request's URL (Apple
  libc++ string at +0x10, short and long) into http://127.0.0.1:1/,
  flag 0 leaves it alone;
- H3: the getter returns the state (flag 0) or 1 (flag 1) and does the
  function's epilogue (x19, x20, x29, x30, sp restored);
- H4: x20 = the host (flag 0) or "127.0.0.1" (flag 1).
Also: `patch` refuses a file without debug-menu settings v5, restore gives
the original bytes back, unknown bytes are refused, and (when llvm-mc and
ld.lld are installed) asm/rr3_ios_offline.s still links to the embedded
words.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_offline_test.py
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_offline as M  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

H1, H2, H3, H4 = (s[0] for s in M.SITES[:4])
RET = 0xDEAD0000
STK = 0x80000000
HEAP = 0x60000000
URL = b"http://127.0.0.1:1/"

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
for page in sorted({a & ~0xFFF for a in (H1 - 4, H2 - 4, H3 - 8, H4 - 4, H1 + 8, H2 + 8, H3 + 12, H4 + 8,
                                         M.CAVE, M.CAVE + len(M.CODE), M.OFFLINE_FLAG, RET)}):
    mu.mem_map(page, 0x1000)
mu.mem_map(HEAP, 0x10000)
mu.mem_map(STK - 0x10000, 0x10000)
mu.mem_write(RET, struct.pack("<I", 0xD65F03C0))
mu.mem_write(M.CAVE, M.CODE)
W = lambda *ws: struct.pack(f"<{len(ws)}I", *ws)                      # noqa: E731
STP = 0xA9BF7BFD      # stp x29, x30, [sp, #-16]!
LDP = 0xA8C17BFD      # ldp x29, x30, [sp], #16
RETI = 0xD65F03C0
# stand-ins with a frame like the real functions, the patched word at the real site
for site in (H1, H2, H4):
    mu.mem_write(site - 4, W(STP) + bytes(M.SITES[[s[0] for s in M.SITES].index(site)][2]) + W(LDP, RETI))
# H3: stp x20,x19,[sp,#-0x20]! ; stp x29,x30,[sp,#0x10] ; (site) b h3
mu.mem_write(H3 - 8, W(0xA9BE4FF4, 0xA9017BFD) + M.SITES[2][2])


def reg(r):
    return mu.reg_read(getattr(R, f"UC_ARM64_REG_{r.upper()}"))


def setreg(r, v):
    mu.reg_write(getattr(R, f"UC_ARM64_REG_{r.upper()}"), v)


def run(start, flag, **regs):
    mu.mem_write(M.OFFLINE_FLAG, bytes([flag]))
    for k in range(31):
        setreg(f"x{k}", 0x1111 * (k + 1))
    for r, v in regs.items():
        setreg(r, v)
    setreg("sp", STK - 0x100)
    setreg("x29", 0x2929)
    setreg("x30", RET)
    mu.emu_start(start, RET, count=200)
    assert reg("pc") == RET
    assert reg("sp") == STK - 0x100, "sp"
    assert reg("x29") == 0x2929, "x29"


def cstr(a):
    b = bytes(mu.mem_read(a, 64))
    return b[:b.index(0)]


# H1: ldrb w8, [x20, #0x21]
REQ = HEAP
for flag in (0, 1):
    for byte in (0, 1):
        mu.mem_write(REQ + 0x21, bytes([byte]))
        run(H1 - 4, flag, x20=REQ)
        assert reg("w8") == (1 if flag else byte), ("H1", flag, byte, reg("w8"))
        assert reg("x20") == REQ
print("H1 ok: load-only byte as is with the flag 0, 1 with the flag 1")


# H2: the ActiveRequest's URL string at +0x10 (Apple libc++ layout)
def put_short(ar, text):
    mu.mem_write(ar + 0x10, text.ljust(23, b"\0") + bytes([len(text)]))


def put_long(ar, text, buf):
    mu.mem_write(buf, text + b"\0")
    mu.mem_write(ar + 0x10, struct.pack("<QQQ", buf, len(text), ((len(text) + 16) & ~15) | 1 << 63))


def get_str(ar):
    raw = bytes(mu.mem_read(ar + 0x10, 24))
    if raw[23] & 0x80:
        p, n, cap = struct.unpack("<QQQ", raw)
        assert cap >> 63 and n < (cap & ~(1 << 63))
        b = bytes(mu.mem_read(p, n + 1))
        assert b[n] == 0
        return b[:n], "long"
    n = raw[23]
    assert raw[n] == 0
    return raw[:n], "short"


AR, BUF = HEAP + 0x1000, HEAP + 0x2000
LONG_URL = b"http://servers.example.org:62002/director/api/android/getDirectionByPackage"
for flag in (0, 1):
    for kind in ("short", "long"):
        mu.mem_write(AR, bytes(0x200))
        mu.mem_write(BUF, bytes(0x100))
        if kind == "short":
            put_short(AR, b"http://a.b/c")
        else:
            put_long(AR, LONG_URL, BUF)
        mu.mem_write(AR + 0x28, b"POST".ljust(24, b"\0"))
        run(H2 - 4, flag, x0=0xABC0, x1=AR)
        assert reg("x20") == AR and reg("x0") == 0xABC0, "H2 regs"
        text, k = get_str(AR)
        assert k == kind, ("H2 kind", k)
        want = URL if flag else (b"http://a.b/c" if kind == "short" else LONG_URL)
        assert text == want, ("H2", flag, kind, text)
        assert bytes(mu.mem_read(AR + 0x28, 4)) == b"POST", "H2 touched the method"
print("H2 ok: URL kept with the flag 0; http://127.0.0.1:1/ (short and long) with the flag 1")

# H3: the getter returns w20 (state) or 1, with the function's own epilogue
for flag in (0, 1):
    for state in (1, 2, 4, 6):
        run(H3 - 8, flag, x19=0x1919, x20=state)
        assert reg("w0") == (1 if flag else state), ("H3", flag, state, reg("w0"))
        assert reg("x19") == 0x1919 and reg("x20") == state, "H3 x19/x20"
print("H3 ok: state as is with the flag 0, 1 (no network) with the flag 1")

# H4: x20 = host
HOST = HEAP + 0x3000
mu.mem_write(HOST, b"servers.example.org\0")
for flag in (0, 1):
    run(H4 - 4, flag, x1=HOST)
    assert cstr(reg("x20")) == (b"127.0.0.1" if flag else b"servers.example.org"), ("H4", flag)
    assert (reg("x20") == HOST) == (not flag)
print("H4 ok: host kept with the flag 0, 127.0.0.1 with the flag 1")

# file-level: refusal without settings v5 (none, v4), works on v5, restore, unknown bytes
dm = M.dm
d = c.fake([dm, M])
orig = bytes(d)
assert c.contents(M, d) == ""
u.refuses(lambda: c.patch(M, d, list(M.PARTS), u.args()), "offline without debug-menu settings")
c.patch(dm, d, ["settings"], u.args(settings_version=4))
u.refuses(lambda: c.patch(M, d, list(M.PARTS), u.args()), "offline on debug-menu settings v4")
assert c.contents(M, d) == "", "refused patch wrote something"
c.patch(dm, d, ["settings"], u.args(settings_version=5))
assert dm.settings_version(d) == 5
c.patch(M, d, list(M.PARTS), u.args())
assert c.contents(M, d) == "offline" and dm.settings_version(d) == 5
c.patch(M, d, list(M.PARTS), u.args())                       # patching a patched file is fine
assert c.contents(M, d) == "offline"
c.patch(M, d, list(M.PARTS), u.args(), restore=True)         # --restore needs nothing
assert c.contents(M, d) == "" and dm.settings_version(d) == 5
for v in (6, 7, 8):                                          # v1.1: settings v6..v8 too
    c.patch(dm, d, ["settings"], u.args(settings_version=v))
    c.patch(M, d, list(M.PARTS), u.args())
    assert c.contents(M, d) == "offline" and dm.settings_version(d) == v
    c.patch(M, d, list(M.PARTS), u.args(), restore=True)
c.patch(dm, d, ["settings"], u.args(), restore=True)
assert bytes(d) == orig, "restore"
c.patch(dm, d, ["settings"], u.args(settings_version=5))
c.put(d, H2, b"\x01\x02\x03\x04")
assert c.contents(M, d) is None
u.refuses(lambda: c.patch(M, d, list(M.PARTS), u.args()), "offline over unknown bytes")
print("file ok: refuses without settings v5 (none, v4), 'offline' on v5, restore, unknown bytes refused")

# the asm still links to the embedded words
asm = os.path.join(HERE, "..", "asm", "rr3_ios_offline.s")
if shutil.which("llvm-mc") and shutil.which("ld.lld") and shutil.which("llvm-objcopy"):
    with tempfile.TemporaryDirectory() as t:
        o, e, b = (os.path.join(t, n) for n in ("o.o", "o.elf", "o.bin"))
        subprocess.check_call(["llvm-mc", "-triple=aarch64", "-filetype=obj", asm, "-o", o])
        subprocess.check_call(["ld.lld", f"-Ttext={M.CAVE:#x}", f"--defsym=OFFLINE_FLAG={M.OFFLINE_FLAG:#x}",
                               "-e", "h1", "-o", e, o])
        subprocess.check_call(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, b])
        assert open(b, "rb").read() == M.CODE, "asm/rr3_ios_offline.s does not match CODE"
    print("asm ok: rr3_ios_offline.s links to CODE")
else:
    print("asm: llvm-mc/ld.lld not found, skipped")
print("rr3_ios_offline: all tests passed")
