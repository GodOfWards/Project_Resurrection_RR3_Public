#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_rrtv_link.py v1.1 (the iOS port of
tools/rr3_rrtv_link.py v2, `rrtv-link@v2`, issues #918, #888; `--version 1`
= `rrtv-link@v1`) on a synthetic file, then runs the game's own code at
the site in an arm64 emulator (unicorn), with the original words (read
from the i00 file, written below) and with each version. No game file
needed.

- the tool: i00 bytes read as original; patching gives 'rrtv-link@v2'
  (`--version 1`: 'rrtv-link@v1'); patching again is fine; v1 and v2
  replace each other; --restore gives the original bytes back; a file
  with a site overwritten is refused; the hook reaches the cave; the cave
  is inside the tool's slot; the embedded code of both versions is what
  the asm file builds (v1 from its commented block; when llvm-mc, ld.lld
  and llvm-objcopy are installed); no byte is shared with another iOS
  tool (every tool of rr3_ios_build.TOOLS patched with its defaults on
  one synthetic file, then this tool's v2 and v1);
- emulator: the helper's type check 0x1001b956c..0x1001b9578 (Android
  0xa649f4..) with a made-up helper object (type at +0x30, string 2 at
  +0x58 = x20, an Apple libc++ string: short, long or empty), 3 types x 4
  strings x i00 / patched:
  - types 0 and 1 (videos) reach the video path 0x1001b9578 in both;
  - type 2 (content) reaches "return 1" 0x1001b960c in all; i00 never
    opens anything; v1 calls cc::LaunchExternalBrowser 0x10170a87c once
    with x0 = string 2 when it is not empty (short and long form, a
    22-character short one and a 23-character long one), never when
    empty (short or long with size 0); v2 does the same for web links,
    but an rr3:// string 2 (short or long) is parsed (0x100144888 with
    x0 = string 2, x1/x2 = two empty strings on the stack) and dispatched
    (0x1007c0e6c with x0 = the MainMenuManager from 0x100074d44, the same
    x1/x2, w3 = 0), never opened; no dispatch when the manager is 0; the
    strings the parser made long are freed (operator delete with their
    data pointers), short ones are not; "rr3:/x", "rr3:" and "http://"
    are web links;
  - x19..x29, x30 and sp kept.
It does not open a browser or a popup; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_rrtv_link_test.py (needs unicorn)
"""
import argparse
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
import ios_test_util as u  # noqa: E402
import rr3_ios_rrtv_link as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_rrtv_link.s")
START = 0x1001B956C
GAME_CODE = bytes.fromhex("683240b91f090071c0040054")    # ldr w8,[x19,#0x30]; cmp w8,#2; b.eq DONE
assert GAME_CODE[T.SITE - START:T.SITE - START + 4] == T.SITES[0][1]
OBJ, HEAP, STK = 0x20000000, 0x20100000, 0x20200000
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731


def string(mu, at, text, long_form):
    if long_form:
        mu.mem_write(HEAP, text + b"\0")
        mu.mem_write(at, struct.pack("<QQQ", HEAP, len(text), (1 << 63) | 0x40))
    else:
        assert len(text) <= 22
        mu.mem_write(at, text + bytes(23 - len(text)) + bytes([len(text)]))


PARSED_CMD, PARSED_PARAMS = 0x20300000, 0x20300100     # heap blocks the fake parser "allocates"


def run(version, typ, text, long_form, long_parse=False, mgr=0x20400000):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    stubs = (T.EXT, T.PARSE_LINK, T.MAIN_MENU, T.DISPATCH, T.OP_DELETE)
    for p in sorted({START & ~0xFFFF, T.CAVE & ~0xFFFF} | {a & ~0xFFFF for a in stubs}):
        mu.mem_map(p, 0x10000)
    for base in (OBJ, HEAP, STK):
        mu.mem_map(base, 0x10000)
    mu.mem_write(START, GAME_CODE)
    if version:
        for a, w in T.image(version).items():
            mu.mem_write(a, w)
    mu.mem_write(OBJ + 0x30, struct.pack("<I", typ))
    string(mu, OBJ + 0x58, text, long_form)
    sp = STK + 0x8000
    mu.reg_write(A.UC_ARM64_REG_SP, sp)
    for i in range(19, 31):
        mu.reg_write(X(i), 0x5A5A0000 + i)
    mu.reg_write(X(19), OBJ)
    mu.reg_write(X(20), OBJ + 0x58)
    got = {"ext": [], "parse": [], "dispatch": [], "free": []}

    def ret(m):
        for i in range(1, 19):
            m.reg_write(X(i), 0xBAD00000 + i)
        m.reg_write(A.UC_ARM64_REG_PC, m.reg_read(X(30)))

    def hook(m, addr, size, _):
        if addr == T.EXT:
            got["ext"].append(m.reg_read(X(0)))
            ret(m)
        elif addr == T.PARSE_LINK:
            x1, x2 = m.reg_read(X(1)), m.reg_read(X(2))
            assert m.mem_read(x1, 24) == bytes(24) and m.mem_read(x2, 24) == bytes(24), "strings not empty"
            got["parse"].append((m.reg_read(X(0)), x1 - m.reg_read(A.UC_ARM64_REG_SP), x2 - x1))
            if long_parse:          # the parser made both strings long
                m.mem_write(x1, struct.pack("<QQQ", PARSED_CMD, 17, (1 << 63) | 0x20))
                m.mem_write(x2, struct.pack("<QQQ", PARSED_PARAMS, 30, (1 << 63) | 0x20))
            else:
                m.mem_write(x1, b"multiplayerinvite"[:6] + bytes(17) + b"\x06")
                m.mem_write(x2, b"abc" + bytes(20) + b"\x03")
            ret(m)
        elif addr == T.MAIN_MENU:
            ret(m)
            m.reg_write(X(0), mgr)
        elif addr == T.DISPATCH:
            got["dispatch"].append((m.reg_read(X(0)), m.reg_read(X(1)), m.reg_read(X(2)),
                                    m.reg_read(X(3)) & 0xFFFFFFFF))
            ret(m)
        elif addr == T.OP_DELETE:
            got["free"].append(m.reg_read(X(0)))
            ret(m)
        elif addr in (T.VIDEO, T.DONE):
            got.update(end=addr, sp=m.reg_read(A.UC_ARM64_REG_SP),
                       regs=[m.reg_read(X(i)) for i in range(19, 30)])
            m.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(START, 0, count=1000)
    assert got.get("end"), "neither path reached"
    assert got["sp"] == sp and got["regs"] == [OBJ, OBJ + 0x58] + [0x5A5A0000 + i for i in range(21, 30)], got
    if got["parse"]:
        p = got["parse"][0]
        assert p[0] == OBJ + 0x58 and p[2] == 24, p
    return got


def build(asm_text, defs, tools, tmp, name):
    src, o, e, bn = (os.path.join(tmp, name + x) for x in (".s", ".o", ".elf", ".bin"))
    open(src, "w").write(asm_text)
    subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", src, "-o", o], check=True)
    subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}"] + [f"--defsym={k}={v:#x}" for k, v in defs.items()]
                   + ["-e", "rrtv_link", "-o", e, o], check=True)
    subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
    return open(bn, "rb").read()


def tool_test():
    u.round_trip(T, u.args(), "rrtv-link@v2")
    u.round_trip(T, u.args(version=1), "rrtv-link@v1")
    u.foreign(T)
    d = u.c.fake([T])
    orig = bytes(d)
    for v1, v2 in ((1, 2), (2, 1)):
        u.c.patch(T, d, list(T.PARTS), u.args(version=v1))
        u.c.patch(T, d, list(T.PARTS), u.args(version=v2))
        assert u.c.contents(T, d) == f"rrtv-link@v{v2}"
    u.c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert bytes(d) == orig
    w = struct.unpack("<I", T.image(2)[T.SITE])[0]
    off = w & 0x3FFFFFF
    off -= (off & 0x2000000) << 1                           # signed 26-bit
    assert w >> 26 == 0x05 and T.SITE + 4 * off == T.CAVE and T.image(1)[T.SITE] == T.image(2)[T.SITE]
    assert T.CAVE == 0x102B52100 and T.CAVE + len(T.CODE_V2) <= T.CAVE_END == 0x102B52200
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        text = open(ASM).read()
        v2, _, v1 = text.partition("// v1 (")
        v1 = "\n".join(line[3:] if line.startswith("// ") else "" for line in v1.splitlines()
                       if line.startswith("//     ") or line.startswith("// rrtv_link:")
                       or line.startswith("// 1:") or line.startswith("// 2:"))
        defs = dict(EXT=T.EXT, VIDEO=T.VIDEO, DONE=T.DONE)
        with tempfile.TemporaryDirectory() as tmp:
            got1 = build(v1, defs, tools, tmp, "v1")
            got2 = build(v2, dict(defs, PARSE_LINK=T.PARSE_LINK, MAIN_MENU=T.MAIN_MENU,
                                  DISPATCH=T.DISPATCH, OP_DELETE=T.OP_DELETE), tools, tmp, "v2")
        assert got1 == T.CODE_V1, "asm v1 != embedded code"
        assert got2 == T.CODE_V2, "asm v2 != embedded code"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
    print("  tool: round trip (v2, v1), v1 <-> v2, foreign bytes refused, hook -> cave, asm = embedded code")


def emu_test():
    web = [(b"", False), (b"", True), (b"https://prr3.prrhost.n", False),   # 22: short
           (b"https://prr3.prrhost.ne", True), (b"https://site.example.org/news/1", True),
           (b"rr3:/x", False), (b"rr3:", False), (b"http://", False)]
    deep = [(b"rr3://multiplayerinvite", True), (b"rr3://garage/x", False), (b"rr3://", False)]
    for typ in (0, 1, 2):
        for text, long_form in web + deep:
            for version in (0, 1, 2):
                g = run(version, typ, text, long_form)
                assert g["end"] == (T.DONE if typ == 2 else T.VIDEO), (typ, text, version)
                content = typ == 2 and text and version
                is_deep = (text, long_form) in deep
                want_ext = [OBJ + 0x58] if content and (version == 1 or not is_deep) else []
                assert g["ext"] == want_ext, (typ, text, long_form, version, g["ext"])
                want_deep = bool(content and version == 2 and is_deep)
                assert bool(g["parse"]) == want_deep and len(g["dispatch"]) == int(want_deep), (text, version, g)
                if want_deep:
                    mgr, x1, x2, w3 = g["dispatch"][0]
                    assert mgr == 0x20400000 and x2 - x1 == 24 and w3 == 0, g["dispatch"]
                    assert g["free"] == []                   # short strings: nothing to free
    g = run(2, 2, b"rr3://multiplayerinvite", True, long_parse=True)
    assert len(g["dispatch"]) == 1 and g["free"] == [PARSED_CMD, PARSED_PARAMS], g
    g = run(2, 2, b"rr3://multiplayerinvite", True, long_parse=True, mgr=0)
    assert g["parse"] and g["dispatch"] == [] and g["ext"] == [] and g["free"] == [PARSED_CMD, PARSED_PARAMS], g
    print("  type check: videos as i00; content: web links open (v1, v2), rr3:// goes to the "
          "dispatcher (v2; none without a manager), strings freed; then returns 1")


EXTRA = {                                   # options some tools need (as in ios/tools/README.md)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "12", "--trim-version", "15"],
}


def overlap_test():
    """Every other iOS tool patched with its defaults: our bytes stay ours, theirs stay theirs."""
    sys.path.insert(0, os.path.join(HERE, "..", "mods"))
    import rr3_ios_build as B
    others = [t for t in B.TOOLS if t is not T]
    assert T in B.TOOLS
    d = u.c.fake(B.TOOLS)
    skipped = []
    for t in others:
        ap = argparse.ArgumentParser()
        if hasattr(t, "add_args"):
            t.add_args(ap)
        ap.add_argument("--parts", default=",".join(t.DEFAULT_PARTS))
        a = ap.parse_args(EXTRA.get(t.NAME, []))
        try:
            u.c.patch(t, d, a.parts.split(","), a)
        except SystemExit as e:
            skipped.append(f"{t.NAME} ({e})")
    before = {t.NAME: u.c.contents(t, d) for t in others}
    for v in (2, 1):
        u.c.patch(T, d, list(T.PARTS), u.args(version=v))
        assert u.c.contents(T, d) == f"rrtv-link@v{v}"
        assert {t.NAME: u.c.contents(t, d) for t in others} == before
    u.c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert {t.NAME: u.c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools"
          + (f"; not patched here: {', '.join(skipped)}" if skipped else ""))


def main():
    tool_test()
    emu_test()
    overlap_test()
    print("rr3_ios_rrtv_link_test: OK")


if __name__ == "__main__":
    main()
