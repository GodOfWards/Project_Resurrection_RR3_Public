# Weekly Time Trials offline (lib date shift)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #194 (design #191, research #190). Tool: `tools/rr3_wtt.py`. Details:
[details/weekly-time-trial-details.md](details/weekly-time-trial-details.md).
Research: [analysis/weekly-time-trial.md](../analysis/weekly-time-trial.md).

**Status:** written 2026-11-03, emulator check only
(`tools/tests/rr3_wtt_test.py`). v2 (`wtt@v2`) is in b51, b52 (handed out
2026-11-07) and b53. Not tested in game. The same schedule also reaches
every Android phone without the patch: the served `events.dat` (Road to
Daytona plan, `rr3_wtt_dates.py`), live for everyone since 2026-11-05
(server-box.md). WTT races are stock since `rr3_omp.py`
`stock@v2` (#325, [multiplayer.md](multiplayer.md)); Watch Replay:
[competition-ghosts.md](competition-ghosts.md) (#392).

**v2 (2026-11-04, design #306)** also moves the other limited-time series and
uses another cave: [limited-time-series.md](limited-time-series.md). This page
describes v1 (`--version 1`); the WTT part is the same in v2.

## What it does

The game's `data/events.dat.nct` already holds EA's 384 Weekly Time Trials,
one a week from 2018-08-21 to 2025-12-15. They are all in the past, so none
shows. This patch replays them in the original order from a new start date:
by default week 1 (Spa) starts on **Tuesday 2026-11-17 00:00 UTC**, and the
cycle runs to about March 2034.

The dates are moved by a whole number of weeks (430 by default) while the
game loads the events, so everything that shows a WTT sees the new dates.
The original changeover (Tuesday 00:00 UTC), EA's occasional Monday 20:00
handovers and the three-part Le Mans week stay as they were. Each week keeps
its own event id, so each has its own leaderboard.

Only WTTs that ended by 2025-12-15 20:00 UTC (EA's last one) are moved.
Other limited-time series keep their dates, and so does any WTT dated later.
That later case is for the planned server schedule (#191, part B): an
`events.dat` with our own WTT dates from our CDN is used as written, and this
patch is the fallback for phones that never got it.

Everyone gets the same week, since it follows the clock (server time by
default with `rr3_debug_menu.py` `settings@v4`).

## Use

```sh
python3 tools/rr3_wtt.py check LIB
python3 tools/rr3_wtt.py patch IN OUT                       # week 1 on 2026-11-17
python3 tools/rr3_wtt.py patch IN OUT --start 2027-01-05    # another Tuesday, for testing
python3 tools/rr3_wtt.py patch IN OUT --restore             # develified back
```

`--start` must be a Tuesday after 2025-12-15 and no later than 2030-09-24
(the game keeps times in 32 bits until 2038). Works with every other patch
tool (no shared addresses, `tables/lib-patch-sites.csv`). It uses the code
cave at 0x1b4ff08 (zero padding, nothing to switch off first); v2 uses
0x1584450 instead ([limited-time-series.md](limited-time-series.md)).

## Test 2: does an edited `events.dat` load? (#191, part B)

`tools/rr3_wtt_dates.py` (v1) lists the WTTs in an `events.dat.nct` and
moves one of them. It changes 8 bytes (that WTT's start and end) and keeps
the file encrypted. Check: `tools/tests/rr3_wtt_dates_test.py` (made-up
file). **Works in game** (Tom, 2026-11-03): the moved WTT shows with its
leaderboard, the game keeps the edited file, and a race pays the 1,000 VP.

Close the game first. In Termux (`D` is the game data folder):

```sh
D=/sdcard/Android/data/com.ea.games.r3_row/files/.depot/data
./rish -c "cp $D/events.dat.nct /sdcard/Download/events.dat.nct.orig"
cp ~/storage/downloads/events.dat.nct.orig ~/rr3/
python3 tools/rr3_wtt_dates.py list ~/rr3/events.dat.nct.orig | head
python3 tools/rr3_wtt_dates.py now ~/rr3/events.dat.nct.orig ~/rr3/events.dat.nct --event 82870
cp ~/rr3/events.dat.nct ~/storage/downloads/events.dat.nct
./rish -c "cp /sdcard/Download/events.dat.nct $D/events.dat.nct"
```

Start the game. Event 82870 (Nürburgring GP, the b42 test week) should show
as the WTT card, with about 6 days left, without the debug menu. Put the
original back afterwards:

```sh
./rish -c "cp /sdcard/Download/events.dat.nct.orig $D/events.dat.nct"
```

If the game finds the file changed and downloads it again, or says it
can't load events, that is a result too: send the logcat.

## Server schedule (#191 part B, #292; works in game since v5.32, 2026-11-03)

The schedule itself can come from our server, so it can change without a
build:

1. Make the file from EA's `events.dat.nct` (`rr3_wtt_dates.py` v2): all
   weeks from a Tuesday, then pin single weeks to other dates if wanted.
   Every WTT must end after 2025-12-15 20:00 UTC, or the lib patch above
   moves it again.

   ```sh
   python3 tools/rr3_wtt_dates.py shift events.dat.nct.orig events.dat.nct --start 2026-11-17
   python3 tools/rr3_wtt_dates.py set events.dat.nct events.dat.nct --event 82870 --start "2027-05-25 00:00"
   ```

   **Planned weeks (v3, `plan`):** the schedule is built from
   [tables/wtt-plan.csv](../tables/wtt-plan.csv): clean Tuesday-to-Tuesday
   weeks from 2026-11-17, the weeks in the file get their WTT (real races,
   [real-races.md](real-races.md), cars in
   [analysis/wtt-cars.md](../analysis/wtt-cars.md)), every other week the next
   unused WTT in EA's order. First pins (Tom, 2026-11-03): Daytona 24h
   2027-01-26 (34434), Le Mans 24h 2027-06-08 (78216), Italian GP 2027-08-31
   (79349). **Road to Daytona** (Tom, 2026-11-04): every week from
   2026-11-17 to Daytona is planned (F1 finale weeks, endurance classics,
   two slower road-car weeks at Christmas and New Year, then three Daytona
   weeks: GTLM, GTD, DPi); the table lists each week's cars. **Extra week
   2026-11-10** (Tom, 2026-11-09): 74842, Laguna Seca (Gallardo LP560 GT3,
   718 Cayman GT4 RS, McLaren F1 GTR; EA ran it the same week in 2023), so
   the plan now starts 2026-11-10, and the test week 82870 ends at
   2026-11-10 00:00 (it was kept until 2026-11-16 18:05).

   ```sh
   python3 tools/rr3_wtt_dates.py plan game/data/events.dat.nct ev1.nct --start 2026-11-10
   python3 tools/rr3_wtt_dates.py set ev1.nct ev2.nct --event 82870 --start "2026-11-02 18:05" --end "2026-11-10 00:00"
   python3 tools/rr3_wtt_dates.py lts ev2.nct events.dat.nct          # md5 1dea66e9f6bc85eff9e80dc5c214641c
   ```

   The file served from 2026-11-05 (md5 `28a49453…`) was the same steps
   with `plan` from 2026-11-17 (no 2026-11-10 row) and 82870 `--end
   "2026-11-16 18:05"`. `set` after `plan` leaves 82870's own plan week
   (2033-08-16) without a WTT.

2. On the server box: put it at `assets/data/events.dat.nct` and start
   `rr3_cc_server.py` (v5.31+) with `--asset-update assets`
   ([cloudcell-test-server.md](cloudcell-test-server.md), "Asset updates").
3. devel's Caddy sends `/rr3/live/asset_list_updates*` to our server (once).

Each phone then checks at its next start (subsync 10449), downloads the
file if it changed and restarts the game to load it, like a car download.
Not known yet: whether the base list's entry for `events.dat` makes the
game fetch EA's copy back (#292).

## On the PRR site (#362)

CC v6.15 answers the live week's board, last week's winner and every past
week's board at `/prr/api/wtt`, `wtt/weeks` and `wtt/<event>`, from the
prize table (`--prize-events`) and the stored times, for the home-page
card (`tools/prr_site/wtt-card.html`) and the dashboard's WTT tab
([prr3-site.md](prr3-site.md))
([community-leaderboard-server.md](community-leaderboard-server.md),
"WTT board on the site"). Untested on the box.

## Car swap test (#191, not tested in game)

A WTT's allowed cars are a list in its tier ([analysis/wtt-cars.md](../analysis/wtt-cars.md)).
`rr3_wtt_dates.py` v4 `cars` replaces it, for example with the five OMP GTE
cars (`OMP_V1010_TOURNAMENT_005`) on the Nürburgring WTT:

```sh
python3 tools/rr3_wtt_dates.py cars events.dat.nct events.dat.nct.gte --event 82870 --cars 299,350,351,349,332
```

More or fewer cars than before changes the file size; that is the untested
part. Test it on one phone (as test 2), never first on the server: every
phone downloads the server's file.

## Not known yet

- Whether a shifted WTT behaves like the debug menu's Set Active (b42 test:
  card, upload, VP and leaderboard worked).
- Rewards: the gold strip needs the server's reward bands **and** the 10781
  prize list (#193, confirmed 2026-11-05). Coded in CC v5.76 (8 bands,
  prize list from `rr3_wtt_dates.py prizes`,
  [cloudcell-test-server.md](cloudcell-test-server.md#wtt-gold-prize-list-and-reward-bands-v576-issue-193));
  not tested in game.
