#!/usr/bin/env python3
"""Checks tools/rr3_no_gplay.py (v5) on the develified library
(unicorn: `python3 -m pip install unicorn`):
- develified reads as develified, `contents()` gives '' and then
  'no-gplay=ui+keep+fblogin' (--version 4), 'no-gplay=ui+keep'
  (--version 3), 'no-gplay=ui' (--version 2),
  'no-gplay=ui+fblogout' (--version 1), and each part alone;
- v5 (#743) part update: the default (ui,keep,fblogin,update) is refused
  on a lib without update-link@v1 and nothing is written; on top of
  rr3_update_link.py v1 it changes only its words and gives
  'no-gplay=ui+keep+fblogin+update'; problems() names a lib whose
  update-link is taken back; the cave words match
  tools/asm/rr3_no_gplay_update.s (when llvm-mc and ld.lld are
  installed); in the emulator:
  - the row layout's Google Play call (0x1514e98) gives 1 without
    calling 0xcd77e0;
  - the refresh's Google Play block (0x15158c8) shows Sign in, hides
    Sign out, reaches 0x1515920 and leaves w20 as it was;
  - the setup hook (0x1514c00) stores the button at +0x2f8, finds child
    0x186dd, sets its text to "CHECK FOR UPDATES" and returns with
    x8 = [x19], x19 and sp unchanged;
  - the click case (0x1515fe4) opens https://site.example.org/update
    through 0x1cbc61c and goes on to the handler exit 0x1516394;
- `patch` changes only the words of the chosen parts; `--restore` gives
  back the develified library byte for byte; half of part `ui` is refused;
- the new `bl` at 0x15158b0 decodes to 0x10bd5f0 (Hide), the old to
  0x10bd3d8 (Show);
- part keep: the AchievementManager event handler (0x1d0a638 and its
  thunk 0x1d0a678) runs in an emulator with event 7 and event 6:
  develified calls the clear (vfunc +0x80) then tail-calls the save
  (vfunc +0x88) on event 7 only; patched calls nothing for either;
- part fblogin: the Settings social refresh runs in an emulator from the
  logged-in test (0x1515898) to 0x15158c8 and from the banner's Hide
  (0x15159e0) to 0x1515a7c, logged in and logged out: develified shows
  Login (+0x2e0) and the banner (with its label set) when logged out;
  patched hides Login and never shows the banner; logged in, both lists
  of Show/Hide calls are the same as develified (Logout +0x2e8 shown);
- 0xcd77e0 runs in an emulator with the Google Play setting field (+0xe4)
  at 1 and at 0: develified returns 1 / 0, patched returns 0 both times
  and reads no memory.
It does not show the Settings screen without the buttons; only a test in
game does (docs/details/no-gplay-details.md).

Usage: python3 tools/tests/rr3_no_gplay_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_no_gplay as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_MEM_READ, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_no_gplay.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")

FUNC, GOT = 0xCD77E0, 0x1F6D5D8
STACK, DATA, RET = 0x10000000, 0x20000000, 0x30000000
GLOBAL, APP, CFG = DATA, DATA + 0x100, DATA + 0x200


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def emulate(lib, enabled):
    """Run 0xcd77e0 until it returns. Returns (w0, data reads)."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(STACK, 0x10000)
    mu.mem_map(DATA, 0x20000)
    mu.mem_map(RET, 0x1000)
    mu.mem_write(GOT, struct.pack("<Q", GLOBAL))          # [GOT 0x1f6d5d8] -> global
    mu.mem_write(GLOBAL, struct.pack("<Q", APP))          # [global] -> app
    mu.mem_write(APP + 0x10500, struct.pack("<Q", CFG))   # [app+0x10500] -> settings
    mu.mem_write(CFG + 0xE4, struct.pack("<i", enabled))
    reads = []
    mu.hook_add(UC_HOOK_MEM_READ, lambda uc, acc, addr, size, val, _: reads.append(addr))
    mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x8000)
    mu.reg_write(R.UC_ARM64_REG_X0, 0x7777)
    mu.reg_write(R.UC_ARM64_REG_LR, RET)
    mu.emu_start(FUNC, RET)
    return mu.reg_read(R.UC_ARM64_REG_X0) & 0xFFFFFFFF, reads


CLEAR, SAVE = RET + 0x100, RET + 0x200    # stand-ins for vfunc +0x80, +0x88


def emulate_keep(lib, entry, event):
    """Run the event handler at `entry` with event `event`. Returns the list
    of stand-in vfuncs reached (each returns at once)."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(STACK, 0x10000)
    mu.mem_map(DATA, 0x20000)
    mu.mem_map(RET, 0x1000)
    for a in (CLEAR, SAVE):
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))   # ret
    obj, vt = DATA + 0x1000, DATA + 0x2000
    mu.mem_write(obj, struct.pack("<Q", vt))
    mu.mem_write(vt + 0x80, struct.pack("<QQ", CLEAR, SAVE))
    called = []
    mu.hook_add(UC_HOOK_CODE, lambda uc, addr, size, _: called.append(addr), begin=CLEAR, end=SAVE)
    mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x8000)
    mu.reg_write(R.UC_ARM64_REG_X0, obj if entry == 0x1D0A638 else obj + 8)   # thunk: listener base at +0x8
    mu.reg_write(R.UC_ARM64_REG_X1, event)
    mu.reg_write(R.UC_ARM64_REG_LR, RET)
    mu.emu_start(entry, RET)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STACK + 0x8000
    return called


def bl_target(word, at):
    assert word >> 26 == 0x25, hex(word)
    off = word & 0x3FFFFFF
    return at + ((off - (1 << 26) if off >> 25 else off) << 2)


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, out, back, bad, one = (os.path.join(d, n) for n in ("develified.so", "ng.so", "back.so", "bad.so", "one.so"))
open(src, "wb").write(develified)

assert T.contents(bytearray(develified)) == ""
assert "develified" in run("check", src).stdout

run("patch", src, out, "--version", "4")  # v4 default: ui, keep, fblogin
p = open(out, "rb").read()
assert len(p) == len(develified)
changed = {i & ~3 for i in range(len(p)) if develified[i] != p[i]}
assert changed == {s for n in ("ui", "keep", "fblogin") for s, _, _ in T.PARTS[n]}, sorted(map(hex, changed))
assert T.contents(bytearray(p)) == "no-gplay=ui+keep+fblogin"
v3 = os.path.join(d, "v3.so")
run("patch", src, v3, "--version", "3")    # v3 default: ui, keep
q3 = open(v3, "rb").read()
assert {i & ~3 for i in range(len(q3)) if develified[i] != q3[i]} == {
    s for n in ("ui", "keep") for s, _, _ in T.PARTS[n]}
assert T.contents(bytearray(q3)) == "no-gplay=ui+keep"
run("patch", v3, one, "--version", "4")   # v3 -> v4 adds fblogin
assert open(one, "rb").read() == p
v2 = os.path.join(d, "v2.so")
run("patch", src, v2, "--version", "2")    # v2 default: ui only
q2 = open(v2, "rb").read()
assert {i & ~3 for i in range(len(q2)) if develified[i] != q2[i]} == {s for s, _, _ in T.PARTS["ui"]}
assert T.contents(bytearray(q2)) == "no-gplay=ui"
run("patch", v2, one, "--version", "3")    # v2 -> v3 adds keep
assert open(one, "rb").read() == q3
v1 = os.path.join(d, "v1.so")
run("patch", src, v1, "--version", "1")    # v1 default: ui, fblogout
q = open(v1, "rb").read()
changed = {i & ~3 for i in range(len(q)) if develified[i] != q[i]}
assert changed == {s for n in ("ui", "fblogout") for s, _, _ in T.PARTS[n]}, sorted(map(hex, changed))
assert T.contents(bytearray(q)) == "no-gplay=ui+fblogout"
assert run("check", v1).stdout.count("patched") == 2
run("patch", v1, back, "--restore")        # every part back
assert open(back, "rb").read() == develified
run("patch", v1, one, "--version", "2")    # v2 over v1 keeps fblogout as it is
assert T.contents(bytearray(open(one, "rb").read())) == "no-gplay=ui+fblogout"
run("patch", v1, one, "--restore", "--parts", "fblogout")   # v1 -> v2
assert open(one, "rb").read() == q2
everything = os.path.join(d, "all.so")
run("patch", src, everything, "--parts", "ui,fblogout,keep,fblogin")
assert T.contents(bytearray(open(everything, "rb").read())) == "no-gplay=ui+fblogout+keep+fblogin"
assert run("check", everything).stdout.count("patched") == 4

for part in [x for x in T.PARTS if x != "update"]:     # update: below (needs update-link)
    run("patch", src, one, "--parts", part)
    q = open(one, "rb").read()
    assert {i & ~3 for i in range(len(q)) if develified[i] != q[i]} == {s for s, _, _ in T.PARTS[part]}
    assert T.contents(bytearray(q)) == f"no-gplay={part}"
run("patch", src, one, "--parts", "nope", ok=False)

run("patch", out, back, "--restore")
assert open(back, "rb").read() == develified

half = bytearray(develified)
struct.pack_into("<I", half, T.PARTS["ui"][0][0], T.PARTS["ui"][0][2])
open(bad, "wb").write(half)
run("check", bad, ok=False)
assert T.contents(half) is None

site, old, new = T.PARTS["fblogout"][0]
assert bl_target(old, site) == 0x10BD3D8 and bl_target(new, site) == 0x10BD5F0

assert emulate(develified, 1) == (1, [GOT, GLOBAL, APP + 0x10500, CFG + 0xE4]), emulate(develified, 1)
assert emulate(develified, 0)[0] == 0
assert emulate(p, 1) == (0, []), emulate(p, 1)
assert emulate(p, 0) == (0, [])

for entry in (0x1D0A638, 0x1D0A678):
    assert emulate_keep(develified, entry, 7) == [CLEAR, SAVE], (hex(entry), emulate_keep(develified, entry, 7))
    assert emulate_keep(develified, entry, 6) == []
    assert emulate_keep(p, entry, 7) == [] and emulate_keep(p, entry, 6) == []

# part fblogin: the two pieces of the Settings social refresh 0x1515764
SHOW, HIDE, SETTEXT, FREE = 0x10BD3D8, 0x10BD5F0, 0x10D5F38, 0x1E17B50
REWARD, CLAIMED, FMT, INIT = 0x991C8C, 0x152C394, 0x9E163C, 0xD0FF48
LOGIN, LOGOUT, BANNER, LABEL = DATA + 0x3000, DATA + 0x3400, DATA + 0x3800, DATA + 0x3C00
site, old, new = T.PARTS["fblogin"][0]
assert bl_target(old, site) == SHOW and bl_target(new, site) == HIDE


def emulate_refresh(lib, logged_in):
    """Runs 0x1515898..0x15158c8 (w0 = IsLoggedIn) and 0x15159e0..0x1515a7c
    (x21 = banner, x22 = its label, w20 = logged in to any network).
    Returns the list of (call, widget) for Show/Hide/SetText."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(STACK, 0x10000)
    mu.mem_map(DATA, 0x20000)
    mu.mem_map(RET, 0x1000)
    names = {SHOW: "show", HIDE: "hide", SETTEXT: "settext", FREE: "free", REWARD: "reward",
             CLAIMED: "claimed", FMT: "fmt", INIT: "init"}
    for a in names:
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))   # ret
    screen = DATA + 0x1000
    mu.mem_write(screen + 0x2E0, struct.pack("<QQ", LOGIN, LOGOUT))
    mgr = DATA + 0x5000                                   # [GOT 0x1f6d960] -> pointer -> mgr
    mu.mem_write(0x1F6D960, struct.pack("<Q", DATA + 0x4F00))
    mu.mem_write(DATA + 0x4F00, struct.pack("<Q", mgr))
    mu.mem_write(0x1F6D5D8, struct.pack("<Q", DATA + 0x4E00))
    mu.mem_write(DATA + 0x4E00, struct.pack("<Q", DATA + 0x6000))
    calls = []

    def hook(uc, addr, size, _):
        n = names.get(addr)
        if n in ("show", "hide", "settext"):
            calls.append((n, uc.reg_read(R.UC_ARM64_REG_X0)))
        elif n == "reward":
            uc.reg_write(R.UC_ARM64_REG_X0, 5)            # "Get 5 free"
            return
        elif n == "claimed":
            uc.reg_write(R.UC_ARM64_REG_X0, 0)
            return
    mu.hook_add(UC_HOOK_CODE, hook, begin=0x900000, end=0x1E20000)
    for start, stop, regs in ((0x1515898, 0x15158C8, {R.UC_ARM64_REG_X0: int(logged_in)}),
                              (0x15159E0, 0x1515A7C, {R.UC_ARM64_REG_X20: int(logged_in),
                                                      R.UC_ARM64_REG_X21: BANNER,
                                                      R.UC_ARM64_REG_X22: LABEL})):
        mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x8000)
        mu.reg_write(R.UC_ARM64_REG_X19, screen)
        for r, v in regs.items():
            mu.reg_write(r, v)
        mu.emu_start(start, stop)
    return calls


assert emulate_refresh(develified, False) == [("show", LOGIN), ("hide", LOGOUT), ("hide", BANNER),
                                              ("show", BANNER), ("settext", LABEL)], \
    emulate_refresh(develified, False)
assert emulate_refresh(p, False) == [("hide", LOGIN), ("hide", LOGOUT), ("hide", BANNER)], \
    emulate_refresh(p, False)
for lib in (develified, p):                # logged in: unchanged, our button (Logout) shown
    assert emulate_refresh(lib, True) == [("hide", LOGIN), ("show", LOGOUT), ("hide", BANNER)], \
        emulate_refresh(lib, True)

# --- v5 part update (#743) -------------------------------------------------
import rr3_update_link as UL  # noqa: E402

assert T.VERSION == 5 and T.VERSION_PARTS[5] == ["ui", "keep", "fblogin", "update"]
r = run("patch", src, one, ok=False)                     # default needs update-link
assert "needs update-link@v1" in r.stdout + r.stderr
r = run("patch", src, one, "--parts", "update", ok=False)
ul = os.path.join(d, "ul.so")
subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_update_link.py"), "patch", src, ul],
               check=True, capture_output=True)
ulb = open(ul, "rb").read()
assert UL.contents(bytearray(ulb)) == "update-link@v1"
v5 = os.path.join(d, "v5.so")
run("patch", ul, v5)                                     # v5 default on top of update-link
q5 = open(v5, "rb").read()
assert {i & ~3 for i in range(len(q5)) if ulb[i] != q5[i]} == {
    s for n in ("ui", "keep", "fblogin", "update") for s, _, _ in T.PARTS[n]}
assert T.contents(bytearray(q5)) == "no-gplay=ui+keep+fblogin+update" and T.problems(bytearray(q5)) == []
assert run("check", v5).stdout.count("patched") == 4
upd = os.path.join(d, "upd.so")
run("patch", ul, upd, "--parts", "update")
qu = open(upd, "rb").read()
assert {i & ~3 for i in range(len(qu)) if ulb[i] != qu[i]} == {s for s, _, _ in T.PARTS["update"]}
assert T.contents(bytearray(qu)) == "no-gplay=update"
subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_update_link.py"), "patch", upd, one,
                "--restore"], check=True, capture_output=True)
assert "update-link@v1" in T.problems(bytearray(open(one, "rb").read()))[0]
run("patch", upd, one, "--restore", "--parts", "update")
assert open(one, "rb").read() == ulb

ASM = os.path.join(HERE, "..", "asm", "rr3_no_gplay_update.s")
if all(shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")):
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", f"{t}/u.o"], check=True)
        subprocess.run(["ld.lld", f"-Ttext={T.UPDATE_CAVE:#x}", "--defsym=DYNCAST=0x1e17c80",
                        "--defsym=TI_GOT=0x1f6d000", "--defsym=ASSIGN=0x15da06c",
                        "--defsym=SETTEXT=0x10d5f38", "--defsym=DELETE=0x1e17b50", "-e", "set_hook",
                        "-o", f"{t}/u.elf", f"{t}/u.o"], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", f"{t}/u.elf", f"{t}/u.bin"],
                       check=True)
        assert open(f"{t}/u.bin", "rb").read() == T.UPDATE_CAVE_CODE, "cave words differ from the .s"
else:
    print("(llvm-mc / ld.lld not found: .s check skipped)")
assert develified[T.UPDATE_CAVE:T.UPDATE_CAVE + 196] == T.UPDATE_CAVE_DEVELIFIED
assert q5[T.UPDATE_CAVE:T.UPDATE_CAVE + 196] == T.UPDATE_CAVE_CODE


def machine(lib, stubs):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFF) & ~0xFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(STACK, 0x10000)
    mu.mem_map(DATA, 0x20000)
    mu.mem_map(RET, 0x1000)
    for a in stubs:
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))   # ret
    return mu


# row layout: 0x1514e98 gives w0 = 1 and calls nothing
mu = machine(q5, [FUNC])
hit = []
mu.hook_add(UC_HOOK_CODE, lambda uc, a, s_, _: hit.append(a), begin=FUNC, end=FUNC + 8)
mu.reg_write(R.UC_ARM64_REG_X0, 0)
mu.emu_start(0x1514E98, 0x1514E9C)
assert mu.reg_read(R.UC_ARM64_REG_X0) & 0xFFFFFFFF == 1 and hit == []

# refresh block 0x15158c8 -> 0x1515920
SIGNIN, SIGNOUT = DATA + 0x7000, DATA + 0x7400
mu = machine(q5, [SHOW, HIDE])
screen = DATA + 0x1000
mu.mem_write(screen + 0x2F8, struct.pack("<QQ", SIGNIN, SIGNOUT))
calls = []
mu.hook_add(UC_HOOK_CODE, lambda uc, a, s_, _: calls.append(
    ({SHOW: "show", HIDE: "hide"}[a], uc.reg_read(R.UC_ARM64_REG_X0))), begin=SHOW, end=SHOW)
mu.hook_add(UC_HOOK_CODE, lambda uc, a, s_, _: calls.append(
    ({SHOW: "show", HIDE: "hide"}[a], uc.reg_read(R.UC_ARM64_REG_X0))), begin=HIDE, end=HIDE)
mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x8000)
mu.reg_write(R.UC_ARM64_REG_X19, screen)
mu.reg_write(R.UC_ARM64_REG_X20, 7)
mu.emu_start(0x15158C8, 0x1515920)
assert calls == [("show", SIGNIN), ("hide", SIGNOUT)], calls
assert mu.reg_read(R.UC_ARM64_REG_X20) == 7

# setup hook: 0x1514c00 -> set_hook -> relabel
DYNCAST, ASSIGN, DELETE = 0x1E17C80, 0x15DA06C, 0x1E17B50
mu = machine(q5, [DYNCAST, ASSIGN, SETTEXT, DELETE])
vt, finder, label, button = DATA + 0x2000, RET + 0x300, DATA + 0x8000, DATA + 0x9000
mu.mem_write(finder, struct.pack("<I", 0xD65F03C0))
mu.mem_write(screen, struct.pack("<Q", vt))
mu.mem_write(vt + 0x28, struct.pack("<Q", finder))
mu.mem_write(label + 0x240, b"\x11\x22\x33")
seen = {}


def stub(uc, a, s_, _):
    if a == finder:
        seen["id"] = uc.reg_read(R.UC_ARM64_REG_X1) & 0xFFFFFFFF
        uc.reg_write(R.UC_ARM64_REG_X0, label)
    elif a == DYNCAST:
        seen["cast"] = uc.reg_read(R.UC_ARM64_REG_X0)
    elif a == ASSIGN:
        p_ = uc.reg_read(R.UC_ARM64_REG_X1)
        seen["text"] = bytes(uc.mem_read(p_, 32)).split(b"\0")[0]
    elif a == SETTEXT:
        seen["settext"] = (uc.reg_read(R.UC_ARM64_REG_X0), uc.reg_read(R.UC_ARM64_REG_X2) & 0xFFFFFF)


for a in (finder, DYNCAST, ASSIGN, SETTEXT):
    mu.hook_add(UC_HOOK_CODE, stub, begin=a, end=a)
for a, n in ((0x1F6DC98, 0x1111), (0x1F6DD48, 0x2222)):
    mu.mem_write(a, struct.pack("<Q", n))
mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x8000)
mu.reg_write(R.UC_ARM64_REG_X19, screen)
mu.reg_write(R.UC_ARM64_REG_X0, button)
mu.reg_write(R.UC_ARM64_REG_X8, 0)
mu.emu_start(0x1514C00, 0x1514C04)
assert struct.unpack("<Q", bytes(mu.mem_read(screen + 0x2F8, 8)))[0] == button
assert seen == {"id": 0x186DD, "cast": label, "text": b"CHECK FOR UPDATES", "settext": (label, 0x332211)}, seen
assert mu.reg_read(R.UC_ARM64_REG_X8) == vt and mu.reg_read(R.UC_ARM64_REG_X19) == screen
assert mu.reg_read(R.UC_ARM64_REG_SP) == STACK + 0x8000

# click case: 0x1515fe4 -> update_link -> 0x1cbc61c with the URL, then the handler exit
OPEN = 0x1CBC61C
mu = machine(q5, [OPEN])
url = []


def open_url(uc, a, s_, _):
    x0 = uc.reg_read(R.UC_ARM64_REG_X0)
    cap, size, data = struct.unpack("<QQQ", bytes(uc.mem_read(x0, 24)))
    url.append(bytes(uc.mem_read(data, size)))


mu.hook_add(UC_HOOK_CODE, open_url, begin=OPEN, end=OPEN)
mu.reg_write(R.UC_ARM64_REG_SP, STACK + 0x8000)
mu.reg_write(R.UC_ARM64_REG_X19, screen)
mu.emu_start(0x1515FE4, 0x1516394)
assert url == [b"https://site.example.org/update"], url
assert mu.reg_read(R.UC_ARM64_REG_PC) == 0x1516394 and mu.reg_read(R.UC_ARM64_REG_X19) == screen

print("rr3_no_gplay_test: ok")
