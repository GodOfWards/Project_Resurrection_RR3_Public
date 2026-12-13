#!/usr/bin/env python3
"""Emulator check for the iOS port of rr3_prr_login.py (unicorn).

Runs, for the same member id, time and secret:
  - iOS: the game's i00 executable with prr-login v4's login code
    (rr3_ios_prr_login.py CODE_V4 at 0x102b50c00) and `b login` at 0x100311070, entered through the
    std::function vtable slot 0x102b977e8; the game's own hmac_sha256
    0x1012b6c80 runs; libSystem stubs, the Documents getter, the Cloudcell
    member chain and cc::LaunchInternalBrowser are emulated in Python.
  - Android: the develified lib with rr3_prr_login.py v4's slice at 0x1583904
    and its hook word at 0xe548c0 (v4's other sites written too, not run); its own hmac 0x163651c runs; plt calls
    emulated (names from .rela.plt).
and compares the URL each passes to its browser call with the tool's `url`
and the server's verifier (rr3_cc_server.py login_code / check_login), and
the browser titles with v4's "Project Resurrection". (Until 2026-12-09 it
ran v1's code on both and so failed the title check, which expects v4's
title.)

Not run by the test loop (it needs both game files and llvm-objdump).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_prr_login_crosscheck.py IOS_I00 ANDROID_LIB
"""
import importlib.util
import os
import re
import struct
import sys
import subprocess
import tempfile

from unicorn import Uc, UcError, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
from unicorn.arm64_const import *

IOS, AND = sys.argv[1:3]
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "ios", "tools"))
import rr3_ios_prr_login as T  # noqa: E402
RET = 0xD65F03C0
END = 0x7FFF0000              # return sentinel (mapped, holds a `brk`)
STACK, STACK_SZ = 0x7F000000, 0x100000
HEAP = 0x60000000
FAKE = 0x50000000             # fake objects/vfuncs


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


tool = load_mod("rr3_prr_login", os.path.join(REPO, "tools/rr3_prr_login.py"))
server = load_mod("rr3_cc_server", os.path.join(REPO, "tools/rr3_cc_server.py"))

X = [UC_ARM64_REG_X0 + i for i in range(29)]
CALLEE = list(range(19, 29))


def rd(uc, a, n):
    return bytes(uc.mem_read(a, n))


def cstr(uc, a):
    out = b""
    while True:
        c = rd(uc, a, 64)
        i = c.find(b"\0")
        if i >= 0:
            return out + c[:i]
        out += c
        a += 64


def q(uc, a):
    return struct.unpack("<Q", rd(uc, a, 8))[0]


def printf(uc, fmt, nextarg):
    """%s %u %d %% only (what both codes use); nextarg() -> 64-bit slot."""
    out = b""
    i = 0
    while i < len(fmt):
        c = fmt[i:i + 1]
        if c != b"%":
            out += c
            i += 1
            continue
        f = fmt[i + 1:i + 2]
        i += 2
        if f == b"%":
            out += b"%"
        elif f == b"s":
            out += cstr(uc, nextarg())
        elif f == b"u":
            out += str(nextarg() & 0xFFFFFFFF).encode()
        elif f == b"d":
            v = nextarg() & 0xFFFFFFFF
            out += str(v - (1 << 32) if v >> 31 else v).encode()
        else:
            raise RuntimeError(f"format %{f}")
    return out


class Env:
    """One emulated call of the menu entry; records what the libc calls saw."""

    def __init__(self, plat, docdir, member, now):
        self.plat, self.docdir, self.member, self.now = plat, docdir, member, now
        self.log, self.files, self.next_fp = [], {}, 0x7000
        self.opened = None
        self.heap = HEAP

    def alloc(self, uc, data):
        a = self.heap
        uc.mem_write(a, data)
        self.heap += (len(data) + 15) & ~15
        return a

    # libc ----------------------------------------------------------------
    def call(self, uc, name):
        r = lambda i: uc.reg_read(X[i])
        if name == "snprintf":
            buf, size, fmt = r(0), r(1), cstr(uc, r(2))
            if self.plat == "ios":            # Apple arm64: variadic on the stack
                sp = uc.reg_read(UC_ARM64_REG_SP)
                slots = iter(range(sp, sp + 0x100, 8))
                nxt = lambda: q(uc, next(slots))
            else:                             # AAPCS64: x3, x4, ...
                regs = iter(range(3, 8))
                nxt = lambda: r(next(regs))
            s = printf(uc, fmt, nxt)
            uc.mem_write(buf, (s[:size - 1] + b"\0") if size else b"")
            self.log.append(("snprintf", fmt.decode(), s.decode()))
            ret = len(s)
        elif name == "fopen":
            path, mode = cstr(uc, r(0)).decode(), cstr(uc, r(1)).decode()
            self.log.append(("fopen", path, mode))
            try:
                fh = open(path, "rb" if "r" in mode else "wb")
            except OSError:
                ret = 0
            else:
                self.next_fp += 0x100
                self.files[self.next_fp] = fh
                ret = self.next_fp
        elif name == "fread":
            buf, sz, n, fp = r(0), r(1), r(2), r(3)
            data = self.files[fp].read(sz * n)
            uc.mem_write(buf, data)
            self.log.append(("fread", sz, n, len(data)))
            ret = len(data) // sz
        elif name == "fclose":
            self.files.pop(r(0)).close()
            self.log.append(("fclose",))
            ret = 0
        elif name == "time":
            assert r(0) == 0, "time(non-NULL)"
            self.log.append(("time",))
            ret = self.now
        elif name == "memset":
            uc.mem_write(r(0), bytes([r(1) & 0xFF]) * r(2))
            ret = r(0)
        elif name in ("memcpy", "memmove"):
            uc.mem_write(r(0), rd(uc, r(1), r(2)))
            ret = r(0)
        elif name == "DOC_DIR":
            d = (self.docdir + ("/" if self.plat == "and" else "")).encode() + b"\0"
            self.log.append(("docdir",))
            ret = self.alloc(uc, d)
        elif name == "OPEN_URL":
            self.opened = (self.string(uc, r(0)), self.string(uc, r(1)))
            self.log.append(("open_url",) + self.opened)
            ret = 1
        elif name == "VF80":
            ret = self.obj2
        elif name == "VF20":
            ret = self.member_ptr
        else:
            raise RuntimeError(f"{self.plat}: unexpected call {name}")
        uc.reg_write(X[0], ret)

    def string(self, uc, a):
        """std::string at a, each platform's libc++ layout; checks the form."""
        raw = rd(uc, a, 24)
        if self.plat == "ios":
            if raw[23] & 0x80:                    # long: {data, size, cap|1<<63}
                p, n, cap = struct.unpack("<QQQ", raw)
                assert cap >> 63 and n < (cap & ~(1 << 63)), "bad long string"
                return rd(uc, p, n).decode()
            return raw[:raw[23]].decode()
        if raw[0] & 1:                            # Android long: {cap|1, size, data}
            cap, n, p = struct.unpack("<QQQ", raw)
            assert n < cap, "bad long string"
            return rd(uc, p, n).decode()
        return raw[1:1 + (raw[0] >> 1)].decode()


def map_common(uc, env, inst_ptr_addr, social_off):
    uc.mem_map(STACK, STACK_SZ)
    uc.mem_map(HEAP, 0x100000)
    uc.mem_map(END, 0x1000)
    uc.mem_write(END, struct.pack("<I", 0xD4200000))     # brk #0
    uc.mem_map(FAKE, 0x10000)
    # fake chain: instance -> [+social_off] social -> vtbl+0x80 -> obj2 ->
    # vtbl+0x20 -> u32 member
    inst, social, vt1, obj2, vt2, mem, f80, f20 = (FAKE + 0x1000 * i for i in range(1, 9))
    uc.mem_write(inst_ptr_addr, struct.pack("<Q", inst))
    uc.mem_write(inst + social_off, struct.pack("<Q", social))
    uc.mem_write(social, struct.pack("<Q", vt1))
    uc.mem_write(vt1 + 0x80, struct.pack("<Q", f80))
    uc.mem_write(obj2, struct.pack("<Q", vt2))
    uc.mem_write(vt2 + 0x20, struct.pack("<Q", f20))
    uc.mem_write(mem, struct.pack("<I", env.member))
    uc.mem_write(f80, struct.pack("<I", RET))
    uc.mem_write(f20, struct.pack("<I", RET))
    env.obj2, env.member_ptr = obj2, mem
    return {f80: "VF80", f20: "VF20"}


def run(uc, env, calls, entry, x0, stub_range, stub_names):
    def hook(uc, addr, size, _):
        if addr in calls:
            env.call(uc, calls[addr])
        elif stub_range[0] <= addr < stub_range[1]:
            name = stub_names.get(addr)
            if name is None:
                raise RuntimeError(f"stub {addr:#x} not emulated")
            env.call(uc, name)
    for a in calls:
        uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)
    uc.hook_add(UC_HOOK_CODE, hook, begin=stub_range[0], end=stub_range[1] - 1)

    def unmapped(uc, access, addr, size, value, _):
        print(f"  unmapped access {addr:#x} at pc {uc.reg_read(UC_ARM64_REG_PC):#x}")
        return False
    uc.hook_add(UC_HOOK_MEM_UNMAPPED, unmapped)
    sp0 = STACK + STACK_SZ - 0x1000
    uc.reg_write(UC_ARM64_REG_SP, sp0)
    marks = {i: 0x1111000000000000 + i * 0x0101 for i in CALLEE + [29]}
    for i, v in marks.items():
        uc.reg_write(X[i] if i < 29 else UC_ARM64_REG_X29, v)
    for i in range(0, 18):
        uc.reg_write(X[i], 0xDEAD0000 + i)
    uc.reg_write(X[0], x0)
    uc.reg_write(UC_ARM64_REG_X30, END)
    uc.emu_start(entry, END, count=2_000_000)
    assert uc.reg_read(UC_ARM64_REG_PC) == END, f"stopped at {uc.reg_read(UC_ARM64_REG_PC):#x}"
    bad = [i for i, v in marks.items()
           if uc.reg_read(X[i] if i < 29 else UC_ARM64_REG_X29) != v]
    assert not bad, f"callee-saved changed: {bad}"
    assert uc.reg_read(UC_ARM64_REG_SP) == sp0, "sp changed"


# ---------------------------------------------------------------- iOS ----
IB = 0x100000000
IOS_SIZE = 0x3644000
HOOK_IOS, VT_SLOT, CAVE_IOS = 0x100311070, 0x102b977e8, 0x102b50c00
IOS_CALLS = {0x1005e0884: "DOC_DIR", 0x10170a980: "OPEN_URL"}
IOS_STUBS = (0x10226d08c, 0x102273920)


def ios_stub_names(data):
    lz = {}
    lazy = subprocess.run(["llvm-objdump", "--macho", "--lazy-bind", IOS], capture_output=True, text=True).stdout
    for line in lazy.splitlines():
        m = re.match(r"\S+\s+__la_symbol_ptr\s+0x([0-9A-F]+)\s+\S+\s+_(\S+)", line)
        if m:
            lz[int(m.group(1), 16)] = m.group(2)
    names = {}
    for a in range(IOS_STUBS[0], IOS_STUBS[1], 12):
        i0, i1 = struct.unpack_from("<2I", data, a - IB)
        imm = ((i0 >> 29) & 3) | (((i0 >> 5) & 0x7FFFF) << 2)
        if imm & (1 << 20):
            imm -= 1 << 21
        p = (a & ~0xFFF) + (imm << 12) + ((i1 >> 10) & 0xFFF) * 8
        if p in lz:
            names[a] = lz[p]
    return names


IOS_DATA = open(IOS, "rb").read()
IOS_STUB_NAMES = ios_stub_names(IOS_DATA)
LCODE = T.CODE_V4                      # v4: the title both v4s and tool.TITLE share


def run_ios(docdir, member, now):
    env = Env("ios", docdir, member, now)
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(IB, IOS_SIZE)
    uc.mem_write(IB, IOS_DATA[:IOS_SIZE])
    # the patch, as the tool will write it
    assert IOS_DATA[HOOK_IOS - IB:HOOK_IOS - IB + 4] == bytes.fromhex("ff0301d1")
    assert IOS_DATA[CAVE_IOS - IB:CAVE_IOS - IB + 0x400] == bytes(0x400)
    uc.mem_write(HOOK_IOS, struct.pack("<I", 0x14000000 | ((CAVE_IOS - HOOK_IOS) >> 2)))
    uc.mem_write(CAVE_IOS, LCODE)
    # emulated functions: `ret` at their entry (Python does the work first)
    for a in list(IOS_CALLS) + [a for a, n in IOS_STUB_NAMES.items()]:
        uc.mem_write(a, struct.pack("<I", RET))
    # stack guard pointer (GOT 0x102b56a20, bound by dyld at load)
    uc.mem_write(0x102b56a20, struct.pack("<Q", FAKE + 0x100))
    calls = dict(IOS_CALLS)
    calls.update(map_common(uc, env, 0x103287ff0, 0x48))
    uc.mem_write(FAKE + 0x100, struct.pack("<Q", 0x5A5A5A5A12345678))
    entry = struct.unpack_from("<Q", IOS_DATA, VT_SLOT - IB)[0]
    assert entry == HOOK_IOS, hex(entry)
    run(uc, env, calls, entry, FAKE + 0x9000, IOS_STUBS, IOS_STUB_NAMES)
    return env


# ------------------------------------------------------------ Android ----
AND_DATA = open(AND, "rb").read()
HOOK_AND, CAVE_AND = tool.HANDLER, tool.CAVE
AND_CALLS = {0x12A57F0: "DOC_DIR", 0x1CBCB14: "OPEN_URL"}


def elf_load(uc, data):
    phoff = struct.unpack_from("<Q", data, 0x20)[0]
    n = struct.unpack_from("<H", data, 0x38)[0]
    segs, top = [], 0
    for i in range(n):
        t, f, o, va, pa, fs, ms, al = struct.unpack_from("<IIQQQQQQ", data, phoff + 56 * i)
        if t == 1:
            segs.append((o, va, fs, ms))
            top = max(top, va + ms)
    uc.mem_map(0, (top + 0xFFFF) & ~0xFFFF)
    for o, va, fs, ms in segs:
        uc.mem_write(va, data[o:o + fs])
    return segs


def and_plt_names(data, segs):
    def off(va):
        for o, v, fs, ms in segs:
            if v <= va < v + fs:
                return va - v + o
        raise KeyError(hex(va))
    phoff = struct.unpack_from("<Q", data, 0x20)[0]
    n = struct.unpack_from("<H", data, 0x38)[0]
    for i in range(n):
        t, f, o, va, pa, fs, ms, al = struct.unpack_from("<IIQQQQQQ", data, phoff + 56 * i)
        if t == 2:
            dyn = o
            dynsz = fs
    tags = {}
    for k in range(0, dynsz, 16):
        tag, val = struct.unpack_from("<qQ", data, dyn + k)
        tags.setdefault(tag, val)
    jmprel, pltsz, symtab, strtab = tags[23], tags[2], tags[6], tags[5]
    slot2name = {}
    for k in range(0, pltsz, 24):
        r_off, r_info, _ = struct.unpack_from("<QQq", data, off(jmprel) + k)
        sym = r_info >> 32
        st_name = struct.unpack_from("<I", data, off(symtab) + 24 * sym)[0]
        s = data[off(strtab) + st_name:].split(b"\0", 1)[0].decode()
        slot2name[r_off] = s
    # .plt entries: adrp x16 ; ldr x17,[x16,#lo] ; add ; br x17
    names = {}
    lo, hi = 0x1E17000, 0x1E19AE0
    for a in range(lo, hi, 4):
        i0, i1 = struct.unpack_from("<2I", data, a)
        if (i0 & 0x9F00001F) == 0x90000010 and (i1 & 0xFFC003FF) == 0xF9400211:
            imm = ((i0 >> 29) & 3) | (((i0 >> 5) & 0x7FFFF) << 2)
            p = (a & ~0xFFF) + (imm << 12) + ((i1 >> 10) & 0xFFF) * 8
            if p in slot2name:
                names[a] = slot2name[p]
    return names, (min(names), max(names) + 16)


def run_and(docdir, member, now):
    env = Env("and", docdir, member, now)
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    segs = elf_load(uc, AND_DATA)
    names, rng = and_plt_names(AND_DATA, segs)
    # the patch, as rr3_prr_login.py v4 writes it
    for addr, dev, by in tool.PARTS:
        assert AND_DATA[addr:addr + len(dev)] == dev, hex(addr)
        uc.mem_write(addr, by.get(4, dev))     # v4 (the Community sites stay develified)
    for a in list(AND_CALLS) + list(names):
        uc.mem_write(a, struct.pack("<I", RET))
    tls = FAKE + 0x8000
    uc.reg_write(UC_ARM64_REG_TPIDR_EL0, tls)
    calls = dict(AND_CALLS)
    # GOT 0x1f6d5d0 -> &Cloudcell instance pointer
    got_target = FAKE + 0xA000
    calls.update(map_common(uc, env, got_target, 0x28))
    uc.mem_write(0x1F6D5D0, struct.pack("<Q", got_target))
    uc.mem_write(tls + 0x28, struct.pack("<Q", 0x5A5A5A5A12345678))
    run(uc, env, calls, HOOK_AND, FAKE + 0x9000, rng, names)
    env.and_plt = {names[a]: a for a in names if names[a] in ("snprintf", "fopen", "fread", "fclose", "time", "memset")}
    return env


# --------------------------------------------------------------- tests ----
def main():
    ok = True
    T = 1793961234                       # 2026-11-06 (any fixed time)
    secret = bytes(range(0x40, 0x60))    # 32 bytes
    with tempfile.TemporaryDirectory() as base:
        dios, dand = os.path.join(base, "ios_Documents"), os.path.join(base, "and_doc")
        os.mkdir(dios)
        os.mkdir(dand)

        def put(data):
            for d in (dios, dand):
                p = os.path.join(d, "prr_secret.dat")
                if data is None:
                    if os.path.exists(p):
                        os.remove(p)
                else:
                    open(p, "wb").write(data)

        def case(title, member, now, data):
            nonlocal ok
            put(data)
            ei, ea = run_ios(dios, member, now), run_and(dand, member, now)
            print(f"== {title}: member {member}, time {now}, secret file "
                  f"{'none' if data is None else str(len(data)) + ' bytes'}")
            for e in (ei, ea):
                print(f"  {e.plat:3}: " + " | ".join(
                    x[0] if x[0] in ("docdir", "fclose", "time") else repr(x) for x in e.log))
            return ei, ea

        # 1. good secret: URLs must match each other, the tool and the server
        for member, now in ((12345678, T), (4000000000, T + 59), (2, 60), (987654, 0x7FFFFFFF)):
            put(secret)
            ei, ea = case("secret present", member, now, secret)
            want = tool.URL.format(member=member, code=tool.login_code(secret, member, now))
            url_i, title_i = ei.opened
            url_a, title_a = ea.opened
            code = re.search(r"c=([0-9a-f]{32})$", url_i).group(1)
            srv = server.login_code(secret.hex(), member, now // server.LOGIN_PERIOD_S)
            fr = server.Friends()
            fr.secrets = {"k": secret.hex()}
            try:
                verdict = fr.check_login("k", member, code, "", now)
            except Exception as ex:          # noqa
                verdict = f"check_login not run: {ex!r}"
            same = url_i.encode() == url_a.encode() == want.encode()
            print(f"  iOS url     {url_i!r}\n  Android url {url_a!r}\n  tool url    {want!r}")
            print(f"  titles iOS {title_i!r} Android {title_a!r}; server login_code {srv} "
                  f"{'==' if srv == code else '!='} code; check_login -> {verdict}")
            print(f"  byte-identical: {same}")
            ok &= same and title_i == title_a == tool.TITLE and srv == code and verdict == (True, "")
            ok &= ei.log[2] == ("fopen", os.path.join(dios, "prr_secret.dat"), "rb")
        # 2. no secret file
        ei, ea = case("no secret file", 12345678, T, None)
        ok &= ei.opened is None and ea.opened is None
        ok &= [x[0] for x in ei.log] == [x[0] for x in ea.log] == ["docdir", "snprintf", "fopen"]
        # 3. short / long secret files
        for n in (31, 33, 0):
            ei, ea = case("bad secret file", 12345678, T, bytes(n))
            ok &= ei.opened is None and ea.opened is None
            ok &= [x[0] for x in ei.log] == [x[0] for x in ea.log]
        # 4. member 1: nothing at all
        ei, ea = case("member 1", 1, T, secret)
        ok &= ei.opened is None and ea.opened is None and ei.log == [] and ea.log == []
    print("callee-saved x19..x29 and sp kept in every run (asserted)")
    print("ALL OK" if ok else "FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
