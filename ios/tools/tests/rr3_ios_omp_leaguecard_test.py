#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_omp_leaguecard.py (the iOS port of
tools/rr3_omp_leaguecard.py v6, v7 and v8, `omp-leaguecard@v6` / `@v7` /
`@v8`, issues #961, #1109, #1584) on a synthetic file, then runs the new code and i00's own code around each
site in an arm64 emulator (unicorn). i00's words are read from the i00
file and written below. No game file needed.

- the tool: i00 bytes read as original; patching gives
  'omp-leaguecard@v7' (default) or '@v6' (--version 6), v6 <-> v7 both
  ways; --restore gives the original bytes back; a file
  with a site overwritten is refused; every hook reaches its routine; the
  code is inside A1 (0x101ae2870..0x101ae2ffc, last word zero) and A2
  (0x102b525b0..0x102b52a00); the embedded code is what the asm file builds
  (when llvm-mc, ld.lld and llvm-objcopy are installed), for both asm
  files; v7: the two hooks reach load_tab / rooms_tap, the code and URL
  slot end inside A1 with 0x101ae2ffc zero, the default and a --rooms-url
  URL are written and read back, unusable URLs refused;
- v8: refused on a file without prr-login@v5 (rr3_ios_prr_login.py v1.3),
  written over it (any --url-base), v6 <-> v7 <-> v8 and restore; only
  rooms_tap's `bl open_rooms` changes in v7's code, open_rooms_login after
  the URL slot (0x101ae2ffc still zero) is what
  asm/rr3_ios_omp_leaguecard_rooms_login.s builds; v7's default bytes
  still pinned;
- v7's tab-bar load in i00's constructor (0x1001bca0c..0x1001bca28): ours
  into the card (one load) when present, else ours then EA's
  OnlineMultiplayerTopBarButton.xml with the same x0 and x2; w0 at the
  `cbz w0` is the last load's; x19 / x20 / sp kept; i00 and v6 load EA's
  once;
- v7's ROOMS tap (id 1700000030): cc::LaunchInternalBrowser 0x10170a980
  called once with long iOS std::strings over the URL and "ROOMS", then
  the handler's exit with sp, x19 and x29 unchanged; i00 and v6 open
  nothing; every other tap as v6, for v6, v7 and v8;
- v8's ROOMS tap: login_rooms (0x102b50f54) called once; WebBrowserManager
  (core [0x103287ff0] vfunc +0x30) +0xa9 set -> nothing else opens; 0, no
  browser or no core -> v7's open_rooms (the URL and "ROOMS"); then the
  handler's exit with sp, x19 and x29 unchanged;
- no byte shared with any other tool of rr3_ios_build.TOOLS patched
  i15-style (debug-menu settings v12, trim v17, every port incl. prr-tile
  and no-gplay's update, every tool patched):
  v6 and v7 written, switched and restored over them leave theirs as they
  were;
- fill, with a fake layout (find by name = vtable +0x30) and stubs at
  SETTEXT, SETVIS, SETSPRITE, COUNT, NOW, GETTEXT and TRACK (each stub
  scrambles x1..x17 like a real call):
  - synced: row n's label 1 = part n-1 of field 18 (short and long iOS
    std::string, fewer parts), labels 2-4 = its tracks by the row's ids
    (GETTEXT of the track's name key, short and long; id 0 or no track:
    ""), 5-6 hidden; the four counter digits; locks (frame, races-left
    text with the count and the previous league's letter, single and
    plural, 0 = LEAGUE LOCKED; the rect images); the timer "2d 3h 4m";
    the return value is COUNT(omp, the player's league);
  - not synced: every label hidden, no lock, no timer;
  - today's layout (no LEAGUE_LEFT_RECT_1): nothing set, the count returned;
  - sp and x19..x28 unchanged;
- the tap handler, i00's own code 0x1001bd548..0x1001bd60c with the real
  ids: i00 sends EA's buttons to the handler's end; patched, a league row
  starts Race Now (0x1001bd75c) with omp+0x1a8 = 4 - n unless locked or
  not synced, EVENT SELECT / LEADERBOARD go to today's tabs, other names
  to the end; today's ids are unchanged; short and long names; ids above
  and below the tree's split;
- the card setup's load (0x1001bd0cc..0x1001bd0e4): i00 loads today's;
  patched loads ours, then today's (same component, x2 = card+0x220) only
  when ours left the component without children;
- today's fill (0x1001be3a4..0x1001be3b0): the car list gets the player's
  league (field 32 when 1..3, else 1); x0 and x8 as in i00;
- the draw site (0x1001beb38..0x1001beb44) reaches fill and returns the count;
- race start (0x100458f48, Android 0xf7f60c): i00 hands a non-empty field
  18 to the sponsorship call; patched always takes the default path, and
  a long copy is freed.
It does not draw a card; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_omp_leaguecard_test.py (needs unicorn)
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
import rr3_ios_common as c  # noqa: E402
import rr3_ios_omp_leaguecard as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_omp_leaguecard.s")
ASM_ROOMS = os.path.join(HERE, "..", "asm", "rr3_ios_omp_leaguecard_rooms.s")
ASM_ROOMS_LOGIN = os.path.join(HERE, "..", "asm", "rr3_ios_omp_leaguecard_rooms_login.s")
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731
SP, PC = A.UC_ARM64_REG_SP, A.UC_ARM64_REG_PC

# i00's code (read from the i00 file)
TAP_AT = 0x1001BD548                   # ldr w8, [x0, #0x34] .. the invite branch's cbz
TAP_CODE = bytes.fromhex(
    "083440b9a9fe89520966ab721f01096bec030054e90199524950aa721f01096ba0070054093b92528965ab721f01096b"
    "c00a005489fd89520966ab721f01096b411c0054684242b91f05007121130054a8835ef8c94c01b0291145f9290140f9"
    "3f0108eb611c0054c11d01f021d43c91c21d01f0427c3e9140008052fd7b47a9f44f46a9ff030291538efa17c9fe8952"
    "0966ab721f01096b40060054c9c597522966ab721f01096b600b0054294f8e52498aab721f01096b81180054d0ddfa97"
    "401800b4")
LIST_AT, LIST_CODE = 0x1001BE3A4, bytes.fromhex("00f441f9e863019121008052e3400a94")
DRAW_AT, DRAW_CODE = 0x1001BEB38, bytes.fromhex("60f641f92100805262400a94")
SETUP_AT, SETUP_CODE = 0x1001BD0CC, bytes.fromhex("602a41f9c11d01f021d43a9162820891c5e70d94602e41f9")
TAB_AT, TAB_CODE = 0x1001BCA0C, bytes.fromhex("888208919f0200f1e203889ae11d019021b4399174e90d9440010034")
SPONSOR_AT = 0x100458F48
SPONSOR_CODE = bytes.fromhex(
    "ff0301d1f44f02a9fd7b03a9fdc3009108fcc4394803f83708a004910001c03de003803d080940f9e80b00f908fd78d3"
    "091d0013ea0740f93f01007148b1889a080300b47f5d0b94e85fc039e90340f91f010071e803009121b1889a020080d2"
    "36610b94e85fc039e804f837fd7b43a9f44f42a9ff030191c0035fd6018852a9e00300915e11ef97e85f4039091d0013"
    "ea0740f93f01007148b1889a48fdffb5d46f01b094823991880240f9084140910041029101008052082cef97f30300aa"
    "f404f2972256f097e10300aae00313aaa402f297c00000b5880240f9084140910041029101008052063bef97f30300aa"
    "545d0b94e10313aaef5e0b94e85fc03968fbff36e00340f9ae5f7894fd7b43a9f44f42a9ff030191c0035fd6")
assert TAB_CODE[T.TAB_LOAD - TAB_AT:][:4] == T.sites(7)[-3][1]
for a, old, _ in T.SITES[:7]:
    for at, code in ((TAP_AT, TAP_CODE), (LIST_AT, LIST_CODE), (DRAW_AT, DRAW_CODE),
                     (SETUP_AT, SETUP_CODE), (SPONSOR_AT, SPONSOR_CODE), (TAB_AT, TAB_CODE)):
        if at <= a < at + len(code):
            assert code[a - at:a - at + 4] == old, hex(a)

SETTEXT, SETVIS, SETSPRITE = 0x10053779C, 0x100500D1C, 0x10051AE24
NOW, TIME_PTR, GETTEXT = 0x100745B04, 0x103252C58, 0x1000662CC
TRACK, TRACKS_PTR = 0x10074FB7C, 0x103252C80
TODAY, TODAY_NAME = 0x102578EB5, b"online_multiplayer/OnlineMultiplayerLandingCardActive.xml"
OURS = b"online_multiplayer/PRR_OMPLeagueCard.xml"
EA_TOPBAR, EA_TOPBAR_NAME = 0x102578E6D, b"online_multiplayer/OnlineMultiplayerTopBarButton.xml"
OURS_TOPBAR = b"online_multiplayer/PRR_OMPTopBar.xml"
BROWSER = 0x10170A980
TAB_EVENT, INVITE, TAB_LB, MAIN_BTN, TAP_EXIT = 0x1001BD58C, 0x1001BD604, 0x1001BD6A8, 0x1001BD75C, 0x1001BD910
CASE_A, CASE_B = 0x1001BD65C, 0x1001BD6D0          # today's two other branches

HEAP, STACK, FIND_STUB, RET = 0x20000000, 0x21000000, 0x22000000, 0x22001000
CARD, OMP, ROOT, VT = 0x20000000, 0x20010000, 0x20020000, 0x20030000
COMP0, STR0 = 0x20100000, 0x20400000
TIME_OBJ, TRACKS_OBJ = 0x20800000, 0x20810000
STUBS = (SETTEXT, SETVIS, SETSPRITE, NOW, GETTEXT, TRACK, 0x10044ECC8, 0x100536FF0, BROWSER, T.LOGIN_ROOMS)
CC_INSTANCE = 0x103287FF0              # cc::Cloudcell core pointer (as 0x10170a9a0)
CORE, CORE_VT, WB, WBGET = 0x20900000, 0x20901000, 0x20902000, FIND_STUB + 0x800


def cstr(mu, a):
    out = b""
    while True:
        ch = bytes(mu.mem_read(a, 64))
        k = ch.find(b"\0")
        if k >= 0:
            return out + ch[:k]
        out, a = out + ch, a + 64


def std_read(mu, a):
    """an iOS libc++ std::string"""
    if mu.mem_read(a + 0x17, 1)[0] & 0x80:
        ptr, n = struct.unpack("<QQ", mu.mem_read(a, 16))
        return bytes(mu.mem_read(ptr, n))
    return bytes(mu.mem_read(a, mu.mem_read(a + 0x17, 1)[0]))


class Mem:
    def __init__(self, mu, base):
        self.mu, self.at = mu, base

    def put(self, b):
        a = self.at
        self.mu.mem_write(a, b)
        self.at += (len(b) + 16) & ~15
        return a


def std_write(mu, a, s, heap):
    """write an iOS std::string at a (long when over 22 characters)"""
    if len(s) > 22:
        p = heap.put(s + b"\0")
        mu.mem_write(a, struct.pack("<QQQ", p, len(s), (1 << 63) | (len(s) + 1)))
    else:
        mu.mem_write(a, s + bytes(23 - len(s)) + bytes([len(s)]))


def machine(patched, url=T.ROOMS_URL):
    """patched: False (i00), 6, 7, or True (the default version)."""
    ver = T.LATEST if patched is True else patched
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    pages = {a & ~0xFFFF for a in (TAP_AT, LIST_AT, DRAW_AT, SETUP_AT, SPONSOR_AT, T.CAVE_A, T.CAVE_B,
                                   TODAY, TIME_PTR, 0x103251E60, CC_INSTANCE) + STUBS}
    pages |= {a & ~0xFFFF for a in (0x100730588, 0x100731480, 0x10001D544, 0x100024020, 0x1000DA3D8,
                                    0x10006E894, 0x1000D9AA8, 0x100027C48, 0x100730BFC, 0x102270F08)}
    for p in pages:
        mu.mem_map(p, 0x10000)
    mu.mem_map(HEAP, 0x1000000)
    mu.mem_map(STACK, 0x100000)
    mu.mem_map(FIND_STUB, 0x10000)
    for at, code in ((TAP_AT, TAP_CODE), (LIST_AT, LIST_CODE), (DRAW_AT, DRAW_CODE),
                     (SETUP_AT, SETUP_CODE), (SPONSOR_AT, SPONSOR_CODE), (TAB_AT, TAB_CODE)):
        mu.mem_write(at, code)
    if ver:
        for a, _, new in T.sites(ver, url):
            mu.mem_write(a, new)
    mu.mem_write(TODAY, TODAY_NAME + b"\0")
    mu.mem_write(EA_TOPBAR, EA_TOPBAR_NAME + b"\0")
    mu.mem_write(TIME_PTR, struct.pack("<Q", TIME_OBJ))
    mu.mem_write(TRACKS_PTR, struct.pack("<Q", TRACKS_OBJ))
    mu.reg_write(SP, STACK + 0x80000)
    return mu


def scramble(mu):
    for i in range(1, 18):
        mu.reg_write(X(i), 0xBAD00000 + i)


class Gui:
    """The fake world fill runs in."""

    def __init__(self, mu, names, counts, now, texts, tracks):
        self.mu, self.counts, self.now, self.texts, self.tracks = mu, counts, now, texts, tracks
        self.comp = {n: COMP0 + 0x1000 * i for i, n in enumerate(names)}
        self.name_of = {v: k for k, v in self.comp.items()}
        self.text, self.vis, self.sprite, self.count_calls = {}, {}, {}, []
        self.heap = Mem(mu, STR0)
        self.keys = {}
        mu.mem_write(ROOT, struct.pack("<Q", VT))
        mu.mem_write(VT + 0x30, struct.pack("<Q", FIND_STUB))
        mu.mem_write(CARD + T_ROOT, struct.pack("<Q", ROOT))
        mu.mem_write(CARD + T_OMP, struct.pack("<Q", OMP))
        self.track_obj = {}
        for i, (tid, key) in enumerate(tracks.items()):
            obj = 0x20900000 + 0x1000 * i
            std_write(mu, obj + 0x398, key, self.heap)
            self.track_obj[tid] = obj
        mu.hook_add(UC_HOOK_CODE, self.hook)

    def ret(self, x0):
        mu = self.mu
        scramble(mu)
        mu.reg_write(X(0), x0)
        mu.reg_write(PC, mu.reg_read(X(30)))

    def hook(self, mu, addr, size, _):
        if addr == FIND_STUB:
            assert mu.reg_read(X(0)) == ROOT and mu.reg_read(X(2)) & 0xFFFFFFFF == 0 \
                and mu.reg_read(X(3)) & 0xFFFFFFFF == 0
            self.ret(self.comp.get(cstr(mu, mu.reg_read(X(1))).decode(), 0))
        elif addr == SETTEXT:
            lab = mu.reg_read(X(0))
            if lab:
                self.text[self.name_of[lab]] = std_read(mu, mu.reg_read(X(1))).decode()
            self.ret(0)
        elif addr == SETVIS:
            lab, v = mu.reg_read(X(0)), mu.reg_read(X(1)) & 0xFFFFFFFF
            assert lab and v in (0, 1)
            self.vis[self.name_of[lab]] = v
            self.ret(0)
        elif addr == SETSPRITE:
            lab = mu.reg_read(X(0))
            assert lab
            self.sprite[self.name_of[lab]] = cstr(mu, mu.reg_read(X(1))).decode()
            self.ret(0)
        elif addr == 0x10044ECC8:                     # COUNT
            assert mu.reg_read(X(0)) == OMP
            lg = mu.reg_read(X(1)) & 0xFFFFFFFF
            self.count_calls.append(lg)
            self.ret(self.counts.get(lg, 0) & 0xFFFFFFFF)
        elif addr == NOW:
            assert mu.reg_read(X(0)) == TIME_OBJ and mu.reg_read(X(1)) & 0xFFFFFFFF == 1
            self.ret(self.now)
        elif addr == GETTEXT:
            key = cstr(mu, mu.reg_read(X(0)))
            if key in self.texts:
                if key not in self.keys:
                    self.keys[key] = self.heap.put(self.texts[key] + b"\0")
                self.ret(self.keys[key])
            else:
                self.ret(mu.reg_read(X(0)))           # the key itself, as the game
        elif addr == TRACK:
            assert mu.reg_read(X(0)) == TRACKS_OBJ
            self.ret(self.track_obj.get(mu.reg_read(X(1)) & 0xFFFFFFFF, 0))


T_ROOT, T_OMP = 0x250, 0x3E8


def names(rows=True):
    n = ["HEADER_TIME_LEFT"]
    if rows:
        for r in (1, 2, 3):
            n += [f"LEAGUE_CAR_NAME_{r}_{m}" for m in range(1, 7)]
            n += [f"LEAGUE_RACING_COUNT_{r}_{k}" for k in range(1, 5)]
            n += [f"LEAGUE_LEFT_RECT_{r}", f"LEAGUE_RIGHT_RECT_{r}", f"LEAGUE_UNLOCK_TEXT_{r}"]
            if r > 1:
                n.append(f"LEAGUE_UNLOCK_FRAME_{r}")
    return n


TEXTS = {
    b"GAMETEXT_OMP_LEAGUE_LOCKED": b"LEAGUE LOCKED",
    b"GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE": b"FINISH [nCount] MORE RACES IN [sLeague] LEAGUE",
    b"GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE_SINGLE": b"FINISH 1 MORE RACE IN [sLeague] LEAGUE",
    b"TRK_BRANDS": b"Brands Hatch",
    b"TRK_SPA_LONG_KEY_NAME_OVER_22": b"Circuit de Spa-Francorchamps",
}
TRACKS = {5: b"TRK_BRANDS", 9: b"TRK_SPA_LONG_KEY_NAME_OVER_22", 11: b"TRK_NO_TEXT"}


def run_fill(synced=True, rows=True, field18=b"NASCAR 2023|GT3 CUP|HYPER", f41=None, ids=None,
             league=2, period=7 * 86400, sync=1000000, left=2 * 86400 + 3 * 3600 + 4 * 60 + 5):
    mu = machine(True)
    counts = {1: 1234, 2: 7, 3: 123456}
    g = Gui(mu, names(rows), counts, sync + period - left, TEXTS, TRACKS)
    mu.mem_write(OMP + 0x1CC, struct.pack("<I", 4 if synced else 0))
    # field 41: bit 1 (B) and bit 2 (A) locked; races left: byte 1 = 7 (B), byte 2 = 1 (A)
    mu.mem_write(OMP + 0x80, struct.pack("<I", f41 if f41 is not None else 0x00010706))
    idb = ids or {0x83: 5, 0x87: 9, 0x8B: 0, 0x88: 11, 0x89: 5, 0x8A: 77, 0x84: 9, 0x85: 9, 0x86: 5}
    for off, tid in idb.items():
        mu.mem_write(OMP + off, bytes([tid]))
    std_write(mu, OMP + 0x128, field18, g.heap)
    mu.mem_write(OMP + 0x100, struct.pack("<I", period))
    mu.mem_write(OMP + 0x26C, struct.pack("<I", sync))
    mu.mem_write(OMP + 0x1A8, struct.pack("<i", league))
    saved = {i: 0x5A5A0000 + i for i in range(20, 29)}
    for i, v in saved.items():
        mu.reg_write(X(i), v)
    mu.reg_write(X(19), CARD)
    mu.reg_write(X(29), 0x7777)
    mu.reg_write(X(0), OMP)
    mu.reg_write(X(1), 1)
    mu.reg_write(X(30), RET)
    sp = mu.reg_read(SP)
    mu.emu_start(T.FILL, RET, count=2000000)
    assert mu.reg_read(SP) == sp
    assert {i: mu.reg_read(X(i)) for i in range(20, 29)} == saved
    assert mu.reg_read(X(19)) == CARD and mu.reg_read(X(29)) == 0x7777
    g.result = mu.reg_read(X(0)) & 0xFFFFFFFF
    return g


def fill_test():
    g = run_fill()
    tx, vis, spr = g.text, g.vis, g.sprite
    titles = ["NASCAR 2023", "GT3 CUP", "HYPER"]
    tracks = {1: ["Brands Hatch", "Circuit de Spa-Francorchamps", ""],      # C: 0x83, 0x87, 0x8b
              2: ["TRK_NO_TEXT", "Brands Hatch", ""],                       # B: 0x88..0x8a (77: no track)
              3: ["Circuit de Spa-Francorchamps"] * 2 + ["Brands Hatch"]}   # A: 0x84..0x86
    for r in (1, 2, 3):
        assert tx[f"LEAGUE_CAR_NAME_{r}_1"] == titles[r - 1], (r, tx)
        for m in (2, 3, 4):
            assert tx[f"LEAGUE_CAR_NAME_{r}_{m}"] == tracks[r][m - 2], (r, m, tx)
        for m in range(1, 7):
            assert vis[f"LEAGUE_CAR_NAME_{r}_{m}"] == (1 if m <= 4 else 0)
        n = {1: 123456, 2: 7, 3: 1234}[r]
        digits = f"{min(n, 9999):04d}"
        for k in range(1, 5):
            assert spr[f"LEAGUE_RACING_COUNT_{r}_{k}"] == f"online_multiplayer/spinner_{digits[k - 1]}.png"
    img = {1: "c_clss_rect.png", 2: "locked_clss_rect_copy.png", 3: "locked_clss_rect_copy.png"}
    for r in (1, 2, 3):
        for side in ("LEFT", "RIGHT"):
            assert spr[f"LEAGUE_{side}_RECT_{r}"] == "online_multiplayer/" + img[r]
    assert vis["LEAGUE_UNLOCK_FRAME_2"] == 1 and vis["LEAGUE_UNLOCK_FRAME_3"] == 1
    assert tx["LEAGUE_UNLOCK_TEXT_2"] == "FINISH 7 MORE RACES IN C LEAGUE", tx
    assert tx["LEAGUE_UNLOCK_TEXT_3"] == "FINISH 1 MORE RACE IN B LEAGUE", tx
    assert "LEAGUE_UNLOCK_TEXT_1" not in tx
    assert tx["HEADER_TIME_LEFT"] == "2d 3h 4m", tx
    assert g.result == 7 and g.count_calls[-1] == 2           # the player's league (2 = B)

    g = run_fill(f41=0x00000004, league=0)                    # A locked, no count; B open
    assert g.vis["LEAGUE_UNLOCK_FRAME_2"] == 0 and g.vis["LEAGUE_UNLOCK_FRAME_3"] == 1
    assert g.text["LEAGUE_UNLOCK_TEXT_3"] == "LEAGUE LOCKED" and "LEAGUE_UNLOCK_TEXT_2" not in g.text
    assert g.sprite["LEAGUE_LEFT_RECT_2"] == "online_multiplayer/b_clss_rect_copy.png"
    assert g.sprite["LEAGUE_LEFT_RECT_3"] == "online_multiplayer/locked_clss_rect_copy.png"
    assert g.result == 1234 and g.count_calls[-1] == 1        # league 0 -> 1, as i00

    g = run_fill(field18=b"C|B|A")
    assert [g.text[f"LEAGUE_CAR_NAME_{r}_1"] for r in (1, 2, 3)] == ["C", "B", "A"]
    g = run_fill(field18=b"ONLY ONE TITLE HERE, LONG")
    assert [g.text[f"LEAGUE_CAR_NAME_{r}_1"] for r in (1, 2, 3)] == ["ONLY ONE TITLE HERE, LONG", "", ""]
    g = run_fill(field18=b"")
    assert [g.text[f"LEAGUE_CAR_NAME_{r}_1"] for r in (1, 2, 3)] == ["", "", ""]
    g = run_fill(field18=b"X" * 60)
    assert g.text["LEAGUE_CAR_NAME_1_1"] == "X" * 47

    g = run_fill(synced=False)
    assert all(g.vis[f"LEAGUE_CAR_NAME_{r}_{m}"] == 0 for r in (1, 2, 3) for m in range(1, 7))
    assert not any(k.startswith("LEAGUE_CAR_NAME") for k in g.text)
    assert g.vis["LEAGUE_UNLOCK_FRAME_2"] == 0 and g.vis["LEAGUE_UNLOCK_FRAME_3"] == 0
    assert "HEADER_TIME_LEFT" not in g.text
    assert g.sprite["LEAGUE_LEFT_RECT_3"] == "online_multiplayer/b_clss_rect_copy_2.png"

    g = run_fill(rows=False)                                  # today's layout
    assert not g.text and not g.vis and not g.sprite and g.result == 7 and g.count_calls == [2]

    g = run_fill(left=-50)                                    # window closed: 0d 0h 0m
    assert g.text["HEADER_TIME_LEFT"] == "0d 0h 0m"
    print("  fill: titles, tracks, counters, locks and races left, timer, count; unsynced; today's layout")


def tap(patched, ident, name, synced=True, f41=0, omp=True, opened=None, url=T.ROOMS_URL,
        login_opens=False, browser=True, core=True):
    """login_opens: v8's login_rooms opens the browser (WebBrowserManager +0xa9 = 1);
    browser / core: False = vfunc +0x30 returns 0 / no core."""
    mu = machine(patched, url)
    mu.mem_write(CC_INSTANCE, struct.pack("<Q", CORE if core else 0))
    mu.mem_write(CORE, struct.pack("<Q", CORE_VT))
    mu.mem_write(CORE_VT + 0x30, struct.pack("<Q", WBGET))
    mu.mem_write(WB + 0xA0, bytes(0x20))
    heap = Mem(mu, STR0)
    comp = COMP0
    mu.mem_write(comp + 0x34, struct.pack("<I", ident))
    std_write(mu, comp + 0x38, name, heap)
    mu.mem_write(CARD + T_OMP, struct.pack("<Q", OMP if omp else 0))
    mu.mem_write(OMP + 0x1CC, struct.pack("<I", 4 if synced else 0))
    mu.mem_write(OMP + 0x80, struct.pack("<I", f41))
    mu.mem_write(OMP + 0x1A8, struct.pack("<i", 9))
    mu.reg_write(X(0), comp)
    mu.reg_write(X(19), CARD)
    mu.reg_write(X(29), 0x29292929)
    sp = mu.reg_read(SP)
    opened = [] if opened is None else opened
    stops = {TAB_EVENT: "event", INVITE: "invite", TAB_LB: "lb", MAIN_BTN: "main", TAP_EXIT: "exit",
             CASE_A: "a", CASE_B: "b"}
    end = []

    def hook(mu, addr, size, _):
        if addr == BROWSER:                         # cc::LaunchInternalBrowser(&url, &title)
            assert mu.reg_read(SP) % 16 == 0
            x0, x1 = mu.reg_read(X(0)), mu.reg_read(X(1))
            assert mu.mem_read(x0 + 0x17, 1)[0] & 0x80 and mu.mem_read(x1 + 0x17, 1)[0] & 0x80   # long
            opened.append((std_read(mu, x0), std_read(mu, x1)))
            scramble(mu)
            mu.reg_write(PC, mu.reg_read(X(30)))
        elif addr == T.LOGIN_ROOMS:                 # prr-login@v5's login_rooms
            assert mu.reg_read(SP) % 16 == 0
            opened.append("login_rooms")
            if login_opens:
                mu.mem_write(WB + 0xA9, b"\x01")
            scramble(mu)
            mu.reg_write(PC, mu.reg_read(X(30)))
        elif addr == WBGET:                         # core vfunc +0x30: cc::WebBrowserManager
            assert mu.reg_read(X(0)) == CORE
            scramble(mu)
            mu.reg_write(X(0), WB if browser else 0)
            mu.reg_write(PC, mu.reg_read(X(30)))
        elif addr in stops:
            end.append(stops[addr])
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(TAP_AT, 0, count=2000)
    assert len(end) == 1 and mu.reg_read(X(19)) == CARD, end
    assert mu.reg_read(SP) == sp and mu.reg_read(X(29)) == 0x29292929
    return end[0], struct.unpack("<i", mu.mem_read(OMP + 0x1A8, 4))[0]


def tap_test():
    for v in (6, 7, 8):
        tap_cases(v)
    rooms = T.ROOMS_ID
    for v in (False, 6):
        got = []
        assert tap(v, rooms, b"PRR_ROOMS_BTN", opened=got)[0] == "exit" and got == [], v
    got = []
    assert tap(7, rooms, b"PRR_ROOMS_BTN", opened=got)[0] == "exit"
    assert got == [(T.ROOMS_URL.encode(), b"ROOMS")], got
    got = []
    url = "https://example.org/" + "r" * 107                  # 127 characters, the most
    assert tap(7, rooms, b"X", opened=got, url=url)[0] == "exit" and got == [(url.encode(), b"ROOMS")]
    got = []
    assert tap(7, rooms + 1, b"PRR_ROOMS_BTN", opened=got)[0] == "exit" and got == []   # by id, not name
    assert tap(7, rooms, b"ONLINE_MP_LEAGUE_BTN_1")[0] == "exit"   # the id wins
    print("  v7 ROOMS tap: the internal browser with the URL and \"ROOMS\", then the handler's exit; "
          "i00 and v6 open nothing")
    # v8: login_rooms; the public page only when the browser didn't open
    public = (T.ROOMS_URL.encode(), b"ROOMS")
    for kw, want in ((dict(login_opens=True), ["login_rooms"]),
                     (dict(), ["login_rooms", public]),
                     (dict(browser=False), ["login_rooms", public]),
                     (dict(core=False), ["login_rooms", public])):
        got = []
        assert tap(8, rooms, b"PRR_ROOMS_BTN", opened=got, **kw)[0] == "exit", kw
        assert got == want, (kw, got)
    got = []
    assert tap(8, rooms, b"X", opened=got, url=url)[0] == "exit" and got == ["login_rooms", (url.encode(), b"ROOMS")]
    got = []
    assert tap(8, rooms + 1, b"PRR_ROOMS_BTN", opened=got, login_opens=True)[0] == "exit" and got == []
    print("  v8 ROOMS tap: login_rooms; browser open (+0xa9) -> done, else (or no browser / core) v7's "
          "public page; then the handler's exit")


def tap_cases(patched):
    ea = 0x52931234                                           # EA's 2018 buttons are 0x5293....
    for n in (1, 2, 3):
        name = f"ONLINE_MP_LEAGUE_BTN_{n}".encode()
        assert tap(False, ea, name) == ("exit", 9)
        assert tap(patched, ea, name) == ("main", 4 - n)
        assert tap(patched, 0x5D000000, name) == ("main", 4 - n)  # an id above the split
        assert tap(patched, ea, name, f41=1 << (n - 1)) == ("exit", 9)
        assert tap(patched, ea, name, synced=False) == ("exit", 9)
        assert tap(patched, ea, name, omp=False)[0] == "exit"
    assert tap(patched, ea, b"ONLINE_MP_LEAGUE_BTN_2", f41=0x0705) == ("main", 2)   # only bit 1 counts for B
    for bad in (b"ONLINE_MP_LEAGUE_BTN_4", b"ONLINE_MP_LEAGUE_BTN_0", b"ONLINE_MP_LEAGUE_BTN_12",
                b"ONLINE_MP_LEAGUE_BTN_", b"OTHER", b"ONLINE_MP_LEADERBOARD_BTNX", b""):
        assert tap(patched, ea, bad) == ("exit", 9), bad
    assert tap(patched, ea, b"ONLINE_MP_LEADERBOARD_BTN")[0] == "lb"            # 25 characters: long
    assert tap(patched, ea, b"ONLINE_MP_EVENT_SELECT_BTN")[0] == "event"        # 26: long
    assert tap(False, ea, b"ONLINE_MP_EVENT_SELECT_BTN")[0] == "exit"
    for patched in (False, patched):
        assert tap(patched, 0x5B304FEC, b"X")[0] == "event"
        assert tap(patched, 0x5C527279, b"X")[0] == "invite"
        assert tap(patched, 0x5B304FF6, b"X")[0] == "lb"
        assert tap(patched, 0x5B31BE2E, b"X")[0] == "main"
        assert tap(patched, 0x5282C80F, b"X")[0] == "a"
        assert tap(patched, 0x5B2C91D8, b"X")[0] == "b"
        assert tap(patched, 0x5D000000, b"X")[0] == "exit"
    print(f"  v{patched} taps: rows play their league (locks, sync), EA's tabs, today's ids unchanged")


def setup(patched, ours_present):
    mu = machine(patched)
    comp = COMP0
    mu.mem_write(CARD + T_ROOT, struct.pack("<Q", comp))
    calls = []

    def hook(mu, addr, size, _):
        if addr == 0x100536FF0:
            nm = cstr(mu, mu.reg_read(X(1)))
            calls.append((mu.reg_read(X(0)), nm, mu.reg_read(X(2))))
            if nm == OURS and ours_present or nm == TODAY_NAME:
                mu.mem_write(comp + 0x118, struct.pack("<QQ", 0x100, 0x108))
            scramble(mu)
            mu.reg_write(X(0), 1)
            mu.reg_write(PC, mu.reg_read(X(30)))
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.reg_write(X(19), CARD)
    mu.reg_write(X(30), 0xDEAD)
    mu.emu_start(SETUP_AT, SETUP_AT + len(SETUP_CODE) - 4, count=500)
    return calls


def setup_test():
    x2 = CARD + 0x220
    assert setup(False, True) == [(COMP0, TODAY_NAME, x2)]
    assert setup(True, True) == [(COMP0, OURS, x2)]
    assert setup(True, False) == [(COMP0, OURS, x2), (COMP0, TODAY_NAME, x2)]
    print("  load: ours, today's only when ours is missing (same component and x2)")


def tab_load(patched, ours_present):
    mu = machine(patched)
    arg = 0x20050000
    calls = []

    def hook(mu, addr, size, _):
        if addr == 0x100536FF0:
            nm = cstr(mu, mu.reg_read(X(1)))
            calls.append((mu.reg_read(X(0)), nm, mu.reg_read(X(2))))
            if nm == OURS_TOPBAR and ours_present or nm == EA_TOPBAR_NAME:
                mu.mem_write(CARD + 0x118, struct.pack("<QQ", 0x100, 0x108))
            scramble(mu)
            mu.reg_write(X(0), 0x100 + len(calls))           # w0 of the n-th load
            mu.reg_write(PC, mu.reg_read(X(30)))
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.reg_write(X(0), CARD)
    mu.reg_write(X(19), CARD)
    mu.reg_write(X(20), arg)
    mu.reg_write(X(30), 0xDEAD)
    sp = mu.reg_read(SP)
    mu.emu_start(TAB_AT, TAB_AT + len(TAB_CODE) - 4, count=500)     # stops at the cbz w0
    assert mu.reg_read(X(19)) == CARD and mu.reg_read(X(20)) == arg and mu.reg_read(SP) == sp
    assert mu.reg_read(X(0)) & 0xFFFFFFFF == 0x100 + len(calls)
    return calls


def tab_test():
    x2 = 0x20050000 + 0x220
    for v in (False, 6):
        assert tab_load(v, True) == [(CARD, EA_TOPBAR_NAME, x2)], v
    assert tab_load(7, True) == [(CARD, OURS_TOPBAR, x2)]
    assert tab_load(7, False) == [(CARD, OURS_TOPBAR, x2), (CARD, EA_TOPBAR_NAME, x2)]
    print("  v7 tab bar: PRR_OMPTopBar, EA's only when ours is missing (same card and x2, last w0)")


def today_list(patched, league):
    mu = machine(patched)
    mu.mem_write(CARD + T_OMP, struct.pack("<Q", OMP))
    mu.mem_write(OMP + 0x1A8, struct.pack("<i", league))
    mu.reg_write(X(0), CARD)
    sp = mu.reg_read(SP)
    mu.emu_start(LIST_AT, LIST_AT + 12, count=100)
    assert mu.reg_read(X(0)) == OMP and mu.reg_read(X(8)) == sp + 0x58
    return mu.reg_read(X(1)) & 0xFFFFFFFF


def list_test():
    for lg in (1, 2, 3, 0, 4, -1):
        assert today_list(False, lg) == 1
        assert today_list(True, lg) == (lg if 1 <= lg <= 3 else 1)
    mu = machine(True)
    g = Gui(mu, names(False), {3: 42}, 0, TEXTS, TRACKS)
    mu.mem_write(OMP + 0x1A8, struct.pack("<i", 3))
    mu.reg_write(X(19), CARD)
    mu.emu_start(DRAW_AT, DRAW_AT + len(DRAW_CODE), count=100000)
    assert mu.reg_read(X(0)) & 0xFFFFFFFF == 42 and g.count_calls == [3]
    print("  today's car list and the draw's count: the player's league")


def sponsor(patched, field18):
    mu = machine(patched)
    heap = Mem(mu, STR0)
    game = 0x20A00000
    mu.mem_write(0x103251E60, struct.pack("<Q", game))
    std_write(mu, OMP + 0x128, field18, heap)
    seen = []

    def hook(mu, addr, size, _):
        if addr == 0x10001D544:                    # std::string(ptr, size) into x0
            data = bytes(mu.mem_read(mu.reg_read(X(1)), mu.reg_read(X(2))))
            std_write(mu, mu.reg_read(X(0)), data, heap)
            seen.append(("copy",))
        elif addr == 0x100731480:
            seen.append(("named", cstr(mu, mu.reg_read(X(1)))))
        elif addr == 0x100730BFC:
            seen.append(("default",))
        elif addr == 0x102270F08:
            seen.append(("free", mu.reg_read(X(0))))
        elif addr in (0x100730588, 0x100024020, 0x1000DA3D8, 0x10006E894, 0x1000D9AA8, 0x100027C48):
            pass
        else:
            return
        mu.reg_write(X(0), 0x1234)
        mu.reg_write(PC, mu.reg_read(X(30)))
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.reg_write(X(0), OMP)
    mu.reg_write(X(30), RET)
    mu.emu_start(SPONSOR_AT, RET, count=1000)
    return [s[0] for s in seen], seen


def sponsor_test():
    long18 = b"NASCAR 2023|GT3 CUP|HYPERCARS"
    assert sponsor(False, b"")[0] == ["default"]
    assert sponsor(False, b"C|B|A")[1] == [("named", b"C|B|A")]
    k, s = sponsor(False, long18)
    assert k == ["copy", "named", "free"] and s[1] == ("named", long18)
    for f in (b"", b"C|B|A"):
        assert sponsor(True, f)[0] == ["default"], f
    assert sponsor(True, long18)[0] == ["copy", "default", "free"]
    print("  race start: field 18 never becomes a sponsorship name; a long copy is freed")


def rooms_tool_test():
    d = c.fake([T])
    orig = bytes(d)
    part = T.PARTS["omp-leaguecard"]
    for v, url, want in ((6, None, "omp-leaguecard@v6"), (7, None, "omp-leaguecard@v7"),
                         (6, None, "omp-leaguecard@v6"), (7, "http://10.0.0.2:8080/rooms?x=1", "omp-leaguecard@v7")):
        c.patch(T, d, ["omp-leaguecard"], u.args(version=v, rooms_url=url))
        assert c.contents(T, d) == want, (v, c.contents(T, d))
        if v == 7:
            assert T.url_of(d) == (url or T.ROOMS_URL)
            assert c.get(d, T.ROOMS, len(T.ROOMS_V7)) == T.ROOMS_V7
        else:
            assert c.get(d, T.ROOMS, 0x170) == bytes(0x170) and T.url_of(d) is None
            assert c.get(d, T.TAB_LOAD, 4) == T.w(0x940DE974)
    v7 = bytes(d)
    c.patch(T, d, ["omp-leaguecard"], u.args(version=6))
    c.patch(T, d, ["omp-leaguecard"], u.args(), restore=True)
    assert bytes(d) == orig
    c.patch(T, d, ["omp-leaguecard"], u.args(version=7, rooms_url="http://10.0.0.2:8080/rooms?x=1"))
    assert bytes(d) == v7
    for bad in ("ftp://x", "https://a b", "site.example.org/rooms", "https://" + "x" * 120, "", "https://é",
                "https://", "https:///rooms"):                  # no host: refused since #1366
        u.refuses(lambda: c.patch(T, bytearray(orig), ["omp-leaguecard"], u.args(rooms_url=bad)), bad)
    # #1366: the default bytes pinned (v7, v6); a URL at the 127-character limit
    for v, sha in ((7, "bfe3d8364f0b999c38d4fc3fc6d1cc498f83c65d7a6e9d1d8c109e5064f8a75b"),
                   (6, "c411861650f3293ab67ec374cf678bff4173aa23088b48f7e14b07dfd399cd7f")):
        assert u.default_sha256(T, u.args(version=v, rooms_url=None)) == sha, v
    longest = "https://rr3.example.org/" + "r" * 103
    assert len(longest) == T.ROOMS_URL_SIZE - 1 == 127
    e = bytearray(orig)
    c.patch(T, e, ["omp-leaguecard"], u.args(version=7, rooms_url=longest))
    assert T.url_of(e) == longest and c.contents(T, e) == "omp-leaguecard@v7"
    u.refuses(lambda: c.patch(T, bytearray(orig), ["omp-leaguecard"], u.args(rooms_url=longest + "r")), "128")
    c.put(d, T.ROOMS_URL_AT + 5, b" ")                      # a broken slot: not ours
    assert c.contents(T, d) is None
    # v7's hooks: the tab load -> load_tab, the tap -> rooms_tap; v6's other hooks as before
    s7 = {a: n for a, _, n in T.sites(7)}
    for a, dst in ((T.TAB_LOAD, T.ROOMS), (T.TAP_SITE, T.ROOMS_TAP)):
        wd = struct.unpack("<I", s7[a])[0]
        assert a + ((((wd & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) << 2) == dst, hex(a)
    assert T.ROOMS == T.CAVE_A + len(T.CODE_A) == 0x101AE2E30
    assert T.ROOMS_URL_AT + T.ROOMS_URL_SIZE <= T.CAVE_A_END == 0x101AE2FFC
    print("  v7 tool: v6 <-> v7, --rooms-url written and read back, bad URLs refused, hooks -> routines")


def login_file():
    """A synthetic file with this tool's and prr-login's sites, prr-login@v5 patched."""
    import rr3_ios_prr_login as L
    d = c.fake([T, L])
    c.patch(L, d, ["prr-login"], u.args(login_version=5, url_base=None))
    return d, L


def v8_tool_test():
    # v8 needs prr-login@v5
    for lv in (None, 4):
        d = c.fake([T, __import__("rr3_ios_prr_login")])
        if lv:
            c.patch(sys.modules["rr3_ios_prr_login"], d, ["prr-login"], u.args(login_version=lv, url_base=None))
        e = bytes(d)
        u.refuses(lambda: c.patch(T, d, ["omp-leaguecard"], u.args()), f"v8 without prr-login@v5 ({lv})")
        assert bytes(d) == e, "written on a refusal"
        c.patch(T, d, ["omp-leaguecard"], u.args(version=7))           # v7 needs nothing
        assert c.contents(T, d) == "omp-leaguecard@v7"
    d, L = login_file()
    orig = bytes(d)
    for v in (8, 7, 8, 6, 8):
        c.patch(T, d, ["omp-leaguecard"], u.args(version=v))
        assert c.contents(T, d) == f"omp-leaguecard@v{v}", (v, c.contents(T, d))
    c.patch(T, d, ["omp-leaguecard"], u.args(), restore=True)
    assert bytes(d) == orig
    c.patch(L, d, ["prr-login"], u.args(login_version=5, url_base="http://10.0.0.2:8080"))
    c.patch(T, d, ["omp-leaguecard"], u.args(rooms_url="http://10.0.0.2:8080/rooms"))
    assert c.contents(T, d) == "omp-leaguecard@v8" and T.url_of(d) == "http://10.0.0.2:8080/rooms"
    assert L.contents(d) == "prr-login@v5 url=http://10.0.0.2:8080"
    # the code: one word of v7's, open_rooms_login after the slot
    s7, s8 = {a: n for a, _, n in T.sites(7)}, {a: n for a, _, n in T.sites(8)}
    r7, r8 = s7[T.ROOMS], s8[T.ROOMS]
    diff = [i for i in range(len(r7)) if r7[i] != r8[i]]
    assert set(diff) <= set(range(0x54, 0x58)) and diff, diff
    wd = struct.unpack_from("<I", r8, 0x54)[0]
    assert wd >> 26 == 0x25 and T.OPEN_ROOMS_CALL + ((((wd & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) << 2) \
        == T.OPEN_ROOMS_LOGIN
    assert s8[T.OPEN_ROOMS_LOGIN] == T.ROOMS_LOGIN_V8 and s7[T.OPEN_ROOMS_LOGIN] == bytes(len(T.ROOMS_LOGIN_V8))
    assert T.OPEN_ROOMS_LOGIN + len(T.ROOMS_LOGIN_V8) <= T.CAVE_A_END
    assert c.get(d, T.CAVE_A_END, 4) == bytes(4)
    assert L.LOGIN_ROOMS == T.LOGIN_ROOMS
    d, _ = login_file()
    c.patch(T, d, ["omp-leaguecard"], u.args())
    assert u.default_sha256(T, u.args(version=7, rooms_url=None)) \
        == "bfe3d8364f0b999c38d4fc3fc6d1cc498f83c65d7a6e9d1d8c109e5064f8a75b"   # v7 unchanged
    print("  v8 tool: refused without prr-login@v5, v6 <-> v7 <-> v8, restore, one word of v7's code, "
          "open_rooms_login after the slot")


def tool_test():
    u.round_trip(T, u.args(version=7), "omp-leaguecard@v7")
    u.round_trip(T, u.args(version=6), "omp-leaguecard@v6")
    u.foreign(T)
    rooms_tool_test()
    v8_tool_test()
    for a, _, new in T.sites(6)[:5]:
        wd = struct.unpack("<I", new)[0]
        dst = a + ((((wd & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) << 2)
        assert dst in (T.LOAD_CARD, T.LEAGUE, T.FILL, T.TAP_LOW, T.TAP), hex(a)
    assert T.CAVE_A == 0x101AE2870 and T.CAVE_A + len(T.CODE_A) <= T.CAVE_A_END == 0x101AE2FFC
    assert T.CAVE_B == 0x102B525B0 and T.CAVE_B + len(T.CODE_B) <= T.CAVE_B_END == 0x102B52A00
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        syms = dict(SETTEXT=SETTEXT, SETVIS=SETVIS, SETSPRITE=SETSPRITE, COUNT=0x10044ECC8, NOW=NOW,
                    TIME_PTR=TIME_PTR, GETTEXT=GETTEXT, TRACK=TRACK, TRACKS_PTR=TRACKS_PTR,
                    LOADER=0x100536FF0, TODAY=TODAY, INVITE=INVITE, TAB_EVENT=TAB_EVENT, TAB_LB=TAB_LB,
                    MAIN_BTN=MAIN_BTN, TAP_EXIT=TAP_EXIT)
        with tempfile.TemporaryDirectory() as tmp:
            o, e = os.path.join(tmp, "c.o"), os.path.join(tmp, "c.elf")
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.CAVE_A:#x}", f"--section-start=.prr_b={T.CAVE_B:#x}"]
                           + [f"--defsym={k}={v:#x}" for k, v in syms.items()]
                           + ["-e", "fill", "-o", e, o], check=True)
            for sec, code in ((".text", T.CODE_A), (".prr_b", T.CODE_B)):
                bn = os.path.join(tmp, sec + ".bin")
                subprocess.run([tools[2], "-O", "binary", f"--only-section={sec}", e, bn], check=True)
                assert open(bn, "rb").read() == code, f"asm {sec} != embedded code"
            nm = subprocess.run(["llvm-nm", e], capture_output=True, text=True).stdout if shutil.which(
                "llvm-nm") else ""
            for name, at in (("fill", T.FILL), ("tap", T.TAP), ("tap_low", T.TAP_LOW),
                             ("load_card", T.LOAD_CARD), ("league", T.LEAGUE)):
                if nm:
                    assert f"{at:016x} T {name}" in nm, name
        rsyms = dict(LOADER=0x100536FF0, EA_TOPBAR=EA_TOPBAR, INVITE=INVITE, TAP_EXIT=TAP_EXIT,
                     TAP_NAMES=T.TAP_NAMES, BROWSER=BROWSER)
        with tempfile.TemporaryDirectory() as tmp:
            o, e, bn = (os.path.join(tmp, n) for n in ("r.o", "r.elf", "r.bin"))
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM_ROOMS, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.ROOMS:#x}"] + [f"--defsym={k}={v:#x}" for k, v in rsyms.items()]
                           + ["-e", "load_tab", "-o", e, o], check=True)
            subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
            assert open(bn, "rb").read() == T.ROOMS_V7 + bytes(T.ROOMS_URL_SIZE), "rooms asm != embedded code"
            if shutil.which("llvm-nm"):
                nm = subprocess.run(["llvm-nm", e], capture_output=True, text=True).stdout
                for name, at in (("load_tab", T.ROOMS), ("rooms_tap", T.ROOMS_TAP), ("s_url", T.ROOMS_URL_AT),
                                 ("open_rooms", T.OPEN_ROOMS)):
                    assert f"{at:016x} T {name}" in nm, name
        lsyms = dict(LOGIN_ROOMS=T.LOGIN_ROOMS, CC_INSTANCE=CC_INSTANCE, OPEN_ROOMS=T.OPEN_ROOMS)
        with tempfile.TemporaryDirectory() as tmp:
            o, e, bn = (os.path.join(tmp, n) for n in ("rl.o", "rl.elf", "rl.bin"))
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM_ROOMS_LOGIN, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.OPEN_ROOMS_LOGIN:#x}"]
                           + [f"--defsym={k}={v:#x}" for k, v in lsyms.items()]
                           + ["-e", "open_rooms_login", "-o", e, o], check=True)
            subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
            assert open(bn, "rb").read() == T.ROOMS_LOGIN_V8, "rooms login asm != embedded code"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
    print("  tool: round trip, foreign bytes refused, hooks -> routines, code in A1/A2, asm = embedded code")


EXTRA = {                                   # options some tools need (as in ios/tools/README.md)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback,https", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "12", "--trim-version", "17"],
    "cc-trust": ["--ca", u.ca_bundle()],    # with cc-local https (#1015)
}


def overlap_test():
    """Every other iOS tool patched with its defaults (i15-shaped): v6, v7 and v8 leave their bytes alone."""
    sys.path.insert(0, os.path.join(HERE, "..", "mods"))
    import rr3_ios_build as B
    others = [t for t in B.TOOLS if t is not T]
    assert T in B.TOOLS and any(t.NAME == "prr-tile" for t in others)
    d = c.fake(B.TOOLS)
    todo, skipped = list(others), []
    while todo:                             # a tool that needs another first (no-gplay update
        left = []                           # needs update-link) is tried again after the rest
        for t in todo:
            ap = argparse.ArgumentParser()
            if hasattr(t, "add_args"):
                t.add_args(ap)
            ap.add_argument("--parts", default=",".join(t.DEFAULT_PARTS))
            a = ap.parse_args(EXTRA.get(t.NAME, []))
            try:
                c.patch(t, d, a.parts.split(","), a)
            except SystemExit as e:
                left.append((t, e))
        if len(left) == len(todo):
            skipped = [f"{t.NAME} ({e})" for t, e in left]
            break
        todo = [t for t, _ in left]
    before = {t.NAME: c.contents(t, d) for t in others}
    assert before["debug-menu"].endswith("trim@v17+nophysfix+nowin+noplayerai"), before["debug-menu"]
    assert before["prr-tile"] == "prr-tile@v1"
    assert not skipped, skipped
    assert "update" in before["no-gplay"], before["no-gplay"]
    assert before["prr-login"] == "prr-login@v5", before["prr-login"]
    for v in (8, 7, 6, 8, 7):
        c.patch(T, d, list(T.PARTS), u.args(version=v))
        assert c.contents(T, d) == f"omp-leaguecard@v{v}"
        assert {t.NAME: c.contents(t, d) for t in others} == before, v
    c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert c.contents(T, d) == "" and {t.NAME: c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools (v6, v7, v8)"
          + (f"; not patched here: {', '.join(skipped)}" if skipped else ""))


def main():
    tool_test()
    fill_test()
    tap_test()
    tab_test()
    setup_test()
    list_test()
    sponsor_test()
    overlap_test()
    print("rr3_ios_omp_leaguecard_test: OK")


if __name__ == "__main__":
    main()
