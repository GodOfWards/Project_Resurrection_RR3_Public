# Daily races (research, 2026-11-09)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #439 (player documentation, section 1.3). Static analysis of the
develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) and of the develified
`data/daily_races.bin.nct`. Nothing patched or tested in game. "Inferred"
marks what the code suggests but was not followed to the end.

## Short answer

- RR3 14.0.1 has a **Daily Race** feature of its own: a `DailyRace` singleton
  (`src/Career/DailyRace.cpp`), a main-menu tile (`main_menu/daily_race_tile.xml`)
  and a card (`daily_race/daily_race_card.xml`, `DailyRaceUI.cpp`,
  classes `DailyRaceGuiBase`, `DailyRaceCard`, `DailyRaceMainMenu`).
- It is **not** "Daily Rewards". That is the store's daily Gold reward: the
  debug menu's `Daily Rewards|` setup call (`0xe2cc1c`, "Reset Daily Reward
  Count") and `Store|Start daily Gold reward` / `Store|Clear all daily rewards`.
  The limited debug menu hides all of them.
- **Data:** `daily_races.bin` names one career stream, **1591 "1300
  Dailyrace"** (7 tiers, 3 events each). The game picks **today's tier
  from its own clock**: day number modulo 7. No server schedule, no
  `jobs.bin`, no date window.
- **Gate:** server variable `DailyRaceEnabled`, which counts as on when the
  server doesn't send it, and game-mode feature bit 86.
- **In our builds:** never tested or reported. Statically nothing blocks it.

## 1. `data/daily_races.bin.nct`

Loaded by the static data loader `0x13dd2f0` (tag `dlrc`, string at
`0x13dd484`; see [championship-data.md](championship-data.md) §1).
Develified file: 124 bytes, decrypted with `tools/rr3_nct.py`. Decoded by
hand (flat little-endian, offsets in the decrypted file):

| Offset | Value | Meaning |
|---|---|---|
| `0x00` | `10 00 00 00` `dlrc` | header and tag |
| `0x30` | `0x3c` (60) | not identified |
| `0x34` | `0x637` (**1591**) | career stream id |
| `0x38` | `4` | not identified |
| `0x3c` | len 43, `events/daily_race/regular/[0]_track_[1].png` | card image template |
| `0x6c` | len 8, `MainMenu` | where the tile shows (inferred) |

One entry only. `tables/event-index.csv` (opened by path) has stream 1591
as `SERIES_TITLE_1300_DAILYRACE`, "1300 Dailyrace", events 80738–80758:

| Tier | Track |
|---|---|
| 122688 | Brazil Noon |
| 122689 | Le Mans Circuit Night (event 2: Le Mans Bugatti Circuit Night) |
| 122690 | Bathurst |
| 122691 | Singapore afternoon |
| 122692 | Hockenheim GP |
| 122693 | Spa |
| 122694 | Silverstone GP |

Each tier has 3 events: types 9, 1 and 2 (the event-index `type` column).
`events.dat` also holds older daily streams (593 "Dailyrace F1", 720, 733,
793, 794, 800, 801, 868, 896, 1012, 1112, 1170, 1188, 1218, 1317, 1356, 1366,
1524, 1558). Only 1591 is listed in `daily_races.bin`, so only it is used
(inferred: `DailyRace::InitialiseEvents` builds its stream map from that
list).

## 2. Which race is today's

| Address | What |
|---|---|
| `0x9a29xx..0x9a2b5c` | `DailyRace::InitialiseEvents`: builds a map stream id → career stream (node key `+0x20`, stream `+0x28`). Empty → log "DailyRace: There are no Daily Race streams loaded" (`DailyRace.cpp:99`) |
| `0x9a2cb4` | day number: `0x14163f4(…, 1)` (the game's time) × `0xc22e4507` >> 48 = **time / 86400**, stored at `+0x20` |
| `0x9a2810`, `0x9a2cfc` | current tier: look up the stream, `n = 0xc6c0f0(stream)` (tier count), **tier = day % n**; then `0xc6ba44` / `0xc6f1bc` get the tier's event. No tier → "DailyRace: Current Tier is not defined" (`DailyRace.cpp:140`) |
| `0x9a2e38` | `m_nLastPlayedEventId` saved |
| `0x9a2ee0..0x9a30a8` | developer window: "Stream Id", "Total Tier Count", "Current Day Index: %d (%d %% %d)", "Go To Tier", "Last Played Event Id", "No Active Daily Race Stream", "Reset" |

So the race changes at 00:00 UTC every day, on the game's clock. With
Override Server Time YES (our default) that is the phone's clock plus the
debug menu's Server Time Offset ([debug-menu.md](debug-menu.md), "Time
submenu"); Pin date (`settings@v5`) freezes it. Which weekday maps to which
tier follows from day 0 = 1970-01-01 (not checked in game).

## 3. The gate

`0x9a2488`:

1. `ServerVariableService::GetString("DailyRaceEnabled", default "1")`
   (`0x9a2530` → `0x13c2654`; service in GOT `0x1f6d7a8`,
   [details/community-screen-details.md](../docs/details/community-screen-details.md) §3).
   The default is 1: **with no such variable, daily races are on.**
2. If the value is 1: `0xcfea60(game-mode holder, 86)`, feature bit 86 of
   the game-mode feature set ([leaderboard-username.md](leaderboard-username.md):
   bit n of the mode object's set, or of the default set at `0x1f9c290`).
   Whether bit 86 is on in normal play was not traced.

**Server variables in our setup.** `rr3_cc_server.py` does not answer
subsync **10712** (server variables). The reply parser keeps the map when the
reply is empty, so a phone keeps whatever it saved in `vars.dat` from EA's
server, if it ever got one. If that cache holds `DailyRaceEnabled=0`, the
feature stays off.

**Caveat for a fix:** a 10712 answer **replaces every server variable**
(the parser clears the map first), so a CC answer that only sends
`DailyRaceEnabled=1` would drop all the others (`PingServer*`, `OMP_*`,
community links, …). See community-screen-details §3.

## 4. Open

1. In game: does the daily race tile show on the main menu, and does it
   change at 00:00 UTC? (Not tested on any build.)
2. If it doesn't: the phone's `vars.dat` (`DailyRaceEnabled`), then feature
   bit 86.
3. Rewards, unlock level and the meaning of the `daily_races.bin` values 60
   and 4: not traced.
4. Which caller reads `0x9a2488` and where the tile is hidden
   (`0xa34b98`, `main_menu/daily_race_tile.xml`): not traced.
