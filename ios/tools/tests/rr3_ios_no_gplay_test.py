#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_no_gplay.py v1.2.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

On a synthetic Mach-O (no game file): every part round trip
(`no-gplay=fblogout+keep+fblogin+update`, with update-link@v1 in the
file), the default `keep,fblogin,update` gives
`no-gplay=keep+fblogin+update` (Android v5's entry without `ui`), `--parts
keep,fblogin` gives v1.1's `no-gplay=keep+fblogin`, `--parts fblogout`
v1.0's `no-gplay=fblogout`, unknown bytes refused, the branch targets
decode, fblogout is refused over rr3_ios_prr_login.py v3/v4 while
keep,fblogin go on and leave prr-login's entry as it was. update is
refused without update-link@v1 (any URL accepted) and problems() reports
it when update-link is restored under it. Overlap: every other iOS tool
patched with its defaults (i15-shaped: settings v12, trim v17, every port
incl. prr-tile), then no-gplay's default: no other tool's entry changes,
and --restore leaves them as they were.

With the i00 executable (argument or RR3_IOS_EXE) it also checks every
site's original bytes and runs the real code in unicorn:
- keep: AchievementManager::OnEvent 0x1017230f0 and its thunk 0x101723130
  with event 7 and 6: i00 calls vfunc +0x80 (clear) then +0x88 (member
  refresh) on 7 only; patched calls nothing.
- fblogin: the refresh's Facebook row 0x100807fd4..0x100807ffc and its
  banner 0x1008080e0..0x100808178 (every call stubbed), logged out and in.
  i00 logged out: Show Login, Hide Logout; Hide banner, Show banner,
  SetText. Patched: Hide Login, Hide Logout; Hide banner. Logged in: Hide
  Login, Show Logout; Hide banner for both.
- update: the row layout's Google Play frame 0x100807500 (visible 0 ->
  1), the refresh's Google Play block 0x100807ffc..0x100808050 (i00: no
  widget touched; patched: Show Sign in, Hide Sign out, on to Apple), the
  setup hook 0x10080727c (the store, then FindChild 0x186dd, the GuiLabel
  cast, assign "CHECK FOR UPDATES", SetText on the label) and the click
  case 0x1008086e0 (Sign in: i00 exits, patched calls update-link's
  0x102b52000 then exits; Sign out exits; another id goes on to
  0x1008086fc), each through the cave's own code.

Run: python3 ios/tools/tests/rr3_ios_no_gplay_test.py [path/to/i00/RealRacing3]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_no_gplay as tool  # noqa: E402
import rr3_ios_prr_login as login  # noqa: E402
import rr3_ios_update_link as link  # noqa: E402

c = u.c
SHOW, HIDE, SETTEXT = 0x100500A90, 0x100500C50, 0x100522CC0


def target(at, word):
    w = int.from_bytes(word, "little")
    off = w & 0x3FFFFFF
    return at + ((off - (1 << 26)) if off & (1 << 25) else off) * 4


def with_link(url=None):
    """A synthetic file with update-link@v1 written (part update needs it)."""
    d = c.fake([tool, link])
    c.patch(link, d, ["update-link"], u.args(url=url or link.URL))
    return d


def synthetic():
    # every part, with update-link in the file
    d = with_link()
    orig = bytes(d)
    c.patch(tool, d, list(tool.PARTS), u.args())
    assert tool.contents(d) == "no-gplay=fblogout+keep+fblogin+update", tool.contents(d)
    c.patch(tool, d, list(tool.PARTS), u.args())                   # re-patching is fine
    c.patch(tool, d, list(tool.PARTS), u.args(), restore=True)
    assert bytes(d) == orig and link.contents(d) == "update-link@v1"
    u.foreign(tool)
    # the default (v1.2)
    assert tool.DEFAULT_PARTS == ["keep", "fblogin", "update"] and tool.VERSION == "1.2"
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args())
    assert tool.contents(d) == "no-gplay=keep+fblogin+update", tool.contents(d)
    assert tool.problems(d) == []
    want = {c.off(a) + i for p in tool.DEFAULT_PARTS for a, old, _ in tool.PARTS[p].sites
            for i in range(len(old))}
    assert {i for i in range(len(d)) if d[i] != orig[i]} <= want            # only the default parts' bytes
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(), restore=True)
    assert bytes(d) == orig
    # v1.1: --parts keep,fblogin, no update-link needed
    d = c.fake([tool, link])
    c.patch(tool, d, ["keep", "fblogin"], u.args())
    assert tool.contents(d) == "no-gplay=keep+fblogin" and tool.problems(d) == []
    # update needs update-link@v1 (any URL)
    u.refuses(lambda: c.patch(tool, d, ["update"], u.args()), "update without update-link")
    assert tool.PARTS["update"].state(d)[0] == "original"
    d = with_link("https://example.org/rr3/")
    assert link.contents(d) == "update-link@v1 url=https://example.org/rr3/"
    c.patch(tool, d, ["update"], u.args())
    assert tool.contents(d) == "no-gplay=update"
    c.patch(link, d, ["update-link"], u.args(), restore=True)       # update-link taken away under it
    assert tool.problems(d) and "update-link@v1" in tool.problems(d)[0]
    c.patch(tool, d, ["update"], u.args(), restore=True)            # restoring needs nothing
    assert tool.contents(d) == "" and tool.problems(d) == []
    # update's encodings
    up = {a: (old, new) for a, old, new in tool.PARTS["update"].sites}
    old, new = up[tool.LAYOUT]
    assert target(tool.LAYOUT, old) == 0x1001106DC and new == struct.pack("<I", 0x52800020)   # mov w0,#1
    old, new = up[tool.REFRESH]
    assert target(tool.REFRESH, old[:4]) == 0x1001106DC
    w = int.from_bytes(old[4:8], "little")                                 # cbz w0, 0x100808050
    assert w >> 24 == 0x34 and tool.REFRESH + 4 + ((w >> 5) & 0x7FFFF) * 4 == 0x100808050
    assert new[0:4] == bytes.fromhex("606e41f9") and target(tool.REFRESH + 4, new[4:8]) == SHOW
    assert new[8:12] == bytes.fromhex("607241f9") and target(tool.REFRESH + 12, new[12:16]) == HIDE
    assert int.from_bytes(new[16:], "little") >> 26 == 0x05 and target(tool.REFRESH + 16, new[16:]) == 0x100808050
    old, new = up[tool.SETUP]
    assert old == bytes.fromhex("606e01f9") and target(tool.SETUP, new) == tool.SET_HOOK
    assert tool.CODE[:4] == old                                            # set_hook does the store first
    old, new = up[tool.CLICK]
    assert old == bytes.fromhex("88db9052") and target(tool.CLICK, new) == tool.TAP
    assert int.from_bytes(new, "little") >> 26 == 0x05                     # b, not bl
    assert up[tool.CAVE] == (bytes(240), tool.CODE)
    assert tool.CAVE == 0x102B50630 and tool.CAVE + len(tool.CODE) == 0x102B50720 <= tool.CAVE_END == 0x102B50800
    assert tool.UPDATE_LINK == link.CAVE
    c.patch(tool, d, ["fblogout"], u.args())
    assert tool.contents(d) == "no-gplay=fblogout"                  # v1.0 (i05, i06 rows)
    c.patch(tool, d, ["keep"], u.args())
    assert tool.contents(d) == "no-gplay=fblogout+keep"
    # half a part is not ours
    d = c.fake([tool])
    a, _, new = tool.PARTS["keep"].sites[0]
    c.put(d, a, new)
    assert tool.contents(d) is None
    u.refuses(lambda: c.patch(tool, d, ["keep"], u.args()), "half of keep")
    # encodings
    (a,), = [[s[0] for s in tool.PARTS["fblogout"].sites]]
    (a1, o1, n1), (a2, o2, n2) = tool.PARTS["fblogin"].sites
    _, o0, n0 = tool.PARTS["fblogout"].sites[0]
    for at, old, new in ((a, o0, n0), (a1, o1, n1)):
        assert int.from_bytes(old, "little") >> 26 == 0x25 and target(at, old) == SHOW
        assert int.from_bytes(new, "little") >> 26 == 0x25 and target(at, new) == HIDE
    w = int.from_bytes(o2, "little")                               # tbnz w20, #0, 0x100808178
    assert w >> 24 == 0x37 and (w >> 19) & 0x1F == 0 and w & 0x1F == 20
    assert a2 + ((w >> 5) & 0x3FFF) * 4 == 0x100808178
    assert int.from_bytes(n2, "little") >> 26 == 0x05 and target(a2, n2) == 0x100808178
    for at, old, new in tool.PARTS["keep"].sites:
        assert old == struct.pack("<I", 0x71001C3F) and new == struct.pack("<I", 0xD65F03C0)
    # prr-login v3/v4 and no-gplay
    assert tool.PRR_LOGIN_SETUP == login.SETTINGS_SETUP
    assert tool.PRR_LOGIN_HOOK == login.V3_SITES[1][2]
    assert login.FBLOGOUT_SITE == tool.PARTS["fblogout"].sites[0][0]
    assert login.FBLOGOUT_HIDE == tool.PARTS["fblogout"].sites[0][2]
    for v, name in ((4, "prr-login@v4"), (3, "prr-login@v3")):
        d = c.fake([tool, login, link])
        c.patch(link, d, ["update-link"], u.args(url=link.URL))
        c.patch(login, d, ["prr-login"], u.args(login_version=v))
        u.refuses(lambda: c.patch(tool, d, ["fblogout"], u.args()), "fblogout over prr-login v3/v4")
        c.patch(tool, d, tool.DEFAULT_PARTS, u.args())
        assert tool.contents(d) == "no-gplay=keep+fblogin+update" and login.contents(d) == name
        c.patch(login, d, ["prr-login"], u.args(login_version=v))      # and the other way round
        assert login.contents(d) == name
    d = c.fake([tool, login])
    c.patch(login, d, ["prr-login"], u.args(login_version=1))
    c.patch(tool, d, ["fblogout"], u.args())                       # v1 does not reuse the button
    assert tool.contents(d) == "no-gplay=fblogout"


# ---------------------------------------------------------------------------
# real code in unicorn

LAND = 0x40000000          # where the emulated code returns to


def emulate(exe, start, stop, regs, ret=None, mem=None, follow=(), xs=(), out=None):
    """Run exe from start to stop. Every `bl` is stubbed (except to an
    address in follow): logged as (target, x0) plus the registers named in
    xs (e.g. ("x1",)), x0 = ret[target] (default 0). `blr`/`br` to the stub page
    are logged the same way. Pages are mapped from the file on demand.
    out: {address: size} of memory to read back after the run."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
    from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_X0, UC_ARM64_REG_LR, UC_ARM64_REG_SP
    import unicorn.arm64_const as k
    ret = ret or {}
    data = exe["data"]
    segs = exe["segs"]
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    STUB, OBJ, STACK = 0x10000000, 0x20000000, 0x30000000
    mu.mem_map(STUB, 0x10000)
    mu.mem_write(STUB, struct.pack("<I", 0xD65F03C0) * 0x4000)
    mu.mem_map(OBJ, 0x10000)
    mu.mem_map(STACK - 0x10000, 0x20000)
    mu.mem_map(LAND, 0x1000)
    for a, b in (mem or {}).items():
        mu.mem_write(a, b)

    def map_page(uc, p):
        uc.mem_map(p, 0x1000)
        for vm, vs, fo in segs:
            if vm <= p < vm + vs:
                uc.mem_write(p, bytes(data[p - vm + fo:p - vm + fo + 0x1000]).ljust(0x1000, b"\0"))

    def page_in(uc, access, addr, size, value, user):
        map_page(uc, addr & ~0xFFF)
        return True

    for p in range(start & ~0xFFF, (max(start, stop) | 0xFFF) + 1, 0x1000):
        if not LAND <= p < LAND + 0x1000:
            map_page(mu, p)

    log = []

    def code(uc, addr, size, user):
        def entry(t):
            return (t, uc.reg_read(UC_ARM64_REG_X0)) + tuple(
                uc.reg_read(getattr(k, "UC_ARM64_REG_" + r.upper())) for r in xs)

        if STUB <= addr < STUB + 0x10000:
            log.append(entry(addr))
            return
        w = struct.unpack("<I", uc.mem_read(addr, 4))[0]
        if w >> 26 == 0x25:                                   # bl
            t = target(addr, struct.pack("<I", w))
            if t in follow:
                return
            log.append(entry(t))
            uc.reg_write(UC_ARM64_REG_X0, ret.get(t, 0))
            uc.reg_write(UC_ARM64_REG_PC, addr + 4)

    mu.hook_add(UC_HOOK_MEM_UNMAPPED, page_in)
    mu.hook_add(UC_HOOK_CODE, code)
    mu.reg_write(UC_ARM64_REG_SP, STACK)
    mu.reg_write(UC_ARM64_REG_LR, stop)
    for r, v in regs.items():
        mu.reg_write(getattr(k, "UC_ARM64_REG_" + r.upper()), v)
    mu.emu_start(start, stop, count=2000)
    assert mu.reg_read(UC_ARM64_REG_PC) == stop, hex(mu.reg_read(UC_ARM64_REG_PC))
    if out is not None:
        for a in list(out):
            out[a] = bytes(mu.mem_read(a, out[a]))
    return log, STUB, OBJ


def load_exe(path):
    data = bytearray(open(path, "rb").read())
    ncmds = struct.unpack_from("<I", data, 16)[0]
    o, segs = 32, []
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from("<II", data, o)
        if cmd == 0x19:
            vm, vs, fo, _ = struct.unpack_from("<QQQQ", data, o + 24)
            if vs:
                segs.append((vm, vs, fo))
        o += sz
    return {"data": data, "segs": segs}


def keep_runs(exe):
    """{entry: {event: [(vtable slot called, this - object)]}}."""
    STUB, OBJ = 0x10000000, 0x20000000
    vt = OBJ + 0x1000
    mem = {OBJ: struct.pack("<Q", vt),
           vt + 0x80: struct.pack("<Q", STUB + 0x80),
           vt + 0x88: struct.pack("<Q", STUB + 0x88)}
    out = {}
    for entry, this_off in ((0x1017230F0, 0), (0x101723130, 8)):    # the thunk gets this + 8
        out[entry] = {}
        for ev in (7, 6):
            log, _, _ = emulate(exe, entry, LAND, {"x0": OBJ + this_off, "x1": ev}, mem=mem)
            out[entry][ev] = [(a - STUB, x0 - OBJ) for a, x0 in log]
    return out


def fblogin_runs(exe):
    """Calls of the Facebook row and the banner piece, logged out and in."""
    OBJ = 0x20000000
    LOGIN, LOGOUT, BANNER, LABEL = OBJ + 0x100, OBJ + 0x200, OBJ + 0x300, OBJ + 0x400
    mem = {OBJ + 0x2C0: struct.pack("<QQ", LOGIN, LOGOUT)}
    names = {LOGIN: "Login", LOGOUT: "Logout", BANNER: "banner"}
    fn = {SHOW: "Show", HIDE: "Hide", SETTEXT: "SetText"}
    out = {}
    for logged in (0, 1):
        log, _, _ = emulate(exe, 0x100807FD4, 0x100807FFC, {"x0": logged, "x19": OBJ}, mem=mem)
        row = [f"{fn[t]} {names[x]}" for t, x in log]
        # banner piece: count 0x100029548 -> 1, 0x10075b5d0 (reward taken?) -> 0
        log, _, _ = emulate(exe, 0x1008080E0, 0x100808178,
                            {"x19": OBJ, "x20": logged, "x21": LABEL, "x22": BANNER},
                            ret={0x100029548: 1, 0x10075B5D0: 0}, mem=mem)
        ban = [f"{fn[t]} {names.get(x, 'label')}" for t, x in log if t in fn]
        out[logged] = (row, ban)
    return out


UPD_STUBS = {0x102271004: "cast", 0x102270998: "assign", 0x100522CC0: "SetText",
             0x102270F08: "delete", 0x102B52000: "update-link", SHOW: "Show", HIDE: "Hide",
             0x1001106DC: "gp?", 0x100539488: "frame"}


def update_runs(exe):
    """What part update's four sites do, through the cave's own code."""
    OBJ, STUB = 0x20000000, 0x10000000
    BTN, BTN2, LABEL, VT = OBJ + 0x100, OBJ + 0x200, OBJ + 0x300, OBJ + 0x1000
    names = {OBJ: "screen", BTN: "Sign in", BTN2: "Sign out", LABEL: "label"}
    out = {}
    # row layout: the Google Play frame's visibility (x2 of 0x100539488)
    log, _, _ = emulate(exe, 0x100807500, 0x100807518, {"x24": 0x529415C6, "x0": 0}, xs=("x1", "x2"))
    out["layout"] = [(UPD_STUBS.get(t, hex(t)), hex(a), b) for t, _, a, b in log]
    # refresh's Google Play block
    mem = {OBJ + 0x2D8: struct.pack("<QQ", BTN, BTN2)}
    log, _, _ = emulate(exe, 0x100807FFC, 0x100808050, {"x19": OBJ, "x21": OBJ + 0x800}, mem=mem)
    out["refresh"] = [f"{UPD_STUBS.get(t, hex(t))} {names.get(x, hex(x))}" for t, x in log]
    # setup: the store and the relabel (FindChild = screen vtable +0x28 -> stub page)
    mem = {OBJ: struct.pack("<Q", VT), VT + 0x28: struct.pack("<Q", STUB + 0x28)}
    res = {OBJ + 0x2D8: 8}
    log, _, _ = emulate(exe, 0x10080727C, 0x100807280, {"x0": BTN, "x19": OBJ}, mem=mem,
                        ret={0x102271004: LABEL}, follow={tool.SET_HOOK, tool.CAVE + 0x54}, xs=("x1",), out=res)
    out["setup"] = (struct.unpack("<Q", res[OBJ + 0x2D8])[0] == BTN,
                    [(UPD_STUBS.get(t, "FindChild" if t == STUB + 0x28 else hex(t)), names.get(a, hex(a)),
                      hex(b)) for t, a, b in log])
    # click case for three ids
    out["click"] = {}
    for wid, stop in ((0x186DC, 0x100808BAC), (0x51D22EF7, 0x100808BAC), (0x51F1BC4C, 0x1008086FC)):
        log, _, _ = emulate(exe, 0x1008086E0, stop, {"x21": wid, "x19": OBJ})
        out["click"][wid] = [UPD_STUBS.get(t, hex(t)) for t, _ in log]
    return out


def real(path):
    d = bytearray(open(path, "rb").read())
    assert c.contents(tool, d) == "", "not i00 at no-gplay's sites"
    for p in tool.PARTS.values():
        for a, old, _ in p.sites:
            assert c.get(d, a, len(old)) == old, hex(a)
    try:
        import unicorn  # noqa: F401
    except ImportError:
        return "sites only (no unicorn)"
    exe = load_exe(path)
    k = keep_runs(exe)
    for entry in k:
        assert k[entry][7] == [(0x80, 0), (0x88, 0)], (hex(entry), k[entry])
        assert k[entry][6] == [], (hex(entry), k[entry])
    f = fblogin_runs(exe)
    assert f[0] == (["Show Login", "Hide Logout"], ["Hide banner", "Show banner", "SetText label"]), f[0]
    assert f[1] == (["Hide Login", "Show Logout"], ["Hide banner"]), f[1]
    r = update_runs(exe)
    assert r["layout"] == [("gp?", "0x0", 0), ("frame", hex(0x529415E5), 0)], r["layout"]   # frame hidden
    assert r["refresh"] == ["gp? 0x0"], r["refresh"]                       # only the always-0 test
    assert r["setup"] == (True, []), r["setup"]                            # the store only
    assert r["click"] == {0x186DC: [], 0x51D22EF7: [], 0x51F1BC4C: []}, r["click"]
    u.refuses(lambda: c.patch(tool, exe["data"], tool.DEFAULT_PARTS, u.args()), "update on i00 (no update-link)")
    c.patch(link, exe["data"], ["update-link"], u.args(url=link.URL))
    c.patch(tool, exe["data"], tool.DEFAULT_PARTS, u.args())
    assert tool.contents(exe["data"]) == "no-gplay=keep+fblogin+update" and tool.problems(exe["data"]) == []
    r = update_runs(exe)
    assert r["layout"] == [("frame", hex(0x529415E5), 1)], r["layout"]     # frame shown, no test
    assert r["refresh"] == ["Show Sign in", "Hide Sign out"], r["refresh"]
    ok, calls = r["setup"]
    assert ok, "set_hook did not store the button"
    text = tool.CODE[0xDC:0xDC + 18]
    assert text == b"CHECK FOR UPDATES\0"
    assert calls == [("FindChild", "screen", hex(0x186DD)), ("cast", "screen", hex(0x102BBF3B0)),
                     ("assign", hex(0x30000000 - 0x10 - 0x40 + 0x20), hex(tool.CAVE + 0xDC)),
                     ("SetText", "label", hex(0x30000000 - 0x10 - 0x40 + 0x20))], calls
    assert r["click"] == {0x186DC: ["update-link"], 0x51D22EF7: [], 0x51F1BC4C: []}, r["click"]
    k = keep_runs(exe)
    assert all(k[e][ev] == [] for e in k for ev in (7, 6)), k
    f = fblogin_runs(exe)
    assert f[0] == (["Hide Login", "Hide Logout"], ["Hide banner"]), f[0]
    assert f[1] == (["Hide Login", "Show Logout"], ["Hide banner"]), f[1]
    return "i00 sites and unicorn runs OK"


EXTRA = {                                   # options some tools need (as in ios/tools/README.md)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "12", "--trim-version", "17"],
}


def overlap():
    """Every other iOS tool patched with its defaults (i15-shaped: settings
    v12, trim v17, every port incl. prr-tile), then no-gplay's default: no
    other tool's entry changes, and --restore leaves them as they were."""
    import argparse
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mods"))
    import rr3_ios_build as B
    assert tool in B.TOOLS
    others = [t for t in B.TOOLS if t is not tool]
    d = c.fake(B.TOOLS)
    skipped = []
    for t in others:
        ap = argparse.ArgumentParser()
        if hasattr(t, "add_args"):
            t.add_args(ap)
        ap.add_argument("--parts", default=",".join(t.DEFAULT_PARTS))
        a = ap.parse_args(EXTRA.get(t.NAME, []))
        try:
            c.patch(t, d, a.parts.split(","), a)
        except SystemExit as e:
            skipped.append(f"{t.NAME} ({e})")
    before = {t.NAME: c.contents(t, d) for t in others}
    assert before["debug-menu"].endswith("trim@v17+nophysfix+nowin+noplayerai"), before["debug-menu"]
    assert "settings@v12" in before["debug-menu"] and before["prr-tile"] == "prr-tile@v1"
    assert before["update-link"] == "update-link@v1" and before["gearbox"], before
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args())
    assert tool.contents(d) == "no-gplay=keep+fblogin+update"
    assert {t.NAME: c.contents(t, d) for t in others} == before
    c.patch(tool, d, tool.DEFAULT_PARTS, u.args(), restore=True)
    assert {t.NAME: c.contents(t, d) for t in others} == before and tool.contents(d) == ""
    return f"no byte shared with the {len(others)} other tools" + \
        (f"; not patched here: {', '.join(skipped)}" if skipped else "")


def main():
    synthetic()
    print("  overlap:", overlap())
    path = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("RR3_IOS_EXE")
    note = real(path) if path else "skipped the i00 checks (give the i00 RealRacing3)"
    print(f"rr3_ios_no_gplay_test: OK ({note})")


if __name__ == "__main__":
    main()
