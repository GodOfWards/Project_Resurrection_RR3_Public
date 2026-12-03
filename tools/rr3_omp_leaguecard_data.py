#!/usr/bin/env python3
"""Build the game data for the 2018-style OMP league card (issue #961
stage 2): EA's C / B / A card layout as our own file, and EA's 2018 OMP
atlas. Guide: docs/omp-league-card.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Inputs (in the repo, game/gui/omp-2018/, see its README):
  - EA's 2018 card OnlineMultiplayerMainMenuCard (decrypted, from the
    14.0.1 game data on Tom's phone);
  - today's card OnlineMultiplayerLandingCardActive (decrypted), for the
    ids its fill code looks up;
  - EA's 2018 OMP atlas (RR3 v6.2.0 game data), 960x640.

Output, in the folder layout of rr3_cc_server.py --asset-update DIR
(paths are the game's paths under files/.depot/):
  gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui
      EA's card, encrypted like every .gui (tools/rr3_nct.py). The lib
      patch for stage 2 loads it as "online_multiplayer/PRR_OMPLeagueCard.xml"
      in place of today's card; a build without that patch never reads it.
  gui_assets/960x640/online_multiplayer/sprites.android.atlas
  gui_assets/960x640/online_multiplayer/sprites_0.rgb.pvr.z
      EA's 2018 OMP atlas (38 images, a superset of today's 19, same
      names), replacing today's. The texture is copied unchanged; the
      index gets ver="0" on each image, as today's has.

Changes to EA's card (v1):
  - car names: the 18 GuiCarLabel elements (LEAGUE_CAR_NAME_n_m) become
    GuiLabel elements (14.0.1's card writes car names as label text);
    EuroFont, white, right-aligned (anchor 2), best fit; EA's positions
    and nesting kept;
  - LBL_CURR_ELO and LBL_CURR_REWARD take the ids of today's
    CURRENT_RATING_LABEL and CURRENT_REWARD_LABEL, so 14.0.1's own fill
    code (0xa9c7b0) writes the rating and the reward into them;
  - header = timer + rating and reward (Tom 2026-11-19), not the prizes:
    FRAME_HEADER_PRIZE removed; in FRAME_HEADER_GOLD_ONLY the titles
    GAMETEXT_OMP_CURRENT_RATING and GAMETEXT_REWARD_CAPS (today's card's
    keys) and a Gold icon are added (ids 1700000001..3) and EA's two value
    labels move under them;
  - "Xd XXh XXm" emptied (the lib fills the timer); the lock texts
    "FINISH X MORE RACES IN ..." become GAMETEXT_OMP_LEAGUE_LOCKED;
  - removed: the tutorial callouts (CALLOUT_*), which 6.3 showed and hid
    in code, and the embedded leaderboard frame FRAME_LEADERBOARD
    (14.0.1 has its own leaderboard tab).
  - today's whole card (14.0.1's OnlineMultiplayerLandingCardActive),
    with its ids, is added inside a zero-size clip PRR_TODAY_CARD_HIDDEN,
    minus its rating and reward labels: 14.0.1's own fill code finds every
    element it looks up and draws nothing (some of its calls have no null
    check, so a missing label would crash).
Everything else is EA's: header title and timer, the three rows (C, B, A
from the top), lock frames and the footer.

v2 (default; first in-game test, b60-alpha on Tom's A32, 2026-11-20): v1 was
EA's 740x480 card in today's 740x385 slot; it covered today's ONLINE EVENT /
LEADERBOARD tabs (which kept their touches), the car names were clipped and
CURRENT RATING / REWARD stayed empty. v2, on top of v1:
  - the card is today's size: root 740x385, screen_scaled, as today's card;
  - today's tabs stay above the card (Tom: keep today's tabs), so EA's
    footer (EVENT SELECT / LEADERBOARD) and the black "ONLINE MULTIPLAYER"
    bar (drawn above the header) are removed; the header takes the top
    15 %, the three rows the rest;
  - car names: each row's LEAGUE_CAR_NAME_n_1 chain moves from the row's
    photo (LEAGUE_IMAGE_n, which scales itself to fill, wider than its clip,
    so right-aligned names ended past the visible edge) to the row's clip
    rect, after the photo;
  - today's RATING_PENDING and RATING_SYNCING panels move from the hidden
    copy into the header, over the rating and reward values: 14.0.1's draw
    0xa9c7b0 writes the values only when it would show today's rating, and
    shows these panels (by id) otherwise.

v3 (default; Tom 2026-11-20 after the b60 test with v2, option a: keep
today's tabs), on top of v2:
  - rows swapped: A on top, B, C at the bottom (the lib fills them by name);
  - car names: the six labels of a row are no longer nested; two columns of
    three in the row's clip rect, left-aligned (anchor 4), max_pt 20, with
    gaps between lines and a right margin (v2 kept EA's six stacked
    right-aligned lines, which overlapped and touched the colour bar);
  - today's TRACK_INFORMATION (current track, its variant, the time to the
    next track, the next track and its variant; 14.0.1 fills them by id)
    moves from the hidden copy to a strip at the bottom of the card, two
    lines (its AutoLayout and white bar dropped); the header takes the top
    13 %, the rows 76 %, the strip 11 %.

v4 (default; b61-stable test, 2026-11-24), on top of v3:
  - the track strip is readable: a dark band behind it (GuiFillRect
    PRR_TRACK_BG, id 1700000020, black at alpha 0.55), its labels shrink to
    fit (bestFit, max_pt 18; today's had no bestFit and max_pt 26, so the
    names ran past their boxes and the strip), and the next-track line and
    countdown are at full opacity (today's: a 0.6);
  - today's PRE_RACE panel ("RACE NOW TO EARN GOLD!", shown by 0xa9c7b0 by
    id before the player's first race, instead of the rating and reward)
    moves from the hidden copy into the header with the rating panels; v3
    left the header empty in that state.

v5 (default; b61-stable test with v4, 2026-11-24), on top of v4: the
header's "CURRENT RATING" / "REWARD" titles, the Gold icon and the two
values move into today's RACED_CURRENT_STATS (id 1529036417 =
0x5b233e81), taken from the hidden copy and made full-size in
FRAME_HEADER_GOLD_ONLY. 14.0.1's draw 0xa9c7b0 shows that panel (by id,
0x106d1b4) only when it shows the rating, and RATING_SYNCING /
RATING_PENDING / PRE_RACE otherwise, so the header shows either the
rating and reward or one message. In v4 the titles and the icon stayed
over "RACE NOW TO EARN GOLD!". Today's other children of the panel (its
own titles, NEXT_REWARD_AT_LABEL) stay in the hidden copy.

v6 (default; Tom 2026-11-24 on the v5 build: "align from the right side of
the card, so a different text length just occupies more space towards the
left"), on top of v5:
  - car names right-aligned (anchor 6, middle-right): names 1-3 in a column
    whose boxes end at 0.97 of the row's clip rect (clear of the colour
    bar), so a longer name grows to the left; names 4-6 (groups of more
    than three cars) in a second right-aligned column further left;
  - the lock banner LEAGUE_UNLOCK_FRAME_n (rows 2, 3; "FINISH X MORE RACES
    ...") moves from the row's photo (STRETCHED_ASPECT_FILL, wider than its
    clip) into the clip rect, after the names: bottom right, under the
    names and clear of CURRENTLY RACING and the counter. In v5 it sat in
    the middle of the row, over names 2-3 and the counter's title.

v7 (default; Tom 2026-11-24 "go with 1", after the v6 test where A had six
cars and names 4-6 in v6's narrow second column shrank to unreadable over
CURRENTLY RACING): all six names in one right-aligned column, as EA's 2018
card: boxes x 0.30 .. 0.97 of the clip rect (right of the CURRENTLY RACING
title and the counter), rows at y 0.03 + 0.112 k, h 0.105, max_pt 16, above
the lock banner (0.72). A row with three cars uses the top three lines.

v8 (default; Tom 2026-11-24: each row shows its league's title and its
three tracks instead of cars, the track strip dropped; for lib
omp-leaguecard@v6, which writes LEAGUE_CAR_NAME_n_1 = the title and
n_2..4 = the tracks, and hides n_5, n_6), on top of v7:
  - today's TRACK_INFORMATION stays in the hidden copy (14.0.1 still
    fills it by id; no PRR_TRACK_BG); the header keeps 0.13 and the rows
    take the rest (0.87);
  - row labels, right-aligned (anchor 6), x 0.30 .. 0.97 of the clip
    rect as v7: label 1 (the title) y 0.02, h 0.24, max_pt 20; labels 2-4
    (the tracks) y 0.27 / 0.42 / 0.57, h 0.15, max_pt 15, the same in
    every row; labels 5, 6 zero-size at 0.72 (never shown by v6); all
    above the lock banner (0.72).
With lib v5 (cars), the first car would show in the title line and cars
5-6 not at all: use v8 only with lib v6.

v9 (default; Tom 2026-11-25 on v8: "one thing missing is the friend
invite button ... on the top right area, since there's space there"), on
top of v8: today's INVITE_FRIEND (its id, its INVITE_FRIEND_BUTTON with
"INVITE" / "UP TO 7 FRIENDS") moves from the hidden copy into
FRAME_HEADER, at its right end: x 0.81, y 0.08, w 0.18, h 0.84 of the
header (today's card: x 0.81, w 0.17 of the card, its top right; the
header's timer ends at 0.25 and its rating items at 0.72). The tap needs
no lib change: the card's tap handler sends the button's id
(0x5c527279) to 14.0.1's own invite code (0xa9b5c8), as today
(omp-leaguecard v1+).

v10 (Tom 2026-11-26, issue #1109 C-tab, for lib omp-leaguecard@v7):
the v9 card unchanged, plus a new file
gui/processed/online_multiplayer/PRR_OMPTopBar.gui: EA's tab bar
(14.0.1's online_multiplayer/OnlineMultiplayerTopBarButton) with three tabs,
each a third of the width:
  - ONLINE EVENT (MAIN_BTN) on the left, as EA's (tab_but_*_lhs);
  - LEADERBOARD (LEADERBOARD_BTN) in the middle, with EA's 2018
    bot_tab_but_dwn_copy (OFF) / bot_tab_but_up (DOWN, DISABLED), which
    are in the 2018 atlas this tool ships;
  - ROOMS on the right (tab_but_*_rhs): button PRR_ROOMS_BTN, id 1700000030
    (lib v7 opens the Rooms page for it), ids 1700000031..39 for its parts,
    label GAMETEXT_ROOM ("ROOM" in English: the game has no "ROOMS" key; Tom
    2026-11-25: reuse an existing key), no icon;
  - CONTENT_FRAME and the root as EA's.
EA's own file is untouched, so a lib without v7 keeps today's two tabs.
`check` also checks the three tabs in the file on disk (ids, order, thirds,
images, label, CONTENT_FRAME as EA's).

v12 (default; Tom 2026-11-27, issue #1109 D1, for lib omp-leaguecard@v9;
analysis/custom-rooms.md section 9): v11 unchanged, plus a new file
gui/processed/online_multiplayer/PRR_OMPRooms.gui, the ROOMS tab's panel
(lib v9 loads it into CONTENT_FRAME next to the card and the leaderboard;
without it the ROOMS tab opens the site, as v8):
  - root 740x385, screen_scaled (the leaderboard panel's size), with the
    leaderboard panel's background (EA's OnlineMultiplayerBackground external
    and its two gradients, our ids);
  - five rows ROOM_ROW_1..5 (top to bottom), each a dark band (GuiFillRect,
    black, alpha 0.55) with ROOM_NAME_n (left, white, max_pt 20),
    ROOM_INFO_n under it (left, grey, max_pt 15), ROOM_PLAYERS_n (centred,
    white, max_pt 20) and the button ROOM_JOIN_n, id 1700000100 + n, label
    GAMETEXT_JOIN ("JOIN"), in the style of today's INVITE button;
  - ROOMS_EMPTY, the literal "No open rooms" (lib v9 shows it when no row
    is shown), and the button ROOMS_SITE, id 1700000106, literal "OPEN
    SITE" (lib v9: the Rooms page in the game's browser, logged in);
  - every other element has an id from 1700000110 (no clash with EA's,
    today's or our other layouts; the card finds elements by id in its
    whole tree, CONTENT_FRAME included).
The lib fills the labels from 10536 field 18 (CC --omp-rooms-build).
`check` also checks the panel on disk (ids, names, the five rows, JOIN and
OPEN SITE).

v11 (default; Tom 2026-11-27, issue #1109: "ROOMS", not "ROOM"): v10 with
the ROOMS tab's label text the literal ROOMS instead of GAMETEXT_ROOM. A
GuiLabel shows a text that is not a game text key as written (seen in game
with our loading-screen notice, analysis/splash-screen.md; the lookup
0x10aa8c8 returns a string that is not a key unchanged). The text is
English in every language. `--version 10` writes v10's file (GAMETEXT_ROOM,
"ROOM") as the fallback.

Usage:
  rr3_omp_leaguecard_data.py build OUT [--xml] [--version N]
                                    (--xml: also write the decrypted layout)
  rr3_omp_leaguecard_data.py check OUT [--version N]
"""
import argparse
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_nct  # noqa: E402

VERSION = 12
VERSIONS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)

SRC = os.path.join(HERE, "..", "game", "gui", "omp-2018")
EA_CARD = os.path.join(SRC, "phone-14.0.1", "gui-processed-decrypted", "OnlineMultiplayerMainMenuCard.xml")
TODAY_CARD = os.path.join(SRC, "phone-14.0.1", "gui-processed-decrypted", "online_multiplayer",
                          "OnlineMultiplayerLandingCardActive.xml")
ATLAS_2018 = os.path.join(SRC, "v6.2.0-2018", "assets_960x640", "online_multiplayer")
DEVELIFIED = os.path.join(HERE, "..", "game", "develified-libRealRacing3.so.gz")
EA_TOPBAR = os.path.join(SRC, "phone-14.0.1", "gui-processed-decrypted", "online_multiplayer",
                         "OnlineMultiplayerTopBarButton.xml")

CARD_NAME = "PRR_OMPLeagueCard"
OUT_CARD = os.path.join("gui", "processed", "online_multiplayer", CARD_NAME + ".gui")
OUT_ATLAS = os.path.join("gui_assets", "960x640", "online_multiplayer")
TOPBAR_NAME = "PRR_OMPTopBar"
OUT_TOPBAR = os.path.join("gui", "processed", "online_multiplayer", TOPBAR_NAME + ".gui")
ROOMS_PANEL_NAME = "PRR_OMPRooms"       # v12: lib v9 loads "online_multiplayer/PRR_OMPRooms.xml"
OUT_ROOMS = os.path.join("gui", "processed", "online_multiplayer", ROOMS_PANEL_NAME + ".gui")
EA_LEADERBOARD = os.path.join(SRC, "phone-14.0.1", "gui-processed-decrypted", "online_multiplayer",
                              "OnlineMultiplayerLandingCard_LeaderboardScreen.xml")

# EA label -> today's label whose id it takes (14.0.1's fill code finds them by id).
ID_FROM_TODAY = {"LBL_CURR_ELO": "CURRENT_RATING_LABEL", "LBL_CURR_REWARD": "CURRENT_REWARD_LABEL"}
BLANK = re.compile(r"HEADER_TIME_LEFT")
LOCKED_TEXT = re.compile(r"LEAGUE_UNLOCK_TEXT_[23]")       # -> GAMETEXT_OMP_LEAGUE_LOCKED (translated at load)
REMOVE = ("FRAME_HEADER_PRIZE", "FRAME_LEADERBOARD")       # + every CALLOUT_*
# Header (Tom 2026-11-19: rating and reward, not the prizes): titles and a Gold icon added to
# FRAME_HEADER_GOLD_ONLY around EA's two value labels, which move down. Ids 1700000001.. are
# ours (no clash with EA's or today's layouts).
HEADER_LABEL = [("font", "EuroFont"), ("colour", "omp_header_text_grey"), ("anchor", "0"),
                ("wrapped", "false"), ("forceUppercase", "true"), ("wrapMode", "WordWrap"), ("leading", "1"),
                ("scrolling", "false"), ("anchorInBox", "true"), ("bestFit", "true"),
                ("bestFitLineCount", "0"), ("bestFitResizeRect", "false"), ("measureWithLineHeight", "false"),
                ("strike_through", "false"), ("vertAlignStyle", "IncludeDescender"), ("rotation", "0"),
                ("style", "")]
HEADER_ADD = [  # (tag, type, id, id_string, attributes, x, y, w, h, width from height)
    ("GuiLabel", "11", "1700000001", "PRR_RATING_TITLE", [("text", "GAMETEXT_OMP_CURRENT_RATING")] + HEADER_LABEL,
     0.278378, 0.10, 0.20, 0.30, False),
    ("GuiLabel", "11", "1700000002", "PRR_REWARD_TITLE", [("text", "GAMETEXT_REWARD_CAPS")] + HEADER_LABEL,
     0.52, 0.10, 0.20, 0.30, False),
    ("GuiImageWithColor", "10", "1700000003", "PRR_REWARD_ICON",
     [("image", "common/icon_premium_currency.png"), ("blend_type", "Normal"), ("mode", "STRETCHED_ASPECT"),
      ("best_fit", "true"), ("best_fit_type", "Normal"), ("r", "255"), ("g", "255"), ("b", "255"), ("a", "255")],
     0.52, 0.45, 1.0, 0.45, True),
]
# Today's card, whole and with its ids, inside a zero-size clip: 14.0.1's own fill code
# (0xa9c290 car names, 0xa9bd0c, 0xa9c668, 0xa9c7b0) then finds every element it looks up
# by id, as today, and draws nothing. Needed: it passes some found labels to 0x10bd714
# (show/hide) and 0x10d5f38 (set text) without a null check (0xa9c520, 0xa9c53c), so a
# missing label would crash. Today's rating / reward labels are left out of the copy:
# EA's header labels carry those ids.
HIDDEN_ID, HIDDEN_NAME = "1700000010", "PRR_TODAY_CARD_HIDDEN"
VALUE_MOVE = {"LBL_CURR_ELO": (0.278378, 0.42, 0.20, 0.50), "LBL_CURR_REWARD": (0.56, 0.42, 0.16, 0.50)}
CAR = re.compile(r"LEAGUE_CAR_NAME_[1-3]_[1-6]")
# GuiLabel attributes for the car names, after type / id / id_string.
CAR_LABEL = [("text", ""), ("font", "EuroFont"), ("colour", "white"), ("anchor", "2"),
             ("wrapped", "false"), ("forceUppercase", "false"), ("wrapMode", "WordWrap"),
             ("leading", "1"), ("scrolling", "false"), ("anchorInBox", "true"), ("bestFit", "true"),
             ("bestFitLineCount", "0"), ("bestFitResizeRect", "false"),
             ("measureWithLineHeight", "false"), ("strike_through", "false"),
             ("vertAlignStyle", "IncludeDescender"), ("rotation", "0"), ("style", "")]


# v2: today's slot and layout.
ROOT_SIZE = ("740", "385")
HEADER_H = 0.15                         # FRAME_HEADER height; FRAME_LEAGUE takes the rest
REMOVE_V2 = ("FRAME_FOOTER",)
TITLE_BAR_ID = "1517961048"             # FRAME_HEADER's omp_header_blk.png with "ONLINE MULTIPLAYER"
RATING_PANELS = ("RATING_PENDING", "RATING_SYNCING")   # today's, shown by 0xa9c7b0 instead of the values
RATING_PANEL_RECT = (0.27, 0.40, 0.46, 0.58)           # over LBL_CURR_ELO / LBL_CURR_REWARD
# v3 (Tom 2026-11-20, option a).
HEADER_H3, STRIP_H3 = 0.13, 0.11        # header, rows = the rest, track strip at the bottom
ROW_Y = {1: 0.677419, 3: 0.0188172}     # FRAME_LEAGUE_1 (C) to the bottom, FRAME_LEAGUE_3 (A) to the top
NAME_COLS = (0.33, 0.66)                # x of the two name columns in the row's clip rect
NAME_W, NAME_H, NAME_Y = 0.31, 0.18, (0.06, 0.30, 0.54)
NAME_ATTRS = (("anchor", "4"), ("max_pt", "20"))
TRACK = "TRACK_INFORMATION"             # today's; moved from the hidden copy to the strip
TRACK_TITLE_ID = "1529037961"           # its "CURRENT TRACK" title (no id_string)
TRACK_DROP_TAGS = ("AutoLayout",)
TRACK_BAR_ID = "1543365256"             # its white_bar.png separator
TRACK_LINES = {                         # element (id_string or id) -> (x, y, w, h) in the strip
    TRACK_TITLE_ID: (0.01, 0.0, 0.17, 0.5),
    "CURRENT_TRACK_LABEL": (0.19, 0.0, 0.45, 0.5),
    "TRACK_VARIANT": (0.65, 0.0, 0.34, 0.5),
    "NEXT_TRACK_DETAILS": (0.0, 0.5, 1.0, 0.5),
    "NEW_TRACK_IN_TIME_LABEL": (0.01, 0.0, 0.17, 1.0),     # inside NEXT_TRACK_DETAILS
    "NEXT_TRACK_LABEL": (0.19, 0.0, 0.45, 1.0),
    "NEXT_TRACK_VARIANT": (0.65, 0.0, 0.34, 1.0),
}
TRACK_LABEL_ANCHOR = "4"                # middle-left
# v4: readable strip, pre-race panel in the header.
TRACK_BG_ID, TRACK_BG_NAME = "1700000020", "PRR_TRACK_BG"
TRACK_BG_ATTRS = (("r", "0"), ("g", "0"), ("b", "0"), ("alpha", "0.55"), ("additive", "false"))
TRACK_TEXT_ATTRS = (("max_pt", "18"), ("bestFit", "true"))
PRE_RACE = "PRE_RACE"                   # today's; shown by 0xa9c7b0 (id 0x5b234093) before a first race
# v5: the header's rating items follow the game's state.
RACED = "RACED_CURRENT_STATS"           # today's; shown by 0xa9c7b0 (id 0x5b233e81) only with a rating
RACED_ITEMS = ("PRR_RATING_TITLE", "PRR_REWARD_TITLE", "PRR_REWARD_ICON", "LBL_CURR_ELO", "LBL_CURR_REWARD")
# v6: names right-aligned from the card's right side; the lock banner at the bottom right.
NAME_BOXES_V6 = {1: (0.42, 0.55), 2: (0.28, 0.13)}     # column: (x, width) in the clip rect; col 1 ends at 0.97
NAME_Y_V6, NAME_H_V6, NAME_ANCHOR_V6 = (0.05, 0.26, 0.47), 0.19, "6"   # middle-right
BANNER_V6 = (0.37, 0.72, 0.60, 0.23)    # LEAGUE_UNLOCK_FRAME_n: x, y, w, h in the clip rect (ends at 0.97, 0.95)
# v7: one right-aligned column of six (Tom: option 1, EA's 2018 layout).
NAME_X_V7, NAME_W_V7 = 0.30, 0.67       # ends at 0.97
NAME_Y_V7 = tuple(round(0.03 + 0.112 * k, 3) for k in range(6))
NAME_H_V7, NAME_MAX_PT_V7 = 0.105, "16"
# v8: a title and three tracks per row (lib v6); the track strip stays hidden.
TITLE_V8, TITLE_MAX_PT_V8 = (0.30, 0.02, 0.67, 0.24), "20"
TRACK_Y_V8, TRACK_H_V8, TRACK_MAX_PT_V8 = (0.27, 0.42, 0.57), 0.15, "15"
UNUSED_V8 = (0.30, 0.72, 0.67, 0)       # labels 5, 6
# v9: today's invite button at the header's right end.
INVITE = "INVITE_FRIEND"
INVITE_RECT_V9 = (0.81, 0.08, 0.18, 0.84)   # of FRAME_HEADER


# v10: three tabs (issue #1109 C-tab). EA's two tab wrappers in FRAME_HEADER, then ours.
TAB_EVENT_WRAP, TAB_LB_WRAP = "1530054866", "1530054867"
TAB_BUTTONS = (("MAIN_BTN", "1529892844"), ("LEADERBOARD_BTN", "1529892854"), ("PRR_ROOMS_BTN", "1700000030"))
TAB_X = ("0", "0.333333", "0.666667")
TAB_W = ("0.333333", "0.333334", "0.333333")
TAB_IMAGES = (("tab_but_dwn_lhs.png", "tab_but_up_lhs.png"), ("bot_tab_but_dwn_copy.png", "bot_tab_but_up.png"),
              ("tab_but_dwn_rhs.png", "tab_but_up_rhs.png"))     # (OFF, DOWN and DISABLED)
ROOMS_KEY = "GAMETEXT_ROOM"             # v10: "ROOM", the closest key; the game has no "ROOMS"
ROOMS_TEXT = "ROOMS"                    # v11: literal text, shown as written (not a key)
ROOMS_IDS = {"wrap": "1700000031", "Appearance_OFF": "1700000032", "Appearance_DOWN": "1700000033",
             "Appearance_DISABLED": "1700000034", "img_OFF": "1700000035", "img_DOWN": "1700000036",
             "img_DISABLED": "1700000037", "label_box": "1700000038", "label": "1700000039"}


def ids_by_name(root):
    return {e.get("id_string"): e.get("id") for e in root.iter() if e.get("id_string")}


def set_rect(t, x, y, w, h, width_aspect=False):
    """Relative position and size on a GuiTransform (attribute order as EA's)."""
    for k, v in (("x", x), ("xRel", "true"), ("xAspect", "false"), ("y", y), ("yRel", "true"),
                 ("yAspect", "false"), ("width", w), ("widthRel", "false" if width_aspect else "true"),
                 ("widthAspect", "true" if width_aspect else "false"), ("height", h), ("heightRel", "true"),
                 ("heightAspect", "false")):
        t.set(k, v if isinstance(v, str) else f"{v:g}")


def build_layout(version=VERSION):
    """EA's card with the changes of a version (1, 2), as XML bytes."""
    tree = ET.parse(EA_CARD)
    root = tree.getroot()
    today = ids_by_name(ET.parse(TODAY_CARD).getroot())
    parent = {c: p for p in root.iter() for c in p}
    drop = [e for e in root.iter()
            if (e.get("id_string") or "").startswith("CALLOUT_") or e.get("id_string") in REMOVE]
    for e in drop:
        if e in parent:             # a callout inside a dropped frame is gone with it
            parent[e].remove(e)
    seen = set()
    for e in root.iter():
        name = e.get("id_string") or ""
        if CAR.fullmatch(name):
            keep = {"id": e.get("id"), "id_string": name}
            e.tag = "GuiLabel"
            e.attrib.clear()
            e.set("type", "11")
            e.set("id", keep["id"])
            e.set("id_string", name)
            for k, v in CAR_LABEL:
                e.set(k, v)
            seen.add(name)
        elif name in ID_FROM_TODAY:
            e.set("id", today[ID_FROM_TODAY[name]])
            x, y, w, h = VALUE_MOVE[name]
            set_rect(e.find("GuiTransform"), x, y, w, h)
            seen.add(name)
        elif LOCKED_TEXT.fullmatch(name):
            e.set("text", "GAMETEXT_OMP_LEAGUE_LOCKED")
            seen.add(name)
        elif BLANK.fullmatch(name):
            e.set("text", "")
            seen.add(name)
    today_root = ET.parse(TODAY_CARD).getroot()
    hidden = ET.Element("GuiScissorRect", {"type": "12", "id": HIDDEN_ID, "id_string": HIDDEN_NAME})
    t = ET.SubElement(hidden, "GuiTransform")
    set_rect(t, 0, 0, 0, 0)
    t.set("child_anchor", "TopLeft")
    t.set("parent_anchor", "TopLeft")
    for c in today_root:
        if c.tag != "GuiTransform":
            hidden.append(c)
    hparent = {c: p for p in hidden.iter() for c in p}
    for e in [e for e in hidden.iter() if e.get("id_string") in ID_FROM_TODAY.values()]:
        hparent[e].remove(e)
    panels = [e for e in hidden.iter() if e.get("id_string") in RATING_PANELS] if version >= 2 else []
    for e in panels:                    # v2: into the header (below)
        hparent[e].remove(e)
    track = next(e for e in hidden.iter() if e.get("id_string") == TRACK) if 3 <= version < 8 else None
    if track is not None:               # v3-v7: into the bottom strip (below); v8: stays hidden
        hparent[track].remove(track)
    if version >= 4:                    # v4: the pre-race panel joins the rating panels
        pre = next(e for e in hidden.iter() if e.get("id_string") == PRE_RACE)
        hparent[pre].remove(pre)
        panels.append(pre)
    invite = next(e for e in hidden.iter() if e.get("id_string") == INVITE) if version >= 9 else None
    if invite is not None:              # v9: into the header (below)
        hparent[invite].remove(invite)
    raced = None
    if version >= 5:                    # v5: today's raced panel, empty, for the header's rating items
        raced = next(e for e in hidden.iter() if e.get("id_string") == RACED)
        rparent = hparent[raced]
        at = list(rparent).index(raced)
        for c in [c for c in raced if c.tag != "GuiTransform"]:
            raced.remove(c)             # its own children stay hidden, in its place
            rparent.insert(at, c)
            at += 1
        rparent.remove(raced)
    first = 1 if len(root) and root[0].tag == "GuiTransform" else 0
    root.insert(first, hidden)          # drawn first, under EA's card
    seen.add(HIDDEN_NAME)
    gold = next(e for e in root.iter() if e.get("id_string") == "FRAME_HEADER_GOLD_ONLY")
    for tag, typ, ident, name, attrs, x, y, w, h, aspect in HEADER_ADD:
        e = ET.Element(tag, dict([("type", typ), ("id", ident), ("id_string", name)] + attrs))
        t = ET.SubElement(e, "GuiTransform")
        set_rect(t, x, y, w, h, width_aspect=aspect)
        t.set("child_anchor", "TopLeft")
        t.set("parent_anchor", "TopLeft")
        gold.insert(0, e)
        seen.add(name)
    if version >= 2:
        fit_v2(root, gold, panels)
        seen |= set(RATING_PANELS)
    if version >= 3:
        layout_v3(root, track)
        seen.add(TRACK)
    if version >= 4:
        if track is not None:
            polish_v4(track)
            seen.add(TRACK_BG_NAME)
        seen.add(PRE_RACE)
    if version >= 5:
        header_v5(gold, raced)
        seen.add(RACED)
    if version >= 6:
        rows_v6(root, version)
    if invite is not None:              # v9: the header's right end, drawn last
        t = invite.find("GuiTransform")
        set_rect(t, *INVITE_RECT_V9)
        t.set("child_anchor", "TopLeft")
        t.set("parent_anchor", "TopLeft")
        next(e for e in root.iter() if e.get("id_string") == "FRAME_HEADER").append(invite)
        seen.add(INVITE)
    want = ({f"LEAGUE_CAR_NAME_{n}_{m}" for n in (1, 2, 3) for m in range(1, 7)} | set(ID_FROM_TODAY)
            | {"LEAGUE_UNLOCK_TEXT_2", "LEAGUE_UNLOCK_TEXT_3"} | {a[3] for a in HEADER_ADD} | {HIDDEN_NAME}
            | (set(RATING_PANELS) if version >= 2 else set()) | ({TRACK} if version >= 3 else set())
            | ({PRE_RACE} if version >= 4 else set()) | ({TRACK_BG_NAME} if 4 <= version < 8 else set())
            | ({RACED} if version >= 5 else set()) | ({INVITE} if version >= 9 else set()))
    missing = want - seen
    if missing:
        sys.exit(f"{EA_CARD}: missing {sorted(missing)}")
    return b'<?xml version="1.0"?>\n' + ET.tostring(root, encoding="utf-8")


def fit_v2(root, gold, panels):
    """v2: today's 740x385 slot under today's tabs (see the docstring)."""
    t = root.find("GuiTransform")
    t.set("width", ROOT_SIZE[0])
    t.set("height", ROOT_SIZE[1])
    t.set("screen_scaled", "true")
    parent = {c: p for p in root.iter() for c in p}
    by = {e.get("id_string"): e for e in root.iter() if e.get("id_string")}
    for name in REMOVE_V2:
        parent[by[name]].remove(by[name])
    header = by["FRAME_HEADER"]
    bar = next(e for e in header if e.get("id") == TITLE_BAR_ID)
    header.remove(bar)
    header.find("GuiTransform").set("height", f"{HEADER_H:g}")
    lt = by["FRAME_LEAGUE"].find("GuiTransform")
    lt.set("y", f"{HEADER_H:g}")
    lt.set("height", f"{1 - HEADER_H:g}")
    for n in (1, 2, 3):                 # car names: out of the photo, into its clip rect
        image = by[f"LEAGUE_IMAGE_{n}"]
        chain = by[f"LEAGUE_CAR_NAME_{n}_1"]
        image.remove(chain)
        clip = parent[image]
        clip.insert(list(clip).index(image) + 1, chain)
    for e in panels:                    # today's rating panels over the values
        x, y, w, h = RATING_PANEL_RECT
        pt = e.find("GuiTransform")
        set_rect(pt, x, y, w, h)
        pt.set("child_anchor", "TopLeft")
        pt.set("parent_anchor", "TopLeft")
        gold.append(e)


def layout_v3(root, track):
    """v3: A on top and C at the bottom, names in two columns, today's track
    information in a strip at the bottom (see the docstring)."""
    by = {e.get("id_string"): e for e in root.iter() if e.get("id_string")}
    parent = {c: p for p in root.iter() for c in p}
    by["FRAME_HEADER"].find("GuiTransform").set("height", f"{HEADER_H3:g}")
    lt = by["FRAME_LEAGUE"].find("GuiTransform")
    lt.set("y", f"{HEADER_H3:g}")
    lt.set("height", f"{1 - HEADER_H3 - (STRIP_H3 if track is not None else 0):g}")   # v8: no strip
    for n, y in ROW_Y.items():
        by[f"FRAME_LEAGUE_{n}"].find("GuiTransform").set("y", f"{y:g}")
    for n in (1, 2, 3):
        clip = parent[by[f"LEAGUE_CAR_NAME_{n}_1"]]
        at = list(clip).index(by[f"LEAGUE_CAR_NAME_{n}_1"])
        labels = [by[f"LEAGUE_CAR_NAME_{n}_{m}"] for m in range(1, 7)]
        for e in labels:
            parent[e].remove(e)
        for m, e in enumerate(labels):
            t = e.find("GuiTransform")
            set_rect(t, NAME_COLS[m // 3], NAME_Y[m % 3], NAME_W, NAME_H)
            t.set("child_anchor", "TopLeft")
            t.set("parent_anchor", "TopLeft")
            for k, v in NAME_ATTRS:
                e.set(k, v)
            clip.insert(at + m, e)
    if track is None:                   # v8: today's track information stays in the hidden copy
        return
    for e in list(track.iter()):
        for c in [c for c in e if c.tag in TRACK_DROP_TAGS or c.get("id") == TRACK_BAR_ID]:
            e.remove(c)
    t = track.find("GuiTransform")
    set_rect(t, 0, 0, 1, STRIP_H3)
    t.set("child_anchor", "BottomLeft")
    t.set("parent_anchor", "BottomLeft")
    for e in track.iter():
        key = e.get("id_string") or e.get("id")
        if key in TRACK_LINES:
            x, y, w, h = TRACK_LINES[key]
            et = e.find("GuiTransform")
            set_rect(et, x, y, w, h)
            et.set("child_anchor", "TopLeft")
            et.set("parent_anchor", "TopLeft")
            if e.tag in ("GuiLabel", "GuiTimeLabel"):
                e.set("anchor", TRACK_LABEL_ANCHOR)
    root.append(track)


def polish_v4(track):
    """v4: a dark band behind the track strip, its labels shrink to fit and
    are fully opaque (see the docstring)."""
    for e in track.iter():
        if e.tag in ("GuiLabel", "GuiTimeLabel"):
            for k, v in TRACK_TEXT_ATTRS:
                e.set(k, v)
            if e.get("a") not in (None, "1", "255"):
                e.set("a", "1")
    bg = ET.Element("GuiFillRect", dict([("type", "8"), ("id", TRACK_BG_ID), ("id_string", TRACK_BG_NAME)]
                                        + list(TRACK_BG_ATTRS)))
    t = ET.SubElement(bg, "GuiTransform")
    set_rect(t, 0, 0, 1, 1)
    t.set("child_anchor", "TopLeft")
    t.set("parent_anchor", "TopLeft")
    first = 1 if len(track) and track[0].tag == "GuiTransform" else 0
    track.insert(first, bg)             # drawn first, under the text


def header_v5(gold, raced):
    """v5: the rating titles, the Gold icon and the values inside today's
    RACED_CURRENT_STATS, full-size in the header (see the docstring)."""
    t = raced.find("GuiTransform")
    set_rect(t, 0, 0, 1, 1)
    t.set("child_anchor", "TopLeft")
    t.set("parent_anchor", "TopLeft")
    for e in [e for e in gold if e.get("id_string") in RACED_ITEMS]:
        gold.remove(e)                  # same rect: RACED is full-size in the gold frame
        raced.append(e)
    kids = list(gold)
    at = next((i + 1 for i, c in enumerate(kids) if c.tag == "GuiTransform"), 0)
    gold.insert(at, raced)              # after the frame's transform, under the message panels


def rows_v6(root, version=6):
    """v6: right-aligned names, the lock banner at the bottom right of the
    row's clip rect; v7: the six names in one column; v8: title and three
    tracks (see the docstring)."""
    by = {e.get("id_string"): e for e in root.iter() if e.get("id_string")}
    parent = {c: p for p in root.iter() for c in p}
    for n in (1, 2, 3):
        for m in range(1, 7):
            e = by[f"LEAGUE_CAR_NAME_{n}_{m}"]
            t = e.find("GuiTransform")
            if version >= 8:                # v8: 1 = title, 2-4 = tracks, 5-6 unused
                if m == 1:
                    set_rect(t, *TITLE_V8)
                    e.set("max_pt", TITLE_MAX_PT_V8)
                elif m <= 4:
                    set_rect(t, NAME_X_V7, TRACK_Y_V8[m - 2], NAME_W_V7, TRACK_H_V8)
                    e.set("max_pt", TRACK_MAX_PT_V8)
                else:
                    set_rect(t, *UNUSED_V8)
                    e.set("max_pt", TRACK_MAX_PT_V8)
            elif version >= 7:
                set_rect(t, NAME_X_V7, NAME_Y_V7[m - 1], NAME_W_V7, NAME_H_V7)
                e.set("max_pt", NAME_MAX_PT_V7)
            else:
                x, w = NAME_BOXES_V6[1 if m <= 3 else 2]
                set_rect(t, x, NAME_Y_V6[(m - 1) % 3], w, NAME_H_V6)
            e.set("anchor", NAME_ANCHOR_V6)
        if n == 1:
            continue                    # C has no lock banner
        frame = by[f"LEAGUE_UNLOCK_FRAME_{n}"]
        clip = parent[by[f"LEAGUE_CAR_NAME_{n}_1"]]
        parent[frame].remove(frame)
        t = frame.find("GuiTransform")
        set_rect(t, *BANNER_V6)
        t.set("child_anchor", "TopLeft")
        t.set("parent_anchor", "TopLeft")
        last = max(list(clip).index(by[f"LEAGUE_CAR_NAME_{n}_{m}"]) for m in range(1, 7))
        clip.insert(last + 1, frame)    # drawn over the photo and the names


def rooms_label(version=VERSION):
    """The ROOMS tab's label text of a version (10: the key, 11+: the literal)."""
    return ROOMS_TEXT if version >= 11 else ROOMS_KEY


def build_topbar(version=VERSION):
    """v10+: EA's tab bar with three tabs (see the docstring), as XML bytes."""
    import copy
    root = ET.parse(EA_TOPBAR).getroot()
    header = next(e for e in root if e.get("id_string") == "FRAME_HEADER")
    wraps = {e.get("id"): e for e in header if e.tag == "GuiComponent"}
    ev, lb = wraps[TAB_EVENT_WRAP], wraps[TAB_LB_WRAP]
    rooms = copy.deepcopy(lb)
    rooms.set("id", ROOMS_IDS["wrap"])
    btn = rooms.find("GuiButton")
    btn.set("id", TAB_BUTTONS[2][1])
    btn.set("id_string", TAB_BUTTONS[2][0])
    for part in ("OFF", "DOWN", "DISABLED"):
        look = btn.find(f"GuiButton_{part}")
        look.set("id", ROOMS_IDS[f"Appearance_{part}"])
        look.find("GuiImageWithColor").set("id", ROOMS_IDS[f"img_{part}"])
    box = next(e for e in rooms if e.tag == "GuiComponent")
    box.set("id", ROOMS_IDS["label_box"])
    label = box.find("GuiLabel")
    label.set("id", ROOMS_IDS["label"])
    label.set("text", rooms_label(version))
    label.set("forceUppercase", "true")
    box.remove(box.find("GuiImageWithColor"))         # no icon
    header.insert(list(header).index(lb) + 1, rooms)
    for k, wrap in enumerate((ev, lb, rooms)):
        t = wrap.find("GuiTransform")
        t.set("x", TAB_X[k])
        t.set("width", TAB_W[k])
        off, on = TAB_IMAGES[k]
        b = wrap.find("GuiButton")
        for part in ("OFF", "DOWN", "DISABLED"):
            b.find(f"GuiButton_{part}").find("GuiImageWithColor").set(
                "image", "online_multiplayer/" + (off if part == "OFF" else on))
    out = b'<?xml version="1.0"?>\n' + ET.tostring(root, encoding="utf-8")
    problems = check_topbar(out, version)
    if problems:
        sys.exit(f"{EA_TOPBAR}: {problems}")
    return out


def check_topbar(xml, version=VERSION):
    """The three tabs of PRR_OMPTopBar; returns a list of problems (empty = ok)."""
    bad = []
    root = ET.fromstring(xml)
    ea = ET.parse(EA_TOPBAR).getroot()
    if root.tag != ea.tag or root.get("id") != ea.get("id"):
        bad.append("root is not EA's OnlineMultiplayerTopBarButton")
    ids = [e.get("id") for e in root.iter() if e.get("id")]
    if len(ids) != len(set(ids)):
        bad.append("an id appears twice")
    header = next((e for e in root if e.get("id_string") == "FRAME_HEADER"), None)
    wraps = [e for e in header if e.tag == "GuiComponent"] if header is not None else []
    if len(wraps) != 3:
        return bad + [f"{len(wraps)} tabs, not 3"]
    end = 0.0
    for k, wrap in enumerate(wraps):
        b = wrap.find("GuiButton")
        name, ident = TAB_BUTTONS[k]
        if b is None or (b.get("id_string"), b.get("id")) != (name, ident):
            bad.append(f"tab {k + 1} is not {name} ({ident})")
            continue
        t = wrap.find("GuiTransform")
        x, w = float(t.get("x")), float(t.get("width"))
        if abs(x - end) > 1e-5 or abs(w - 1 / 3) > 1e-5 or t.get("xRel") != "true" or t.get("widthRel") != "true":
            bad.append(f"{name}: x {x}, width {w}: not the {k + 1}. third")
        end = x + w
        off, on = TAB_IMAGES[k]
        for part in ("OFF", "DOWN", "DISABLED"):
            look = b.find(f"GuiButton_{part}")
            img = look.find("GuiImageWithColor").get("image") if look is not None else None
            if img != "online_multiplayer/" + (off if part == "OFF" else on):
                bad.append(f"{name} {part}: {img}")
    if abs(end - 1) > 1e-5:
        bad.append(f"the tabs end at {end}, not 1")
    labels = [e.get("text") for e in wraps[2].iter("GuiLabel")]
    if labels != [rooms_label(version)]:
        bad.append(f"ROOMS label {labels}, not {rooms_label(version)}")
    frame = next((e for e in root if e.get("id_string") == "CONTENT_FRAME"), None)
    ea_frame = next(e for e in ea if e.get("id_string") == "CONTENT_FRAME")
    if frame is None or ET.tostring(frame).strip() != ET.tostring(ea_frame).strip():
        bad.append("CONTENT_FRAME differs from EA's")
    return bad


# v12: the ROOMS panel (issue #1109 D1). Ids: root 1700000100, JOIN 1700000101..105 and OPEN SITE
# 1700000106 (lib v9's join_tap), the rest from 1700000110.
ROOMS_ROOT_ID = "1700000100"
ROOMS_JOIN_IDS = tuple(str(1700000100 + n) for n in range(1, 6))
ROOMS_SITE_ID = "1700000106"
ROOMS_FIRST_ID = 1700000110
ROOMS_N = 5
ROOMS_ROW_Y, ROOMS_ROW_STEP, ROOMS_ROW_H = 0.02, 0.164, 0.15    # rows 1..5 end at 0.826
ROOMS_ROW_X, ROOMS_ROW_W = 0.02, 0.96
ROOMS_EMPTY_TEXT, ROOMS_SITE_TEXT, ROOMS_JOIN_KEY = "No open rooms", "OPEN SITE", "GAMETEXT_JOIN"
ROOMS_BG_ATTRS = (("r", "0"), ("g", "0"), ("b", "0"), ("alpha", "0.55"), ("additive", "false"))
ROOMS_BUTTON_IMAGE = "common/btn_facebook_logout.png"           # today's INVITE button
ROOMS_ROW_PARTS = {                     # name -> (x, y, w, h) in the row; max_pt, anchor, colour
    "ROOM_NAME_#": ((0.02, 0.04, 0.60, 0.50), "20", "4", "white"),
    "ROOM_INFO_#": ((0.02, 0.54, 0.60, 0.42), "15", "4", "omp_header_text_grey"),
    "ROOM_PLAYERS_#": ((0.63, 0.10, 0.14, 0.80), "20", "0", "white"),
}
ROOMS_JOIN_RECT = (0.79, 0.12, 0.20, 0.76)
ROOMS_EMPTY_RECT = (0.10, 0.36, 0.80, 0.14)
ROOMS_SITE_RECT = (0.79, 0.85, 0.19, 0.12)


def _label(ident, name, text, rect, max_pt, anchor, colour):
    e = ET.Element("GuiLabel", dict([("type", "11"), ("id", ident), ("id_string", name)]
                                    + [(k, v) for k, v in CAR_LABEL if k not in ("anchor", "colour", "text")]))
    e.set("text", text)
    e.set("colour", colour)
    e.set("anchor", anchor)
    e.set("max_pt", max_pt)
    t = ET.SubElement(e, "GuiTransform")
    set_rect(t, *rect)
    t.set("child_anchor", "TopLeft")
    t.set("parent_anchor", "TopLeft")
    return e


def _button(ids, ident, name, text, rect):
    """A button as today's INVITE_FRIEND_BUTTON: one OFF look, one label."""
    b = ET.Element("GuiButton", {"type": "3", "id": ident, "id_string": name, "sound": "click",
                                 "consumeTouches": "true", "acceptJoystickInput": "true",
                                 "use_greyscale_for_disabled": "false"})
    t = ET.SubElement(b, "GuiTransform")
    set_rect(t, *rect)
    t.set("child_anchor", "TopLeft")
    t.set("parent_anchor", "TopLeft")
    off = ET.SubElement(b, "GuiButton_OFF", {"type": "1", "id": next(ids), "id_string": "Appearance_OFF"})
    t = ET.SubElement(off, "GuiTransform")
    set_rect(t, 0, 0, 1, 1)
    t.set("child_anchor", "TopLeft")
    t.set("parent_anchor", "TopLeft")
    img = ET.SubElement(off, "GuiImageWithColor", {
        "type": "10", "id": next(ids), "image": ROOMS_BUTTON_IMAGE, "editor_only_image": "false",
        "blend_type": "Normal", "mode": "STRETCHED_BORDER", "best_fit": "true", "best_fit_type": "Normal",
        "anchor": "TopLeft", "border_percentage_x": "0.5", "border_percentage_y": "0.5",
        "r": "255", "g": "255", "b": "255", "a": "255"})
    t = ET.SubElement(img, "GuiTransform")
    set_rect(t, 0, 0, 1, 1)
    t.set("child_anchor", "TopLeft")
    t.set("parent_anchor", "TopLeft")
    lab = ET.SubElement(b, "GuiLabel", {
        "type": "11", "id": next(ids), "text": text, "font": "Conduit_Bold", "r": "110", "g": "110", "b": "110",
        "editor_only_text": "false", "anchor": "0", "wrapped": "false", "forceUppercase": "true",
        "wrapMode": "WordWrap", "leading": "1", "scrolling": "false", "anchorInBox": "true", "bestFit": "true",
        "bestFitLineCount": "0", "bestFitResizeRect": "false", "measureWithLineHeight": "false",
        "strike_through": "false", "vertAlignStyle": "IncludeDescender", "rotation": "0", "style": ""})
    t = ET.SubElement(lab, "GuiTransform")
    set_rect(t, 0.06, 0.15, 0.88, 0.70)
    t.set("child_anchor", "TopLeft")
    t.set("parent_anchor", "TopLeft")
    return b


def build_rooms():
    """v12+: the ROOMS panel PRR_OMPRooms (see the docstring), as XML bytes."""
    import copy
    import itertools
    ids = (str(i) for i in itertools.count(ROOMS_FIRST_ID))
    lb = ET.parse(EA_LEADERBOARD).getroot()
    root = ET.Element(ROOMS_PANEL_NAME, {"id": ROOMS_ROOT_ID, "version": "-1"})
    root.append(copy.deepcopy(lb.find("GuiTransform")))            # 740x385, screen_scaled
    for e in list(lb)[1:4]:                                         # background, two gradients
        e = copy.deepcopy(e)
        for x in e.iter():
            if x.get("id"):
                x.set("id", next(ids))
            if x.get("id_string"):
                x.set("id_string", "PRR_ROOMS_" + x.get("id_string"))
        root.append(e)
    for n in range(1, ROOMS_N + 1):
        row = ET.SubElement(root, "GuiComponent", {"type": "1", "id": next(ids), "id_string": f"ROOM_ROW_{n}"})
        t = ET.SubElement(row, "GuiTransform")
        set_rect(t, ROOMS_ROW_X, round(ROOMS_ROW_Y + ROOMS_ROW_STEP * (n - 1), 6), ROOMS_ROW_W, ROOMS_ROW_H)
        t.set("child_anchor", "TopLeft")
        t.set("parent_anchor", "TopLeft")
        bg = ET.SubElement(row, "GuiFillRect", dict([("type", "8"), ("id", next(ids)),
                                                     ("id_string", f"ROOM_BG_{n}")] + list(ROOMS_BG_ATTRS)))
        t = ET.SubElement(bg, "GuiTransform")
        set_rect(t, 0, 0, 1, 1)
        t.set("child_anchor", "TopLeft")
        t.set("parent_anchor", "TopLeft")
        for name, (rect, pt, anchor, colour) in ROOMS_ROW_PARTS.items():
            row.append(_label(next(ids), name.replace("#", str(n)), "", rect, pt, anchor, colour))
        row.append(_button(ids, ROOMS_JOIN_IDS[n - 1], f"ROOM_JOIN_{n}", ROOMS_JOIN_KEY, ROOMS_JOIN_RECT))
    root.append(_label(next(ids), "ROOMS_EMPTY", ROOMS_EMPTY_TEXT, ROOMS_EMPTY_RECT, "22", "0", "white"))
    root.append(_button(ids, ROOMS_SITE_ID, "ROOMS_SITE", ROOMS_SITE_TEXT, ROOMS_SITE_RECT))
    out = b'<?xml version="1.0"?>\n' + ET.tostring(root, encoding="utf-8")
    problems = check_rooms(out)
    if problems:
        sys.exit(f"{ROOMS_PANEL_NAME}: {problems}")
    return out


def check_rooms(xml):
    """The ROOMS panel PRR_OMPRooms; returns a list of problems (empty = ok)."""
    bad = []
    root = ET.fromstring(xml)
    if root.tag != ROOMS_PANEL_NAME or root.get("id") != ROOMS_ROOT_ID:
        bad.append(f"root is not {ROOMS_PANEL_NAME} ({ROOMS_ROOT_ID})")
    t = root.find("GuiTransform")
    if t is None or (t.get("width"), t.get("height"), t.get("screen_scaled")) != ("740", "385", "true"):
        bad.append("root is not 740x385 screen_scaled")
    ids = [e.get("id") for e in root.iter() if e.get("id")]
    if len(ids) != len(set(ids)):
        bad.append("an id appears twice")
    own = [int(i) for i in ids if i.isdigit()]
    if any(not 1700000100 <= i < 1800000000 for i in own) or len(own) != len(ids):
        bad.append("an id outside ours (1700000100..)")
    by = {e.get("id_string"): e for e in root.iter() if e.get("id_string")}
    for n in range(1, ROOMS_N + 1):
        row = by.get(f"ROOM_ROW_{n}")
        if row is None or row not in list(root):
            bad.append(f"no ROOM_ROW_{n} at the root")
            continue
        for k in ("ROOM_NAME", "ROOM_INFO", "ROOM_PLAYERS"):
            e = by.get(f"{k}_{n}")
            if e is None or e.tag != "GuiLabel" or e not in list(row):
                bad.append(f"no label {k}_{n} in ROOM_ROW_{n}")
        j = by.get(f"ROOM_JOIN_{n}")
        if j is None or j.tag != "GuiButton" or j.get("id") != ROOMS_JOIN_IDS[n - 1] or j not in list(row):
            bad.append(f"ROOM_JOIN_{n} is not a button {ROOMS_JOIN_IDS[n - 1]} in its row")
        elif [x.get("text") for x in j.iter("GuiLabel")] != [ROOMS_JOIN_KEY]:
            bad.append(f"ROOM_JOIN_{n}'s label is not {ROOMS_JOIN_KEY}")
    e = by.get("ROOMS_EMPTY")
    if e is None or e.tag != "GuiLabel" or e.get("text") != ROOMS_EMPTY_TEXT:
        bad.append("no ROOMS_EMPTY label")
    e = by.get("ROOMS_SITE")
    if e is None or e.tag != "GuiButton" or e.get("id") != ROOMS_SITE_ID \
            or [x.get("text") for x in e.iter("GuiLabel")] != [ROOMS_SITE_TEXT]:
        bad.append(f"ROOMS_SITE is not a button {ROOMS_SITE_ID} labelled {ROOMS_SITE_TEXT}")
    return bad


def build_atlas_index():
    text = open(os.path.join(ATLAS_2018, "sprites.android.atlas"), encoding="utf-8").read()
    return re.sub(r'<image name="([^"]+)" width=', r'<image name="\1" ver="0" width=', text).encode()


def outputs(lib, version=VERSION):
    """{relative path: bytes} of everything `build` writes (not --xml)."""
    layout = build_layout(min(version, 9))       # v10: the card is v9's
    topbar = {OUT_TOPBAR: rr3_nct.crypt(build_topbar(version), lib)} if version >= 10 else {}
    rooms = {OUT_ROOMS: rr3_nct.crypt(build_rooms(), lib)} if version >= 12 else {}
    return {
        **topbar,
        **rooms,
        OUT_CARD: rr3_nct.crypt(layout, lib),
        os.path.join(OUT_ATLAS, "sprites.android.atlas"): build_atlas_index(),
        os.path.join(OUT_ATLAS, "sprites_0.rgb.pvr.z"):
            open(os.path.join(ATLAS_2018, "sprites_0.rgb.pvr.z"), "rb").read(),
    }, layout


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("out")
    b.add_argument("--xml", action="store_true", help="also write the decrypted layout (.xml) next to the .gui")
    c = sub.add_parser("check")
    c.add_argument("out")
    for p in (b, c):
        p.add_argument("--lib", default=DEVELIFIED, help="lib with the .gui key (default: develified)")
        p.add_argument("--version", type=int, choices=VERSIONS, default=VERSION,
                       help=f"layout version (default {VERSION}; 1 and 2 = b60-alpha's tests, 3 and 4 = b61's, "
                            "5 and 6 = the v5 build's tests, 9 = the testers' set before v10, "
                            "10 = the ROOM label (GAMETEXT_ROOM), the fallback to v11's ROOMS, "
                            "11 = v12 without the ROOMS panel)")
    a = ap.parse_args()
    files, layout = outputs(rr3_nct.read_lib(a.lib), a.version)
    if a.cmd == "build":
        for rel, data in files.items():
            path = os.path.join(a.out, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "wb").write(data)
            print(f"{rel}  {len(data)} bytes  md5 {hashlib.md5(data).hexdigest()}")
        if a.xml:
            path = os.path.join(a.out, OUT_CARD[:-4] + ".xml")
            open(path, "wb").write(layout)
            print(f"{path} (decrypted, not for the game)")
            if OUT_TOPBAR in files:
                path = os.path.join(a.out, OUT_TOPBAR[:-4] + ".xml")
                open(path, "wb").write(rr3_nct.crypt(files[OUT_TOPBAR], rr3_nct.read_lib(a.lib)))
                print(f"{path} (decrypted, not for the game)")
            if OUT_ROOMS in files:
                path = os.path.join(a.out, OUT_ROOMS[:-4] + ".xml")
                open(path, "wb").write(rr3_nct.crypt(files[OUT_ROOMS], rr3_nct.read_lib(a.lib)))
                print(f"{path} (decrypted, not for the game)")
        print(f"omp-leaguecard data v{a.version}")
        return
    bad = 0
    for rel, data in files.items():
        path = os.path.join(a.out, rel)
        ok = os.path.exists(path) and open(path, "rb").read() == data
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {rel}")
    path = os.path.join(a.out, OUT_TOPBAR)
    if a.version >= 10 and os.path.exists(path):
        problems = check_topbar(rr3_nct.crypt(open(path, "rb").read(), rr3_nct.read_lib(a.lib)), a.version)
        bad += bool(problems)
        print(f"{'ok ' if not problems else 'BAD'} three tabs: MAIN_BTN, LEADERBOARD_BTN, PRR_ROOMS_BTN"
              + "".join(f"\n    {p}" for p in problems))
    path = os.path.join(a.out, OUT_ROOMS)
    if a.version >= 12 and os.path.exists(path):
        problems = check_rooms(rr3_nct.crypt(open(path, "rb").read(), rr3_nct.read_lib(a.lib)))
        bad += bool(problems)
        print(f"{'ok ' if not problems else 'BAD'} rooms panel: five rows, JOIN 1700000101..105, OPEN SITE 1700000106"
              + "".join(f"\n    {p}" for p in problems))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
