#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_browser_links.py (browser-rr3 v1, the iOS port
of tools/rr3_browser_links.py v1) on a synthetic file, and runs its cave
code (rr3_ios_browser_links.s, linked for 0x102b52e00) inside the game's
own cc::WebBrowserManager::LoadShouldStartCallback in an arm64 emulator
(unicorn). No game file needed: the game's words the run needs are written
below (read from the i00 file; with RR3_IOS_EXE=<i00 RealRacing3> set, the
test also checks them against that file).

- synthetic file: original reads as original, contents() '' and
  'browser-rr3@v1'; patch twice = same bytes; --restore = original byte
  for byte; a file with the site or the cave changed is refused;
- emulator: the function from its entry 0x101709d8c (prologue, hook check
  at this+0x40), the patched site 0x101709dc4, the cave, and its
  return-false epilogue 0x10170a0bc, with a fake browser (close slot at
  vtable +0x50) and the parser 0x100144888, manager getter 0x100074d44,
  dispatcher 0x1007c0e6c and operator delete 0x102270f08 stubbed:
  - rr3:// links (short and long iOS libc++ strings): parser gets the URL
    and two empty strings, the dispatcher the manager, those two strings
    (as the parser left them) and 0; exactly the long strings the parser
    made are freed; close is called once with the browser; return 0; sp
    and every callee-saved register as on entry;
  - manager 0 (no game): no dispatch, strings freed, browser closed, 0;
  - https://, close://, externalbrowser://, "", "rr3:/", "rr3:x//",
    "rr3//x", "RR3://x", "rr3:/x/", a long https URL: reach 0x101709dc8
    with x8 = 0x1032eb000 and the same x19..x29, sp as the original code
    there; no stub called;
  - a hook at this+0x40 that says no: return 0 before the site, no stub
    called (as unpatched); a hook that says yes: the rr3:// link is
    taken.
It does not show the dispatcher opens the invite popup from the browser
(the debug menu's Enter Deep Link makes the same calls) or that the
WebView's thread is safe for it: not tested on an iPhone (#492).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_browser_links_test.py (needs unicorn)
"""
import os
import struct
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_browser_links as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

FUNC, SITE, BACK, TAIL = 0x101709D8C, 0x101709DC4, 0x101709DC8, 0x10170A0BC
PAGE = 0x1032EB000
# i00 0x101709d8c..0x101709dc8: sub sp,#0x90 ; stp x22,x21 ; stp x20,x19 ; stp x29,x30 ;
# add x29 ; mov x19,x2 ; mov x20,x0 ; ldr x0,[x0,#0x40] ; cbz x0 ; ldr x8,[x0] ;
# ldr x8,[x8,#0x30] ; mov x1,x19 ; blr x8 ; cbz w0,0x10170a0c0 ; adrp x8,0x1032eb000 (the site)
HEAD = bytes.fromhex("ff4302d1f65706a9f44f07a9fd7b08a9fd030291f30302aaf40300aa002040f9"
                     "c00000b4080040f9081940f9e10313aa00013fd60018003408df00d0")
# i00 0x10170a0bc..0x10170a0d4: mov w0,#0 ; ldp x29,x30 ; ldp x20,x19 ; ldp x22,x21 ; add sp ; ret
EPI = bytes.fromhex("00008052fd7b48a9f44f47a9f65746a9ff430291c0035fd6")
assert HEAD[-4:] == T.SITE_ORIG
STUBS = dict(PARSE=0x100144888, MAIN_MENU=0x100074D44, DISPATCH=0x1007C0E6C, OP_DELETE=0x102270F08)
BY = {v: k for k, v in STUBS.items()}
STACK, HEAP, OBJ = 0x10000000, 0x20000000, 0x30000000
BROWSER, VTABLE, URL, MGR, HOOKOBJ, HOOKVT = OBJ, OBJ + 0x100, OBJ + 0x200, OBJ + 0x300, OBJ + 0x400, OBJ + 0x500
CLOSE, HOOKFN, DONE = 0x40000000, 0x40000010, 0x40000100
CALLEE = list(range(19, 30))


def reg(n):
    return getattr(R, f"UC_ARM64_REG_X{n}")


def put_string(mu, at, s, heap_at):
    """An iOS libc++ std::string: short (<= 22 bytes) inline, else long at heap_at."""
    b = s.encode()
    if len(b) <= 22:
        mu.mem_write(at, b + bytes(23 - len(b)) + bytes([len(b)]))
    else:
        mu.mem_write(heap_at, b + b"\0")
        mu.mem_write(at, struct.pack("<QQQ", heap_at, len(b), ((len(b) + 16) & ~15) | (1 << 63)))


def get_string(mu, at):
    if mu.mem_read(at + 0x17, 1)[0] & 0x80:
        data, size = struct.unpack("<QQ", bytes(mu.mem_read(at, 16)))
        return bytes(mu.mem_read(data, size)).decode(), data
    return bytes(mu.mem_read(at, mu.mem_read(at + 0x17, 1)[0])).decode(), None


def run(url, patched=True, mgr=MGR, hook=None, stop=DONE):
    """Run the function on `url` until `stop` (its return, or 0x101709dc8);
    returns (end pc, calls, regs on entry, regs at end, mu)."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for page in sorted({a & ~0xFFF for a in [FUNC, TAIL, T.CAVE, *STUBS.values()]}):
        mu.mem_map(page, 0x1000)
    mu.mem_write(FUNC, HEAD[:-4] + (T.SITE_V1 if patched else T.SITE_ORIG))
    mu.mem_write(TAIL, EPI)
    if patched:
        mu.mem_write(T.CAVE, T.CODE_V1)
    for a in STUBS.values():
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))              # ret
    for m in (STACK, HEAP, OBJ):
        mu.mem_map(m, 0x10000)
    mu.mem_map(CLOSE & ~0xFFF, 0x1000)
    for a in (CLOSE, HOOKFN, DONE):
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
    mu.mem_write(BROWSER, struct.pack("<Q", VTABLE))
    mu.mem_write(VTABLE + 0x50, struct.pack("<Q", CLOSE))
    if hook is not None:                                           # std::function __f_ at this+0x40
        mu.mem_write(BROWSER + 0x40, struct.pack("<Q", HOOKOBJ))
        mu.mem_write(HOOKOBJ, struct.pack("<Q", HOOKVT))
        mu.mem_write(HOOKVT + 0x30, struct.pack("<Q", HOOKFN))
    put_string(mu, URL, url, HEAP + 0x8000)
    sp = STACK + 0x8000
    mu.mem_write(sp - 0x100, b"\xa5" * 0x100)                      # junk in the caller's frame area
    mu.reg_write(R.UC_ARM64_REG_SP, sp)
    for i in CALLEE:
        mu.reg_write(reg(i), 0x1111_0000 + i)
    mu.reg_write(reg(0), BROWSER)
    mu.reg_write(reg(1), 7)
    mu.reg_write(reg(2), URL)
    mu.reg_write(R.UC_ARM64_REG_LR, DONE)
    before = {i: mu.reg_read(reg(i)) for i in CALLEE} | {"sp": sp}
    calls, heap = [], [HEAP + 0x1000]

    def h(mu, addr, size, _):
        x = [mu.reg_read(reg(i)) for i in range(4)]
        n = BY.get(addr)
        if addr == CLOSE:
            calls.append(("CLOSE", x[0]))
        elif addr == HOOKFN:
            assert x[0] == HOOKOBJ and x[1] == URL
            calls.append(("HOOK",))
            mu.reg_write(reg(0), 1 if hook else 0)
        elif n == "PARSE":
            assert x[0] == URL
            assert get_string(mu, x[1])[0] == "" and get_string(mu, x[2])[0] == "", "strings not empty"
            assert x[2] == x[1] + 24
            s = get_string(mu, URL)[0]
            rest = s[len("rr3://"):]
            cmd, _, params = rest.partition("/")
            put_string(mu, x[1], cmd, heap[0])
            put_string(mu, x[2], params, heap[0] + 0x400)
            heap[0] += 0x800
            calls.append(("PARSE", x[1], x[2], cmd, params))
        elif n == "MAIN_MENU":
            calls.append(("MAIN_MENU",))
            mu.reg_write(reg(0), mgr)
        elif n == "DISPATCH":
            calls.append(("DISPATCH", x[0], x[1], x[2], x[3] & 0xFFFFFFFF,
                          get_string(mu, x[1])[0], get_string(mu, x[2])[0]))
        elif n == "OP_DELETE":
            calls.append(("DELETE", x[0]))

    mu.hook_add(UC_HOOK_CODE, h)
    mu.emu_start(FUNC, stop, count=500)
    pc = mu.reg_read(R.UC_ARM64_REG_PC)
    after = {i: mu.reg_read(reg(i)) for i in CALLEE} | {"sp": mu.reg_read(R.UC_ARM64_REG_SP)}
    return pc, calls, before, after, mu


def check_rr3(url, mgr=MGR, hook=None):
    pc, calls, before, after, mu = run(url, mgr=mgr, hook=hook)
    assert pc == DONE, (url, hex(pc))
    assert mu.reg_read(reg(0)) & 0xFFFFFFFF == 0, (url, "return value")
    assert before == after, (url, "callee-saved registers / sp")
    if hook is not None:
        assert calls[0] == ("HOOK",), calls
        calls = calls[1:]
    p = calls[0]
    assert p[0] == "PARSE" and p[1] == before["sp"] - 0x90, (url, p)
    cmd_at, par_at, cmd, params = p[1:]
    cmd_s, cmd_heap = get_string(mu, cmd_at)
    par_s, par_heap = get_string(mu, par_at)
    assert (cmd_s, par_s) == (cmd, params)
    want = [p, ("MAIN_MENU",)]
    if mgr:
        want.append(("DISPATCH", mgr, cmd_at, par_at, 0, cmd, params))
    want += [("DELETE", a) for a in (cmd_heap, par_heap) if a is not None]
    want.append(("CLOSE", BROWSER))
    assert calls == want, (url, calls, want)
    return cmd_heap, par_heap


def check_other(url):
    pc, calls, before, after, mu = run(url, True, stop=BACK)
    pc0, calls0, before0, after0, mu0 = run(url, False, stop=BACK)
    assert pc == pc0 == BACK, (url, hex(pc), hex(pc0))
    assert calls == calls0 == [], (url, calls, calls0)
    assert mu.reg_read(reg(8)) == mu0.reg_read(reg(8)) == PAGE, (url, hex(mu.reg_read(reg(8))))
    assert after == after0, (url, "registers differ from the original code")
    for i in (19, 20):
        assert mu.reg_read(reg(i)) == mu0.reg_read(reg(i))
    # the caller's frame bytes the original code may rely on: untouched
    sp = after["sp"]
    assert bytes(mu.mem_read(sp, 0x90)) == bytes(mu0.mem_read(sp, 0x90)), url


def synthetic():
    d = u.round_trip(T, u.args(), "browser-rr3@v1")
    orig = bytes(d)
    c.patch(T, d, list(T.PARTS), u.args())
    changed = [i for i in range(len(d)) if d[i] != orig[i]]
    lo, hi = c.off(T.CAVE), c.off(T.CAVE) + len(T.CODE_V1)
    assert all(c.off(T.SITE) <= i < c.off(T.SITE) + 4 or lo <= i < hi for i in changed)
    assert c.get(d, T.SITE, 4) == T.SITE_V1 and c.get(d, T.CAVE, len(T.CODE_V1)) == T.CODE_V1
    u.foreign(T)
    d = c.fake([T])
    c.put(d, T.CAVE + 0x40, b"\x01")                               # something else in the cave
    assert T.contents(d) is None
    u.refuses(lambda: c.patch(T, d, list(T.PARTS), u.args()), "patch over a used cave")


def real_bytes():
    exe = os.environ.get("RR3_IOS_EXE")
    if not exe:
        return "skipped (set RR3_IOS_EXE to the i00 RealRacing3)"
    d = open(exe, "rb").read()
    assert d[c.off(FUNC):c.off(FUNC) + len(HEAD)] == HEAD
    assert d[c.off(TAIL):c.off(TAIL) + len(EPI)] == EPI
    assert d[c.off(T.CAVE):c.off(T.CAVE_END)] == bytes(T.CAVE_END - T.CAVE)
    return "checked against " + os.path.basename(exe)


def main():
    synthetic()
    for url in ("rr3://MultiplayerInvite/abc",                     # short cmd, short params
                "rr3://MultiplayerInvite/" + "x" * 40,             # long params
                "rr3://AVeryLongCommandNameHere/p",                # long cmd
                "rr3://", "rr3://x"):
        check_rr3(url)
    check_rr3("rr3://MultiplayerInvite/abc", mgr=0)
    check_rr3("rr3://MultiplayerInvite/abc", hook=True)
    pc, calls, before, after, mu = run("rr3://MultiplayerInvite/abc", hook=False)
    assert pc == DONE and calls == [("HOOK",)] and before == after and mu.reg_read(reg(0)) & 0xFFFFFFFF == 0
    for url in ("https://example.com/", "close://", "externalbrowser://example.com", "", "rr3:/",
                "rr3:x//", "rr3//x", "RR3://x", "rr3:/x/", "https://example.com/" + "a" * 60):
        check_other(url)
    print("real bytes:", real_bytes())
    print("rr3_ios_browser_links_test: all checks passed")


if __name__ == "__main__":
    main()
