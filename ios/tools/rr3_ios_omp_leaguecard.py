#!/usr/bin/env python3
"""EA's 2018 C / B / A league card on the OMP screen, on iOS (RealRacing3
14.0.1). The iOS twin of tools/rr3_omp_leaguecard.py v6 (issue #961;
Android guides docs/omp-league-card.md,
docs/details/omp-league-card-lib-details.md). Every byte and how each twin
was found: ios/docs/details/ios-patch-details.md section 65.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.2 (2026-12-09, #1584): `omp-leaguecard@v8` (= Android v8, issue
#1109, analysis/custom-rooms.md 8.4), the default: v7, and the ROOMS tab
opens the site logged in. v7's fixed https://site.example.org/rooms is a
404 on the live site; the login URL with &next=rooms makes CC send the
player on to the Rooms card. Needs prr-login@v5 (rr3_ios_prr_login.py
v1.3; `patch` refuses v8 without it). `--version 7` writes v7; `check`
knows v6, v7 and v8. Untested in game.

  0x101ae2e84  rooms_tap's `bl open_rooms` -> `bl open_rooms_login`
               (0x101ae2fa0, 64 bytes right after the URL slot, A1;
               ios/tools/asm/rr3_ios_omp_leaguecard_rooms_login.s): calls
               prr-login@v5's login_rooms (0x102b50f54: the login URL with
               &next=rooms, in-game browser); if the browser didn't open
               (cc::WebBrowserManager +0xa9 still 0, Android +0x101: no
               member id yet, no prr_secret.dat), v7's open_rooms (the
               public page in the URL slot, --rooms-url).

Android's v9 (the native room list) is not ported: it needs the layout
PRR_OMPRooms of game data v12, and the iOS asset set carries data v10
(tools/rr3_ios_asset_set.py; issue #1584).

Version 1.1 (2026-11-26): `omp-leaguecard@v7` (= Android v7, issue #1109
C-tab): v6 and a ROOMS tab next to ONLINE EVENT and
LEADERBOARD. A tap opens the PRR site's Rooms page (default
https://site.example.org/rooms, without login; --rooms-url) in the game's
own browser; the OMP screen stays on its tab. The tab bar is the layout
online_multiplayer/PRR_OMPTopBar of tools/rr3_omp_leaguecard_data.py v10;
without it the card loads EA's tab bar (today's two tabs). `--version 6`
writes v6; `check` knows both. Section 73. Not tested on an iPhone.

  0x1001bca20  bl 0x100536ff0 -> bl load_tab  (the card constructor
               0x1001bc9c0's tab-bar load, Android 0xa9a5c4): ours, else
               EA's online_multiplayer/OnlineMultiplayerTopBarButton.xml.
  0x1001bd600  v6's b tap -> b rooms_tap  (Android 0xa9b5c4): the invite id
               as i00, PRR_ROOMS_BTN (1700000030) -> open_rooms and the
               handler's exit 0x1001bd910, anything else -> v6's name checks.
  open_rooms   two iOS long std::strings (the URL slot, "ROOMS") and
               cc::LaunchInternalBrowser 0x10170a980(&url, &title), the
               in-game browser of prr-login's PRR Website.
  Code 0x101ae2e30..0x101ae2f20 and the 128-byte URL slot
  0x101ae2f20..0x101ae2fa0, the free tail of space A1
  (ios/tools/asm/rr3_ios_omp_leaguecard_rooms.s).

Version 1.0 (2026-11-26): `patches` entry `omp-leaguecard@v6`, as
Android's v6. Only v6 is ported: Android's v1-v5 were in-game bug-fix
steps (v1 crashed without the layout, v2 never saw EA's buttons, v4 showed
a std::string header in car names) and v5's car names, replaced by v6's
titles and tracks (Tom, 2026-11-24, option A); none of them shipped to
iPhones. Not tested on an iPhone.

Needs the game data of tools/rr3_omp_leaguecard_data.py (the layout
online_multiplayer/PRR_OMPLeagueCard and EA's 2018 OMP atlas, for iPhones
as sprites.ios.atlas; section 65 says what the server would serve) and
works with rr3_ios_omp_league.py, whose Race Now cave plays the league a
tapped row stores. Without the layout the card setup loads today's card
again (as i00, in the player's league). The server half is Android's
(rr3_cc_server.py: cars and counts per league, locks and races left in
field 41, titles in field 18, track ids in fields 41-43).

  0x1001bd0dc  bl 0x100536ff0 -> bl load_card  (the card's layout load,
               Android 0xa9aec4 and 0xa9aeb4/0xa9aeb8): ours, else today's.
  0x1001be3ac  mov w1, #1 -> bl league  (today's car list in today's fill
               0x1001be380, Android 0xa9c2c0/0xa9c2c8): the player's league.
  0x1001beb40  bl 0x10044ecc8 -> bl fill  (CURRENTLY RACING in the card's
               draw, Android 0xa9cac8): rows (title, three tracks, counter,
               lock and "FINISH X MORE RACES"), timer; returns the count.
  0x1001bd588  b.ne 0x1001bd910 -> b tap_low  (the tap handler 0x1001bd4f0,
               Android 0xa9b574): EA's buttons by name.
  0x1001bd600  b.ne 0x1001bd910 -> b tap  (its other branch, Android 0xa9b5c4).
  0x100458f88  cbz x8, 0x100458fe8 -> b 0x100458fe8, and
  0x100458fe4  cbnz x8, 0x100458f8c -> nop  (race start, Android 0xf7f650:
               field 18 is never a sponsorship name; it carries the titles).

Code (ios/tools/asm/rr3_ios_omp_leaguecard.s): 1,472 bytes at 0x101ae2870
(fill, tap and their strings; space A1, padding in __text up to
0x101ae2ffc, its last word kept zero) and 752 bytes at 0x102b525b0
(load_card, league, unlock, rowtext and their strings; space A2, after
rr3_ios_omp_league.py's caves). v7 adds 240 bytes and the 128-byte URL slot
at 0x101ae2e30 (A1, after v6's code). No flag bytes.

Usage:
  rr3_ios_omp_leaguecard.py check EXE
  rr3_ios_omp_leaguecard.py patch IN OUT [--version 6|7|8] [--rooms-url URL] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import rr3_url_slot as U  # noqa: E402  (tools/: the URL checks shared with Android)

NAME = "omp-leaguecard"
VERSION = "1.2"
LATEST = 8
VERSIONS = (6, 7, 8)
REQUIRES = []                          # the caves need nothing from another tool (v8 needs prr-login@v5's code)

CAVE_A = 0x101AE2870                   # fill, tap (space A1)
CAVE_A_END = 0x101AE2FFC               # slot end: the word at 0x101ae2ffc stays zero
CAVE_B = 0x102B525B0                   # load_card, league, unlock, rowtext (space A2)
CAVE_B_END = 0x102B52A00               # slot end (selector-p2p follows)
FILL, TAP, TAP_LOW = 0x101AE2870, 0x101AE2C24, 0x101AE2C2C
LOAD_CARD, LEAGUE, UNLOCK, ROWTEXT = 0x102B525B0, 0x102B525E8, 0x102B52600, 0x102B526D8

LOAD = 0x1001BD0DC                     # bl LOADER in the card setup
TODAY_LIST = 0x1001BE3AC               # mov w1, #1 before today's car list
DRAW = 0x1001BEB40                     # bl COUNT in the card's draw
TAP_LOW_SITE = 0x1001BD588             # b.ne 0x1001bd910 (low branch)
TAP_SITE = 0x1001BD600                 # b.ne 0x1001bd910 (high branch)
SPONSOR_SHORT = 0x100458F88            # cbz x8, 0x100458fe8
SPONSOR_LONG = 0x100458FE4             # cbnz x8, 0x100458f8c
LOADER, COUNT = 0x100536FF0, 0x10044ECC8


def branch(at, to, link=False):
    d = (to - at) >> 2
    assert -(1 << 25) <= d < (1 << 25)
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (d & 0x3FFFFFF))


def w(x):
    return struct.pack("<I", x)


# ios/tools/asm/rr3_ios_omp_leaguecard.s linked as its build line says.
CODE_A = bytes.fromhex(
    "fd7bb0a9fd030091f45701a9f65f02a9f86703a9fa6f04a9fc2b00f9f40300aa541400b4752a41f9151400b4c1250070"
    "22008052b8000094a5000094601300b488ce41b91f110071fc179f1a3600805297008052f702164bf9031faa5c000034"
    "990080d23a008052e1210030e203162ae3031a2aa800009495000094600200b4fb0300aa5f0319eba8010054e00314aa"
    "e103162ae2031a2aa303039173bf4194e10300aae0031baaa6000094e0031baa210080528f00009404000014e0031baa"
    "e1031f2a8b0000945a0700115f1b0071c9fcff54e00314aae103172adfb0a5971f0000711bc09f1ae8e184527f03086b"
    "7bb3881a9a00805248018052690bc81a2aed081bfb03092aa0030391a11b00107c000094c11f00507a0000944ac10011"
    "aa6f0339a11c0030e203162ae3031a2a7900009466000094600000b4a10303911de1a8975a07007181fdff54888240b9"
    "9f03007108119f1ac90600510825c91a1b010012df060071e0000054211b0030e203162a6800009455000094e1031b2a"
    "04bf4194da1c00101b0100355a1d0050df0a0071881d00501a019a9adf0e0071c81d00701a019a9aa0030391a1160010"
    "54000094e1031aaa52000094ba03039121190070e203162a5300009440000094600000b4e1031aaaf7e0a897e1180050"
    "e203162a4c00009439000094600000b4e1031aaaf0e0a897d6060011df0e007189f2ff543c0500346114001030000094"
    "c00400b4fb0300aa886e42b9890241b91801090b88bb0090002d46f921008052198cb1971803006b18c39f1aa0030391"
    "08308a522800a072010bc81a38e0081b48000094890c805209140038090480520914003808c28152010bc81a38e0081b"
    "40000094090d805209140038090480520914003888078052010bc81a39000094a90d8052091400381f000039e0031baa"
    "a103039127000094e00314aab3be4194fc2b40f9fa6f44a9f86743a9f65f42a9f45741a9fd7bd0a864b0a517fd7bbfa9"
    "e00315aa080040f9081940f9e2031f2ae3031f2a00013fd6fd7bc1a8c0035fd6600000b4210000126d78a817c0035fd6"
    "2914403809140038c9ffff35000400d1c0035fd6a8030291ea0308aa291440383f8d00716100005449c00011e203032a"
    "0915003849ffff35e1030aaac0035fd6e90301aa28154038e8ffff35290101cb290500d1a12706a90a00f0d24a01098b"
    "4a050091aa3b00f9a1830191f052a917ea0300aa4b0180522c08cb1a89850b1b29c1001109140038e1030c2a61ffff35"
    "080400d15f0108ebc2000054490140390c0140394c15003809f51f38faffff17c0035fd681000054776a9b1741000054"
    "576a9b17093cc1390ae000910b1c40f93f0100716ab18a9acb0c0050210000946c0200b48d014039adc50051bf090071"
    "680300548e0540392e0300356ef641f9ee0200b4cfcd41b9ff11007181020054cf8140b9ef25cd1a2f0200376f008052"
    "ef010d4bcfa901b9b16a9b17eb0a00100c0000948c0000b48d0140394d0000357e6a9b17eb0a0050060000948c0000b4"
    "8d0140394d000035316a9b17116b9b17ec030aaa68154038a8000034891540381f01096b80ffff54ec031faac0035fd6"
    "6f6e6c696e655f6d756c7469706c617965722f004845414445525f54494d455f4c454654004c45414755455f4341525f"
    "4e414d455f235f23004c45414755455f524143494e475f434f554e545f235f23004c45414755455f554e4c4f434b5f46"
    "52414d455f23004c45414755455f4c4546545f524543545f23004c45414755455f52494748545f524543545f23007370"
    "696e6e65725f302e706e67006c6f636b65645f636c73735f726563745f636f70792e706e6700635f636c73735f726563"
    "742e706e6700625f636c73735f726563745f636f70792e706e6700625f636c73735f726563745f636f70795f322e706e"
    "67004f4e4c494e455f4d505f4c45414755455f42544e5f004f4e4c494e455f4d505f4c4541444552424f4152445f4254"
    "4e004f4e4c494e455f4d505f4556454e545f53454c4543545f42544e00000000"
)
CODE_B = bytes.fromhex(
    "fd7bbfa9fd030091011100108d926797602a41f908a451a9fd7bc1a81f0109eba100005421d1ffd021d43a9162820891"
    "84926717c0035fd601a841b9290400513f0900714900005421008052c0035fd6ff8304d1e07b00a9e11300b95541be97"
    "e11340b9c1050034888240b9c906005129711d530825c91a081d0012e81700b9800e0030a8000034200f00101f050071"
    "4000005460100050214f5497ed0300aae0830091ee4304911f000eeba2020054a9154038690200343f6d017160000054"
    "09140038f9ffff17af014039a9154038890100343f750171a1ffff54ffb9017181000054e11740b95241be97efffff17"
    "a90880522901164b09140038ebffff171f000039610e0030e203162a3241be971f41be97e18300913a41be97e07b40a9"
    "ff830491c0035fd6fe0f1ff87f0000395f0400710104005408a00491095dc0390b5d4039ea0308aa0c3540a93f010071"
    "8ab18a9aabb18b9a4b010b8b21040051010100345f010beba2050054491540383ff1017181ffff5421040051f9ffff17"
    "ee0303aa6fbc00915f010beb02010054df010febc2000054491540383ff1017160000054c9150038f8ffff17df010039"
    "1b000014490800513f09007108030054280400511f090071a80200540805080b0801090b890800502849683801686838"
    "e1010034e30700f900380090004046f9f7f46f97e30740f9200100b408600e91095dc0390a0140f93f01007140b1889a"
    "c34e5497fe0741f8c0035fd6e00303aafe0741f8c0035fd66f6e6c696e655f6d756c7469706c617965722f5052525f4f"
    "4d504c6561677565436172642e786d6c0047414d45544558545f4f4d505f4c45414755455f4c4f434b45440047414d45"
    "544558545f4f4d505f4c45414755455f554e4c4f434b5f524551554952454d454e545f4d4553534147455f53494e474c"
    "450047414d45544558545f4f4d505f4c45414755455f554e4c4f434b5f524551554952454d454e545f4d455353414745"
    "004c45414755455f554e4c4f434b5f544558545f230083878b88898a84858600"
)
assert len(CODE_A) == 1472 and len(CODE_B) == 752
assert CAVE_A + len(CODE_A) <= CAVE_A_END and CAVE_B + len(CODE_B) <= CAVE_B_END
assert b"online_multiplayer/PRR_OMPLeagueCard.xml\0" in CODE_B

SITES = [
    (LOAD, branch(LOAD, LOADER, True), branch(LOAD, LOAD_CARD, True)),           # c5e70d94
    (TODAY_LIST, w(0x52800021), branch(TODAY_LIST, LEAGUE, True)),
    (DRAW, branch(DRAW, COUNT, True), branch(DRAW, FILL, True)),                 # 62400a94
    (TAP_LOW_SITE, w(0x54001C41), branch(TAP_LOW_SITE, TAP_LOW)),
    (TAP_SITE, w(0x54001881), branch(TAP_SITE, TAP)),
    (SPONSOR_SHORT, w(0xB4000308), branch(SPONSOR_SHORT, 0x100458FE8)),
    (SPONSOR_LONG, w(0xB5FFFD48), c.NOP),
    (CAVE_A, bytes(len(CODE_A)), CODE_A),
    (CAVE_B, bytes(len(CODE_B)), CODE_B),
]
assert SITES[0][1] == w(0x940DE7C5) and SITES[2][1] == w(0x940A4062)


# v7 (ios/tools/asm/rr3_ios_omp_leaguecard_rooms.s): the ROOMS tab, in A1 after v6's code.
TAB_LOAD = 0x1001BCA20                 # bl LOADER in the card constructor 0x1001bc9c0
EA_TOPBAR = 0x102578E6D                # online_multiplayer/OnlineMultiplayerTopBarButton.xml (i00)
ROOMS = 0x101AE2E30                    # load_tab, rooms_tap, open_rooms, strings
ROOMS_TAP = 0x101AE2E6C
ROOMS_URL_AT = 0x101AE2F20             # the 128-byte URL slot (s_url)
ROOMS_URL_SIZE = 128
ROOMS_URL = "https://site.example.org/rooms"   # --rooms-url (as Android's)
ROOMS_ID = 1700000030                  # PRR_ROOMS_BTN in PRR_OMPTopBar (rr3_omp_leaguecard_data.py v10)
BROWSER = 0x10170A980                  # cc::LaunchInternalBrowser(url, title)
TAP_NAMES = TAP_LOW + 8                # v6's name checks
ROOMS_V7 = bytes.fromhex(
    "fd7bbea9fd030091e20b00f9a10500106c50a99768a651a91f0109ebc1000054e00313aaa15400d021b43991e20b40f9"
    "6450a997fd7bc2a8c0035fd641000054e5699b17c9239e5269aaac721f01096ba1edff5402000094a26a9b17ff0301d1"
    "fd7b03a9fdc3009148040010e90308aa2a154038eaffff35290108cb290500d10a1080d24a0141b2e82700a9ea0b00f9"
    "a8020030a90080d20a0280d24a0141b2e8a701a9ea1700f9e0030091e1630091a89ef097fd7b43a9ff030191c0035fd6"
    "6f6e6c696e655f6d756c7469706c617965722f5052525f4f4d50546f704261722e786d6c00524f4f4d5300001f2003d5")
assert ROOMS + len(ROOMS_V7) == ROOMS_URL_AT and ROOMS_URL_AT + ROOMS_URL_SIZE <= CAVE_A_END
assert CAVE_A + len(CODE_A) == ROOMS
assert b"online_multiplayer/PRR_OMPTopBar.xml\0ROOMS\0" in ROOMS_V7


# v8 (#1584, = Android v8; ios/tools/asm/rr3_ios_omp_leaguecard_rooms_login.s):
# rooms_tap's `bl open_rooms` -> `bl open_rooms_login`, after the URL slot.
OPEN_ROOMS = ROOMS + 0x5C              # v7's open_rooms 0x101ae2e8c
OPEN_ROOMS_CALL = ROOMS + 0x54         # rooms_tap's bl open_rooms 0x101ae2e84
OPEN_ROOMS_LOGIN = ROOMS_URL_AT + ROOMS_URL_SIZE   # 0x101ae2fa0
LOGIN_ROOMS = 0x102B50F54              # rr3_ios_prr_login.py v1.3 (prr-login@v5) login_rooms
ROOMS_LOGIN_V8 = bytes.fromhex(
    "fd7bbfa9fd030091ebb7419420bd00b000f847f9e00000b4080040f9081940f9"
    "00013fd6600000b408a4423968000035fd7bc1a8aeffff17fd7bc1a8c0035fd6")
assert OPEN_ROOMS == 0x101AE2E8C and OPEN_ROOMS_CALL == 0x101AE2E84 and OPEN_ROOMS_LOGIN == 0x101AE2FA0
assert ROOMS_V7[0x54:0x58] == branch(OPEN_ROOMS_CALL, OPEN_ROOMS, True)
assert ROOMS_LOGIN_V8[8:12] == branch(OPEN_ROOMS_LOGIN + 8, LOGIN_ROOMS, True)
assert ROOMS_LOGIN_V8[0x34:0x38] == branch(OPEN_ROOMS_LOGIN + 0x34, OPEN_ROOMS)
assert OPEN_ROOMS_LOGIN + len(ROOMS_LOGIN_V8) <= CAVE_A_END


def has_login_rooms(d):
    """True when prr-login@v5 (rr3_ios_prr_login.py v1.3, any --url-base) is in
    the file: its login_rooms at 0x102b50f54 is what v8 calls."""
    import rr3_ios_prr_login as login
    return (login.contents(d) or "").startswith("prr-login@v5")


def url_slot(url):
    """The 128 bytes of the URL slot (checked as Android's, tools/rr3_url_slot.py
    check_url since #1366: http(s), a host, printable ASCII, 1..127 characters)."""
    try:
        raw = U.check_url(url, ROOMS_URL_SIZE - 1, "--rooms-url")
    except ValueError as e:
        raise SystemExit(str(e))
    return U.slot(raw, ROOMS_URL_SIZE)


def url_of(d):
    """The URL in a v7 file's slot, or None when the slot isn't one."""
    slot = c.get(d, ROOMS_URL_AT, ROOMS_URL_SIZE)
    url = slot.split(b"\0")[0].decode("latin-1")
    try:
        return url if url_slot(url) == slot else None
    except SystemExit:
        return None


def sites(v, url=ROOMS_URL):
    """[(address, i00 bytes, bytes of version v)]: v6's sites, v7 adds the tab and the ROOMS code."""
    login = (OPEN_ROOMS_LOGIN, bytes(len(ROOMS_LOGIN_V8)))
    if v == 6:
        return SITES + [(TAB_LOAD, w(0x940DE974), w(0x940DE974)),
                        (ROOMS, bytes(len(ROOMS_V7) + ROOMS_URL_SIZE), bytes(len(ROOMS_V7) + ROOMS_URL_SIZE)),
                        login + (login[1],)]
    tap = [(a, o, branch(TAP_SITE, ROOMS_TAP) if a == TAP_SITE else n) for a, o, n in SITES]
    rooms = ROOMS_V7
    if v >= 8:
        rooms = rooms[:0x54] + branch(OPEN_ROOMS_CALL, OPEN_ROOMS_LOGIN, True) + rooms[0x58:]
    return tap + [(TAB_LOAD, w(0x940DE974), branch(TAB_LOAD, ROOMS, True)),
                  (ROOMS, bytes(len(ROOMS_V7) + ROOMS_URL_SIZE), rooms + url_slot(url)),
                  login + (ROOMS_LOGIN_V8 if v >= 8 else login[1],)]


assert sites(7)[-3][1] == branch(TAB_LOAD, LOADER, True)


class LeagueCard:
    """v6 (Android's v6), v7 (v6 + the ROOMS tab) and v8 (v7, the tab logged in);
    `check` names them `@v6` / `@v7` / `@v8`."""

    def __init__(self):
        self.sites = sites(8)                # every site any version writes (with their i00 bytes)

    def state(self, d):
        if all(c.get(d, a, len(o)) == o for a, o, _ in self.sites):
            return "original", None
        url = url_of(d) or ROOMS_URL
        for v in (8, 7, 6):
            if all(c.get(d, a, len(n)) == n for a, _, n in sites(v, url)):
                return "patched", f"@v{v}"
        return "unknown", None

    def apply(self, d, a, restore):
        v = getattr(a, "version", None) or LATEST
        if v not in VERSIONS:
            raise SystemExit("--version must be 6, 7 or 8")
        url = getattr(a, "rooms_url", None)
        url = ROOMS_URL if url is None else url
        new = sites(v, url)                 # checks the URL first
        if not restore and v >= 8 and not has_login_rooms(d):
            raise SystemExit("omp-leaguecard v8 calls prr-login@v5's login_rooms: first run "
                             "rr3_ios_prr_login.py patch IN OUT (v1.3, --login-version 5), "
                             "or write v7: --version 7")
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


PARTS = {"omp-leaguecard": LeagueCard()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--version", type=int, choices=VERSIONS, default=LATEST,
                   help=f"6 = Android's v6 (v1.0's bytes); 7 = v6 and the ROOMS tab; 8 = v7, the tab "
                        f"opens the site logged in, needs prr-login@v5 (default {LATEST})")
    p.add_argument("--rooms-url", default=ROOMS_URL,
                   help=f"v7, v8: the page the ROOMS tab opens (v8: when the login can't open; default {ROOMS_URL}; at most "
                        f"{ROOMS_URL_SIZE - 1} characters)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
