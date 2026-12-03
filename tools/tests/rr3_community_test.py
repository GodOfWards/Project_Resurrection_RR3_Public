#!/usr/bin/env python3
"""Runs tools/rr3_community.py (v2, and v1 as b54-stable has it) in an arm64
emulator (unicorn: `python3 -m pip install unicorn`) on the patched
develified lib (.text and .rodata mapped). The game's whole Community click
handler (0xd6d2a4) runs, from its first instruction to its `ret`, with its
jump table; the game functions it calls are replaced by small Python
versions. Checks, for each version:
- a click on each link button opens exactly its URL (URLS) in the phone's
  browser (0x1cbc61c gets a libc++ long std::string), once, then the
  handler returns normally (stack guard checked, callee-saved registers,
  sp kept); offline (connection check 0xcd906c false) opens nothing;
- Invite Facebook Friends: v1 still runs the game's own case; v2 opens
  PartyPlayLocalScreen with OpenScreen(screen->+0x158, name) (0x14a7f90,
  the same call as Party_Play.apk), once, online or offline, with no
  connection check and no link opened;
- other widget ids, events other than a click, and no widget open nothing;
- the setup hook (com_hook) makes the replaced ticket-dot call with the
  same arguments, sets the labels (v1 LABELS, v2 LABELS_V2 = plus "Party
  Play" on 0x4e3e) with each label's own format bytes, hides HIDDEN (v1)
  or HIDDEN_V2 (v2); missing widgets and non-labels are skipped;
- every patched word lies in handler code that only the replaced cases
  reach (ranges below), the setup call goes to com_hook;
- tools/asm/rr3_community.s rebuilds to the tool's words for both versions
  (when llvm-mc, ld.lld and llvm-objcopy are installed);
- the tool: v2 by default, --version 1 = v1, v1 -> v2 and back, check,
  --restore = develified, and a lib with rr3_prr_login.py v2 is refused,
  with v3 or v4 (its default) accepted;
- --site-url (#1354): the default outputs (v2, v1) are byte for byte the
  ones before the option (sha256 pinned); with a 27-character URL (the
  limit) the emulated website button opens it (v2) and the other links
  are unchanged, `check` reads it back; 28 characters, no scheme or a
  space are refused and OUT is not written; the v1 <-> v2 switch keeps it.
It does not show that the game's own functions behave as assumed (see
docs/details/community-screen-details.md); only a test in game does.

Usage: python3 tools/tests/rr3_community_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_community as T  # noqa: E402
import rr3_prr_login as PL  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
STUBS = dict(CHECK=0xCD906C, DYNCAST=0x1E17C80, OPEN_EXT=0x1CBC61C, ASSIGN=0x15DA06C,
             SETTEXT=0x10D5F38, DELETE=0x1E17B50, HIDE=0x10BD5F0, HIDE_DOT=0x106AA4C,
             STACK_FAIL=0x1E17B70, FB_LOGGED=0x151498C, INVITE=0xD6D040, OPEN_SCREEN=0x14A7F90,
             FIND=0x60000020)
BY = {v: k for k, v in STUBS.items()}
END = 0xDEAD0000
DIR = tempfile.mkdtemp() + "/"
COM_HOOK = 0xD6DB3C
# Where the tool writes: inside the code only the replaced cases reach.
# (ranges from docs/details/community-screen-details.md §6.1)
FREE = [(0xD6D350, 0xD6D410), (0xD6D44C, 0xD6D510), (0xD6D510, 0xD6D56C), (0xD6D578, 0xD6D638),
        (0xD6D644, 0xD6D704), (0xD6D710, 0xD6D738), (0xD6D748, 0xD6D804), (0xD6D960, 0xD6DA98),
        (0xD6DB3C, 0xD6DCEC), (0xD6DE34, 0xD6DE38)]
BUTTONS = {0x4E3A: "fb", 0x5FD172F0: "web", 0x4E43: "tw", 0x4E45: "yt", 0x5254D3EA: "sup",
           0x5FD172E8: "dc"}
assert T.URLS == {
    "fb": "https://www.facebook.com/share/g/1KJpECnfwj/",
    "web": "https://site.example.org/",
    "tw": "https://x.com/RR3PR3official",
    "yt": "https://www.youtube.com/@ProjectRessurection-3",
    "sup": "https://www.reddit.com/r/RealRacing3/",
    "dc": "https://discord.gg/project-resurrection-official-server-1482888689854971997",
}
assert T.LABELS_V2[0x4E3E] == "Party Play" and T.HIDDEN_V2 == (0x4E40,)

develified = gzip.open(LIB).read()
assert T.version(develified) == 0 and T.contents(develified) == ""


def target(addr, w):
    assert w >> 26 in (0b000101, 0b100101), hex(w)
    imm = w & 0x3FFFFFF
    return addr + 4 * (imm - (1 << 26) if imm >> 25 else imm), w >> 31


def run(version, web=T.URLS["web"]):
    lib = bytearray(develified)
    T.write(lib, version, web)
    urls = {**T.URLS, "web": web}
    assert T.version(lib) == version and T.web_url(lib) == web
    assert T.contents(lib) == {1: "community", 2: "community@v2"}[version] \
        + ("" if web == T.URLS["web"] else " url=" + web)              # #1358
    labels = T.LABELS if version == 1 else T.LABELS_V2
    hidden = T.HIDDEN if version == 1 else T.HIDDEN_V2

    def word(a):
        return struct.unpack_from("<I", lib, a)[0]

    for addr, k, dev, by in T.PARTS:
        assert tuple(struct.unpack_from(f"<{len(dev)}I", develified, addr)) == dev
        for v, ws in by.items():
            end = addr + 4 * len(ws)
            assert len(ws) <= len(dev) and any(s <= addr and end <= e for s, e in FREE), (hex(addr), v)
    assert target(0xD6DE34, word(0xD6DE34)) == (COM_HOOK, 1)
    assert target(0xD6DE34, struct.unpack_from("<I", develified, 0xD6DE34)[0]) == (0x106AA4C, 1)
    for case in (0xD6D344, 0xD6D440, 0xD6D56C, 0xD6D638, 0xD6D704, 0xD6D73C):
        assert word(case) == 0x52800020 and target(case + 4, word(case + 4)) == (0xCD906C, 1)
    if version == 2:                         # Invite's case: the Party_Play.apk call
        assert word(0xD6D510) == 0xF940AE60  # ldr x0, [x19, #0x158]
        assert target(0xD6D51C, word(0xD6D51C)) == (T.OPEN_SCREEN, 1)
        assert target(0xD6D520, word(0xD6D520)) == (T.EXIT, 0)
    else:
        assert lib[0xD6D510:0xD6D56C] == develified[0xD6D510:0xD6D56C]

    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    TEXT_END = 0x1E1A000
    mu.mem_map(0, TEXT_END)
    mu.mem_write(0, bytes(lib[:TEXT_END]))
    for p in set(a & ~0xFFF for a in STUBS.values() if a >= TEXT_END):
        mu.mem_map(p, 0x1000)
    for a in STUBS.values():
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
    mu.mem_map(0x1F6D000, 0x2000)            # GOT pages (type infos are read, not used)
    mu.mem_map(END & ~0xFFF, 0x1000)
    STK, TLS, OBJ, HEAP = 0x80000000, 0x70000000, 0x61000000, 0x62000000
    mu.mem_map(STK - 0x10000, 0x10000)
    mu.mem_map(TLS, 0x1000)
    mu.mem_map(OBJ, 0x4000)
    mu.mem_map(HEAP, 0x10000)
    mu.mem_write(TLS + 0x28, struct.pack("<Q", 0x5AFE5AFE))
    mu.reg_write(R.UC_ARM64_REG_TPIDR_EL0, TLS)
    X = [getattr(R, f"UC_ARM64_REG_X{i}") for i in range(31)]
    S = {}
    WIDGET, CLICK_SCREEN, MGR = OBJ, OBJ + 0x800, 0x5C5C5C5C
    SCREEN, SVT = OBJ + 0x1000, OBJ + 0x1400
    mu.mem_write(CLICK_SCREEN + 0x158, struct.pack("<Q", MGR))

    def rstr(a, n=None):
        if n is not None:
            return bytes(mu.mem_read(a, n)).decode()
        b = b""
        while (c := bytes(mu.mem_read(a, 1))) != b"\0":
            b += c
            a += 1
        return b.decode()

    def cxx_long_string(a):
        cap, size, data = struct.unpack("<QQQ", mu.mem_read(a, 24))
        assert cap & 1 and cap - 1 > size, (cap, size)
        assert bytes(mu.mem_read(data + size, 1)) == b"\0"
        return rstr(data, size)

    def hook_code(mu, addr, size, u):
        n = BY.get(addr)
        if not n:
            return
        x = [mu.reg_read(X[i]) for i in range(5)]
        r = 0
        if n == "CHECK":
            assert x[0] & 0xFFFFFFFF == 1
            S["checks"] += 1
            r = S["online"]
        elif n == "DYNCAST":
            if S.get("setup"):
                assert x[3] == 0
                r = x[0] if x[0] in LABEL_OBJS else 0
            else:
                r = x[0]                     # the clicked widget is a GuiComponent
        elif n == "OPEN_EXT":
            S["opened"].append(cxx_long_string(x[0]))
        elif n == "OPEN_SCREEN":
            S["screens"].append((x[0], rstr(x[1])))
            r = 1
        elif n == "FB_LOGGED":
            S["invite"] += 1
            r = 1                            # logged in: the case exits early
        elif n == "INVITE":
            raise AssertionError("Invite's SDK call reached")
        elif n == "STACK_FAIL":
            raise AssertionError("stack guard broken")
        elif n == "FIND":
            assert x[0] == SCREEN and x[2] == 0 and x[3] == 0
            r = WIDGETS.get(x[1] & 0xFFFFFFFF, 0)
            S["found"].append(x[1] & 0xFFFFFFFF)
        elif n == "ASSIGN":
            t = rstr(x[1]).encode()
            buf = HEAP + 0x100 * len(S["texts"])
            mu.mem_write(buf, t + b"\0")
            mu.mem_write(x[0], struct.pack("<QQQ", 0x41, len(t), buf))
            r = x[0]
        elif n == "SETTEXT":
            cap, size, data = struct.unpack("<QQQ", mu.mem_read(x[1], 24))
            S["texts"].append((x[0], rstr(data, size), x[2] & 0xFFFFFF))
        elif n == "DELETE":
            S["freed"].append(x[0])
        elif n == "HIDE":
            S["hidden"].append(x[0])
        elif n == "HIDE_DOT":
            S["dot"].append((x[0], x[1] & 0xFFFFFFFF))
        mu.reg_write(X[0], r)

    mu.hook_add(UC_HOOK_CODE, hook_code)

    def click(wid, online=1, event=1, widget=True):
        """Runs the whole handler for a widget id; returns the URLs opened."""
        S.update(online=online, opened=[], screens=[], checks=0, invite=0, setup=False)
        mu.mem_write(WIDGET + 0x34, struct.pack("<I", wid))
        mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x400)
        mu.reg_write(X[30], END)
        for i in range(19, 30):
            mu.reg_write(X[i], 0x1000 + i)
        mu.reg_write(X[0], CLICK_SCREEN)
        mu.reg_write(X[1], event)
        mu.reg_write(X[2], WIDGET if widget else 0)
        mu.emu_start(0xD6D2A4, END)
        assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x400
        for i in range(19, 30):
            assert mu.reg_read(X[i]) == 0x1000 + i, i
        return S["opened"]

    for wid, k in BUTTONS.items():
        assert click(wid) == [urls[k]] and S["checks"] == 1 and not S["screens"], (hex(wid), S)
        assert click(wid, online=0) == [] and S["checks"] == 1      # offline: nothing
        assert click(wid, event=3) == [] and S["checks"] == 0        # not a click
    PP = [(MGR, "PartyPlayLocalScreen")]
    if version == 1:
        assert click(0x4E3D) == [] and S["invite"] == 1 and not S["screens"]   # the game's case
    else:
        for online in (1, 0):                                        # local: no check
            assert click(0x4E3D, online=online) == [] and S["screens"] == PP, S
            assert S["checks"] == 0 and S["invite"] == 0
        assert click(0x4E3D, event=3) == [] and not S["screens"]
    for wid in (0x4E3B, 0x4E3E, 0x4E44, 0x4E46, 0x5254D3E9, 0x5FD172E9, 0x5FD172F1, 0):
        assert click(wid) == [] and S["checks"] == 0 and not S["screens"], hex(wid)
    assert click(0x4E3A, widget=False) == [] and not S["screens"]

    # setup hook: x19 = the screen, vtable +0x28 = FIND
    mu.mem_write(SCREEN, struct.pack("<Q", SVT))
    mu.mem_write(SVT + 0x28, struct.pack("<Q", STUBS["FIND"]))
    LBL = {i: HEAP + 0x8000 + n * 0x400 for n, i in enumerate(labels)}
    LOGO, INVITE = HEAP + 0xA000, HEAP + 0xA400
    LABEL_OBJS = set(LBL.values())
    for n, lb in enumerate(LBL.values()):
        mu.mem_write(lb + 0x240, bytes([n + 1, 0x20, 0x30]))
    ALL = {**LBL, 0x4E40: LOGO, 0x4E3D: INVITE}
    WIDGETS = dict(ALL)

    def setup(x0, x1):
        S.update(found=[], texts=[], freed=[], hidden=[], dot=[], setup=True)
        mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
        mu.reg_write(X[30], END)
        for i in range(19, 30):
            mu.reg_write(X[i], 0x1000 + i)
        mu.reg_write(X[19], SCREEN)
        mu.reg_write(X[0], x0)
        mu.reg_write(X[1], x1)
        mu.emu_start(COM_HOOK, END)
        assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100
        assert mu.reg_read(X[19]) == SCREEN
        for i in range(20, 30):
            assert mu.reg_read(X[i]) == 0x1000 + i, i

    by_id = {0x4E40: LOGO, 0x4E3D: INVITE}
    setup(0xC7C7, 0x656A7C99)
    assert S["dot"] == [(0xC7C7, 0x656A7C99)]                    # the replaced call
    want = [(LBL[i], t, (n + 1) | 0x302000) for n, (i, t) in enumerate(labels.items())]
    assert S["texts"] == want, S["texts"]
    assert len(S["freed"]) == len(labels)                         # each string given back
    assert S["hidden"] == [by_id[i] for i in hidden], S["hidden"]
    # v1: four labels, then hide logo and Invite; v2: four labels, hide
    # logo, then Invite's label (in place of v1's hide)
    order = [*labels, *hidden] if version == 1 else [*T.LABELS, 0x4E40, 0x4E3E]
    assert S["found"] == order, [hex(i) for i in S["found"]]
    WIDGETS.clear()
    setup(1, 2)
    assert S["dot"] == [(1, 2)] and not S["texts"] and not S["hidden"]
    WIDGETS.update(ALL)
    LABEL_OBJS.clear()
    setup(1, 2)
    assert not S["texts"] and S["hidden"] == [by_id[i] for i in hidden]
    # the texts in the code are the documented ones
    code = bytes(lib[0xD6D300:0xD6DE40])
    for t in [*labels.values(), *urls.values()]:
        assert t.encode() + b"\0" in code, t
    if version == 1:
        assert b"Party Play\0" not in code
    return lib


libs = {v: run(v) for v in T.VERSIONS}
URL27 = "https://rr3.example.org/abc"
assert len(URL27) == T.WEB_URL_MAX == 27
lib27 = run(2, URL27)                                                # #1354: another website URL

# tools/asm/rr3_community.s rebuilds to the tool's words, both versions
ASM = os.path.join(HERE, "..", "asm", "rr3_community.s")
if shutil.which("llvm-mc") and shutil.which("ld.lld") and shutil.which("llvm-objcopy"):
    secs = {"fb": 0xD6D350, "web": 0xD6D44C, "pp": 0xD6D510, "tw": 0xD6D578, "yt": 0xD6D644,
            "sup": 0xD6D710, "dc": 0xD6D748, "supdata": 0xD6D960, "hook": 0xD6DB3C}
    ld = DIR + "c.ld"
    open(ld, "w").write("SECTIONS { " + " ".join(f".{k} 0x{a:x} : {{ *(.{k}) }}" for k, a in secs.items())
                        + " }\n")
    syms = dict(OPEN_EXT=0x1CBC61C, EXIT=0xD6D934, HIDE_DOT=0x106AA4C, FIND_HIDE=0x10BD5F0,
                DYNCAST=0x1E17C80, TI_GOT=0x1F6D000, ASSIGN=0x15DA06C, SETTEXT=0x10D5F38,
                DELETE=0x1E17B50, OPEN_SCREEN=0x14A7F90, PP_NAME=0x404C10)
    for v in T.VERSIONS:
        o, elf = DIR + f"c{v}.o", DIR + f"c{v}.elf"
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", *(["--defsym=V2=1"] if v == 2 else []),
                        ASM, "-o", o], check=True)
        subprocess.run(["ld.lld", "-T", ld, *[f"--defsym={k}=0x{a:x}" for k, a in syms.items()],
                        "-o", elf, o], check=True, capture_output=True)
        for addr, k, _, by in T.PARTS:
            if k not in secs:
                continue
            assert secs[k] == addr
            out = DIR + f"{k}{v}.bin"
            subprocess.run(["llvm-objcopy", "-O", "binary", "-j", "." + k, elf, out], check=True)
            ws = by.get(v, ())
            got = open(out, "rb").read() if os.path.exists(out) else b""
            assert got == struct.pack(f"<{len(ws)}I", *ws), (k, v)
else:
    print("note: llvm-mc / ld.lld / llvm-objcopy missing, asm rebuild not checked")

# the tool
TOOL = os.path.join(HERE, "..", "rr3_community.py")
PL_TOOL = os.path.join(HERE, "..", "rr3_prr_login.py")
src, o2, o1, up, down, back, p2, p3, x = (DIR + n for n in (
    "dev.so", "c2.so", "c1.so", "up.so", "down.so", "back.so", "p2.so", "p3.so", "x.so"))
open(src, "wb").write(develified)
for args in (("patch", src, o2), ("patch", src, o1, "--version", "1"), ("patch", o1, up),
             ("patch", o2, down, "--version", "1"), ("patch", o2, back, "--restore")):
    subprocess.run([sys.executable, TOOL, *args], check=True, capture_output=True)
assert open(o2, "rb").read() == bytes(libs[2])
assert open(o1, "rb").read() == bytes(libs[1])
assert open(up, "rb").read() == bytes(libs[2])                    # v1 -> v2
assert open(down, "rb").read() == bytes(libs[1])                  # v2 -> v1
assert open(back, "rb").read() == develified
for f, v in ((o1, 1), (o2, 2)):
    r = subprocess.run([sys.executable, TOOL, "check", f], check=True, capture_output=True, text=True)
    assert r.stdout.startswith(f"patched v{v}"), r.stdout
subprocess.run([sys.executable, PL_TOOL, "patch", src, p2, "--version", "2"], check=True, capture_output=True)
d2 = bytearray(open(p2, "rb").read())
assert T.version(d2) == 0 and T.contents(d2) == ""               # b53-style lib: not ours
r = subprocess.run([sys.executable, TOOL, "patch", p2, x], capture_output=True, text=True)
assert r.returncode and "--version 3" in r.stderr
subprocess.run([sys.executable, PL_TOOL, "patch", p2, p3], check=True, capture_output=True)
for v in T.VERSIONS:
    subprocess.run([sys.executable, TOOL, "patch", p3, x, "--version", str(v)], check=True, capture_output=True)
    dx = bytearray(open(x, "rb").read())
    assert T.version(dx) == v and PL.version(dx) == PL.VERSION         # v4 (the default)

# --site-url (#1354): defaults byte for byte as before the option (sha256 of the tool's output then)
assert hashlib.sha256(open(o2, "rb").read()).hexdigest() == \
    "08127271d7937415ee0ce6df9c145111fa041cb3551613a9dcfe1beaef36b1e9"
assert hashlib.sha256(open(o1, "rb").read()).hexdigest() == \
    "a1495acdcf4f0b5796a6e3ca94102edae96913e80b7bc1c41c73c313bc0dae36"
u2, u1, no = DIR + "u2.so", DIR + "u1.so", DIR + "no.so"
subprocess.run([sys.executable, TOOL, "patch", src, u2, "--site-url", URL27], check=True, capture_output=True)
assert open(u2, "rb").read() == bytes(lib27)
r = subprocess.run([sys.executable, TOOL, "check", u2], check=True, capture_output=True, text=True)
assert r.stdout.startswith("patched v2") and f"PRR website {URL27};" in r.stdout, r.stdout
web = struct.unpack_from("<15I", lib27, T.WEB)
assert web[1] == 0xD2800008 | (((27 + 1 + 16) & ~15) | 1) << 5 and web[2] == 0xD280000A | 27 << 5
changed = {i for i in range(len(develified)) if develified[i] != lib27[i]}
assert changed <= {i for a, _, dev, _ in T.PARTS for i in range(a, a + 4 * len(dev))}
subprocess.run([sys.executable, TOOL, "patch", u2, u1, "--version", "1", "--site-url", URL27], check=True,
               capture_output=True)
d1 = open(u1, "rb").read()
assert T.version(d1) == 1 and T.web_url(d1) == URL27
assert T.contents(d1) == "community url=" + URL27                   # #1358
subprocess.run([sys.executable, TOOL, "patch", u2, x, "--site-url", "http://a.io"], check=True, capture_output=True)
dx = open(x, "rb").read()
assert T.web_url(dx) == "http://a.io" and dx[T.WEB_URL_AT + 11:T.WEB_URL_AT + T.WEB_URL_SIZE] == bytes(17)
for bad_url in (URL27 + "x", "rr3.example.org", "https://rr3.example.org/a b", "https://", "http:///"):
    r = subprocess.run([sys.executable, TOOL, "patch", src, no, "--site-url", bad_url], capture_output=True, text=True)
    assert r.returncode and "--site-url" in r.stderr and not os.path.exists(no), (bad_url, r.stderr)
subprocess.run([sys.executable, TOOL, "patch", u2, back, "--restore"], check=True, capture_output=True)
assert open(back, "rb").read() == develified
print("all checks passed")
