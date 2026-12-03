# OMP league card: every step

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../omp-league-card.md](../omp-league-card.md). Issue #961;
research [analysis/omp-card-leagues.md](../../analysis/omp-card-leagues.md);
sources game/gui/omp-2018/.

## Build

```sh
python3 tools/rr3_omp_leaguecard_data.py build OUT [--xml]
python3 tools/rr3_omp_leaguecard_data.py check OUT
python3 tools/tests/rr3_omp_leaguecard_data_test.py
```

`OUT` is in `rr3_cc_server.py --asset-update DIR` layout. v1 output (built
from the repo's `game/gui/omp-2018/` with the develified lib's `.gui` key):

| File | Bytes | md5 |
|---|---|---|
| `gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui` | 80067 | `5c049a2cc8850cd48f4b37cdeb8bcbd6` |
| `gui_assets/960x640/online_multiplayer/sprites.android.atlas` | 5899 | `dedb5b4ca0f099ba0d9fdd7b8a130ef5` |
| `gui_assets/960x640/online_multiplayer/sprites_0.rgb.pvr.z` | 884588 | `1175f29515064166060c726af36031b9` |

## Layout: EA's card → `PRR_OMPLeagueCard`

Input: `OnlineMultiplayerMainMenuCard.xml` (EA's 2018 card, decrypted from
the 14.0.1 game data; root 740 × 480). Tree (`id_string`):

- `FRAME_HEADER`:
  - title `GAMETEXT_ONLINE_MULTIPLAYER_CAPS`;
  - `FRAME_HEADER_PRIZE` (removed in v1): `PRIZE_TITLE_1..6`, `PRIZE_GOLD_ICON_1..6`, `PRIZE_AMOUNT_1..6`, `ONLINE_MP_INFO_BTN`, `PRIZE_TITLE_RDOLLARS` / `PRIZE_AMOUNT_RDOLLARS`;
  - `FRAME_HEADER_TIME`: `HEADER_TIME_TITLE` / `HEADER_TIME_LEFT`;
  - `FRAME_HEADER_GOLD_ONLY`: `LBL_CURR_ELO`, `LBL_CURR_REWARD`.
- `FRAME_FOOTER`: `ONLINE_MP_EVENT_SELECT_BTN`, `ONLINE_MP_LEADERBOARD_BTN`, with their images, texts and icons.
- `FRAME_LEAGUE` → `FRAME_LEAGUE_n` (n = 1, 2, 3 from the top = C, B, A):
  - `ONLINE_MP_LEAGUE_BTN_n`;
  - `LEAGUE_IMAGE_n` (row photo), holding `LEAGUE_CURRENTLY_RACING_n`, `LEAGUE_RACING_COUNT_n_1..4` (nested digit images, `spinner_<d>.png`) and `LEAGUE_CAR_NAME_n_1..6` (nested, each below the last);
  - n = 2, 3 only: `LEAGUE_UNLOCK_FRAME_n` with `LEAGUE_UNLOCK_TEXT_n` and `LEAGUE_UNLOCK_ICON_n`;
  - `LEAGUE_RIGHT_RECT_n`, `LEAGUE_LEFT_RECT_n` (letter block) with `LEAGUE_LEFT_TITLE_n` (C/B/A) and `LEAGUE_LEFT_LEAGUE_n` (`GAMETEXT_LEAGUE_CAPS`).
- `CALLOUT_TUTORIAL_*` (6) and `FRAME_LEADERBOARD` (`LEADERBOARD`, `CALLOUT_LEADERBOARD_RACE_TO_RANK`).

Changes (v1):

| Element(s) | Change | Why |
|---|---|---|
| `LEAGUE_CAR_NAME_n_m` (18) | `GuiCarLabel type=143` → `GuiLabel type=11`: `text=""`, `font="EuroFont"`, `colour="white"`, `anchor="2"` (right), `bestFit="true"`, the other attributes as EA's labels; id, `id_string`, transform and nesting kept | 14.0.1's card writes car names as label text: `0xc66c10(car, 5, 1)`, then `0x10d5f38` |
| `LBL_CURR_ELO` | id `1528357685` → `1529382003` (today's `CURRENT_RATING_LABEL`) | 0xa9c7b0 finds it by id and writes the rating |
| `LBL_CURR_REWARD` | id `1528439744` → `1529382010` (today's `CURRENT_REWARD_LABEL`) | same, the reward |
| `LBL_CURR_ELO`, `LBL_CURR_REWARD` | moved to y 0.42, height 0.50 (x 0.278 / 0.56) | under the new titles |
| new in `FRAME_HEADER_GOLD_ONLY` | `PRR_RATING_TITLE` (id 1700000001, `GAMETEXT_OMP_CURRENT_RATING`), `PRR_REWARD_TITLE` (1700000002, `GAMETEXT_REWARD_CAPS`), `PRR_REWARD_ICON` (1700000003, `common/icon_premium_currency.png`, width from height) | header = rating and reward (Tom 2026-11-19); today's card's keys, translated at load |
| `FRAME_HEADER_PRIZE` (1st-6th, "your current prize") | removed | Tom: rating and reward instead of prizes; EA showed one or the other |
| `HEADER_TIME_LEFT` | `text=""` | the lib fills the timer |
| `LEAGUE_UNLOCK_TEXT_2..3` | `text="GAMETEXT_OMP_LEAGUE_LOCKED"` | translated at load; the lib shows or hides the frame |
| `CALLOUT_TUTORIAL_*`, `FRAME_LEADERBOARD` | removed | 6.3 showed and hid them in code; 14.0.1 has its own leaderboard tab |
| new, first child of the root | `PRR_TODAY_CARD_HIDDEN` (`GuiScissorRect`, id 1700000010, size 0 × 0) holding **today's whole card** (`OnlineMultiplayerLandingCardActive`, all its elements and ids) minus `CURRENT_RATING_LABEL` / `CURRENT_REWARD_LABEL` | 14.0.1's fill code (0xa9c290, 0xa9bd0c, 0xa9c668, 0xa9c7b0) finds every element it looks up by id and draws nothing. Needed: it passes found car labels to 0x10bd714 (show/hide, reads `[x0, #0x208]`) and 0x10d5f38 (set text) with no null check (0xa9c520, 0xa9c53c), so a missing label would crash. Each id appears once in the file |

EA's ids don't clash with today's card; no id appears twice.

## v2 (default): fit today's slot
First in-game test (PRR b60-alpha = `omp-leaguecard@v2`, data v1, Tom's
A32, member 1001, 2026-11-20):
- the card drew;
- the timer ran;
- C was open and B and A were locked;
- each row had its own counter.

But:
- **Too tall:** EA's root is 740×480, today's slot 740×385. The card
  covered today's ONLINE EVENT / LEADERBOARD tabs, whose text showed
  through and which still took the touches (tapping the top opened the
  leaderboard).
- **Car names clipped** at the row's right edge, one per row. The labels
  were children of `LEAGUE_IMAGE_n`, a `STRETCHED_ASPECT_FILL` image that
  scales itself to fill (wider than its clip rect), so right-aligned names
  sat past the visible edge.
- **CURRENT RATING / REWARD empty.** 0xa9c7b0 toggles four panels by id
  through 0x106d1b4: `RATING_SYNCING` 0x5bd65b14, `RATING_PENDING`
  0x5bd2978e, `PRE_RACE` 0x5b234093 and `RACED_CURRENT_STATS` 0x5b233e81.
  It writes the rating and reward labels (`CURRENT_RATING_LABEL` 0x5b288473,
  +7, +0x15) only when `RACED_CURRENT_STATS` is shown: card byte `+0x43e`
  is 0, the pending-match list (`omp+0x6a8..0x6b0`) is empty, 0xcd8578()
  and 0xf75370(omp). Otherwise today's card shows `RATING_PENDING` or
  `RATING_SYNCING`, and in v1 both sat in the hidden copy.

v2 changes, on top of v1:

| Element(s) | Change | Why |
|---|---|---|
| root `GuiTransform` | 740 × 385, `screen_scaled="true"` (was 740 × 480) | today's card's size and flag |
| `FRAME_FOOTER` (EVENT SELECT / LEADERBOARD) | removed | Tom: keep today's tabs above the card |
| `FRAME_HEADER`'s `omp_header_blk.png` bar (id 1517961048, "ONLINE MULTIPLAYER") | removed | drawn above the header (anchored to its top), over today's tabs |
| `FRAME_HEADER` | height 0.15 (was 0.136 of 480) | header under today's tabs |
| `FRAME_LEAGUE` | y 0.15, height 0.85 (was 0.138 / 0.780) | the three rows take the rest |
| `LEAGUE_CAR_NAME_n_1` (with its nested 2..6) | moved from `LEAGUE_IMAGE_n` to the row's `GuiScissorRect`, right after the image | positioned against the visible frame, drawn over the photo |
| `RATING_PENDING`, `RATING_SYNCING` (today's ids 1540528014, 1540774676) | moved from `PRR_TODAY_CARD_HIDDEN` into `FRAME_HEADER_GOLD_ONLY`, x 0.27, y 0.40, w 0.46, h 0.58 | shown by 0xa9c7b0 when it doesn't write the values, as on today's card |

`--version 1` builds v1 (`.gui` md5 `5c049a2cc8850cd48f4b37cdeb8bcbd6`).
v2's `.gui`: 73,254 bytes, md5 `12229226efce660fd249029144b6d922`; the
atlas files are unchanged.

## v3 (default): A on top, names in columns, track strip
Tom chose option (a) on 2026-11-20, after the b60 test with data v2 on
member 1000. That test showed the names still clipped at the right and
overlapping in B and A. v3 changes, on top of v2:

| Element(s) | Change | Why |
|---|---|---|
| `FRAME_LEAGUE_1` (C) / `FRAME_LEAGUE_3` (A) | y 0.677 / 0.0188 (swapped) | A on top, C at the bottom (Tom); `fill` and `tap` use names, not positions |
| `LEAGUE_CAR_NAME_n_1..6` | no longer nested; six siblings in the row's `GuiScissorRect` right after the photo; columns x 0.33 / 0.66, rows y 0.06 / 0.30 / 0.54, w 0.31, h 0.18; `anchor="4"` (middle-left), `max_pt="20"` | v2's chain stacked six right-aligned lines with no gaps; the text came out taller than its box and overlapped, and it touched the colour bar |
| `TRACK_INFORMATION` (today's, id 1529037213, with its ids) | moved from `PRR_TODAY_CARD_HIDDEN` to the root's last child: a strip at the bottom, height 0.11; line 1 = "CURRENT TRACK" title (id 1529037961), `CURRENT_TRACK_LABEL`, `TRACK_VARIANT`; line 2 = `NEXT_TRACK_DETAILS` with `NEW_TRACK_IN_TIME_LABEL`, `NEXT_TRACK_LABEL`, `NEXT_TRACK_VARIANT`; labels `anchor="4"`; its `AutoLayout` and `white_bar.png` (1543365256) dropped | the space EA's footer had; 14.0.1 fills these labels by id, as on today's card |
| `FRAME_HEADER` / `FRAME_LEAGUE` | header 0.13; rows from 0.13, height 0.76 | room for the strip |

v3's `.gui`: 72,589 bytes, md5 `5cfedcec1e372579aef6dd51a48434ca`. `--version 2` builds v2 (md5
`12229226…`).

## v4 (default): readable track strip, pre-race message
b61-stable on Tom's phone, 2026-11-24, data v3:
- **The strip's text was too big and ran over.** Today's labels had
  `max_pt` 26 and no `bestFit`, so "DAYTONA INTERNATIONAL SPEEDWAY ROAD
  COURSE" ran past its box and the second line past the card's panel.
- **The countdown was faded** (`a="0.6"`).
- **The header was empty** for an account with no OMP race: 0xa9c7b0 shows
  today's `PRE_RACE` (id 1529036947 = 0x5b234093) then, and v3 left it in
  the hidden copy.

| Element(s) | Change | Why |
|---|---|---|
| new, first child of `TRACK_INFORMATION` (after its transform) | `PRR_TRACK_BG`: `GuiFillRect` type 8, id 1700000020, black, `alpha="0.55"`, full size | a dark band, so the strip reads over any background |
| every `GuiLabel` / `GuiTimeLabel` in the strip | `bestFit="true"`, `max_pt="18"`; `a="0.6"` → `1` | shrink to fit; next track and countdown fully opaque |
| `PRE_RACE` (today's, quote icon + `GAMETEXT_OMP_RACE_NOW_BLURB` "Race now to earn Gold!") | moved from `PRR_TODAY_CARD_HIDDEN` into `FRAME_HEADER_GOLD_ONLY`, at the rating panels' rect (x 0.27, y 0.40, w 0.46, h 0.58) | shown by the game by id when it doesn't write the rating and reward |

v4's `.gui`: 73,035 bytes, md5 `d393c25b5b4f5d4c07836cd11591bb4e`.
`--version 3` builds v3 (`5cfedcec…`).

## v5 (default): the header shows the rating or a message, not both
b61-stable with data v4 (Tom's phone, 2026-11-24): "RACE NOW TO EARN GOLD!"
showed, but the "CURRENT RATING" / "REWARD" titles and the Gold icon stayed
over it (the icon over "EARN").
- **Why:** 0xa9c7b0 shows or hides four panels by id through 0x106d1b4.
  `RACED_CURRENT_STATS` (0x5b233e81), which holds today's rating and
  reward, is shown only when it writes them; `RATING_SYNCING`,
  `RATING_PENDING` or `PRE_RACE` otherwise. Our titles, icon and values sat
  directly in `FRAME_HEADER_GOLD_ONLY`, always visible.

| Element(s) | Change | Why |
|---|---|---|
| `RACED_CURRENT_STATS` (today's, id 1529036417) | taken out of `PRR_TODAY_CARD_HIDDEN`, emptied, made full-size (0, 0, 1, 1) and placed in `FRAME_HEADER_GOLD_ONLY` right after its transform, before the three message panels | the game shows it exactly when it shows the rating |
| `PRR_RATING_TITLE`, `PRR_REWARD_TITLE`, `PRR_REWARD_ICON`, `LBL_CURR_ELO`, `LBL_CURR_REWARD` | moved into it, rects unchanged (it's full-size) | hidden with it when a message shows |
| today's own children of `RACED_CURRENT_STATS` (`NEXT_REWARD_AT_LABEL`, its titles, fill, images) | stay in the hidden copy, in its old place | the game still finds them by id; nothing new to draw |

v5's `.gui`: 73,035 bytes, md5 `9d86b58767f94e5900a768605c3ed339`. `--version 4` builds v4
(`d393c25b…`).

## v6 (default): names from the right, the lock banner at the bottom right
Tom on the v5 build (2026-11-24): "align from the right side of the card,
so a different text length just occupies more space towards the left". On
that build the names were left-aligned at 0.33 of the row, and the lock
banner (`LEAGUE_UNLOCK_FRAME_n`, EA's: centred in the row photo, 0.64 × 0.28
of it) covered names 2-3 and the "CURRENTLY RACING" title. The photo is
`STRETCHED_ASPECT_FILL` and wider than its clip, so EA's centring wasn't
even the row's centre.

| Element(s) | Change | Why |
|---|---|---|
| `LEAGUE_CAR_NAME_n_1..3` | x 0.42, w 0.55 (ending at 0.97 of the clip rect, clear of the colour bar), y 0.05 / 0.26 / 0.47, h 0.19; `anchor="6"` (middle-right) | right-aligned: a longer name grows to the left |
| `LEAGUE_CAR_NAME_n_4..6` | x 0.28, w 0.13 (left of names 1-3, right of `CURRENTLY RACING`), same rows; `anchor="6"` | only groups of more than three cars; best fit shrinks long names |
| `LEAGUE_UNLOCK_FRAME_2/3` (with its text and lock icon) | moved from `LEAGUE_IMAGE_n` into the row's `GuiScissorRect`, right after the six names; x 0.37, y 0.72, w 0.60, h 0.23 (ending at 0.97 / 0.95) | under the names, right of the counter, drawn over the photo |

v6's `.gui`: 73,041 bytes, md5 `c1cb28a93360196431819435ab09b395`. `--version 5` builds v5 (`9d86b587…`).

## v7 (default): one column of six names
The v6 test (2026-11-24) had six F1 cars in A. Names 4-6 sat in v6's
second column (x 0.28, w 0.13): best fit shrank them to unreadable, and
they ran over "CURRENTLY RACING". Tom chose option 1: one right-aligned
column of up to six, as EA's 2018 card.

| Element(s) | Change | Why |
|---|---|---|
| `LEAGUE_CAR_NAME_n_1..6` | x 0.30, w 0.67 (0.30-0.97 of the clip rect, right of the `CURRENTLY RACING` title and the counter), y 0.03 + 0.112·(m−1), h 0.105, `max_pt="16"`; still `anchor="6"` | six readable lines, right-aligned, above the lock banner (0.72) |

A three-car row uses lines 1-3. v7's `.gui`: 73,053 bytes, md5
`a3d42d30c2b3d68e38bb4a86610f6da8`. `--version 6` builds v6
(`c1cb28a9…`).

## v8 (default): a title and three tracks per row
Tom (2026-11-24) asked for each row to show its league's title (such as
"NASCAR 2023") and its three tracks instead of its cars, without the
bottom track strip. Lib `omp-leaguecard@v6` writes label 1 = the title and
labels 2-4 = the tracks, and hides labels 5-6. CC v6.48 sends the titles
and track ids.

| Element(s) | Change | Why |
|---|---|---|
| `LEAGUE_CAR_NAME_n_1` | x 0.30, y 0.02, w 0.67, h 0.24, `max_pt="20"`, `anchor="6"` | the title, larger, at the top right of the row |
| `LEAGUE_CAR_NAME_n_2..4` | x 0.30, w 0.67, y 0.27 / 0.42 / 0.57, h 0.15, `max_pt="15"`, `anchor="6"` | three track lines; the same box and size in every row, so the three rows read alike |
| `LEAGUE_CAR_NAME_n_5..6` | x 0.30, y 0.72, w 0.67, h 0 | never shown by lib v6 |
| `TRACK_INFORMATION` | stays in the hidden copy (as v2); no `PRR_TRACK_BG` | the strip is dropped; 14.0.1 still fills these labels by id, so they must exist |
| `FRAME_LEAGUE` | y 0.13, height 0.87 (v3-v7: 0.76) | the rows take the strip's space |

The boxes are taller than v7's (0.15 instead of 0.105). In v7, B's and
C's short names came out smaller than A's long ones at the same `max_pt`.
That is not explained yet (`analysis/gui-format.md`, "How GuiLabel fits
text"); the taller boxes leave each line room for its full size.

**With lib v5** (cars), the first car would show in the title line and
cars 5-6 not at all, so use v8 only with lib v6. v8's `.gui`: 73,523
bytes, md5 `2a2db995b51dcaca990f3e8131f6b2a0`. `--version 7` builds v7
(`a3d42d30…`).

## v9 (default): the invite button, top right
On v8 (2026-11-25), Tom found the friend invite button missing and asked
for it in the free space at the header's right end. It is today's own
button, already in the hidden copy.

| Element(s) | Change | Why |
|---|---|---|
| `INVITE_FRIEND` (id 1548907137, with `INVITE_FRIEND_BUTTON` 0x5c527279, "INVITE" / "UP TO 7 FRIENDS") | moved from the hidden copy to `FRAME_HEADER`'s last child: x 0.81, y 0.08, w 0.18, h 0.84 of the header | the header's timer ends at 0.25 and its rating items and messages at 0.73; today's card had it at its top right too (x 0.81, w 0.17) |

**No lib change.** The card's tap handler sends `INVITE_FRIEND_BUTTON`'s id
to 14.0.1's own invite code (0xa9b5c8), as today's card does. The lib
tap hook passes that id through (`omp-leaguecard` v1+; the lib test's
invite case). v9's `.gui`: 73,506 bytes, md5
`8ecc6989fee6e7ffe3c1f30de2bae225`. `--version 8` builds v8
(`2a2db995…`).

## v10: the tab bar with ROOMS
Issue #1109, C-tab, site-page variant (Tom, 2026-11-25/26, for b62). A new
file next to the card; the card is v9's byte for byte. Read only by lib
`omp-leaguecard@v7`, which loads it in place of EA's tab bar and opens the
Rooms page when ROOMS is tapped.

Source: 14.0.1's `online_multiplayer/OnlineMultiplayerTopBarButton.xml`
(root 740 × 418, id 1528959449), from
`game/gui/omp-2018/phone-14.0.1/gui-processed-decrypted/`. EA's file on
the phone is not touched.

| Element(s) | Change | Why |
|---|---|---|
| tab wrapper 1530054866 (`MAIN_BTN` 1529892844, ONLINE EVENT) | x 0, width 0.333333 (was 0.5) | three tabs |
| tab wrapper 1530054867 (`LEADERBOARD_BTN` 1529892854) | x 0.333333, width 0.333334 (was 0.5, 0.5); OFF image `bot_tab_but_dwn_copy.png`, DOWN and DISABLED `bot_tab_but_up.png` (were `tab_but_*_rhs`) | the middle tab: EA's 2018 tab with both corners rounded, 28 × 37, in the 2018 atlas this tool ships; EA's other attributes kept (`STRETCHED_PARALLELOGRAM`, `flip_vertical`) |
| new wrapper 1700000031 after it, a copy of the LEADERBOARD wrapper | x 0.666667, width 0.333333 | ROOMS on the right |
| its button | id 1700000030, `PRR_ROOMS_BTN`; looks 1700000032..34 (`Appearance_OFF/DOWN/DISABLED`), images 1700000035..37 (`tab_but_dwn_rhs.png` OFF, `tab_but_up_rhs.png` DOWN and DISABLED, as EA's right tab) | lib v7 matches the id |
| its label box 1700000038, label 1700000039 | text `GAMETEXT_ROOM`, `forceUppercase` true; the leaderboard icon removed | see below |
| `CONTENT_FRAME`, the root | unchanged | the card and the leaderboard load into it as before |

**The label key.** Tom (2026-11-25): reuse an existing game text key that
reads close to "ROOMS". The game's text (`game/text/decrypted/`) has no
"ROOMS". The candidates:
- `GAMETEXT_ROOM` = "ROOM" (English): the same word, already in
  capitals. **Chosen.**
- `GAMETEXT_PLAYER_ROOM` = "Player Room": longer, and not capitals.
- `GAMETEXT_MENU_MULTIPLAYER_LOBBY` = "LOBBY": a different word.

So the tab reads "ROOM" in English, in the player's language elsewhere.

**No icon.** EA's tabs have an icon after the label. The 2018 atlas has no
picture that fits rooms, so the ROOMS label stands alone (its box's
AutoLayout centres it).

`check` decrypts the file on disk and checks it: three tabs in
`FRAME_HEADER`, in order `MAIN_BTN`, `LEADERBOARD_BTN`, `PRR_ROOMS_BTN`
with their ids; each a third of the width with no gap; each tab's images;
the ROOMS label is `GAMETEXT_ROOM`; `CONTENT_FRAME` and the root are EA's;
every id once.

v10's `PRR_OMPTopBar.gui`: 16,057 bytes, md5
`9e9c41e51144c8f175af1e94aa7c3b4f`. Its card: v9's (`8ecc6989…`).
`--version 9` builds v9 (no tab bar).

**Untested in game:** the three tabs' look at a third of the width (the
labels shrink to fit, `bestFitResizeRect`); whether the game sends a tap
on our third button to the card's tap handler, as it does for EA's two
(the lib assumes it).

## v11 (default): the ROOMS label reads "ROOMS"
Issue #1109 (Tom, 2026-11-27: "ROOMS", not "ROOM"). v10's tab bar with one
attribute changed; the card is v9's byte for byte.

| Element | v10 | v11 |
|---|---|---|
| label 1700000039 (in `PRR_ROOMS_BTN`'s tab) | `text="GAMETEXT_ROOM"` | `text="ROOMS"` |

Everything else in `PRR_OMPTopBar` is v10's (the test checks that the two
decrypted files differ only in that text). `forceUppercase` stays true;
the word is already in capitals.

**Why a literal works.** A `GuiLabel`'s `text` is either a `GAMETEXT_*`
key or literal text (`analysis/gui-format.md`, "Layout format"):
- **Seen in game:** our loading-screen notice is a literal `text` in a
  `GuiLabel` and shows as written (`analysis/splash-screen.md`, 2026-11-08).
- EA's own layouts carry literal text too (`TextEntryPopupLarge`'s
  `Enter your code:`, the loading screen's `LOADING_TIP`), though the code
  overwrites those two.
- The game's text lookup 0x10aa8c8 returns the string itself when it is
  not a key (0x10aa8f4 -> 0x10aa910, `analysis/leaderboard-username.md`);
  our username title relies on it.

So no new attribute or text override is needed. The game text has no
"ROOMS" key (see v10), and overriding an existing key's value would change
it everywhere else the game uses it. The cost: "ROOMS" is English in every
language, where v10's `GAMETEXT_ROOM` was translated.

v11's `PRR_OMPTopBar.gui`: 16,049 bytes, md5
`14dc84df1c1a2160b7ae4e99a2adf295`. `--version 10` builds v10
(`9e9c41e5…`, "ROOM"), the fallback.

**Untested in game:** that the tab reads ROOMS (expected from the above;
the label shrinks the text to fit, as v10's).

## v12 (default): the ROOMS panel `PRR_OMPRooms`
Issue #1109 D1 (Tom, 2026-11-27: "D1 goes ahead as specced"); spec
[analysis/custom-rooms.md](../../analysis/custom-rooms.md) §9.5-9.6. v11's
files unchanged (top bar md5 `14dc84df…`, card v9's), plus a new file
`gui/processed/online_multiplayer/PRR_OMPRooms.gui`, read only by lib
`omp-leaguecard@v9` ("online_multiplayer/PRR_OMPRooms.xml"), which loads it
into CONTENT_FRAME next to the card and the leaderboard.

| Element | Id | What |
|---|---|---|
| root `PRR_OMPRooms` | 1700000100 | `GuiTransform` copied from EA's `OnlineMultiplayerLandingCard_LeaderboardScreen` (740x385, `screen_scaled`) |
| background | 1700000110..114 | that panel's first three children (EA's `OnlineMultiplayerBackground` external in a clip, the white and the black gradient), new ids, `id_string` prefixed `PRR_ROOMS_` |
| `ROOM_ROW_n` (n = 1..5) | from 1700000115 | `GuiComponent`, x 0.02, y 0.02 + 0.164 (n − 1), w 0.96, h 0.15 (row 5 ends at 0.826) |
| `ROOM_BG_n` | | `GuiFillRect` black, alpha 0.55, the whole row |
| `ROOM_NAME_n` | | `GuiLabel`, EuroFont white, anchor 4 (left), max_pt 20; x 0.02, y 0.04, w 0.60, h 0.50 |
| `ROOM_INFO_n` | | the same, colour `omp_header_text_grey`, max_pt 15; y 0.54, h 0.42 |
| `ROOM_PLAYERS_n` | | white, anchor 0 (centred), max_pt 20; x 0.63, y 0.10, w 0.14, h 0.80 |
| `ROOM_JOIN_n` | 1700000100 + n | `GuiButton` in the style of today's `INVITE_FRIEND_BUTTON` (one OFF look, `common/btn_facebook_logout.png` STRETCHED_BORDER, Conduit_Bold grey label); label `GAMETEXT_JOIN` ("JOIN", a key the game has); x 0.79, y 0.12, w 0.20, h 0.76 |
| `ROOMS_EMPTY` | | `GuiLabel`, literal `No open rooms`, centred, max_pt 22; x 0.10, y 0.36, w 0.80, h 0.14 |
| `ROOMS_SITE` | 1700000106 | the same button style, literal `OPEN SITE`; x 0.79, y 0.85, w 0.19, h 0.12 |

Labels other than the buttons' start empty: the lib fills them on each
redraw and shows or hides the rows and `ROOMS_EMPTY`. Every id is ours
(1700000100 and up) and appears once: the card finds elements by id in
its whole tree, CONTENT_FRAME included, so EA's ids must not appear twice.
`check` decrypts the file on disk and checks the root, the five rows with
their three labels and JOIN button (ids, `GAMETEXT_JOIN`), `ROOMS_EMPTY`
and `ROOMS_SITE`, and that no id repeats.

v12's `PRR_OMPRooms.gui`: 27,713 bytes, md5
`b4a6cd03fa1b2dd63a24bc67e647e6f5`. `--version 11` builds v11 (no panel).

**Untested in game:** the panel's look (EuroFont sizes, the button art
at that size), `GAMETEXT_JOIN` in every language, and that a disabled
(selected) ROOMS tab ignores taps (see the lib page).

## Atlas
EA's 2018 960x640 OMP atlas: 38 images, all 19 of today's included under the same names.
- `sprites.android.atlas`: EA's index with `ver="0"` added to each `<image>`, as 14.0.1's index has.
- `sprites_0.rgb.pvr.z`: unchanged. Format: a 4-byte unpacked size, then zlib, then a legacy PVR v2 texture, 738 × 688 RGBA8888, bottom-up. Today's texture uses the same container.

## Delivery
Put `OUT`'s files in CC's `--asset-update` folder (deploy coordinator).
- v10 adds `gui/processed/online_multiplayer/PRR_OMPTopBar.gui`; only lib
  v7 reads it. v11 changes only that file (new md5), so the asset update
  replaces it on phones that have v10's.
- v12 adds `gui/processed/online_multiplayer/PRR_OMPRooms.gui`; only lib
  v9 reads it. The other four files are v11's.
- The atlas changes nothing on today's card: same images, same names.
- The `.gui` is read only by the stage-2 lib patch.
- Android only for now (iPhones: once they get our game-data updates).

## Untested
- v3 in game: the two name columns (EuroFont at `max_pt` 20 on the
  photos), the track strip's two lines (today's labels at a new size), and
  the rows at 0.76 of 385 (about 98 units each; EA's were 116).
- Everything in v2, in game: the 385-high rows (the photos fill and crop;
  the letter blocks stretch about 13 % less high), the names' place, and
  today's rating panels in the header.
- Open from the first test: the car name showed a leading `"`
  (`"FORD SHELBY GT50…`). The text comes from `0xc66c10(car, 5, 1)`, the
  call today's card makes. Does today's card show the same quote for that
  car?
