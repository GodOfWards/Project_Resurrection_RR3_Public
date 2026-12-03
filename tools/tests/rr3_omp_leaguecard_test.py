#!/usr/bin/env python3
"""Checks tools/rr3_omp_leaguecard.py on the develified library (issue #961
stage 2):
- develified reads as develified, `contents()` gives '';
- the cave bytes match tools/asm/rr3_omp_leaguecard.s (v2, and v1 with
  fill_done's one word) and tools/asm/rr3_omp_leaguecard_load.s when
  llvm-mc, ld.lld and llvm-objcopy are installed (skipped otherwise);
- the v6 main cave (assembled with --defsym=V6=1) and rowtext
  (.prr_rowtext) match the tool;
- `patch` (v6) changes only the nine site words and the caves;
  `contents()` gives omp-leaguecard@v6; `check` reads it as patched v6;
  0xf7f650 becomes `b 0xf7f6a8` (the develified cbz's target);
  `--version 5` writes v5 (v6 minus 0xf7f650, the count word 0xfed8e8,
  the name call 0xfed914..0xfed924 and rowtext 0x1151938);
  `contents()` gives omp-leaguecard@v5; `check` reads it as patched v5;
  `--version 4` writes v4 (v5 minus the name call 0xfed924 and
  carname_text 0x1151914); `--version 3` writes v3 (v4 minus the unlock
  call 0xfeda08 and the new cave 0x11517a4);
  `--version 1` writes v1 (four sites, one cave) and `--version 2` v2, read
  as such; patching a v1 library gives v6; the layout name in the cave is
  the data tool's file;
- emulator, v2's load 0xa9aec4 (card setup, x19 = card, x20 = the load
  argument), the loader 0x106966c answered by the test: our layout loaded
  (the card's component gets children) = one load; not on the phone (no
  children) = a second load of today's
  online_multiplayer/OnlineMultiplayerLandingCardActive.xml with the same
  component and x2; back at 0xa9aec8 with x19, x20, sp unchanged; v1 and
  develified load once;
- emulator, today's car list 0xa9c2bc..0xa9c2d0 (0xf746ec answered by the
  test): v2 passes the OMP object and omp+0x1a8 (1..3; 0, 4, -1 -> 1),
  develified and v1 league 1;
- emulator (unicorn), the card's redraw 0xa9cac0..0xa9cacc (the hooked
  `bl` into fill) with a made-up card, OMP object and layout. The game
  calls are answered by the test: find by name (root vtable +0x30), set
  text 0x106a368 (the long string is read back), show 0x106d1fc, image
  0x10cfd8c, car name 0xc66c10 (answered like the game: a pointer to a
  libc++ std::string, short or long), counter 0xf74d0c, time 0x14163f4,
  strlen.
  - EA's layout: row n gets league 4 - n's cars (lists at omp+0xb8 +
    (L-1)*0x18), unused car labels hidden; the 4 digit images spell the
    league's count (clamped 0..9999, negative = 0); lock bits of omp+0x80
    show / hide LEAGUE_UNLOCK_FRAME_2/3 and set the letter blocks to
    locked_clss_rect_copy.png or the row's image; HEADER_TIME_LEFT =
    "Xd Yh Zm" until sync time + event length; returns 0xf74d0c(omp, L)
    to 0xa9cacc, L = the player's league omp+0x1a8 (1..3, else 1; v1: 1);
    x19..x29 and sp unchanged;
  - schedule not synced (omp+0x1cc != 4): cars hidden, no locks, no timer;
  - today's layout (no LEAGUE_LEFT_RECT_1): only 0xf74d0c(omp, 1) runs;
- emulator, the tap handler from 0xa9b534 (its first id compare, after the
  dynamic_cast; v1/v2's test started at the last compare 0xa9b5b8 and
  missed that EA's ids, all below 0x5b304ff5, end at 0xa9b574) with a
  made-up tapped component (id at +0x34; short and long names), with EA's
  real button ids and with ids above 0x5b304ff5: ONLINE_MP_LEAGUE_BTN_1..3
  set omp+0x1a8 = 3 / 2 / 1 and go to Race Now 0xa9b6f8; a locked row,
  an unsynced schedule, "_4", "_1x" and other names go to 0xa9b83c
  without touching omp+0x1a8; EVENT SELECT -> 0xa9b578, LEADERBOARD ->
  0xa9b650; today's invite id -> 0xa9b5c8; today's ONLINE EVENT /
  LEADERBOARD tab ids and MAIN_BTN as develified; v2 with EA's ids ->
  0xa9b83c (the b60-alpha bug); develified: anything not a known id ->
  0xa9b83c;
- a gzipped OUT reads back the same; unexpected bytes are refused;
  `patch --restore` gives back the develified library byte for byte.
- v5, emulator: every car name label gets the name's characters, short
  (22 characters) and long names alike; v4 shows the std::string header
  instead (",FORD MUSTANG GT (2023)", "1": the b61-stable bug);
- v4, emulator, fill with lock bytes in field 41: a locked row's
  LEAGUE_UNLOCK_TEXT_n gets the game's text (GETTEXT 0x10aa8c8, answered
  by the test with the English values) with [nCount] = the byte and
  [sLeague] = the previous league's letter (row 2 -> C, row 3 -> B): 7 ->
  "FINISH 7 MORE RACES IN C LEAGUE", 1 -> the _SINGLE text, 0 -> "LEAGUE
  LOCKED"; an open row gets no text; a text longer than the buffer is cut
  at 240 bytes; an unclosed "[" ends the text; the frame is shown / hidden
  as before; x19..x29 and sp unchanged; v3 writes no unlock text.
- v6, emulator (track lookup 0x1422da4 and GETTEXT answered by the
  test, field 18 a short or long libc++ string): label 1 of row n = part
  n-1 of "C|B|A" (missing parts and an empty field 18 give "", more than 47
  characters are cut), labels 2-4 = the track names of the row's bytes
  (C: omp+0x83/0x87/0x8b, B: 0x88..0x8a, A: 0x84..0x86; id 0 = "" without a
  lookup, an unknown id = ""), labels 5-6 hidden; counters, images,
  locks and races-left texts as v5 with the same words; schedule not
  synced: every label hidden, no lookups; x19..x29 and sp unchanged.
- v7 (`--version 7`): `patch` writes v6 plus 0xa9a5c4 (bl load_tab), 0xa9b5c4
  (b rooms_tap) and 0x1151a50..0x1151bb0 (code from
  tools/asm/rr3_omp_leaguecard_rooms.s, then the URL slot), nothing else;
  `contents()` gives omp-leaguecard@v7, `check` names the URL;
  `--version 6` gives v6 back from a v7 lib; `--rooms-url` writes another
  URL, read back by `check` and still v7; an unusable URL (ftp, a space,
  128 characters) is refused; v1 -> v7;
- v7, emulator, the card constructor's layout load 0xa9a5c4..0xa9a5c8
  (x0 = x19 = the card, x1 = EA's name, x2 = the load argument; the loader
  0x106966c answered by the test): PRR_OMPTopBar present = one load of
  online_multiplayer/PRR_OMPTopBar.xml, w0 its result; missing = a second
  load of online_multiplayer/OnlineMultiplayerTopBarButton.xml with the
  same x0 and x2, w0 = that load's result; back at 0xa9a5c8 with x19, x20,
  sp unchanged; develified and v6 load EA's file once;
- v7, emulator, the tap handler: PRR_ROOMS_BTN's id (1700000030) calls
  0x1cbcb14 once with two libc++ long std::strings, the URL (default or
  --rooms-url) and "ROOMS", then leaves by 0xa9b83c with sp, x19 and x21
  unchanged and omp+0x1a8 untouched; v6 and develified: the id only exits;
  every other tap of check_tap (EA's buttons, today's tabs, invite, RRTV)
  as v6.
- v8 (default; needs rr3_prr_login.py v5, else `patch` refuses it): on a
  prr-login@v5 lib, `patch` writes v7 plus 0x1151aa4 (rooms_tap's `bl
  open_rooms` -> `bl open_rooms_login`) and 0x1151bb0..0x1151bf4 (code
  from tools/asm/rr3_omp_leaguecard_rooms_login.s), nothing else;
  `contents()` gives omp-leaguecard@v8; v7 <-> v8; `--rooms-url` works;
  `--restore` leaves prr-login@v5 in place;
- v8, emulator, the tap handler with a fake Cloudcell core and
  WebBrowserManager, login_rooms (0x1583c88) answered by the test:
  PRR_ROOMS_BTN calls login_rooms once; the browser opened (+0x101 set)
  = nothing else; not opened, null core or null browser = the public page
  as v7 (URL, "ROOMS"); then 0xa9b83c with sp, x19 and x21 unchanged; other
  ids never call it; every other tap of check_tap as v6.
- v9 (default; needs rr3_prr_login.py v5, as v8): `patch` writes v8 plus
  0xa99d94/0xa99d98 (object 0x450, bl new0), 0xa9aefc (bl rooms_setup),
  0xa9b748 (bl rooms_off_lb), 0xa9b78c (b rooms_off_ev), 0xa9cac8 (bl
  fill_rooms), rooms_tap's 0x1151aa4 (bl rooms_show) and 0x1151aac (b
  join_tap), and the code of tools/asm/rr3_omp_leaguecard_rooms_panel.s at
  0xfedf4c (bytes and symbols checked against the asm), nothing else;
  `contents()` gives omp-leaguecard@v9; v8 <-> v9 (`--version 8`);
  `--rooms-url`; `--restore` leaves prr-login@v5; refused without it; a
  changed panel word is not recognised;
- v9, emulator (the game's calls answered and recorded by the test):
  - new0: `new(0x450)` and +0x440..+0x44f zeroed (v8: 0x440, untouched);
  - setup at 0xa9aefc: new(0x240), the panel ctor with the class from GOT
    0x1f6dd38, the load of online_multiplayer/PRR_OMPRooms.xml with card +
    0x240, added to CONTENT_FRAME and hidden; with the file +0x440 = the
    panel and +0x448 = the find by id 1700000030; without it both 0; x0 =
    [card+0x270] after (the moved ldr); callee-saved registers kept;
  - the tabs from state 3: ONLINE EVENT (state 1) and LEADERBOARD (state
    2, then the reload 0xa9b868) also hide the panel and enable ROOMS; no
    panel or no button: no call on a null pointer; v8: EA's calls only;
  - the ROOMS tap: state 3, card and leaderboard hidden, panel shown, the
    two other tabs enabled and ROOMS disabled, SyncData(omp, 1), then the
    rows; no panel: the site (open_rooms_login) only; no schedule: no sync;
  - part: parts of short and long field 18 strings, missing parts, the 55
    and 127 limits, no omp object;
  - the fill (from 0xa9cac0, today's layout in the card) with 0, 3 and 5
    rooms: rows shown per room, the three labels of each, ROOMS_EMPTY only
    with none; empty and short field 18; a 70-character name cut at 55; an
    empty name hides only its row; no panel or v8: no lookups; fill's
    result returned, registers kept;
  - JOIN 1..5: 0xf78bcc(text, link) with "<name> - <start>" (in 25 min,
    when full), the name alone without " - ", " " without a name, the
    link as sent (127 characters too); no link or no room: no call; no
    schedule: no call; OPEN SITE: open_rooms_login only; other ids
    (1700000100, 1700000107, ...): TAP_NAMES with x0 unchanged; v8: TAP_NAMES
    for the JOIN and OPEN SITE ids.
It does not draw a screen; only a test in game does (#259).

Usage: python3 tools/tests/rr3_omp_leaguecard_test.py (needs unicorn)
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

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn import arm64_const as A

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_omp_leaguecard as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_omp_leaguecard.py")
ASM = os.path.join(HERE, "..", "asm", "rr3_omp_leaguecard.s")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
ASM_LOAD = os.path.join(HERE, "..", "asm", "rr3_omp_leaguecard_load.s")
DEFS = dict(SETTEXT=0x106A368, SHOW=0x106D1FC, SETSPRITE=0x10CFD8C, CARNAME=0xC66C10, COUNT=0xF74D0C,
            NOW=0x14163F4, STRLEN=0x1E17BF0, GOT_TIME=0x1F6D5B8, MAIN_BTN=0xA9B6F8, TAB_EVENT=0xA9B578,
            TAB_LB=0xA9B650, TAP_EXIT=0xA9B83C, INVITE=0xA9B5C8, LEAGUE=0xFECAA8, UNLOCK=0x11517A4,
            CARTEXT=0x1151914, ROWTEXT=0x1151938)
ASM_UNLOCK = os.path.join(HERE, "..", "asm", "rr3_omp_leaguecard_unlock.s")
ASM_ROOMS = os.path.join(HERE, "..", "asm", "rr3_omp_leaguecard_rooms.s")
ASM_ROOMS_LOGIN = os.path.join(HERE, "..", "asm", "rr3_omp_leaguecard_rooms_login.s")
ASM_PANEL = os.path.join(HERE, "..", "asm", "rr3_omp_leaguecard_rooms_panel.s")
LOGIN_TOOL = os.path.join(HERE, "..", "rr3_prr_login.py")
BROWSER, EA_TOPBAR = 0x1CBCB14, 0x40D5F1
ROOMS_ID = 1700000030
GETTEXT = 0x10AA8C8
TRACK, TRACKS_GOT = 0x1422DA4, 0x1F6D648
TEXT_EN = {"GAMETEXT_OMP_LEAGUE_LOCKED": "LEAGUE LOCKED",
           "GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE": "FINISH [nCount] MORE RACES IN [sLeague] LEAGUE",
           "GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE_SINGLE": "FINISH 1 MORE RACE IN [sLeague] LEAGUE"}
# EA's 2018 button ids (OnlineMultiplayerMainMenuCard), all below 0x5b304ff5
EA_IDS = {"ONLINE_MP_LEAGUE_BTN_1": 1385426433, "ONLINE_MP_LEAGUE_BTN_2": 1385426501,
          "ONLINE_MP_LEAGUE_BTN_3": 1384926417, "ONLINE_MP_EVENT_SELECT_BTN": 1385427270,
          "ONLINE_MP_LEADERBOARD_BTN": 1385427289}
TAB_EVENT_ID, TAB_LB_ID, MAIN_BTN_ID, HIGH_ID = 0x5B304FEC, 0x5B304FF6, 0x5B31BE2E, 0x5C000001
LOADER, TODAY = 0x106966C, 0x469912
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731
CARD, OMP, ROOT, VT, FINDF, CARS, COMP, STACK, TIMEOBJ, STR = (
    0x30000000, 0x30100000, 0x30200000, 0x30300000, 0x30400000, 0x30500000, 0x30600000, 0x30700000,
    0x30800000, 0x30900000)
INVITE_ID = 0x5C527279
TRACKLIST = 0x30A00000
ROW_IMG = {1: "c_clss_rect.png", 2: "b_clss_rect_copy.png", 3: "b_clss_rect_copy_2.png"}


def cstr(uc, a):
    out = b""
    while True:
        c = bytes(uc.mem_read(a, 64))
        if b"\0" in c:
            return (out + c[:c.index(b"\0")]).decode()
        out += c
        a += 64


def emulator(lib):
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0, 0x1E20000)
    uc.mem_write(0, bytes(lib[:0x1E20000]))
    uc.mem_map(0x1F6D000, 0x1000)
    uc.mem_write(DEFS["GOT_TIME"], struct.pack("<Q", 0x1F6D800))   # GOT -> the global holding the time object
    uc.mem_write(0x1F6D800, struct.pack("<Q", TIMEOBJ))
    uc.mem_write(TRACKS_GOT, struct.pack("<Q", 0x1F6D900))        # GOT -> the global holding the track list
    uc.mem_write(0x1F6D900, struct.pack("<Q", TRACKLIST))
    for m in (CARD, OMP, ROOT, VT, FINDF, CARS, COMP, STACK, TIMEOBJ, STR, TRACKLIST):
        uc.mem_map(m, 0x100000)
    return uc


def put_string(uc, at, raw, heap):
    """A libc++ std::string at `at`: short (<= 22 bytes) or long (data at heap)."""
    if len(raw) <= 22:
        uc.mem_write(at, bytes([len(raw) * 2]) + raw + b"\0" * (23 - len(raw)))
    else:
        uc.mem_write(heap, raw + b"\0")
        uc.mem_write(at, struct.pack("<QQQ", (len(raw) + 16) | 1, len(raw), heap))


def run_fill(lib, names, omp_words, cars, count, now, sync=4, texts=TEXT_EN, field18=b"", tracks=None):
    """Emulate the hooked redraw; returns (calls, result, regs ok).
    field18: 10536 field 18 (omp+0x128); tracks: {track id: name key}
    answered by the track lookup 0x1422da4 (others: NULL)."""
    uc = emulator(lib)
    put_string(uc, OMP + 0x128, field18, STR + 0xC0000)
    tracks = tracks or {}
    comps = {n: COMP + 0x400 * i for i, n in enumerate(sorted(names))}
    byaddr = {v: k for k, v in comps.items()}
    uc.mem_write(CARD + 0x270, struct.pack("<Q", ROOT))
    uc.mem_write(CARD + 0x420, struct.pack("<Q", OMP))
    uc.mem_write(ROOT, struct.pack("<Q", VT))
    uc.mem_write(VT + 0x30, struct.pack("<Q", FINDF))
    uc.mem_write(OMP + 0x1CC, struct.pack("<I", sync))
    for off, v in omp_words.items():
        uc.mem_write(OMP + off, struct.pack("<I", v & 0xFFFFFFFF))
    ptrs = CARS + 0x8000
    for L, lst in cars.items():
        begin = ptrs
        for name in lst:
            uc.mem_write(ptrs, struct.pack("<Q", CARS + len(name) * 0 + hash(name) % 0x7000 // 8 * 8))
            ptrs += 8
        uc.mem_write(OMP + 0xB8 + (L - 1) * 0x18, struct.pack("<QQQ", begin, ptrs, ptrs))
    carname = {}
    for L, lst in cars.items():
        for i, name in enumerate(lst):
            p = struct.unpack("<Q", uc.mem_read(struct.unpack("<Q", uc.mem_read(OMP + 0xB8 + (L - 1) * 0x18, 8))[0] + 8 * i, 8))[0]
            carname[p] = name
    calls, strs = [], [STR]

    def ret(value=None):
        if value is not None:
            uc.reg_write(X(0), value & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(A.UC_ARM64_REG_PC, uc.reg_read(X(30)))

    def hook(uc, addr, size, _):
        x = lambda i: uc.reg_read(X(i))  # noqa: E731
        if addr == FINDF:
            assert x(0) == ROOT and x(2) == 0 and x(3) == 0
            n = cstr(uc, x(1))
            calls.append(("find", n))
            ret(comps.get(n, 0))
        elif addr == DEFS["SETTEXT"]:
            cap, size_, data = struct.unpack("<QQQ", uc.mem_read(x(1), 24))
            assert cap & 1 and cap > size_
            calls.append(("text", byaddr.get(x(0), x(0)), bytes(uc.mem_read(data, size_)).decode()))
            ret()
        elif addr == DEFS["SHOW"]:
            calls.append(("show", byaddr.get(x(0), x(0)), x(1) & 1))
            ret()
        elif addr == DEFS["SETSPRITE"]:
            assert x(0) in byaddr
            calls.append(("image", byaddr[x(0)], cstr(uc, x(1))))
            ret()
        elif addr == DEFS["CARNAME"]:               # a libc++ std::string, as the game's
            assert x(1) == 5 and x(2) == 1
            s = strs[0]
            raw = carname[x(0)].encode()
            if len(raw) <= 22:                      # short: size * 2, then the characters
                uc.mem_write(s, bytes([len(raw) * 2]) + raw + b"\0")
            else:                                   # long: cap | 1, size, data
                uc.mem_write(s + 0x40, raw + b"\0")
                uc.mem_write(s, struct.pack("<QQQ", 0x31, len(raw), s + 0x40))
            strs[0] += 0x100
            ret(s)
        elif addr == DEFS["COUNT"]:
            assert x(0) == OMP
            L = x(1) & 0xFFFFFFFF
            calls.append(("count", L))
            ret(count.get(L, 0))
        elif addr == DEFS["NOW"]:
            assert x(0) == TIMEOBJ and x(1) & 0xFFFFFFFF == 1
            ret(now)
        elif addr == DEFS["STRLEN"]:
            ret(len(cstr(uc, x(0))))
        elif addr == TRACK:                         # the track list's lookup by id
            assert x(0) == TRACKLIST
            tid = x(1) & 0xFFFFFFFF
            calls.append(("track", tid))
            if tid in tracks:
                obj = TRACKLIST + 0x1000 * (tid % 200 + 1)
                put_string(uc, obj + 0x378, tracks[tid].encode(), obj + 0x800)
                ret(obj)
            else:
                ret(0)
        elif addr == GETTEXT:
            key = cstr(uc, x(0))
            calls.append(("gettext", key))
            uc.mem_write(STR + 0x80000, texts.get(key, key).encode() + b"\0")
            ret(STR + 0x80000)
        elif addr == 0xA9CACC:
            uc.emu_stop()

    uc.hook_add(UC_HOOK_CODE, hook)
    sp = STACK + 0x80000
    uc.reg_write(A.UC_ARM64_REG_SP, sp)
    for i in range(19, 30):
        uc.reg_write(X(i), 0x7000 + i if i != 19 else CARD)
    uc.emu_start(0xA9CAC0, 0xA9CAD0)
    ok = uc.reg_read(A.UC_ARM64_REG_SP) == sp and all(
        uc.reg_read(X(i)) == (CARD if i == 19 else 0x7000 + i) for i in range(19, 30))
    return calls, uc.reg_read(X(0)) & 0xFFFFFFFF, ok


EA_NAMES = ([f"LEAGUE_CAR_NAME_{n}_{m}" for n in (1, 2, 3) for m in range(1, 7)]
            + [f"LEAGUE_RACING_COUNT_{n}_{d}" for n in (1, 2, 3) for d in range(1, 5)]
            + [f"LEAGUE_UNLOCK_FRAME_{n}" for n in (2, 3)] + [f"LEAGUE_UNLOCK_TEXT_{n}" for n in (2, 3)]
            + [f"LEAGUE_{s}_RECT_{n}" for s in ("LEFT", "RIGHT") for n in (1, 2, 3)] + ["HEADER_TIME_LEFT"])


def check_fill(lib):
    cars = {3: ["CAMARO SS", "CORVETTE Z51"], 2: ["R8 LMS", "911 GT3 R", "M6 GT3", "AMG GT3", "FORD GT",
                                                   "NSX GT3", "EXTRA ONE"], 1: []}
    count = {3: 12, 2: 123456, 1: -5}
    words = {0x80: 0b100, 0x26C: 1000, 0x100: 4 * 86400 + 8 * 3600 + 12 * 60 + 30}
    calls, result, ok = run_fill(lib, EA_NAMES, words, cars, count, now=1000 + 30)
    assert ok, "callee-saved registers or sp changed"
    texts = {c[1]: c[2] for c in calls if c[0] == "text"}
    shown = {}
    for c in calls:
        if c[0] == "show":
            shown[c[1]] = c[2]
    images = {c[1]: c[2] for c in calls if c[0] == "image"}
    for n in (1, 2, 3):
        lst = cars[4 - n][:6]
        for m in range(1, 7):
            k = f"LEAGUE_CAR_NAME_{n}_{m}"
            if m <= len(lst):
                assert texts.get(k) == lst[m - 1] and shown.get(k) == 1, (k, texts.get(k), shown.get(k))
            else:
                assert k not in texts and shown.get(k) == 0, k
        want = f"{min(9999, max(0, count[4 - n])):04d}"
        got = "".join(images[f"LEAGUE_RACING_COUNT_{n}_{d}"][-5] for d in range(1, 5))
        assert got == want, (n, got, want)
        assert all(images[f"LEAGUE_RACING_COUNT_{n}_{d}"].startswith("online_multiplayer/spinner_")
                   for d in range(1, 5))
        locked = (0b100 >> (n - 1)) & 1
        img = "online_multiplayer/" + ("locked_clss_rect_copy.png" if locked else ROW_IMG[n])
        assert images[f"LEAGUE_LEFT_RECT_{n}"] == img == images[f"LEAGUE_RIGHT_RECT_{n}"], (n, images)
        if n > 1:
            assert shown[f"LEAGUE_UNLOCK_FRAME_{n}"] == locked, n
    assert texts["HEADER_TIME_LEFT"] == "4d 8h 12m", texts["HEADER_TIME_LEFT"]
    assert result == count[1] & 0xFFFFFFFF and calls[-1] == ("count", 1), (result, calls[-1])  # 0xf74d0c(omp, 1)

    calls, result, ok = run_fill(lib, EA_NAMES, {0x80: 0b110, 0x26C: 0, 0x100: 0}, cars, count, now=99, sync=3)
    assert ok
    assert not [c for c in calls if c[0] == "text"]                            # no cars, no timer
    assert all(c[2] == 0 for c in calls if c[0] == "show")                     # cars hidden, no lock shown
    assert all("locked" not in c[2] for c in calls if c[0] == "image")
    calls, result, ok = run_fill(lib, ["CURRENT_RATING_LABEL"], {}, {}, {1: 7}, now=0)
    assert ok and result == 7 and calls == [("find", "LEAGUE_LEFT_RECT_1"), ("count", 1)], calls
    # v2: the returned count (today's card's CURRENTLY RACING) is the player's league's
    for league, want in ((1, 1), (2, 2), (3, 3), (0, 1), (4, 1), (-1, 1)):
        calls, result, ok = run_fill(lib, ["CURRENT_RATING_LABEL"], {0x1A8: league}, {}, {1: 7, 2: 8, 3: 9}, now=0)
        assert ok and calls[-1] == ("count", want) and result == 6 + want, (league, calls)
        calls, result, ok = run_fill(lib, EA_NAMES, {0x1A8: league}, cars, count, now=99)
        assert ok and calls[-1] == ("count", want), (league, calls[-1])
    print("fill ok")


def check_names(lib, v4):
    """v5: car names are the std::string's characters; v4 shows its header."""
    cars = {3: ["FORD MUSTANG GT (2023)", "CHEVROLET CAMARO ZL1 NASCAR CUP (2023)", "A"], 2: [], 1: []}
    for d, fixed in ((lib, True), (v4, False)):
        calls, _r, ok = run_fill(d, EA_NAMES, {}, cars, {}, now=0)
        assert ok
        texts = {c[1]: c[2] for c in calls if c[0] == "text" and str(c[1]).startswith("LEAGUE_CAR_NAME_1_")}
        got = [texts.get(f"LEAGUE_CAR_NAME_1_{m}") for m in (1, 2, 3)]
        if fixed:
            assert got == cars[3], got
        else:                                       # the b61-stable look
            assert got[0] == "," + cars[3][0] and got[1] == "1" and got[2] == "\x02A", got
    print("names ok")


def check_rowtext(lib, v5):
    """v6: label 1 = the row's title (field 18 part n-1), 2-4 = its tracks
    (bytes of fields 41-43, named by the track lookup and GETTEXT), 5-6
    hidden; counters, locks and races left as v5."""
    cars = {3: ["CAR A"], 2: ["CAR B"], 1: ["CAR C"]}
    count = {3: 12, 2: 3, 1: 0}
    tracks = {95: "TRK_DAYTONA", 32: "TRK_INDY", 21: "TRK_LAGUNA", 200: "TRK_X", 201: "TRK_Y", 202: "TRK_Z",
              24: "TRK_SILVERSTONE"}
    texts = dict(TEXT_EN, TRK_DAYTONA="DAYTONA ROAD COURSE", TRK_INDY="INDIANAPOLIS", TRK_LAGUNA="LAGUNA SECA",
                 TRK_X="X", TRK_Y="Y", TRK_Z="Z", TRK_SILVERSTONE="SILVERSTONE")
    # C 95 32 21, B 24 0 99 (0 = none, 99 = unknown), A 200 201 202; locks B and A, 7 / 17 races left
    words = {0x80: 0b110 | 7 << 8 | 17 << 16 | 95 << 24, 0x84: 200 | 201 << 8 | 202 << 16 | 32 << 24,
             0x88: 24 | 0 << 8 | 99 << 16 | 21 << 24, 0x26C: 1000, 0x100: 3600}
    want = {1: ["NASCAR 2023", "DAYTONA ROAD COURSE", "INDIANAPOLIS", "LAGUNA SECA"],
            2: ["", "SILVERSTONE", "", ""], 3: ["LMP3 / GT4", "X", "Y", "Z"]}
    for f18 in (b"NASCAR 2023||LMP3 / GT4", b"NASCAR 2023||LMP3 / GT4|extra"):    # long std::string
        calls, result, ok = run_fill(lib, EA_NAMES, words, cars, count, now=1000, texts=texts, field18=f18,
                                     tracks=tracks)
        assert ok, "callee-saved registers or sp changed"
        got = {c[1]: c[2] for c in calls if c[0] == "text"}
        shown = {c[1]: c[2] for c in calls if c[0] == "show"}
        for n in (1, 2, 3):
            row = [got.get(f"LEAGUE_CAR_NAME_{n}_{m}") for m in (1, 2, 3, 4)]
            assert row == want[n], (n, row)
            assert [shown.get(f"LEAGUE_CAR_NAME_{n}_{m}") for m in range(1, 7)] == [1, 1, 1, 1, 0, 0], n
        assert ("track", 0) not in calls and ("track", 99) in calls
        assert got["LEAGUE_UNLOCK_TEXT_2"] == "FINISH 7 MORE RACES IN C LEAGUE", got["LEAGUE_UNLOCK_TEXT_2"]
        assert got["LEAGUE_UNLOCK_TEXT_3"] == "FINISH 17 MORE RACES IN B LEAGUE"
        # the rest as v5 (same words)
        c5, r5, ok5 = run_fill(v5, EA_NAMES, words, cars, count, now=1000, texts=texts)
        same = lambda cs: [c for c in cs if c[0] in ("image", "count") or (  # noqa: E731
            c[0] in ("text", "show") and "CAR_NAME" not in str(c[1]))]
        assert ok5 and same(calls) == same(c5) and result == r5
    # short field 18, fewer parts, a title longer than 47 characters
    for f18, titles in ((b"GT3", ["GT3", "", ""]), (b"", ["", "", ""]), (b"A|B", ["A", "B", ""]),
                        (b"x" * 60 + b"|B|C", ["x" * 47, "B", "C"])):
        calls, _r, ok = run_fill(lib, EA_NAMES, {}, cars, count, now=0, field18=f18)
        got = {c[1]: c[2] for c in calls if c[0] == "text"}
        assert ok and [got.get(f"LEAGUE_CAR_NAME_{n}_1") for n in (1, 2, 3)] == titles, (f18, got)
        assert not [c for c in calls if c[0] == "track"]                   # no track ids: no lookups
    # not synced: every label hidden, nothing looked up
    calls, _r, ok = run_fill(lib, EA_NAMES, words, cars, count, now=0, sync=3, field18=b"A|B|C", tracks=tracks)
    assert ok and not [c for c in calls if c[0] in ("track", "gettext")]
    assert all(c[2] == 0 for c in calls if c[0] == "show" and "CAR_NAME" in c[1])
    print("rowtext ok")


def check_unlock(lib, v3):
    """v4: races left on locked rows (field 41 bytes 1 and 2)."""
    cars = {1: [], 2: [], 3: []}
    for locks, b2, b3, want2, want3 in (
            (0b110, 7, 17, "FINISH 7 MORE RACES IN C LEAGUE", "FINISH 17 MORE RACES IN B LEAGUE"),
            (0b110, 1, 11, "FINISH 1 MORE RACE IN C LEAGUE", "FINISH 11 MORE RACES IN B LEAGUE"),
            (0b110, 0, 0, "LEAGUE LOCKED", "LEAGUE LOCKED"),                  # an older CC, or forced
            (0b100, 0, 3, None, "FINISH 3 MORE RACES IN B LEAGUE"),           # B open: no text for row 2
            (0b000, 5, 5, None, None),                                        # all open
            (0b111, 255, 200, "FINISH 255 MORE RACES IN C LEAGUE", "FINISH 200 MORE RACES IN B LEAGUE")):
        word = locks | b2 << 8 | b3 << 16
        for d, v4 in ((lib, True), (v3, False)):
            calls, _r, ok = run_fill(d, EA_NAMES, {0x80: word, 0x26C: 0, 0x100: 0}, cars, {}, now=0)
            assert ok, "callee-saved registers or sp changed"
            texts = {c[1]: c[2] for c in calls if c[0] == "text" and str(c[1]).startswith("LEAGUE_UNLOCK_TEXT_")}
            shown = {c[1]: c[2] for c in calls if c[0] == "show" and str(c[1]).startswith("LEAGUE_UNLOCK_FRAME_")}
            assert shown == {"LEAGUE_UNLOCK_FRAME_2": locks >> 1 & 1, "LEAGUE_UNLOCK_FRAME_3": locks >> 2 & 1}, shown
            want = {k: v for k, v in (("LEAGUE_UNLOCK_TEXT_2", want2), ("LEAGUE_UNLOCK_TEXT_3", want3)) if v}
            assert texts == (want if v4 else {}), (hex(word), v4, texts)
    long = {"GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE": "X" * 300 + " [nCount]"}
    calls, _r, ok = run_fill(lib, EA_NAMES, {0x80: 0b110 | 9 << 8 | 9 << 16}, cars, {}, now=0, texts=long)
    t = [c[2] for c in calls if c[0] == "text" and c[1] == "LEAGUE_UNLOCK_TEXT_2"]
    assert ok and t == ["X" * 240], (len(t[0]) if t else t)
    open_bracket = {"GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE": "FINISH [nCount"}
    calls, _r, ok = run_fill(lib, EA_NAMES, {0x80: 0b110 | 9 << 8 | 9 << 16}, cars, {}, now=0, texts=open_bracket)
    assert ok and [c[2] for c in calls if c[0] == "text" and c[1] == "LEAGUE_UNLOCK_TEXT_2"] == ["FINISH "]
    print("unlock ok")


def run_load(lib, present):
    """Emulate the card setup's layout load 0xa9aec4 (v2: bl load_card).
    The loader is answered by the test: it gives the component children
    when the file is present (our layout, or today's always). Returns
    (loads [(component, name, x2)], regs ok)."""
    uc = emulator(lib)
    comp, arg = ROOT, 0x7777
    uc.mem_write(CARD + 0x270, struct.pack("<Q", comp))
    loads = []

    def hook(uc, addr, size, _):
        x = lambda i: uc.reg_read(X(i))  # noqa: E731
        if addr == LOADER:
            name = cstr(uc, x(1))
            loads.append((x(0), name, x(2)))
            if present or "PRR_" not in name:       # children: begin != end
                uc.mem_write(x(0) + 0x138, struct.pack("<QQ", 0x100, 0x108))
            uc.reg_write(X(0), 1 if present or "PRR_" not in name else 0)
            uc.reg_write(A.UC_ARM64_REG_PC, x(30))
        elif addr == 0xA9AEC8:
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    sp = STACK + 0x80000
    uc.reg_write(A.UC_ARM64_REG_SP, sp)
    for i in range(19, 30):
        uc.reg_write(X(i), CARD if i == 19 else arg if i == 20 else 0x7000 + i)
    uc.reg_write(X(0), comp)
    uc.reg_write(X(1), 0xFEDD00)                    # v1/v2 layout name (0xa9aeb4/0xa9aeb8)
    uc.reg_write(X(2), arg)
    uc.emu_start(0xA9AEC4, 0xA9AECC, count=200)
    ok = (uc.reg_read(A.UC_ARM64_REG_PC) == 0xA9AEC8 and uc.reg_read(A.UC_ARM64_REG_SP) == sp
          and all(uc.reg_read(X(i)) == (CARD if i == 19 else arg if i == 20 else 0x7000 + i)
                  for i in range(19, 30)))
    return loads, ok


def check_load(p2, p1):
    ours = (ROOT, "online_multiplayer/PRR_OMPLeagueCard.xml", 0x7777)
    today = (ROOT, "online_multiplayer/OnlineMultiplayerLandingCardActive.xml", 0x7777)
    loads, ok = run_load(p2, True)
    assert ok and loads == [ours], loads
    loads, ok = run_load(p2, False)
    assert ok and loads == [ours, today], loads                 # v2: today's card instead of a crash
    loads, ok = run_load(p1, False)
    assert ok and loads == [ours], loads                         # v1: one load, the crash case
    print("load ok")


def run_carlist(lib, league):
    """Emulate today's card's car list call 0xa9c2bc..0xa9c2d0; returns
    (x0, w1) at 0xf746ec."""
    uc = emulator(lib)
    uc.mem_write(CARD + 0x420, struct.pack("<Q", OMP))
    uc.mem_write(OMP + 0x1A8, struct.pack("<I", league & 0xFFFFFFFF))
    got = []

    def hook(uc, addr, size, _):
        if addr == 0xF746EC:
            got.append((uc.reg_read(X(0)), uc.reg_read(X(1)) & 0xFFFFFFFF))
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.reg_write(A.UC_ARM64_REG_SP, STACK + 0x80000)
    uc.reg_write(X(29), STACK + 0x80100)
    uc.reg_write(X(0), CARD)
    uc.emu_start(0xA9C2BC, 0xA9C2D4, count=50)
    return got[0]


def check_carlist(p2, p1, dev):
    for league, want in ((1, 1), (2, 2), (3, 3), (0, 1), (4, 1), (-1, 1)):
        assert run_carlist(p2, league) == (OMP, want), (league, run_carlist(p2, league))
        assert run_carlist(p1, league) == run_carlist(dev, league) == (OMP, 1)
    print("car list ok")


def run_tap(lib, ident, name, locks=0, sync=4, long_name=False, opened=None, login=None):
    """Emulate the tap handler from 0xa9b534; returns (where it went,
    omp+0x1a8). opened, if a list, gets (url, title, regs ok at the exit)
    for each call of the in-game browser 0x1cbcb14 (answered by the test).
    login (v8), if a dict: a fake Cloudcell core (GOT 0x1f6d5d0; "core"
    False = null) whose vfunc +0x30 returns a WebBrowserManager ("wb"
    False = null), and prr-login@v5's login_rooms 0x1583c88 answered by the
    test (sets WebBrowserManager+0x101 when "opens"; clobbers x0..x18);
    login["calls"] gets "login", "browser" and ("exit", regs ok)."""
    uc = emulator(lib)
    if login is not None:
        core, wb, get_wb = ROOT + 0x80000, ROOT + 0x81000, VT + 0x90000
        uc.mem_write(0x1F6D5D0, struct.pack("<Q", 0x1F6DA00))
        uc.mem_write(0x1F6DA00, struct.pack("<Q", core if login.get("core", True) else 0))
        uc.mem_write(core, struct.pack("<Q", VT + 0x91000))
        uc.mem_write(VT + 0x91000 + 0x30, struct.pack("<Q", get_wb))
        uc.mem_write(wb + 0x101, b"\0")
        login.setdefault("calls", [])
    opened = [] if opened is None else opened
    sp0 = STACK + 0x80000
    stops = {0xA9B6F8: "race", 0xA9B578: "event", 0xA9B650: "leaderboard", 0xA9B83C: "exit",
             0xA9B5C8: "invite", 0xA9B624: "other", 0xA9B678: "other"}
    uc.mem_write(CARD + 0x420, struct.pack("<Q", OMP))
    uc.mem_write(OMP + 0x1CC, struct.pack("<I", sync))
    uc.mem_write(OMP + 0x80, struct.pack("<I", locks))
    uc.mem_write(OMP + 0x1A8, struct.pack("<I", 0xAA))
    raw = name.encode()
    if long_name:
        uc.mem_write(STR, raw + b"\0")
        uc.mem_write(COMP + 0x38, struct.pack("<QQQ", (len(raw) + 1) | 1, len(raw), STR))
    else:
        assert len(raw) <= 22
        uc.mem_write(COMP + 0x38, bytes([len(raw) * 2]) + raw + b"\0")
    hit = []

    def std_string(a):
        cap, size_, data = struct.unpack("<QQQ", uc.mem_read(a, 24))
        assert cap & 1 and cap - 1 >= size_ and uc.mem_read(data + size_, 1) == b"\0", hex(cap)
        return bytes(uc.mem_read(data, size_)).decode()

    def hook(uc, addr, size, _):
        if login is not None and addr == T.LOGIN_ROOMS:
            login["calls"].append("login")
            if login.get("opens"):
                uc.mem_write(wb + 0x101, b"\1")
            for n in range(19):
                uc.reg_write(X(n), 0xDEAD0000 + n)
            uc.reg_write(A.UC_ARM64_REG_PC, uc.reg_read(X(30)))
        elif login is not None and addr == get_wb:
            assert uc.reg_read(X(0)) == core
            uc.reg_write(X(0), wb if login.get("wb", True) else 0)
            uc.reg_write(A.UC_ARM64_REG_PC, uc.reg_read(X(30)))
        elif addr == BROWSER:
            if login is not None:
                login["calls"].append("browser")
            opened.append([std_string(uc.reg_read(X(0))), std_string(uc.reg_read(X(1)))])
            uc.reg_write(A.UC_ARM64_REG_PC, uc.reg_read(X(30)))
        elif addr == DEFS["STRLEN"]:
            uc.reg_write(X(0), len(cstr(uc, uc.reg_read(X(0)))))
            uc.reg_write(A.UC_ARM64_REG_PC, uc.reg_read(X(30)))
        elif addr in stops:
            hit.append(stops[addr])
            if login is not None:
                login["calls"].append(("exit", uc.reg_read(A.UC_ARM64_REG_SP) == sp0
                                       and uc.reg_read(X(19)) == CARD and uc.reg_read(X(21)) == 0x7021))
            if opened and len(opened[-1]) == 2:
                opened[-1].append(uc.reg_read(A.UC_ARM64_REG_SP) == sp0 and uc.reg_read(X(19)) == CARD
                                  and uc.reg_read(X(21)) == 0x7021)
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.mem_write(COMP + 0x34, struct.pack("<I", ident))
    uc.reg_write(X(0), COMP)
    uc.reg_write(X(19), CARD)
    uc.reg_write(X(21), 0x7021)
    uc.reg_write(A.UC_ARM64_REG_SP, sp0)
    uc.emu_start(0xA9B534, 0xA9B83C + 4, count=400)
    return hit[0] if hit else None, struct.unpack("<I", uc.mem_read(OMP + 0x1A8, 4))[0]


def check_tap(lib, dev, v2):
    for n, L in ((1, 3), (2, 2), (3, 1)):
        name = f"ONLINE_MP_LEAGUE_BTN_{n}"
        for ident in (EA_IDS[name], HIGH_ID, 1):
            for long_name in (False, True):
                assert run_tap(lib, ident, name, long_name=long_name) == ("race", L), (n, hex(ident))
        assert run_tap(v2, EA_IDS[name], name) == ("exit", 0xAA), n               # the b60-alpha bug
        assert run_tap(v2, HIGH_ID, name) == ("race", L), n
    for name in ("ONLINE_MP_EVENT_SELECT_BTN", "ONLINE_MP_LEADERBOARD_BTN"):
        want = "event" if "EVENT" in name else "leaderboard"
        assert run_tap(lib, EA_IDS[name], name, long_name=True)[0] == want, name
    for d in (lib, dev):                                                        # today's ids, as develified
        assert run_tap(d, TAB_EVENT_ID, "x")[0] == "event"
        assert run_tap(d, TAB_LB_ID, "x")[0] == "leaderboard"
        assert run_tap(d, MAIN_BTN_ID, "x")[0] == "race"
        assert run_tap(d, 0x5282C80F, "x")[0] == run_tap(d, 0x5B2C91D8, "x")[0] == "other"
    assert run_tap(lib, EA_IDS["ONLINE_MP_LEAGUE_BTN_1"], "ONLINE_MP_LEAGUE_BTN_1", locks=1) == ("exit", 0xAA)
    assert run_tap(lib, 1, "ONLINE_MP_LEAGUE_BTN_3", locks=0b100) == ("exit", 0xAA)
    assert run_tap(lib, 1, "ONLINE_MP_LEAGUE_BTN_2", locks=0b100) == ("race", 2)
    assert run_tap(lib, 1, "ONLINE_MP_LEAGUE_BTN_1", sync=3) == ("exit", 0xAA)
    for bad in ("ONLINE_MP_LEAGUE_BTN_4", "ONLINE_MP_LEAGUE_BTN_1x", "ONLINE_MP_LEAGUE_BTN_", "MAIN_BTN"):
        assert run_tap(lib, 1, bad, long_name=len(bad) > 22) == ("exit", 0xAA), bad
    assert run_tap(lib, 1, "ONLINE_MP_EVENT_SELECT_BTN", long_name=True)[0] == "event"
    assert run_tap(lib, 1, "ONLINE_MP_LEADERBOARD_BTN", long_name=True)[0] == "leaderboard"
    assert run_tap(lib, 1, "ONLINE_MP_LEADERBOARD_BTNX", long_name=True)[0] == "exit"
    assert run_tap(lib, INVITE_ID, "INVITE_FRIEND_BUTTON")[0] == "invite"
    assert run_tap(dev, 1, "ONLINE_MP_LEAGUE_BTN_1")[0] == "exit"
    assert run_tap(dev, EA_IDS["ONLINE_MP_LEAGUE_BTN_1"], "ONLINE_MP_LEAGUE_BTN_1")[0] == "exit"
    assert run_tap(dev, INVITE_ID, "x")[0] == "invite"
    print("tap ok")


def check_rooms(p7, p6, dev, url_lib, url):
    """v7: the ROOMS tap opens the Rooms page; v6 / develified don't."""
    for d, want in ((p7, T.ROOMS_URL), (url_lib, url)):
        for long_name in (False, True):
            opened = []
            assert run_tap(d, ROOMS_ID, "PRR_ROOMS_BTN", long_name=long_name, opened=opened) == ("exit", 0xAA)
            assert [tuple(o) for o in opened] == [(want, "ROOMS", True)], opened
    for d in (p6, dev):
        opened = []
        assert run_tap(d, ROOMS_ID, "PRR_ROOMS_BTN", opened=opened)[0] == "exit" and not opened
    opened = []                                     # other ids never open it
    for ident in (TAB_EVENT_ID, TAB_LB_ID, INVITE_ID, ROOMS_ID + 1, ROOMS_ID - 1, HIGH_ID):
        run_tap(p7, ident, "x", opened=opened)
    assert not opened, opened
    print("rooms tap ok")


def check_rooms_login(p8, url_lib8, url):
    """v8: the ROOMS tap calls login_rooms; when the browser didn't open
    (no member, no secret, null core or browser) the public page as v7."""
    for d, want in ((p8, T.ROOMS_URL), (url_lib8, url)):
        for long_name in (False, True):
            lg, opened = {"opens": True}, []
            assert run_tap(d, ROOMS_ID, "PRR_ROOMS_BTN", long_name=long_name, opened=opened, login=lg) == ("exit", 0xAA)
            assert lg["calls"] == ["login", ("exit", True)] and not opened, lg
            for lg in ({"opens": False}, {"core": False}, {"wb": False}, {"opens": True, "wb": False}):
                opened = []
                assert run_tap(d, ROOMS_ID, "PRR_ROOMS_BTN", long_name=long_name, opened=opened,
                               login=lg) == ("exit", 0xAA)
                assert lg["calls"] == ["login", "browser", ("exit", True)], lg
                assert [tuple(o) for o in opened] == [(want, "ROOMS", True)], opened
    for ident in (TAB_EVENT_ID, TAB_LB_ID, INVITE_ID, ROOMS_ID + 1, ROOMS_ID - 1, HIGH_ID):
        lg = {"opens": True}
        run_tap(p8, ident, "x", login=lg)
        assert "login" not in lg["calls"] and "browser" not in lg["calls"], (ident, lg)
    print("rooms login tap ok")


def run_topbar(lib, present):
    """Emulate the card constructor's layout load 0xa9a5c4; the loader is
    answered by the test (children when the file is there). Returns
    (loads [(x0, name, x2)], w0, regs ok)."""
    uc = emulator(lib)
    arg = 0x7777
    loads = []

    def hook(uc, addr, size, _):
        x = lambda i: uc.reg_read(X(i))  # noqa: E731
        if addr == LOADER:
            name = cstr(uc, x(1))
            loads.append((x(0), name, x(2)))
            there = present or "PRR_" not in name
            if there:
                uc.mem_write(x(0) + 0x138, struct.pack("<QQ", 0x100, 0x108))
            uc.reg_write(X(0), 0x5A00 | (len(loads) if there else 0))   # w0: the result (bit 0 for the caller)
            for i in range(1, 19):                                       # the loader may clobber these
                uc.reg_write(X(i), 0xDEAD0000 + i)
            uc.reg_write(A.UC_ARM64_REG_PC, x(30))
        elif addr == 0xA9A5C8:
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    sp = STACK + 0x80000
    uc.reg_write(A.UC_ARM64_REG_SP, sp)
    for i in range(19, 30):
        uc.reg_write(X(i), CARD if i == 19 else 0x7000 + i)
    uc.reg_write(X(0), CARD)
    uc.reg_write(X(1), EA_TOPBAR)
    uc.reg_write(X(2), arg)
    uc.emu_start(0xA9A5C4, 0xA9A5CC, count=200)
    ok = (uc.reg_read(A.UC_ARM64_REG_PC) == 0xA9A5C8 and uc.reg_read(A.UC_ARM64_REG_SP) == sp
          and all(uc.reg_read(X(i)) == (CARD if i == 19 else 0x7000 + i) for i in range(19, 30)))
    return loads, uc.reg_read(X(0)) & 0xFFFFFFFF, ok


def check_topbar(p7, p6, dev):
    ours = (CARD, "online_multiplayer/PRR_OMPTopBar.xml", 0x7777)
    ea = (CARD, "online_multiplayer/OnlineMultiplayerTopBarButton.xml", 0x7777)
    loads, w0, ok = run_topbar(p7, True)
    assert ok and loads == [ours] and w0 == 0x5A01, (loads, hex(w0))
    loads, w0, ok = run_topbar(p7, False)
    assert ok and loads == [ours, ea] and w0 == 0x5A02, (loads, hex(w0))     # today's two tabs
    for d in (p6, dev):
        for present in (True, False):
            loads, w0, ok = run_topbar(d, present)
            assert ok and loads == [ea] and w0 == 0x5A01, loads
    print("tab bar load ok")


# ---------------------------------------------------------------- v9: the ROOMS panel
NEW, CTOR, ADDCHILD, SETVIS, SETEN, SYNC, JOIN = 0x1E17B40, 0x10BA7EC, 0x10BA764, 0x10BD714, 0x10BD978, 0xF753D4, 0xF78BCC
CLASS_GOT, CLASS = 0x1F6DD38, 0x1F6DF00
PANEL_ROOT, PANEL_VT, PANEL_FIND = ROOT + 0x40000, VT + 0x40000, FINDF + 0x40000
ROOMS_BTN, EV_BTN, LB_BTN, CARD_PANEL, LB_PANEL, CONTENT = (COMP + 0x80000 + 0x400 * i for i in range(6))
CARD_VT, CARD_FIND_ID = VT + 0x50000, FINDF + 0x50000
HEAP = CARS + 0x40000
OPEN_ROOMS_LOGIN, TAP_NAMES_AT = 0x1151BB0, 0xFEDC44
PANEL_NAMES = ([f"ROOM_{k}_{n}" for k in ("ROW", "NAME", "INFO", "PLAYERS") for n in range(1, 6)]
               + ["ROOMS_EMPTY"])
LINK = "rr3://MultiplayerInvite/mp.example:62003:1234567:89012345:6001:1"    # made up


def field18(rooms, titles=("C", "B", "A")):
    """10536 field 18 as CC v6.70 writes it for omp-leaguecard@v9."""
    return "|".join(list(titles) + [p for r in rooms for p in r]).encode()


class V9:
    """A v9 card for the emulator: the card at CARD (+0x420 = OMP, +0x440 =
    the panel, +0x448 = the ROOMS button), the game's calls answered and
    recorded in self.calls."""

    def __init__(self, lib, panel=True, rooms_btn=True, omp=True, f18=b"", present=True, ev_lb=True):
        self.uc = uc = emulator(lib)
        self.calls, self.heap, self.present = [], HEAP, present
        uc.mem_write(CARD + 0x420, struct.pack("<Q", OMP if omp else 0))
        uc.mem_write(CARD + 0x440, struct.pack("<QQ", PANEL_ROOT if panel else 0, ROOMS_BTN if rooms_btn else 0))
        uc.mem_write(CARD + 0x268, struct.pack("<Q", CONTENT))
        uc.mem_write(CARD + 0x270, struct.pack("<QQ", CARD_PANEL, LB_PANEL))
        uc.mem_write(CARD + 0x298, struct.pack("<QQ", EV_BTN if ev_lb else 0, LB_BTN if ev_lb else 0))
        uc.mem_write(CARD + 0x260, struct.pack("<I", 3))
        uc.mem_write(CARD, struct.pack("<Q", CARD_VT))
        uc.mem_write(CARD_VT + 0x28, struct.pack("<Q", CARD_FIND_ID))
        uc.mem_write(PANEL_ROOT, struct.pack("<Q", PANEL_VT))
        uc.mem_write(PANEL_VT + 0x30, struct.pack("<Q", PANEL_FIND))
        uc.mem_write(CLASS_GOT, struct.pack("<Q", CLASS))
        uc.mem_write(OMP + 0x1CC, struct.pack("<I", 4))
        put_string(uc, OMP + 0x128, f18, STR + 0xC0000)
        self.comps = {n: COMP + 0x40000 + 0x100 * i for i, n in enumerate(PANEL_NAMES)}
        self.names = {**{v: k for k, v in self.comps.items()}, CARD_PANEL: "card", LB_PANEL: "leaderboard",
                      ROOMS_BTN: "ROOMS", EV_BTN: "ONLINE EVENT", LB_BTN: "LEADERBOARD", PANEL_ROOT: "panel",
                      CONTENT: "CONTENT_FRAME"}
        uc.hook_add(UC_HOOK_CODE, self.hook)

    def name(self, a):
        return self.names.get(a, a)

    def ret(self, value=None):
        if value is not None:
            self.uc.reg_write(X(0), value & 0xFFFFFFFFFFFFFFFF)
        for n in range(1, 19):                          # the callee may clobber these
            self.uc.reg_write(X(n), 0xDEAD0000 + n)
        self.uc.reg_write(A.UC_ARM64_REG_PC, self.uc.reg_read(X(30)))

    def hook(self, uc, addr, size, _):
        x = lambda i: uc.reg_read(X(i))  # noqa: E731
        if addr == NEW:
            p, self.heap = self.heap, self.heap + 0x800
            uc.mem_write(p, b"\xAA" * 0x800)
            self.calls.append(("new", x(0)))
            self.ret(p)
        elif addr == CTOR:
            self.calls.append(("ctor", x(0), x(1)))
            uc.mem_write(x(0) + 0x138, struct.pack("<QQ", 0, 0))
            self.ret()
        elif addr == LOADER:
            self.calls.append(("load", x(0), cstr(uc, x(1)), x(2)))
            if self.present:
                uc.mem_write(x(0) + 0x138, struct.pack("<QQ", 0x100, 0x108))
            self.ret(1)
        elif addr == ADDCHILD:
            self.calls.append(("add", self.name(x(0)), x(1), x(2) & 0xFFFFFFFF))
            self.ret()
        elif addr == DEFS["SHOW"]:
            self.calls.append(("show", self.name(x(0)), x(1) & 1))
            self.ret()
        elif addr == SETVIS:                            # EA's own tab code calls it directly
            self.calls.append(("show", self.name(x(0)), x(1) & 1))
            self.ret()
        elif addr == SETEN:
            assert x(0), "SetEnabled(NULL)"
            self.calls.append(("enable", self.name(x(0)), x(1) & 1))
            self.ret()
        elif addr == CARD_FIND_ID:
            assert x(0) == CARD and x(2) & 0xFFFFFFFF == 0 and x(3) & 0xFFFFFFFF == 0
            self.calls.append(("find_id", x(1) & 0xFFFFFFFF))
            self.ret(ROOMS_BTN if x(1) & 0xFFFFFFFF == ROOMS_ID else 0)
        elif addr == PANEL_FIND:
            assert x(0) == PANEL_ROOT and x(2) == 0 and x(3) == 0
            n = cstr(uc, x(1))
            self.calls.append(("find", n))
            self.ret(self.comps.get(n, 0))
        elif addr == DEFS["SETTEXT"]:
            if x(0):
                cap, size_, data = struct.unpack("<QQQ", uc.mem_read(x(1), 24))
                assert cap & 1 and cap > size_
                self.calls.append(("text", self.name(x(0)), bytes(uc.mem_read(data, size_)).decode("latin-1")))
            self.ret()
        elif addr == DEFS["STRLEN"]:
            self.ret(len(cstr(uc, x(0)).encode("latin-1")))
        elif addr == SYNC:
            self.calls.append(("sync", x(0), x(1) & 0xFFFFFFFF))
            self.ret()
        elif addr == JOIN:
            self.calls.append(("join", cstr(uc, x(0)), cstr(uc, x(1))))
            self.ret()
        elif addr == OPEN_ROOMS_LOGIN:
            self.calls.append(("site",))
            self.ret()
        elif addr == 0xA9B868:                          # the leaderboard's reload
            assert x(0) == CARD
            self.calls.append(("reload",))
            self.ret()
        elif addr == 0x109F730:                         # EA's log
            self.ret()
        elif addr == DEFS["COUNT"]:
            self.calls.append(("count", x(1) & 0xFFFFFFFF))
            self.ret(77)
        elif addr == FINDF:                             # the card's root (fill): today's layout
            self.ret(0)
        elif addr in self.stops:
            self.hit = self.stops[addr]
            self.regs_at_stop = [uc.reg_read(X(i)) for i in range(31)] + [0, uc.reg_read(A.UC_ARM64_REG_SP)]
            uc.emu_stop()

    def run(self, start, stops, regs=None, count=60000):
        uc = self.uc
        self.stops, self.hit = stops, None
        sp = STACK + 0x80000
        uc.reg_write(A.UC_ARM64_REG_SP, sp)
        for i in range(19, 30):
            uc.reg_write(X(i), 0x7000 + i)
        uc.reg_write(X(19), CARD)
        for k, v in (regs or {}).items():
            uc.reg_write(X(k), v)
        uc.emu_start(start, 0xFFFFFFFC, count=count)
        r = self.regs_at_stop
        kept = r[32] == sp and r[19] == CARD and all(r[i] == (regs or {}).get(i, 0x7000 + i) for i in range(20, 29))
        return self.hit, kept

    def word(self, off, n=4):
        return int.from_bytes(bytes(self.uc.mem_read(CARD + off, n)), "little")


def check_new0(p9, p8):
    for lib, size, zero in ((p9, 0x450, True), (p8, 0x440, False)):
        e = V9(lib)
        hit, kept = e.run(0xA99D94, {0xA99D9C: "after"})
        assert hit == "after" and kept and e.calls == [("new", size)], e.calls
        obj = e.regs_at_stop[0]
        tail = bytes(e.uc.mem_read(obj + 0x440, 16))
        assert (tail == bytes(16)) == zero and bytes(e.uc.mem_read(obj + 0x430, 16)) == b"\xAA" * 16, tail
    print("v9 new0 ok")


def check_setup(p9, p8):
    """0xa9aefc: the panel made, loaded, added hidden; +0x440/+0x448 only with the file."""
    for present in (True, False):
        e = V9(p9, panel=False, rooms_btn=False, present=present)
        hit, kept = e.run(0xA9AEFC, {0xA9AF00: "after"}, regs={20: CARD + 0x240})
        assert hit == "after" and kept, (hit, kept)
        assert e.regs_at_stop[0] == CARD_PANEL                      # the moved ldr x0, [x19, #0x270]
        p = HEAP
        want = [("new", 0x240), ("ctor", p, CLASS), ("load", p, "online_multiplayer/PRR_OMPRooms.xml", CARD + 0x240),
                ("add", "CONTENT_FRAME", p, 0xFFFFFFFF), ("show", p, 0)]
        assert e.calls[:5] == want, e.calls
        if present:
            assert e.calls[5:] == [("find_id", ROOMS_ID)], e.calls
            assert (e.word(0x440, 8), e.word(0x448, 8)) == (p, ROOMS_BTN)
        else:
            assert e.calls[5:] == [] and (e.word(0x440, 8), e.word(0x448, 8)) == (0, 0), e.calls
    e = V9(p8, panel=False, rooms_btn=False)
    hit, kept = e.run(0xA9AEFC, {0xA9AF00: "after"}, regs={20: CARD + 0x240})
    assert hit == "after" and e.calls == [] and e.regs_at_stop[0] == CARD_PANEL
    print("v9 setup ok")


def run_v9_tap(lib, ident, **kw):
    e = V9(lib, **kw)
    stops = {0xA9B83C: "exit", TAP_NAMES_AT: "names", 0xA9B5C8: "invite", 0xA9B6F8: "race"}
    uc = e.uc
    uc.mem_write(COMP + 0x34, struct.pack("<I", ident))
    uc.mem_write(COMP + 0x38, bytes([2 * 4]) + b"none" + b"\0")
    hit, kept = e.run(0xA9B534, stops, regs={0: COMP, 21: 0x7021})
    return e, hit, kept


def check_tabs(p9, p8):
    """ONLINE EVENT and LEADERBOARD from state 3 hide the panel and enable ROOMS."""
    for ident, state in ((TAB_EVENT_ID, 1), (TAB_LB_ID, 2)):
        e, hit, kept = run_v9_tap(p9, ident)
        assert hit == "exit" and kept and e.word(0x260) == state, (hit, kept, e.word(0x260))
        tail = e.calls[-3:] if state == 2 else e.calls[-2:]
        want = [("show", "panel", 0), ("enable", "ROOMS", 1)] + ([("reload",)] if state == 2 else [])
        assert tail == want, e.calls
        shown = [c for c in e.calls if c[0] == "show"]
        assert ("show", "card" if state == 1 else "leaderboard", 1) in shown
        for kw in ({"panel": False, "rooms_btn": False}, {"rooms_btn": False}):     # nothing to hide: no crash
            e, hit, kept = run_v9_tap(p9, ident, **kw)
            assert hit == "exit" and kept and not [c for c in e.calls if c[0] == "enable" and c[1] == "ROOMS"]
        e, hit, kept = run_v9_tap(p8, ident)            # v8: EA's only
        assert hit == "exit" and ("show", "panel", 0) not in e.calls
    print("v9 tabs ok")


def check_rooms_show(p9):
    rooms = [("Saturday Night Race", "Spa - 3 laps - B League - in 25 min", "3/8", LINK)]
    e, hit, kept = run_v9_tap(p9, ROOMS_ID, f18=field18(rooms))
    assert hit == "exit" and kept and e.word(0x260) == 3
    head = [c for c in e.calls if c[0] in ("show", "enable", "sync")][:7]
    assert head == [("show", "card", 0), ("show", "leaderboard", 0), ("show", "panel", 1),
                    ("enable", "ONLINE EVENT", 1), ("enable", "LEADERBOARD", 1), ("enable", "ROOMS", 0),
                    ("sync", OMP, 1)], head
    texts = {c[1]: c[2] for c in e.calls if c[0] == "text"}
    assert texts["ROOM_NAME_1"] == "Saturday Night Race" and texts["ROOM_PLAYERS_1"] == "3/8", texts
    assert "site" not in [c[0] for c in e.calls]
    e, hit, kept = run_v9_tap(p9, ROOMS_ID, panel=False)        # no layout: the site, as v8
    assert hit == "exit" and kept and e.calls == [("site",)], e.calls
    e, hit, kept = run_v9_tap(p9, ROOMS_ID, omp=False, rooms_btn=False, ev_lb=False)   # no schedule: no sync
    assert hit == "exit" and kept and not [c for c in e.calls if c[0] in ("sync", "enable")], e.calls
    print("v9 rooms tab ok")


def run_v9_fill(lib, rooms=(), f18=None, **kw):
    """The card's redraw 0xa9cac0..0xa9cacc with today's layout in the card
    (fill only counts) and the panel; returns (shown, texts, result, ok)."""
    e = V9(lib, f18=field18(rooms) if f18 is None else f18, **kw)
    e.uc.mem_write(ROOT, struct.pack("<Q", VT))
    e.uc.mem_write(VT + 0x30, struct.pack("<Q", FINDF))
    e.uc.mem_write(CARD + 0x270, struct.pack("<Q", ROOT))
    hit, kept = e.run(0xA9CAC0, {0xA9CACC: "back"})
    assert hit == "back"
    shown, texts = {}, {}
    for c in e.calls:
        if c[0] == "show":
            shown[c[1]] = c[2]
        elif c[0] == "text":
            texts[c[1]] = c[2]
    return shown, texts, e.regs_at_stop[0] & 0xFFFFFFFF, kept, e.calls


def check_rooms_fill(p9, p8):
    rooms = [(f"Room {n}", f"Track {n} - {n} laps - C League - in {5 * n} min", f"{n}/8", LINK) for n in range(1, 6)]
    for count in (0, 3, 5):
        shown, texts, result, kept, calls = run_v9_fill(p9, rooms[:count])
        assert kept and result == 77, (kept, result)
        for n in range(1, 6):
            assert shown[f"ROOM_ROW_{n}"] == (n <= count), (count, n, shown)
            if n <= count:
                assert (texts[f"ROOM_NAME_{n}"], texts[f"ROOM_INFO_{n}"], texts[f"ROOM_PLAYERS_{n}"]) == rooms[n - 1][:3]
            else:
                assert f"ROOM_NAME_{n}" not in texts, (count, n)
        assert shown["ROOMS_EMPTY"] == (count == 0), (count, shown)
    for f18 in (b"", b"C|B|A", b"C|B"):                             # no rooms, short fields
        shown, texts, result, kept, _ = run_v9_fill(p9, f18=f18)
        assert kept and shown["ROOMS_EMPTY"] == 1 and not texts and all(shown[f"ROOM_ROW_{n}"] == 0 for n in range(1, 6))
    long = [("N" * 70, "I" * 60 + " - in 5 min", "12/16", LINK)]    # cut at 55 characters (the 56-byte buffer)
    shown, texts, _r, kept, _ = run_v9_fill(p9, long)
    assert kept and texts["ROOM_NAME_1"] == "N" * 55 and texts["ROOM_INFO_1"] == "I" * 55 and texts["ROOM_PLAYERS_1"] == "12/16"
    gap = [("", "x", "1/8", LINK), ("B room", "y", "2/8", LINK)]     # an empty name hides its row only
    shown, texts, _r, kept, _ = run_v9_fill(p9, gap)
    assert shown["ROOM_ROW_1"] == 0 and shown["ROOM_ROW_2"] == 1 and texts["ROOM_NAME_2"] == "B room"
    assert shown["ROOMS_EMPTY"] == 0
    shown, texts, result, kept, calls = run_v9_fill(p9, rooms, panel=False)     # no panel: fill only
    assert kept and result == 77 and not shown and not texts and not [c for c in calls if c[0] == "find"]
    shown, texts, result, kept, calls = run_v9_fill(p8, rooms)                   # v8: never
    assert kept and result == 77 and not [c for c in calls if c[0] == "find"]
    print("v9 rooms fill ok (0, 3, 5 rooms)")


def run_part(lib, f18, i, size, omp=True):
    e = V9(lib, f18=f18)
    buf = STR + 0x10000
    e.uc.mem_write(buf, b"\x55" * 300)
    e.uc.reg_write(X(30), 0xFFF0)
    e.stops, e.hit = {0xFFF0: "ret"}, None
    e.uc.reg_write(A.UC_ARM64_REG_SP, STACK + 0x80000)
    for k, v in ((0, OMP if omp else 0), (1, i), (2, buf), (3, size)):
        e.uc.reg_write(X(k), v)
    e.uc.emu_start(T.PANEL_SYMS["part"], 0xFFFFFFFC, count=20000)
    assert e.hit == "ret"
    n = e.regs_at_stop[0]
    s = bytes(e.uc.mem_read(buf, 300))
    assert s[n] == 0 and b"\0" not in s[:n] and s[n + 1] == 0x55, (n, s[:n + 2])
    return s[:n].decode("latin-1")


def check_part(p9):
    f = b"C|B|A|one|two||four"
    assert [run_part(p9, f, i, 56) for i in range(9)] == ["C", "B", "A", "one", "two", "", "four", "", ""]
    long = ("x" * 30 + "|" + "y" * 200).encode()                   # a long std::string
    assert run_part(p9, long, 0, 56) == "x" * 30 and run_part(p9, long, 1, 56) == "y" * 55
    assert run_part(p9, long, 1, 128) == "y" * 127
    assert run_part(p9, b"", 0, 56) == "" and run_part(p9, f, 0, 56, omp=False) == ""
    print("v9 part ok")


def check_join(p9, p8):
    when_full = ("Open Room", "Silverstone - 2 laps - A League - when full", "1/8", LINK + "x")
    timed = ("Saturday Night Race", "Spa - 3 laps - B League - in 25 min", "3/8", LINK)
    no_sep = ("Plain", "no separator here", "0/8", LINK + "y")
    nameless = ("", "Spa - 3 laps - B League - in 1 min", "0/8", LINK + "z")
    nolink = ("Soon", "Spa - 3 laps - B League - opens in 40 min", "0/8", "")
    longname = ("L" * 70, "T - in 2 h 5 min", "0/8", "rr3://MultiplayerInvite/" + "9" * 103)    # 127 characters
    rooms = [timed, when_full, no_sep, nameless, nolink]
    want = {1: ("Saturday Night Race - in 25 min", LINK), 2: ("Open Room - when full", LINK + "x"),
            3: ("Plain", LINK + "y"), 4: (" ", LINK + "z"), 5: None}
    for n in range(1, 6):
        e, hit, kept = run_v9_tap(p9, 1700000100 + n, f18=field18(rooms))
        assert hit == "exit" and kept, (n, hit, kept)
        joins = [c for c in e.calls if c[0] == "join"]
        assert joins == ([("join",) + want[n]] if want[n] else []), (n, joins)
    e, hit, kept = run_v9_tap(p9, 1700000101, f18=field18([longname]))
    assert hit == "exit" and kept and [c for c in e.calls if c[0] == "join"] == [
        ("join", "L" * 55 + " - in 2 h 5 min", longname[3])], e.calls
    assert len(longname[3]) == 127
    for n in (1, 3):                                                # rooms missing: nothing
        e, hit, kept = run_v9_tap(p9, 1700000100 + n, f18=field18([timed, when_full][:n - 1]))
        assert hit == "exit" and kept and not [c for c in e.calls if c[0] == "join"]
    e, hit, kept = run_v9_tap(p9, 1700000101, f18=field18([timed]), omp=False)
    assert hit == "exit" and kept and not [c for c in e.calls if c[0] == "join"]
    e, hit, kept = run_v9_tap(p9, T.SITE_ID, f18=field18([timed]))        # OPEN SITE
    assert hit == "exit" and kept and e.calls == [("site",)], e.calls
    for ident in (1700000100, 1700000107, ROOMS_ID + 1, HIGH_ID):           # not ours: TAP_NAMES, x0 kept
        e, hit, kept = run_v9_tap(p9, ident, f18=field18([timed]))
        assert hit == "names" and e.regs_at_stop[0] == COMP and not e.calls, (ident, hit, e.calls)
    for ident in (1700000101, T.SITE_ID):                                    # v8: not handled
        e, hit, kept = run_v9_tap(p8, ident, f18=field18([timed]))
        assert hit == "names" and not e.calls, (ident, hit, e.calls)
    print("v9 join ok")


def asm_bytes():
    if not all(shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")):
        print("skipped: llvm-mc / ld.lld / llvm-objcopy not installed")
        return
    with tempfile.TemporaryDirectory() as t:
        o, e, b = (os.path.join(t, n) for n in ("c.o", "c.elf", "c.bin"))
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
        caves = {}
        for v, unlock, cartext in ((2, DEFS["SHOW"], DEFS["CARNAME"]), (4, DEFS["UNLOCK"], DEFS["CARNAME"]),
                                   (5, DEFS["UNLOCK"], DEFS["CARTEXT"])):
            defs = dict(DEFS, UNLOCK=unlock, CARTEXT=cartext)
            subprocess.run(["ld.lld", f"-Ttext={T.CAVE:#x}", "-e", "fill", "-o", e, o]
                           + [f"--defsym={k}={v:#x}" for k, v in defs.items()], check=True)
            subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, b], check=True)
            raw = open(b, "rb").read()
            caves[v] = raw + b"\0" * ((-len(raw)) % 4)
        o6 = os.path.join(t, "c6.o")
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", "--defsym=V6=1", ASM, "-o", o6], check=True)
        subprocess.run(["ld.lld", f"-Ttext={T.CAVE:#x}", "-e", "fill", "-o", e, o6]
                       + [f"--defsym={k}={v:#x}" for k, v in DEFS.items()], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, b], check=True)
        raw6 = open(b, "rb").read()
        assert raw6 + b"\0" * ((-len(raw6)) % 4) == T.CAVE_V6, "v6 main cave differs from the asm"
        subprocess.run(["ld.lld", f"-Ttext={T.CAVE:#x}", "-e", "fill", "-o", e, o]       # back to v2..v5 for nm
                       + [f"--defsym={k}={v:#x}" for k, v in DEFS.items()], check=True)
        raw = caves[2]
        assert caves[4] == T.CAVE_V4, "v4 main cave differs from the asm"
        assert caves[5] == T.CAVE_V5, "v5 main cave differs from the asm"
        uo, ue = os.path.join(t, "u.o"), os.path.join(t, "u.elf")
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM_UNLOCK, "-o", uo], check=True)
        subprocess.run(["ld.lld", f"-Ttext={T.UNLOCK:#x}", f"--section-start=.prr_carname={T.CARTEXT:#x}",
                        f"--section-start=.prr_rowtext={T.ROWTEXT:#x}", f"--defsym=TRACK={TRACK:#x}",
                        f"--defsym=TRACKS_GOT={TRACKS_GOT:#x}",
                        f"--defsym=CARNAME={DEFS['CARNAME']:#x}", f"--defsym=SHOW={DEFS['SHOW']:#x}",
                        f"--defsym=GETTEXT={GETTEXT:#x}", "--defsym=FIND=0xfedb58", "--defsym=MKNAME=0xfedb90",
                        "--defsym=SETTEXT_H=0xfedbbc", "--defsym=PUTU=0xfedbf8", "-e", "unlock", "-o", ue, uo],
                       check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", ue, b], check=True)
        u = open(b, "rb").read()
        assert u + b"\0" * ((-len(u)) % 4) == T.UNLOCK_V4, "unlock differs from the asm"
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.prr_carname", ue, b], check=True)
        assert open(b, "rb").read() == T.CARTEXT_V5, "carname_text differs from the asm"
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.prr_rowtext", ue, b], check=True)
        r = open(b, "rb").read()
        assert r + b"\0" * ((-len(r)) % 4) == T.ROWTEXT_V6, "rowtext differs from the asm"
        lo, le = os.path.join(t, "l.o"), os.path.join(t, "l.elf")
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM_LOAD, "-o", lo], check=True)
        subprocess.run(["ld.lld", f"--section-start=.prr_load={T.LOAD_CARD:#x}",
                        f"--section-start=.prr_league={T.LEAGUE:#x}", f"--section-start=.prr_stub={T.STUB:#x}",
                        f"--defsym=LOADER={LOADER:#x}", f"--defsym=TODAY={TODAY:#x}",
                        f"--defsym=TAP_NAMES={T.TAP_NAMES:#x}", f"--defsym=TAB_EVENT={DEFS['TAB_EVENT']:#x}",
                        "-e", "load_card", "-o", le, lo], check=True)
        nm = subprocess.run(["llvm-nm", e], capture_output=True, text=True).stdout if shutil.which("llvm-nm") else ""
        if nm:
            assert f"{T.TAP_NAMES:016x} T tap_names" in nm, "tap_names moved"
            for name, addr in (("find", 0xFEDB58), ("mkname", 0xFEDB90), ("settext", 0xFEDBBC), ("putu", 0xFEDBF8)):
                assert f"{addr:016x} t {name}" in nm, f"{name} moved (unlock calls it)"
        ro, re_ = os.path.join(t, "r.o"), os.path.join(t, "r.elf")
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM_ROOMS, "-o", ro], check=True)
        subprocess.run(["ld.lld", f"-Ttext={T.ROOMS:#x}", f"--defsym=LOADER={LOADER:#x}",
                        f"--defsym=EA_TOPBAR={EA_TOPBAR:#x}", f"--defsym=INVITE={DEFS['INVITE']:#x}",
                        f"--defsym=TAP_EXIT={DEFS['TAP_EXIT']:#x}", f"--defsym=TAP_NAMES={T.TAP_NAMES:#x}",
                        f"--defsym=STRLEN={DEFS['STRLEN']:#x}", f"--defsym=BROWSER={BROWSER:#x}",
                        "-e", "load_tab", "-o", re_, ro], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", re_, b], check=True)
        assert open(b, "rb").read() == T.ROOMS_V7 + bytes(T.ROOMS_URL_SIZE), "rooms code differs from the asm"
        if shutil.which("llvm-nm"):
            rnm = subprocess.run(["llvm-nm", re_], capture_output=True, text=True).stdout
            for name, addr in (("load_tab", T.ROOMS), ("rooms_tap", 0x1151A8C), ("s_url", T.ROOMS_URL_AT)):
                assert f"{addr:016x} T {name}" in rnm, f"{name} moved"
        lo8, le8 = os.path.join(t, "rl.o"), os.path.join(t, "rl.elf")
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM_ROOMS_LOGIN, "-o", lo8], check=True)
        subprocess.run(["ld.lld", f"-Ttext={T.ROOMS_LOGIN:#x}", f"--defsym=LOGIN_ROOMS={T.LOGIN_ROOMS:#x}",
                        "--defsym=CC_GOT=0x1f6d5d0", f"--defsym=OPEN_ROOMS={T.ROOMS + 0x60:#x}",
                        "-e", "open_rooms_login", "-o", le8, lo8], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", le8, b], check=True)
        assert open(b, "rb").read() == T.ROOMS_LOGIN_V8, "open_rooms_login differs from the asm"
        if shutil.which("llvm-nm"):
            assert f"{T.ROOMS + 0x60:016x} T open_rooms" in rnm, "open_rooms moved"
        po, pe = os.path.join(t, "p.o"), os.path.join(t, "p.elf")
        subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", ASM_PANEL, "-o", po], check=True)
        subprocess.run(["ld.lld", f"-Ttext={T.PANEL:#x}", f"--defsym=NEW={NEW:#x}", f"--defsym=CLASS_GOT={CLASS_GOT:#x}",
                        f"--defsym=CTOR={CTOR:#x}", f"--defsym=LOADER={LOADER:#x}", f"--defsym=ADDCHILD={ADDCHILD:#x}",
                        f"--defsym=SHOW={DEFS['SHOW']:#x}", f"--defsym=SETEN={SETEN:#x}", f"--defsym=SYNC={SYNC:#x}",
                        f"--defsym=JOIN={JOIN:#x}", f"--defsym=FILL={T.FILL:#x}", "--defsym=FIND=0xfedb58",
                        "--defsym=MKNAME=0xfedb90", "--defsym=SETTEXT_H=0xfedbbc",
                        f"--defsym=TAP_EXIT={DEFS['TAP_EXIT']:#x}", f"--defsym=TAP_NAMES={T.TAP_NAMES:#x}",
                        f"--defsym=OPEN_ROOMS_LOGIN={T.ROOMS_LOGIN:#x}", "-e", "new0", "-o", pe, po], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", pe, b], check=True)
        raw9 = open(b, "rb").read()
        assert raw9 + b"\0" * ((-len(raw9)) % 4) == T.PANEL_V9, "the rooms panel code differs from the asm"
        if shutil.which("llvm-nm"):
            pnm = subprocess.run(["llvm-nm", pe], capture_output=True, text=True).stdout
            for name, addr in T.PANEL_SYMS.items():
                assert f"{addr:016x} T {name}" in pnm, f"{name} moved"
            assert f"{T.ROOMS_LOGIN:016x} T open_rooms_login" in subprocess.run(
                ["llvm-nm", le8], capture_output=True, text=True).stdout
        part = {}
        for sec in ("prr_load", "prr_league", "prr_stub"):
            subprocess.run(["llvm-objcopy", "-O", "binary", f"--only-section=.{sec}", le, b], check=True)
            part[sec] = open(b, "rb").read()
    assert raw == T.CAVE_V2, "cave bytes differ from the asm"
    i = T.FILL_DONE_W1 - T.CAVE
    assert raw[:i] == T.CAVE_V1[:i] and raw[i + 4:] == T.CAVE_V1[i + 4:], "v1 and v2 differ beyond fill_done"
    assert part["prr_load"] == T.LOAD_V2 and part["prr_league"] == T.LEAGUE_V2, "load_card / league differ"
    assert part["prr_stub"] == T.STUB_V3, "tap_low differs"
    print("asm bytes match")


def run(cmd):
    r = subprocess.run([sys.executable, TOOL] + cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    dev = bytearray(gzip.decompress(open(DEVELIFIED, "rb").read()))
    assert T.version_of(dev) == 0 and T.contents(dev) == ""
    asm_bytes()
    with tempfile.TemporaryDirectory() as t:
        inp, out, gz, back = (os.path.join(t, n) for n in ("in.so", "out.so", "out.so.gz", "back.so"))
        open(inp, "wb").write(dev)
        out7 = os.path.join(t, "out7.so")
        rc, msg = run(["patch", inp, out7])                                         # v8 needs prr-login@v5
        assert rc != 0 and "login_rooms" in msg and not os.path.exists(out7), msg
        rc, msg = run(["patch", inp, out7, "--version", "7"])
        assert rc == 0, msg
        p7 = bytearray(open(out7, "rb").read())
        assert T.version_of(p7) == 7 and T.contents(p7) == "omp-leaguecard@v7"
        rc, msg = run(["check", out7])
        assert rc == 0 and "patched v7" in msg and "https://site.example.org/rooms" in msg, msg
        assert struct.unpack_from("<I", p7, 0xA9A5C4)[0] == 0x941ADD23              # bl load_tab
        assert struct.unpack_from("<I", p7, 0xA9B5C4)[0] == 0x141AD932              # b rooms_tap
        rc, msg = run(["patch", out7, out, "--version", "6"])                       # v7 -> v6
        assert rc == 0, msg
        p6 = bytearray(open(out, "rb").read())
        assert T.version_of(p6) == 6 and T.contents(p6) == "omp-leaguecard@v6"
        rc, msg = run(["check", out])
        assert rc == 0 and "patched v6" in msg, msg
        diff = {a for a in range(0, len(p7), 4) if p7[a:a + 4] != p6[a:a + 4]}
        rooms = set(range(T.ROOMS, T.ROOMS_URL_AT + T.ROOMS_URL_SIZE, 4))
        assert {0xA9A5C4, 0xA9B5C4} <= diff <= {0xA9A5C4, 0xA9B5C4} | rooms, sorted(hex(a) for a in diff)
        assert bytes(p7[T.ROOMS_URL_AT:T.ROOMS_URL_AT + 31]) == b"https://site.example.org/rooms\0"
        assert not any(p7[T.ROOMS_URL_AT + 31:T.ROOMS_URL_AT + T.ROOMS_URL_SIZE])
        url = "https://example.net/prr/rooms?from=tab"
        outu = os.path.join(t, "outu.so")
        rc, msg = run(["patch", inp, outu, "--rooms-url", url, "--version", "7"])
        assert rc == 0 and url in msg, msg
        pu = bytearray(open(outu, "rb").read())
        assert T.version_of(pu) == 7 and T.contents(pu) == "omp-leaguecard@v7" and T.url_of(pu) == url
        rc, msg = run(["check", outu])
        assert rc == 0 and url in msg, msg
        assert [a for a in range(0, len(p7), 4) if p7[a:a + 4] != pu[a:a + 4]][0] >= T.ROOMS_URL_AT
        for bad_url in ("ftp://x.net/rooms", "https://x.net/a b", "https://" + "x" * 120, "rooms",
                        "https:///rooms", "https://u@:8443/rooms", "https://[]/rooms"):   # no host: #1372
            rc, msg = run(["patch", inp, os.path.join(t, "bad.so"), "--rooms-url", bad_url, "--version", "7"])
            assert rc != 0 and "--rooms-url" in msg and not os.path.exists(os.path.join(t, "bad.so")), msg
        for ok in ("https://u@x.net:8443/rooms", "https://[::1]:8443/rooms"):
            assert T.url_slot(ok).rstrip(b"\0") == ok.encode()
        assert T.url_slot("https://" + "x" * 119)           # 127 characters: fits
        assert struct.unpack_from("<I", p6, 0xF7F650)[0] == 0x14000016             # b 0xf7f6a8 (the cbz's target)
        assert struct.unpack_from("<I", dev, 0xF7F650)[0] == 0xB40002C8           # cbz x8, 0xf7f6a8
        out5 = os.path.join(t, "out5.so")
        rc, msg = run(["patch", inp, out5, "--version", "5"])
        assert rc == 0, msg
        p = bytearray(open(out5, "rb").read())
        assert T.version_of(p) == 5 and T.contents(p) == "omp-leaguecard@v5"
        diff = [a for a in range(0, len(p), 4) if p[a:a + 4] != p6[a:a + 4]]
        assert diff[:7] == [0xF7F650, T.COUNT4, T.ROW_CALL, T.ROW_CALL + 4, T.ROW_CALL + 8, T.ROW_CALL + 12,
                            T.ROW_CALL + 16] and all(T.ROWTEXT <= a < T.ROWTEXT + 280 for a in diff[7:]), diff[:8]
        changed6 = {a for a in range(0, len(dev), 4) if dev[a:a + 4] != p6[a:a + 4]}
        sites = {a for a, d, *w in T.SITES if w[5] != d}                   # v6's (not 0xa9a5c4)
        allowed = (sites | set(range(T.CAVE, T.CAVE_END, 4)) | set(range(T.LOAD_CARD, T.LOAD_CARD + 52, 4))
                   | set(range(T.LEAGUE, T.LEAGUE + 24, 4)) | set(range(T.STUB, T.STUB + 8, 4))
                   | set(range(T.UNLOCK, T.UNLOCK + len(T.UNLOCK_V4), 4))
                   | set(range(T.CARTEXT, T.CARTEXT + len(T.CARTEXT_V5), 4))
                   | set(range(T.ROWTEXT, T.ROWTEXT + len(T.ROWTEXT_V6), 4)))
        assert changed6 <= allowed and sites <= changed6, sorted(hex(a) for a in changed6 ^ allowed)
        changed7 = {a for a in range(0, len(dev), 4) if dev[a:a + 4] != p7[a:a + 4]}
        sites7 = {a for a, d, *w in T.SITES if w[6] != d}                  # v7's (not v9's five)
        allowed7 = allowed | sites7 | set(range(T.ROOMS, T.ROOMS_URL_AT + T.ROOMS_URL_SIZE, 4))
        assert changed7 <= allowed7 and sites7 <= changed7, sorted(hex(a) for a in changed7 - allowed7)
        rc, msg = run(["check", out5])
        assert rc == 0 and "patched v5" in msg, msg
        out4 = os.path.join(t, "out4.so")
        rc, msg = run(["patch", inp, out4, "--version", "4"])
        assert rc == 0, msg
        p4 = bytearray(open(out4, "rb").read())
        assert T.version_of(p4) == 4 and T.contents(p4) == "omp-leaguecard@v4"
        diff = [a for a in range(0, len(p), 4) if p[a:a + 4] != p4[a:a + 4]]
        assert diff[0] == T.CARNAME_CALL and all(T.CARTEXT <= a < T.CARTEXT + 36 for a in diff[1:]), diff[:3]
        out3 = os.path.join(t, "out3.so")
        rc, msg = run(["patch", inp, out3, "--version", "3"])
        assert rc == 0, msg
        p3 = bytearray(open(out3, "rb").read())
        assert T.version_of(p3) == 3 and T.contents(p3) == "omp-leaguecard@v3"
        diff = [a for a in range(0, len(p4), 4) if p4[a:a + 4] != p3[a:a + 4]]
        assert diff[0] == T.UNLOCK_CALL and all(T.UNLOCK <= a < T.UNLOCK_CAVE_END for a in diff[1:]), diff[:3]
        out2 = os.path.join(t, "out2.so")
        rc, msg = run(["patch", inp, out2, "--version", "2"])
        assert rc == 0, msg
        p2 = bytearray(open(out2, "rb").read())
        assert T.version_of(p2) == 2 and T.contents(p2) == "omp-leaguecard@v2"
        assert [a for a in range(0, len(p3), 4) if p3[a:a + 4] != p2[a:a + 4]] == [0xA9B574, T.STUB, T.STUB + 4]
        out1 = os.path.join(t, "out1.so")
        rc, msg = run(["patch", inp, out1, "--version", "1"])
        assert rc == 0, msg
        p1 = bytearray(open(out1, "rb").read())
        assert T.version_of(p1) == 1 and T.contents(p1) == "omp-leaguecard@v1"
        changed1 = {a for a in range(0, len(dev), 4) if dev[a:a + 4] != p1[a:a + 4]}
        v1_sites = {a for a, d, w1, *_w in T.SITES if d != w1}
        assert changed1 <= v1_sites | set(range(T.CAVE, T.CAVE_END, 4)) and v1_sites <= changed1
        rc, msg = run(["check", out1])
        assert rc == 0 and "patched v1" in msg, msg
        rc, msg = run(["patch", out1, os.path.join(t, "up.so"), "--version", "7"])       # v1 -> v7
        assert rc == 0 and open(os.path.join(t, "up.so"), "rb").read() == bytes(p7), msg
        # v8 (default) on a lib with prr-login@v5: v7 plus rooms_tap's call and open_rooms_login
        inl, out8, out8u, l7 = (os.path.join(t, n) for n in ("login.so", "out8.so", "out8u.so", "l7.so"))
        r = subprocess.run([sys.executable, LOGIN_TOOL, "patch", inp, inl], capture_output=True, text=True)
        assert r.returncode == 0 and "patched v5" in r.stdout, r.stdout + r.stderr
        rc, msg = run(["patch", inl, out8, "--version", "8"])
        assert rc == 0 and "patched v8" in msg, msg
        p8 = bytearray(open(out8, "rb").read())
        assert T.version_of(p8) == 8 and T.contents(p8) == "omp-leaguecard@v8"
        rc, msg = run(["check", out8])
        assert rc == 0 and "patched v8" in msg and T.ROOMS_URL in msg, msg
        rc, msg = run(["patch", inl, l7, "--version", "7"])
        assert rc == 0, msg
        l7b = bytearray(open(l7, "rb").read())
        diff = {a for a in range(0, len(p8), 4) if p8[a:a + 4] != l7b[a:a + 4]}
        assert T.OPEN_CALL in diff and diff <= {T.OPEN_CALL} | set(range(T.ROOMS_LOGIN, T.ROOMS_LOGIN + 68, 4)), \
            sorted(hex(a) for a in diff)
        assert struct.unpack_from("<I", p8, T.OPEN_CALL)[0] == 0x94000043            # bl open_rooms_login
        for a, b_, args in ((l7, out8, ("--version", "8")), (out8, l7, ("--version", "7"))):   # v7 <-> v8
            rc, msg = run(["patch", a, out, *args])
            assert rc == 0 and open(out, "rb").read() == open(b_, "rb").read(), msg
        rc, msg = run(["patch", inl, out8u, "--rooms-url", url, "--version", "8"])
        assert rc == 0 and url in msg, msg
        p8u = bytearray(open(out8u, "rb").read())
        assert T.version_of(p8u) == 8 and T.url_of(p8u) == url
        rc, msg = run(["patch", out8, back, "--restore"])
        assert rc == 0 and open(back, "rb").read() == open(inl, "rb").read(), msg   # prr-login@v5 stays
        assert T.has_login_rooms(p8) and not T.has_login_rooms(dev) and not T.has_login_rooms(p7)
        name = bytes(p[T.LAYOUT:T.LAYOUT + 64]).split(b"\0")[0].decode()
        # rr3_omp_leaguecard_data.py writes gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui
        assert name == "online_multiplayer/PRR_OMPLeagueCard.xml", name

        check_fill(p)
        check_names(p, p4)
        check_rowtext(p6, p)
        check_unlock(p6, p3)
        check_tap(p6, dev, p2)
        check_tap(p7, dev, p2)                                         # v7: every other tap as v6
        check_rooms(p7, p6, dev, pu, url)
        check_tap(p8, dev, p2)                                         # v8: every other tap as v6
        check_rooms_login(p8, p8u, url)
        check_topbar(p7, p6, dev)
        check_load(p6, p1)
        check_load(p7, p1)
        check_carlist(p6, p1, dev)

        # v9 (default) on a lib with prr-login@v5: v8 plus the five new sites, fill_rooms, rooms_tap's
        # two words and the panel cave
        out9, out9u = os.path.join(t, "out9.so"), os.path.join(t, "out9u.so")
        rc, msg = run(["patch", inl, out9])
        assert rc == 0 and "patched v9" in msg, msg
        p9 = bytearray(open(out9, "rb").read())
        assert T.version_of(p9) == 9 and T.contents(p9) == "omp-leaguecard@v9"
        rc, msg = run(["check", out9])
        assert rc == 0 and "patched v9" in msg and T.ROOMS_URL in msg, msg
        diff = {a for a in range(0, len(p9), 4) if p9[a:a + 4] != p8[a:a + 4]}
        new_sites = {0xA99D94, 0xA99D98, 0xA9AEFC, 0xA9B748, 0xA9B78C, 0xA9CAC8, T.SHOW_CALL, T.NAMES_JUMP}
        assert new_sites <= diff <= new_sites | set(range(T.PANEL, T.PANEL + len(T.PANEL_V9), 4)), \
            sorted(hex(a) for a in diff - new_sites)
        assert T.PANEL + len(T.PANEL_V9) <= T.PANEL_CAVE_END
        for a, b_, args in ((out8, out9, ()), (out9, out8, ("--version", "8"))):    # v8 <-> v9
            rc, msg = run(["patch", a, out, *args])
            assert rc == 0 and open(out, "rb").read() == open(b_, "rb").read(), msg
        rc, msg = run(["patch", inl, out9u, "--rooms-url", url])
        assert rc == 0 and url in msg, msg
        p9u = bytearray(open(out9u, "rb").read())
        assert T.version_of(p9u) == 9 and T.url_of(p9u) == url
        rc, msg = run(["patch", out9, back, "--restore"])
        assert rc == 0 and open(back, "rb").read() == open(inl, "rb").read(), msg   # prr-login@v5 stays
        rc, msg = run(["patch", inp, os.path.join(t, "no9.so"), "--version", "9"])   # v9 needs prr-login@v5 too
        assert rc != 0 and "login_rooms" in msg, msg
        check_tap(p9, dev, p2)                                         # v9: every other tap as v6
        check_new0(p9, p8)
        check_setup(p9, p8)
        check_tabs(p9, p8)
        check_rooms_show(p9)
        check_part(p9)
        check_rooms_fill(p9, p8)
        check_join(p9, p8)

        rc, msg = run(["patch", inl, gz])
        assert rc == 0 and gzip.decompress(open(gz, "rb").read()) == bytes(p9), msg
        bad = bytearray(dev)
        struct.pack_into("<I", bad, 0xA9CAC8, 0)
        open(inp, "wb").write(bad)
        rc, msg = run(["patch", inp, out])
        assert rc != 0 and "unexpected bytes" in msg, msg
        for d in (p6, p7, pu):
            open(inp, "wb").write(d)
            rc, msg = run(["patch", inp, back, "--restore"])
            assert rc == 0 and open(back, "rb").read() == bytes(dev), msg
        bad = bytearray(p9)                                            # a v9 lib with one word changed
        struct.pack_into("<I", bad, T.PANEL + 8, 0)
        assert T.version_of(bad) is None
    print("ok")


if __name__ == "__main__":
    main()
