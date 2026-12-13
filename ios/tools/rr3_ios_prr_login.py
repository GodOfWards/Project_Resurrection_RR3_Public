#!/usr/bin/env python3
"""PRR website login from the iOS game's menus (RealRacing3 14.0.1). The
iOS twin of tools/rr3_prr_login.py v3 (issues #163, #220, #464): opens, in
the game's internal browser,
  https://rr3-upload.example.org/prr/login?v=1&m=<member>&c=<code>
with the code made from the player secret (Documents/prr_secret.dat, made by
rr3_ios_prr_secret.py) exactly as on Android, so the server's login check
accepts it. Every byte: ios/docs/details/ios-patch-details.md section 25.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.3 (2026-12-09, #1584): prr-login v5 (= Android v5, #1109,
analysis/custom-rooms.md 8.4), the default. v4 plus a second entry,
login_rooms (0x102b50f54), for the OMP screen's ROOMS tab
(rr3_ios_omp_leaguecard.py v1.2, omp-leaguecard@v8): the same login URL
with "&next=rooms" added, so CC sends the player on to the site's Rooms
card. login's `adr x2, url_fmt` (0x102b50d28) becomes `bl pick_fmt`,
which picks the rooms format when x21 holds the marker only login_rooms
sets (as Android). The rest of v4's code, the debug entry and the
Settings button are unchanged. In the slot's free tail
(ios/tools/asm/rr3_ios_prr_login_v5.s):
  0x102b50f04  80 bytes: --url-base's format (zero by default)
  0x102b50f54  login_rooms (24 bytes), 0x102b50f6c pick_fmt (28 bytes)
  0x102b50f88  the rooms format, a 120-byte slot
Under v5 --url-base takes at most 54 characters (the rooms URL is 11
longer and must stay within the 127 that login opens); v1/v3/v4 keep 65.
`check` knows `prr-login@v5`; `--login-version 4` writes v4. Untested in
game.

`--url-base` (2026-12-02, #1366, as Android's rr3_prr_login.py
--url-base): another site for the login, BASE/prr/login?v=1&m=..&c=..;
at most 65 characters (the URL the code prints must stay under 128:
BASE + 62), no '%', '{', '}', '?' or '#', no trailing '/'. Not a new patch
version: the default writes the same bytes. Another base's format goes in
the slot's free tail 0x102b50f04..0x102b51000 (after v3's code, 252 bytes)
and the code's `adr x2, url_fmt` (0x102b50d28) points at it; the default
format's place in the code is zeroed (the title after it stays put).
`patches` reads `prr-login@v4 url=BASE` (v1: `prr-login url=BASE`); the
default entries are unchanged.

Version 1.2 (2026-11-13, the project's name change): prr-login v4 (= Android
v4). v3 with the in-game browser's title "Project Resurrection"
(was "Project Real Resurrection"): in v1's code at 0x102b50c00 only the
title (same 26 bytes, zero-padded) and its length (`mov x9, #25` -> `#20`)
change. Same sites as v3. `check` knows `prr-login@v4` too. Not tested on
an iPhone.

Version 1.1 (2026-11-10, i07): prr-login v3 (= Android v3), the default.
Keeps all of v1 and adds Settings > Facebook Logout (widget 0x186d4, the
bottom social row) as the PRR website button: the same `login` code opens
the site instead of logging out; its label 0x186ba reads "PRR Friends /
Login" and the Facebook logo on it (0x186bb) is hidden. The game shows the
button only while Facebook counts as logged in (rr3_ios_prr_social.py).
Community > Get Support is not touched (Android v3 leaves it to
rr3_community.py; iOS: rr3_ios_community.py). Android v2 (the same plus
Get Support) has no iOS version. `--login-version 1` writes v1; `check`
knows both (`prr-login`, `prr-login@v3`). Not tested on an iPhone.
Refuses to write v3 over rr3_ios_no_gplay.py part fblogout (it hides this
button): restore that part first (Android v3 only warns; no-gplay v2 drops
fblogout).

  0x1008088a8  Settings click case 0x186d4: `ldr x0,[x19,#0x2d0]; cbz x0`
               -> `bl 0x102b50c00` (login); `b 0x100808bac` (exit)
  0x10080725c  Settings setup: `str x0,[x19,#0x2c8]` (the Logout button)
               -> `bl 0x102b50e04` (set_hook: the store, relabel, hide)
  0x102b50e04  256 bytes (ios/tools/asm/rr3_ios_prr_login_v3.s), after
               v1's code in the same slot.

Version 1.0 (2026-11-06, issue #399): prr-login v1 (= Android v1). Not
tested on an iPhone. Needs prr-secret (no secret file: nothing opens, as on
Android).

  0x100311070  the F1 Internal entry's body (only reached through the
               std::function vtable slot 0x102b977e8) `sub sp,sp,#0x40`
               (ff0301d1) -> `b 0x102b50c00`
  0x102589947  its 38-byte label (copied as a fixed 38 bytes at 0x1002e7bc4)
               -> Android's LABEL_NEW
  0x102b50c00  516 bytes (ios/tools/asm/rr3_ios_prr_login.s): member id
               ([0x103287ff0]+0x48 -> vfunc +0x80 -> vfunc +0x20; 1 = none:
               nothing), the secret (exactly 32 bytes), HMAC-SHA256 with the
               game's hmac_sha256 0x1012b6c80 over "login" + member + time/60
               (17 bytes, as Android), the URL, cc::LaunchInternalBrowser
               0x10170a980(url, "Project Real Resurrection").

Usage:
  rr3_ios_prr_login.py check EXE
  rr3_ios_prr_login.py patch IN OUT [--login-version 1|3|4|5] [--url-base BASE] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import rr3_ios_common as c  # noqa: E402
import rr3_url_slot as U  # noqa: E402  (tools/: the URL checks shared with Android)

NAME = "prr-login"
VERSION = "1.3"
LATEST = 5
VERSIONS = (1, 3, 4, 5)
HOOK = 0x100311070
LABEL = 0x102589947
LABEL_OLD = b"Web Browser|F1 Signup\nInternal Browser"
LABEL_NEW = b"Web Browser|PRR Website\nFriends, Login"      # Android's, the same 38 bytes
CAVE, SLOT_END = 0x102B50C00, 0x102B51000
# v1: ios/tools/asm/rr3_ios_prr_login.s linked at 0x102b50c00
CODE = bytes.fromhex(
    "fd7bbea9f35301a9fd030091ffc309d1a83900f008f947f9002540f9080040f9"
    "084140f900013fd6080040f9081140f900013fd6130040b97f060071e0090054"
    "113f6a97e00300f9e0c30591012080d2620a00309688dc97e0c30591810a0070"
    "e182dc97a00800b4e00b00f9e30300aae0430191210080d2220480d2e982dc97"
    "e00f00f9e00b40f9bc82dc97e00f40f91f8000f121070054000080d2c78adc97"
    "890780d21408c99a09070010280140b9e88300b928114039e8130239f35308b8"
    "f49308f8e0630291e1030291220280d2e3430191040480d2ea979d978c050030"
    "e9630291ea0303910b0280d22d154038ae7d04538e696e384e150038ad0d0012"
    "8d696d384d1500386b0500f101ffff545f010039e803132ae9030391e82700a9"
    "e0a30391011080d2420400506088dc97080400511ff9017108020054e8a30391"
    "097c40930a1080d24a0141b2e82702a9ea1b00f9a8040030290380d20a0480d2"
    "4a0141b2e8a703a9ea2700f9e0830091e1e3009103e7ae97ffc30991f35341a9"
    "fd7bc2a8c0035fd66c6f67696e3031323334353637383961626364656625732f"
    "7072725f7365637265742e6461740072620068747470733a2f2f7272332d7570"
    "6c6f61642e646576656c36302e6e65742f7072722f6c6f67696e3f763d31266d"
    "3d257526633d25730050726f6a656374205265616c2052657375727265637469"
    "6f6e0000")
# v3: ios/tools/asm/rr3_ios_prr_login_v3.s linked at 0x102b50e04 (right
# after CODE; md5 of the 256 bytes e088a98558576f24c0cccd45bbfc1951)
SET_HOOK = CAVE + len(CODE)
CODE_V3 = bytes.fromhex(
    "606601f9fd7bbfa9fd030091e00313aa41d790522100a072a206001007000094"
    "e00313aa61d790522100a07225000094fd7bc1a8c0035fd6fd7bbca9fd030091"
    "e20b00f9080040f9081540f9e2031f2ae3031f2a00013fd6000300b4610300f0"
    "21c00e91820300f042a00e91e3031faa6480dc97200200b4e00f00f9ff7f02a9"
    "ff1b00f9e0830091e10b40f9c27edc97e00f40f90940447908884839224108aa"
    "e183009186476797e8df403968003836e01340f91480dc97fd7bc4a8c0035fd6"
    "fd7bbfa9fd030091080040f9081540f9e2031f2ae3031f2a00013fd6fd7bc1a8"
    "400000b45abf6617c0035fd650525220467269656e6473202f204c6f67696e00")
SET_TEXT = "PRR Friends / Login"
# v4 (= Android v4): CODE with the browser title "Project Resurrection" in
# the old title's 26 bytes (zero-padded, so CODE stays 516 bytes and
# SET_HOOK stays put) and its length 25 -> 20 (`mov x9, #20`).
TITLE, TITLE_OLD = "Project Resurrection", "Project Real Resurrection"


def retitle(code):
    old, new = TITLE_OLD.encode() + b"\0", TITLE.encode().ljust(len(TITLE_OLD) + 1, b"\0")
    mov_old, mov_new = bytes.fromhex("290380d2"), bytes.fromhex("890280d2")  # mov x9, #25 / #20
    assert code.count(old) == 1 and code.count(mov_old) == 1
    return code.replace(old, new).replace(mov_old, mov_new)


CODE_V4 = retitle(CODE)
assert len(CODE_V4) == len(CODE)
assert len(LABEL_OLD) == len(LABEL_NEW) == 38 and len(CODE) == 516 and SET_HOOK == 0x102B50E04
assert SET_HOOK + len(CODE_V3) <= SLOT_END and SET_TEXT.encode() + b"\0" in CODE_V3
# --url-base: the login format, BASE + FMT_PATH, and the code's `adr x2, url_fmt`
URL_BASE = "https://rr3-upload.example.org"
FMT_PATH = "/prr/login?v=1&m=%u&c=%s"
FMT_ADR = 0x128                      # in CODE: adr x2, url_fmt (0x102b50d28)
FMT_AT = SET_HOOK + len(CODE_V3)     # 0x102b50f04: the slot's free tail
FMT_SIZE = SLOT_END - FMT_AT         # 252
URL_MAX = 127                        # the code opens 1..127 characters (snprintf into 128)
BASE_MAX = URL_MAX - (len("/prr/login?v=1&m=") + 10 + len("&c=") + 32)   # 65: member <= 10 digits, code 32 hex
FMT_IN_CODE = CODE.find((URL_BASE + FMT_PATH).encode() + b"\0")
assert FMT_AT == 0x102B50F04 and FMT_SIZE == 252 and BASE_MAX == 65 and FMT_IN_CODE == 0x1B2
assert CODE[FMT_ADR:FMT_ADR + 4] == CODE_V4[FMT_ADR:FMT_ADR + 4] == struct.pack(
    "<I", U.adr_x(2, CAVE + FMT_ADR, CAVE + FMT_IN_CODE))


def check_base(base, most=BASE_MAX):
    """base as bytes, checked as Android's check_base (#1358): http(s), a host,
    printable ASCII, no '%' (it goes into a printf format), '{', '}', '?' or
    '#', no trailing '/', at most `most` characters (BASE_MAX; v5
    BASE_MAX_V5). SystemExit if not."""
    try:
        raw = U.check_url(base, most, "--url-base")
    except ValueError as e:
        raise SystemExit(str(e))
    bad = sorted({chr(ch) for ch in raw if ch in b"%{}?#"})
    if bad or raw.endswith(b"/"):
        raise SystemExit("--url-base can't hold '%', '{', '}', '?' or '#' or end in '/'"
                         + (f" (it has {' '.join(bad)})" if bad else "") + f": {base!r}")
    return raw


def rebase(code, base):
    """(v1/v4 code, format tail) for base: the default as is; another base's
    format in the tail, the adr pointing at it, the old format zeroed."""
    if base == URL_BASE:
        return code, bytes(FMT_SIZE)
    raw, b = check_base(base), bytearray(code)
    n = len(URL_BASE + FMT_PATH) + 1
    b[FMT_IN_CODE:FMT_IN_CODE + n] = bytes(n)
    b[FMT_ADR:FMT_ADR + 4] = struct.pack("<I", U.adr_x(2, CAVE + FMT_ADR, FMT_AT))
    return bytes(b), U.slot(raw + FMT_PATH.encode(), FMT_SIZE)


def base_of(d):
    """The login base of a patched file: the default (tail zero), another
    one from the tail, or None when the tail holds something else."""
    if c.get(d, FMT_AT, FMT_SIZE) == bytes(FMT_SIZE):
        return URL_BASE
    fmt = U.read(d, c.off(FMT_AT), FMT_SIZE)
    if not fmt or not fmt.endswith(FMT_PATH):
        return None
    base = fmt[:-len(FMT_PATH)]
    try:
        return base if base != URL_BASE and check_base(base) else None
    except SystemExit:
        return None


# v5 (#1584, = Android v5): login_rooms and pick_fmt in the tail
# (ios/tools/asm/rr3_ios_prr_login_v5.s linked at 0x102b50f54), between
# --url-base's 80-byte format slot and the 120-byte rooms format slot.
ROOMS_NEXT = "&next=rooms"
FMT_SIZE_V5 = 80                                   # 0x102b50f04..0x102b50f54
LOGIN_ROOMS = FMT_AT + FMT_SIZE_V5                 # 0x102b50f54
PICK_FMT = LOGIN_ROOMS + 24                        # 0x102b50f6c
ROOMS_FMT_AT = PICK_FMT + 28                       # 0x102b50f88
ROOMS_FMT_SIZE = SLOT_END - ROOMS_FMT_AT           # 120
BASE_MAX_V5 = BASE_MAX - len(ROOMS_NEXT)           # 54
CODE_V5_TAIL = bytes.fromhex(                      # login_rooms, pick_fmt (URL_FMT = in the code)
    "f57bbfa9154a8a5255aaa97228ffff97f57bc1a8c0035fd6"
    "22f2ff50ca000010094a8a5249aaa972bf02096b4201829ac0035fd6")
PICK_ADR = PICK_FMT - LOGIN_ROOMS                  # pick_fmt's `adr x2, URL_FMT` in CODE_V5_TAIL
assert LOGIN_ROOMS == 0x102B50F54 and ROOMS_FMT_AT == 0x102B50F88 and ROOMS_FMT_SIZE == 120
assert BASE_MAX_V5 == 54 and len(CODE_V5_TAIL) == ROOMS_FMT_AT - LOGIN_ROOMS
assert CODE_V5_TAIL[PICK_ADR:PICK_ADR + 4] == struct.pack("<I", U.adr_x(2, PICK_FMT, CAVE + FMT_IN_CODE))
assert len(URL_BASE + FMT_PATH + ROOMS_NEXT) < ROOMS_FMT_SIZE and BASE_MAX_V5 + len(FMT_PATH) < FMT_SIZE_V5
assert BASE_MAX_V5 + len(FMT_PATH + ROOMS_NEXT) < ROOMS_FMT_SIZE


def v5_bytes(base):
    """(v5 code at CAVE, the 252-byte tail) for base: v4's code with
    `bl pick_fmt` at FMT_ADR; the tail = the url_fmt slot (zero for the
    default base, whose format stays in the code; else BASE's format, the
    code's copy zeroed), login_rooms, pick_fmt (its adr pointing at the
    format in use) and the rooms format slot."""
    code, tail = bytearray(CODE_V4), bytearray(CODE_V5_TAIL)
    code[FMT_ADR:FMT_ADR + 4] = branch(CAVE + FMT_ADR, PICK_FMT, True)
    fmt_slot = bytes(FMT_SIZE_V5)
    if base != URL_BASE:
        raw = check_base(base, BASE_MAX_V5)
        n = len(URL_BASE + FMT_PATH) + 1
        code[FMT_IN_CODE:FMT_IN_CODE + n] = bytes(n)
        tail[PICK_ADR:PICK_ADR + 4] = struct.pack("<I", U.adr_x(2, PICK_FMT, FMT_AT))
        fmt_slot = U.slot(raw + FMT_PATH.encode(), FMT_SIZE_V5)
    rooms = U.slot(base.encode() + (FMT_PATH + ROOMS_NEXT).encode(), ROOMS_FMT_SIZE)
    return bytes(code), fmt_slot + bytes(tail) + rooms


def base_of_v5(d):
    """The login base of a v5 file, read from the rooms format slot, or None."""
    fmt = U.read(d, c.off(ROOMS_FMT_AT), ROOMS_FMT_SIZE)
    if not fmt or not fmt.endswith(FMT_PATH + ROOMS_NEXT):
        return None
    base = fmt[:-len(FMT_PATH + ROOMS_NEXT)]
    try:
        return base if base == URL_BASE or check_base(base, BASE_MAX_V5) else None
    except SystemExit:
        return None


SETTINGS_CASE = 0x1008088A8          # Settings click case 0x186d4 (Facebook Logout)
SETTINGS_EXIT = 0x100808BAC          # the click handler's exit (stack guard, epilogue)
SETTINGS_SETUP = 0x10080725C         # str x0, [x19, #0x2c8] (the Logout button)
# rr3_ios_no_gplay.py part fblogout: bl Show -> bl Hide of that button
FBLOGOUT_SITE, FBLOGOUT_HIDE = 0x100807FE8, bytes.fromhex("1ae3f397")


def branch(src, dst, link=False):
    """b / bl from src to dst (both in the 128 MB range)."""
    d = (dst - src) >> 2
    assert -(1 << 25) <= d < (1 << 25) and not (dst - src) & 3
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (d & 0x3FFFFFF))


V1_SITES = [
    (HOOK, bytes.fromhex("ff0301d1"), bytes.fromhex("e4fea014")),   # sub sp,sp,#0x40 -> b 0x102b50c00
    (LABEL, LABEL_OLD, LABEL_NEW),
    (CAVE, bytes(len(CODE)), CODE),
    (FMT_AT, bytes(FMT_SIZE), bytes(FMT_SIZE)),                     # --url-base's format (default: zero)
]
V3_SITES = [
    # ldr x0,[x19,#0x2d0]; cbz x0,0x1008088b4 -> bl login; b exit
    (SETTINGS_CASE, bytes.fromhex("606a41f9400000b4"),
     branch(SETTINGS_CASE, CAVE, True) + branch(SETTINGS_CASE + 4, SETTINGS_EXIT)),
    # str x0,[x19,#0x2c8] -> bl set_hook
    (SETTINGS_SETUP, bytes.fromhex("606601f9"), branch(SETTINGS_SETUP, SET_HOOK, True)),
    (SET_HOOK, bytes(len(CODE_V3)), CODE_V3),
]
assert V3_SITES[0][2] == bytes.fromhex("d6208d94c0000014")    # bl 0x102b50c00; b 0x100808bac
assert V3_SITES[1][2] == bytes.fromhex("ea268d94")                         # bl 0x102b50e04


def sites(v, base=URL_BASE):
    code, tail = v5_bytes(base) if v >= 5 else rebase(CODE_V4 if v >= 4 else CODE, base)
    v1 = V1_SITES[:2] + [(CAVE, bytes(len(CODE)), code), (FMT_AT, bytes(FMT_SIZE), tail)]
    return v1 + (V3_SITES if v >= 3 else [])


class Login:
    def __init__(self):
        self.sites = V1_SITES + V3_SITES          # every site any version writes

    def state(self, d):
        if all(c.get(d, a, len(o)) == o for a, o, _ in self.sites):
            return "original", None
        for v, base in ((5, base_of_v5(d)), (4, base_of(d)), (3, base_of(d)), (1, base_of(d))):
            if not base:
                continue
            on = sites(v, base)
            off_ = [s for s in self.sites if s[0] not in {a for a, _, _ in on}]
            if all(c.get(d, a, len(n)) == n for a, _, n in on) and \
                    all(c.get(d, a, len(o)) == o for a, o, _ in off_):
                det = ("" if v == 1 else f"@v{v}") + ("" if base == URL_BASE else f" url={base}")
                return "patched", det or None
        return "unknown", None

    def apply(self, d, a, restore):
        v = getattr(a, "login_version", None) or LATEST
        if v not in VERSIONS:
            raise SystemExit("--login-version must be 1, 3, 4 or 5")
        new = sites(v, getattr(a, "url_base", None) or URL_BASE)       # checks the base first
        if not restore and v >= 3 and c.get(d, FBLOGOUT_SITE, 4) == FBLOGOUT_HIDE:
            raise SystemExit("rr3_ios_no_gplay.py part fblogout hides the Settings Facebook Logout "
                             "button that prr-login v3 reuses: first run "
                             "rr3_ios_no_gplay.py patch IN OUT --restore --parts fblogout")
        for at, o, _ in self.sites:
            c.put(d, at, o)
        if not restore:
            for at, _, n in new:
                c.put(d, at, n)

    def plant(self, d):
        for at, o, _ in self.sites:
            c.put(d, at, o)

    def end(self):
        return max(at + len(o) for at, o, _ in self.sites)


PARTS = {"prr-login": Login()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--login-version", type=int, choices=VERSIONS, default=LATEST,
                   help=f"1 = the debug menu entry only (v1.0's bytes, Android v1); 3 = also "
                        f"Settings > Facebook Logout (Android v3); 4 = v3 with the browser title "
                        f"\"Project Resurrection\" (Android v4); 5 = v4 and login_rooms for the OMP "
                        f"ROOMS tab (Android v5; default {LATEST})")
    p.add_argument("--url-base", default=URL_BASE,
                   help=f"the site the login opens, BASE/prr/login?... (default {URL_BASE}; at most "
                        f"{BASE_MAX} characters, v5 {BASE_MAX_V5}; no trailing '/')")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
