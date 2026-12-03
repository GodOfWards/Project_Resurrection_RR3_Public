#!/usr/bin/env python3
"""Runs iOS username v3's new code (rr3_ios_username_v3.s: chk and btn at
0x102b50310) in an arm64 emulator (unicorn), with username v1's 748 bytes
(ios/tools/rr3_ios_username.py CODE: name_ok, name_set, title) at
0x102341800 and stubs for the game functions. No game file needed; with
the i00 executable as argument it also runs the game's real popup check
0x10038f06c around the hook.

chk (hook 0x10038f1c4 `b chk`):
- our popup ([[popup+0x350]] == 0x102be6058, [[popup+0x350]+8] ==
  name_set 0x102341800, heap or inline __func): continues at 0x10038f498
  with w20 = valid-so-far AND name_ok(text), for short/long iOS strings,
  good, bad, short, long, space-padded names (expected from a Python copy
  of the rules);
- other popups (no function, another vptr, another target, i.e. v1 not
  applied): the replaced `ldrb w8,[x21,#0x17]` runs, back at 0x10038f1c8,
  only x8 (= the byte) and the scratch x9..x11 differ, name_ok not called;
- no memory written; x19..x29 and sp kept.
btn (hook 0x1008071d0 `bl btn`):
- a button: stored at screen+0x288, Show(button), FindChild via the screen
  vtable +0x28 with (screen, 0x51f1bc4d, 0, 0), __dynamic_cast(label,
  GuiComponent 0x102bbf3b0, GuiLabel 0x102bc33a8, 0), assign(str, title),
  SetText(label, &str, format bytes label+0x220..0x222) with the title;
  operator delete(the heap text) only when SetText left it (unchanged);
- no label / not a GuiLabel: Show and FindChild only;
- NULL: stored only, nothing called;
- returns to 0x1008071d4; x19..x29 and sp kept.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_username_v3_test.py [path/to/i00/RealRacing3]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_username as U  # noqa: E402  (v1's CODE)
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
V3_AT = 0x102B50310
V3 = U.V3_CODE
CHK, BTN = 0x102B50310, 0x102B50364
HOOKS = [(0x10038F1C4, "a85e4039", "53049f14"),     # ldrb w8,[x21,#0x17] -> b chk
         (0x1008071D0, "604601f9", "65248d94")]     # str x0,[x19,#0x288] -> bl btn
CHK_HOOK, CHK_VALID, CHK_GAME = 0x10038F1C4, 0x10038F498, 0x10038F1C8
BTN_HOOK, BTN_BACK = 0x1008071D0, 0x1008071D4
FUNC_VT, NAME_SET, NAME_OK, TITLE = 0x102BE6058, 0x102341800, 0x102341A18, 0x102341AC9
SHOW, FINDCHILD, DYNCAST, ASSIGN, SETTEXT, DELETE = (
    0x100500A90, 0x1004FF888, 0x102271004, 0x102270998, 0x100522CC0, 0x102270F08)
TI_COMP, TI_LABEL = 0x102BBF3B0, 0x102BC33A8
TITLE_TEXT = b"Change username (restart required)"
STK, HEAP = 0x80000000, 0x60000000
CALLEE = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(19, 29)] + [R.UC_ARM64_REG_X29]
ALL = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(29)] + [R.UC_ARM64_REG_X29, R.UC_ARM64_REG_X30]
X = lambda n: getattr(R, f"UC_ARM64_REG_X{n}")  # noqa: E731

ALLOWED = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-.!?~+*#")


def name_ok(s):
    """The rules of rr3_ios_username.s name_ok (= Android)."""
    t = s.strip(b" ")
    return int(3 <= len(t) <= 16 and all(ch in ALLOWED for ch in t))


def new_mu(pages):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for p in sorted({a & ~0xFFF for a in pages}):
        mu.mem_map(p, 0x1000)
    mu.mem_map(HEAP, 0x100000)
    mu.mem_map(STK - 0x10000, 0x10000)
    mu.mem_write(U.CAVE, U.CODE)
    assert U.CODE[TITLE - U.CAVE:TITLE - U.CAVE + 35] == TITLE_TEXT + b"\0"
    mu.mem_write(V3_AT, V3)
    return mu


def q(mu, a, v):
    mu.mem_write(a, struct.pack("<Q", v))


def rq(mu, a):
    return struct.unpack("<Q", mu.mem_read(a, 8))[0]


def put_string(mu, at, text, heap):
    """iOS libc++ std::string at `at`; long form (data in `heap`) from 23 chars."""
    if len(text) < 23:
        mu.mem_write(at, text.ljust(23, b"\0") + bytes([len(text)]))
    else:
        mu.mem_write(heap, text + b"\0")
        mu.mem_write(at, struct.pack("<QQQ", heap, len(text), (len(text) + 16) | 1 << 63))


def get_string(mu, at):
    raw = bytes(mu.mem_read(at, 24))
    if raw[23] & 0x80:
        p, n = struct.unpack_from("<QQ", raw)
        return bytes(mu.mem_read(p, n))
    return raw[:raw[23]]


def seed(mu, base=0x5EED000000000000):
    vals = {}
    for i, r in enumerate(ALL):
        v = base + i * 0x111
        mu.reg_write(r, v)
        vals[r] = v
    return vals


# ---------------------------------------------------------------- chk
POPUP, TEXT, TEXT_HEAP, FUNC = HEAP + 0x1000, HEAP + 0x2000, HEAP + 0x3000, HEAP + 0x4000


def chk_mu():
    mu = new_mu([CHK_HOOK, CHK_VALID, CHK_GAME, U.CAVE, U.CAVE + 0x7FF, V3_AT, V3_AT + len(V3)])
    mu.mem_write(CHK_HOOK, bytes.fromhex(HOOKS[0][2]))
    st = {"stop": None, "name_ok": 0, "writes": []}

    def code(mu, addr, size, u):
        if addr in (CHK_VALID, CHK_GAME):
            st["stop"] = addr
            mu.emu_stop()
        elif addr == NAME_OK:
            st["name_ok"] += 1

    mu.hook_add(UC_HOOK_CODE, code)
    mu.hook_add(UC_HOOK_MEM_WRITE, lambda mu, acc, a, sz, v, u: st["writes"].append((a, sz)))
    return mu, st


def run_chk(mu, st, text, kind="ours", valid=1):
    put_string(mu, TEXT, text, TEXT_HEAP)
    q(mu, POPUP + 0x350, 0)
    if kind in ("ours", "other_vt", "other_target", "ours_inline"):
        f = POPUP + 0x338 if kind == "ours_inline" else FUNC
        q(mu, f, 0x102BE7000 if kind == "other_vt" else FUNC_VT)
        q(mu, f + 8, 0x100809068 if kind == "other_target" else NAME_SET)   # promo handler = v1 not applied
        q(mu, f + 0x10, 0)
        q(mu, f + 0x18, 0xABCD)
        q(mu, POPUP + 0x350, f)
    vals = seed(mu)
    mu.reg_write(X(19), POPUP)
    mu.reg_write(X(21), TEXT)
    mu.reg_write(X(20), valid)
    vals[X(19)], vals[X(21)], vals[X(20)] = POPUP, TEXT, valid
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x200)
    st.update(stop=None, name_ok=0, writes=[])
    mu.emu_start(CHK_HOOK, 0, count=10000)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x200
    for r in CALLEE:
        if r != X(20):
            assert mu.reg_read(r) == vals[r], r
    assert st["writes"] == [], st["writes"]                 # chk and name_ok store nothing
    return vals


def test_chk():
    mu, st = chk_mu()
    names = [b"", b" ", b"    ", b"ab", b"abc", b"Tom", b"  Tom  ", b" Tom", b"Tom   ",
             b"T om", b"abcdefghijklmnop", b"abcdefghijklmnopq", b"  abcdefghijklmnop  ",
             b"x" * 22, b"x" * 23, b"  abcdefghijklmnop       ", b"Abc_-.!?~+*#9", b"bad/char",
             b"tab\tname", b"caf\xc3\xa9", b"#1", b"~~~", b"a" * 40, b"   abc   " * 1]
    n = 0
    for kind in ("ours", "ours_inline"):
        for text in names:
            for valid in (1, 0):
                vals = run_chk(mu, st, text, kind, valid)
                exp = valid & name_ok(text)
                assert st["stop"] == CHK_VALID, (text, st["stop"])
                assert st["name_ok"] == 1
                assert mu.reg_read(X(20)) == exp, (kind, text, valid, mu.reg_read(X(20)))
                assert mu.reg_read(X(19)) == POPUP and mu.reg_read(X(21)) == TEXT
                n += 1
    for kind in ("none", "other_vt", "other_target"):
        for text in (b"", b"   ", b"Tom", b"x" * 30):
            vals = run_chk(mu, st, text, kind, 1)
            assert st["stop"] == CHK_GAME and st["name_ok"] == 0, (kind, text)
            raw = bytes(mu.mem_read(TEXT, 24))
            assert mu.reg_read(X(8)) == raw[23], (kind, text)       # the replaced ldrb
            for r in ALL:
                if r not in (X(8), X(9), X(10), X(11)):
                    assert mu.reg_read(r) == vals[r], (kind, text, r)
            n += 1
    print(f"chk: {n} runs ok")


# ---------------------------------------------------------------- btn
SCREEN, VTABLE, BUTTON, LABELC, STRHEAP = HEAP + 0x10000, HEAP + 0x11000, HEAP + 0x12000, HEAP + 0x13000, HEAP + 0x20000


def btn_mu():
    stubs = [SHOW, FINDCHILD, DYNCAST, ASSIGN, SETTEXT, DELETE]
    mu = new_mu([BTN_HOOK, U.CAVE, U.CAVE + 0x7FF, V3_AT, V3_AT + len(V3)] + stubs)
    mu.mem_write(BTN_HOOK, bytes.fromhex(HOOKS[1][2]))
    for a in stubs:
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
    st = {"calls": [], "find": LABELC, "cast": True, "settext_moves": True}

    def clobber(mu, keep_x0=False):
        for i in range(1 if keep_x0 else 0, 18):
            mu.reg_write(X(i), 0xBAD0000 + i)

    def code(mu, addr, size, u):
        x0, x1, x2, x3 = (mu.reg_read(X(i)) for i in range(4))
        if addr == BTN_BACK:
            mu.emu_stop()
        elif addr == SHOW:
            st["calls"].append(("show", x0))
            clobber(mu)
        elif addr == FINDCHILD:
            st["calls"].append(("find", x0, x1 & 0xFFFFFFFF, x2 & 0xFFFFFFFF, x3 & 0xFFFFFFFF))
            clobber(mu)
            mu.reg_write(X(0), st["find"])
        elif addr == DYNCAST:
            st["calls"].append(("cast", x0, x1, x2, x3))
            clobber(mu)
            mu.reg_write(X(0), x0 if st["cast"] else 0)
        elif addr == ASSIGN:
            s = bytes(mu.mem_read(x1, 64)).split(b"\0")[0]
            st["calls"].append(("assign", x0, s, bytes(mu.mem_read(x0, 24))))
            put_string(mu, x0, s, STRHEAP)
            clobber(mu)
            mu.reg_write(X(0), x0)
        elif addr == SETTEXT:
            st["calls"].append(("settext", x0, get_string(mu, x1), x2, x1))
            if st["settext_moves"]:                          # 0x100522de8..0x100522e00
                mu.mem_write(x1 + 0x17, b"\0")
                mu.mem_write(x1, b"\0")
            clobber(mu)
        elif addr == DELETE:
            st["calls"].append(("delete", x0))
            clobber(mu)

    mu.hook_add(UC_HOOK_CODE, code)
    return mu, st


def run_btn(mu, st, button, find=LABELC, cast=True, moves=True):
    st.update(calls=[], find=find, cast=cast, settext_moves=moves)
    q(mu, VTABLE + 0x28, FINDCHILD)
    q(mu, SCREEN, VTABLE)
    q(mu, SCREEN + 0x288, 0x77777777)
    mu.mem_write(LABELC + 0x220, bytes([0x12, 0x34, 0x56, 0x78]))
    vals = seed(mu, 0x5EED100000000000)
    mu.reg_write(X(19), SCREEN)
    vals[X(19)] = SCREEN
    mu.reg_write(X(0), button)
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x300)
    mu.emu_start(BTN_HOOK, 0, count=10000)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == BTN_BACK
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x300
    for r in CALLEE:
        assert mu.reg_read(r) == vals[r], r
    assert mu.reg_read(R.UC_ARM64_REG_X30) == BTN_BACK
    assert rq(mu, SCREEN + 0x288) == button
    return st["calls"]


def test_btn():
    mu, st = btn_mu()
    assert run_btn(mu, st, 0) == []                                    # NULL: store only
    find = ("find", SCREEN, 0x51F1BC4D, 0, 0)
    calls = run_btn(mu, st, BUTTON, find=0)                            # no label
    assert calls == [("show", BUTTON), find], calls
    calls = run_btn(mu, st, BUTTON, cast=False)                        # not a GuiLabel
    assert calls == [("show", BUTTON), find, ("cast", LABELC, TI_COMP, TI_LABEL, 0)], calls
    for moves in (True, False):
        calls = run_btn(mu, st, BUTTON, moves=moves)
        assert calls[:3] == [("show", BUTTON), find, ("cast", LABELC, TI_COMP, TI_LABEL, 0)], calls
        a = calls[3]
        assert a[0] == "assign" and a[2] == TITLE_TEXT and a[3] == bytes(24), a   # into an empty string
        s = calls[4]
        assert s[:4] == ("settext", LABELC, TITLE_TEXT, 0x563412) and s[4] == a[1], s
        if moves:
            assert len(calls) == 5, calls                              # the label owns it now
        else:
            assert calls[5:] == [("delete", STRHEAP)], calls           # still ours: freed
    print("btn: 6 runs ok")


# ------------------------------------------- the game's real check (optional)
def test_real_check(exe):
    """Runs the i00 check 0x10038f06c with the hook word, stubs for its
    callees (string copy 0x10001d544, SetText, label show/hide 0x100500d1c,
    operator delete) and checks its return value and the `valid` global."""
    B = 0x100000000
    data = open(exe, "rb").read()
    FUNC0, COPY, VIS, VALID_G = 0x10038F06C, 0x10001D544, 0x100500D1C, 0x103250B63
    RET = 0xDEAD0000
    mu = new_mu([COPY, SETTEXT, VIS, DELETE, VALID_G, RET, U.CAVE, U.CAVE + 0x7FF, V3_AT, V3_AT + len(V3)])
    mu.mem_map(0x10038F000, 0x2000)
    mu.mem_write(0x10038F000, data[0x10038F000 - B:0x100391000 - B])
    assert data[CHK_HOOK - B:CHK_HOOK - B + 4].hex() == HOOKS[0][1]
    mu.mem_write(CHK_HOOK, bytes.fromhex(HOOKS[0][2]))
    for a in (COPY, SETTEXT, VIS, DELETE, RET):
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
    vis = []

    def code(mu, addr, size, u):
        if addr == COPY:            # std::string copy from (ptr, len): keep it long, same data
            mu.mem_write(mu.reg_read(X(0)), struct.pack("<QQQ", mu.reg_read(X(1)), mu.reg_read(X(2)), 1 << 63 | 64))
        elif addr == VIS:
            vis.append((mu.reg_read(X(0)), mu.reg_read(X(1)) & 0xFFFFFFFF))
        elif addr == RET:
            mu.emu_stop()

    mu.hook_add(UC_HOOK_CODE, code)
    n = 0
    for kind in ("ours", "none", "other_target"):
        for text in (b"", b"   ", b"ab", b"Tom", b"  Tom  ", b"T om", b"bad/char", b"x" * 17,
                     b"  abcdefghijklmnop       "):
            put_string(mu, TEXT, text, TEXT_HEAP)
            q(mu, POPUP + 0x320, HEAP + 0x8000)        # display label
            q(mu, POPUP + 0x330, HEAP + 0x9000)        # red label
            mu.mem_write(POPUP + 0x390, b"\0")         # flags: no profanity, run the empty test
            q(mu, POPUP + 0x350, 0)
            if kind != "none":
                q(mu, FUNC, FUNC_VT)
                q(mu, FUNC + 8, NAME_SET if kind == "ours" else 0x100809068)
                q(mu, POPUP + 0x350, FUNC)
            mu.mem_write(VALID_G, b"\x55")
            vis.clear()
            vals = seed(mu, 0x5EED200000000000)
            mu.reg_write(X(0), POPUP)
            mu.reg_write(X(1), TEXT)
            mu.reg_write(R.UC_ARM64_REG_X30, RET)
            mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x400)
            mu.emu_start(FUNC0, 0, count=200000)
            got = mu.reg_read(X(0)) & 0xFF
            if kind == "ours":
                exp = name_ok(text)
            else:                                       # the game: not empty, not all spaces
                exp = int(text.strip(b" ") != b"")
            assert got == exp, (kind, text, got)
            assert bytes(mu.mem_read(VALID_G, 1))[0] == exp
            assert vis == [(HEAP + 0x9000, exp ^ 1)], vis
            assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x400
            for r in CALLEE:
                assert mu.reg_read(r) == vals[r], r
            n += 1
    print(f"real check 0x10038f06c: {n} runs ok")


def main():
    assert len(V3) == 244 and V3_AT + len(V3) <= 0x102B50800
    test_chk()
    test_btn()
    if len(sys.argv) > 1:
        test_real_check(sys.argv[1])
    print("rr3_ios_username_v3_test: all checks passed")


if __name__ == "__main__":
    main()
