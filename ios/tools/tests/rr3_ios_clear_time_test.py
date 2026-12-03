#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_clear_time.py v1.0 (clear-time, issue #639).

Always: a round trip on a synthetic Mach-O (no game file), unknown bytes
refused, each hook word lands on its function in the cave, the labels keep
their length.

With the i00 executable as argument (needs unicorn and capstone; md5
checked), the REAL i00 code runs with the tool's sites and code in memory
(__TEXT, __DATA_CONST and __DATA mapped from the file):
- entry 43's handler 0x1002bbbd0 arms the tapped byte, clears "all" and
  tail-calls the menu refresh with x0 kept; again: still armed (no
  toggle); entry 142's handler 0x1002c27cc arms both and returns;
- the tap handler 0x10027c2e8 with the byte armed opens EA's popup
  (0x1007feee0, a stub) with title "Are you sure?" and our message (one /
  ALL), and a std::function whose vtable is 0x102b86080, +0x8 screen,
  +0x10 event;
- EA's operator() 0x1002815d8 (from that vtable's +0x30) on a copy of the
  object: one event (only that record's m_bestRaceTime, other fields and
  records untouched; the game's own lookup 0x100ab75e8 runs), an event
  with no record, ALL (every node of an unbalanced libc++ tree); the save
  0x100645574 called with [0x103251ea0]; the line appended to
  <Documents>/prr_clear.dat ("%u %016llx %ld" / "all %016llx %ld", the
  variadic arguments read from [sp] as Apple arm64 passes them); both
  bytes back to 0;
- PackBlobHeader from 0x10170c89c to 0x10170c8bc, alone and with
  rr3_ios_prr_secret.py's hook (which returns to our hook): one
  "rrclear:<target>:<nonce>" per line less than 24 h old (old, future and
  bad lines skipped, at most 16), then the game's own +0x80 string;
  rr3_cc_blob.header() reads the orders and the secret; the Android tool's
  header_strings() agrees; nothing fresh -> nothing sent and the file
  removed; no file -> nothing;
- callee-saved registers, x18, sp kept everywhere; no instruction of ours
  writes x18.
libc (fopen, fgets, fprintf, sscanf, snprintf, fclose, remove, time,
arc4random_buf), the Documents getter, the save, the popup and
BinaryBlob::PackData are Python stubs working on a real temp folder.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_clear_time_test.py [path/to/i00/RealRacing3]
"""
import hashlib
import os
import re
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, os.path.join(REPO, "ios", "tools"))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_clear_time as T  # noqa: E402

u.round_trip(T, u.args(), "clear-time")
u.foreign(T)


def target(site, word):
    w = struct.unpack("<I", word)[0]
    off = (w & 0x3FFFFFF) << 2
    return site + (off - (1 << 28) if off >> 27 else off), bool(w >> 31)


S = {a: new for a, _, new in T.SITES}
assert target(0x1002BBBD0, S[0x1002BBBD0]) == (T.ARM_ONE, False)
assert target(0x1002C27CC, S[0x1002C27CC]) == (T.ARM_ALL, False)
assert target(0x10027C43C, S[0x10027C43C]) == (T.PICK_MSG, True)
assert target(0x1002815D8, S[0x1002815D8]) == (T.CLEAR_CB, False)
assert target(0x10170C8A0, S[0x10170C8A0]) == (T.RRCLEAR_HDR, False)
for a, old, new in T.SITES[:2]:
    assert len(old) == len(new) and old[-1] == new[-1] == 0 and new.startswith(b"PRR|")
assert T.CAVE == 0x102B4F800 and T.CAVE_END == 0x102B4FC00
if len(sys.argv) < 2:
    print("rr3_ios_clear_time_test: OK (round trip; pass the i00 executable for the emulator run)")
    sys.exit(0)

import capstone  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402
import rr3_cc_blob  # noqa: E402
import rr3_clear_time as A  # noqa: E402  (the Android tool: header_strings)
import rr3_ios_prr_secret as PS  # noqa: E402

EXE = sys.argv[1]
B = 0x100000000
exe = open(EXE, "rb").read()
assert hashlib.md5(exe).hexdigest() == c.ORIGINAL_MD5
d = bytearray(exe)
for a, old, new in T.SITES:
    assert c.get(d, a, len(old)) == old, hex(a)
assert T.contents(d) == ""
c.patch(T, d, list(T.PARTS), u.args())
assert T.contents(d) == "clear-time"

# No instruction of ours writes x18 (Apple's platform register).
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
md.detail = True
code_end = T.CAVE + T.CODE.index(b"Clear your best")
for ins in md.disasm(T.CODE[:code_end - T.CAVE], T.CAVE):
    assert not any(ins.reg_name(r) in ("x18", "w18") for r in ins.regs_access()[1]), ins

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
# segments from the load commands (__TEXT, __DATA_CONST, __DATA)
ncmds = struct.unpack_from("<I", d, 16)[0]
p = 32
for _ in range(ncmds):
    cmd, size = struct.unpack_from("<II", d, p)
    if cmd == 0x19:
        name = d[p + 8:p + 24].rstrip(b"\0").decode()
        vm, vs, fo, fs = struct.unpack_from("<QQQQ", d, p + 24)
        if name in ("__TEXT", "__DATA_CONST", "__DATA"):
            mu.mem_map(vm, vs)
            mu.mem_write(vm, bytes(d[fo:fo + min(fs, vs)]))
    p += size

DATA = 0x60000000
mu.mem_map(DATA, 0x100000)
GUARD = DATA                                   # ___stack_chk_guard stand-in
mu.mem_write(GUARD, struct.pack("<Q", 0x5AFE5AFE))
mu.mem_write(0x102B56A20, struct.pack("<Q", GUARD))
DOCS, SCREEN, CHAR, SAVEOBJ, HEAP, FOBJ = (DATA + o for o in (0x100, 0x1000, 0x2000, 0x8000, 0x10000, 0x9000))
END = 0x50000000                               # return address sentinel
mu.mem_map(END, 0x1000)
STK = 0x70000000
mu.mem_map(STK - 0x40000, 0x40000)
SP0 = STK - 0x2000

DIR = tempfile.mkdtemp()                       # a real folder, no trailing '/'
PATH = DIR + "/prr_clear.dat"
SECRET = DIR + "/prr_secret.dat"
mu.mem_write(DOCS, DIR.encode() + b"\0")
mu.mem_write(SCREEN + 0x268, struct.pack("<Q", CHAR))
mu.mem_write(0x103251EA0, struct.pack("<Q", SAVEOBJ))

RET = struct.pack("<I", 0xD65F03C0)
STUBS = dict(DOC_DIR=0x1005E0884, SNPRINTF=0x102272EAC, FOPEN=0x1022717E4, FCLOSE=0x102271778,
             FGETS=0x1022717B4, FPRINTF=0x1022717FC, SSCANF=0x1022730EC, REMOVE=0x102272D74,
             TIME=0x1022737B8, RANDOM=0x1022711F0, APPEND=0x101726078, SAVE=0x100645574,
             REFRESH=0x1002EC014, POPUP=0x1007FEEE0, DELETE=0x102270F08, FREAD=0x102271820,
             FWRITE=0x1022718B0)
BY = {v: k for k, v in STUBS.items()}
for a in STUBS.values():
    mu.mem_write(a, RET)
for a, _, new in T.SITES:
    mu.mem_write(a, new)

X = {i: getattr(R, f"UC_ARM64_REG_X{i}") for i in range(31)}
st = {}


def x(i):
    return mu.reg_read(X[i])


def q(a):
    return struct.unpack("<Q", mu.mem_read(a, 8))[0]


def rstr(a):
    b = bytearray()
    while (ch := mu.mem_read(a, 1)[0]):
        b.append(ch)
        a += 1
    return b.decode()


def fmt(f, args):
    """printf for the formats the code uses; args = 8-byte stack slots."""
    out, i = "", 0
    for m in re.finditer(r"%(\d*)(llx|ld|u|s)|[^%]+", f):
        if not m.group(2):
            out += m.group(0)
            continue
        v = args[i]
        i += 1
        if m.group(2) == "s":
            out += rstr(v)
        elif m.group(2) == "llx":
            out += f"{v:0{m.group(1) or 1}x}"
        elif m.group(2) == "ld":
            out += str(v - (1 << 64) if v >> 63 else v)
        else:
            out += str(v & 0xFFFFFFFF)
    return out


def scan(s):
    """sscanf(s, "%15s %39s %ld"): (count, target, nonce, time)."""
    out, i = [], 0
    for width in (15, 39):
        while i < len(s) and s[i].isspace():
            i += 1
        j = i
        while j < len(s) and not s[j].isspace() and j - i < width:
            j += 1
        if j == i:
            return (-1 if not out and i == len(s) else len(out)), out
        out.append(s[i:j])
        i = j
    while i < len(s) and s[i].isspace():
        i += 1
    m = re.match(r"[+-]?\d+", s[i:])
    if not m:
        return len(out), out
    out.append(int(m.group(0)))
    return 3, out


def hook(mu, addr, size, ud):
    if addr == st.get("fn80"):
        mu.reg_write(X[0], st["str80"])
        return
    n = BY.get(addr)
    if not n:
        return
    a = [x(i) for i in range(4)]
    sp = mu.reg_read(R.UC_ARM64_REG_SP)
    st["calls"].append(n)
    r = 0
    if n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":                      # Apple arm64: variadic arguments at [sp]
        f = rstr(a[2])
        assert (a[1], f) in ((256, "%s/prr_clear.dat"), (256, "%s/prr_secret.dat"),
                             (60, "rrclear:%s:%s")), (a[1], f)
        s = fmt(f, [q(sp + 8 * k) for k in range(2)])
        mu.mem_write(a[0], s.encode()[:a[1] - 1] + b"\0")
        r = len(s)
    elif n == "FOPEN":
        pth, m = rstr(a[0]), rstr(a[1])
        st["opens"].append((os.path.basename(pth), m))
        assert pth in (PATH, SECRET) and m in ("a", "r", "rb", "wb"), (pth, m)
        if m.startswith("r") and not os.path.exists(pth):
            r = 0
        else:
            h = 0x100 + len(st["opened"]) + 1
            st["files"][h] = open(pth, m if m.endswith("b") else m + "b")
            st["opened"].append(h)
            r = h
    elif n == "FCLOSE":
        st["files"].pop(a[0]).close()
    elif n == "FGETS":
        line = st["files"][a[2]].readline(a[1] - 1)
        if line:
            mu.mem_write(a[0], line + b"\0")
            r = a[0]
    elif n == "FPRINTF":
        f = rstr(a[1])
        assert f in ("%u %016llx %ld\n", "all %016llx %ld\n"), f
        s = fmt(f, [q(sp + 8 * k) for k in range(3)])
        st["files"][a[0]].write(s.encode())
        r = len(s)
    elif n == "SSCANF":
        f = rstr(a[1])
        assert f == "%15s %39s %ld", f
        cnt, vals = scan(rstr(a[0]))
        ptrs = [q(sp + 8 * k) for k in range(3)]
        for k, v in enumerate(vals):
            mu.mem_write(ptrs[k], struct.pack("<q", v) if k == 2 else v.encode() + b"\0")
        r = cnt & 0xFFFFFFFFFFFFFFFF
    elif n == "REMOVE":
        assert rstr(a[0]) == PATH
        os.remove(PATH)
    elif n == "TIME":
        assert a[0] == 0
        r = st["now"]
    elif n == "RANDOM":
        assert a[1] in (8, 32), a[1]
        mu.mem_write(a[0], st["rand"][:a[1]])
    elif n == "APPEND":
        assert a[0] == BLOB, hex(a[0])
        st["blob"] += bytes(mu.mem_read(a[1], a[2] & 0xFFFFFFFF))
    elif n == "SAVE":
        st["saved"].append(a[0])
    elif n == "REFRESH":
        st["refresh"].append(a[0])
    elif n == "POPUP":
        st["popup"].append((rstr(a[0]), rstr(a[1]), bytes(mu.mem_read(a[2], 0x18)),
                            q(a[2] + 0x18)))
    elif n == "FREAD":
        dd = st["files"][a[3]].read(a[1] * a[2])
        mu.mem_write(a[0], dd)
        r = len(dd) // a[1]
    elif n == "FWRITE":
        st["files"][a[3]].write(bytes(mu.mem_read(a[0], a[1] * a[2])))
        r = a[2]
    mu.reg_write(X[0], r)


mu.hook_add(UC_HOOK_CODE, hook)
KEEP = {i: 0xC0DE0000 + i for i in [18] + list(range(19, 30))}
BLOB = 0xB10B0000


def run(start, regs=None, until=END, now=1_800_000_000, rand=b"\x01\x23\x45\x67\x89\xab\xcd\xef" * 4):
    st.update(calls=[], opens=[], opened=[], files={}, blob=b"", saved=[], refresh=[], popup=[],
              now=now, rand=rand)
    mu.reg_write(R.UC_ARM64_REG_SP, SP0)
    mu.mem_write(SP0 - 0x3000, b"\xaa" * 0x3000)
    for i in range(18):
        mu.reg_write(X[i], 0x5A5A0000 + i)
    for i, v in KEEP.items():
        mu.reg_write(X[i], v)
    mu.reg_write(X[30], END)
    for i, v in (regs or {}).items():
        mu.reg_write(X[i], v)
    mu.emu_start(start, until)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == until, hex(mu.reg_read(R.UC_ARM64_REG_PC))
    assert mu.reg_read(R.UC_ARM64_REG_SP) == SP0, "sp"
    for i, v in KEEP.items():
        if i not in (regs or {}):
            assert x(i) == v, f"x{i} not kept"
    assert not st["files"], "file left open"


def flags():
    return mu.mem_read(T.TAPPED, 1)[0], mu.mem_read(T.ALL, 1)[0]


# --- the menu entries -----------------------------------------------------------------
CHEAT = 0xC4EA7000
for _ in range(2):                                   # armed, not toggled
    run(0x1002BBBD0, {0: CHEAT})
    assert flags() == (1, 0) and st["refresh"] == [CHEAT], (flags(), st["refresh"])
mu.mem_write(T.TAPPED, b"\0")
for _ in range(2):
    run(0x1002C27CC, {0: CHEAT})
    assert flags() == (1, 1) and st["refresh"] == []
run(0x1002BBBD0, {0: CHEAT})                         # one after all: "all" off again
assert flags() == (1, 0)


# --- the tap handler's popup --------------------------------------------------------------
EVENTS = {}


def event(eid):
    a = EVENTS.setdefault(eid, HEAP + 0x40000 + 0x40 * len(EVENTS))
    mu.mem_write(a, struct.pack("<I", eid))
    return a


def tap(eid, all_):
    mu.mem_write(T.TAPPED, b"\1")
    mu.mem_write(T.ALL, b"\1" if all_ else b"\0")
    ev = event(eid)
    run(0x10027C2E8, {0: SCREEN, 1: ev})
    (title, msg, obj, _), = st["popup"]
    assert title == "Are you sure?", title
    want = "Clear ALL your best times, here and online?" if all_ else \
        "Clear your best time on this event, here and online?"
    assert msg == want, msg
    vt, scr, e = struct.unpack("<QQQ", obj)
    assert vt == 0x102B86080 and scr == SCREEN and e == ev, (hex(vt), hex(scr), hex(e))
    assert q(vt + 0x30) == 0x1002815D8              # operator()
    assert flags() == (1, 1 if all_ else 0)         # the tap itself changes nothing
    return obj


# --- the career progress map (libc++ std::map<int, record>) -----------------------------
PROG = CHAR + 0x9F0
NODES = {}


def build(keys):
    """An unbalanced tree: keys inserted in this order, plain BST."""
    NODES.clear()
    endn = PROG + 0x10
    mu.mem_write(PROG, bytes(0x20))
    root = None
    for k, key in enumerate(keys):
        n = HEAP + 0x1000 + 0x80 * k
        rec = struct.pack("<6i", 100 + key, 200, 60000 + key, 300, 400, 500) + bytes(0x18) + b"\1\1"
        mu.mem_write(n, bytes(0x80))
        mu.mem_write(n + 0x20, struct.pack("<I", key))
        mu.mem_write(n + 0x28, rec)
        NODES[key] = n
        if root is None:
            root = n
            mu.mem_write(endn, struct.pack("<Q", n))
            mu.mem_write(n + 0x10, struct.pack("<Q", endn))
            continue
        cur = root
        while True:
            ck = struct.unpack("<I", mu.mem_read(cur + 0x20, 4))[0]
            side = 0 if key < ck else 8
            nxt = q(cur + side)
            if not nxt:
                mu.mem_write(cur + side, struct.pack("<Q", n))
                mu.mem_write(n + 0x10, struct.pack("<Q", cur))
                break
            cur = nxt
    begin = endn if root is None else NODES[min(keys)]
    mu.mem_write(PROG + 0x8, struct.pack("<Q", begin))
    mu.mem_write(PROG + 0x18, struct.pack("<Q", len(keys)))


def rec(key):
    return bytes(mu.mem_read(NODES[key] + 0x28, 0x32))


def orig(key):
    return struct.pack("<6i", 100 + key, 200, 60000 + key, 300, 400, 500) + bytes(0x18) + b"\1\1"


def yes(obj):
    mu.mem_write(FOBJ, obj)
    run(q(struct.unpack("<Q", obj[:8])[0] + 0x30), {0: FOBJ})
    assert st["saved"] == [SAVEOBJ], st["saved"]
    assert flags() == (0, 0)


def lines():
    return open(PATH).read().splitlines() if os.path.exists(PATH) else []


KEYS = [50, 20, 80, 10, 30, 70, 90, 25, 27, 26, 85, 95, 99, 1]
NONCE = 0xEFCDAB8967452301
build(KEYS)
yes(tap(30, False))
for k in KEYS:
    want = orig(k)
    if k == 30:
        want = want[:8] + struct.pack("<i", -1) + want[12:]
    assert rec(k) == want, (k, rec(k).hex())
assert lines() == [f"30 {NONCE:016x} 1800000000"], lines()
assert st["opens"] == [("prr_clear.dat", "a")]

# an event with no record: nothing changed, still saved and sent
yes(tap(31, False))
for k in KEYS:
    assert rec(k)[8:12] == (b"\xff" * 4 if k == 30 else orig(k)[8:12])
assert lines()[-1] == f"31 {NONCE:016x} 1800000000"

# ALL: every record of the tree, completion kept
build(KEYS)
yes(tap(50, True))
for k in KEYS:
    o = orig(k)
    assert rec(k) == o[:8] + b"\xff" * 4 + o[12:], k
assert lines()[-1] == f"all {NONCE:016x} 1800000000"
# an empty map: nothing to clear, no crash
build([])
yes(tap(5, True))
assert len(lines()) == 4


# --- the request header -----------------------------------------------------------------
INST, CC, DEVINFO, VT_DI, FN80, STR80 = (DATA + o for o in (0x20000, 0x21000, 0x22000, 0x23000, 0x24000, 0x25000))
mu.mem_write(INST, struct.pack("<Q", CC))
mu.mem_write(CC + 0x30, struct.pack("<Q", DEVINFO))
mu.mem_write(DEVINFO, struct.pack("<Q", VT_DI))
mu.mem_write(VT_DI + 0x80, struct.pack("<Q", FN80))
mu.mem_write(FN80, RET)
DEV = b"iPhone14,2"                                  # iOS short std::string
mu.mem_write(STR80, DEV.ljust(23, b"\0") + bytes([len(DEV)]))
st.update(fn80=FN80, str80=STR80)
HOOK, STOP = 0x10170C89C, 0x10170C8BC


def strings(b):
    out, i = [], 0
    while i < len(b):
        n = struct.unpack_from("<I", b, i)[0]
        out.append(b[i + 4:i + 4 + n].decode())
        i += 4 + n
    assert i == len(b)
    return out


def header(now=1_800_000_000):
    run(HOOK, {19: BLOB, 21: INST}, until=STOP, now=now)
    assert x(19) == BLOB and x(21) == INST
    return strings(st["blob"])


NOW = 1_800_000_000
want = [f"rrclear:30:{NONCE:016x}", f"rrclear:31:{NONCE:016x}", f"rrclear:all:{NONCE:016x}",
        f"rrclear:all:{NONCE:016x}"]
h = header()
assert h == want + [DEV.decode()], h
assert A.header_strings(PATH, NOW) == want
hd = rr3_cc_blob.header(st["blob"] + struct.pack("<i", -1))
assert hd["clears"] == [(30, f"{NONCE:016x}"), (31, f"{NONCE:016x}"), ("all", f"{NONCE:016x}"),
                        ("all", f"{NONCE:016x}")], hd["clears"]

# old, future and bad lines skipped; at most 16
with open(PATH, "w") as f:
    f.write(f"1 aaaaaaaaaaaaaaaa {NOW - 90000}\n")    # 25 h old
    f.write(f"2 bbbbbbbbbbbbbbbb {NOW + 60}\n")       # from the future
    f.write("garbage\n")
    f.write(f"3 {'c' * 50} {NOW}\n")                  # too long a nonce for the string
    for k in range(20):
        f.write(f"{k + 10} {k:016x} {NOW - 60}\n")
h = header()
# (the 50-character nonce: "%39s" stops inside it and "%ld" fails, so the
# line is skipped, as on Android; the Android tool's Python header_strings()
# would cut it to 39 and keep it)
assert h == [f"rrclear:{k + 10}:{k:016x}" for k in range(16)] + [DEV.decode()], h
assert os.path.exists(PATH)

# with prr-secret's hook first (it returns to ours): rrsecret, rrclear..., +0x80 string
for a, old, new in PS.PARTS["prr-secret"].sites:
    assert exe[a - B:a - B + len(old)] == old
    mu.mem_write(a, new)
    mu.ctl_remove_cache(a, a + len(new))       # code already translated by the runs above
open(SECRET, "wb").write(bytes(range(32)))
with open(PATH, "w") as f:
    f.write(f"65371 0123456789abcdef {NOW - 10}\n")
h = header()
assert h == [f"rrsecret:{bytes(range(32)).hex()}", "rrclear:65371:0123456789abcdef", DEV.decode()], h
hd = rr3_cc_blob.header(st["blob"] + struct.pack("<i", -1))
assert hd["secret"] == bytes(range(32)).hex() and hd["clears"] == [(65371, "0123456789abcdef")], hd

# nothing fresh: nothing sent, the file goes; no file: nothing
assert header(NOW + 2 * 86400)[1:] == [DEV.decode()] and not os.path.exists(PATH)
assert header()[1:] == [DEV.decode()] and ("prr_clear.dat", "r") in st["opens"]

shutil.rmtree(DIR)
print("rr3_ios_clear_time_test: all checks passed")
