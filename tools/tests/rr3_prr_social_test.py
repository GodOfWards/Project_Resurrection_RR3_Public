#!/usr/bin/env python3
"""Runs the new code of tools/rr3_prr_social.py in an arm64 emulator
(unicorn: `python3 -m pip install unicorn`) on the develified lib with the
patch, with the game functions it calls replaced by small Python versions,
and checks what it does (v3; v2 passes the old string order, v1 is v2
without the gate):
- set_user (from 0x1cfb838): stores the member id as the replaced
  `str w21, [x22]` did; for any id but 1 it calls the user setter
  0x1c7e634 once with the manager (the ISocialManager base from
  [[GOT 0x1f6d5d0]]+0x28 vfunc +0x10, minus 0x88) and four libc++
  std::strings: id "prr:<member>", name = the leaderboard username (only
  from a valid leaderboard_username.dat, else ""), token "" and "" (v3,
  #403; v1/v2: "prr", "prr:<member>", <name>, ""); for id 1, or when the
  vfunc gives no manager, it sets nothing; it returns to 0x1cfb83c with
  x19..x28 and sp as they were;
- the three worker stubs (LoadFriendVector, PermissionCheck,
  LoadAvatarUrl) mark the request done ([req+0x12] = 1), clear
  [worker+8] and return, with no other call;
- IsLoggedIn branches from 0x1c7a524 straight to 0x1c7a540;
- v2, the friends sync gate (0x1350dec..): with no social friend ids
  (all three id vectors empty) it now goes on to the 10472 send
  (0x1350e3c) when the 600 s have passed, a refresh is forced or it is
  the first visit ([+0x50] = 0), and to the no-send path (0x1350e28)
  otherwise, as it does with ids; v1 (develified bytes there) went to the
  Race Team check (0x1350e0c) instead;
- check/contents tell v1 (`prr-social`), v2 (`prr-social@v2`) and v3
  (`prr-social@v3`) apart.
- the game's own setter 0x1c7e634 and name getter 0x1caf450 (#403),
  with set_user's args: v3 stores ID "prr:<member>" at +0x90 and the
  username at +0xa8, and the player's own name is the username ("Guest"
  without one); the v1/v2 order gives "prr:<member>". The record copy
  0x1cae4ec between them is done in Python.
It does not show that the game's own functions behave as assumed (see
docs/details/prr-social-details.md); only a test in game does.

Usage: python3 tools/tests/rr3_prr_social_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_prr_social as T  # noqa: E402
import rr3_username as U  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
HOOK, BACK = 0x1CFB838, 0x1CFB83C
STUBS = dict(DOC_DIR=0x12A57F0, SNPRINTF=0x1E19830, FOPEN=0x1E17CE0, FREAD=0x1E17EA0,
             FCLOSE=0x1E17CF0, SET_USER=0x1C7E634, VF10=0x60000000, ANY=0x60000010)
BY = {v: k for k, v in STUBS.items()}
DIR = tempfile.mkdtemp() + "/"
PATH = DIR + "leaderboard_username.dat"

develified = bytes(gzip.open(LIB).read())


def patched(v):
    d = bytearray(develified)
    for p in T.PARTS:
        w = T.words(p, v)
        struct.pack_into(f"<{len(w)}I", d, p[0], *w)
    return d


assert T.version(develified) == 0 and T.contents(develified) == ""
v1 = patched(1)
assert T.version(v1) == 1 and T.contents(v1) == "prr-social"
assert struct.unpack_from("<I", v1, 0x1350DF0)[0] == 0x54000141     # v1 leaves the gate
v2 = patched(2)
assert T.version(v2) == 2 and T.contents(v2) == "prr-social@v2"
for p in T.PARTS[:-1]:                                  # v2 = v1 + the gate
    assert T.words(p, 2) == T.words(p, 1)
lib = patched(3)
assert T.version(lib) == 3 and T.contents(lib) == "prr-social@v3"
assert T.VERSION == 3
for p in T.PARTS[1:]:                                   # v3 = v2 + three code words
    assert T.words(p, 3) == T.words(p, 2)
assert sum(a != b for a, b in zip(T.words(T.PARTS[0], 3), T.words(T.PARTS[0], 2))) == 3


def target(a, link):
    w = struct.unpack_from("<I", lib, a)[0]
    imm = w & 0x3FFFFFF
    assert w >> 26 == (0b100101 if link else 0b000101), hex(w)
    return a + 4 * (imm - (1 << 26 if imm >> 25 else 0))


assert target(HOOK, True) == T.SET_USER
assert target(0x1C7A524, False) == 0x1C7A540
assert target(0x1350DF0, False) == 0x1350E18
assert not any(T.PARTS[0][2][1][len(T.CODE):])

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
END = 0xDEAD0000
mu.mem_map(END & ~0xFFF, 0x1000)
STK = 0x80000000
mu.mem_map(STK - 0x10000, 0x10000)
OBJ = 0x61000000
mu.mem_map(OBJ, 0x2000)
G, C, O1, V1, DOCS, STORE, MGR = (OBJ + i * 0x100 for i in range(7))
ISM = MGR + 0x88
mu.mem_write(GOT_PAGE + 0x5D0, struct.pack("<Q", G))
mu.mem_write(G, struct.pack("<Q", C))
mu.mem_write(C + 0x28, struct.pack("<Q", O1))
mu.mem_write(O1, struct.pack("<Q", V1))
mu.mem_write(V1 + 0x10, struct.pack("<Q", STUBS["VF10"]))
mu.mem_write(DOCS, DIR.encode() + b"\0")
X = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(31)]
files = {}
S = dict(calls=[], ism=ISM)


def rstr(a, n=None):
    if n is not None:
        return bytes(mu.mem_read(a, n)).decode()
    b = b""
    while (c := bytes(mu.mem_read(a, 1))) != b"\0":
        b += c
        a += 1
    return b.decode()


def short_string(a):
    """A libc++ std::string at a; the code only makes short ones."""
    b = bytes(mu.mem_read(a, 24))
    assert not b[0] & 1, b
    n = b[0] >> 1
    assert n <= 22 and b[1 + n] == 0, b
    return b[1:1 + n].decode()


def hook_code(mu, addr, size, u):
    n = BY.get(addr)
    if not n:
        return
    x = [mu.reg_read(X[i]) for i in range(5)]
    r = 0
    S["calls"].append(n)
    if n == "VF10":
        assert x[0] == O1
        r = S["ism"]
    elif n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":
        fmt = rstr(x[2])
        if fmt == "%sleaderboard_username.dat":
            assert x[1] == 256
            s = rstr(x[3]) + "leaderboard_username.dat"
        else:
            assert fmt == "prr:%u" and x[1] == 22, fmt
            s = f"prr:{x[3] & 0xFFFFFFFF}"
        r = len(s)
        mu.mem_write(x[0], s.encode()[:x[1] - 1] + b"\0")
    elif n == "FOPEN":
        p, m = rstr(x[0]), rstr(x[1])
        assert p == PATH and m == "r", (p, m)
        if os.path.exists(p):
            h = len(files) + 1
            files[h] = open(p, "rb")
            r = h
    elif n == "FREAD":
        d = files[x[3]].read(x[1] * x[2])
        mu.mem_write(x[0], d)
        r = len(d) // x[1]
    elif n == "FCLOSE":
        files.pop(x[0]).close()
    elif n == "SET_USER":
        S["user"] = (x[0],) + tuple(short_string(a) for a in x[1:5])
    elif n == "ANY":
        raise AssertionError("a stub called out")
    mu.reg_write(X[0], r)


mu.hook_add(UC_HOOK_CODE, hook_code)


def reply(member, ism=ISM):
    """Runs set_user as called from 0x1cfb838; returns the setter's args or None."""
    S.update(calls=[], ism=ism, user=None)
    mu.mem_write(STORE, struct.pack("<I", 0x5555))
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    for i in range(19, 29):
        mu.reg_write(X[i], 0x1000 + i)
    mu.reg_write(X[21], member)
    mu.reg_write(X[22], STORE)
    mu.reg_write(X[30], BACK)                 # bl from 0x1cfb838
    mu.emu_start(T.SET_USER, BACK)
    assert struct.unpack("<I", mu.mem_read(STORE, 4))[0] == member   # replaced str
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
    for i in range(19, 29):
        assert mu.reg_read(X[i]) == {21: member, 22: STORE}.get(i, 0x1000 + i), i
    assert not files
    assert S["calls"].count("SET_USER") <= 1
    return S["user"]


def user(member, name=""):
    return (MGR, f"prr:{member}", name, "", "")     # (manager, id, name, token, fourth)


# set_user
assert reply(42) == user(42)                                # no name file
assert reply(1) is None and S["calls"] == []                # no member: nothing at all
for name in ("Tom_99", "abc", "x" * 16, "a!b?c~d+e*f#"):
    open(PATH, "wb").write(U.record(name))
    assert reply(7) == user(7, name), name
assert reply(0xFFFFFFFF) == user(4294967295, "a!b?c~d+e*f#")
assert reply(0) == user(0, "a!b?c~d+e*f#")
open(PATH, "wb").write(U.record(""))                        # no name in the file
assert reply(7) == user(7)
good = U.record("Valid")
for bad in (b"RRDM" + good[4:], good[:20],
            good[:4] + struct.pack("<I", 0) + good[8:],      # version 0
            good[:8] + struct.pack("<I", 2) + good[12:],     # length 2
            good[:8] + struct.pack("<I", 17) + good[12:]):   # length 17
    open(PATH, "wb").write(bad)
    assert reply(7) == user(7), bad
open(PATH, "wb").write(good)
assert reply(7) == user(7, "Valid")
assert reply(7, ism=0) is None and "SET_USER" not in S["calls"]   # no manager

# the worker stubs: the game's failure path, no call out
WORKER, REQ = OBJ + 0x800, OBJ + 0x900
for fn in (0x1C66098, 0x1C65C68, 0x1C66550):
    S.update(calls=[])
    mu.mem_write(WORKER, struct.pack("<QQ", STUBS["ANY"], REQ))
    mu.mem_write(REQ, bytes(0x20))
    mu.reg_write(X[0], WORKER)
    mu.reg_write(X[30], END)
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    mu.emu_start(fn, END, count=10)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == END and S["calls"] == [], hex(fn)
    assert mu.mem_read(REQ + 0x12, 1)[0] == 1 and struct.unpack("<Q", mu.mem_read(WORKER + 8, 8))[0] == 0
    assert bytes(mu.mem_read(REQ, 0x20)) == bytes(0x12) + b"\1" + bytes(0xD)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100

# v2: the friends sync gate, in a fresh emulator per lib (unicorn keeps
# translated code, so the bytes are not swapped in place). x19 = the
# RacerManager part with the three id vectors at +0x8, +0x20, +0x38 and the
# "done once" flag at +0x50; w21 = 600 s passed, w22 = forced (the code
# before 0x1350dec sets them, and x9/x10 from the ldp at 0x1350dd8).
GATE, SEND, NOSEND, TEAM = 0x1350DEC, 0x1350E3C, 0x1350E28, 0x1350E0C
RM = 0x70000000


def gate(code, ids, flag, timed, forced):
    """Where the gate goes; ids = 1 if the first id vector holds one id."""
    g = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    page = GATE & ~0xFFF
    g.mem_map(page, 0x2000)
    g.mem_write(page, bytes(code[page:page + 0x2000]))
    g.mem_map(RM, 0x1000)
    for off in (0x8, 0x20, 0x38):
        n = 0x48 if ids and off == 0x8 else 0
        g.mem_write(RM + off, struct.pack("<QQ", 0x1000, 0x1000 + n))
    g.mem_write(RM + 0x50, bytes([flag]))
    g.reg_write(X[19], RM)
    g.reg_write(X[21], timed)
    g.reg_write(X[22], forced)
    g.reg_write(X[10], 0x1000)
    g.reg_write(X[9], 0x1000 + (0x48 if ids else 0))
    seen = []

    def stop(g, addr, size, u):
        if addr in (SEND, NOSEND, TEAM):
            seen.append(addr)
            g.emu_stop()

    g.hook_add(UC_HOOK_CODE, stop)
    g.emu_start(GATE, 0, count=16)
    assert len(seen) == 1, seen
    return seen[0]


for flag in (0, 1):
    for timed in (0, 1):
        for forced in (0, 1):
            want = SEND if (timed or forced or not flag) else NOSEND
            for ids in (0, 1):
                assert gate(lib, ids, flag, timed, forced) == want, (ids, flag, timed, forced)
            assert gate(develified, 1, flag, timed, forced) == want      # as with ids
            assert gate(develified, 0, flag, timed, forced) == TEAM      # v1: no ids, Race Team check


# The game's own setter 0x1c7e634 and name getter 0x1caf450 (#403), run on
# the patched lib with the args set_user passes: where each string lands
# (+0x90 ID, +0xa8 Name) and the player's own name the game then shows.
# 0x1cae4ec copies the manager's Name (ISocialManager slot +0x50 = +0xa8)
# into member record +0x38 and the ID (+0x68 = +0x90) into +0x20; that
# copy is done here in Python (analysis/social-login.md section 10).
def game_name(args, member=7):
    g = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    g.mem_map(0, TEXT_END)
    g.mem_write(0, bytes(lib[:TEXT_END]))
    g.mem_map(GOT_PAGE, 0x1000)
    H = 0x70000000
    g.mem_map(H, 0x100000)
    M, VT, NET, STR, MD, APP, GL, VEC, OUT, RET = (H + i * 0x1000 for i in range(10))
    SP = H + 0xF0000

    def sso(addr, s):
        b = s.encode()
        assert len(b) < 23
        g.mem_write(addr, bytes([2 * len(b)]) + b + bytes(23 - len(b)))

    def rd(addr):
        b = bytes(g.mem_read(addr, 24))
        assert not b[0] & 1
        return b[1:1 + b[0] // 2].decode()

    g.mem_write(M, struct.pack("<Q", VT))                 # manager, fields empty
    sso(NET, "Facebook")
    stubs = {0x1E17B60: None, 0x1E17B50: None, 0x1C81490: None,   # log, delete, pair
             0x9EE248: RET, VT + 0x800: NET, VT + 0x900: None}    # map insert: present
    g.mem_write(RET, struct.pack("<Q", 1))
    g.mem_write(VT + 0x108, struct.pack("<Q", VT + 0x800))         # network name
    g.mem_write(VT + 0xB0, struct.pack("<Q", VT + 0x900))          # save
    for i, s in enumerate(args[1:]):
        sso(STR + 0x20 * i, s)
    done, heap = [], [H + 0xA0000]

    def hook(uc, a, size, _):
        x = [uc.reg_read(getattr(R, f"UC_ARM64_REG_X{i}")) for i in range(3)]
        if a == 0x1C67638:                                # string assign (short strings)
            uc.mem_write(x[0], bytes(uc.mem_read(x[1], 24)))
        elif a == 0x1E17B40:                              # operator new
            heap.append(heap[-1] + ((x[0] + 15) & ~15))
            uc.reg_write(R.UC_ARM64_REG_X0, heap[-2])
        elif a == 0x1E17C00:                              # memcpy
            uc.mem_write(x[0], bytes(uc.mem_read(x[1], x[2])))
        elif a == 0x1E17CD0:                              # memcmp
            r = bytes(uc.mem_read(x[0], x[2])) != bytes(uc.mem_read(x[1], x[2]))
            uc.reg_write(R.UC_ARM64_REG_X0, int(r))
        elif a in stubs:
            if stubs[a] is not None:
                uc.reg_write(R.UC_ARM64_REG_X0, stubs[a])
        elif a == 0x1CAF6A0:                              # no name: the "Guest" text
            done.append("Guest")
            uc.emu_stop()
            return
        elif a == END:
            uc.emu_stop()
            return
        else:
            return
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))

    g.mem_map(END & ~0xFFF, 0x1000)
    g.hook_add(UC_HOOK_CODE, hook)
    regs = [M] + [STR + 0x20 * i for i in range(4)]
    for i, v in enumerate(regs):
        g.reg_write(getattr(R, f"UC_ARM64_REG_X{i}"), v)
    g.reg_write(R.UC_ARM64_REG_SP, SP)
    g.reg_write(R.UC_ARM64_REG_LR, END)
    g.emu_start(0x1C7E634, END, count=20000)
    stored = tuple(rd(M + o) for o in (0x90, 0xA8, 0xC0, 0xD8))
    # member data: id, +0x580/+0x584 = -1 (0x1cac474), Facebook record (network 0)
    g.mem_write(MD, struct.pack("<I", member))
    g.mem_write(MD + 0x580, struct.pack("<ii", -1, -1))
    g.mem_write(MD + 0x20, bytes(g.mem_read(M + 0x90, 24)))
    g.mem_write(MD + 0x38, bytes(g.mem_read(M + 0xA8, 24)))
    g.mem_write(GOT_PAGE + 0x5D0, struct.pack("<Q", GL))
    g.mem_write(GL, struct.pack("<Q", APP))
    g.mem_write(VEC, struct.pack("<i", 0))
    g.mem_write(APP + 0x128, struct.pack("<QQ", VEC, VEC + 4))
    g.mem_write(M + 0x10, struct.pack("<Q", MD))          # reuse M as the MemberManager
    g.reg_write(R.UC_ARM64_REG_X0, M)
    g.reg_write(R.UC_ARM64_REG_X8, OUT)
    g.reg_write(R.UC_ARM64_REG_SP, SP)
    g.reg_write(R.UC_ARM64_REG_LR, END)
    g.emu_start(0x1CAF450, END, count=20000)
    return stored, (done[0] if done else rd(OUT))


assert game_name(user(7, "Tom_99")) == (("prr:7", "Tom_99", "", ""), "Tom_99")      # v3
assert game_name(user(7)) == (("prr:7", "", "", ""), "Guest")                      # v3, no name
assert game_name((MGR, "prr", "prr:7", "Tom_99", "")) == (("prr", "prr:7", "Tom_99", ""), "prr:7")  # v1/v2 order
print("all checks passed")
