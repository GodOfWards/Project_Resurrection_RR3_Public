#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_prr_login.py (v1.3: prr-login v1, v3, v4 and
v5) on a synthetic Mach-O (no game file):
- round trip of v5 (default), v4, v3 and v1, switching between them, `check`
  names (`prr-login`, `prr-login@v3`, `@v4`, `@v5`), unknown bytes
  refused, a v1-only file with a stray v3 site refused;
- v4's code = v1's with only the title ("Project Resurrection", same 26
  bytes) and its length (`mov x9, #20`) changed, as Android v4;
- v3 refuses a file with rr3_ios_no_gplay.py part fblogout applied, v1 and
  --restore don't;
- the hook words land where they should (b cave, bl login + b exit, bl
  set_hook), the label is Android's (38 bytes), the code holds the URL
  format, the browser title and the Settings text;
- unicorn run of v3's set_hook (rr3_ios_prr_login_v3.s) from the patched
  setup word 0x10080725c, with stubs for the game functions: the button
  stored at screen+0x2c8, FindChild(screen, 0x186ba, 0, 0),
  __dynamic_cast(GuiComponent -> GuiLabel), assign + SetText "PRR Friends /
  Login" with the label's format bytes, FindChild 0x186bb then Hide(logo);
  no label / no logo: skipped; returns to 0x100807260 with x19..x29 and sp
  kept;
- unicorn run of the click case 0x1008088a8: `bl` reaches login
  (0x102b50c00) with lr 0x1008088ac, and that word goes to the exit
  0x100808bac.
- `--url-base` (#1366): the default bytes pinned by sha256 (v4, v3, v1);
  another base at the 65-character limit (round trip, `prr-login@v4
  url=BASE` / `prr-login url=BASE`, the old format zeroed, the title kept);
  66 characters, '%', '{', '?', a trailing '/' and bad URLs refused,
  nothing written; unicorn run of the login's URL block (0x102b50d14 ..
  cc::LaunchInternalBrowser) with the longest member id: the URL it opens
  is BASE/prr/login?v=1&m=..&c=.. (127 characters at the limit) and the
  title "Project Resurrection".
- v5 (#1584): v4's code with only login +0x128 (`adr x2, url_fmt`) ->
  `bl pick_fmt`; the tail is what ios/tools/asm/rr3_ios_prr_login_v5.s
  builds (when llvm-mc, ld.lld and llvm-objcopy are installed); the
  default bytes pinned; unicorn runs of the URL block: x21 anything but
  the marker opens BASE/prr/login?.. as v4, the marker opens the same URL
  + "&next=rooms" (127 characters with a 54-character base and the longest
  member id); --url-base at most 54 characters under v5 (55 refused, v4
  still takes 65); login_rooms calls login with x21 = "PRRM" and gives the
  caller's x21 and sp back.
The cross-check of `login` against Android's code and the server's login
check needs both game files: rr3_ios_prr_login_crosscheck.py.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_prr_login_test.py
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))
import ios_test_util as u  # noqa: E402
import rr3_ios_prr_login as tool  # noqa: E402
import rr3_prr_login as android  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

c = u.c
X = lambda n: getattr(R, f"UC_ARM64_REG_X{n}")  # noqa: E731
FINDCHILD, DYNCAST, ASSIGN, SETTEXT, DELETE, HIDE = (
    0x1004FF888, 0x102271004, 0x102270998, 0x100522CC0, 0x102270F08, 0x100500C50)
TI_COMP, TI_LABEL = 0x102BBF3B0, 0x102BC33A8
HEAP, STK = 0x60000000, 0x80000000
SCREEN, VT, LABEL_OBJ, LOGO_OBJ, BUTTON = HEAP + 0x1000, HEAP + 0x2000, HEAP + 0x3000, HEAP + 0x4000, HEAP + 0x5000


def word(b, at):
    return struct.unpack_from("<I", b, at)[0]


def target(w, at):
    d = w & 0x3FFFFFF
    return at + ((d - (1 << 26)) if d >> 25 else d) * 4


def versions():
    d = c.fake([tool])
    orig = bytes(d)
    for v, name in ((3, "prr-login@v3"), (1, "prr-login"), (4, "prr-login@v4"), (3, "prr-login@v3"),
                    (5, "prr-login@v5"), (4, "prr-login@v4"), (5, "prr-login@v5"), (1, "prr-login"),
                    (5, "prr-login@v5"), (3, "prr-login@v3")):
        c.patch(tool, d, ["prr-login"], u.args(login_version=v))
        assert c.contents(tool, d) == name, (v, c.contents(tool, d))
    c.patch(tool, d, ["prr-login"], u.args(login_version=4), restore=True)
    assert bytes(d) == orig, "restore"
    # v5 file with v4's login word back: unknown
    c.patch(tool, d, ["prr-login"], u.args(login_version=5))
    c.put(d, tool.CAVE + tool.FMT_ADR, tool.CODE_V4[tool.FMT_ADR:tool.FMT_ADR + 4])
    assert c.contents(tool, d) is None, "v5 with v4's adr"
    u.refuses(lambda: c.patch(tool, d, ["prr-login"], u.args(login_version=5)), "v5 half written")
    c.put(d, tool.CAVE + tool.FMT_ADR, tool.v5_bytes(tool.URL_BASE)[0][tool.FMT_ADR:tool.FMT_ADR + 4])
    c.patch(tool, d, ["prr-login"], u.args(login_version=5), restore=True)
    assert bytes(d) == orig, "v5 restore"
    # v1 file with a stray v3 site: unknown
    c.patch(tool, d, ["prr-login"], u.args(login_version=1))
    c.put(d, tool.SETTINGS_SETUP, tool.V3_SITES[1][2])
    assert c.contents(tool, d) is None, "v1 + one v3 site"
    u.refuses(lambda: c.patch(tool, d, ["prr-login"], u.args(login_version=3)), "mixed sites")
    # no-gplay fblogout: v3 refused, v1 and restore fine
    d = c.fake([tool])
    c.put(d, tool.FBLOGOUT_SITE, tool.FBLOGOUT_HIDE)
    u.refuses(lambda: c.patch(tool, d, ["prr-login"], u.args(login_version=3)), "v3 over fblogout")
    c.patch(tool, d, ["prr-login"], u.args(login_version=1))
    assert c.contents(tool, d) == "prr-login"
    c.patch(tool, d, ["prr-login"], u.args(login_version=1), restore=True)
    assert c.contents(tool, d) == ""


def sites():
    s = {a: n for a, _, n in tool.V1_SITES + tool.V3_SITES}
    w = word(s[tool.HOOK], 0)
    assert w >> 26 == 0x05 and target(w, tool.HOOK) == tool.CAVE, "b cave"
    w0, w1 = word(s[tool.SETTINGS_CASE], 0), word(s[tool.SETTINGS_CASE], 4)
    assert w0 >> 26 == 0x25 and target(w0, tool.SETTINGS_CASE) == tool.CAVE, "bl login"
    assert w1 >> 26 == 0x05 and target(w1, tool.SETTINGS_CASE + 4) == tool.SETTINGS_EXIT, "b exit"
    w = word(s[tool.SETTINGS_SETUP], 0)
    assert w >> 26 == 0x25 and target(w, tool.SETTINGS_SETUP) == tool.SET_HOOK, "bl set_hook"
    assert tool.LABEL_NEW == android.LABEL_NEW
    assert android.URL.split("?")[0].encode() in tool.CODE and b"Project Real Resurrection" in tool.CODE
    assert tool.TITLE == android.TITLE and tool.TITLE_OLD == android.TITLE_OLD
    diff = [i for i in range(len(tool.CODE)) if tool.CODE[i] != tool.CODE_V4[i]]
    t = tool.CODE.index(b"Project Real Resurrection")
    mov = tool.CODE.index(bytes.fromhex("290380d2"))
    assert set(diff) <= set(range(t, t + 26)) | set(range(mov, mov + 4)), diff
    assert tool.CODE_V4[t:t + 26] == b"Project Resurrection" + bytes(6)
    assert tool.CODE_V4[mov:mov + 4] == bytes.fromhex("890280d2")         # mov x9, #20
    assert b"%s/prr_secret.dat" in tool.CODE
    assert getattr(android, "SET_TEXT", tool.SET_TEXT) == tool.SET_TEXT
    # v5: one word of v4's code, the tail
    code5, tail5 = tool.v5_bytes(tool.URL_BASE)
    diff = [i for i in range(len(code5)) if code5[i] != tool.CODE_V4[i]]
    assert diff and set(diff) <= set(range(tool.FMT_ADR, tool.FMT_ADR + 4)), diff
    w = word(code5, tool.FMT_ADR)
    assert w >> 26 == 0x25 and target(w, tool.CAVE + tool.FMT_ADR) == tool.PICK_FMT, "bl pick_fmt"
    assert tool.CODE_V4[tool.FMT_ADR:tool.FMT_ADR + 4] == struct.pack(
        "<I", android.U.adr_x(2, tool.CAVE + tool.FMT_ADR, tool.CAVE + tool.FMT_IN_CODE)), "v4's adr x2, url_fmt"
    assert len(tail5) == tool.FMT_SIZE and tail5[:tool.FMT_SIZE_V5] == bytes(tool.FMT_SIZE_V5)
    rooms = (android.URL_ROOMS.format(member="%u", code="%s")).encode()
    assert tail5[-tool.ROOMS_FMT_SIZE:] == rooms.ljust(tool.ROOMS_FMT_SIZE, b"\0")
    assert tool.ROOMS_NEXT == android.ROOMS_NEXT and tool.FMT_AT + tool.FMT_SIZE == tool.SLOT_END
    built = build_v5()
    if built is not None:
        assert built == tail5[tool.FMT_SIZE_V5:], "asm build differs"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy not installed: v5's asm build not compared)")


class Gui:
    """Stubs for FindChild / dyncast / assign / SetText / delete / Hide."""

    def __init__(self, mu, children):
        self.mu, self.children, self.calls = mu, children, []
        self.unchanged = False
        mu.hook_add(UC_HOOK_CODE, self.hook)

    def ret(self, x0=None):
        if x0 is not None:
            self.mu.reg_write(X(0), x0)
        self.mu.reg_write(R.UC_ARM64_REG_PC, self.mu.reg_read(R.UC_ARM64_REG_X30))

    def string(self, at):
        raw = bytes(self.mu.mem_read(at, 24))
        if raw[23] & 0x80:
            p, n = struct.unpack_from("<QQ", raw)
            return bytes(self.mu.mem_read(p, n))
        return raw[:raw[23]]

    def hook(self, mu, pc, size, _):
        x = [mu.reg_read(X(i)) for i in range(4)]
        if pc == FINDCHILD:
            assert x[0] == SCREEN and x[2] == x[3] == 0
            self.calls.append(("find", x[1] & 0xFFFFFFFF))
            self.ret(self.children.get(x[1] & 0xFFFFFFFF, 0))
        elif pc == DYNCAST:
            assert (x[1], x[2], x[3]) == (TI_COMP, TI_LABEL, 0)
            self.calls.append(("cast", x[0]))
            self.ret(x[0] if x[0] == LABEL_OBJ else 0)
        elif pc == ASSIGN:
            text = bytes(mu.mem_read(x[1], 64)).split(b"\0")[0]
            if len(text) < 23:
                mu.mem_write(x[0], text.ljust(23, b"\0") + bytes([len(text)]))
            else:
                mu.mem_write(HEAP + 0x8000, text + b"\0")
                mu.mem_write(x[0], struct.pack("<QQQ", HEAP + 0x8000, len(text), 0x40 | 1 << 63))
            self.ret(x[0])
        elif pc == SETTEXT:
            self.calls.append(("settext", x[0], self.string(x[1]), x[2]))
            if not self.unchanged:
                mu.mem_write(x[1], bytes(24))          # moved into the label
            self.ret()
        elif pc == DELETE:
            self.calls.append(("delete", x[0]))
            self.ret()
        elif pc == HIDE:
            self.calls.append(("hide", x[0]))
            self.ret()


def machine(children, fmt=0x030201):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for p in sorted({a & ~0xFFF for a in (FINDCHILD, DYNCAST, ASSIGN, SETTEXT, DELETE, HIDE,
                                          tool.HOOK, tool.SETTINGS_SETUP, tool.SETTINGS_CASE, tool.SETTINGS_EXIT)}):
        mu.mem_map(p, 0x1000)
    mu.mem_map(tool.CAVE & ~0xFFF, 0x1000)
    mu.mem_map(HEAP, 0x10000)
    mu.mem_map(STK - 0x10000, 0x10000)
    for a, _, n in tool.V1_SITES + tool.V3_SITES:
        if a != tool.LABEL:
            mu.mem_write(a, n)
    mu.mem_write(SCREEN, struct.pack("<Q", VT))
    mu.mem_write(VT + 0x28, struct.pack("<Q", FINDCHILD))
    mu.mem_write(LABEL_OBJ + 0x220, struct.pack("<I", fmt))
    return mu, Gui(mu, children)


def set_hook_run(children, unchanged=False):
    mu, g = machine(children)
    g.unchanged = unchanged
    keep = {i: 0x1100 + i for i in range(19, 29)}
    for i, v in keep.items():
        mu.reg_write(X(i), v)
    mu.reg_write(X(19), SCREEN)
    mu.reg_write(X(20), 0x186A8)
    mu.reg_write(X(29), STK - 0x100)
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x200)
    mu.reg_write(X(0), BUTTON)
    back = tool.SETTINGS_SETUP + 4
    mu.emu_start(tool.SETTINGS_SETUP, back, count=500)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == back
    assert struct.unpack("<Q", mu.mem_read(SCREEN + 0x2C8, 8))[0] == BUTTON, "store"
    assert mu.reg_read(X(19)) == SCREEN and mu.reg_read(X(20)) == 0x186A8
    for i in range(21, 29):
        assert mu.reg_read(X(i)) == keep[i]
    assert mu.reg_read(X(29)) == STK - 0x100 and mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x200
    return g.calls


def run_set_hook():
    full = {0x186BA: LABEL_OBJ, 0x186BB: LOGO_OBJ}
    calls = set_hook_run(full)
    assert calls == [("find", 0x186BA), ("cast", LABEL_OBJ),
                     ("settext", LABEL_OBJ, tool.SET_TEXT.encode(), 0x030201),
                     ("find", 0x186BB), ("hide", LOGO_OBJ)], calls
    # SetText kept the (short) string: nothing to free
    calls = set_hook_run(full, unchanged=True)
    assert not any(k[0] == "delete" for k in calls)
    # no children at all, a logo that is not a label
    assert set_hook_run({}) == [("find", 0x186BA), ("find", 0x186BB)]
    calls = set_hook_run({0x186BA: LOGO_OBJ})
    assert calls == [("find", 0x186BA), ("cast", LOGO_OBJ), ("find", 0x186BB)], calls


def run_click():
    mu, _ = machine({})
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x200)
    mu.emu_start(tool.SETTINGS_CASE, tool.CAVE, count=2)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == tool.CAVE
    assert mu.reg_read(X(30)) == tool.SETTINGS_CASE + 4
    mu.emu_start(tool.SETTINGS_CASE + 4, tool.SETTINGS_EXIT, count=1)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == tool.SETTINGS_EXIT


def build_v5():
    """ios/tools/asm/rr3_ios_prr_login_v5.s built as its build line says (bytes),
    or None without the LLVM tools."""
    import shutil
    import subprocess
    import tempfile
    if not all(shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")):
        return None
    src = os.path.join(HERE, "..", "asm", "rr3_ios_prr_login_v5.s")
    with tempfile.TemporaryDirectory() as t:
        o, e, b = (os.path.join(t, n) for n in ("l5.o", "l5.elf", "l5.bin"))
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", src, "-o", o], check=True)
        subprocess.run(["ld.lld", f"-Ttext={tool.LOGIN_ROOMS:#x}", f"--defsym=LOGIN={tool.CAVE:#x}",
                        f"--defsym=URL_FMT={tool.CAVE + tool.FMT_IN_CODE:#x}", "-e", "login_rooms",
                        "-o", e, o], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, b], check=True)
        return open(b, "rb").read()


DEFAULT_SHA256 = {5: "8df77429890fefbc23b09fb2e0e20bfb605fec7a871b0f0343223c4810667c80",   # v1.3
                  4: "274e7ff9a3edda2325fc5ecd13d1e9c8a54ad75bfe831412ebbbacfa9b256804",   # v1.2's bytes
                  3: "61855dbcf7be31001d5523d5db03fe747caa7abb82f635ecfe0019cba334b2a1",
                  1: "2d72e608c4c40bba2887028ee559b88cd6bc0b0393a441b06a3c645f8b6e3793"}
BASE = "https://rr3.example.org/" + "a" * 41           # 65 characters: the limit
SNPRINTF, OPEN_URL = 0x102272EAC, 0x10170A980          # (asm build line)


def url_run(base, v=4, member=4294967295, x21=0):
    """Run the login's URL block on version v's code for base: (url, title) it opens."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for page in sorted({tool.CAVE & ~0xFFF, SNPRINTF & ~0xFFF, OPEN_URL & ~0xFFF}):
        mu.mem_map(page, 0x2000 if page == tool.CAVE & ~0xFFF else 0x1000)
    mu.mem_map(STK - 0x10000, 0x10000)
    for a, _, n in tool.sites(v, base):
        if tool.CAVE <= a < tool.SLOT_END:
            mu.mem_write(a, n)
    sp = STK - 0x1000
    hexcode = b"0123456789abcdef" * 2
    mu.mem_write(sp + 0xC0, hexcode + b"\0")
    mu.reg_write(R.UC_ARM64_REG_SP, sp)
    mu.reg_write(X(19), member)
    mu.reg_write(X(21), x21)
    got = {}

    def hook(mu, pc, size, _):
        if pc == SNPRINTF:
            x0, n, fmt = mu.reg_read(X(0)), mu.reg_read(X(1)), bytes(mu.mem_read(mu.reg_read(X(2)), 256))
            fmt = fmt.split(b"\0")[0]
            m, code = struct.unpack("<QQ", mu.mem_read(sp, 16))
            out = fmt.replace(b"%u", str(m & 0xFFFFFFFF).encode()).replace(
                b"%s", bytes(mu.mem_read(code, 33)).split(b"\0")[0])
            mu.mem_write(x0, out[:n - 1] + b"\0")
            mu.reg_write(X(0), len(out))
            mu.reg_write(R.UC_ARM64_REG_PC, mu.reg_read(X(30)))
        elif pc == OPEN_URL:
            for k, reg in (("url", 0), ("title", 1)):
                p, n, cap = struct.unpack("<QQQ", mu.mem_read(mu.reg_read(X(reg)), 24))
                got[k] = bytes(mu.mem_read(p, n)).decode()
                assert cap >> 63 and (cap & 0xFFFF) > n
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(tool.CAVE + 0x114, 0, count=100)
    return got.get("url"), got.get("title")


def url_base():
    assert len(BASE) == tool.BASE_MAX == 65
    for v in (4, 3, 1):
        assert u.default_sha256(tool, u.args(login_version=v)) == DEFAULT_SHA256[v], v
        assert u.default_sha256(tool, u.args(login_version=v, url_base=tool.URL_BASE)) == DEFAULT_SHA256[v]
        name = "prr-login" + ("" if v == 1 else f"@v{v}")
        d = u.round_trip(tool, u.args(login_version=v, url_base=BASE), f"{name} url={BASE}")
        c.patch(tool, d, ["prr-login"], u.args(login_version=v, url_base=BASE))
        assert tool.base_of(d) == BASE
        cave = c.get(d, tool.CAVE, tool.SLOT_END - tool.CAVE)
        assert tool.URL_BASE.encode() not in cave and b"Project " in cave
        for bad in (BASE + "a", "https://rr3.example.org/", "https://rr3.example.org/%s",
                    "https://rr3.example.org/{x}", "https://rr3.example.org?x", "https://", "rr3.example.org"):
            u.refuses(lambda: c.patch(tool, d, ["prr-login"], u.args(login_version=v, url_base=bad)), bad)
        assert c.contents(tool, d) == f"{name} url={BASE}", "written on a refusal"
        c.patch(tool, d, ["prr-login"], u.args(login_version=v))            # back to the default
        assert c.contents(tool, d) == name and tool.base_of(d) == tool.URL_BASE
        c.patch(tool, d, ["prr-login"], u.args(login_version=v, url_base=BASE))
        c.put(d, tool.FMT_AT + len(BASE), b"?")                              # not our format any more
        assert c.contents(tool, d) is None
    hexcode = "0123456789abcdef" * 2
    for base, v in ((tool.URL_BASE, 4), (BASE, 4), (BASE, 1), ("http://x.io", 3)):
        url, title = url_run(base, v)
        assert url == f"{base}/prr/login?v=1&m=4294967295&c={hexcode}", url
        assert title == ("Project Resurrection" if v >= 4 else "Project Real Resurrection"), title
    assert len(url_run(BASE)[0]) == 127
    # v5: the rooms format by x21, the 54-character limit
    assert u.default_sha256(tool, u.args(login_version=5)) == DEFAULT_SHA256[5]
    base5 = BASE[:tool.BASE_MAX_V5]
    for base in (tool.URL_BASE, base5, "http://x.io"):
        assert url_run(base, 5)[0] == f"{base}/prr/login?v=1&m=4294967295&c={hexcode}"
        assert url_run(base, 5, x21=0x4D525250 + 1)[0] == url_run(base, 5)[0]
        url, title = url_run(base, 5, x21=0x4D525250)
        assert url == f"{base}/prr/login?v=1&m=4294967295&c={hexcode}&next=rooms", url
        assert title == "Project Resurrection"
    assert len(url_run(base5, 5, x21=0x4D525250)[0]) == 127
    d = u.round_trip(tool, u.args(login_version=5, url_base=base5), f"prr-login@v5 url={base5}")
    c.patch(tool, d, ["prr-login"], u.args(login_version=5, url_base=base5))
    assert tool.base_of_v5(d) == base5 and tool.URL_BASE.encode() not in c.get(d, tool.CAVE, 0x400)
    u.refuses(lambda: c.patch(tool, d, ["prr-login"], u.args(login_version=5, url_base=base5 + "a")), "v5: 55")
    assert c.contents(tool, d) == f"prr-login@v5 url={base5}", "written on a refusal"
    c.patch(tool, d, ["prr-login"], u.args(login_version=4, url_base=base5 + "a"))   # v4 takes 55
    assert c.contents(tool, d) == f"prr-login@v4 url={base5}a"
    login_rooms_run()
    print(f"  --url-base: default bytes pinned (v1, v3, v4, v5); {BASE} (65, the limit) round trip; the code opens "
          "BASE/prr/login?... (127 characters at the limit); 66 and bad bases refused; v5: &next=rooms by x21, at most 54")


def login_rooms_run():
    """login_rooms: login with x21 = "PRRM", then x21, x30 and sp back."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(tool.CAVE & ~0xFFF, 0x2000)
    mu.mem_map(STK - 0x10000, 0x10000)
    for a, _, n in tool.sites(5):
        if tool.CAVE <= a < tool.SLOT_END:
            mu.mem_write(a, n)
    mu.mem_write(tool.CAVE, struct.pack("<I", 0xD65F03C0))        # login -> ret (stub)
    seen = []
    mu.hook_add(UC_HOOK_CODE, lambda mu, pc, size, _: seen.append(mu.reg_read(X(21))) if pc == tool.CAVE else None)
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x200)
    mu.reg_write(X(21), 0x1234)
    mu.reg_write(X(30), 0x4000)
    mu.emu_start(tool.LOGIN_ROOMS, 0x4000, count=20)
    assert seen == [0x4D525250], seen
    assert mu.reg_read(X(21)) == 0x1234 and mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x200
    assert mu.reg_read(R.UC_ARM64_REG_PC) == 0x4000


def main():
    u.round_trip(tool, u.args(), "prr-login@v5")
    u.round_trip(tool, u.args(login_version=4), "prr-login@v4")
    u.round_trip(tool, u.args(login_version=3), "prr-login@v3")
    u.round_trip(tool, u.args(login_version=1), "prr-login")
    u.foreign(tool)
    versions()
    sites()
    run_set_hook()
    run_click()
    url_base()
    print("rr3_ios_prr_login_test: OK")


if __name__ == "__main__":
    main()
