# Championship data (research, 2026-11-04)

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Issue #287. Static reading of the develified lib; nothing tested in game.
Needed by the 125 round-linked plain LTS
([limited-time-series.md](limited-time-series.md) §6.2) and the upgrade
discount popup ([championship-popup-crash.md](championship-popup-crash.md)).

## Short answer

**`ChampionshipData` is filled from a game data file,
`data/championships.bin.nct`, not from a server reply** (this corrects the
assumption in #287 and championship-popup-crash.md). So Sunraku's method
is probably not needed: the file on the phone, or one we serve, is what
counts.

## 1. Where it is loaded

| Address | What |
|---|---|
| 0x10b0d2c | startup: `0x13dd2f0(StaticData, …)` with `StaticData` = `[[GOT 0x1f6d758]]` (0x1f95c70) |
| 0x13dd2f0 | static data loader: reads, in order, `custom_menu_tiles` (`cmti`), `tuning_constants` (`tncs`), `daily_races` (`dlrc`), `msc` (`mscw`), `tuning_setups` (`tnsp`), **`championships` (`chmp`)**, `livery_sets` (`lvys`), `liveries` (`livr`), `ui_options`, `credits_order`, `qdif`, `tcnt`, `mtsk` (all `data/*.bin.nct`) |
| 0x13dd5b0-0x13dd5d8 | `data/championships.bin.nct`, tag `chmp`, read by 0x13de514; the result is stored at **`StaticData + 0x30`** |
| 0x9a8d4c (ChampionshipData.cpp:118) | walks the championship list at `[StaticData + 0x30]` (car → championship; `CarId '%d' exists in multiple championships`) |

`ChampionshipData` = `StaticData + 0x98` (championship-popup-crash.md), the
same singleton. Its list `+0x88` and name map `+0x78` are built from that
file (inferred from the shared singleton and the list read at 0x9a8d4c).

## 2. What a round-linked LTS reads (0xc427a0)

1. `RoundState` in the player's data (`[x3 + 0x1330]`, 0x9ae75c) for the
   round name (LTS field 17, e.g. `2023_ROUND_02`), then **the time the
   player activated this LTS** (0x9b4fd4, the saved
   `m_ltsStreamID2ActivateTime`). None → not live.
2. If the player owns the series' reward car → live.
3. Else `0x9a92fc(ChampionshipData, round, stream)`: name map `+0x78`
   (0x9abbac) → round `+0x28` → its stream list `+0x60`; the matching
   stream gives the **duration** (the stream must be type 7, an LTS).
   Missing → `Can't find Duration Information for LTS %d championShip
   Round %s`.
4. Live while `activation time + duration > now`; also not live before the
   LTS's own start (`LTS %d is not started, but found startTime …`).

So a round-linked LTS is a **personal timer**: the player starts it from
the round hub (`RoundState::ActivateLTS`), and it runs for the duration
given in `championships.bin`.

## 3. What is needed

1. ~~Get the file~~: done, `game/data/championships.bin.nct` (3.1).
2. ~~Decode the layout~~: done (3.2), 125/125 round LTS found.
3. Why the game's `ChampionshipData` looks empty today (crash #234): the
   file missing, or present but with no championship holding the popup's
   stream, or the rounds dated in the past. Answered by 1-2.
4. Then: re-dating rounds in a served `championships.bin` (as `jobs.bin`),
   or shifting at load like `rr3_wtt.py`. A design question for #306 B.

## 3.1 The file on Tom's phone (2026-11-04)

`game/data/championships.bin.nct` (157,656 bytes, md5
`56784fac71b7bbb1fb9349e8959968e6`), decrypted with `tools/rr3_nct.py`:
header `0c 00 00 00` `chmp`, then a **FlatBuffers** table (vtables like
`0a 00 10 00 04 00 08 00 0c 00`). Not decoded yet. Seen by a string scan:

- **37 rounds**: `2021_ROUND_1`..`10`, `2022_ROUND_01`..`08`,
  `2023_ROUND_01`..`08`, `2024_ROUND_01`..`08`, `2025_ROUND_01`..`03`, plus
  `2024_ROUND_ROOKIE_01`/`02` (in the LTS records only).
- **123 of the 125 round-linked plain LTS** name a round in the file; the
  2 others use the Rookie rounds.
- Round rewards as strings: `gold:125`, `rdollars:40000`,
  `mdollars:35000:bonus`, `car:539`, `sale:servicemodification:-1:100:2`,
  WTT card art (`ltd_timed_series/weekly_time_trial/...`).
- 74 u64 values look like Unix times, 2016-10-14 to 2029-10-09 (byte
  scan, unaligned: not yet trusted).

**So the data is not missing.** The empty `ChampionshipData` in #234 is
more likely a popup stream that no round holds, or no round "live" for
today's date (`Unable to find the Live/Most Recent Championship`). To be
checked after decoding.

## 3.2 `championships.bin` decoded (2026-11-04)

FlatBuffers: u32 root offset (0x0c), file id `chmp`. Field numbers below
are FlatBuffers slots, read by a small walker (scratch script); the code
that reads them (0x13de514 onwards) was not traced field by field.

**Root:** f0 = championships (6), f1 = 10 tables with no fields, f2 = empty.

**Championship** (one per season): f0 id (`CHAMPIONSHIP_2020` … `2025`),
f1 name key, f2 season text key, f3 (empty), f4 year (`"2021"`), f5 icon,
**f6 rounds**, f7 car ids (2020: 34, 2021: 53, 2022: 13, later 0), f8
tuning-setup ids (`f1_2020_catalunya`, …). 2020 has no rounds; 2021: 10,
2022: 8, 2023: 8, 2024: 10 (8 + 2 Rookie), 2025: 3. **No start or
duration field at this level**: the in-memory championship start/duration
(`+0x50`/`+0x58`, championship-popup-crash.md) must come from its rounds
(inferred).

**Round:** f0 id (`2021_ROUND_1`), f1 name key, f2 reward
(`gold:50`, …, often empty), f3 season id, **f4 start (i64 Unix)**,
**f5 duration (s)**, **f6 streams**, f7 VP reward tiers (e.g. 27 ×
`rdollars:20000`, …), f8 a small number (6-36), f9 a second date about 8
months after the round (meaning unknown; empty for the last rounds).

**Round stream:** f0 **stream (series) id**, f2 a number, f4 a vector,
**f5 duration (s)**: 604,800 (7 days) for round-linked plain LTS, 0 for
the other streams, f6-f9 poster and card art, card colour.

Full list: [championship-rounds.csv](championship-rounds.csv) (one row per
round stream, 341 rows: 125 plain LTS, 73 TTC, 143 other series).

### What it shows

- **The rounds run back to back from 2021-01-06 to 2026-01-26** (the end
  of `2025_ROUND_03`). Rounds are mostly 42 or 56 days; `2021_ROUND_1` is
  245 days. The two Rookie rounds run 2025-01-27 to 2025-03-24.
- **No round is live today (2026-11).** That is the likely reason
  `ChampionshipData` looks empty to the game (`Unable to find the
  Live/Most Recent Championship`) and why the discount popup found no
  championship (#234) (inferred, not traced).
- **All 125 round-linked plain LTS are in their round**, each with a
  7-day duration: that is the "Duration Information" 0xc427a0 asks for.
  So with the file as it is, a round LTS can run once its round is live
  again and the player activates it.

### What bringing rounds back needs (for design #306 B)

The round start (f4) must be current. Two ways:
- **Served `championships.bin`** with every round start moved by the same
  `SHIFT_LTS` as the LTS (3904 days): round and LTS dates stay together.
  The file is 157 KB, so serving it is cheap. A FlatBuffers i64 can be
  rewritten in place (8 bytes per round, file size unchanged).
- A load-time shift in the lib (like `rr3_wtt.py`): harder, because
  FlatBuffers fields are read where they are used, not in one parser.

With `SHIFT_LTS`, `2021_ROUND_1` would start 2031-09-15 (computed from
the numbers): the first five years of the replay (2016-2020 LTS) have no
rounds, as in EA's original timeline.

## 4. Open

- The `chmp` record layout (not read yet).
- How the round hub picks the "Live/Most Recent Championship"
  (0x9a9480, ChampionshipData.cpp:283).
- Whether `championships.bin` is in the APK, the base asset download, or a
  later download (`asset_list_base.txt`).
