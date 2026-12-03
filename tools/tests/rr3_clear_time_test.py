#!/usr/bin/env python3
"""Runs tools/rr3_clear_time.py v1 (issue #639) on the develified lib in an
arm64 emulator (unicorn: `python3 -m pip install unicorn`): the patched lib
is loaded whole, the game's own map lookup (0x9bb760) runs as it is, and
the libc / game calls (doc dir, snprintf, fopen, fgets, fprintf, sscanf,
fclose, remove, time, getrandom, the blob append, Save game, the menu
refresh) are small Python versions. Checks:
- check / patch / --restore: develified -> patched -> develified, byte for
  byte; the two labels keep their length and start with "PRR|" (kept by
  the limited menu); the series list's flag reader reads 0;
- PRR|Clear my time (entry 43) sets EA's tapped flag and clears "all",
  then refreshes the menu; PRR|Clear ALL (entry 142) sets both and returns;
- the popup message: one event or ALL, and x8 / x10 (live in the tap
  handler) are kept;
- Yes on one event: only that event's m_bestRaceTime becomes -1 (other
  fields and events untouched; an event with no record changes nothing),
  the game is saved, "<id> <16 hex> <time>" is appended to
  <doc dir>prr_clear.dat, both flags go back to 0;
- Yes with ALL: every record of the map (an unbalanced tree walked in
  order) gets -1, the line says "all";
- the request header: one "rrclear:<target>:<nonce>" per line under 24 h
  old (old and bad lines skipped, at most 16), which rr3_cc_blob.header
  reads back as the clear orders; no fresh line: nothing sent and the file
  removed; no file: nothing; every time the replaced
  `ldr x0, [x8, #0x10]` runs and it goes back to 0x1d04b2c with x8,
  callee-saved registers, sp and lr as they were.
It does not show that the game's screens behave as assumed (which taps
reach 0xdca43c, the popup, Save game); only a test in game does.

Usage: python3 tools/tests/rr3_clear_time_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import re
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_clear_time as T  # noqa: E402
import rr3_cc_blob as B  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "game", "develified-libRealRacing3.so.gz")
dev = bytearray(gzip.decompress(open(LIB, "rb").read()))
assert T.version(dev) == 0
lib = bytearray(dev)
T.apply(lib, 1)
assert T.version(lib) == 1 and T.contents(lib) == "clear-time"
back = bytearray(lib)
T.apply(back, 0)
assert back == dev, "restore gives develified back"
for addr, old, by_v in T.BYTE_PARTS:
    new = by_v[1]
    assert len(old) == len(new) and new.startswith(b"PRR|") and old.index(0) == new.index(0)
assert struct.unpack_from("<I", lib, 0xED88B4)[0] == 0x52800019           # mov w25, #0
assert len(T.CODE) * 4 <= T.SLICE_END - T.CAVE

STUBS = dict(DOC_DIR=0x12A57F0, SNPRINTF=0x1E19830, FOPEN=0x1E17CE0, FCLOSE=0x1E17CF0, FGETS=0x1E18AD0,
             FPRINTF=0x1E18250, SSCANF=0x1E181F0, REMOVE=0x1E18A40, TIME=0x1E17C70, SYSCALL=0x1E19950,
             BLOB_APPEND=0x1CBDD28, SAVE_GAME=0x13A14B8, MENU_REFRESH=0xE32728)
BY = {v: k for k, v in STUBS.items()}
GOT_TAPPED, GOT_ALL, GOT_SAVE = 0x1F6E5C8, 0x1F6E6F0, 0x1F6D818
TAPPED, ALL = 0x1F9D47C, 0x1F97039                    # the .bss bytes (R_AARCH64_RELATIVE)
DIR = tempfile.mkdtemp() + "/"
PATH = DIR + "prr_clear.dat"
NOW = 1_800_000_000

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
mu.mem_map(0, 0x2000000)
mu.mem_write(0, bytes(lib[:0x1E19AE0]))                                 # .text, .rodata
mu.mem_write(0x1E1AAE0, bytes(lib[0x1E19AE0:0x1E19AE0 + 0x164DA0]))     # data (GOT)
for got, val in ((GOT_TAPPED, TAPPED), (GOT_ALL, ALL), (GOT_SAVE, 0x63000000)):
    mu.mem_write(got, struct.pack("<Q", val))
for a in STUBS.values():
    mu.mem_write(a, struct.pack("<I", 0xD65F03C0))                      # ret
HEAP, DOCS, SAVE_OBJ = 0x60000000, 0x61000000, 0x63000000
for a in (HEAP, DOCS, SAVE_OBJ):
    mu.mem_map(a, 0x100000)
mu.mem_write(DOCS, DIR.encode() + b"\0")
mu.mem_write(SAVE_OBJ, struct.pack("<Q", 0x5A5E))
STK = 0x80000000
mu.mem_map(STK - 0x20000, 0x20000)
X = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(31)]
files, blob = {}, bytearray()
S = dict(calls=[], rand=bytes.fromhex("0123456789abcdef"))


def rstr(a):
    b = b""
    while (c := bytes(mu.mem_read(a, 1))) != b"\0":
        b += c
        a += 1
    return b.decode()


def fmt(f, args):
    """printf for the formats the code uses."""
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


def hook_code(mu, addr, size, u):
    n = BY.get(addr)
    if not n:
        return
    x = [mu.reg_read(X[i]) for i in range(6)]
    r = 0
    S["calls"].append(n)
    if n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":
        s = fmt(rstr(x[2]), x[3:])
        mu.mem_write(x[0], s.encode()[:x[1] - 1] + b"\0")
        r = len(s)
    elif n == "FOPEN":
        p, m = rstr(x[0]), rstr(x[1])
        assert p == PATH and m in ("a", "r"), (p, m)
        if m == "r" and not os.path.exists(p):
            r = 0
        else:
            h = 0x7000 + len(files) + 1
            files[h] = open(p, m)
            r = h
    elif n == "FGETS":
        line = files[x[2]].readline(x[1] - 1)
        if line:
            mu.mem_write(x[0], line.encode() + b"\0")
            r = x[0]
    elif n == "FPRINTF":
        files[x[0]].write(fmt(rstr(x[1]), x[2:]))
        r = 1
    elif n == "SSCANF":
        assert rstr(x[1]) == "%15s %39s %ld"
        f = rstr(x[0]).split()
        r = 0
        if len(f) >= 1:
            mu.mem_write(x[2], f[0][:15].encode() + b"\0")
            r = 1
        if len(f) >= 2:
            mu.mem_write(x[3], f[1][:39].encode() + b"\0")
            r = 2
        if len(f) >= 3 and re.fullmatch(r"-?\d+", f[2]):
            mu.mem_write(x[4], struct.pack("<q", int(f[2])))
            r = 3
    elif n == "FCLOSE":
        files.pop(x[0]).close()
    elif n == "REMOVE":
        os.remove(rstr(x[0]))
    elif n == "TIME":
        assert x[0] == 0
        r = S.get("now", NOW)
    elif n == "SYSCALL":
        assert (x[0], x[2], x[3]) == (278, 8, 0), x
        mu.mem_write(x[1], S["rand"])
        r = 8
    elif n == "BLOB_APPEND":
        assert x[0] == 0xB10B
        blob.extend(mu.mem_read(x[1], x[2] & 0xFFFFFFFF))
    elif n == "SAVE_GAME":
        assert x[0] == 0x5A5E
    mu.reg_write(X[0], r)


mu.hook_add(UC_HOOK_CODE, hook_code)


def run(start, until, regs=None, sp=STK - 0x1000):
    S["calls"] = []
    mu.reg_write(R.UC_ARM64_REG_SP, sp)
    mu.reg_write(X[30], until)
    for i in range(19, 29):
        mu.reg_write(X[i], 0x1000 + i)
    for k, v in (regs or {}).items():
        mu.reg_write(X[k], v)
    mu.emu_start(start, until)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == sp
    for i in range(20, 29):
        if i not in (regs or {}):
            assert mu.reg_read(X[i]) == 0x1000 + i, i
    assert not files, "every file closed"


def flags():
    return mu.mem_read(TAPPED, 1)[0], mu.mem_read(ALL, 1)[0]


END = 0xDEAD0000
mu.mem_map(END, 0x1000)
mu.mem_write(END, struct.pack("<I", 0xD65F03C0))

# --- the two debug entries --------------------------------------------------------
mu.mem_write(ALL, b"\1")
run(0xA69EF4, END)                                       # entry 43's handler
assert flags() == (1, 0) and S["calls"] == ["MENU_REFRESH"]
run(0xA717C8, END)                                       # entry 142's handler
assert flags() == (1, 1) and S["calls"] == []

# --- the popup message ------------------------------------------------------------
for all_, text in ((0, "Clear your best time on this event, here and online?"),
                   (1, "Clear ALL your best times, here and online?")):
    mu.mem_write(ALL, bytes([all_]))
    run(T.PICK_MSG, END, {8: 0x8888, 10: 0x1010})
    assert rstr(mu.reg_read(X[1])) == text and mu.reg_read(X[8]) == 0x8888 and mu.reg_read(X[10]) == 0x1010

# --- the progress map: libc++ std::map<int, record> at career progress + 0x8 --------
CHAR, SCREEN, FUNCTOR, EVENT = HEAP, HEAP + 0x20000, HEAP + 0x21000, HEAP + 0x22000
CP = CHAR + 0x9F0
END_NODE = CP + 0x10
mu.mem_write(SCREEN + 0x288, struct.pack("<Q", CHAR))
ids = [500, 200, 800, 100, 300, 700, 900, 250, 350]      # inserted in this order (a plain BST)
node_at = {}


def rec(i):
    return struct.unpack("<6i", mu.mem_read(node_at[i] + 0x28, 24))


def build():
    mu.mem_write(CP, bytes(0x40))
    nodes = {}
    for k, i in enumerate(ids):
        a = HEAP + 0x1000 + 0x80 * k
        nodes[i] = a
        mu.mem_write(a, bytes(0x80))
        mu.mem_write(a + 0x20, struct.pack("<i", i))
        mu.mem_write(a + 0x28, struct.pack("<6i", 11, 12, 60000 + i, 14, 15, 16))
        parent, side = END_NODE, 0
        cur = struct.unpack("<Q", mu.mem_read(END_NODE, 8))[0]
        while cur:
            parent = cur
            key = struct.unpack("<i", mu.mem_read(cur + 0x20, 4))[0]
            side = 0 if i < key else 1
            cur = struct.unpack("<Q", mu.mem_read(cur + 8 * side, 8))[0]
        mu.mem_write(parent + 8 * side, struct.pack("<Q", a))
        mu.mem_write(a + 0x10, struct.pack("<Q", parent))
    mu.mem_write(CP + 0x8, struct.pack("<Q", nodes[min(ids)]))          # begin node
    mu.mem_write(CP + 0x18, struct.pack("<Q", len(ids)))                # size
    node_at.clear()
    node_at.update(nodes)


def yes(event_id, all_):
    mu.mem_write(TAPPED, b"\1")
    mu.mem_write(ALL, bytes([all_]))
    mu.mem_write(EVENT, struct.pack("<i", event_id))
    mu.mem_write(FUNCTOR, struct.pack("<QQQ", 0x1E6DB90, SCREEN, EVENT))
    run(0xDCDED0, END, {0: FUNCTOR})                     # EA's operator() -> clear_cb
    assert flags() == (0, 0)


def lines():
    return open(PATH).read().splitlines() if os.path.exists(PATH) else []


# one event: only its best time
build()
yes(300, 0)
assert rec(300) == (11, 12, -1, 14, 15, 16)
assert all(rec(i)[2] == 60000 + i for i in ids if i != 300)
assert "SAVE_GAME" in S["calls"] and lines() == [f"300 efcdab8967452301 {NOW}"], lines()
# an event with no record: nothing changes, the order still goes out
yes(999, 0)
assert all(rec(i)[2] == 60000 + i for i in ids if i != 300) and lines()[-1].startswith("999 ")
# all: every record
build()
S["rand"] = bytes.fromhex("fedcba9876543210")
yes(100, 1)
assert all(rec(i) == (11, 12, -1, 14, 15, 16) for i in ids)
assert lines()[-1] == f"all 1032547698badcfe {NOW}"


# --- the request header ---------------------------------------------------------------
def header(now=NOW):
    blob.clear()
    S["now"] = now
    X8 = HEAP + 0x30000
    mu.mem_write(X8 + 0x10, struct.pack("<Q", 0xC0FFEE))
    run(0x1D04B28, 0x1D04B2C, {8: X8, 19: 0xB10B})        # the hook -> rrclear_hdr -> back
    assert mu.reg_read(X[0]) == 0xC0FFEE and mu.reg_read(X[8]) == X8 and mu.reg_read(X[19]) == 0xB10B
    out, i = [], 0
    while i < len(blob):
        n = struct.unpack_from("<I", blob, i)[0]
        out.append(blob[i + 4:i + 4 + n].decode())
        i += 4 + n
    return out


assert header() == ["rrclear:300:efcdab8967452301", "rrclear:999:efcdab8967452301",
                    "rrclear:all:1032547698badcfe"], header()
assert T.header_strings(PATH, NOW) == header()
d = struct.pack("<I", 16) + b"0123456789abcdef" + bytes(blob) + struct.pack("<I", 0xFFFFFFFF)
assert B.header(d)["clears"] == [(300, "efcdab8967452301"), (999, "efcdab8967452301"),
                                 ("all", "1032547698badcfe")]
# old, future and bad lines are skipped; at most 16 strings
with open(PATH, "w") as f:
    f.write(f"1 aaaaaaaaaaaaaaaa {NOW - 90000}\n")         # 25 h old
    f.write(f"2 bbbbbbbbbbbbbbbb {NOW + 60}\n")            # from the future
    f.write("garbage\n")
    for k in range(20):
        f.write(f"{k + 10} {k:016x} {NOW - 60}\n")
h = header()
assert len(h) == 16 and h[0] == f"rrclear:10:{0:016x}" and os.path.exists(PATH), h
# nothing fresh: nothing sent, the file goes
assert header(NOW + 2 * 86400) == [] and not os.path.exists(PATH)
# no file: nothing
assert header() == []
print("rr3_clear_time_test: all checks passed")
