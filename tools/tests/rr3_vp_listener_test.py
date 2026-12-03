#!/usr/bin/env python3
"""Checks tools/mods/rr3_vp_listener.py (v1) on the develified library
(unicorn: `python3 -m pip install unicorn`):
- develified reads as develified, `contents()` gives '' and then
  'vp-listener'; `patch` changes only the one word; `--restore` gives back
  the develified library byte for byte; a wrong word is refused;
- the develified `cbz` at 0x9b494c goes to 0x9b4980, a `bl` to
  std::__throw_bad_function_call (0x9a078c); the patched one goes to
  0x9b495c (next listener);
- the add-VP routine 0x9b4848 runs in an emulator with the lib's own code
  (type 2, so the counters are not touched and only the listener loop
  runs) over a std::list of three listeners: non-empty, empty, non-empty:
  * develified: the first listener is called, then the empty one reaches
    the throw (the crash PhilouFox reported);
  * patched: both non-empty listeners are called, in order, each with its
    own std::function as x0, the empty one is skipped and the routine
    returns;
  * patched, every listener non-empty: same calls as develified would
    make (nothing else changes);
  * patched, empty list: returns at once, nothing called.
  Types 0 and 1 (the counters, with the game's singleton and mutex) take
  the same loop afterwards; they are not run here.
It does not show the debug menu's Add VP in game; only a test in game does
(docs/details/add-vp-details.md).

Usage: python3 tools/tests/rr3_vp_listener_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "mods"))
import rr3_vp_listener as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "mods", "rr3_vp_listener.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

MAP_END = 0x2000000
ADD_VP, THROW_SITE, THROW_FN, NEXT = 0x9B4848, 0x9B4980, 0x9A078C, 0x9B495C
STACK, DATA, RET, CALLEE = 0x10000000, 0x20000000, 0x30000000, 0x30001000
THIS = DATA
NODES = [DATA + 0x1000 * (i + 1) for i in range(3)]
FUNCS = [DATA + 0x8000 + 0x100 * i for i in range(3)]
VTABLE = DATA + 0x9000


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def cbz_target(w, site):
    assert w & 0xFF000000 == 0xB4000000, hex(w)          # cbz x
    imm = (w >> 5) & 0x7FFFF
    return site + ((imm - (1 << 19) if imm >> 18 else imm) << 2)


def emulate(lib, listeners):
    """Run 0x9b4848(THIS, 500, 2) with a std::list of listeners (True =
    non-empty std::function, False = empty). Returns ('ret' | 'throw',
    [x0 of every listener call])."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, MAP_END)
    mu.mem_write(0, bytes(lib))
    for m in (STACK, DATA, RET):
        mu.mem_map(m, 0x20000)
    # libc++ std::list at THIS+8: sentinel (prev, next, size); node: prev,
    # next, then the std::function (its __f_ pointer at node+0x30).
    head = THIS + 8
    chain = NODES[:len(listeners)]
    order = [head] + chain + [head]
    for i, n in enumerate(chain):
        mu.mem_write(n, struct.pack("<QQ", order[i], order[i + 2]))
        mu.mem_write(n + 0x30, struct.pack("<Q", FUNCS[i] if listeners[i] else 0))
        mu.mem_write(FUNCS[i], struct.pack("<Q", VTABLE))
    mu.mem_write(VTABLE + 0x30, struct.pack("<Q", CALLEE))  # operator() slot
    mu.mem_write(head, struct.pack("<QQQ", order[-2], order[1], len(listeners)))

    calls, end = [], []

    def hook(uc, addr, size, _):
        if addr == CALLEE:
            calls.append(uc.reg_read(R.UC_ARM64_REG_X0))
            uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_LR))
        elif addr == THROW_FN:
            end.append("throw")
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, hook)
    mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x10000)
    mu.reg_write(R.UC_ARM64_REG_X0, THIS)
    mu.reg_write(R.UC_ARM64_REG_X1, 500)
    mu.reg_write(R.UC_ARM64_REG_X2, 2)
    mu.reg_write(R.UC_ARM64_REG_LR, RET)
    mu.emu_start(ADD_VP, RET, count=5000)
    if not end:
        assert mu.reg_read(R.UC_ARM64_REG_PC) == RET, hex(mu.reg_read(R.UC_ARM64_REG_PC))
        end.append("ret")
    return end[0], calls


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, back, bad = (os.path.join(d, n) for n in ("develified.so", "vp.so", "back.so", "bad.so"))
open(src, "wb").write(develified)

# --- tool behaviour ---
assert T.contents(bytearray(develified)) == ""
assert "develified" in run("check", src).stdout
run("patch", src, out)
p = open(out, "rb").read()
assert len(p) == len(develified)
assert {i & ~3 for i in range(len(p)) if develified[i] != p[i]} == {s for s, _, _ in T.SITES}
assert T.contents(bytearray(p)) == "vp-listener"
assert "patched v1" in run("check", out).stdout
run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified
wrong = bytearray(develified)
struct.pack_into("<I", wrong, T.SITES[0][0], 0xD503201F)
open(bad, "wb").write(wrong)
run("check", bad, ok=False)
run("patch", bad, back, ok=False)
assert T.contents(wrong) is None

# --- the branch targets ---
site, old, new = T.SITES[0]
assert cbz_target(old, site) == THROW_SITE and cbz_target(new, site) == NEXT
w = struct.unpack_from("<I", develified, THROW_SITE)[0]
assert w >> 26 == 0x25 and THROW_SITE + (((w & 0x3FFFFFF) - (1 << 26)) << 2) == THROW_FN

# --- emulator ---
end, calls = emulate(develified, [True, False, True])
assert end == "throw" and calls == [FUNCS[0]], (end, calls)

end, calls = emulate(p, [True, False, True])
assert end == "ret" and calls == [FUNCS[0], FUNCS[2]], (end, calls)

assert emulate(p, [True, True, True]) == emulate(develified, [True, True, True]) == ("ret", FUNCS[:3])
assert emulate(p, []) == ("ret", [])

print("rr3_vp_listener_test: ok")
