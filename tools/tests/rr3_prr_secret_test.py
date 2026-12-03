#!/usr/bin/env python3
"""Runs the new code of tools/rr3_prr_secret.py in an arm64 emulator
(unicorn: `python3 -m pip install unicorn`), with the game functions it
calls replaced by small Python versions, and checks what it does (v1):
- no file: getrandom (syscall 278, 32 bytes, flags 0) makes the secret, it
  is written to <doc dir>prr_secret.dat, and the header gets
  "rrsecret:<64 lowercase hex>" of those bytes, which rr3_cc_blob.header
  reads back as the secret;
- a 32-byte file: used as it is, no getrandom, file unchanged;
- a file of 0, 31 or 33 bytes: made again;
- getrandom fails or is short, the file can't be opened for writing, or
  fclose fails after writing: the header is unchanged;
- every time: the replaced `ldr x8, [x25]` runs, it goes back to
  0x1d04b28 with callee-saved registers, sp and lr as they were.
It also checks the hook branch and the slice layout of the tool.
It does not show that the game's own functions behave as assumed (see
docs/details/prr-secret-details.md); only a test in game does.

Usage: python3 tools/tests/rr3_prr_secret_test.py
"""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_prr_secret as T  # noqa: E402
import rr3_cc_blob as B  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

HDR_BACK = 0x1D04B28
STUBS = dict(DOC_DIR=0x12A57F0, SNPRINTF=0x1E19830, FOPEN=0x1E17CE0, FWRITE=0x1E17D80,
             FREAD=0x1E17EA0, FCLOSE=0x1E17CF0, SYSCALL=0x1E19950, BLOB_APPEND=0x1CBDD28)
BY = {v: k for k, v in STUBS.items()}
DIR = tempfile.mkdtemp() + "/"
PATH = DIR + "prr_secret.dat"

# The tool: hook branch to the code, code inside the slice, rest of it zero.
hook = T.PARTS[1][2][1][0]
imm = hook & 0x3FFFFFF
assert hook >> 26 == 0b000101 and T.HOOK + 4 * (imm - (1 << 26 if imm >> 25 else 0)) == T.SECRET_HDR
cave = T.PARTS[0][2][1]
assert len(cave) == T.SLICE_WORDS == len(T.CAVE_DEVELIFIED) and cave[:len(T.CODE)] == T.CODE
assert not any(cave[len(T.CODE):])

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
mu.mem_map(T.CAVE & ~0xFFF, 0x2000)
mu.mem_write(T.CAVE, struct.pack(f"<{len(T.CODE)}I", *T.CODE))
for p in set(a & ~0xFFF for a in list(STUBS.values()) + [HDR_BACK]):
    mu.mem_map(p, 0x1000)
for a in STUBS.values():
    mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
for a, s in ((0x404CDA, b"w\0"), (0x42E7FE, b"r\0")):
    mu.mem_map(a & ~0xFFF, 0x1000)
    mu.mem_write(a, s)
STK = 0x80000000
mu.mem_map(STK - 0x10000, 0x10000)
DOCS, X25 = 0x61000000, 0x62000000
mu.mem_map(DOCS, 0x1000)
mu.mem_write(DOCS, DIR.encode() + b"\0")
mu.mem_map(X25, 0x1000)
mu.mem_write(X25, struct.pack("<Q", 0xC0FFEE))
X = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(31)]
files, blob = {}, bytearray()
# How the stubs behave, and what they saw
S = dict(rand=None, open_w=True, close_ret=0, calls=[])


def rstr(a):
    b = b""
    while (c := bytes(mu.mem_read(a, 1))) != b"\0":
        b += c
        a += 1
    return b.decode()


def hook_code(mu, addr, size, u):
    n = BY.get(addr)
    if not n:
        return
    x = [mu.reg_read(X[i]) for i in range(4)]
    r = 0
    S["calls"].append(n)
    if n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":
        assert rstr(x[2]) == "%sprr_secret.dat" and x[1] == 256
        s = rstr(x[3]) + "prr_secret.dat"
        mu.mem_write(x[0], s.encode() + b"\0")
        r = len(s)
    elif n == "FOPEN":
        p, m = rstr(x[0]), rstr(x[1])
        assert p == PATH, p
        if (m == "r" and not os.path.exists(p)) or (m == "w" and not S["open_w"]):
            r = 0
        else:
            h = len(files) + 1
            files[h] = open(p, m + "b")
            r = h
    elif n == "FREAD":
        d = files[x[3]].read(x[1] * x[2])
        mu.mem_write(x[0], d)
        r = len(d) // x[1]
    elif n == "FWRITE":
        files[x[3]].write(bytes(mu.mem_read(x[0], x[1] * x[2])))
        r = x[2]
    elif n == "FCLOSE":
        files.pop(x[0]).close()
        r = S["close_ret"]
    elif n == "SYSCALL":
        assert (x[0], x[2], x[3]) == (278, 32, 0), x
        S["sys"] = True
        if S["rand"] is None:
            r = 0xFFFFFFFFFFFFFFFF                # -1
        else:
            mu.mem_write(x[1], S["rand"])
            r = len(S["rand"])
    elif n == "BLOB_APPEND":
        assert x[0] == 0xB10B
        blob.extend(mu.mem_read(x[1], x[2] & 0xFFFFFFFF))
    mu.reg_write(X[0], r)


mu.hook_add(UC_HOOK_CODE, hook_code)


def header(rand=None, open_w=True, close_ret=0):
    """Runs secret_hdr; returns (bytes appended, getrandom called?)."""
    S.update(rand=rand, open_w=open_w, close_ret=close_ret, calls=[], sys=False)
    blob.clear()
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(X[30], 0xDEAD0000)
    for i in range(19, 29):
        mu.reg_write(X[i], 0x1000 + i)
    mu.reg_write(X[19], 0xB10B)
    mu.reg_write(X[25], X25)
    mu.emu_start(T.SECRET_HDR, HDR_BACK)
    assert mu.reg_read(X[8]) == 0xC0FFEE          # replaced ldr x8, [x25]
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
    assert mu.reg_read(X[30]) == 0xDEAD0000
    for i in range(20, 29):
        if i != 25:
            assert mu.reg_read(X[i]) == 0x1000 + i
    assert not files                              # every file closed
    return bytes(blob), S["sys"]


def rec(secret):
    return struct.pack("<I", 73) + b"rrsecret:" + secret.hex().encode()


def parsed(b):
    """What the server reads from a header with this string in it."""
    d = struct.pack("<I", 16) + b"0123456789abcdef" + b + struct.pack("<I", 0xFFFFFFFF)
    return B.header(d)["secret"]


def saved():
    return open(PATH, "rb").read() if os.path.exists(PATH) else None


R1 = bytes(range(0x80, 0xA0))
R2 = bytes([0xFF, 0x00, 0x0F, 0xF0] * 8)

# no file: made, kept, sent
b, made = header(R1)
assert made and saved() == R1 and b == rec(R1), (b, saved())
assert len(b) == 77 and parsed(b) == R1.hex()
# kept file: used as it is
b, made = header(R2)
assert not made and saved() == R1 and b == rec(R1)
open(PATH, "wb").write(R2)
assert header(R1) == (rec(R2), False)
# wrong size: made again
for bad in (b"", R1[:31], R1 + b"x"):
    open(PATH, "wb").write(bad)
    b, made = header(R2)
    assert made and saved() == R2 and b == rec(R2), bad
assert parsed(rec(R2)) == R2.hex()
# can't make or keep one: header unchanged
os.remove(PATH)
assert header(None) == (b"", True) and saved() is None              # getrandom fails
assert header(R1[:16]) == (b"", True) and saved() is None           # short read
assert header(R1, open_w=False) == (b"", True) and saved() is None  # no write access
assert header(R1, close_ret=0xFFFFFFFF) == (b"", True)              # not flushed
os.remove(PATH)
assert header(R1) == (rec(R1), True) and saved() == R1
print("all checks passed")
