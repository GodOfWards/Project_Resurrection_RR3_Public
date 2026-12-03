#!/usr/bin/env python3
"""Runs the new code of tools/rr3_prr_login.py in an arm64 emulator
(unicorn: `python3 -m pip install unicorn`) on the develified lib's own code
(.text and .rodata mapped), so the game's hmac_sha256 (0x163651c) really
runs. The other game functions it calls are replaced by small Python
versions. Checks (v5; its code is v2's with a new title (v4) and
login_rooms (v5), so the code checks run on v2, then the URL checks again
on v4 and v5):
- the URL it opens is https://rr3-upload.example.org/prr/login?v=1&m=<member>
  &c=<code>, with the code tools/rr3_cc_server.py login_code computes for the
  same secret, member and minute (and this tool's own `url` command), and the
  title is "Project Real Resurrection" (v1..v3) or "Project Resurrection"
  (v4), both as libc++ std::strings;
- member ids up to 0xffffffff print as unsigned;
- nothing opens for member id 1, without the secret file, or with a file
  that is not 32 bytes;
- it returns to its caller with callee-saved registers, sp and lr as they
  were;
- v2: called through login_ext (Community > Get Support) it opens the same
  URL in the phone's browser (0x1cbc61c, url only) and puts the caller's
  x21 back; called directly (debug entry, Settings) it opens the in-game
  browser as v1;
- v5: called through login_rooms (the OMP ROOMS tab, rr3_omp_leaguecard.py
  v8) it opens the same URL with `&next=rooms` in the in-game browser and
  puts the caller's x21 back; nothing for member id 1 or without the
  secret; called directly (or through login_ext) it opens the v4 URL;
- v2: set_hook (Settings setup) keeps the Logout button at screen+0x2e8,
  sets label 0x186ba to SET_TEXT, hides 0x186bb, returns x8 = the screen's
  vtable with x19/x20 kept; com_hook (Community setup) makes the replaced
  ticket-dot call with the same arguments, sets label 0x4e34 to COM_TEXT
  and hides 0x4e40; a missing widget is skipped;
- the patch sites: v2's branches go where they should, --version 1 writes
  v1 exactly, --restore gives the develified lib back;
- v5 (default) = v4 with v5's code (one word in login, the tail after
  com_text); v4 -> v5 and back; v4 = v3 with v4's code; v3 = v2 with the two Community sites
  develified; v4, v3 and v1
  are still recognised with rr3_community.py's bytes there, leave them in
  place, and only take back v2's; --version 2 refuses to write over them;
- --url-base (#1354): the default outputs (v1..v5) are byte for byte the
  ones before the option (sha256 pinned); with a 30-character base (the
  limit) the emulated v5 code opens BASE/prr/login?... from login,
  login_ext and login_rooms (&next=rooms); only the two format slots
  change, `check` reads the base back for v5 and v1, `url --url-base`
  prints the same URL; 31 characters, '%', a trailing '/', no scheme are
  refused and OUT is not written; a shorter base over a longer one leaves
  zeros after it.
It does not show that the game's own functions behave as assumed (see
docs/details/prr-login-details.md); only a test in game does.

Usage: python3 tools/tests/rr3_prr_login_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import hashlib
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_prr_login as T  # noqa: E402
import rr3_cc_server as SRV  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
STUBS = dict(DOC_DIR=0x12A57F0, SNPRINTF=0x1E19830, FOPEN=0x1E17CE0, FREAD=0x1E17EA0,
             FCLOSE=0x1E17CF0, TIME=0x1E17C70, OPEN_URL=0x1CBCB14, MEMSET=0x1E17C40,
             OPEN_EXT=0x1CBC61C, DYNCAST=0x1E17C80, ASSIGN=0x15DA06C, SETTEXT=0x10D5F38,
             DELETE=0x1E17B50, HIDE=0x10BD5F0, HIDE_DOT=0x106AA4C,
             VF80=0x60000000, VF20=0x60000010, FIND=0x60000020)
BY = {v: k for k, v in STUBS.items()}
DIR = tempfile.mkdtemp() + "/"
PATH = DIR + "prr_secret.dat"
END = 0xDEAD0000

develified = gzip.open(LIB).read()
lib = bytearray(develified)
assert T.version(lib) == 0
for addr, dev, by in T.PARTS:
    lib[addr:addr + len(dev)] = by.get(2, dev)
assert T.version(lib) == 2
# the handler's first instruction branches to the code
h = struct.unpack_from("<I", lib, T.HANDLER)[0]
imm = h & 0x3FFFFFF
assert h >> 26 == 0b000101 and T.HANDLER + 4 * (imm - (1 << 26 if imm >> 25 else 0)) == T.LOGIN
assert not any(T.PARTS[0][2][2][4 * len(T.CODE_V2):])
# v2 = v1's code with one call changed, then the new code
assert T.CODE_V2[:len(T.CODE)] == T.CODE[:93] + (T.CODE_V2[93],) + T.CODE[94:]


def target(addr, word):
    """Target of a b / bl at addr, and 1 for bl."""
    assert word >> 26 in (0b000101, 0b100101), hex(word)
    imm = word & 0x3FFFFFF
    return addr + 4 * (imm - (1 << 26) if imm >> 25 else imm), word >> 31


def word(a):
    return struct.unpack_from("<I", lib, a)[0]


assert target(T.LOGIN + 4 * 93, word(T.LOGIN + 4 * 93)) == (0x1583B04, 1)   # bl open_sel
assert target(0x1515E98, word(0x1515E98)) == (T.LOGIN, 1)          # Settings: bl login
assert target(0x1515E9C, word(0x1515E9C)) == (0x1516394, 0)        # b exit
assert target(0x1514BE0, word(0x1514BE0)) == (T.SET_HOOK, 1)
assert target(0xD6D710, word(0xD6D710)) == (T.LOGIN_EXT, 1)        # Community: bl login_ext
assert target(0xD6D714, word(0xD6D714)) == (0xD6D934, 0)           # b exit
assert target(0xD6DE34, word(0xD6DE34)) == (T.COM_HOOK, 1)
assert target(0xD6DE34, struct.unpack_from("<I", develified, 0xD6DE34)[0]) == (0x106AA4C, 1)
code = bytes(T.PARTS[0][2][2])
assert T.SET_TEXT.encode() + b"\0" in code and T.COM_TEXT.encode() + b"\0" in code

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
TEXT_END = 0x1E1A000                         # .rodata .. .text (VMA == file offset)
mu.mem_map(0, TEXT_END)
mu.mem_write(0, bytes(lib[:TEXT_END]))
for p in set(a & ~0xFFF for a in STUBS.values() if a >= TEXT_END):
    mu.mem_map(p, 0x1000)
for a in STUBS.values():
    mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
GOT_PAGE = 0x1F6D000
mu.mem_map(GOT_PAGE, 0x1000)
mu.mem_map(END & ~0xFFF, 0x1000)
STK, TLS = 0x80000000, 0x70000000
mu.mem_map(STK - 0x10000, 0x10000)
mu.mem_map(TLS, 0x1000)
mu.mem_write(TLS + 0x28, struct.pack("<Q", 0x5AFE5AFE))   # stack guard
mu.reg_write(R.UC_ARM64_REG_TPIDR_EL0, TLS)
# member id chain: [GOT 0x1f6d5d0] -> G; [G] -> C; [C+0x28] -> O1 (vtable +0x80
# -> VF80 returns O2); [O2] vtable +0x20 -> VF20 returns MEM (u32 member)
OBJ = 0x61000000
mu.mem_map(OBJ, 0x2000)
G, C, O1, V1, O2, V2, MEM, DOCS = (OBJ + i * 0x100 for i in range(8))
mu.mem_write(GOT_PAGE + 0x5D0, struct.pack("<Q", G))
mu.mem_write(G, struct.pack("<Q", C))
mu.mem_write(C + 0x28, struct.pack("<Q", O1))
mu.mem_write(O1, struct.pack("<Q", V1))
mu.mem_write(V1 + 0x80, struct.pack("<Q", STUBS["VF80"]))
mu.mem_write(O2, struct.pack("<Q", V2))
mu.mem_write(V2 + 0x20, struct.pack("<Q", STUBS["VF20"]))
mu.mem_write(DOCS, DIR.encode() + b"\0")
X = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(31)]
files = {}
S = dict(now=0, opened=[])


def rstr(a, n=None):
    if n is not None:
        return bytes(mu.mem_read(a, n)).decode()
    b = b""
    while (c := bytes(mu.mem_read(a, 1))) != b"\0":
        b += c
        a += 1
    return b.decode()


def cxx_string(a):
    """A libc++ std::string at a."""
    cap, size, data = struct.unpack("<QQQ", mu.mem_read(a, 24))
    if cap & 1:
        assert cap - 1 > size
        return rstr(data, size)
    n = cap >> 1 & 0x7F
    return rstr(a + 1, n)


def hook_code(mu, addr, size, u):
    n = BY.get(addr)
    if not n:
        return
    x = [mu.reg_read(X[i]) for i in range(5)]
    r = 0
    if n == "VF80":
        assert x[0] == O1
        r = O2
    elif n == "VF20":
        assert x[0] == O2
        r = MEM
    elif n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":
        fmt = rstr(x[2])
        if fmt == "%sprr_secret.dat":
            s = rstr(x[3]) + "prr_secret.dat"
        else:
            assert fmt in (BASE[0] + "/prr/login?v=1&m=%u&c=%s",
                           BASE[0] + "/prr/login?v=1&m=%u&c=%s&next=rooms"), fmt
            s = fmt.replace("%u", str(x[3] & 0xFFFFFFFF)).replace("%s", rstr(x[4]))
        r = len(s)
        s = s.encode()[:x[1] - 1]
        mu.mem_write(x[0], s + b"\0")
    elif n == "FOPEN":
        p, m = rstr(x[0]), rstr(x[1])
        assert p == PATH and m == "r", (p, m)
        if not os.path.exists(p):
            r = 0
        else:
            h = len(files) + 1
            files[h] = open(p, "rb")
            r = h
    elif n == "FREAD":
        d = files[x[3]].read(x[1] * x[2])
        mu.mem_write(x[0], d)
        r = len(d) // x[1]
    elif n == "FCLOSE":
        files.pop(x[0]).close()
    elif n == "TIME":
        assert x[0] == 0
        r = S["now"]
    elif n == "MEMSET":
        mu.mem_write(x[0], bytes([x[1] & 0xFF]) * x[2])
        r = x[0]
    elif n == "OPEN_URL":
        S["opened"].append((cxx_string(x[0]), cxx_string(x[1])))
    elif n == "OPEN_EXT":
        S["opened"].append(("external", cxx_string(x[0])))
    elif n == "FIND":
        assert x[0] == SCREEN and x[2] == 0 and x[3] == 0
        r = WIDGETS.get(x[1] & 0xFFFFFFFF, 0)
        S["found"].append(x[1] & 0xFFFFFFFF)
    elif n == "DYNCAST":
        assert x[3] == 0
        r = x[0] if x[0] in LABELS else 0
    elif n == "ASSIGN":
        t = rstr(x[1]).encode()
        buf = HEAP + 0x100 * len(S["texts"])
        mu.mem_write(buf, t + b"\0")
        mu.mem_write(x[0], struct.pack("<QQQ", 0x41, len(t), buf))   # long string
        r = x[0]
    elif n == "SETTEXT":
        S["texts"].append((x[0], cxx_string(x[1]), x[2] & 0xFFFFFF))
    elif n == "DELETE":
        S["freed"].append(x[0])
    elif n == "HIDE":
        S["hidden"].append(x[0])
    elif n == "HIDE_DOT":
        S["dot"].append((x[0], x[1] & 0xFFFFFFFF))
    mu.reg_write(X[0], r)


mu.hook_add(UC_HOOK_CODE, hook_code)


# a screen for the hooks: vtable +0x28 = FIND; widgets by id
SCREEN, SVT, HEAP = OBJ + 0x1000, OBJ + 0x1400, 0x62000000
mu.mem_map(HEAP, 0x10000)
mu.mem_write(SCREEN, struct.pack("<Q", SVT))
mu.mem_write(SVT + 0x28, struct.pack("<Q", STUBS["FIND"]))
LBL_SET, LOGO_SET, LBL_COM, LOGO_COM = (HEAP + 0x8000 + i * 0x400 for i in range(4))
LABELS = {LBL_SET, LBL_COM}
for lb, fmt in ((LBL_SET, 0x030201), (LBL_COM, 0x0A0B0C)):
    mu.mem_write(lb + 0x240, struct.pack("<I", fmt)[:3])
ALL = {0x186BA: LBL_SET, 0x186BB: LOGO_SET, 0x4E34: LBL_COM, 0x4E40: LOGO_COM}
WIDGETS = dict(ALL)


def hook(entry, x0, x1=0):
    """Runs a setup hook with x19 = the screen; returns x8."""
    S.update(found=[], texts=[], freed=[], hidden=[], dot=[])
    mu.mem_write(SCREEN + 0x2E8, struct.pack("<Q", 0))
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(X[30], END)
    for i in range(19, 29):
        mu.reg_write(X[i], 0x1000 + i)
    mu.reg_write(X[19], SCREEN)
    mu.reg_write(X[0], x0)
    mu.reg_write(X[1], x1)
    mu.emu_start(entry, END)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
    assert mu.reg_read(X[19]) == SCREEN
    for i in range(20, 29):
        assert mu.reg_read(X[i]) == 0x1000 + i, i
    return mu.reg_read(X[8])


def tap(member, now, entry=None, x21=0x1015):
    """Runs the entry; returns what it opened ([] or [(url, title)])."""
    S.update(now=now, opened=[])
    mu.mem_write(MEM, struct.pack("<I", member))
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(X[30], END)
    for i in range(19, 29):
        mu.reg_write(X[i], 0x1000 + i)
    mu.reg_write(X[21], x21)
    mu.reg_write(X[0], 0xF00C)
    mu.emu_start(entry or T.LOGIN, END)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
    for i in range(19, 29):
        assert mu.reg_read(X[i]) == (x21 if i == 21 else 0x1000 + i), i
    assert not files
    return S["opened"]


def expect(secret, member, now, rooms=False):
    code = SRV.login_code(secret.hex(), member, now // SRV.LOGIN_PERIOD_S)
    assert code == T.login_code(secret, member, now)
    url = f"{BASE[0]}/prr/login?v=1&m={member}&c={code}" + ("&next=rooms" if rooms else "")
    assert url == (BASE[0] + T.LOGIN_PATH + (T.ROOMS_NEXT if rooms else "")).format(member=member, code=code)
    if BASE[0] == "https://rr3-upload.example.org":
        assert url == (T.URL_ROOMS if rooms else T.URL).format(member=member, code=code)
    return [(url, TITLE[0])]


TITLE = [T.TITLE_OLD]                                  # v2's code is in the emulator
BASE = [T.URL_BASE]                                    # the login URL's base in the emulated code
BASE30 = "https://rr3x.example.org:62002"              # #1354: --url-base at its limit
assert len(BASE30) == T.BASE_MAX == 30


SECRET = bytes(range(32))
assert tap(42, 1_800_000_000) == []                    # no file
open(PATH, "wb").write(SECRET)
for member, now in ((42, 1_800_000_000), (2, 1_800_000_059), (2, 1_800_000_060),
                    (123456789, 1_761_650_000), (0xFFFFFFFF, 0x1_2345_6789), (0, 60)):
    got = tap(member, now)
    assert got == expect(SECRET, member, now), (member, now, got)
assert tap(42, 1_800_000_059) != tap(42, 1_800_000_060)  # a new code each minute
assert tap(1, 1_800_000_000) == []                     # no member yet
for bad in (b"", SECRET[:31], SECRET + b"x"):
    open(PATH, "wb").write(bad)
    assert tap(42, 1_800_000_000) == [], bad
open(PATH, "wb").write(bytes([0xFF]) * 32)
assert tap(7, 1_800_000_000) == expect(bytes([0xFF]) * 32, 7, 1_800_000_000)
# v2: login_ext opens the phone's browser with the same URL
for member, now in ((42, 1_800_000_000), (0xFFFFFFFF, 0x1_2345_6789)):
    want = expect(bytes([0xFF]) * 32, member, now)
    assert tap(member, now, T.LOGIN_EXT) == [("external", want[0][0])]
    assert tap(member, now, T.LOGIN_EXT, x21=0x5A5A) == [("external", want[0][0])]
    assert tap(member, now) == want                      # direct: in-game browser
assert tap(1, 1_800_000_000, T.LOGIN_EXT) == []         # no member yet
# v4: the same with the new title (only the title and its length differ)
mu.mem_write(T.CAVE, bytes(T.PARTS[0][2][4]))
mu.ctl_remove_cache(T.CAVE, T.SLICE_END)               # drop v2's translated code
TITLE[0] = T.TITLE
for member, now in ((42, 1_800_000_000), (0xFFFFFFFF, 0x1_2345_6789)):
    want = expect(bytes([0xFF]) * 32, member, now)
    assert tap(member, now) == want
    assert tap(member, now, T.LOGIN_EXT) == [("external", want[0][0])]
assert tap(1, 1_800_000_000) == []
# v5: login_rooms adds &next=rooms; the other entries are as v4
mu.mem_write(T.CAVE, bytes(T.PARTS[0][2][5]))
mu.ctl_remove_cache(T.CAVE, T.SLICE_END)
for member, now in ((42, 1_800_000_000), (0xFFFFFFFF, 0x1_2345_6789), (0, 60)):
    want = expect(bytes([0xFF]) * 32, member, now)
    rooms = expect(bytes([0xFF]) * 32, member, now, rooms=True)
    assert tap(member, now, T.LOGIN_ROOMS) == rooms
    assert tap(member, now, T.LOGIN_ROOMS, x21=0x5A5A) == rooms
    assert tap(member, now) == want                      # direct: v4's URL
    assert tap(member, now, T.LOGIN_EXT) == [("external", want[0][0])]
assert tap(1, 1_800_000_000, T.LOGIN_ROOMS) == []
# v5 with --url-base at its limit (#1354): every entry opens the new base
mu.mem_write(T.CAVE, T.rebase(bytes(T.PARTS[0][2][5]), 5, BASE30))
mu.ctl_remove_cache(T.CAVE, T.SLICE_END)
BASE[0] = BASE30
for member, now in ((42, 1_800_000_000), (0xFFFFFFFF, 0x1_2345_6789)):
    want = expect(bytes([0xFF]) * 32, member, now)
    assert tap(member, now, T.LOGIN_ROOMS) == expect(bytes([0xFF]) * 32, member, now, rooms=True)
    assert tap(member, now) == want
    assert tap(member, now, T.LOGIN_EXT) == [("external", want[0][0])]
BASE[0] = T.URL_BASE
mu.mem_write(T.CAVE, bytes(T.PARTS[0][2][5]))
mu.ctl_remove_cache(T.CAVE, T.SLICE_END)
os.rename(PATH, PATH + ".off")
assert tap(42, 1_800_000_000, T.LOGIN_ROOMS) == []      # no secret
os.rename(PATH + ".off", PATH)
assert T.CODE_V5[:len(T.CODE_V4)] == T.CODE_V4[:T.PICK_AT] + (T.CODE_V5[T.PICK_AT],) + T.CODE_V4[T.PICK_AT + 1:]
assert target(T.CAVE + 4 * T.PICK_AT, T.CODE_V5[T.PICK_AT]) == (T.LOGIN_ROOMS + 24, 1)   # bl pick_fmt
diff = [i for i in range(4 * len(T.CODE_V2)) if T.w(*T.CODE_V2)[i] != T.w(*T.CODE_V4)[i]]
assert len(T.CODE_V4) == len(T.CODE_V2) and max(diff) - min(diff) < 0x200, diff
mu.mem_write(T.CAVE, bytes(lib[T.CAVE:T.SLICE_END]))
mu.ctl_remove_cache(T.CAVE, T.SLICE_END)
TITLE[0] = T.TITLE_OLD
os.remove(PATH)
assert tap(42, 1_800_000_000, T.LOGIN_EXT) == []        # no secret

# v2: Settings setup hook
BTN = 0xB077
x8 = hook(T.SET_HOOK, BTN)
assert struct.unpack("<Q", mu.mem_read(SCREEN + 0x2E8, 8))[0] == BTN   # replaced str
assert x8 == SVT                                        # as 0x1514bec expects
assert S["texts"] == [(LBL_SET, T.SET_TEXT, 0x030201)], S["texts"]
assert S["hidden"] == [LOGO_SET] and S["found"] == [0x186BA, 0x186BB]
# v2: Community setup hook
hook(T.COM_HOOK, 0xC7C7, 0x656A7C99)
assert S["dot"] == [(0xC7C7, 0x656A7C99)]               # the replaced call, same args
assert S["texts"] == [(LBL_COM, T.COM_TEXT, 0x0A0B0C)], S["texts"]
assert S["hidden"] == [LOGO_COM]
# missing widgets are skipped
WIDGETS.clear()
assert hook(T.SET_HOOK, BTN) == SVT and not S["texts"] and not S["hidden"]
hook(T.COM_HOOK, 1, 2)
assert S["dot"] == [(1, 2)] and not S["texts"] and not S["hidden"]
WIDGETS.update(ALL)
LABELS.clear()                                          # not a GuiLabel
hook(T.SET_HOOK, BTN)
assert not S["texts"] and S["hidden"] == [LOGO_SET]

# the tool: v5 by default, --version 4 / 3 / 2 / 1 = v4 / v3 / v2 / v1 exactly, --restore = develified
import subprocess  # noqa: E402
import rr3_community as COM  # noqa: E402
TOOL = os.path.join(HERE, "..", "rr3_prr_login.py")
COM_TOOL = os.path.join(HERE, "..", "rr3_community.py")
src, o1, o2, o3, back, c, o3c, x, o4, o5 = (DIR + n for n in ("dev.so", "v1.so", "v2.so", "v3.so", "back.so",
                                                            "c.so", "v3c.so", "x.so", "v4.so", "v5.so"))
open(src, "wb").write(develified)
for args in (("patch", src, o2, "--version", "2"), ("patch", src, o1, "--version", "1"),
             ("patch", o2, back, "--restore"), ("patch", src, o3, "--version", "3"),
             ("patch", src, o4, "--version", "4"), ("patch", src, o5)):
    subprocess.run([sys.executable, TOOL, *args], check=True, capture_output=True)
assert open(o2, "rb").read() == bytes(lib)
v3 = bytearray(open(o3, "rb").read())
assert T.version(v3) == 3 and T.contents(v3) == "prr-login@v3"
want = bytearray(lib)
for a in T.COMMUNITY:
    n = len(next(dev for b, dev, _ in T.PARTS if b == a))
    want[a:a + n] = develified[a:a + n]
assert v3 == want                                       # v2 minus the Community sites
# v2 -> v3 takes the Community sites back
subprocess.run([sys.executable, TOOL, "patch", o2, x, "--version", "3"], check=True, capture_output=True)
assert open(x, "rb").read() == v3
# v4 = v3 with v4's code in the slice; v3 -> v4 and back
v4 = bytearray(open(o4, "rb").read())
assert T.version(v4) == 4 and T.contents(v4) == "prr-login@v4"
want = bytearray(v3)
want[T.CAVE:T.SLICE_END] = T.PARTS[0][2][4]
assert v4 == want and T.TITLE.encode() + b"\0" in v4[T.CAVE:T.SLICE_END]
for a, b, args in ((o3, o4, ("--version", "4")), (o4, o3, ("--version", "3"))):
    subprocess.run([sys.executable, TOOL, "patch", a, x, *args], check=True, capture_output=True)
    assert open(x, "rb").read() == open(b, "rb").read()
# v5 = v4 with v5's code in the slice; v4 -> v5 and back
v5 = bytearray(open(o5, "rb").read())
assert T.version(v5) == 5 and T.contents(v5) == "prr-login@v5"
want = bytearray(v4)
want[T.CAVE:T.SLICE_END] = T.PARTS[0][2][5]
assert v5 == want and b"&next=rooms\0" in v5[T.CAVE:T.SLICE_END]
assert {i for i in range(len(v5)) if v5[i] != v4[i]} <= set(range(T.CAVE, T.SLICE_END))
for a, b, args in ((o4, o5, ()), (o5, o4, ("--version", "4"))):
    subprocess.run([sys.executable, TOOL, "patch", a, x, *args], check=True, capture_output=True)
    assert open(x, "rb").read() == open(b, "rb").read()
r = subprocess.run([sys.executable, TOOL, "check", o5], capture_output=True, text=True)
assert "patched v5" in r.stdout and "login_rooms" in r.stdout
r = subprocess.run([sys.executable, TOOL, "url", "/dev/null", "1", "--rooms"], capture_output=True)
assert r.returncode                                      # not a secret file
r = subprocess.run([sys.executable, TOOL, "check", o3], capture_output=True, text=True)
assert "patched v3" in r.stdout and T.TITLE_OLD in r.stdout
# with rr3_community.py: recognised, left in place, v2 refused
subprocess.run([sys.executable, COM_TOOL, "patch", o3, o3c], check=True, capture_output=True)
v3c = bytearray(open(o3c, "rb").read())
assert T.version(v3c) == 3 and COM.version(v3c) == COM.VERSION
r = subprocess.run([sys.executable, TOOL, "patch", o3c, x, "--version", "2"], capture_output=True)
assert r.returncode and b"rr3_community.py holds" in r.stderr
subprocess.run([sys.executable, TOOL, "patch", o3c, x, "--restore"], check=True, capture_output=True)
xc = bytearray(open(x, "rb").read())
assert T.version(xc) == 0 and COM.version(xc) == COM.VERSION
subprocess.run([sys.executable, COM_TOOL, "patch", src, c], check=True, capture_output=True)
for v in (1, 3, 4, 5):
    subprocess.run([sys.executable, TOOL, "patch", c, x, "--version", str(v)], check=True, capture_output=True)
    xc = bytearray(open(x, "rb").read())
    assert T.version(xc) == v and COM.version(xc) == COM.VERSION
v1 = bytearray(open(o1, "rb").read())
assert T.version(v1) == 1 and T.contents(v1) == "prr-login"
assert {i for i in range(len(v1)) if v1[i] != develified[i]} <= set(
    i for a, dev, by in T.PARTS if 1 in by for i in range(a, a + len(dev)))
assert T.contents(lib) == "prr-login@v2"
assert open(back, "rb").read() == develified

# --url-base (#1354): the defaults byte for byte as before the option (sha256 of the tool's output then)
PINNED = {o1: "233fe5b6cbaf9d986df60e9cf630e027bf6f70f3c96300c696792e81e50c2183",
          o2: "d3be62c281606ef7eb71099ad553072ea08021c43fae5c34c3940bbc93b6f1d2",
          o3: "b1b29227f7cc400ef888ffd5538aa6c72fc230d76d7d83a5e677be1016473abb",
          o4: "4010c801e98bdb70a879bf4a53a4aeb45b488337251a874254a0de6492bbd526",
          o5: "1cb14405591f87d9e67b7fd8a9d50f6fc09b70a359dac227e7cc6da30ee781ee"}
for f, h in PINNED.items():
    assert hashlib.sha256(open(f, "rb").read()).hexdigest() == h, f
b5, b1, no = DIR + "b5.so", DIR + "b1.so", DIR + "no.so"
subprocess.run([sys.executable, TOOL, "patch", src, b5, "--url-base", BASE30], check=True, capture_output=True)
subprocess.run([sys.executable, TOOL, "patch", src, b1, "--url-base", BASE30, "--version", "1"], check=True,
               capture_output=True)
d5, d1 = bytearray(open(b5, "rb").read()), bytearray(open(b1, "rb").read())
assert T.version(d5) == 5 and T.base_of(d5) == BASE30 and T.contents(d5) == "prr-login@v5 url=" + BASE30   # #1358
assert T.version(d1) == 1 and T.base_of(d1) == BASE30 and T.contents(d1) == "prr-login url=" + BASE30
fmt = range(T.CAVE + T.FMT_AT, T.CAVE + T.FMT_AT + T.FMT_SIZE)
rooms_fmt = range(T.CAVE + T.ROOMS_FMT_AT, T.SLICE_END)
assert {i for i in range(len(d5)) if d5[i] != v5[i]} <= set(fmt) | set(rooms_fmt)
assert {i for i in range(len(d1)) if d1[i] != v1[i]} <= set(fmt)
assert (BASE30 + "/prr/login?v=1&m=%u&c=%s&next=rooms\0").encode() in d5[T.CAVE:T.SLICE_END]
for f, v in ((b5, 5), (b1, 1)):
    r = subprocess.run([sys.executable, TOOL, "check", f], capture_output=True, text=True)
    assert f"patched v{v}" in r.stdout and f"login URL {BASE30}/prr/login" in r.stdout, r.stdout
import rr3_omp_leaguecard as LC  # noqa: E402
assert LC.has_login_rooms(d5)                            # leaguecard v8+ still finds login_rooms
subprocess.run([sys.executable, TOOL, "patch", b5, x, "--url-base", "http://a.io"], check=True, capture_output=True)
dx = bytearray(open(x, "rb").read())
n = len("http://a.io/prr/login?v=1&m=%u&c=%s")
assert T.base_of(dx) == "http://a.io" and dx[T.CAVE + T.FMT_AT + n:T.CAVE + T.FMT_AT + T.FMT_SIZE] == bytes(T.FMT_SIZE - n)
assert not dx[T.CAVE + T.ROOMS_FMT_AT + n + len("&next=rooms"):T.SLICE_END].strip(b"\0")
for bad_base in (BASE30 + "x", "https://rr3.example.org/", "https://rr3.example.org/%s", "rr3.example.org",
                 "https://a.org/{x}", "https://a.org/?a", "https://a.org#a", "http:///a"):     # #1358
    r = subprocess.run([sys.executable, TOOL, "patch", src, no, "--url-base", bad_base], capture_output=True, text=True)
    assert r.returncode and "--url-base" in r.stderr and not os.path.exists(no), (bad_base, r.stderr)
open(PATH, "wb").write(SECRET)
# `url --url-base` with '{' or '}' (#1358): a clear refusal, not a str.format KeyError
for bad_base in ("https://a.org/{x}", "https://a.org/}"):
    r = subprocess.run([sys.executable, TOOL, "url", PATH, "42", "--url-base", bad_base], capture_output=True, text=True)
    assert r.returncode == 1 and "can't hold" in r.stderr and "Traceback" not in r.stderr, r.stderr
# a plain http base: patched, with the WebView warning on stderr (#1358)
r = subprocess.run([sys.executable, TOOL, "patch", src, x, "--url-base", "http://a.io"], check=True,
                   capture_output=True, text=True)
assert "in-game WebView" in r.stderr and "most likely blocks plain http" in r.stderr, r.stderr
r = subprocess.run([sys.executable, TOOL, "patch", src, x, "--url-base", BASE30], check=True, capture_output=True,
                   text=True)
assert "warning" not in r.stderr, r.stderr
r = subprocess.run([sys.executable, TOOL, "url", PATH, "42", "1800000000", "--rooms", "--url-base", BASE30],
                   check=True, capture_output=True, text=True)
BASE[0], TITLE[0] = BASE30, T.TITLE
assert r.stdout.strip() == expect(SECRET, 42, 1_800_000_000, rooms=True)[0][0]
subprocess.run([sys.executable, TOOL, "patch", b5, x, "--restore"], check=True, capture_output=True)
assert open(x, "rb").read() == develified
print("all checks passed")
