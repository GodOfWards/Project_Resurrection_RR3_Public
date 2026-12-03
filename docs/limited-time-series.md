# Limited-time series offline (lib date shift)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Design #306 (research #38, #287). Tool: `tools/rr3_wtt.py` v2 (`wtt@v2`).
Details: [details/limited-time-series-details.md](details/limited-time-series-details.md).
Research: [analysis/limited-time-series.md](../analysis/limited-time-series.md),
[analysis/championship-data.md](../analysis/championship-data.md).
Weekly Time Trials (v1 of the same tool): [weekly-time-trial.md](weekly-time-trial.md).

**Status:** `rr3_wtt.py` v2, `rr3_championships.py` v1 and `rr3_quests.py` v1
written 2026-11-04 (`rr3_quests.py` v2, 2026-11-09: whole weeks from
Tuesdays, #574; `rr3_wtt_dates.py` v8 `open`, 2026-11-12: every plain and
Seasons LTS open for good, #651); checks only (`tools/tests/rr3_wtt_test.py`,
`tools/tests/rr3_championships_test.py`, `tools/tests/rr3_quests_test.py`).
Not tested in game. Live for everyone on Android since 2026-11-05 as
served files (`events.dat`, `championships.bin`, `jobs.bin`; next
section); `wtt@v2` is also in b51, b52 (handed out) and b53. iPhones get
no asset update (CC v5.66), so no LTS, Seasons rounds or quests there.

## What it does

`data/events.dat.nct` holds 805 limited-time series (LTS) from 2016 to
2025 ([analysis/lts-schedule.csv](../analysis/lts-schedule.csv)). They are
all in the past, so none shows. v2 replays them from new start dates by
moving their dates while the game loads the events, in three groups:

| Group | Records | Default | Shift |
|---|---|---|---|
| Weekly Time Trials | 384 | EA's week 1 (2018-08-21) on Tue 2026-11-17 | 430 weeks (as v1) |
| Plain LTS (no round) and Time Trial Competitions | 295 | EA's first LTS (2016-03-10) on 2026-11-17 | 3904 days |
| Seasons LTS (plain LTS tied to a championship round) | 115 | `2021_ROUND_1` (2021-01-06) on 2026-11-17 | 2141 days |

Each group keeps EA's order, lengths and overlaps (at most 4 plain/TTC
series at once; Seasons LTS live in the Seasons hub and don't count).

Not moved (11):
- the community LTS (Maplethorpe Veyron, 2017): it needs a server reply;
- the 10 F1 2023 team series: they have no end date and are already
  "always live" (a flag in the record);
- anything that ends after EA's last series (WTT 2025-12-15 20:00 UTC,
  others 2025-12-21 00:00 UTC): those would come from our own files and
  are used as written.

**Seasons LTS also need the rounds.** A Seasons LTS is a 7-day timer the
player starts from its round in the Seasons hub, and the rounds are in
`data/championships.bin`, all in the past too. They come back with a served
`championships.bin` whose round dates are moved by the same 2141 days
(design #306 B), made by `tools/rr3_championships.py` (below). Without it,
Seasons LTS stay off.
Plain LTS, TTC and WTT don't need it.

Featured quests come back separately, with a served `jobs.bin` made by
`tools/rr3_quests.py` (below; design #306 C).

## Use

```sh
python3 tools/rr3_wtt.py check LIB
python3 tools/rr3_wtt.py patch IN OUT                  # v2, all three on 2026-11-17
python3 tools/rr3_wtt.py patch IN OUT --lts-start 2026-12-01 --round-start 2026-12-01
python3 tools/rr3_wtt.py patch IN OUT --version 1      # v1: WTTs only
python3 tools/rr3_wtt.py patch IN OUT --restore        # develified back
```

- `--start` (WTT): a Tuesday after 2025-12-15, up to 2030-09-24.
- `--lts-start`: any day after 2025-12-21; `--round-start`: any day after
  2026-01-26 (EA's last round end). Both must keep the last series before
  2038-01-19 (32-bit times).
- `--round-start` must match the served `championships.bin`.

`check` and `rr3_build.py patches` report
`wtt@v2=2026-11-17+lts=2026-11-17+rounds=2026-11-17` (v1: `wtt=2026-11-17`).
A patched lib can be patched again with other dates or the other version.

v2 uses a new code cave, 0x1584450 (132 bytes in an unreferenced debug
function, `tables/lib-code-caves.csv`); v1's cave at 0x1b4ff08 is cleared.
No other patch tool shares its addresses (`tables/lib-patch-sites.csv`).

## Without a lib patch: served files (#311)

The same dates can reach phones as data files, with no lib patch: one
download per player, through the server's asset update (CC v5.31+). First
only for testers (CC v5.35 tester set, the commands below); **since
2026-11-05 the three files are in `assets/data/` for every Android phone**
(md5s in server-box.md). For everyone, write them to
`assets/data/` instead of `test/data/`; the tester options are not used.

```sh
python3 tools/rr3_wtt_dates.py plan game/data/events.dat.nct ev1.nct      # WTT schedule (#191)
python3 tools/rr3_wtt_dates.py lts ev1.nct test/data/events.dat.nct     # + plain LTS, TTC, Seasons LTS
python3 tools/rr3_championships.py shift game/data/championships.bin.nct test/data/championships.bin.nct
python3 tools/rr3_quests.py schedule game/data/jobs.bin.nct test/data/jobs.bin.nct
echo 1000 >> data/asset-testers.txt
python3 rr3_cc_server.py ... --asset-update assets --asset-test test --asset-testers data/asset-testers.txt
```

`lts` uses `rr3_wtt.py`'s own rules and defaults, then (**v7, #574, Tom
2026-11-09: every rotation on Tuesday 00:00 UTC**) puts each moved start
and end on the nearest Tuesday 00:00 UTC, in whole weeks (at least one; a
Seasons LTS with start = end stays a point). `--lts-version 1` keeps the
exact shift, which gives the same dates as the lib patch. Use the file or
the lib (a lib with `wtt@v2` leaves an already moved file alone); no lib
change for Tuesdays (Tom, #574): every Android phone gets the file.
With v7, up to 4 plain LTS/TTC run at once (3 with the exact shift).
The full served `events.dat` (WTT plan of PR #566 + v7 `lts`):

```sh
python3 tools/rr3_wtt_dates.py plan game/data/events.dat.nct ev1.nct --start 2026-11-10
python3 tools/rr3_wtt_dates.py set ev1.nct ev2.nct --event 82870 --start "2026-11-02 18:05" --end "2026-11-10 00:00"
python3 tools/rr3_wtt_dates.py lts ev2.nct events.dat.nct     # md5 8fab40b646b97fbeda4f6d8673372377
```

(`--lts-version 1` on the last line gives the file served since 2026-11-09,
`1dea66e9…`. The WTTs are the same in both, so the prize table of CC v5.76
doesn't change.) Keep `--round-start` the same in
`lts` and `rr3_championships.py`. Size: about 18 MB per tester, once.

## Every LTS open at once: `open` (v8, #651)

Tom, 2026-11-12: every LTS open at once, for good. `rr3_wtt_dates.py open`
does it in the served `events.dat`, with no lib patch:

```sh
python3 tools/rr3_wtt_dates.py open ev3.nct events.dat.nct   # after plan, set, lts (above)
python3 tools/rr3_wtt_dates.py open IN OUT --from 2026-11-10 --until 2037-12-29   # the defaults
```

- **What it changes.** Every plain LTS (183) and Seasons LTS (115) gets:
  - field 5 = 1, the byte the game reads as "always live";
  - the dates 2026-11-10 → 2037-12-29 (Tuesdays 00:00 UTC).
  
  That's 9 bytes per record, and the file keeps its size.
- **Why it works.** The live check (0xc35608) still counts a record as live
  when its dates or its round check fail, as long as that byte is set. That
  is how EA keeps the 10 F1 2023 team series live with no dates (they are
  left as they are). So Seasons LTS no longer need their round or the 7-day
  timer the player starts. The list of live LTS has no cap (0xc35478).
- **Not changed:** TTC and WTT (their weekly boards and prize gold need an
  end) and the community LTS.
- **Order:** `plan`, `set`, `lts`, then `open`. A second `open` changes
  nothing, and `lts` afterwards leaves the opened records alone.
- **`--from` must have passed when the file is served**, or the series stay
  hidden until then.
- **The served file** (`8fab40b6…` + `open`): md5
  **`d8ea276360b332dbff8a4754cad901f9`**, 14,461,497 bytes.
- **What we lose:** the rotation and "new this week": about 300 series show
  from day one. Each series still pays its reward car once.
- **Not tested in game** (#259):
  - whether the event map lists about 300 cards and scrolls, and how fast
    the menus load;
  - whether every card's art is there;
  - where Seasons LTS show (event map or round hub) and whether they race
    and pay.

  Try it on the tester set first (`--asset-test`). If the menus can't cope,
  the fallbacks are in #651: a rolling subset, or a lib "tap to activate".

## iPhones: only series with iOS art (`close`, v9, #544)

Tom, 2026-11-13: LTS on iOS too, but only for series whose art the iOS
asset set has. 171 series have no iOS art (Simon's list, iOS dev team; the
table `ios/tables/ios-lts-no-art.csv`, by LTS index). On an iPhone an open
series without art makes the start-up download ask for files no server
has, and it stalls (#544). `close` puts those records back on EA's own
dates and field 5, from EA's original file, so they stay closed as in
EA's file:

```sh
python3 tools/rr3_wtt_dates.py close events.dat.nct events-ios.dat.nct --orig game/data/events.dat.nct
```

- **Run it last**, on the file served to Android. Every other record stays
  as `plan`, `lts` and `open` left it.
- **On the served file:** 170 records change and 1 (the community LTS) is
  already as EA's. That leaves 250 LTS/TTC open on iOS, plus every WTT.
- **9 bytes per record, the file keeps its size.** A second run changes
  nothing.
- **Seasons rounds:** 2 of the 171 are Seasons LTS (the Rookie
  Championship mini-series, rounds `2024_ROUND_ROOKIE_01/02`). With their
  LTS closed, the round has nothing to start, so iPhones get the same
  `championships.bin` as Android.
- **Served to iPhones only** through CC's iOS asset set
  (`rr3_cc_server.py --asset-update-ios DIR`, v6.02); Android keeps the full
  file.
- **The table is Simon's cross-check of the iOS art folders**, not checked
  by us. A series that still asks for missing art gets one more row.
- Not tested on an iPhone (#259).

## Seasons rounds: `rr3_championships.py` (v3)

```sh
python3 tools/rr3_championships.py list game/data/championships.bin.nct
python3 tools/rr3_championships.py open game/data/championships.bin.nct championships.bin.nct   # v3: every round open
python3 tools/rr3_championships.py shift game/data/championships.bin.nct championships.bin.nct
python3 tools/rr3_championships.py shift IN OUT --round-start 2026-12-01   # must match rr3_wtt.py --round-start
```

`shift` moves the start of each of EA's 39 rounds (and its second date,
field 9, when set) by the same whole days as `rr3_wtt.py --round-start`:
`2021_ROUND_1` starts Tue 2026-11-17 00:00 UTC and the last round ends
2031-12-07. Lengths stay as EA's, so the rounds stay back to back.
**v2 (#574):** each round then starts and ends on the nearest Tuesday
00:00 UTC (the rule of `rr3_wtt_dates.py` v7), so the rounds stay back to
back in whole weeks, from Tue 2026-11-17 to Tue 2031-12-09; field 9 moves
with the start. The 7-day timer of a Seasons LTS (it runs from when the
player starts it) is kept. `--version 1` writes v1's exact shift (the file
served since 2026-11-05, `298ab6e7…`). v2 file: md5
`617180607b24bf8f3338ee44dca46b9f`. The
file stays encrypted and keeps its size (8 bytes per date). It is meant
for our CDN (design #306 B, one 157 KB download per player); keep the
original. Check: `tools/tests/rr3_championships_test.py` (on Tom's file).

**v3 `open` (#797, Tom 2026-11-16):** every round is live at once, from
2026-11-01 00:00 UTC to 2037-01-01 00:00 UTC (`--from`, `--until`): each
round's start, length and field 9 (when set) are rewritten, nothing else.
It replaces `shift` for the served file, so every round's tier rewards
can be earned again (VP: #648). The same file as PhilouFox's
(analysis/philoufox-lib.md), md5 `73081b71990f6ae7d44b515c24accbb7`.
Written 2026-11-16, not deployed, not tested in game.

## Featured quests: `rr3_quests.py` (v2)

```sh
python3 tools/rr3_quests.py list game/data/jobs.bin.nct          # the 14 Featured (--all: all 182)
python3 tools/rr3_quests.py schedule game/data/jobs.bin.nct jobs.bin.nct
python3 tools/rr3_quests.py set IN OUT Fearless --start "2027-05-01 00:00" [--end ...]
```

`schedule` writes the decided plan: EA's order and groups, the first group
on Tue 2026-12-01, then one group every two weeks; a group longer than two
weeks would push the next one past its end, so none overlap. **v2 (#574,
Tom 2026-11-09: every rotation on Tuesday 00:00 UTC):** each length is
EA's rounded to whole weeks, at least one (undated ones 7 days), and
`--first` must be a Tuesday, so every quest starts and ends on a Tuesday
00:00 UTC. EA's 7-day lead (announcement) stays. `--version 1` writes v1's
plan (EA's lengths; the file served since 2026-11-05, md5 `fe5c3321…`,
rebuilt byte for byte).

| Group | Quests | Window v2 (UTC, Tuesdays) | v1 (served until v2 is deployed) |
|---|---|---|---|
| 1 | NASCAR (Federated Auto Parts 400) ×4 teams | 2026-12-01 → 12-08 | same |
| 2 | Daytona 500 (2016) ×4 teams | 2026-12-15 → 12-29 | 2026-12-15 → 2027-01-01 05:00 |
| 3 | Jaguar Legacy: E-Type | 2026-12-29 → 2027-01-05 | 2027-01-02 → 01-07 04:00 |
| 4 | Bathurst 1000 (2016) ×2 | 2027-01-12 → 01-19 | 2027-01-16 → 01-25 |
| 5 | Daytona 500: The Great American Race (2017) | 2027-01-26 → 02-02 | 2027-01-30 → 02-06 |
| 6 | Fearless | 2027-02-09 → 02-16 | 2027-02-13 → 02-18 |
| 7 | Track Day: Virtual | 2027-02-23 → 03-02 | 2027-02-27 → 03-06 |

v2 file from `game/data/jobs.bin.nct`: md5
`e21599e9cdcaca8635624e8833e917b0`, 3,559,930 bytes.

Only fields 8 and 9 (start, end) of these 14 quests change, 8 bytes each;
quest stages carry no times. The file stays encrypted and keeps its size;
it is for our CDN (3.5 MB, downloaded again only when it changes). Check:
`tools/tests/rr3_quests_test.py` (on Tom's file).

## What is not known yet

- Whether TTC works on our server like WTT (same requests 10451 / 10477 /
  10484; gold bands from the 10484 groups).
- Whether moving the dates is all a plain LTS needs (every plain record
  passes the game's eligibility check; static reading only).
- What round field 9 is (probably the date a round becomes "deprecated").
- Whether a served `jobs.bin` with new dates is all a Featured quest needs
  (the quest offset is 0 and stages have no times; static reading only).
- Whether a moved `championships.bin` is all the Seasons hub needs, and
  whether it also ends the empty-championship case behind #234.
- Rewards: each series pays its reward car once; replaying a finished one
  needs a debug-menu reset (later, #306 D).
