# OMP league card: EA's 2018 C / B / A card (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Until August 2018 the Online Multiplayer screen showed three leagues, C, B
and A, each a row with its cars, a "currently racing" counter and, while
locked, "finish X more races". EA replaced it with one card, but the game
data and the lib still have most of it. Issue #961 brings it back on
Android in three parts:

1. **Game data** (this page, `tools/rr3_omp_leaguecard_data.py` v1):
   - **EA's own 2018 card layout**, still in today's game data, saved as
     our file `online_multiplayer/PRR_OMPLeagueCard.gui`;
   - **EA's 2018 OMP art** (row photos, letter blocks, counter digits),
     recovered from RR3 v6.2.0 game data
     (game/gui/omp-2018/).
2. **Lib patch** (`tools/rr3_omp_leaguecard.py` v1, `omp-leaguecard@v1`):
   loads that card instead of today's, fills the three rows and handles
   taps on them. Needs `omp-league@v1` (`rr3_omp_league.py`).
3. **Server** (`rr3_cc_server.py` v6.36): each league's cars, player count
   and lock state, and the league tapped on the card.

Since data v10 and lib v7 the OMP screen also has a **ROOMS tab** (issue
#1109): a third tab next to ONLINE EVENT and LEADERBOARD that opens the PRR
site's Rooms page in the game's browser (below). Since data v12 and lib v9
(issue #1109 D1) the ROOMS tab shows a **native room list** instead: up
to five custom rooms from CC, each with a JOIN button that opens the
game's own invite popup (no browser, no restart).

## The game data (v12)
`rr3_omp_leaguecard_data.py build OUT` writes four files in the layout
that `rr3_cc_server.py --asset-update DIR` sends to phones:

| File (game path under `files/.depot/`) | What |
|---|---|
| `gui/processed/online_multiplayer/PRR_OMPTopBar.gui` | v10: EA's tab bar with three tabs (ONLINE EVENT, LEADERBOARD, ROOMS) |
| `gui/processed/online_multiplayer/PRR_OMPRooms.gui` | v12: the ROOMS tab's panel (five room rows, "No open rooms", OPEN SITE) |
| `gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui` | EA's card with our small changes (below), encrypted like every layout |
| `gui_assets/960x640/online_multiplayer/sprites.android.atlas` | EA's 2018 OMP atlas index (38 images) |
| `gui_assets/960x640/online_multiplayer/sprites_0.rgb.pvr.z` | its texture, EA's file unchanged |

Changes to EA's card:
- **Car names** become plain text labels, as 14.0.1 writes them. EA's
  positions are kept.
- **Header: timer, rating and reward** (Tom: no prize list). EA's rating
  and reward labels take the ids of today's, so the game fills them as it
  does today. They get titles ("CURRENT RATING", "REWARD") and a Gold icon.
- **The timer** starts empty; the lib patch fills it. **Locked rows** say
  "LEAGUE LOCKED" in the game's own text.
- **Removed:** the tutorial bubbles and an old embedded leaderboard
  (14.0.1 has its own leaderboard tab).
- **Today's card is kept inside, hidden** (a zero-size frame): the game's
  own code still finds every element it fills on today's card, so it can't
  trip over a missing one.

**v2 (first in-game test, b60-alpha on member 1001, 2026-11-20):** v1 was
EA's card at its own 740×480 size in today's 740×385 slot. It covered
today's ONLINE EVENT / LEADERBOARD tabs, which still took the touches. The
car names were clipped at the right edge. CURRENT RATING and REWARD stayed
empty. v2 fixes these:
- **Today's size:** 740×385 under today's tabs. Tom chose to keep today's
  tabs, so EA's footer tabs (EVENT SELECT / LEADERBOARD) and the black
  "ONLINE MULTIPLAYER" bar above the header are removed.
- **Car names** move out of the row photo (which scales itself past the
  visible edge) into the row's frame.
- **Today's RATING PENDING / UPDATING panels** move into the header, where
  the rating and reward go. The game writes those two values only when
  today's card would show them; otherwise it shows one of these panels.

**v3 (Tom: option a, keep today's tabs):**
- A on top, C at the bottom.
- Car names in two columns of three, inside the photo area, with a font
  size cap, gaps between lines and a right margin. v2's six stacked lines
  overlapped and touched the colour bar.
- A **track strip** at the bottom, where EA's footer was: current track
  and variant, the time to the next track, and the next track and
  variant. These are today's own labels; the game fills them as on
  today's card.

**v4 (b61-stable test):**
- **Track strip:** a dark band behind it, and the text shrinks to fit. In
  v3 the track names ran past their boxes and off the card's panel, and the
  countdown was faded.
- **Header before your first race:** it shows today's "RACE NOW TO EARN
  GOLD!" message instead of nothing.

**v5 (b61-stable test with v4):** the header shows either the rating and
reward, or one message ("RACE NOW TO EARN GOLD!", "RATING PENDING",
"UPDATING"), never both. In v4 the "CURRENT RATING" / "REWARD" titles and
the Gold icon stayed over the message. The titles, icon and values now sit
in today's own rating panel, which the game hides whenever it shows a
message.

**v6 (Tom, on the v5 build):** the car names are right-aligned against the
right side of the card, so a longer name takes more room to the left. The
"FINISH X MORE RACES" banner moves to the bottom right of a locked row,
under the names; in v5 it covered names 2-3 and "CURRENTLY RACING".

**v7 (Tom: option 1):** up to six car names in one right-aligned column,
as EA's 2018 card had them. In v6, names 4-6 sat in a narrow second
column, too small to read and over "CURRENTLY RACING" (A had six F1 cars).
A three-car row uses the top three lines.

**v8 (Tom, 2026-11-24):** each row shows its league's title (larger) and
its three tracks, filled by lib v6. The bottom track strip is gone and
the rows take its space. The three rows use the same boxes and sizes.
Use v8 only with lib v6: with lib v5, the first car would sit in the
title line. Not tested in game.

**v9 (Tom, on v8):** the friend invite button (today's own, "INVITE / UP
TO 7 FRIENDS") is back, in the free space at the header's right end. Its
tap opens the game's own invite screen, as on today's card; no lib
change. Not tested in game.

**v10 (Tom, 2026-11-26, for b62; issue #1109):** a new file,
`PRR_OMPTopBar`: EA's tab bar (`OnlineMultiplayerTopBarButton`) with
three tabs, each a third of the width.
- ONLINE EVENT stays on the left.
- LEADERBOARD moves to the middle, drawn with EA's 2018 middle-tab art
  (in the atlas we already ship).
- **ROOMS** is on the right. Its label reuses the game's own text key
  `GAMETEXT_ROOM`, so it reads **"ROOM"** (the game has no "ROOMS"
  text; Tom chose an existing key). It has no icon.

The card itself is v9's, byte for byte. EA's own tab bar file is
untouched, so a build without lib v7 keeps today's two tabs. Not tested
in game.

**v11 (default; Tom, 2026-11-27; issue #1109):** v10 with the ROOMS tab
reading **"ROOMS"**. The label's text is the literal word `ROOMS`, not a
game text key: the game shows a label's text as written when it is not a
key (seen in game with our loading-screen notice). Game data only, no
lib change: phones get it by CC's asset update. "ROOMS" is English in
every language (v10's key was translated). If the tab shows blank or
something else, `--version 10` writes v10's file ("ROOM") again. Not
tested in game.

**v12 (default; Tom, 2026-11-27; issue #1109 D1):** v11, plus the ROOMS
tab's panel `PRR_OMPRooms` (740x385, the leaderboard panel's size and
background):
- five rows, each with the room's name, a line under it (track, laps,
  class, start: "in 25 min", "when full"), the players ("3/8") and a
  **JOIN** button (the game's `GAMETEXT_JOIN`);
- "No open rooms" when there are none, and an **OPEN SITE** button (the
  Rooms page, logged in) under the rows.

Lib v9 loads it and fills it; without lib v9 the file is never read.
Not tested in game.

`--version 1` to `--version 11` still build the old layouts, byte for byte
(versions before 10 write no tab bar, before 12 no rooms panel; 10 = the
"ROOM" label).

**Safe on its own:**
- The new atlas has all of today's images under the same names, so
  today's card looks the same with it.
- Only a build with the stage-2 lib patch loads `PRR_OMPLeagueCard`, and
  only lib v7 loads `PRR_OMPTopBar`, only lib v9 `PRR_OMPRooms`.

**iPhones:** later, once iPhones receive our game-data updates.

Every step and every changed element:
[details/omp-league-card-details.md](details/omp-league-card-details.md).

## The lib patch (v9)
`rr3_omp_leaguecard.py patch IN OUT` changes ten words and fills five
code caves (0xfed86c..0xfede68, 0xfed7c4, 0xfed7f8, 0xfecaa8, 0x11517a4):
- the card loads `PRR_OMPLeagueCard` instead of today's layout;
- every redraw fills each row: its cars (up to six names), its "currently
  racing" counter (four spinner digits), its lock state (grey letter
  block, "LEAGUE LOCKED") and the timer ("4d 8h 12m");
- a tap on an open row stores that league and starts Race Now in it (the
  `omp-league@v1` cave reads it); a locked row does nothing; EVENT SELECT
  and LEADERBOARD act like today's tabs; the invite button works as
  before.

**v3 (b60-alpha test, 2026-11-20):** on v2 no row or footer button did
anything. The card's tap handler sorts ids in two branches, and EA's
2018 buttons (low ids) end in the branch v1/v2 didn't hook (0xa9b574). v3
hooks it too. Use v3 with data v2.

**v4 (Tom: "go ahead with the finish X more races text"):** a locked row
says how many races are left, as EA's 2018 card did:
- "FINISH 7 MORE RACES IN C LEAGUE" on B, "… IN B LEAGUE" on A, in the
  player's language (the game's own text);
- "FINISH 1 MORE RACE …" for one;
- "LEAGUE LOCKED" when the server sends no count.

**v5 (b61-stable test):** the car names show correctly. v1-v4 printed the
game's string object instead of its text, which put a stray `,` or `"`
before short names and a `1` in place of long ones.

**v6 (Tom, 2026-11-24, option A):** each row shows its league's title
(such as "NASCAR 2023"), then its three tracks in the player's language,
instead of its cars. Titles and track ids come from CC v6.48. Lib v6
also stops the game using 10536 field 18 as a sponsorship name at race
start; CC always sent it empty, so races start as before. Without CC
v6.48 (or with `--omp-card-tracks-build` off), the rows show empty title
and track lines. Needs the data v8 layout (title line, three track
lines). Not tested in game.

The count comes from CC v6.46+ (field 41's spare bytes). The code is in a
new code cave, 0x11517a4.

**v7 (Tom, 2026-11-26, for b62; issue #1109):** the **ROOMS tab**.
- The OMP screen loads our tab bar `PRR_OMPTopBar` (data v10). Without
  it (no game data yet), it loads EA's, and today's two tabs show.
- A tap on ROOMS opens `https://site.example.org/rooms` in the game's own
  browser, the one the debug menu's PRR Website uses. The page opens
  without login, so it shows public rooms. The OMP screen stays on the
  tab it was on; Back in the browser returns to it.
- `--rooms-url URL` sets another page at patch time (at most 127
  characters, with a host; #1372). `check` shows the URL.
- The page is opened by one small routine, so it can later be swapped for
  `prr-login`'s logged-in opener (open question in #1109).
- Every other tap works as in v6.

Joining a room from that page in the game's browser is the open question
in #1109: the page's Join needs a game restart for now.

Not tested in game. `--version 6` writes v6.

**v8 (Tom, 2026-11-26, for b62; issue #1109, analysis/custom-rooms.md
§8.4):** the ROOMS tab opens the site **logged in**, straight on the Rooms
card, through `prr-login@v5`'s `login_rooms` (needs `rr3_prr_login.py` v5
in the lib; the tool refuses v8 without it). Without a member id yet or
without `prr_secret.dat`, it opens the public page as v7. With
`news-poll@v1` ([news-poll.md](news-poll.md)), a room joined on that page
shows its popup when the browser closes, without a restart. Not tested in
game. `--version 7` writes v7.

**v9 (default; Tom, 2026-11-27; issue #1109 D1, analysis/custom-rooms.md
§9):** the ROOMS tab shows **the room list** (data v12) in the OMP screen
itself:
- A tap on ROOMS shows the panel in place of the card or the leaderboard
  (ONLINE EVENT and LEADERBOARD switch back) and asks CC for a fresh
  schedule at once; the rows update when the answer lands (within about
  a second). Tapping ROOMS again from another tab refreshes the list.
- Each row: the room's name, track, laps, class and start, and the
  players. **JOIN** opens the game's own invite popup (ONLINE
  MULTIPLAYER, the room's name and start, ACCEPT); ACCEPT goes to car
  select and the room's lobby, as a friend invite does. A room that
  hasn't opened yet has no link, so its JOIN does nothing.
- **OPEN SITE** opens the Rooms page logged in, as v8's tab did (details,
  private rooms).
- Without `PRR_OMPRooms` on the phone (old game data), the ROOMS tab
  opens the site, as v8.

It needs a new code cave (0xfedf4c, an unreferenced benchmark-table
filler, checked unused) and grows the OMP card object by 16 bytes. Needs
`rr3_prr_login.py` v5, as v8. Not tested in game. `--version 8` writes v8
(b62's: the ROOMS tab opens the site).

**Without the data** (not downloaded yet, a failed download, a fresh
install), v2 shows **today's card**, with the player's own league's cars
and racing count. **v1 crashed** at the main menu in that case (b59-alpha,
2026-11-19), so v1 must not be built. With the layout but without the 2018
art, the rows show without their images (static; not tested).

Every byte: [details/omp-league-card-lib-details.md](details/omp-league-card-lib-details.md).

**The ROOMS tab needs both halves:** lib v7 and data v10 or later
(v11 since 2026-11-27: the label reads ROOMS). With lib v7
but no data v10, the phone shows today's two tabs. With data v10 but an
older lib, the new file is never read. **The room list** needs lib v9,
data v12 and CC v6.70 with `--omp-rooms-build` (below); lib v9 with older
data opens the site, data v12 with an older lib is never read.
**Android only:** iPhones get no game-data updates, so they get no tab;
they use the site.

## The server (CC v6.36)
Only for builds at or above `--omp-card-build N` (default 0: none yet;
set it to the first build with the lib patch). iPhones (CC v6.65): at or
above `--omp-card-ios-build N` (default 0: none; i15 has the iOS port of
`omp-leaguecard@v6`, PR #1134); they get the same fields, titles and
tracks included, with fields 4-6 from the event's `ios_leagues` (else
`ios_cars` in all three, else `leagues`; from `--omp-groups-ios-build N`,
CC v6.73, an iPhone at or above N gets `leagues` as Android), and their
tap is read too:
- **Schedule (10536):** each row gets its own league in the game's order
  (field 4 = A, 5 = B, 6 = C): that league's car group from the schedule's
  `leagues`, locked or not (since CC v6.47; v6.36-v6.46 sent the
  player's own league's group while a league was locked). Fields 34-36 = players racing now in A, B, C. Field 41 = which
  leagues are locked for the player (bit 0 = C, 1 = B, 2 = A; a member an
  admin forced into a league sees every other league locked). Since CC
  v6.46 its spare bytes also carry the races left to open B (byte 1) and
  A (byte 2), for the lib's "FINISH X MORE RACES" text (0 = open, forced
  or a guest).
- **Titles and tracks (CC v6.48):** only for builds at or above
  `--omp-card-tracks-build N` (default 0: none; the first build with
  `omp-leaguecard@v6`). Field 18 = the event's `league_titles` as
  `C|B|A` (an empty part for a missing title). Fields 41-43 also carry
  the three leagues' track ids, one byte each (from `league_races`, else
  the event's `races`): field 42 bytes 0-2 = A's three tracks, field 43
  bytes 0-2 = B's, byte 3 of fields 41 / 42 / 43 = C's tracks 1 / 2 / 3.
  Field 18 is the game's sponsorship name at race start; CC sends it
  empty to every other build, and lib v6 turns that use off
  ([analysis/omp-card-leagues.md](../analysis/omp-card-leagues.md),
  "Track names per league on the card").
- **Rooms (CC v6.70, issue #1109 D1):** only for builds at or above
  `--omp-rooms-build N` (default 0: none; the first build with
  `omp-leaguecard@v9`; Android only, and it needs `--omp-card-tracks-build`
  too). Field 18 = the titles, then four parts per custom room:
  `C|B|A|name|info|players|link|…`, at most five rooms (open ones first,
  then by start). Public entries, plus a private entry for its `members`,
  until the entry's window ends. `info` is CC's text ("Spa - 3 laps - B
  League - in 25 min", "… - waits for 8 players" (a room without a start;
  "when full" before CC v7.33), "… - opens in 40 min"); `link` is
  the room's `rr3://` join link while MP holds it open, else empty. Text
  parts are printable ASCII, without `|`, at most 55 characters; a link
  over 127 characters is left out; the field stays under 1,000 bytes.
  Lib v6-v8 read only the first three parts, so they still show the
  right titles.
- **The tap (MemberStatus 10548):** Race Now reports the league. CC makes
  an unlocked league the player's pick and served league before
  matchmaking, so MP puts them in that league's rooms and the race pays
  that league; a locked one is refused (the old league stays). The site's
  league setting shows the same pick.

Other builds and iPhones get the v6.35 answer. Unlocks are as before
(B at 10 finished races, A at 20).

Not tested in game. **Timing:** Race Now sends 10548 at once, before the
car select screen opens, and MP places the player only after the car is
picked, so the new league is stored first (static, plus a 2026-10-21 log
where 10548 came 16.6 s before the phone reached MP;
[analysis/omp-card-leagues.md](../analysis/omp-card-leagues.md) "Does
Race Now's MemberStatus reach CC before matchmaking?").
