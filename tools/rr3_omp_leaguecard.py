#!/usr/bin/env python3
"""EA's 2018 C / B / A league card on the OMP screen, in libRealRacing3.so
(v14.0.1, arm64, develified build). Issue #961 stage 2; research in
analysis/omp-card-leagues.md. Guide: docs/omp-league-card.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Needs the game data from tools/rr3_omp_leaguecard_data.py (the layout
online_multiplayer/PRR_OMPLeagueCard and EA's 2018 OMP atlas) and works
with omp-league@v1 (tools/rr3_omp_league.py), whose Race Now cave reads
the league a tapped row stores. The server half: rr3_cc_server.py (each
league's cars in 10536 fields 4-6, players in 34-36, locks in field 41).

v9 (`omp-leaguecard@v9`, default; Tom 2026-11-27, issue #1109 D1, research in
analysis/custom-rooms.md section 9): v8, and the ROOMS tab shows a native
room list, a third panel next to the card and the leaderboard (layout
online_multiplayer/PRR_OMPRooms from rr3_omp_leaguecard_data.py v12), filled
from 10536 field 18 after the league titles ("C|B|A|name|info|players|link|...",
4 parts per room, at most 5: CC --omp-rooms-build). A row's JOIN hands its
rr3:// link to EA's invite parser 0xf78bcc(text, link): EA's ONLINE
MULTIPLAYER popup with the room's name and start time, ACCEPT -> car select
-> lobby. OPEN SITE opens the Rooms page logged in (v8's opener). Without
PRR_OMPRooms on the phone the ROOMS tab opens the site, as v8. Needs
rr3_prr_login.py v5 (REQUIRES), as v8. Code
tools/asm/rr3_omp_leaguecard_rooms_panel.s in a new cave 0xfedf4c..0xfeeb98
(an unreferenced benchmark-table filler; tables/lib-code-caves.csv,
requires nothing):

  0xa99d94/0xa99d98  mov w0, #0x440 / bl new -> mov w0, #0x450 / bl new0
                     (0xfedf4c): the details card object grows by 16 bytes,
                     zeroed: +0x440 = the rooms panel, +0x448 = the ROOMS
                     tab button (0 = none).
  0xa9aefc           ldr x0, [x19, #0x270] -> bl rooms_setup (0xfedf68): card
                     setup makes the panel as EA makes its two, loads
                     PRR_OMPRooms into it (the card's listener +0x240, so its
                     buttons tap into 0xa9b4dc), adds it hidden to
                     CONTENT_FRAME; with the file on the phone, +0x440 = it
                     and +0x448 = PRR_ROOMS_BTN (find by id).
  0xa9b748           mov x0, x19 -> bl rooms_off_lb (0xfee028)  the LEADERBOARD
  0xa9b78c           b 0xa9b83c -> b rooms_off_ev (0xfee040)    and ONLINE EVENT
                     tabs also hide the panel and enable ROOMS.
  0xa9cac8           bl fill -> bl fill_rooms (0xfee0d4): fill, then the rows
                     (ROOM_ROW_n shown when room n has a name; ROOM_NAME_n,
                     ROOM_INFO_n, ROOM_PLAYERS_n; ROOMS_EMPTY when none), on
                     every redraw, the forced sync's reply included.
  0x1151aa4          (v8 rooms_tap) bl open_rooms_login -> bl rooms_show
                     (0xfee048): no panel -> open_rooms_login (v8); else
                     state 3, card and leaderboard hidden, panel shown, the
                     two other tabs enabled and ROOMS disabled, a forced
                     SyncData(omp, 1) (0xf753d4) and the rows filled now.
  0x1151aac          (v8 rooms_tap) b TAP_NAMES -> b join_tap (0xfee29c): ids
                     1700000101..105 = JOIN on row 1..5: 0xf78bcc(text,
                     link), text = "<name> - <start>" (the start = what
                     follows the last " - " of the row's info), link = part
                     6+4k (at most 127 characters; empty = nothing);
                     1700000106 = OPEN SITE (open_rooms_login); then the
                     handler's exit; other ids -> TAP_NAMES as before.

v8 (`omp-leaguecard@v8`, `--version 8`; Tom 2026-11-26, for b62; issue #1109,
analysis/custom-rooms.md 8.4): v7, and the ROOMS tab opens the site logged
in. Needs rr3_prr_login.py v5 (REQUIRES; patch it first: `patch` refuses
v8 on a lib without it):

  0x1151aa4          rooms_tap's bl open_rooms -> bl open_rooms_login
                     (0x1151bb0, 17 words after the URL slot;
                     tools/asm/rr3_omp_leaguecard_rooms_login.s): calls
                     prr-login@v5's login_rooms (0x1583c88: the login URL
                     with &next=rooms, in-game browser); if the browser
                     didn't open (WebBrowserManager+0x101 still 0: no
                     member id yet, no prr_secret.dat), v7's open_rooms
                     (the public page in the URL slot, --rooms-url).

v7 (`omp-leaguecard@v7`, `--version 7`; Tom 2026-11-26; issue #1109
C-tab, research in analysis/custom-rooms.md section 6): v6, and a ROOMS tab
next to ONLINE EVENT and LEADERBOARD. A tap opens the PRR site's Rooms page
(default https://site.example.org/rooms, without login; --rooms-url) in the
game's in-game browser; the OMP screen stays on its tab. The tab bar comes
from the game data of rr3_omp_leaguecard_data.py v10
(online_multiplayer/PRR_OMPTopBar):

  0xa9a5c4           bl 0x106966c -> bl load_tab (0x1151a50): the card's
                     constructor loads PRR_OMPTopBar; when the card still
                     has no children (the file isn't on the phone) it loads
                     EA's online_multiplayer/OnlineMultiplayerTopBarButton.xml,
                     as develified (today's two tabs).
  0xa9b5c4           b tap -> b rooms_tap (0x1151a8c): today's invite id ->
                     0xa9b5c8 as before; PRR_ROOMS_BTN's id (1700000030) ->
                     open_rooms, then the handler's exit 0xa9b83c; anything
                     else -> tap_names (0xfedc44), as v3-v6.
  open_rooms         two libc++ std::strings (the URL slot, "ROOMS") and the
                     in-game browser 0x1cbcb14(&url, &title), as the debug
                     menu's PRR Website (docs/details/prr-login-details.md
                     section 1). One routine, so a logged-in opener can
                     replace it later.
  Code 0x1151a50..0x1151b30 and the 128-byte URL slot 0x1151b30..0x1151bb0,
  in this tool's v4 cave (0x11517a4..0x1152138, after rowtext; requires
  nothing): tools/asm/rr3_omp_leaguecard_rooms.s.

v6 (`omp-leaguecard@v6`, `--version 6`; Tom 2026-11-24, option A): each row
shows its league's title and its three tracks instead of its cars, as
the server sends them to omp-leaguecard@v6 builds (CC v6.48,
--omp-card-tracks-build: titles "C|B|A" in 10536 field 18, the nine track
ids in fields 41-43; analysis/omp-card-leagues.md "Track names per league
on the card"):

  0xfed8e8, 0xfed914..0xfed924 (main cave, fill) count = 4 (labels 1-4
                     shown, 5-6 hidden); the car-name call -> bl rowtext
                     (0x1151938, after carname_text): label 1 = the row's
                     title, 2-4 = its tracks, named with the game's own
                     track lookup (0x1422da4, the key at track+0x378,
                     GETTEXT), as the card's track strip does.
  0xf7f650           cbz x8, 0xf7f6a8 -> b 0xf7f6a8: field 18 is also the
                     game's sponsorship name at race start (0xf7f60c; the
                     empty-string path picks the default one and frees the
                     copy). CC has always sent it empty, so v6 makes every
                     value take that path and field 18 carries the titles.

v5 (`omp-leaguecard@v5`, `--version 5`): v4 with the car names fixed. CARNAME
(0xc66c10, mode 5) returns a pointer to the car's libc++ std::string, not
to its characters (today's card copies it, 0xa9c554); v1-v4 used it as the
text, so a short name showed its size byte first ("FORD MUSTANG GT (2023)",
22 characters -> ",FORD...") and a long one showed its capacity byte ("1")
(b61-stable, 2026-11-24):

  0xfed924 (main cave, fill) bl CARNAME -> bl carname_text (0x1151914, in
                     the v4 cave after unlock): CARNAME, then the
                     characters (+1 short, [+0x10] long).

v4 (`omp-leaguecard@v4`, `--version 4`): v3, and a locked row says how many races
are left, as EA's 2018 card did ("FINISH 7 MORE RACES IN C LEAGUE", in the
player's language: the game's own GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_
MESSAGE / _SINGLE, placeholders filled):

  0xfeda08 (main cave, fill) bl SHOW -> bl unlock (0x11517a4): SHOW the
                     unlock frame as before; when locked, the count is byte
                     n-1 of 10536 field 41 (CC v6.46+: byte 1 = B, byte 2 =
                     A; bits 0-2 stay the locks); 0 keeps "LEAGUE LOCKED".
  Cave 0x11517a4..0x1152138 (new, 2452 bytes; requires nothing): an
  unreferenced SIMD float -> byte routine; code 0x11517a4..0x1151914:
  tools/asm/rr3_omp_leaguecard_unlock.s.

v3 (`omp-leaguecard@v3`, `--version 3`): v2, and EA's buttons reach `tap`. The
card's tap handler 0xa9b4dc sorts ids with a compare tree; ids at or below
0x5b304ff5 (all of EA's 2018 buttons) end at 0xa9b574, not at v1's hook
0xa9b5c4, so on b60-alpha (v2) no row or footer button did anything (Tom's
A32, 2026-11-20):

  0xa9b574           b.ne 0xa9b83c -> b tap_low (0xfed7f8): equal (today's
                     ONLINE EVENT tab) -> 0xa9b578 as develified, else ->
                     tap_names (0xfedc44, `tap`'s name checks).
  Stub 0xfed7f8..0xfed800 (2 words) after load_card:
  tools/asm/rr3_omp_leaguecard_load.s.

v2 (`omp-leaguecard@v2`, `--version 2`): v1 plus a fallback, so a phone without
the game data shows today's card instead of crashing (b59-alpha,
2026-11-19: v1 without PRR_OMPLeagueCard.gui crashed at the main menu in
the game's own fill 0xa9c290, fault 0x242), and today's card shows the
player's own league:

  0xa9aec4           bl 0x106966c -> bl load_card (0xfed7c4): load ours;
                     when the card's layout component is still empty (the
                     file isn't on the phone), load today's
                     online_multiplayer/OnlineMultiplayerLandingCardActive.xml.
  0xa9c2c0/0xa9c2c8  mov w1, #1 / ldr x0, [x0, #0x420] -> ldr x0, [x0,
                     #0x420] / bl league (0xfecaa8): today's card's car list
                     (0xf746ec) reads the player's league (omp+0x1a8, field
                     32; 1..3, else 1) instead of league 1 (A). CC v6.36
                     sends card builds a different group per league.
  fill_done          (one word in the main cave) the CURRENTLY RACING count
                     it returns is the player's league's, not league 1's.
  Caves 0xfed7c4..0xfed7f8 (load_card) and 0xfecaa8..0xfecac0 (league),
  free gaps of the same benchmark cave: tools/asm/rr3_omp_leaguecard_load.s.

v1 (`omp-leaguecard@v1`), four sites and a cave (`--version 1`, for testing):

  0xa9aeb4/0xa9aeb8  adrp/add x1: the card (OnlineMultiplayerCard_Details,
                     setup 0xa9ae7c) loads "online_multiplayer/PRR_OMPLeagueCard.xml"
                     (string in the cave) instead of
                     "online_multiplayer/OnlineMultiplayerLandingCardActive.xml".
  0xa9cac8           bl 0xf74d0c -> bl fill (0xfed86c): on every redraw of
                     the card (draw 0xa9c7b0), fill the three rows (car
                     names, the 4 counter digits, locks) and the timer, then
                     return 0xf74d0c(omp, 1) as before.
  0xa9b5c4           b.ne 0xa9b83c -> b tap (0xfedc3c; b.ne can't reach the cave):
                     the card's tap handler 0xa9b4dc. tap goes back to
                     0xa9b5c8 when the flags say "equal" (today's invite
                     button), else checks EA's button names: a league row starts
                     Race Now in that league (unless locked), EVENT SELECT /
                     LEADERBOARD act as today's top tabs.

Rows 1, 2, 3 (top to bottom) are C, B, A; the lib's league is 4 - row.
Locks: bit (row - 1) of 10536 field 41 (omp+0x80), set by the server.
Every detail: tools/asm/rr3_omp_leaguecard.s.

Cave 0xfed86c..0xfede68 (1532 bytes) in the free end of the dead
benchmark table filler 0xfec9c4..0xfede6c (tables/lib-code-caves.csv,
requires nothing), after omp-league@v1 (0xfed84c..0xfed86c).

Use with the game data of rr3_omp_leaguecard_data.py v2 (today's 740x385
slot); v1's 740x480 layout covers today's tabs.

Usage:
  rr3_omp_leaguecard.py check LIB
  rr3_omp_leaguecard.py patch IN OUT [--version N] [--rooms-url URL] [--restore]
  (--version 8: b62's ROOMS tab, the site only)
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

import rr3_url_slot as U

VERSION = 9
VERSIONS = (1, 2, 3, 4, 5, 6, 7, 8, 9)
# v8, v9 call prr-login@v5's login_rooms; the caves need nothing switched off.
REQUIRES = ["rr3_prr_login.py v5"]

CAVE = 0xfed86c
FILL = 0xfed86c
TAP = 0xfedc3c
LAYOUT = 0xfedd00                   # "online_multiplayer/PRR_OMPLeagueCard.xml"
LAYOUT_NAME = b"online_multiplayer/PRR_OMPLeagueCard.xml"

LOAD_CARD = 0xfed7c4                # v2: tools/asm/rr3_omp_leaguecard_load.s
LEAGUE = 0xfecaa8                   # v2: same file
STUB = 0xfed7f8                     # v3: tap_low, same file
UNLOCK = 0x11517a4                  # v4: tools/asm/rr3_omp_leaguecard_unlock.s (new cave 0x11517a4..0x1152138)
UNLOCK_CAVE_END = 0x1152138
CARTEXT = 0x1151914                 # v5: carname_text, same file (.prr_carname)
ROWTEXT = 0x1151938                 # v6: rowtext, same file (.prr_rowtext)
ROOMS = 0x1151a50                   # v7: tools/asm/rr3_omp_leaguecard_rooms.s (load_tab, rooms_tap, open_rooms)
ROOMS_URL_AT = 0x1151b30            # v7: the 128-byte URL slot (s_url)
ROOMS_URL_SIZE = 128
ROOMS_URL = "https://site.example.org/rooms"   # --rooms-url (Tom 2026-11-25: no login)
ROOMS_ID = 1700000030               # PRR_ROOMS_BTN in PRR_OMPTopBar (rr3_omp_leaguecard_data.py v10)
OPEN_CALL = 0x1151aa4               # v8: rooms_tap's bl open_rooms -> bl open_rooms_login
ROOMS_LOGIN = 0x1151bb0             # v8: tools/asm/rr3_omp_leaguecard_rooms_login.s (open_rooms_login)
LOGIN_ROOMS = 0x1583c88             # rr3_prr_login.py v5's login_rooms
PANEL = 0xfedf4c                    # v9: tools/asm/rr3_omp_leaguecard_rooms_panel.s (new cave 0xfedf4c..0xfeeb98)
PANEL_CAVE_END = 0xfeeb98
PANEL_SYMS = dict(new0=0xfedf4c, rooms_setup=0xfedf68, rooms_off_lb=0xfee028, rooms_off_ev=0xfee040,
                  rooms_show=0xfee048, fill_rooms=0xfee0d4, rooms_fill=0xfee0f4, part=0xfee208,
                  join_tap=0xfee29c)
SHOW_CALL = 0x1151aa4               # v9: rooms_tap's bl open_rooms_login -> bl rooms_show (= OPEN_CALL)
NAMES_JUMP = 0x1151aac              # v9: rooms_tap's b TAP_NAMES -> b join_tap
JOIN_IDS = tuple(range(1700000101, 1700000106))    # ROOM_JOIN_1..5 in PRR_OMPRooms (data v12)
SITE_ID = 1700000106                # ROOMS_SITE

# (address, develified word, v1 word, ..., v8 word, v9 word)
SITES = [
    (0xa99d94, *[0x52808800] * 9, 0x52808A00),    # v9: mov w0, #0x440 -> #0x450 (the card object)
    (0xa99d98, *[0x944DF76A] * 9, 0x9415506D),    # v9: bl new -> bl new0 (zeroes +0x440..+0x44f)
    (0xa9aefc, *[0xF9413A60] * 9, 0x94154C1B),    # v9: ldr x0, [x19, #0x270] -> bl rooms_setup
    (0xa9b748, *[0xAA1303E0] * 9, 0x94154A38),    # v9: mov x0, x19 -> bl rooms_off_lb (LEADERBOARD tab)
    (0xa9b78c, *[0x1400002C] * 9, 0x14154A2D),    # v9: b 0xa9b83c -> b rooms_off_ev (ONLINE EVENT tab)
    (0xa9a5c4, 0x94173C2A, 0x94173C2A, 0x94173C2A, 0x94173C2A, 0x94173C2A, 0x94173C2A, 0x94173C2A, 0x941ADD23, 0x941ADD23, 0x941ADD23),    # v7: bl 0x106966c -> bl load_tab
    (0xa9aeb4, 0xF0FFCE61, 0xF0002A81, 0xF0002A81, 0xF0002A81, 0xF0002A81, 0xF0002A81, 0xF0002A81, 0xF0002A81, 0xF0002A81, 0xF0002A81),    # adrp x1, layout page
    (0xa9aeb8, 0x91244821, 0x91340021, 0x91340021, 0x91340021, 0x91340021, 0x91340021, 0x91340021, 0x91340021, 0x91340021, 0x91340021),    # add x1, x1, #layout offset
    (0xa9aec4, 0x941739EA, 0x941739EA, 0x94154A40, 0x94154A40, 0x94154A40, 0x94154A40, 0x94154A40, 0x94154A40, 0x94154A40, 0x94154A40),    # v2: bl 0x106966c -> bl load_card
    (0xa9b574, 0x54001641, 0x54001641, 0x54001641, 0x141548A1, 0x141548A1, 0x141548A1, 0x141548A1, 0x141548A1, 0x141548A1, 0x141548A1),    # v3: b.ne 0xa9b83c -> b tap_low
    (0xa9b5c4, 0x540013C1, 0x1415499E, 0x1415499E, 0x1415499E, 0x1415499E, 0x1415499E, 0x1415499E, 0x141AD932, 0x141AD932, 0x141AD932),    # b.ne 0xa9b83c -> b tap; v7: -> b rooms_tap
    (0xa9c2c0, 0x52800021, 0x52800021, 0xF9421000, 0xF9421000, 0xF9421000, 0xF9421000, 0xF9421000, 0xF9421000, 0xF9421000, 0xF9421000),    # v2: mov w1, #1 -> ldr x0, [x0, #0x420]
    (0xa9c2c8, 0xF9421000, 0xF9421000, 0x941541F8, 0x941541F8, 0x941541F8, 0x941541F8, 0x941541F8, 0x941541F8, 0x941541F8, 0x941541F8),    # v2: ldr x0, [x0, #0x420] -> bl league
    (0xf7f650, 0xB40002C8, 0xB40002C8, 0xB40002C8, 0xB40002C8, 0xB40002C8, 0xB40002C8, 0x14000016, 0x14000016, 0x14000016, 0x14000016),    # v6: cbz x8 -> b 0xf7f6a8 (no sponsorship from field 18)
    (0xa9cac8, 0x94136091, 0x94154369, 0x94154369, 0x94154369, 0x94154369, 0x94154369, 0x94154369, 0x94154369, 0x94154369, 0x94154583),    # bl 0xf74d0c -> bl fill; v9: -> bl fill_rooms
]

CAVE_V1 = bytes.fromhex(
    "fd7bb0a9fd030091f45701a9f65f02a9f86703a9fa6f04a9fc2b00f9f40300aa541500b4753a41f9151500b4c1270010"
    "22008052bc000094ad000094601400b488ce41b91f110071fc179f1a3600805297008052f702164bf8031faaf9031faa"
    "1c010034e806005109038052087da99b0801148b18a54ba9390118cb39ff43933a008052e1220050e203162ae3031a2a"
    "a500009496000094600200b4fb0300aa5f0319eba8010054480700d1007b68f8a100805222008052bbe4f197e10300aa"
    "e0031baaa3000094e0031baa2100805230fe019404000014e0031baae1031f2a2cfe01945a0700115f1b0071c9fcff54"
    "e00314aae103172aea1cfe971f0000711bc09f1ae8e184527f03086b7bb3881a9a00805248018052690bc81a2aed081b"
    "fb03092aa0030391a11c003079000094c1200070770000944ac10011aa6f0339a11d0050e203162ae3031a2a76000094"
    "67000094600000b4a1030391f18803945a07007181fdff54888240b99f03007108119f1ac90600510825c91a1b010012"
    "df060071e0000054211c0050e203162a6500009456000094e1031b2afdfd0194da1d00301b0100355a1e0070df0a0071"
    "881e00701a019a9adf0e0071e81e00101a019a9aa0030391a117003051000094e1031aaa4f000094ba030391411a0010"
    "e203162a5000009441000094600000b4e1031aaacb880394e1190070e203162a490000943a000094600000b4e1031aaa"
    "c4880394d6060011df0e0071a9f1ff545c0500346115003031000094e00400b4fb0300aa886e42b9890241b91801090b"
    "087c009008dd42f9000140f9210080524ea210941803006b18c39f1aa003039108308a522800a072010bc81a38e0081b"
    "47000094890c805209140038090480520914003808c28152010bc81a38e0081b3f000094090d80520914003809048052"
    "0914003888078052010bc81a38000094a90d8052091400381f000039e0031baaa103039123000094e00314aa21008052"
    "fc2b40f9fa6f44a9f86743a9f65f42a9f45741a9fd7bd0a86e1cfe17fd7bbfa9e00315aa080040f9081940f9e2031f2a"
    "e3031f2a00013fd6fd7bc1a8c0035fd62914403809140038c9ffff35000400d1c0035fd6a8030291ea0308aa29144038"
    "3f8d00716100005449c00011e203032a0915003849ffff35e1030aaac0035fd6fd7bbda9e00701a9e00301aa0aa83894"
    "e82741a90a4000914a0140b2aa3300f9a03700f9a93b00f9e00308aaa1830191dff10194fd7bc3a8c0035fd6ea0300aa"
    "4b0180522c08cb1a89850b1b29c1001109140038e1030c2a61ffff35080400d15f0108ebc2000054490140390c014039"
    "4c15003809f51f38faffff17c0035fd64100005462b6ea1709e040390ae400910b2440f93f0100726a118a9a0b0e0070"
    "210000946c0200b48d014039adc50051bf090071680300548e0540392e0300356e1242f9ee0200b4cfcd41b9ff110071"
    "81020054cf8140b9ef25cd1a2f0200376f008052ef010d4bcfa901b994b6ea172b0c00300c0000948c0000b48d014039"
    "4d00003564b6ea172b0c0070060000948c0000b48d0140394d00003528b6ea17d8b6ea17ec030aaa68154038a8000034"
    "891540381f01096b80ffff54ec031faac0035fd66f6e6c696e655f6d756c7469706c617965722f5052525f4f4d504c65"
    "61677565436172642e786d6c006f6e6c696e655f6d756c7469706c617965722f004845414445525f54494d455f4c4546"
    "54004c45414755455f4341525f4e414d455f235f23004c45414755455f524143494e475f434f554e545f235f23004c45"
    "414755455f554e4c4f434b5f4652414d455f23004c45414755455f4c4546545f524543545f23004c45414755455f5249"
    "4748545f524543545f23007370696e6e65725f302e706e67006c6f636b65645f636c73735f726563745f636f70792e70"
    "6e6700635f636c73735f726563742e706e6700625f636c73735f726563745f636f70792e706e6700625f636c73735f72"
    "6563745f636f70795f322e706e67004f4e4c494e455f4d505f4c45414755455f42544e5f004f4e4c494e455f4d505f4c"
    "4541444552424f4152445f42544e004f4e4c494e455f4d505f4556454e545f53454c4543545f42544e000000"
)
CAVE_DEVELIFIED = bytes.fromhex(
    "4001c03d0ae10091091900f90009803dea0200f908000014e1430091e00313aa74050094e863403968000036e01740f9"
    "ada83894f843009114230091419dffd08004030f2800805221583491e00314aaffff01a9ff1700f9ffff03a9e01b00fd"
    "e81300b9e7b11794c89cfff00051c13d0800a852e84300b9e00f803de80240f9a90240f91f0109eb22020054e91340b9"
    "0a830091090100b9890a40f98002c03d090d00f90081803c9ffe00a99f0200f9490940f94001c03d0ae10091091900f9"
    "0009803dea0200f908000014e1430091e00313aa47050094e863403968000036e01740f980a83894f843009114230091"
    "41a0ffd08004030f2800805221440e91e00314aaffff01a9ff1700f9ffff03a9e01b00fde81300b9bab11794e89cff90"
    "007dc13d0800a852e84300b9e00f803de80240f9a90240f91f0109eb22020054e91340b90a830091090100b9890a40f9"
    "8002c03d090d00f90081803c9ffe00a99f0200f9490940f94001c03d0ae10091091900f90009803dea0200f908000014"
    "e1430091e00313aa1a050094e863403968000036e01740f953a83894f843009114230091819fff908004030f28008052"
    "21002091e00314aaffff01a9ff1700f9ffff03a9e01b00fde81300b98db11794e89cfff000ddc13d0800a852e84300b9"
    "e00f803de80240f9a90240f91f0109eb22020054e91340b90a830091090100b9890a40f98002c03d090d00f90081803c"
    "9ffe00a99f0200f9490940f94001c03d0ae10091091900f90009803dea0200f908000014e1430091e00313aaed040094"
    "e863403968000036e01740f926a83894f84300911423009181a1fff08004030f2800805221ec0c91e00314aaffff01a9"
    "ff1700f9ffff03a9e01b00fde81300b960b11794e89cffb000e1c33d0800a852e84300b9e00f803de80240f9a90240f9"
    "1f0109eb22020054e91340b90a830091090100b9890a40f98002c03d090d00f90081803c9ffe00a99f0200f9490940f9"
    "4001c03d0ae10091091900f90009803dea0200f908000014e1430091e00313aac0040094e863403968000036e01740f9"
    "f9a73894f84300911423009121a2ff908004030f28008052218c0a91e00314aaffff01a9ff1700f9ffff03a9e01b00fd"
    "e81300b933b11794e89cffb000c5c23d0800a852e84300b9e00f803de80240f9a90240f91f0109eb22020054e91340b9"
    "0a830091090100b9890a40f98002c03d090d00f90081803c9ffe00a99f0200f9490940f94001c03d0ae10091091900f9"
    "0009803dea0200f908000014e1430091e00313aa93040094e863403968000036e01740f9cca73894f843009114230091"
    "21a2ff908004030f2800805221e80a91e00314aaffff01a9ff1700f9ffff03a9e01b00fde81300b906b11794c89cfff0"
    "0055c13d0800a852e84300b9e00f803de80240f9a90240f91f0109eb22020054e91340b90a830091090100b9890a40f9"
    "8002c03d090d00f90081803c9ffe00a99f0200f9490940f94001c03d0ae10091091900f90009803dea0200f908000014"
    "e1430091e00313aa66040094e863403968000036e01740f99fa73894f84300911423009141a1ffd08004030f28008052"
    "21182991e00314aaffff01a9ff1700f9ffff03a9e01b00fde81300b9d9b01794e89cffd000bdc23d0800a852e84300b9"
    "e00f803de80240f9a90240f91f0109eb22020054e91340b90a830091090100b9890a40f98002c03d090d00f90081803c"
    "9ffe00a99f0200f9490940f94001c03d0ae10091091900f90009803dea0200f908000014e1430091e00313aa39040094"
    "e863403968000036e01740f972a73894f84300911423009101a1ffd08004030f28008052219c3391e00314aaffff01a9"
    "ff1700f9ffff03a9e01b00fde81300b9acb01794e89cffb00005c13d0800a852e84300b9e00f803de80240f9a90240f9"
    "1f0109eb22020054e91340b90a830091090100b9890a40f98002c03d090d00f90081803c9ffe00a99f0200f9490940f9"
    "4001c03d0ae10091091900f90009803dea0200f908000014e1430091e00313aa0c040094e863403968000036e01740f9"
    "45a73894c81640f9a9835ff81f0109ebe1000054f44f48a9f65747a9f85f46a9fd7b45a9ff430291c0035fd6"
)
FILL_DONE_W1 = 0xfedb38               # fill_done: v1 mov w1, #1; v2 bl league
CAVE_V2 = (CAVE_V1[:FILL_DONE_W1 - CAVE] + struct.pack("<I", 0x97FFFBDC)
           + CAVE_V1[FILL_DONE_W1 - CAVE + 4:])
assert CAVE_V1[FILL_DONE_W1 - CAVE:FILL_DONE_W1 - CAVE + 4] == struct.pack("<I", 0x52800021)
LOAD_V2 = bytes.fromhex("fd7bbfa9fd030091a8ef0194603a41f908a453a9fd7bc1a81f0109eba1000054"
                        "e1a3ff9021482491e20314aa9fef0114c0035fd6")
LOAD_DEVELIFIED = bytes.fromhex("0009803dea0200f908000014e1430091e00313aaa1050094e863403968000036"
                                "e01740f9daa83894f84300911423009101a5ff90")
LEAGUE_V2 = bytes.fromhex("01a841b9290400513f0900714900005421008052c0035fd6")
LEAGUE_DEVELIFIED = bytes.fromhex("f843009114230091a1a1ff908004030f2800805221b00c91")
STUB_V3 = bytes.fromhex("612200545fb7ea17")             # b.ne tap_names; b 0xa9b578
STUB_DEVELIFIED = bytes.fromhex("8004030f28008052")
TAP_NAMES = 0xfedc44
UNLOCK_CALL = 0xfeda08                # fill: v1-v3 bl SHOW, v4 bl unlock
CAVE_V4 = CAVE_V2[:UNLOCK_CALL - CAVE] + struct.pack("<I", 0x94058F67) + CAVE_V2[UNLOCK_CALL - CAVE + 4:]
assert CAVE_V2[UNLOCK_CALL - CAVE:UNLOCK_CALL - CAVE + 4] == struct.pack("<I", 0x9401FDFD)
UNLOCK_V4 = bytes.fromhex(
    "ff8304d1e07b00a9e11300b9936efc97e11340b9c1050034888240b9c906005129711d530825c91a081d0012e81700b9"
    "40050010a8000034c00500701f05007140000054200700303764fd97ed0300aae0830091ee4304911f000eeba2020054"
    "a9154038690200343f6d01716000005409140038f9ffff17af014039a9154038890100343f750171a1ffff54ffb90171"
    "81000054e11740b9ef70fa97efffff17a90880522901164b09140038ebffff171f00003921050010e203162acc70fa97"
    "bd70fa97e1830091d470fa97e07b40a9ff830491c0035fd647414d45544558545f4f4d505f4c45414755455f4c4f434b"
    "45440047414d45544558545f4f4d505f4c45414755455f554e4c4f434b5f524551554952454d454e545f4d4553534147"
    "455f53494e474c450047414d45544558545f4f4d505f4c45414755455f554e4c4f434b5f524551554952454d454e545f"
    "4d455353414745004c45414755455f554e4c4f434b5f544558545f2300000000"
)
UNLOCK_DEVELIFIED = bytes.fromhex(
    "ef3bb66ded33016deb2b026de923036dfd7b04a9fc6f05a9fa6706a9f85f07a9f65708a9f44f09a9ff430ed1cb91ffd0"
    "cc91ffb0cf91ffd0d091ffb0b191fff0c291ff907a3dc23dc391fff0c591ffb0c691ff90a791fff0d391ffb0d491ffb0"
    "d591ffb0983dc23dfb25c13d1d26c13d366ec13d49c0c23db691fff0b891fff0da91ffd0dd91ffb07e5cc13db7dcc23d"
    "d1c4c23df424c23d7fa6c13d872ac13db2a2c03dd5c2c03d102bc23d4fcbc33da543c23dc891ffb05a93804fc991ff90"
    "b791fff0d991ffb0dc91ffb0de91ffd01cf9c33da891fff0fae3803d1a93804f7893804fbb93804fdd92804f3691804f"
    "2a91c13dc991ffb0e472c13d28abc13d83ffc33dc603c03d02d1c33df6631badd693804ffe92804f3792804f9192804f"
    "f493804fff90804f4792804fc891ff9021a5c03de75f1aada792804f1592804ff091804faf90804f05f9c33d9290804f"
    "0491804f6890804fc390804f4290804fe28f18ad2290804fa190804fcc91ffd0"
)
assert len(UNLOCK_V4) == len(UNLOCK_DEVELIFIED) and UNLOCK + len(UNLOCK_V4) <= UNLOCK_CAVE_END
CARNAME_CALL = 0xfed924               # fill: v1-v4 bl CARNAME, v5 bl carname_text
CAVE_V5 = CAVE_V4[:CARNAME_CALL - CAVE] + struct.pack("<I", 0x94058FFC) + CAVE_V4[CARNAME_CALL - CAVE + 4:]
assert CAVE_V4[CARNAME_CALL - CAVE:CARNAME_CALL - CAVE + 4] == struct.pack("<I", 0x97F1E4BB)
CARTEXT_V5 = bytes.fromhex("fe0f1ff8be54ec9708004039090400910a0840f91f0100724011899afe0741f8c0035fd6")
CARTEXT_DEVELIFIED = bytes.fromhex("e18b17ad8105c03dcc91ff908231c03dcc91ffb08345c23dcc91fff0e4cf803d8469c03d")
assert UNLOCK + len(UNLOCK_V4) == CARTEXT and len(CARTEXT_V5) == len(CARTEXT_DEVELIFIED) == 36
assert len(LOAD_V2) == len(LOAD_DEVELIFIED) == 52 and len(LEAGUE_V2) == len(LEAGUE_DEVELIFIED) == 24
# v6: fill shows labels 1-4 and asks rowtext for their text
COUNT4 = 0xfed8e8                     # asr x25, x25, #3 -> mov x25, #4
ROW_CALL = 0xfed914                   # the five words of the car-name call
CAVE_V6 = bytearray(CAVE_V5)
CAVE_V6[COUNT4 - CAVE:COUNT4 - CAVE + 4] = struct.pack("<I", 0xD2800099)
CAVE_V6[ROW_CALL - CAVE:ROW_CALL - CAVE + 20] = struct.pack("<5I", 0xAA1403E0, 0x2A1603E1, 0x2A1A03E2,
                                                             0x910303A3, 0x94059005)
CAVE_V6 = bytes(CAVE_V6)
assert CAVE_V5[COUNT4 - CAVE:COUNT4 - CAVE + 4] == struct.pack("<I", 0x9343FF39)
assert CAVE_V5[ROW_CALL - CAVE + 16:ROW_CALL - CAVE + 20] == struct.pack("<I", 0x94058FFC)
ROWTEXT_V6 = bytes.fromhex(
    "fe0f1ff87f0000395f0400712104005408a00491090140390a0500912bfd41d30c0940f90d0540f93f0100728a118a9a"
    "ab118b9a4b010b8b21040051010100345f010bebe2050054491540383ff1017181ffff5421040051f9ffff17ee0303aa"
    "6fbc00915f010beb02010054df010febc2000054491540383ff1017160000054c9150038f8ffff17df0100391d000014"
    "490800513f09007148030054280400511f090071e80200540805080b0801090be9020010284968380168683821020034"
    "e30700f9e0700090002443f9000040f9e7440b94e30740f9400100b408e00d91090140390a0500910b0940f93f010072"
    "60118a9aa763fd97fe0741f8c0035fd6e00303aafe0741f8c0035fd683878b88898a848586000000")
ROWTEXT_DEVELIFIED = bytes.fromhex(
    "2590804f4190804fcd91ffd0e19716ad6190804fce91ff90abb5c13dcd91ff90e1b3803d8190804fcd89c33dce91ffd0"
    "cf91ffb0e1ab803da135c03dd091ffd0c2b9c13de32dc13d0442c23d2190804fe1af803d4590804f6190804fc191ff90"
    "d191ff90e11714ad8190804f2e94c13da191fff0c291ffb0e19b803d218ec33dc391ff9022d4c33d43acc13d6498c13d"
    "2190804fc491ffd0e19f803d4590804f6190804f99c4c33dc491ffd0e11712ad8190804fc591ffd0a691fff0e18b803d"
    "81d0c23dc791fff0a228c13dc3d8c33de40cc23d2190804fe18f803d4590804f6190804fd391ff90e11710ad8190804f"
    "b491fff0b591fff0e17b803d6136c23dd691ffb0822ec23da322c33dc4b2c13d2190804fe17f803d")
assert CARTEXT + 36 == ROWTEXT and len(ROWTEXT_V6) == len(ROWTEXT_DEVELIFIED) == 280
assert ROWTEXT + len(ROWTEXT_V6) <= UNLOCK_CAVE_END
# v7: the ROOMS tab (load_tab at 0xa9a5c4, rooms_tap at 0xa9b5c4, open_rooms; URL slot after them)
ROOMS_V7 = bytes.fromhex(
    "fd7bbea9fd030091e20b00f921050010035ffc9768a653a91f0109ebc1000054e00313aae195ff9021c41791e20b40f9"
    "fb5efc97fd7bc2a8c0035fd641000054ce26e517c9239e5269aaac721f01096b61000054030000946527e5176670fa17"
    "ff0301d1fd7b03a9fdc30091a00300104c183394281080d24a030010e80300a9ea0b00f9280280d2a90080d24a020030"
    "e8a701a9ea1700f9e0030091e163009109ac2d94fd7b43a9ff030191c0035fd66f6e6c696e655f6d756c7469706c6179"
    "65722f5052525f4f4d50546f704261722e786d6c00524f4f4d5300001f2003d5")
ROOMS_DEVELIFIED = bytes.fromhex(
    "4590804f6190804fd791ffb0e1170ead8190804fd891ffd0d991ffb0e16b803de166c33dda91ff900247c23d23e7c23d"
    "443bc23d2190804fdb91ffb0e16f803d4590804f6190804f73e3c23ddb91fff0e1170cad8190804fdc91ffd0e15b803d"
    "6163c13dcb91fff082d7c23d6365c13d2190804fe15f803d4190804fdd91ff90be91fff0e157803d6190804fe147803d"
    "a13bc03dc24fc03dca91ffd0c991ffd04c21c13daa91fff02309c03d2590804f4690804fe2875bad4475c13dc891ffd0"
    "7890804f23b8a16e42b8a16e9790804f042dc13de28f1bade3dbc03d8c91804fad91804fce91804f81b9a16e9c93804f"
    "4a91804f6b91804f3993804f7392804f8090804fe19707ada4b9a16e65b8a16ec3b9a16ee39306ade4d7c03d62b9a16e"
    "e29b00adc6bba16e84b8a16ee4971aade5d3c03d6bbaa16e63bba16e9bbaa16ea1b8a16ee5bba16ee59b05ade6cfc03d"
    "25baa16e5fbaa16ef1abc03dc6b8a16e")
assert ROWTEXT + 280 == ROOMS and ROOMS + len(ROOMS_V7) == ROOMS_URL_AT
assert len(ROOMS_DEVELIFIED) == ROOMS_URL_AT + ROOMS_URL_SIZE - ROOMS <= UNLOCK_CAVE_END - ROOMS
# v8: rooms_tap calls open_rooms_login instead of open_rooms (one word of v7's code)
ROOMS_V8 = bytearray(ROOMS_V7)
assert ROOMS_V8[OPEN_CALL - ROOMS:OPEN_CALL - ROOMS + 4] == struct.pack("<I", 0x94000003)   # bl open_rooms
ROOMS_V8[OPEN_CALL - ROOMS:OPEN_CALL - ROOMS + 4] = struct.pack(
    "<I", 0x94000000 | ((ROOMS_LOGIN - OPEN_CALL) >> 2))
ROOMS_V8 = bytes(ROOMS_V8)
# v9: rooms_tap calls rooms_show and its last word goes to join_tap (two words of v8's code)
ROOMS_V9 = bytearray(ROOMS_V8)
assert ROOMS_V9[NAMES_JUMP - ROOMS:NAMES_JUMP - ROOMS + 4] == struct.pack(
    "<I", 0x14000000 | (((TAP_NAMES - NAMES_JUMP) >> 2) & 0x3FFFFFF))          # b TAP_NAMES
ROOMS_V9[SHOW_CALL - ROOMS:SHOW_CALL - ROOMS + 4] = struct.pack(
    "<I", 0x94000000 | (((PANEL_SYMS["rooms_show"] - SHOW_CALL) >> 2) & 0x3FFFFFF))
ROOMS_V9[NAMES_JUMP - ROOMS:NAMES_JUMP - ROOMS + 4] = struct.pack(
    "<I", 0x14000000 | (((PANEL_SYMS["join_tap"] - NAMES_JUMP) >> 2) & 0x3FFFFFF))
ROOMS_V9 = bytes(ROOMS_V9)
ROOMS_LOGIN_V8 = bytes.fromhex(      # tools/asm/rr3_omp_leaguecard_rooms_login.s, linked at 0x1151bb0
    "fd7bbfa9fd03009134c81094e070009000e842f9000040f9e00000b4080040f9081940f900013fd6600000b4"
    "0804443968000035fd7bc1a8b2ffff17fd7bc1a8c0035fd6")
ROOMS_LOGIN_DEVELIFIED = bytes.fromhex(
    "e68719ada1baa16ee6b8a16ee7b9a16ee753803d07b9a16ee78704ad07baa16ef0bfc03df29bc03d33baa16ef47bc03d"
    "15baa16ef0c3c03d52baa16ec4baa16e96baa16e")
assert ROOMS_URL_AT + ROOMS_URL_SIZE == ROOMS_LOGIN and len(ROOMS_LOGIN_V8) == len(ROOMS_LOGIN_DEVELIFIED) == 68
assert ROOMS_LOGIN + len(ROOMS_LOGIN_V8) <= 0x1151cf0           # gearbox's cave starts there
PANEL_V9 = bytes.fromhex(
    "fd7bbfa9fd030091fba63894080011911f7d00a9fd7bc1a8c0035fd6fd7bbea9fd030091f50b00f900488052f2a63894"
    "f50300aa017c0090219c46f919320394e00315aac121001062020991b5ed0194603641f9e10315aa02008012ef310394"
    "e00315aa0100805292fc0194a8a653a91f0109eb60010054752202f9680240f9081540f9e00313aac1239e5261aaac72"
    "e2031f2ae3031f2a00013fd6602602f9f50b40f9fd7bc2a8603a41f9c0035fd6fd7bbfa9fd030091602242f901008052"
    "7cfc0194602642f9600000b421008052573e0394fd7bc1a8c0035fd6fd7bbfa9fd030091f3ffff97e00313aafd7bc1a8"
    "c0035fd6efffff97feb5ea17682242f9480000b5d88e0514fd7bbfa9fd03009168008052686202b9603a41f901008052"
    "64fc0194603e41f90100805261fc0194602242f9210080525efc0194604e41f9600000b421008052393e0394605241f9"
    "600000b421008052353e0394602642f9600000b401008052313e0394601242f9600000b421008052c41cfe970b000094"
    "fd7bc1a8c0035fd6fd7bbea9fd030091e4fdff97e00b00f904000094e00b40f9fd7bc2a8c0035fd6fd7bb0a9fd030091"
    "f45701a9f65f02a9f81b00f9752242f9550700b4741242f91600805217008052e00314aac1761e53210c0011a2030391"
    "0307805236000094f803002aa1150010c206001194feff9785feff971f030071e1079f1a2bfc019418040034f7060011"
    "c1140070c20600118bfeff977cfeff97a103039193feff97e00314aac1761e5321100011a20303910307805220000094"
    "a1130070c20600117ffeff9770feff97a103039187feff97e00314aac1761e5321140011a20303910307805214000094"
    "81120070c206001173feff9764feff97a10303917bfeff97d6060011df16007103faff54e11100505dfeff97ff020071"
    "e1179f1a03fc0194f81b40f9f65f42a9f45741a9fd7bd0a8c0035fd65f000039400400b408a00491090140390a050091"
    "2bfd41d30c0940f90d0540f93f0100728a118a9aab118b9a4b010b8b010100345f010beba2020054491540383ff10171"
    "81ffff5421040051f9ffff17ec0302aa4d40238bad0500d15f010beb020100549f010debc2000054491540383ff10171"
    "6000005489150038f8ffff179f010039800102cbc0035fd6000080d2c0035fd6a92c9e5269aaac720a01094b5f150071"
    "a0080054a8ccff54fd7baaa9fd030091f4ab00f9f4030a2a601242f981761e5321180011e243009103108052ccffff97"
    "c00600b4601242f981761e5321100011e243049103078052c5ffff97601242f981761e53210c0011e243029103078052"
    "bfffff97ec4302918c01008ba00000b509048052891500389f01003920000014e94304910e0080d22a0140398a010034"
    "5f810071010100542b0540397fb50071a10000542b0940397f810071410000542e0d009129050091f4ffff170e0200b4"
    "ca014039ca010034af050050ed3f0491ea154038aa0000350e0100b4ef030eaa0e0080d2fbffff179f010deb62000054"
    "8a150038f7ffff179f010039e0430291e1430091072afe97f4ab40f9fd7bd6a820b5ea17fc8d05941eb5ea176f6e6c69"
    "6e655f6d756c7469706c617965722f5052525f4f4d50526f6f6d732e786d6c00524f4f4d5f524f575f2300524f4f4d5f"
    "4e414d455f2300524f4f4d5f494e464f5f2300524f4f4d5f504c41594552535f2300524f4f4d535f454d50545900202d"
    "20000000")
PANEL_DEVELIFIED = bytes.fromhex(
    "ff0302d1e82300fdfdfb04a9f72f00f9f65706a9f44f07a9fd23019156d03bd5c81640f9f7030091f5220091a19effd0"
    "f30300aa140007918004030f4900805221480391e00315aaa8031ff8ffff00a9ff0f00f9e01300fdffff02a9e90300b9"
    "30b017944006010fe01300fd68a65ca91f0109eb22020054e90340b9ea820091090100b9a90a40f9a002c03d090d00f9"
    "0081803cbffe00a9bf0200f9490940f94001c03d0ae10091091900f90009803d6ae600f908000014e1030091e00314aa"
    "94030094e823403968000036e00f40f9cda63894f7030091f5220091419dffb08004030f4800805221b43491e00315aa"
    "ffff00a9ff0f00f9ffff02a9e01300fde80300b907b0179468a5ffd0004542fde01300fd68a65ca91f0109eb22020054"
    "e90340b9ea820091090100b9a90a40f9a002c03d090d00f90081803cbffe00a9bf0200f9490940f94001c03d0ae10091"
    "091900f90009803d6ae600f908000014e1030091e00314aa6a030094e823403968000036e00f40f9a3a63894f7030091"
    "f522009121a5fff08004030f4800805221d83391e00315aaffff00a9ff0f00f9ffff02a9e01300fde80300b9ddaf1794"
    "6005020fe01300fd68a65ca91f0109eb22020054e90340b9ea820091090100b9a90a40f9a002c03d090d00f90081803c"
    "bffe00a9bf0200f9490940f94001c03d0ae10091091900f90009803d6ae600f908000014e1030091e00314aa41030094"
    "e823403968000036e00f40f97aa63894f7030091f522009101a1ffb08004030f4800805221ec3391e00315aaffff00a9"
    "ff0f00f9ffff02a9e01300fde80300b9b4af179468a5ffd000c140fde01300fd68a65ca91f0109eb22020054e90340b9"
    "ea820091090100b9a90a40f9a002c03d090d00f90081803cbffe00a9bf0200f9490940f94001c03d0ae10091091900f9"
    "0009803d6ae600f908000014e1030091e00314aa17030094e823403968000036e00f40f950a63894f7030091f5220091"
    "21a4ffd08004030f4800805221641491e00315aaffff00a9ff0f00f9ffff02a9e01300fde80300b98aaf179468a5ffb0"
    "00e543fde01300fd68a65ca91f0109eb22020054e90340b9ea820091090100b9a90a40f9a002c03d090d00f90081803c"
    "bffe00a9bf0200f9490940f94001c03d0ae10091091900f90009803d6ae600f908000014e1030091e00314aaed020094"
    "e823403968000036e00f40f926a63894f7030091f5220091c1a0ffb08004030f4800805221e40f91e00315aaffff00a9"
    "ff0f00f9ffff02a9e01300fde80300b960af17944007020fe01300fd68a65ca91f0109eb22020054e90340b9ea820091"
    "090100b9a90a40f9a002c03d090d00f90081803cbffe00a9bf0200f9490940f94001c03d0ae10091091900f90009803d"
    "6ae600f908000014e1030091e00314aac4020094e823403968000036e00f40f9fda53894f7030091f5220091419dffb0"
    "8004030f4800805221fc3491e00315aaffff00a9ff0f00f9ffff02a9e01300fde80300b937af179468a5ffb000b144fd"
    "e01300fd68a65ca91f0109eb22020054e90340b9ea820091090100b9a90a40f9a002c03d090d00f90081803cbffe00a9"
    "bf0200f9490940f94001c03d0ae10091091900f90009803d6ae600f908000014e1030091e00314aa9a020094e8234039"
    "68000036e00f40f9d3a53894f7030091f5220091019dffb08804030f4800805221a80c91e00315aaffff00a9ff0f00f9"
    "ffff02a9")
assert len(PANEL_V9) == len(PANEL_DEVELIFIED) and PANEL + len(PANEL_V9) <= PANEL_CAVE_END


def url_slot(url):
    """The 128 bytes of the URL slot for a URL, checked by rr3_url_slot.check_url
    (#1372: http(s), a host, printable ASCII, 1..127 characters; ValueError)."""
    return U.slot(U.check_url(url, ROOMS_URL_SIZE - 1, "--rooms-url"), ROOMS_URL_SIZE)


def url_of(d):
    """The URL in a v7 lib's slot, or None when the slot isn't one."""
    slot = bytes(d[ROOMS_URL_AT:ROOMS_URL_AT + ROOMS_URL_SIZE])
    url = slot.split(b"\0")[0].decode("latin-1")
    try:
        return url if url_slot(url) == slot else None
    except ValueError:
        return None


CAVE_END = CAVE + len(CAVE_V1)        # 0xfede68
assert len(CAVE_V1) == len(CAVE_DEVELIFIED) == CAVE_END - CAVE
assert CAVE_V1[LAYOUT - CAVE:LAYOUT - CAVE + len(LAYOUT_NAME) + 1] == LAYOUT_NAME + b"\0"


def image(version, url=ROOMS_URL):
    """[(address, bytes)] for develified (0) or a version (1-9); url: v7-v9's Rooms page."""
    v2 = version >= 2
    rooms = ((ROOMS_V9 if version >= 9 else ROOMS_V8 if version >= 8 else ROOMS_V7) + url_slot(url)) \
        if version >= 7 else ROOMS_DEVELIFIED
    return ([(a, struct.pack("<I", words[version])) for a, *words in SITES]
            + [(CAVE, (CAVE_DEVELIFIED, CAVE_V1, CAVE_V2, CAVE_V2, CAVE_V4, CAVE_V5, CAVE_V6, CAVE_V6, CAVE_V6,
                      CAVE_V6)[version]),
               (UNLOCK, UNLOCK_V4 if version >= 4 else UNLOCK_DEVELIFIED),
               (CARTEXT, CARTEXT_V5 if version >= 5 else CARTEXT_DEVELIFIED),
               (ROWTEXT, ROWTEXT_V6 if version >= 6 else ROWTEXT_DEVELIFIED),
               (LOAD_CARD, LOAD_V2 if v2 else LOAD_DEVELIFIED),
               (LEAGUE, LEAGUE_V2 if v2 else LEAGUE_DEVELIFIED),
               (STUB, STUB_V3 if version >= 3 else STUB_DEVELIFIED),
               (ROOMS, rooms),
               (ROOMS_LOGIN, ROOMS_LOGIN_V8 if version >= 8 else ROOMS_LOGIN_DEVELIFIED),
               (PANEL, PANEL_V9 if version >= 9 else PANEL_DEVELIFIED)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def version_of(d):
    """0 develified, 1-9 patched, None unrecognised (v7-v9: with any usable URL)."""
    url = url_of(d) or ROOMS_URL
    for v in (0,) + VERSIONS:
        if all(bytes(d[a:a + len(b)]) == b for a, b in image(v, url)):
            return v
    return None


def has_login_rooms(d):
    """True when rr3_prr_login.py v5 (or later) is in the lib (its contents())."""
    import rr3_prr_login as login
    c = login.contents(d)
    c = c.split()[0] if c else c                            # without ' url=BASE' (#1358)
    return bool(c) and c.startswith("prr-login@v") and int(c.split("@v")[1]) >= 5


def write(d, version, url=ROOMS_URL):
    for a, b in image(version, url):
        d[a:a + len(b)] = b


def state(d):
    v = version_of(d)
    v7 = (f"patched v7 (v6, and a ROOMS tab on the OMP screen, layout PRR_OMPTopBar, that opens "
          f"{url_of(d)} in the game's browser; today's two tabs without it)") if v == 7 else None
    v8 = (f"patched v8 (v7, and the ROOMS tab opens the site logged in through prr-login@v5's "
          f"login_rooms, else {url_of(d)}; today's two tabs without PRR_OMPTopBar)") if v == 8 else None
    v9 = (f"patched v9 (v8, and the ROOMS tab shows the room list PRR_OMPRooms from 10536 field 18, JOIN -> "
          f"EA's invite popup; without the layout the site as v8: login_rooms, else {url_of(d)})") if v == 9 else None
    return {9: v9, 8: v8, 7: v7,
            0: "develified (today's OMP card)",
            1: "patched v1 (EA's 2018 C / B / A league card, layout PRR_OMPLeagueCard; "
               "crashes without the layout)",
            2: "patched v2 (EA's 2018 C / B / A league card, layout PRR_OMPLeagueCard; "
               "today's card in the player's league without it; EA's buttons don't react)",
            3: "patched v3 (EA's 2018 C / B / A league card, layout PRR_OMPLeagueCard; "
               "today's card in the player's league without it)",
            4: "patched v4 (EA's 2018 C / B / A league card, layout PRR_OMPLeagueCard; "
               "today's card in the player's league without it; races left on locked rows; "
               "car names show their std::string header)",
            5: "patched v5 (EA's 2018 C / B / A league card, layout PRR_OMPLeagueCard; "
               "today's card in the player's league without it; races left on locked rows)",
            6: "patched v6 (EA's 2018 C / B / A league card, layout PRR_OMPLeagueCard; "
               "today's card in the player's league without it; races left on locked rows; "
               "league titles and tracks instead of cars; no sponsorship from 10536 field 18)"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    return {0: "", 1: "omp-leaguecard@v1", 2: "omp-leaguecard@v2", 3: "omp-leaguecard@v3",
            4: "omp-leaguecard@v4", 5: "omp-leaguecard@v5", 6: "omp-leaguecard@v6",
            7: "omp-leaguecard@v7", 8: "omp-leaguecard@v8", 9: "omp-leaguecard@v9"}.get(version_of(d))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--version", type=int, choices=VERSIONS, default=VERSION,
                   help=f"write this version (default {VERSION}; 1 = b59-alpha's v1, 2 and 3 = b60-alpha's, "
                        "4 = b61's, 5 = Tom's v5 test build, 6 = the testers' set before v7, "
                        "7 = v8 without the login (public Rooms page), 8 = b62's (ROOMS opens the site), for testing)")
    p.add_argument("--rooms-url", default=ROOMS_URL,
                   help=f"v7-v9: the page the ROOMS tab opens (v8, v9: when the login can't; default {ROOMS_URL}; at most "
                        f"{ROOMS_URL_SIZE - 1} characters)")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("unexpected bytes at the sites (0xa9aeb4..0xa9cac8) or the caves (0xfed86c, 0xfed7c4, "
                 "0xfecaa8, 0xfed7f8, 0x11517a4, 0xfedf4c, 0xf7f650, 0xa9a5c4, 0xa99d94): "
                 "not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    try:
        url_slot(a.rooms_url)
    except ValueError as e:
        sys.exit(str(e))
    if not a.restore and a.version >= 8 and not has_login_rooms(d):
        sys.exit(f"v{a.version} calls rr3_prr_login.py v5's login_rooms (0x1583c88), which this lib doesn't have: "
                 "rr3_prr_login.py patch IN OUT (v5) first, or --version 7")
    write(d, 0 if a.restore else a.version, a.rooms_url)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
