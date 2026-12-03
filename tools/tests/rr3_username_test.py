#!/usr/bin/env python3
"""Runs the new code of tools/rr3_username.py in an arm64 emulator
(unicorn: `python3 -m pip install unicorn`), with the game functions it
calls replaced by small Python versions, and checks what it does.
v3 (default):
- name_set saves valid names (spaces at both ends dropped, 3..16 of
  A-Z a-z 0-9 _ - . ! ? ~ + * #) and leaves the file alone for anything
  else, empty text included;
- chk (popup check hook 0xee962c): for our popup (callback = name_set)
  w21 &= name_ok(text), short and long std::string, then 0xee96d4; for any
  other popup it runs the replaced `ldrb w8, [x20]` and goes to 0xee9630;
- name_hdr appends "rrname:<name>" to the header blob only when the file
  holds a valid name, then runs the replaced `ldr x0, [x25]` and returns
  to 0x1d04b84 with callee-saved registers, sp and lr as they were.
v4 (v3 + btn, the Settings button text):
- btn (from 0x1514b54) stores the button at screen+0x2a8, finds label
  0x51f1bc4d through the screen's vtable +0x28, casts it to GuiLabel, sets
  its text to the title with the label's own format bytes, frees the
  string only if SetText did not take it, skips everything if the label
  is missing or not a GuiLabel, and returns with x8 = the screen's vtable.
v5 (v4 + name_get, the in-game name getter hook at 0x1caf450):
- with a valid name in the file it builds a short std::string with the
  name at x8 and returns to the caller (sp, lr, x19..x28 as they were);
- with no file, a wrong magic, a short file, version 0 or a length out
  of 3..16 it puts x0, x8 and lr back, runs the replaced
  `sub sp, sp, #0x70` and goes on at 0x1caf454.
v2 (`--version 2`, same code as v1): the old rules, empty text saves
"no name", and name_hdr.
It does not show that the game's own functions behave as assumed (see
docs/details/leaderboard-username-details.md); only a test in game does.

Usage: python3 tools/tests/rr3_username_test.py
"""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_username as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

NAME_SET, HDR_BACK = T.NAME_SET, 0x1D04B84
NAME_HDR = {2: 0xE2F5B0, 3: T.NAME_HDR}
CHK_VALID, CHK_DEVELIFIED, GOT, FUNC_VT = 0xEE96D4, 0xEE9630, 0x1F7AE30, 0x1E00000
STUBS = dict(DOC_DIR=0x12A57F0, SNPRINTF=0x1E19830, FOPEN=0x1E17CE0, FWRITE=0x1E17D80,
             FREAD=0x1E17EA0, FCLOSE=0x1E17CF0, BLOB_APPEND=0x1CBDD28,
             FIND=0x60000000, DYNCAST=0x1E17C80, ASSIGN=0x15DA06C, SETTEXT=0x10D5F38, DELETE=0x1E17B50)
BY = {v: k for k, v in STUBS.items()}
DIR = tempfile.mkdtemp() + "/"
PATH = DIR + "leaderboard_username.dat"

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
mu.mem_map(T.CAVE & ~0xFFF, 0x1000)
mu.mem_map(T.CHK & ~0xFFF, 0x1000)
mu.mem_map(T.BTN & ~0xFFF, 0x1000)
mu.mem_write(T.BTN, struct.pack(f"<{len(T.BTN_CODE)}I", *T.BTN_CODE))
mu.mem_write(T.BTN2, struct.pack(f"<{len(T.BTN2_CODE)}I", *T.BTN2_CODE))
mu.mem_write(T.CHK, struct.pack(f"<{len(T.CHK_CODE)}I", *T.CHK_CODE))
mu.mem_map(T.GETTER_SLICE & ~0xFFF, 0x1000)
mu.mem_write(T.GETTER_SLICE, struct.pack(f"<{len(T.GET_CODE)}I", *T.GET_CODE))
GETTER_BACK = T.GETTER + 4
TI_GOT_PAGE = 0x1F6D000
for p in set(a & ~0xFFF for a in list(STUBS.values()) + [HDR_BACK, CHK_VALID, CHK_DEVELIFIED, GOT, TI_GOT_PAGE, GETTER_BACK]):
    mu.mem_map(p, 0x1000)
mu.mem_write(GOT, struct.pack("<Q", FUNC_VT))
# Where chk goes: `mov x16, #1|2 ; b CHK_END` at each of its two exits.
CHK_END = 0xEE9800
for a, n in ((CHK_VALID, 1), (CHK_DEVELIFIED, 2)):
    mu.mem_write(a, struct.pack("<II", 0xD2800010 | n << 5, 0x14000000 | (CHK_END - a - 4) >> 2))


def load_code(v):
    c = T.CODE if v == 3 else T.CODE_V2
    mu.mem_write(T.CAVE, struct.pack(f"<{len(c)}I", *c))
    mu.ctl_remove_cache(T.CAVE, T.CAVE + 4 * len(c))   # drop translated blocks of the other version

for a in STUBS.values():
    mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
for a, s in ((0x404CDA, b"w\0"), (0x42E7FE, b"r\0")):
    mu.mem_map(a & ~0xFFF, 0x1000)
    mu.mem_write(a, s)
STK = 0x80000000
mu.mem_map(STK - 0x10000, 0x10000)
DOCS, TEXT, X25 = 0x61000000, 0x61000800, 0x62000000
mu.mem_map(DOCS, 0x1000)
mu.mem_write(DOCS, DIR.encode() + b"\0")
mu.mem_map(X25, 0x1000)
mu.mem_write(X25, struct.pack("<Q", 0xC0FFEE))
files, blob = {}, bytearray()
# btn: what the stubs saw, and how they behave
B = dict(calls=[], label=0, cast=True, move=True)
HEAP, TI_COMP, TI_LABEL = 0x64000000, 0x1EB4918, 0x1EB7560
X = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(31)]


def rstr(a):
    b = b""
    while (c := bytes(mu.mem_read(a, 1))) != b"\0":
        b += c
        a += 1
    return b.decode()


def hook(mu, addr, size, u):
    n = BY.get(addr)
    if not n:
        return
    x = [mu.reg_read(X[i]) for i in range(4)]
    r = 0
    if n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":
        assert rstr(x[2]) == "%sleaderboard_username.dat" and x[1] == 256
        s = rstr(x[3]) + "leaderboard_username.dat"
        mu.mem_write(x[0], s.encode() + b"\0")
        r = len(s)
    elif n == "FOPEN":
        p, m = rstr(x[0]), rstr(x[1])
        if m == "r" and not os.path.exists(p):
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
    elif n == "FIND":
        B["calls"].append(("find", x[0], x[1] & 0xFFFFFFFF, x[2] & 0xFFFFFFFF, x[3] & 0xFFFFFFFF))
        r = B["label"]
    elif n == "DYNCAST":
        B["calls"].append(("cast", x[0], x[1], x[2], x[3]))
        r = x[0] if B["cast"] else 0
    elif n == "ASSIGN":
        t = rstr(x[1])
        B["calls"].append(("assign", x[0], t))
        assert bytes(mu.mem_read(x[0], 24)) == bytes(24)     # a zeroed std::string
        mu.mem_write(HEAP, t.encode() + b"\0")
        mu.mem_write(x[0], struct.pack("<QQQ", 0x31, len(t), HEAP))   # long form
        r = x[0]
    elif n == "SETTEXT":
        B["calls"].append(("settext", x[0], bytes(mu.mem_read(x[1], 24)), x[2] & 0xFFFFFFFF))
        if B["move"]:
            mu.mem_write(x[1], bytes(2))                      # strh wzr, [x1]
    elif n == "DELETE":
        B["calls"].append(("delete", x[0]))
    elif n == "BLOB_APPEND":
        assert x[0] == 0xB10B
        blob.extend(mu.mem_read(x[1], x[2] & 0xFFFFFFFF))
    mu.reg_write(X[0], r)


mu.hook_add(UC_HOOK_CODE, hook)


def run(entry, stop, regs):
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(X[30], 0xDEAD0000)
    for i in range(19, 29):
        mu.reg_write(X[i], 0x1000 + i)
    for i, v in regs.items():
        mu.reg_write(X[i], v)
    mu.emu_start(entry, stop)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
    assert mu.reg_read(X[30]) == 0xDEAD0000
    for i in range(19, 29):
        if i not in regs:
            assert mu.reg_read(X[i]) == 0x1000 + i


def name_set(text):
    if text is None:
        run(NAME_SET, 0xDEAD0000, {0: 0xAAAA, 1: 0})
    else:
        mu.mem_write(TEXT, text.encode() + b"\0")
        run(NAME_SET, 0xDEAD0000, {0: 0xAAAA, 1: TEXT})


def saved():
    if not os.path.exists(PATH):
        return None
    b = open(PATH, "rb").read()
    assert len(b) == 28 and b[:4] == b"RRUN" and struct.unpack_from("<I", b, 4)[0] == 1, b
    n = struct.unpack_from("<I", b, 8)[0]
    assert b[12 + n:] == bytes(16 - n)
    return b[12:12 + n].decode()


def header(v=3):
    blob.clear()
    run(NAME_HDR[v], HDR_BACK, {19: 0xB10B, 25: X25})
    assert mu.reg_read(X[0]) == 0xC0FFEE   # replaced ldr x0, [x25]
    return bytes(blob)


def hdr(name):
    return struct.pack("<I", 7 + len(name)) + b"rrname:" + name.encode()


POPUP, FUNC, STR = 0x63000000, 0x63000800, 0x63000900
mu.mem_map(POPUP, 0x1000)


def chk(text, target=NAME_SET, vt=FUNC_VT + 0x10, long=False, valid=1):
    """Runs chk; returns (address it went to, w21, w8)."""
    mu.mem_write(FUNC, struct.pack("<QQ", vt, target))
    mu.mem_write(POPUP + 0x3E0, struct.pack("<Q", FUNC))
    b = text.encode()
    if long:   # libc++ long string: cap | 1, size, pointer
        mu.mem_write(TEXT, b + b"\0")
        mu.mem_write(STR, struct.pack("<QQQ", 0x41, len(b), TEXT))
    else:      # short: size << 1, text at +1
        assert len(b) < 23
        mu.mem_write(STR, bytes([len(b) << 1]) + b + b"\0")
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    for i, val in {19: POPUP, 20: STR, 21: valid, 8: 0x5555}.items():
        mu.reg_write(X[i], val)
    for i in range(22, 29):
        mu.reg_write(X[i], 0x1000 + i)
    mu.emu_start(T.CHK, CHK_END)
    went = {1: CHK_VALID, 2: CHK_DEVELIFIED}[mu.reg_read(X[16])]
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
    for i in (19, 20) + tuple(range(22, 29)):
        assert mu.reg_read(X[i]) == {19: POPUP, 20: STR}.get(i, 0x1000 + i), i
    return went, mu.reg_read(X[21]) & 0xFFFFFFFF, mu.reg_read(X[8]) & 0xFF


GOOD = ("Tom_99", "  Racer.One-2  ", "x" * 16, "abc", "a!b?c~d+e*f#", "#1", "Who?Me!")
BAD = ("", "   ", "ab", " ab ", "x" * 17, "To m", "Tóm", "Tom\t", "Tom:", "a,b", "<b>",
       "Tom%", "Tom\\", "Tom/", "Tom'", 'Tom"', "Tom=", "Tom;", "a&b", "Tom\x7f", "Tom@", "Tom$")
GOOD = tuple(g for g in GOOD if 3 <= len(g.strip()) <= 16)
assert T.NAME_RE.fullmatch("a!b?c~d+e*f#") and not T.NAME_RE.fullmatch("Tom@")

# chk: our popup follows name_ok, short and long strings
load_code(3)
for long in (False, True):
    for g in GOOD:
        assert chk(g, long=long)[:2] == (CHK_VALID, 1), g
        assert chk(g, long=long, valid=0)[:2] == (CHK_VALID, 0), g   # profanity etc. kept
    for b in BAD:
        assert chk(b, long=long)[:2] == (CHK_VALID, 0), repr(b)
assert chk("abc" * 7, long=True)[:2] == (CHK_VALID, 0)           # 21 characters
# other popups: develified test, w21 untouched, w8 = first byte of the string
for kw in (dict(target=0x1516B1C), dict(vt=0x1234560)):
    assert chk("", **kw) == (CHK_DEVELIFIED, 1, 0), kw
    assert chk("ab", long=True, **kw) == (CHK_DEVELIFIED, 1, 0x41), kw
mu.mem_write(POPUP + 0x3E0, bytes(8))                          # no callback
mu.mem_write(STR, b"\x06abc\0")
mu.reg_write(X[19], POPUP)
mu.reg_write(X[20], STR)
mu.reg_write(X[21], 1)
mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
mu.emu_start(T.CHK, CHK_END)
assert mu.reg_read(X[16]) == 2 and mu.reg_read(X[8]) == 6 and mu.reg_read(X[21]) == 1

# v3 name_set / name_hdr
assert header() == b""                      # no file yet: header unchanged
name_set(None); assert saved() is None      # null text: nothing written
name_set(""); assert saved() is None        # empty: nothing written
name_set("Tom_99"); assert saved() == "Tom_99"
assert header() == hdr("Tom_99")
name_set("  Racer.One-2  "); assert saved() == "Racer.One-2"
for bad in BAD:
    name_set(bad); assert saved() == "Racer.One-2", repr(bad)
name_set("x" * 16); assert saved() == "x" * 16
assert header() == hdr("x" * 16)
name_set(" a!b?c~d+e*f# "); assert saved() == "a!b?c~d+e*f#"
assert header() == hdr("a!b?c~d+e*f#")
name_set("abc"); assert saved() == "abc"
name_set("   "); assert saved() == "abc"    # empty: old name kept (Android Back)
open(PATH, "wb").write(b"RRDM" + bytes(24))   # wrong magic: ignored
assert header() == b""
open(PATH, "wb").write(T.record("Valid")[:20])  # short file: ignored
assert header() == b""
open(PATH, "wb").write(T.record("Valid"))
assert header() == hdr("Valid")
open(PATH, "wb").write(T.record(""))
assert header() == b""

# v4: btn (Settings button text)
SCREEN, VTBL, BUTTON, LABEL = 0x65000000, 0x65000800, 0xB077, 0x66000000
for m in (SCREEN, HEAP, LABEL):
    mu.mem_map(m, 0x1000)
mu.mem_write(TI_GOT_PAGE + 0xC98, struct.pack("<Q", TI_COMP))
mu.mem_write(TI_GOT_PAGE + 0xD48, struct.pack("<Q", TI_LABEL))
mu.mem_write(SCREEN, struct.pack("<Q", VTBL))
mu.mem_write(VTBL + 0x28, struct.pack("<Q", STUBS["FIND"]))
mu.mem_write(LABEL + 0x240, bytes([0x12, 0x34, 0x56]))
TITLE = "Change username (restart required)"


def btn(label=LABEL, cast=True, move=True):
    B.update(calls=[], label=label, cast=cast, move=move)
    mu.mem_write(SCREEN + 0x2A8, bytes(8))
    run(T.BTN, 0xDEAD0000, {0: BUTTON, 19: SCREEN})
    assert struct.unpack("<Q", mu.mem_read(SCREEN + 0x2A8, 8))[0] == BUTTON   # replaced str
    assert mu.reg_read(X[8]) == VTBL                                          # x8 = [x19]
    return B["calls"]


c = btn()
assert c[0] == ("find", SCREEN, 0x51F1BC4D, 0, 0), c
assert c[1] == ("cast", LABEL, TI_COMP, TI_LABEL, 0), c
assert c[2][0] == "assign" and c[2][2] == TITLE, c
assert c[3][:2] == ("settext", LABEL) and c[3][2] == struct.pack("<QQQ", 0x31, len(TITLE), HEAP), c
assert c[3][3] == 0x563412, hex(c[3][3])     # the label's own format bytes
assert len(c) == 4, c                        # moved: nothing to free
c = btn(move=False)                          # text unchanged: SetText kept nothing
assert [x[0] for x in c] == ["find", "cast", "assign", "settext", "delete"] and c[4][1] == HEAP, c
assert [x[0] for x in btn(label=0)] == ["find"]
assert [x[0] for x in btn(cast=False)] == ["find", "cast"]

# v5: name_get (in-game name)
RES, MGR = 0x67000000, 0x67000800
mu.mem_map(RES, 0x1000)


def name_get():
    """Returns the name it built, or None when it went on to the game's getter."""
    mu.mem_write(RES, b"\xee" * 24)
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(X[30], 0xDEAD0000)
    for i in range(19, 29):
        mu.reg_write(X[i], 0x1000 + i)
    mu.reg_write(X[0], MGR)
    mu.reg_write(X[8], RES)
    mu.emu_start(T.GETTER_SLICE, 0xDEAD0000)    # back to the caller, or stopped at GETTER_BACK
    pc = mu.reg_read(R.UC_ARM64_REG_PC)
    for i in range(19, 29):
        assert mu.reg_read(X[i]) == 0x1000 + i
    assert mu.reg_read(X[30]) == 0xDEAD0000
    if pc == GETTER_BACK:
        assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100 - 0x70   # replaced sub
        assert mu.reg_read(X[0]) == MGR and mu.reg_read(X[8]) == RES
        assert bytes(mu.mem_read(RES, 24)) == b"\xee" * 24              # result untouched
        return None
    assert pc == 0xDEAD0000, hex(pc)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
    r = bytes(mu.mem_read(RES, 24))
    n = r[0] >> 1
    assert r[0] & 1 == 0 and r[1 + n:] == bytes(23 - n), r            # short form, zero padded
    return r[1:1 + n].decode()


mu.hook_add(UC_HOOK_CODE, lambda mu, a, n, u: mu.emu_stop(), begin=GETTER_BACK, end=GETTER_BACK)
os.remove(PATH)
assert name_get() is None                       # no file: the game's getter
for g in ("Tom_99", "abc", "x" * 16, "a!b?c~d+e*f#"):
    open(PATH, "wb").write(T.record(g))
    assert name_get() == g, g
open(PATH, "wb").write(T.record(""))
assert name_get() is None                       # no name
open(PATH, "wb").write(b"RRDM" + T.record("Valid")[4:])
assert name_get() is None                       # wrong magic
open(PATH, "wb").write(T.record("Valid")[:20])
assert name_get() is None                       # short file
rec = bytearray(T.record("Valid"))
struct.pack_into("<I", rec, 4, 0)
open(PATH, "wb").write(rec)
assert name_get() is None                       # version 0
for n in (2, 17):
    rec = bytearray(T.record("x" * 16))
    struct.pack_into("<I", rec, 8, n)
    open(PATH, "wb").write(rec)
    assert name_get() is None, n                # length out of 3..16

# v2 (and v1, same code): old rules, empty text clears the name
load_code(2)
os.remove(PATH)
assert header(2) == b""
name_set(None); assert saved() is None
name_set("Tom_99"); assert saved() == "Tom_99"
assert header(2) == hdr("Tom_99")
for bad in ("ab", "x" * 17, "Tom!", "To m", "Tóm", "Tom\t"):
    name_set(bad); assert saved() == "Tom_99", bad
name_set("   "); assert saved() == ""
assert header(2) == b""
print("all checks passed")
