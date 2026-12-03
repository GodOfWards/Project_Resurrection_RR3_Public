#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_prr_social.py v1.0.

Always: a round trip on a synthetic Mach-O (no game file).
With the i00 executable as argument (needs unicorn and capstone): runs the
iOS port of tools/rr3_prr_social.py v1 in an arm64 emulator
(unicorn) on the i00 RealRacing3 (md5 07616e0d167ff131019fb0cb305e37e5)
with every site patched in memory: the hook word at 0x10172cf2c, the
IsLoggedIn branch, the three AppleFacebookWorker stubs and set_user
(the tool's CODE at 0x102b51000). As much as possible runs the game's
own code; libc/libc++ calls, logging, Save, the event post, the blob
writer and the Cloudcell send are small Python stubs that record what
they get.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Checks:
- set_user, entered through the patched `bl` at 0x10172cf2c, returns to
  0x10172cf30 with x19..x29, sp and x18 as they were; stores the member
  id as the replaced `str w21, [x22]` did; for member 1 nothing else runs;
- the manager comes from [[0x103287ff0]]+0x48 -> SocialMedia vfunc +0x10
  (the game's 0x1016e1bd0 / GetSocialManager 0x1016e0ccc) minus 0xa8, and
  the game's setter 0x1016e9cc4 runs on it: manager +0xb0/+0xc8/+0xe0/
  +0xf8 (id, name, token, fourth; #403) end as iOS libc++ short strings
  "prr:<member>", <name>, "", "" (v1.1; v1.0 passed "prr" first)
  (Android writes the same four strings, tools/tests/rr3_prr_social_test.py);
  name only from a valid leaderboard_username.dat; with the user changed
  the setter calls Save (vfunc +0xb0) once and posts one SocialAuthPackage
  (vtable 0x102c5f858, network type 0) to [manager+0x148]; the same user
  again: no post; a null Facebook manager: the setter is not called;
- _snprintf gets its variadic arguments at [sp] (Apple arm64): "prr:%u"
  with the member as a 64-bit slot, "%s/leaderboard_username.dat" with the
  Documents path; fopen mode "rb"; no file left open;
- IsLoggedIn (through its ISocialManager thunk 0x1016fdf64, vfunc +0x30 as
  the 71 checks call it): with the patch the id counts as logged in and
  the worker's GetSessionValid is never called; without the patch (the
  original word put back) GetSessionValid false logs the user out (the
  four strings cleared) - why the branch is needed;
- each worker stub, reached through the game's own action queue: the
  request is made by the game's request function, the queue start
  0x1016ec1a0 runs SocialWorker::ActionBegin 0x10173014c, which branches
  to the stub; the stub marks the action done (+0x12 = 1), clears
  [worker+8] and returns with no other call (no ObjC); then the manager's
  Update 0x1016ed1e4 dispatches the completion (0x1016ec8a0 by type) and
  the request's callback gets the failure value: LoadFriendVector (type 5,
  completion 0x1016eca7c) a null friend list, PermissionCheck (type 2,
  0x1016fe508) false, LoadAvatarUrl (type 9 via 0x101700430, completion
  0x1016ebc98) a null avatar; the queue ends empty, data and action freed;
- the same request state as the game's own failure paths (original bytes
  put back): LoadFriendVector with the "FB disabled" global byte set
  (0x10170fdf8), PermissionCheck with GetSessionValid false (0x10170fa70),
  LoadAvatarUrlComplete with an empty URL (0x101700640);
- the friends path end to end: SocialMedia::UpdateCloudcellFriends
  0x1016e0f5c asks the (patched) logged-in Facebook manager for friends,
  the stub fails the request, Update runs the completion, which calls
  SocialMedia::LoadFriendVectorCallback 0x1016e11b8 with a null list; it
  removes Facebook (type 0) from the pending list and, the list empty,
  sends Cloudcell sync 10556 (0x293c) / 4776 (0x12a8) with the blob
  u32 0 (friends) + u32 0 (networks) - the same as Android's OnFriends
  0x1d06b78 with a null list.
It does not show that the game behaves this way at run time (threads,
ObjC, the server); only a test in game does.

Usage: python3 ios/tools/tests/rr3_ios_prr_social_test.py [path/to/i00/RealRacing3]
"""
import hashlib
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import ios_test_util as u  # noqa: E402
import rr3_ios_prr_social as T  # noqa: E402

u.round_trip(T, u.args(), "prr-social@v3")
u.foreign(T)
# v1.1: three versions, every switch clean; v1 leaves the gate, v3 differs from v2 in 3 words
d = u.c.fake([T])
for v, want in ((1, "prr-social"), (3, "prr-social@v3"), (2, "prr-social@v2"), (1, "prr-social"), (3, "prr-social@v3")):
    u.c.patch(T, d, ["prr-social"], u.args(social_version=v))
    assert u.c.contents(T, d) == want, (v, u.c.contents(T, d))
    assert u.c.get(d, T.GATE[0], 4) == (T.GATE[1] if v == 1 else T.GATE[2]), v
    assert u.c.get(d, T.CAVE, len(T.CODE)) == (T.CODE if v == 3 else T.CODE_V1), v
u.c.patch(T, d, ["prr-social"], u.args(), restore=True)
assert bytes(d) == bytes(u.c.fake([T]))
d = u.c.fake([T])
u.c.patch(T, d, ["prr-social"], u.args())
u.c.put(d, T.GATE[0], b"\1\2\3\4")
assert u.c.contents(T, d) is None, "unknown gate word: not guessed"
import struct as _s
w = [_s.unpack_from("<I", T.CODE, i)[0] for i in range(0, len(T.CODE), 4)]
w1 = [_s.unpack_from("<I", T.CODE_V1, i)[0] for i in range(0, len(T.CODE_V1), 4)]
diff = [(i, hex(a), hex(b)) for i, (a, b) in enumerate(zip(w1, w)) if a != b]
assert [x[2] for x in diff] == ["0x910123e1", "0x910183e2", "0x9101e3e3"], diff   # add x1/x2/x3 = id, name, token
g = int.from_bytes(T.GATE[2], "little")
assert g >> 26 == 0x05 and T.GATE[0] + (g & 0x3FFFFFF) * 4 == 0x10061F378
if len(sys.argv) < 2:
    print("rr3_ios_prr_social_test: OK (round trip; pass the i00 executable for the emulator run)")
    sys.exit(0)

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402
import capstone  # noqa: E402

BIN = sys.argv[1]
B = 0x100000000
raw = open(BIN, "rb").read()
assert hashlib.md5(raw).hexdigest() == "07616e0d167ff131019fb0cb305e37e5"
CODE = T.CODE
CAVE = 0x102B51000
HOOK, BACK = 0x10172CF2C, 0x10172CF30
SETTER, ISLOGGED, ISLOGGED_THUNK = 0x1016E9CC4, 0x1016FDF08, 0x1016FDF64
LFV, PERM, AVATAR = 0x10170FD44, 0x10170FA04, 0x10171008C
FAIL = (0xF9400408, 0x52800029, 0x39004909, 0xF900041F, 0xD65F03C0)


def bl(src, dst, link=True):
    return (0x94000000 if link else 0x14000000) | (((dst - src) // 4) & 0x3FFFFFF)


# (address, original words read from the file, new words)
PARTS = [
    (HOOK, (0xB90002D5,), (bl(HOOK, CAVE),)),
    (0x1016FDF28, (0xF9400660,), (bl(0x1016FDF28, 0x1016FDF44, False),)),
    (LFV, (0xD10103FF, 0xA90157F6, 0xA9024FF4, 0xA9037BFD, 0x9100C3FD), FAIL),
    (PERM, (0xA9BE4FF4, 0xA9017BFD, 0x910043FD, 0xAA0003F3, 0xF9400008), FAIL),
    (AVATAR, (0xD10183FF, 0xA90357F6, 0xA9044FF4, 0xA9057BFD, 0x910143FD), FAIL),
]
# the test's words are the tool's sites, in order
assert [(a, struct.pack(f"<{len(o)}I", *o), struct.pack(f"<{len(n)}I", *n)) for a, o, n in PARTS] \
    == [x for x in T.PARTS["prr-social"].sites if x[0] not in (CAVE, T.GATE[0])]
for a, orig, new in PARTS:
    assert struct.unpack_from(f"<{len(orig)}I", raw, a - B) == orig, hex(a)
assert set(raw[CAVE - B:CAVE - B + 0x400]) == {0} and len(CODE) <= 0x400

# x18 is never written by the new code (static check)
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
md.detail = True
for i in md.disasm(CODE[:0x15C], CAVE):
    assert all(md.reg_name(r) not in ("x18", "w18") for r in i.regs_access()[1]), i

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
END_VM = 0x103644000
mu.mem_map(B, END_VM - B)
mu.mem_write(B, raw[:0x3250000])               # __TEXT, __DATA_CONST, __DATA file part; rest zerofill


def put_words(a, ws):
    mu.mem_write(a, struct.pack(f"<{len(ws)}I", *ws))
    mu.ctl_remove_cache(a, a + 4 * len(ws))    # drop translated code for the rewritten words


def patch(on=True):
    for a, orig, new in PARTS:
        put_words(a, new if on else orig)
    mu.mem_write(CAVE, CODE if on else bytes(len(CODE)))
    mu.ctl_remove_cache(CAVE, CAVE + len(CODE))


patch()
HEAP, OBJ, STUBP, STK, END = 0x200000000, 0x210000000, 0x220000000, 0x300000000, 0x230000000
mu.mem_map(HEAP, 0x200000)
mu.mem_map(OBJ, 0x20000)
mu.mem_map(STUBP, 0x1000)
mu.mem_map(STK - 0x20000, 0x20000)
mu.mem_map(END, 0x1000)
X = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(31)]
RET = 0xD65F03C0


def q(a):
    return struct.unpack("<Q", mu.mem_read(a, 8))[0]


def wq(a, v):
    mu.mem_write(a, struct.pack("<Q", v))


def cstr(a):
    s = b""
    while (c := bytes(mu.mem_read(a, 1))) != b"\0":
        s += c
        a += 1
    return s.decode()


def ios_str(a):
    """iOS libc++ std::string at a (short: data +0, size byte +0x17)."""
    raw24 = bytes(mu.mem_read(a, 24))
    if raw24[23] & 0x80:
        return bytes(mu.mem_read(q(a), q(a + 8))).decode()
    n = raw24[23]
    assert n <= 22 and raw24[n] == 0, raw24
    return raw24[:n].decode()


def ios_short(a):
    raw24 = bytes(mu.mem_read(a, 24))
    assert not raw24[23] & 0x80, raw24
    return ios_str(a)


heap = [HEAP]


def new(n):
    a = heap[0]
    heap[0] = (a + n + 15) & ~15
    mu.mem_write(a, b"\xAA" * n)               # operator new does not clear
    return a


def write_ios_str(a, s):
    s = s.encode()
    if len(s) <= 22:
        mu.mem_write(a, s + bytes(23 - len(s)) + bytes([len(s)]))
    else:
        p = new(len(s) + 1)
        mu.mem_write(p, s + b"\0")
        mu.mem_write(a, struct.pack("<QQQ", p, len(s), (len(s) + 1) | 1 << 63))


objs = [OBJ]


def obj(n):
    a = objs[0]
    objs[0] = (a + n + 15) & ~15
    return a


DIR = tempfile.mkdtemp()                       # no trailing '/', like the iOS getter
PATH = DIR + "/leaderboard_username.dat"
DOCS = obj(len(DIR) + 1)
mu.mem_write(DOCS, DIR.encode() + b"\0")
EMPTY = obj(24)
FBNAME = obj(24)
write_ios_str(FBNAME, "Facebook")
GUARD = obj(8)
wq(0x102B56A20, GUARD)                         # ___stack_chk_guard GOT slot (bound at load)

S = {}
files = {}


def rec(name, *a):
    S["calls"].append((name,) + a)


def sp():
    return mu.reg_read(R.UC_ARM64_REG_SP)


def regs(n):
    return [mu.reg_read(X[i]) for i in range(n)]


def h_snprintf(x):
    fmt = cstr(x[2])
    out, i, k = "", 0, 0
    while i < len(fmt):
        if fmt[i] == "%":
            c = fmt[i + 1]
            v = q(sp() + 8 * k)                # Apple arm64: variadic arguments on the stack
            k += 1
            out += str(v & 0xFFFFFFFF) if c == "u" else cstr(v)
            i += 2
        else:
            out += fmt[i]
            i += 1
    rec("snprintf", fmt, x[1], out)
    mu.mem_write(x[0], out.encode()[:x[1] - 1] + b"\0")
    return len(out)


def h_fopen(x):
    p, m = cstr(x[0]), cstr(x[1])
    rec("fopen", p, m)
    assert p == PATH and m == "rb", (p, m)
    if os.path.exists(p):
        h = 0x7000 + len(files) + 1
        files[h] = open(p, "rb")
        return h
    return 0


def h_fread(x):
    d = files[x[3]].read(x[1] * x[2])
    mu.mem_write(x[0], d)
    return len(d) // x[1]


def h_assign(x):
    write_ios_str(x[0], ios_str(x[1]))
    return x[0]


def h_memcmp(x):
    a, b2 = bytes(mu.mem_read(x[0], x[2])), bytes(mu.mem_read(x[1], x[2]))
    return 0 if a == b2 else (1 if a > b2 else (1 << 64) - 1)


def h_memmove(x):
    mu.mem_write(x[0], bytes(mu.mem_read(x[1], x[2])))
    return x[0]


def h_log(x):
    fmt = cstr(x[0])
    rec("log", fmt)
    if fmt.startswith("CC Changing Authenticator"):
        S["changelog"] = [cstr(q(sp() + 8 * i)) for i in range(4)]   # variadic, on the stack
    return 0


def h_printf(x):
    rec("printf", cstr(x[0]))
    S["asserts"] += 1
    return 0


def h_new(x):
    return new(x[0])


def h_delete(x):
    rec("delete", x[0])
    return 0


def h_lock(x):
    S["lock"] += 1
    return 0


def h_unlock(x):
    S["lock"] -= 1
    return 0


def h_post(x):
    rec("post", x[0], q(x[1]), struct.unpack("<I", mu.mem_read(x[1] + 8, 4))[0])
    return 0


def h_pack(x):
    S["blob"] += bytes(mu.mem_read(x[1], x[2]))
    return 0


def h_packstr(x):
    s = ios_str(x[1]).encode()
    S["blob"] += struct.pack("<I", len(s)) + s
    return 0


def h_strcstr(x):
    write_ios_str(x[0], cstr(x[1]))
    return x[0]


def h_send(x):
    rec("send", x[2] & 0xFFFFFFFF, x[3] & 0xFFFFFFFF)
    return 1


def h_cb(x):
    p = x[1]
    rec("callback", p, q(p))
    return 0


def h_any(x):
    raise AssertionError("must not be called: %#x" % mu.reg_read(R.UC_ARM64_REG_PC))


# Stubs placed on the game's own functions (their first word becomes `ret`).
GAME_STUBS = {
    0x102272EAC: ("snprintf", h_snprintf),
    0x1005E0884: ("doc_dir", lambda x: DOCS),
    0x1022717E4: ("fopen", h_fopen),
    0x102271820: ("fread", h_fread),
    0x102271778: ("fclose", lambda x: (files.pop(x[0]).close(), 0)[1]),
    0x102270A4C: ("assign", h_assign),             # std::string::operator=(const string&)
    0x1022725AC: ("memcmp", h_memcmp),
    0x1022725C4: ("memmove", h_memmove),
    0x101713AD8: ("log", h_log),
    0x102272AA4: ("printf", h_printf),             # assertion messages
    0x102270F2C: ("new", h_new),
    0x102270F08: ("delete", h_delete),
    0x1017248F4: ("lock", h_lock),
    0x1017248FC: ("unlock", h_unlock),
    0x101720608: ("typename", lambda x: EMPTY),
    0x10171FBC8: ("enumstr", lambda x: FBNAME),    # cc::strings::EnumToString
    0x1016EBA0C: ("save", lambda x: (rec("save"), 0)[1]),
    0x1016EC5F8: ("pair", lambda x: (mu.mem_write(x[0], bytes(0x30)), 0)[1]),
    0x1004E7E8C: ("mapins", lambda x: (rec("mapins"), 0)[1]),
    0x101724458: ("post", h_post),
    0x1016CE524: ("deque_shrink", lambda x: 0),
    0x1016CDBA4: ("vec_free", lambda x: 0),
    0x1016CD838: ("str_from_c", h_strcstr),
    0x1016D272C: ("friends_clear", lambda x: 0),
    0x101725A04: ("blob_ctor", lambda x: (S.__setitem__("blob", b""), 0)[1]),
    0x101726078: ("blob_pack", h_pack),            # cc::BinaryBlob::PackData
    0x1016C117C: ("blob_str", h_packstr),
    0x1002F9BD8: ("set_insert", lambda x: (rec("set_insert"), 0)[1]),
    0x1005F92DC: ("set_free", lambda x: 0),
    0x101725AA4: ("blob_dtor", lambda x: 0),
    0x10170F798: ("GetSessionValid", lambda x: S["session"]()),
    0x10227ACE0: ("objc_graph", h_any),
    0x10227AD00: ("objc_perm", h_any),
    0x1022E0000: ("objc_alloc", h_any),
}
# Fake vfuncs in our own stub page
FAKE = {}
for i, (n, f) in enumerate((("getsync", lambda x: SYNC), ("send", h_send), ("callback", h_cb),
                            ("fn_destroy", lambda x: (rec("fn_destroy"), 0)[1]), ("any", h_any))):
    FAKE[n] = STUBP + 4 * i
    put_words(STUBP + 4 * i, (RET,))
    GAME_STUBS[STUBP + 4 * i] = (n, f)
SAVED = {a: bytes(mu.mem_read(a, 4)) for a in GAME_STUBS}
for a in GAME_STUBS:
    put_words(a, (RET,))


def hook(mu, addr, size, u):
    n, f = GAME_STUBS[addr]
    x = regs(5)
    r = f(x)
    mu.reg_write(X[0], r & (1 << 64) - 1)


for a in GAME_STUBS:
    mu.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)
counts = {}


def counter(mu, addr, size, u):
    counts[addr] = counts.get(addr, 0) + 1


for a in (SETTER, LFV, PERM, AVATAR):
    mu.hook_add(UC_HOOK_CODE, counter, begin=a, end=a)

# ---- game objects --------------------------------------------------------
INSTANCE = 0x103287FF0                         # cc::Cloudcell::Instance (zerofill)
CC, CCVT, SM, MGR, WK = obj(0x100), obj(0x100), obj(0x100), obj(0x200), obj(0x100)
SYNC, SYNCVT, DISP, STORE, SMVEC, PEND = obj(0x10), obj(0x40), obj(0x40), obj(0x10), obj(0x40), obj(0x40)
MAP, BLOCK = obj(0x10), obj(0x1000)
ISM = MGR + 0xA8
wq(INSTANCE, CC)
wq(CC, CCVT)
wq(CCVT + 0x18, FAKE["getsync"])
wq(SYNC, SYNCVT)
wq(SYNCVT + 0x10, FAKE["send"])
wq(CC + 0x48, SM)
wq(SM, 0x102C5EAD8 + 0x10)                     # SocialMedia vtable (address point)
wq(SM + 8, SMVEC)                              # managers, index = network type
wq(SM + 0x10, SMVEC + 8)
wq(SMVEC, ISM)
wq(SM + 0x20, PEND)                            # pending networks (u32), room for 16
wq(SM + 0x28, PEND)
wq(SM + 0x30, PEND + 0x40)
wq(MGR, 0x102C60C70 + 0x10)                    # FacebookManager vtable
wq(ISM, 0x102C60E28)                           # its ISocialManager vtable (offset-to-top -0xa8)
wq(MGR + 8, WK)
wq(MGR + 0x18, MAP)                            # action deque: map with one block
wq(MGR + 0x20, MAP + 8)
wq(MAP, BLOCK)
wq(MGR + 0x148, DISP)                          # the event registered as 12
wq(WK, 0x102C620D0 + 0x10)                     # AppleFacebookWorker vtable
assert q(0x102C60E28 - 0x10) == (1 << 64) - 0xA8


def fresh(session=lambda: 1):
    S.update(calls=[], asserts=0, lock=0, blob=b"", changelog=None, session=session)
    counts.clear()


def run(start, end, x=None, keep=()):
    """Runs from start until pc == end; callee-saved regs, sp and x18 must come back."""
    base = STK - 0x1000
    mu.reg_write(R.UC_ARM64_REG_SP, base)
    sentinel = {i: 0x5E000000 + i for i in range(18, 30)}
    for i, v in sentinel.items():
        mu.reg_write(X[i], v)
    for i, v in (x or {}).items():
        mu.reg_write(X[i], v)
        if i >= 18:
            sentinel[i] = v
    if 30 not in (x or {}):
        mu.reg_write(X[30], end)
    mu.emu_start(start, end, count=200000)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == end, hex(mu.reg_read(R.UC_ARM64_REG_PC))
    assert mu.reg_read(R.UC_ARM64_REG_SP) == base
    for i, v in sentinel.items():
        if i not in keep:
            assert mu.reg_read(X[i]) == v, (i, hex(mu.reg_read(X[i])))
    assert not files and S["lock"] == 0
    return mu.reg_read(X[0])


def user_strings():
    return tuple(ios_short(MGR + o) for o in (0xB0, 0xC8, 0xE0, 0xF8))


def record(name):
    n = name.encode()
    return b"RRUN" + struct.pack("<II", 1, len(n)) + n + bytes(16 - len(n))


def reply(member):
    """The reader's store at 0x10172cf2c (patched bl) with x21 = member, x22 = record."""
    mu.mem_write(STORE, struct.pack("<I", 0x5555))
    run(HOOK, BACK, {21: member, 22: STORE})
    assert struct.unpack("<I", mu.mem_read(STORE, 4))[0] == member
    sn = [c for c in S["calls"] if c[0] == "snprintf"]
    return sn


def clear_user():
    for o in (0xB0, 0xC8, 0xE0, 0xF8):
        mu.mem_write(MGR + o, bytes(24))


# ---- set_user -----------------------------------------------------------------
fresh()
clear_user()
sn = reply(42)                                              # no name file
assert user_strings() == ("prr:42", "", "", ""), user_strings()
assert sn[0][1:] == ("prr:%u", 23, "prr:42") and sn[1][1:] == ("%s/leaderboard_username.dat", 256, PATH), sn
assert counts[SETTER] == 1
posts = [c for c in S["calls"] if c[0] == "post"]
assert posts == [("post", DISP, 0x102C5F848 + 0x10, 0)], posts   # SocialAuthPackage, network 0
assert [c for c in S["calls"] if c[0] == "save"] == [("save",)]
assert S["changelog"] == ["Facebook", "prr:42", "", ""], S["changelog"]   # log: network, ID, Name, Token
assert S["asserts"] == 0
print("set_user member 42, no name file: manager strings", user_strings(), "| event post to %#x, package vtable %#x, network %d" % posts[0][1:], "| save once")

fresh()
reply(42)                                                   # same user again: the setter sees no change
assert counts[SETTER] == 1 and not [c for c in S["calls"] if c[0] in ("post", "save")]
print("same user again: setter called, no change, no event")

fresh()
assert reply(1) == [] and S["calls"] == [] and not counts   # no member: nothing at all
print("member 1: only the store, nothing called")

for name in ("Tom_99", "abc", "x" * 16, "a!b?c~d+e*f#"):
    open(PATH, "wb").write(record(name))
    fresh()
    reply(7)
    assert user_strings() == ("prr:7", name, "", ""), (name, user_strings())
fresh()
reply(0xFFFFFFFF)
assert user_strings() == ("prr:4294967295", "a!b?c~d+e*f#", "", "")
fresh()
reply(0)
assert user_strings() == ("prr:0", "a!b?c~d+e*f#", "", "")
good = record("Valid")
for bad in (record(""), b"RRDM" + good[4:], good[:20],
            good[:4] + struct.pack("<I", 0) + good[8:],      # version 0
            good[:8] + struct.pack("<I", 2) + good[12:],     # length 2
            good[:8] + struct.pack("<I", 17) + good[12:]):   # length 17
    open(PATH, "wb").write(bad)
    fresh()
    reply(9)
    assert user_strings() == ("prr:9", "", "", ""), (bad, user_strings())
open(PATH, "wb").write(good)
fresh()
reply(9)
assert user_strings() == ("prr:9", "Valid", "", "")
print("names: valid file -> name; bad magic/short/version 0/length 0, 2, 17 -> \"\"")

wq(SMVEC, 0)                                                # no Facebook manager
fresh()
reply(11)
assert SETTER not in counts and user_strings() == ("prr:9", "Valid", "", "")
assert S["asserts"] == 1                                    # GetSocialManager's own "slot empty" assert log
wq(SMVEC, ISM)
print("null manager: setter not called (GetSocialManager only logs)")

# ---- IsLoggedIn -----------------------------------------------------------------
fresh(session=lambda: h_any(None))
assert run(ISLOGGED_THUNK, END, {0: ISM}) == 1               # vfunc +0x30 of the ISocialManager base
assert user_strings()[0].startswith("prr:")
clear_user()
fresh(session=lambda: h_any(None))
assert run(ISLOGGED_THUNK, END, {0: ISM}) == 0
print("IsLoggedIn patched: id \"prr:<member>\" -> 1, empty -> 0, GetSessionValid never called")
open(PATH, "wb").write(good)
fresh()
reply(9)
put_words(0x1016FDF28, (0xF9400660,))                       # original word: control
fresh(session=lambda: 0)
assert run(ISLOGGED_THUNK, END, {0: ISM}) == 0
assert user_strings() == ("", "", "", "") and counts[SETTER] == 1
put_words(0x1016FDF28, (bl(0x1016FDF28, 0x1016FDF44, False),))
fresh()
reply(9)
assert user_strings() == ("prr:9", "Valid", "", "")
print("IsLoggedIn original (control): GetSessionValid false -> logout, strings cleared")

# ---- the worker stubs through the game's action queue -----------------------------
FUNCVT = obj(0x40)
wq(FUNCVT + 0x30, FAKE["callback"])
wq(FUNCVT + 0x28, FAKE["fn_destroy"])
wq(FUNCVT + 0x20, FAKE["any"])


def std_function():
    """A std::function (Apple libc++: 24-byte buffer, __f_ at +0x18) holding a heap functor."""
    f = obj(0x20)
    fo = obj(0x10)
    wq(fo, FUNCVT)
    mu.mem_write(f, bytes(0x18))
    wq(f + 0x18, fo)
    return f


def deque():
    return q(MGR + 0x30), q(MGR + 0x38)


def queue_run(make, stub):
    """make() calls the game's request function (enqueue + begin); then Update."""
    fresh(session=lambda: h_any(None))
    wq(WK + 8, 0)
    mu.mem_write(MGR + 0x30, bytes(16))                   # deque empty
    make()
    assert counts.get(stub) == 1, hex(stub)
    head = q(BLOCK + 8 * q(MGR + 0x30))
    assert deque()[1] == 1 and bytes(mu.mem_read(head + 0x10, 3)) == b"\0\1\1", bytes(mu.mem_read(head + 0x10, 3))
    assert q(WK + 8) == 0
    before = [c[0] for c in S["calls"]]
    assert set(before) <= {"log", "new"}, before          # nothing but the queue's own log and allocations
    data = q(head + 8)
    fresh(session=lambda: h_any(None))
    run(0x1016ED1E4, END, {0: MGR, 1: 0})                 # SocialManager Update
    cb = [c for c in S["calls"] if c[0] == "callback"]
    assert len(cb) == 1, S["calls"]
    deleted = [c[1] for c in S["calls"] if c[0] == "delete"]
    assert data in deleted and head in deleted and ("fn_destroy",) in S["calls"]
    assert deque()[1] == 0
    return cb[0], data


def friends_req():
    run(0x1016EBF14, END, {0: ISM, 1: std_function()})   # ISocialManager vfunc +0x88 (LoadFriendVector)


cbk, data = queue_run(friends_req, LFV)
assert mu.mem_read(cbk[1], 8) == bytes(8) and cbk[2] == 0
print("LoadFriendVector: stub -> done; Update -> completion 0x1016eca7c -> callback(list = null)")


def perm_req():
    vec = obj(0x18)
    mu.mem_write(vec, bytes(0x18))                        # no permissions asked
    run(0x1016FE500, END, {0: ISM, 1: vec, 2: std_function()})   # ISocialManager PermissionCheck thunk


cbk, data = queue_run(perm_req, PERM)
assert mu.mem_read(cbk[1], 1) == b"\0"
print("PermissionCheck: stub -> done; Update -> completion 0x1016fe508 -> callback(false)")


def avatar_req():
    s = obj(0x18)
    write_ios_str(s, "prr:9")
    run(0x1016EC9DC, END, {0: MGR, 1: s, 2: 0, 3: std_function()})


cbk, data = queue_run(avatar_req, AVATAR)
assert cbk[2] == 0
print("LoadAvatarUrl: type 9 -> 0x101700430 -> stub -> done; Update -> completion 0x1016ebc98 -> callback(avatar = null)")

# ---- same state as the game's own failure paths (original bytes) ---------------------
REQ = obj(0x20)
FLAG = obj(0x20)


def req_state():
    return bytes(mu.mem_read(REQ, 0x18)), q(WK + 8)


def one(fn, x, session=lambda: 0):
    mu.mem_write(REQ, struct.pack("<IIQ", 7, 5, 0x1234) + bytes(8))
    wq(WK + 8, REQ)
    fresh(session=session)
    run(fn, END, x)
    return req_state()


stub_state = one(LFV, {0: WK})
assert stub_state == (struct.pack("<IIQ", 7, 5, 0x1234) + b"\0\0\1" + bytes(5), 0)
patch(False)
for a in GAME_STUBS:
    put_words(a, (RET,))
mu.mem_write(FLAG, bytes(0x20))
mu.mem_write(FLAG + 0x12, b"\1")
wq(0x103255DD0, FLAG)                                       # global checked first by LoadFriendVector
assert one(LFV, {0: WK}) == stub_state                       # -> 0x10170fdf8
assert one(PERM, {0: WK}) == stub_state                      # GetSessionValid false -> 0x10170fa70
empty = obj(0x18)
mu.mem_write(empty, bytes(0x18))
assert one(0x10170043C, {0: WK, 1: empty}) == stub_state     # LoadAvatarUrlComplete("") -> 0x101700640
wq(0x103255DD0, 0)
patch(True)
for a in GAME_STUBS:
    put_words(a, (RET,))
print("game's own failure paths (original code) leave the request exactly as the stubs do")

# ---- friends end to end: UpdateCloudcellFriends -> 10556 ------------------------------
open(PATH, "wb").write(good)
fresh()
clear_user()
reply(9)
fresh(session=lambda: h_any(None))
wq(WK + 8, 0)
mu.mem_write(MGR + 0x30, bytes(16))
wq(SM + 0x28, PEND)
run(0x1016E0F5C, END, {0: SM})                               # SocialMedia::UpdateCloudcellFriends
assert counts.get(LFV) == 1 and q(SM + 0x28) == PEND + 4 and mu.mem_read(PEND, 4) == bytes(4)
assert not [c for c in S["calls"] if c[0] == "send"]
fresh(session=lambda: h_any(None))
run(0x1016ED1E4, END, {0: MGR, 1: 0})                        # the manager's Update
sends = [c for c in S["calls"] if c[0] == "send"]
assert sends == [("send", 0x293C, 0x12A8)], S["calls"]
assert S["blob"] == struct.pack("<II", 0, 0), S["blob"]
assert q(SM + 0x28) == PEND and deque()[1] == 0
print("friends: UpdateCloudcellFriends -> stub -> Update -> LoadFriendVectorCallback(null) ->",
      "Facebook off the pending list -> sync 10556/4776, blob", S["blob"].hex())
print("rr3_ios_prr_social_test: all checks passed")
