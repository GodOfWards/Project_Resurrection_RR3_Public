#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_community.py on a synthetic Mach-O (no game
file needed):
- round trip of v2 (default) and v1, switching v1 <-> v2, `check` names
  (`community`, `community@v2`), unknown bytes refused;
- every site word branches to its stub (b) or com_hook (bl);
- unicorn runs of the patched game words with the cave code
  (rr3_ios_community.s), stubs for the game functions:
  - each link case (from its site word, x29 = the handler's frame): one
    call to cc::LaunchExternalBrowser 0x10170a87c with x0 = x29-0x80
    holding a long std::string of exactly our URL, then the handler's exit
    0x100224208; x19..x29 and sp kept;
  - v2 Invite (0x100223f48): OpenScreen 0x1007a5cb8(screen+0x138,
    0x10257707b), then the exit; v1 leaves that word alone;
  - setup (0x100224408): the ticket-dot call 0x100537b54 with the game's
    x0/w1, four labels relabelled (v2: five, Invite's = "Party Play") with
    SetText and the label's format bytes, the EA Help logo hidden (v1: also
    Invite's button); missing children skipped; back at 0x10022440c with
    x19..x29 and sp kept.
- `--site-url` (#1366): the default bytes pinned by sha256 (v2 and v1);
  another site at the 47-character limit (round trip, `community@v2
  url=URL` / `community url=URL`, the old URL's bytes zeroed, the website
  case opens it in the emulator, every other case unchanged); 48 characters
  and bad URLs refused, nothing written.
With the i00 executable as argument it also checks every site's original
bytes, the cave being zero and the "PartyPlayLocalScreen" string at
0x10257707b in the real file.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_community_test.py [path/to/i00/RealRacing3]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))
import ios_test_util as u  # noqa: E402
import rr3_ios_community as tool  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

c = u.c
X = lambda n: getattr(R, f"UC_ARM64_REG_X{n}")  # noqa: E731
EXT, HIDE_DOT, OPEN_SCREEN, PP_NAME = 0x10170A87C, 0x100537B54, 0x1007A5CB8, 0x10257707B
FINDCHILD, DYNCAST, ASSIGN, SETTEXT, DELETE, HIDE = (
    0x1004FF888, 0x102271004, 0x102270998, 0x100522CC0, 0x102270F08, 0x100500C50)
TI_COMP, TI_LABEL = 0x102BBF3B0, 0x102BC33A8
HEAP, STK = 0x60000000, 0x80000000
SCREEN, VT, MGR = HEAP + 0x1000, HEAP + 0x2000, HEAP + 0x3000
OBJ = HEAP + 0x4000                   # child objects: OBJ + 0x400 * n
LABEL_IDS = (0x4E32, 0x4E34, 0x5FD17249, 0x5FD1724C, 0x4E3E)
HIDE_IDS = (0x4E40, 0x4E3D)
DOT_ID = 0x656A7C99
STUBS = (EXT, HIDE_DOT, OPEN_SCREEN, FINDCHILD, DYNCAST, ASSIGN, SETTEXT, DELETE, HIDE, tool.EXIT)


def target(w, at):
    d = w & 0x3FFFFFF
    return at + ((d - (1 << 26)) if d >> 25 else d) * 4


def versions():
    d = c.fake([tool])
    orig = bytes(d)
    for v, name in ((2, "community@v2"), (1, "community"), (2, "community@v2"), (1, "community")):
        c.patch(tool, d, ["community"], u.args(community_version=v))
        assert c.contents(tool, d) == name, (v, c.contents(tool, d))
    assert c.get(d, tool.INVITE[0], 4) == tool.INVITE[1], "v1 leaves Invite"
    c.patch(tool, d, ["community"], u.args(), restore=True)
    assert bytes(d) == orig, "restore"
    # v1 with v2's Invite word: unknown
    c.patch(tool, d, ["community"], u.args(community_version=1))
    c.put(d, tool.INVITE[0], tool.sites(2)[-2][2])
    assert c.contents(tool, d) is None


def site_words():
    for v in (1, 2):
        ss = {a: n for a, _, n in tool.sites(v)}
        for k, a, _ in tool.CASES:
            w = struct.unpack("<I", ss[a])[0]
            assert w >> 26 == 0x05 and target(w, a) == tool.CAVE + tool.STUB[k], (v, k)
        w = struct.unpack("<I", ss[tool.SETUP[0]])[0]
        assert w >> 26 == 0x25 and target(w, tool.SETUP[0]) == tool.COM_HOOK[v], v
        if v == 2:
            w = struct.unpack("<I", ss[tool.INVITE[0]])[0]
            assert w >> 26 == 0x05 and target(w, tool.INVITE[0]) == tool.CAVE + tool.STUB["pp"]
        else:
            assert tool.INVITE[0] not in ss


class Game:
    def __init__(self, v, children, url=tool.URLS["web"]):
        self.v, self.children, self.calls = v, children, []
        mu = self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        pages = {a & ~0xFFF for a in STUBS + (PP_NAME,)}
        pages |= {a & ~0xFFF for a, _, _ in tool.sites(2)}
        for p in sorted(pages):
            mu.mem_map(p, 0x1000)
        mu.mem_map(HEAP, 0x20000)
        mu.mem_map(STK - 0x10000, 0x10000)
        for a, _, n in tool.sites(v, url):
            mu.mem_write(a, n)
        mu.mem_write(PP_NAME, b"PartyPlayLocalScreen\0")
        mu.mem_write(SCREEN, struct.pack("<Q", VT))
        mu.mem_write(SCREEN + 0x138, struct.pack("<Q", MGR))
        mu.mem_write(VT + 0x28, struct.pack("<Q", FINDCHILD))
        for i, (cid, obj) in enumerate(children.items()):
            mu.mem_write(obj + 0x220, struct.pack("<I", 0x0A0B00 + i))
        mu.hook_add(UC_HOOK_CODE, self.hook, begin=0x100000000, end=0x102300000)

    def ret(self, x0=None):
        if x0 is not None:
            self.mu.reg_write(X(0), x0)
        self.mu.reg_write(R.UC_ARM64_REG_PC, self.mu.reg_read(R.UC_ARM64_REG_X30))

    def string(self, at):
        raw = bytes(self.mu.mem_read(at, 24))
        if raw[23] & 0x80:
            p, n = struct.unpack_from("<QQ", raw)
            return bytes(self.mu.mem_read(p, n)), True
        return raw[:raw[23]], False

    def hook(self, mu, pc, size, _):
        if pc not in STUBS:
            return
        x = [mu.reg_read(X(i)) for i in range(4)]
        if pc == tool.EXIT:
            self.calls.append(("exit",))
            mu.emu_stop()
        elif pc == EXT:
            self.calls.append(("ext", x[0], self.string(x[0])))
            self.ret()
        elif pc == OPEN_SCREEN:
            self.calls.append(("open", x[0], bytes(mu.mem_read(x[1], 32)).split(b"\0")[0]))
            self.ret()
        elif pc == HIDE_DOT:
            self.calls.append(("dot", struct.unpack("<Q", mu.mem_read(x[0], 8))[0], x[1] & 0xFFFFFFFF))
            self.ret()
        elif pc == FINDCHILD:
            assert x[0] == SCREEN and x[2] == x[3] == 0
            self.calls.append(("find", x[1] & 0xFFFFFFFF))
            self.ret(self.children.get(x[1] & 0xFFFFFFFF, 0))
        elif pc == DYNCAST:
            assert (x[1], x[2], x[3]) == (TI_COMP, TI_LABEL, 0)
            self.ret(x[0] if x[0] in self.labels else 0)
        elif pc == ASSIGN:
            text = bytes(mu.mem_read(x[1], 64)).split(b"\0")[0]
            if len(text) < 23:
                mu.mem_write(x[0], text.ljust(23, b"\0") + bytes([len(text)]))
            else:
                mu.mem_write(HEAP + 0x10000, text + b"\0")
                mu.mem_write(x[0], struct.pack("<QQQ", HEAP + 0x10000, len(text), 0x40 | 1 << 63))
            self.ret(x[0])
        elif pc == SETTEXT:
            fmt = struct.unpack("<I", mu.mem_read(x[0] + 0x220, 4))[0] & 0xFFFFFF
            assert x[2] & 0xFFFFFF == fmt, "format bytes"
            self.calls.append(("text", x[0], self.string(x[1])[0]))
            mu.mem_write(x[1], bytes(24))              # moved into the label
            self.ret()
        elif pc == DELETE:
            self.calls.append(("delete", x[0]))
            self.ret()
        elif pc == HIDE:
            self.calls.append(("hide", x[0]))
            self.ret()

    def run(self, start, x0=0, x1=0, stop=None):
        mu = self.mu
        keep = {i: 0x2200 + i for i in range(20, 29)}
        for i, v in keep.items():
            mu.reg_write(X(i), v)
        mu.reg_write(X(19), SCREEN)
        mu.reg_write(X(29), STK - 0x100)
        mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x400)
        mu.reg_write(X(0), x0)
        mu.reg_write(X(1), x1)
        mu.reg_write(X(30), 0xDEAD0000)
        mu.emu_start(start, stop or 0xFFFFFFFFFFFF, count=2000)
        assert mu.reg_read(X(19)) == SCREEN and mu.reg_read(X(29)) == STK - 0x100
        assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x400
        for i, v in keep.items():
            assert mu.reg_read(X(i)) == v, i
        return self.calls


def run_links(site=None):
    for v in (1, 2):
        for k, a, _ in tool.CASES:
            g = Game(v, {}, site or tool.URLS["web"])
            g.labels = ()
            calls = g.run(a)
            want = site if site and k == "web" else tool.URLS[k]
            assert calls == [("ext", STK - 0x100 - 0x80, (want.encode(), True)), ("exit",)], (k, calls)
    g = Game(2, {})
    g.labels = ()
    assert g.run(tool.INVITE[0]) == [("open", MGR, b"PartyPlayLocalScreen"), ("exit",)]


def run_setup():
    for v in (1, 2):
        ids = LABEL_IDS + HIDE_IDS
        children = {cid: OBJ + 0x400 * i for i, cid in enumerate(ids)}
        g = Game(v, children)
        g.labels = tuple(children[i] for i in LABEL_IDS)
        back = tool.SETUP[0] + 4
        g.mu.mem_write(STK - 0x400, struct.pack("<Q", SCREEN))   # &this on the setup's stack
        calls = g.run(tool.SETUP[0], x0=STK - 0x400, x1=DOT_ID, stop=back)
        assert g.mu.reg_read(R.UC_ARM64_REG_PC) == back
        inv = {o: i for i, o in children.items()}
        texts = {inv[cl[1]]: cl[2] for cl in calls if cl[0] == "text"}
        want = tool.LABELS_V2 if v == 2 else tool.LABELS
        assert texts == {k: t.encode() for k, t in want.items()}, (v, texts)
        hidden = [inv[cl[1]] for cl in calls if cl[0] == "hide"]
        assert hidden == ([0x4E40] if v == 2 else [0x4E40, 0x4E3D]), (v, hidden)
        assert calls[0] == ("dot", SCREEN, DOT_ID), calls[0]
        assert not any(cl[0] in ("ext", "open", "delete", "exit") for cl in calls)
        # no children: only the lookups
        g = Game(v, {})
        g.labels = ()
        g.mu.mem_write(STK - 0x400, struct.pack("<Q", SCREEN))
        calls = g.run(tool.SETUP[0], x0=STK - 0x400, x1=DOT_ID, stop=back)
        assert [cl[0] for cl in calls] == ["dot"] + ["find"] * 6, calls


DEFAULT_SHA256 = {2: "56b71355403532d16a39380620a939c4bea06116b9982ee2c72c6d2b165dbb49",   # v1.0's bytes
                  1: "e877725a62e1b2bbedc41a7e09a90d3d19d4c102df071dec057d6e0d87bca09b"}
SITE = "https://rr3.example.org/" + "a" * 23          # 47 characters: the limit


def site_url():
    assert len(SITE) == tool.WEB_URL_MAX == 47
    for v in (2, 1):
        assert u.default_sha256(tool, u.args(community_version=v)) == DEFAULT_SHA256[v], v
        assert u.default_sha256(tool, u.args(community_version=v, site_url=tool.URLS["web"])) == DEFAULT_SHA256[v]
        name = "community@v2" if v == 2 else "community"
        d = u.round_trip(tool, u.args(community_version=v, site_url=SITE), f"{name} url={SITE}")
        c.patch(tool, d, ["community"], u.args(community_version=v, site_url=SITE))
        assert tool.web_url(d) == SITE
        assert tool.URLS["web"].encode() not in c.get(d, tool.CAVE, tool.SLOT_END - tool.CAVE), "old URL left"
        for bad in (SITE + "a", "https://", "https:///x", "rr3.example.org", "https://a b"):
            u.refuses(lambda: c.patch(tool, d, ["community"], u.args(community_version=v, site_url=bad)), bad)
        assert c.contents(tool, d) == f"{name} url={SITE}", "written on a refusal"
        c.patch(tool, d, ["community"], u.args(community_version=v))      # back to the default
        assert c.contents(tool, d) == name and tool.web_url(d) == tool.URLS["web"]
        c.patch(tool, d, ["community"], u.args(community_version=v, site_url=SITE))
        c.put(d, tool.URL_AT + 3, b"\x01")                                # a slot that isn't a URL
        assert c.contents(tool, d) is None
    run_links(SITE)
    print(f"  --site-url: default bytes pinned (v1, v2); {SITE} (47, the limit) round trip and opened; "
          "48 and bad URLs refused")


def real_file(path):
    d = open(path, "rb").read()
    for a, o, _ in tool.Community().sites:
        assert c.get(d, a, len(o)) == o, hex(a)
    assert c.get(d, tool.INVITE[0], 4) == tool.INVITE[1]
    assert c.get(d, PP_NAME, 21) == b"PartyPlayLocalScreen\0"
    assert not any(c.get(d, tool.CAVE, tool.SLOT_END - tool.CAVE)), "cave not zero"


def main():
    u.round_trip(tool, u.args(), "community@v2")
    u.round_trip(tool, u.args(community_version=1), "community")
    u.foreign(tool)
    versions()
    site_words()
    run_links()
    run_setup()
    site_url()
    if len(sys.argv) > 1:
        real_file(sys.argv[1])
        print("  (i00 sites, cave and the Party Play name checked)")
    print("rr3_ios_community_test: OK")


if __name__ == "__main__":
    main()
