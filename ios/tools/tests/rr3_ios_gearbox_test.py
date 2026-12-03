#!/usr/bin/env python3
"""Checks ios/tools/mods/rr3_ios_gearbox.py v1.0 (`gearbox@v2`, the iOS twin
of tools/mods/rr3_gearbox.py v2, issue #955) on a synthetic file, then runs
the patch in an arm64 emulator (unicorn) on i00's own words (read from the
decrypted 14.0.1 executable, md5 07616e0d..., written below), with the
game's other functions done in Python. No game file needed; with
RR3_IOS_I00 set to the i00 executable the embedded words are compared with
it.

- the tool: i00 bytes read as original; every part alone and together
  (`gearbox@v2=switch+zones+mode`, Android's entry); the shared code stays
  while any part is on and goes with the last --restore; foreign bytes are
  refused; the code is in its two slots (0x102b52ec0..0x102b53200,
  0x102b50480..0x102b50800, with 0x102b50460..0x102b50480 zero); the
  embedded code is what the asm file builds; no byte shared with another
  iOS tool (every tool of rr3_ios_build.TOOLS patched on one file);
- the mode: the car input update from 0x10094b454 (before its mode test)
  to 0x10094b5a4 with i00's words, touch (no bindings): i00 leaves mode 0
  as 0 (the b61 bug's cause) and writes 0; patched, Manual with a tilt
  method gives 2 (from 0, 2 and 7), otherwise as i00; x0 (car) and x1 (dt)
  as on i00;
- the zones: OnTouchBegin's hook 0x10009f684 with i00's IsTiltMethod: every
  method 0..10 over a grid with every zone edge, two screen sizes, against
  the table (Android's zones); shift rules (top gear, neutral, over-rev,
  mode, reversing, shift under way, no car, other widgets, drag race
  listener, Auto); callee-saved registers kept;
- the flag and file: read once (bit 31), bad magic / version 0 / short
  file / no file = Auto, re-read after a tweakables reset, written on a tap
  as "RRGB", 1, manual at <Documents>/gearbox.dat (the format "%s/gearbox.dat"
  with the folder at [sp], Apple arm64);
- the switch: the setup calls the original set-state, then finds widget
  0x520aea0e, casts it with the constructor's type pair and sets it from the
  flag; no widget: only the original call; the handler: event 3 on our
  switch stores state +0x281 and returns through 0x10024fb14; any other
  widget or event goes on at 0x10024f7f8 with w1 = the id.
It does not show the game drawing the switch or shifting on an iPhone;
only a test there does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_gearbox_test.py (needs unicorn)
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
sys.path.insert(0, os.path.join(HERE, "..", "mods"))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_build as B  # noqa: E402
import rr3_ios_gearbox as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_gearbox.s")
SYMS = dict(SET_SWITCH=0x100550AD8, DYNCAST=0x102271004, TI_COMPONENT=0x102BBF3B0, TI_SWITCH=0x102BC9CF8,
            HANDLER_BACK=0x10024F7F8, HANDLER_DONE=0x10024FB14, GET_METHOD=0x10007B3C8, IS_TILT=0x1006F7ED4,
            CHANGE_GEAR=0x10099F3B4, RPM_A=0x10099E39C, RPM_B=0x10099D1E8, RPM_C=0x10099C6EC,
            SCREEN=0x103255E40, TWEAKS=0x10324F478, DOC_DIR=0x1005E0884, SNPRINTF=0x102272EAC,
            FOPEN=0x1022717E4, FWRITE=0x1022718B0, FREAD=0x102271820, FCLOSE=0x102271778)
BINDINGS = 0x1005B5ACC
# i00's own words (read from the decrypted 14.0.1 executable, md5 07616e0d...)
I00 = {
    0x10094B454: bytes.fromhex(   # input update: transmission, mode test, bindings call, ... cbz w8 -> b598
        "083442f9680a00b408a142b9280a0034f60301aaf70300aa00601c9197a9f197e80300aae00317aae8080034"),
    0x10094B598: bytes.fromhex("083442f91fa102b9e10316aa"),     # ldr x8,[x0,#0x468]; str wzr,[x8,#0x2a0]; mov x1,x22
    0x1006F7ED4: bytes.fromhex("1f280071e8279f1aa96080522925c01a0001090ac0035fd6"),   # IsTiltMethod (mask 0x305)
    0x10024F4C0: bytes.fromhex("0200805285050c94745641f9"),     # Display setup: mov w2,#0; bl set-state; ldr x20,..
    0x10024F7F0: bytes.fromhex("201900b4013440b9f4050034"),     # handler: cbz x0; ldr w1,[x0,#0x34]; cbz w20
    0x10009F680: bytes.fromhex("18041c94f55a40f9951600b4"),     # OnTouchBegin: bl; ldr x21,[x23,#0xb0]; cbz x21
}


# --------------------------------------------------------------------------- the tool
def tool_test():
    d = c.fake([T])
    orig = bytes(d)
    for p in T.PARTS:
        assert T.PARTS[p].state(d) == ("original", None)
    c.patch(T, d, list(T.PARTS), u.args())                # every part (the tool's own contents(),
    assert T.contents(d) == "gearbox@v2=switch+zones+mode"  # as rr3_ios_build.py reads it)
    c.patch(T, d, list(T.PARTS), u.args())                # patching a patched file is fine
    assert T.contents(d) == "gearbox@v2=switch+zones+mode"
    c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert bytes(d) == orig and T.contents(d) == ""
    for p in T.PARTS:                                    # one part alone, then off: the code goes with it
        c.patch(T, d, [p], u.args())
        assert T.contents(d) == f"gearbox@v2={p}", T.contents(d)
        assert c.get(d, T.CAVE, len(T.CODE)) == T.CODE and c.get(d, T.CAVE_B, len(T.CODE_B)) == T.CODE_B
        c.patch(T, d, [p], u.args(), restore=True)
        assert bytes(d) == orig, p
    c.patch(T, d, list(T.PARTS), u.args())
    c.patch(T, d, ["zones"], u.args(), restore=True)     # others on: the code stays
    assert T.contents(d) == "gearbox@v2=switch+mode" and c.get(d, T.CAVE, len(T.CODE)) == T.CODE
    c.patch(T, d, ["switch", "mode"], u.args(), restore=True)
    assert bytes(d) == orig
    e = bytearray(orig)
    c.put(e, T.HOOKS["zones"][0][0], b"\x1f\x20\x03\xd5")
    u.refuses(lambda: c.patch(T, e, ["zones"], u.args()), "foreign hook")
    f = bytearray(orig)
    c.put(f, T.CAVE + 8, b"\x01")
    assert T.contents(f) is None, "foreign bytes in the code slot"
    assert T.CAVE == 0x102B52EC0 and T.CAVE + len(T.CODE) <= T.CAVE_END == 0x102B53200
    assert T.CAVE_B == 0x102B50480 and T.CAVE_B + len(T.CODE_B) <= T.CAVE_B_END == 0x102B50800
    for p, ss in T.HOOKS.items():
        for a, o, _ in ss:
            for b, w in I00.items():
                if b <= a < b + len(w):
                    assert w[a - b:a - b + 4] == o, hex(a)
    # no byte shared with another iOS tool: every tool's default parts on one file
    g = c.fake(B.TOOLS)
    owner = {}
    for t in B.TOOLS:
        for name, part in t.PARTS.items():
            for a, o, _ in getattr(part, "sites", []):
                for x in range(a, a + len(o)):
                    if x in owner and owner[x] != t.NAME:
                        if t is T or owner[x] == T.NAME:
                            raise AssertionError(f"byte {x:#x} written by {owner[x]} and {t.NAME}")
                    owner.setdefault(x, t.NAME)
    import rr3_ios_selector_times as ST
    assert ST.EXT + 80 <= 0x102B50460 <= T.CAVE_B - 0x20, "0x102b50460..0x102b50480 stays zero"
    import rr3_ios_browser_links as BL
    assert BL.CAVE + len(BL.CODE_V1) <= BL.CAVE_END == T.CAVE
    del g


def asm_test():
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if not all(tools):
        print("  asm: llvm-mc / ld.lld / llvm-objcopy not installed, rebuild check skipped")
        return
    with tempfile.TemporaryDirectory() as t:
        o, e = os.path.join(t, "g.o"), os.path.join(t, "g.elf")
        subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
        subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}", f"--section-start=.text_b={T.CAVE_B:#x}", "-e", "gb_setup",
                        "-o", e, o] + [f"--defsym={k}={v:#x}" for k, v in SYMS.items()], check=True)
        for sec, want in ((".text", T.CODE), (".text_b", T.CODE_B)):
            b = os.path.join(t, sec)
            subprocess.run([tools[2], "-O", "binary", f"--only-section={sec}", e, b], check=True)
            assert open(b, "rb").read() == want, f"asm: {sec} differs"
    print("  asm: the embedded code is what the asm file builds")


def i00_test():
    exe = os.environ.get("RR3_IOS_I00")
    if not exe:
        print("  i00: RR3_IOS_I00 not set, the embedded words are not compared with the executable")
        return
    d = open(exe, "rb").read()
    for a, w in I00.items():
        assert d[c.off(a):c.off(a) + len(w)] == w, hex(a)
    for a, o, _ in [s for ss in T.HOOKS.values() for s in ss] + T.CAVE_SITES:
        assert d[c.off(a):c.off(a) + len(o)] == o, hex(a)
    assert d[c.off(0x102B50460):c.off(0x102B50480)] == bytes(0x20)
    print("  i00: the embedded words and every original are i00's")


# --------------------------------------------------------------------------- emulator
mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
RET, STK = 0xDEAD0000, 0x80000000
G, CAR, TR, TW, SCR, SCREEN_OBJ, WID, VT, DOCS = (0x60000000, 0x61000000, 0x62000000, 0x63000000, 0x64000000,
                                                  0x65000000, 0x66000000, 0x67000000, 0x68000000)
for a in (RET, STK - 0x10000, G, G + 0x10000, CAR, TR, TW, TW + 0x12000, SCR, SCREEN_OBJ, WID, VT, DOCS):
    mu.mem_map(a, 0x10000 if a in (STK - 0x10000, G) else 0x1000)
pages = set()
for a in list(I00) + list(SYMS.values()) + [BINDINGS, T.CAVE, T.CAVE_B, T.CAVE + 0x1000]:
    pages.add(a & ~0xFFF)
for p in sorted(pages):
    mu.mem_map(p, 0x1000)
for a in list(SYMS.values()) + [BINDINGS, RET]:
    if a not in (SYMS["IS_TILT"], SYMS["SCREEN"], SYMS["TWEAKS"], SYMS["TI_COMPONENT"], SYMS["TI_SWITCH"],
                 SYMS["HANDLER_BACK"], SYMS["HANDLER_DONE"]):
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
for a, w in I00.items():
    mu.mem_write(a, w)
DIR = tempfile.mkdtemp()                 # no trailing '/', like the iOS getter
F = DIR + "/gearbox.dat"
mu.mem_write(DOCS, DIR.encode() + b"\0")
mu.mem_write(SYMS["TWEAKS"], struct.pack("<Q", TW))
mu.mem_write(TW + 0x12090, struct.pack("<Q", TW + 0x12088))
mu.mem_write(SYMS["SCREEN"], struct.pack("<Q", SCREEN_OBJ))
BY = {v: k for k, v in SYMS.items()}
BY[BINDINGS] = "BINDINGS"
st = dict(method=0, rpm=0.0, find=WID, calls=[], files={})


def x(i):
    return mu.reg_read(getattr(A, f"UC_ARM64_REG_X{i}"))


def rstr(a):
    b = b""
    while (ch := bytes(mu.mem_read(a, 1))) != b"\0":
        b += ch
        a += 1
    return b.decode()


def hook(mu, addr, size, ud):
    n = BY.get(addr)
    if addr == VT + 0x100:                     # the screen's find-by-id (vtable +0x28)
        st["calls"].append(("FIND", x(0), x(1) & 0xFFFFFFFF, x(2), x(3)))
        mu.reg_write(A.UC_ARM64_REG_X0, st["find"])
        return
    if not n or n in ("IS_TILT", "SCREEN", "TWEAKS", "TI_COMPONENT", "TI_SWITCH", "HANDLER_BACK", "HANDLER_DONE"):
        return
    a = [x(i) for i in range(4)]
    st["calls"].append((n,) + tuple(a))
    r = 0
    if n == "GET_METHOD":
        r = st["method"]
    elif n == "RPM_C":
        mu.reg_write(A.UC_ARM64_REG_S0, struct.unpack("<I", struct.pack("<f", st["rpm"]))[0])
    elif n == "DYNCAST":
        assert (a[1], a[2], a[3]) == (SYMS["TI_COMPONENT"], SYMS["TI_SWITCH"], 0), [hex(v) for v in a]
        r = a[0] if a[0] == WID else 0
    elif n == "BINDINGS":
        r = 0                                   # touch: actions 0x22/0x23 unbound
    elif n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":
        assert a[1] == 256 and rstr(a[2]) == "%s/gearbox.dat", rstr(a[2])
        doc = struct.unpack("<Q", mu.mem_read(mu.reg_read(A.UC_ARM64_REG_SP), 8))[0]
        s = rstr(doc) + "/gearbox.dat"
        mu.mem_write(a[0], s.encode() + b"\0")
        r = len(s)
    elif n == "FOPEN":
        p, m = rstr(a[0]), rstr(a[1])
        assert p == F and m in ("rb", "wb"), (p, m)
        if m == "rb" and not os.path.exists(p):
            r = 0
        else:
            h = len(st["files"]) + 1
            st["files"][h] = open(p, m)
            r = h
    elif n == "FREAD":
        dd = st["files"][a[3]].read(a[1] * a[2])
        mu.mem_write(a[0], dd)
        r = len(dd)
    elif n == "FWRITE":
        st["files"][a[3]].write(bytes(mu.mem_read(a[0], a[1] * a[2])))
        r = a[2]
    elif n == "FCLOSE":
        st["files"].pop(a[0]).close()
    if n not in ("RPM_C",):
        mu.reg_write(A.UC_ARM64_REG_X0, r)


mu.hook_add(UC_HOOK_CODE, hook)


def install(patched):
    for a, w in I00.items():
        mu.mem_write(a, w)
    for a, o, n in [s for ss in T.HOOKS.values() for s in ss] + T.CAVE_SITES:
        mu.mem_write(a, n if patched else o)
    mu.ctl_flush_tb()


def flag(v=None):
    if v is not None:
        mu.mem_write(TW + 0x12088, struct.pack("<I", v))
    return struct.unpack("<I", mu.mem_read(TW + 0x12088, 4))[0]


def run(start, until, regs):
    mu.reg_write(A.UC_ARM64_REG_SP, STK - 0x200)
    mu.reg_write(A.UC_ARM64_REG_X30, RET)
    base = {i: 0x5000 + i for i in range(0, 30)}
    base.update(regs)
    for i, v in base.items():
        mu.reg_write(getattr(A, f"UC_ARM64_REG_X{i}"), v)
    st["calls"].clear()
    mu.emu_start(start, until)
    assert mu.reg_read(A.UC_ARM64_REG_SP) == STK - 0x200, "sp"
    assert not st["files"], "file left open"
    return base


# --------------------------------------------------------------------------- mode
def mode_case(patched, manual, method, start_mode):
    install(patched)
    flag(0x80000000 | manual)
    st["method"] = method
    mu.mem_write(CAR + 0x468, struct.pack("<Q", TR))
    mu.mem_write(TR + 0x2A0, struct.pack("<I", start_mode))
    mu.mem_write(CAR + 0x475, b"\0")
    base = run(0x10094B454, 0x10094B5A4, {0: CAR, 1: 0x1234, 8: 0})
    assert x(0) == CAR and x(1) == 0x1234, "x0 car, x1 dt"
    for i in (19, 20, 21, 24, 25, 26, 27, 28, 29):
        assert x(i) == base[i], f"x{i}"
    return struct.unpack("<I", mu.mem_read(TR + 0x2A0, 4))[0]


def mode_test():
    for start in (0, 2, 7):
        for method in range(11):
            for manual in (0, 1):
                i00 = mode_case(False, manual, method, start)
                assert i00 == 0, "i00: touch ends in 0"
                got = mode_case(True, manual, method, start)
                want = 2 if manual and method in (0, 2, 8, 9) else 0
                assert got == want, (start, method, manual, got)


# --------------------------------------------------------------------------- zones
GEARS, LIMIT = 6, 8000.0


def car(gear=2, req=None, mode=2, rev=0, has_car=True, has_tr=True):
    mu.mem_write(G + 0x47E8, struct.pack("<Q", CAR if has_car else 0))
    mu.mem_write(CAR + 0x814, bytes([rev]))
    mu.mem_write(CAR + 0x468, struct.pack("<Q", TR if has_tr else 0))
    mu.mem_write(TR + 0x2A0, struct.pack("<I", mode))
    mu.mem_write(TR + 0x28, struct.pack("<ii", GEARS, gear))
    mu.mem_write(TR + 0x54, struct.pack("<i", gear if req is None else req))
    mu.mem_write(TR + 0xA4, struct.pack("<f", LIMIT))


X23 = G + 0xF840
BRAKE, GAS, BUTTON = 0x69000000, 0x69000100, 0x69000200


def touch(px, py, hit=0, listeners=False):
    mu.mem_write(X23, struct.pack("<QQ", 0x111, 0x119 if listeners else 0x111))
    mu.mem_write(X23 + 0x18, struct.pack("<QQ", BRAKE, GAS))
    mu.mem_write(X23 + 0xB0, struct.pack("<Q", hit))
    base = run(0x10009F684, 0x10009F688, {19: 0x7777, 20: G, 23: X23, 25: px, 24: py})
    for i in (19, 20, 22, 23, 24, 25, 26, 27, 28, 29):
        assert x(i) == base[i], f"x{i} not kept"
    shifts = [cl[2] & 0xFFFFFFFF for cl in st["calls"] if cl[0] == "CHANGE_GEAR"]
    assert all(cl[1] == TR for cl in st["calls"] if cl[0] == "CHANGE_GEAR")
    return x(21), [s - (1 << 32) if s >> 31 else s for s in shifts]


def ref_zone(method, px, py, W, H):
    X, Y = 100 * px, 100 * py
    if method == 2:
        if not (29 * W <= X < 71 * W and 42 * H <= Y < 98 * H):
            return None
        return "down" if Y >= 70 * H else "up"
    if method in (0, 8, 9):
        if X < 80 * W:
            return None
        return "down" if Y >= 50 * H else "up"
    return None


def zones_test():
    install(True)
    flag(0x80000001)
    n = 0
    for W, H in ((2532, 1170), (1334, 750)):
        mu.mem_write(SCREEN_OBJ + 8, struct.pack("<ii", W, H))
        xs = sorted({0, W - 1, W // 2} | {(p * W + 99) // 100 + d for p in (29, 71, 80) for d in (-1, 0)})
        ys = sorted({0, H - 1} | {(p * H + 99) // 100 + d for p in (42, 50, 70, 98) for d in (-1, 0)})
        for method in range(11):
            st["method"] = method
            for px in xs:
                for py in ys:
                    car(gear=2)
                    st["rpm"] = 1000.0
                    got, shifts = touch(px, py)
                    z = ref_zone(method, px, py, W, H)
                    want = [] if z is None else [1] if z == "up" else [-1]
                    assert (got == 0) and shifts == want, (W, method, px, py, got, shifts, z)
                    n += 1
    print(f"  zones: {n} touches match the table")
    mu.mem_write(SCREEN_OBJ + 8, struct.pack("<ii", 2000, 1000))
    st["method"] = 0
    up, down = (1900, 100), (1900, 900)
    for kw, pt, want_shift, why in (
            (dict(gear=GEARS - 1), up, [], "top gear"),
            (dict(gear=-1), down, [], "neutral"),
            (dict(mode=0), up, [], "auto mode"),
            (dict(rev=1), up, [], "reversing"),
            (dict(gear=2, req=3), up, [], "shift under way"),
            (dict(has_car=False), up, [], "no car"),
            (dict(has_tr=False), up, [], "no transmission"),
            (dict(gear=0), down, [-1], "down to neutral from 1st (rpm ok)")):
        car(**kw)
        st["rpm"] = 1000.0
        got, shifts = touch(*pt)
        assert got == 0 and shifts == want_shift, (why, got, shifts)
    car(gear=3)
    st["rpm"] = LIMIT + 1
    assert touch(*down) == (0, []), "would over-rev"
    rpm = [cl for cl in st["calls"] if cl[0] in ("RPM_A", "RPM_B", "RPM_C")]
    assert [cl[0] for cl in rpm] == ["RPM_A", "RPM_B", "RPM_C"] and rpm[1][2] == 3 and rpm[2][2] == 2
    car(gear=3)
    st["rpm"] = 1000.0
    for hit, want in ((BRAKE, 0), (GAS, 0), (BUTTON, BUTTON)):
        got, shifts = touch(*up, hit=hit)
        assert got == want and shifts == ([1] if want == 0 else []), hex(hit)
    assert touch(*up, listeners=True) == (0, []) and not st["calls"], "drag race listener: untouched"
    flag(0x80000000)
    assert touch(*up) == (0, []), "Auto: no shift"
    assert touch(1000, 500) == (0, []), "outside every zone"
    install(False)
    car(gear=2)
    flag(0x80000001)
    assert touch(*up, hit=0) == (0, []) and not st["calls"], "i00: x21 as loaded"


# --------------------------------------------------------------------------- flag and file
def file_test():
    install(True)
    st["method"] = 0
    mu.mem_write(SCREEN_OBJ + 8, struct.pack("<ii", 2000, 1000))
    for body, want in ((None, 0), (struct.pack("<4sII", b"RRGB", 1, 1), 1), (struct.pack("<4sII", b"RRGB", 1, 0), 0),
                       (struct.pack("<4sII", b"XXXX", 1, 1), 0), (struct.pack("<4sII", b"RRGB", 0, 1), 0),
                       (b"RRGB", 0), (b"", 0), (struct.pack("<4sII", b"RRGB", 7, 5), 1)):
        if os.path.exists(F):
            os.remove(F)
        if body is not None:
            open(F, "wb").write(body)
        flag(0)                                         # not read yet
        car(gear=2)
        touch(1900, 100)
        assert flag() == 0x80000000 | want, (body, hex(flag()))
        os.remove(F) if os.path.exists(F) else None
        car(gear=2)
        touch(1900, 100)                                # read once: the file is gone, the flag holds
        assert flag() == 0x80000000 | want
    mu.mem_write(TW + 0x12090, struct.pack("<Q", 0))   # tweakables without the value pointer: Auto, no crash
    mu.mem_write(SYMS["TWEAKS"], struct.pack("<Q", 0))
    car(gear=2)
    assert touch(1900, 100) == (0, []) and not any(cl[0] == "FOPEN" for cl in st["calls"]), "no tweakables: Auto"
    mu.mem_write(SYMS["TWEAKS"], struct.pack("<Q", TW))
    mu.mem_write(TW + 0x12090, struct.pack("<Q", TW + 0x12088))


# --------------------------------------------------------------------------- switch
def switch_test():
    install(True)
    mu.mem_write(SCREEN_OBJ, struct.pack("<Q", VT))
    mu.mem_write(VT + 0x28, struct.pack("<Q", VT + 0x100))
    mu.mem_write(VT + 0x100, struct.pack("<I", 0xD65F03C0))
    for find, fl in ((WID, 1), (WID, 0), (0, 1)):
        st["find"] = find
        flag(0x80000000 | fl)
        run(0x10024F4C0, 0x10024F4C8, {19: SCREEN_OBJ, 0: 0x4444, 1: 1, 20: 0x9999})
        sets = [cl for cl in st["calls"] if cl[0] == "SET_SWITCH"]
        assert sets[0][1:4] == (0x4444, 1, 0), "the original call"
        if find:
            assert ("FIND", SCREEN_OBJ, T.SWITCH_ID, 0, 0) in st["calls"]
            assert sets[1][1:4] == (WID, fl, 0), sets
        else:
            assert len(sets) == 1
        assert x(20) == 0x9999 and x(19) == SCREEN_OBJ
    install(False)
    st["find"] = WID
    run(0x10024F4C0, 0x10024F4C8, {19: SCREEN_OBJ, 0: 0x4444, 1: 1})
    assert [cl[0] for cl in st["calls"]] == ["SET_SWITCH"], "i00"

    install(True)
    stops = []

    def stop(mu, addr, size, ud):
        if addr in (SYMS["HANDLER_BACK"], SYMS["HANDLER_DONE"]):
            stops.append(addr)
            mu.emu_stop()
    h = mu.hook_add(UC_HOOK_CODE, stop)
    for wid_id, event, state, ours in ((T.SWITCH_ID, 3, 1, True), (T.SWITCH_ID, 3, 0, True),
                                       (T.SWITCH_ID, 1, 1, False), (0x12345678, 3, 1, False)):
        mu.mem_write(WID + 0x34, struct.pack("<I", wid_id))
        mu.mem_write(WID + 0x281, bytes([state]))
        flag(0x80000000 | (1 - state))
        if os.path.exists(F):
            os.remove(F)
        stops.clear()
        run(0x10024F7F0, 0x10024FB18, {0: WID, 20: event})
        if ours:
            assert stops == [SYMS["HANDLER_DONE"]] and flag() == 0x80000000 | state
            assert open(F, "rb").read() == struct.pack("<4sII", b"RRGB", 1, state)
        else:
            assert stops == [SYMS["HANDLER_BACK"]] and x(1) & 0xFFFFFFFF == wid_id and not os.path.exists(F)
    mu.hook_del(h)


def main():
    tool_test()
    asm_test()
    i00_test()
    mode_test()
    zones_test()
    file_test()
    switch_test()
    print("rr3_ios_gearbox_test: all checks passed")


if __name__ == "__main__":
    main()
