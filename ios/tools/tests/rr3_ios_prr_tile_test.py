#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_prr_tile.py v1.0 (`prr-tile@v1`, issue #1141):
synthetic round-trip, the NFS tile's layout hook and tap handler run in an
arm64 emulator on i00's own code (embedded below), and every other iOS tool
patched with its defaults (no byte shared). `--url` (#1366): the default
bytes pinned by sha256, another URL at the 27-character limit (round trip,
`prr-tile@v1 url=URL`, opened by the emulated tap), 28 and bad URLs refused.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_prr_tile_test.py
     RR3_IOS_I00=/path/to/i00 python3 ios/tools/tests/rr3_ios_prr_tile_test.py   (also re-reads the
     embedded code from i00)
Needs unicorn (python3 -m pip install unicorn).
"""
import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ios_test_util as u  # noqa: E402
import rr3_ios_prr_tile as T  # noqa: E402

# i00 0x100b4af30..0x100b4b1cc: the layout hook (vtable +0x1d0's twin, 0x100b4af30..0x100b4afa0),
# a `ret` (0x100b4afa0) and the tap handler 0x100b4afa4..0x100b4b1cc.
CODE_AT = 0x100B4AF30
CODE = bytes.fromhex(
    "f44fbea9fd7b01a9fd430091f30300aa080040f9081940f9c1d5009021ac1091020080520300805200013fd6602601f9"
    "283801f008813991080140f900e11191211480525841f09760420939c0000034602641f901008052fd7b41a9f44fc2a8"
    "63d7e617fd7b41a9f44fc2a8c0035fd6c0035fd6221100b4ff4304d1fa670ca9f85f0da9f6570ea9f44f0fa9fd7b10a9"
    "fd030491f40301aaf30300aaa10301d021001091a80301b008c10e91e00302aae20308aa2300809207985c949f060071"
    "010e0054e00d00b4083440b9a9678a528922ad721f01096b410d005468424939e80c0037363801d0d6823991d40240f9"
    "98028052f81f0239992e8d52992eaf72f98300b928d30090086106910001c03de003803de01f803dff130239a08301d1"
    "e1c30191420680524602d597e81fc2396800f836e03b40f9a8975c9437008052b7831bb8e8c3019180e21191a18301d1"
    "42008052630080521440f097ec35fd97f40300aab5035af80000039116662f94e00314aae10315aa327cd39780020391"
    "13662f94d8c1f297f40300aa006b80529b975c94f50300aaf81f0239f98300b9e003c03de01f803dff130239e0630091"
    "e1c30191420680522202d597e81fc2396800f836e03b40f984975c94f73300b9e0e30091e163009162008052dc65d797"
    "e1e30091e00315aa1667da97e00314aae10315aaf0c1f297880001f008c1249108410091e81f00f9c135fd97f40300aa"
    "f52740f900000391eb652f94e00314aae10315aa077cd39780020391e8652f94b735fd97f40300aaf50f40f900000391"
    "e1652f94e00314aae10315aafd7bd39780020391de652f94c80240f900e111912114805222008052aa40f09777420939"
    "602641f901008052ddd6e697df63da97fd7b50a9f44f4fa9f6574ea9f85f4da9fa674ca9ff430491c0035fd6")
assert len(CODE) == 0x100B4B1CC - CODE_AT
LAYOUT, HANDLER, RET_HANDLER = 0x100B4AF30, 0x100B4AFA4, 0x100B4B1C8
DYNCAST = 0x102271004                  # __dynamic_cast (the event's widget)
TIP = 0x10075B4D4                      # tip 161 set?
SETVISIBLE = 0x100500D1C               # widget SetVisible(w1)
GAME = 0x103251E60                     # game object pointer
BUTTON = 0x6914533D
EVENT, OBJ, TAG, GAMEOBJ, CHILD_VT = 0x20000, 0x30000, 0x40000, 0x50000, 0x60000
RET, STACK = 0x70000, 0x90000


def emu(obj_tapped, tip=0, button=BUTTON):
    """An emulator with i00's code, the tile object and stubs; returns it, the call log and register ids."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_SP,
                                     UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_X19, UC_ARM64_REG_X29)
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0x1001E4000, 0x1000)
    mu.mem_map(0x100500000, 0x1000)
    mu.mem_map(0x10075B000, 0x1000)
    mu.mem_map(0x100B4A000, 0x2000)
    mu.mem_map(0x10170A000, 0x1000)
    mu.mem_map(0x102271000, 0x1000)
    mu.mem_map(0x1025AF000, 0x1000)
    mu.mem_map(0x103251000, 0x1000)
    for a in (EVENT, OBJ, TAG, GAMEOBJ, CHILD_VT, RET):
        mu.mem_map(a, 0x1000)
    mu.mem_map(STACK - 0x8000, 0x8000)
    mu.mem_write(CODE_AT, CODE)
    mu.mem_write(GAME, struct.pack("<Q", GAMEOBJ))
    mu.mem_write(OBJ, struct.pack("<Q", CHILD_VT))                 # vtable; +0x30: find child
    mu.mem_write(CHILD_VT + 0x30, struct.pack("<Q", 0x100500800))  # a stub returning the tag
    mu.mem_write(OBJ + 0x248, struct.pack("<Q", TAG))
    mu.mem_write(OBJ + 0x250, bytes([obj_tapped]))
    mu.mem_write(EVENT + 0x34, struct.pack("<I", button))
    calls, ext = [], []

    def stub(uc, ret_x0=None):
        if ret_x0 is not None:
            uc.reg_write(UC_ARM64_REG_X0, ret_x0)
        uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))

    def hook(uc, addr, size, ud):
        if addr == RET:
            uc.emu_stop()
        elif addr == 0x100500800:
            calls.append("find-child")
            stub(uc, TAG)
        elif addr == TIP:
            calls.append("tip")
            stub(uc, tip)
        elif addr == SETVISIBLE:
            calls.append(("setvisible", uc.reg_read(UC_ARM64_REG_X0), uc.reg_read(UC_ARM64_REG_X1) & 0xFFFFFFFF))
            stub(uc)
        elif addr == DYNCAST:
            calls.append("dyncast")
            stub(uc, EVENT)
        elif addr == T.EXT:
            x0 = uc.reg_read(UC_ARM64_REG_X0)
            ptr, size, cap = struct.unpack("<QQQ", uc.mem_read(x0, 24))
            ext.append((bytes(uc.mem_read(ptr, size + 1)), cap))
            calls.append("ext")
            stub(uc)
        elif addr == T.STORE:
            calls.append("store")
            stub(uc)
        elif 0x100B4B014 <= addr < 0x100B4B1AC and not (T.STUB <= addr < T.STUB + 64):
            calls.append("reward")                    # the first-tap reward block
            uc.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    return mu, calls, ext, (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_SP,
                            UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_X19, UC_ARM64_REG_X29)


def run(patched, entry, obj_tapped=0, tip=0, button=BUTTON, ev_type=1, url=T.URL):
    """Run the layout hook or the handler (event type ev_type); returns the calls, the URLs opened, ok."""
    mu, calls, ext, (X0, X1, X2, SP, LR, PC, X19, X29) = emu(obj_tapped, tip, button)
    if patched:
        for a, _o, n in T.sites(url):
            mu.mem_write(a, n)
    mu.reg_write(X0, OBJ)
    mu.reg_write(X19, 0x1919)
    mu.reg_write(X29, 0x2929)
    if entry == HANDLER:
        mu.reg_write(X1, ev_type)
        mu.reg_write(X2, 0x12345)                     # the widget (non-null)
    mu.reg_write(SP, STACK)
    mu.reg_write(LR, RET)
    mu.emu_start(entry, 0, count=2000)
    end = mu.reg_read(PC)
    regs_ok = mu.reg_read(SP) == STACK and mu.reg_read(X19) == 0x1919 and mu.reg_read(X29) == 0x2929
    return calls, ext, end == RET and regs_ok


def emu_test():
    url = T.URL.encode()
    # the layout hook: i00 hides the ribbon only when tip 161 is set; v1 always
    for tip in (0, 1):
        calls, _ext, ok = run(False, LAYOUT, tip=tip)
        assert ok and calls == ["find-child", "tip"] + ([("setvisible", TAG, 0)] if tip else []), (tip, calls)
        calls, _ext, ok = run(True, LAYOUT, tip=tip)
        assert ok and calls == ["find-child", "tip", ("setvisible", TAG, 0)], (tip, calls)
    # the tap: i00 runs the reward once, then the App Store; v1 opens our site, every tap
    calls, _ext, _ok = run(False, HANDLER, obj_tapped=0)
    assert calls == ["dyncast", "reward"], calls
    calls, ext, ok = run(False, HANDLER, obj_tapped=1)
    assert ok and calls == ["dyncast", "store"] and ext == [], calls
    for tapped in (0, 1):
        calls, ext, ok = run(True, HANDLER, obj_tapped=tapped)
        assert ok and calls == ["dyncast", "ext"], (tapped, calls)
        assert ext == [(url + b"\0", 0x20 | 1 << 63)], ext
    # --url (#1366): another site, at the limit
    for other in (OTHER, "http://x.io"):
        calls, ext, ok = run(True, HANDLER, obj_tapped=1, url=other)
        assert ok and calls == ["dyncast", "ext"] and ext == [(other.encode() + b"\0", 0x20 | 1 << 63)], ext
    # other buttons and event types: nothing, as in i00
    for patched in (False, True):
        for button, ev_type in ((BUTTON + 1, 1), (BUTTON, 2)):
            calls, ext, ok = run(patched, HANDLER, button=button, ev_type=ev_type)
            assert ok and calls == ["dyncast"] and ext == [], (patched, button, ev_type, calls)
    print("  emulator (i00's code): ribbon always hidden; every tap opens", T.URL, "(no reward, no App Store);"
          " other buttons untouched")


DEFAULT_SHA256 = "97ed716e467dce3f8ef9a30890920afdd9c2e83a48ba77ea56a5286ddea9c8e1"   # v1.0's bytes
OTHER = "https://rr3.example.org/abc"  # 27 characters: the limit


def url_test():
    assert len(OTHER) == T.URL_MAX == 27
    assert u.default_sha256(T, u.args()) == DEFAULT_SHA256, "default bytes changed"
    assert u.default_sha256(T, u.args(url=T.URL)) == DEFAULT_SHA256
    d = u.round_trip(T, u.args(url=OTHER), f"prr-tile@v1 url={OTHER}")
    u.c.patch(T, d, list(T.PARTS), u.args(url=OTHER))
    assert T.url_of(d) == OTHER and T.PARTS["prr-tile"].state(d) == ("patched", f"@v1 url={OTHER}")
    u.c.patch(T, d, list(T.PARTS), u.args())                     # back to the default over it
    assert T.contents(d) == "prr-tile@v1" and T.url_of(d) == T.URL
    for bad in (OTHER + "x", "https://", "https:///x", "ftp://a.b", "https://a b"):
        u.refuses(lambda: u.c.patch(T, d, list(T.PARTS), u.args(url=bad)), bad)
    assert T.contents(d) == "prr-tile@v1"                         # nothing written on a refusal
    bad = bytearray(d)
    u.c.patch(T, bad, list(T.PARTS), u.args(url=OTHER))
    u.c.put(bad, T.STUB + 4, struct.pack("<I", 0xD280000A | 26 << 5))   # length word off by one
    assert T.contents(bad) is None
    print(f"  --url: default bytes pinned; {OTHER} (27, the limit) round trip; 28 and bad URLs refused")


def synthetic():
    d = u.round_trip(T, u.args(), "prr-tile@v1")
    orig = bytes(d)
    u.c.patch(T, d, list(T.PARTS), u.args())
    changed = [i for i in range(len(d)) if d[i] != orig[i]]
    assert changed and all(any(u.c.off(a) <= i < u.c.off(a) + len(o) for a, o, _ in T.SITES) for i in changed)
    assert T.contents(d) == "prr-tile@v1" and T.REQUIRES == []
    u.foreign(T)
    for a, o, _n in T.SITES:                           # the originals are i00's (embedded code)
        assert CODE[a - CODE_AT:a - CODE_AT + len(o)] == o, hex(a)
    exe = os.environ.get("RR3_IOS_I00")
    if exe:
        e = bytearray(open(exe, "rb").read())
        assert u.c.get(e, CODE_AT, len(CODE)) == CODE
        assert u.c.get(e, 0x10257B7F6, 72).startswith(b"https://apps.apple.com/in/app/need-for-speed-no-limits")
        return "embedded code re-read from i00"
    return "RR3_IOS_I00 not set: embedded code not re-read"


EXTRA = {                                   # options some tools need (as in ios/tools/README.md)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "12", "--trim-version", "17"],
}


def overlap_test():
    """Every other iOS tool patched with its defaults (i15-shaped, trim v17): our bytes stay ours."""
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
    assert before["debug-menu"].endswith("trim@v17+nophysfix+nowin+noplayerai"), before["debug-menu"]
    u.c.patch(T, d, list(T.PARTS), u.args())
    assert u.c.contents(T, d) == "prr-tile@v1"
    assert {t.NAME: u.c.contents(t, d) for t in others} == before
    u.c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert {t.NAME: u.c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools"
          + (f"; not patched here: {', '.join(skipped)}" if skipped else ""))


def main():
    print("  synthetic:", synthetic())
    url_test()
    emu_test()
    overlap_test()
    print("rr3_ios_prr_tile_test: OK")


if __name__ == "__main__":
    main()
