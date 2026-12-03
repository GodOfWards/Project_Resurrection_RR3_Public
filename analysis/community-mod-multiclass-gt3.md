# Community mod "Multiclass Mod (HY & GT3)" (research, 2026-11-22)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A community mod shared on our Discord (made by u/Alpine_555 with the
community "Monkey Tool"; zip md5 `16903243…`, dated 2026-11-11). Tom asked
what it does and whether it matters for us. Static comparison of files
only; nothing run in game. The mod's file is not kept in the repo.

## Short answer

- **Data only.** The zip holds one replacement `events.dat.nct` (md5
  `2b71678e…`, 14,513,796 bytes) and a README. There are no lib, APK or
  script changes. The player copies the file over
  `files/.depot/data/events.dat.nct`.
- **Based on EA's / develified `events.dat`** (`game/data/events.dat.nct`,
  md5 `0a21c68a…`), **not on the file our server serves.** Decrypted, the
  first 0x34988 bytes (header, factor tables, series list) and the last
  1,422,549 bytes (after the tier list) are byte for byte the same as
  develified. Only the tier list changed.
- **"Multiclass" is a wider car list, not a class system.** Each changed
  tier's car list (the cars the tier accepts) now holds GT3 cars and
  Hypercars together. The game builds the AI grid from that list, so GT3
  and Hypercars share one grid. There is no class field, no
  per-class position or result. It doesn't touch OMP, `onlinemp.dat`,
  #327 or `omp-classpos@v1` (#831).
- **It renumbers existing events.** Every event in the 54 tiers it changes
  gets a new id (134 events; e.g. GT3 World Series 1253 → 84639). New ids
  run 84639..84923, right after develified's highest (84638), so nothing
  collides. But career progress is kept per event id, so (inferred):
  - progress already made in those tiers no longer shows;
  - their race and series rewards can be earned again.
- **It replaces our served `events.dat`.** With the mod, a phone loses
  our WTT schedule and opened LTS (`rr3_wtt_dates.py` `plan`/`lts`/`open`,
  served by CC's asset update). It stays until we serve `events.dat`
  under a new md5 (#931).
- **Policy:** this is the "online-relevant" `events.dat` case of #931
  (third-party assets); see "Options" below.

## What changed (tier list only)

Develified has 21,767 tiers; the mod has 21,818: 51 new tiers, 54
changed, none removed.

| Series | Develified tiers | Mod | Changes |
|---|---|---|---|
| 1493 `BONUS_2024_BATTLE_FOR_LEMANS_SERIES_TITLE` (Endurance Prototypes › Battle for Le Mans) | 26 tiers, 68 events | 29 tiers (+3, "tiers 27–29"), 75 events | car list 5 → 17 cars: the 5 prototypes (Oreca 07 LMP2, BMW M Hybrid V8, Acura ARX-06, Porsche 963, Ferrari 499P) + the Peugeot 9X8 + 11 GT3 cars (Aston V12 Vantage GT3 … BMW M4 GT3); unlock fields zeroed; every event renumbered; events themselves (track, laps, rewards) unchanged |
| 5 `STREAM_GT3_WORLD_SERIES_TITLE` | 22 tiers, 48 events | 22 tiers, 49 events | car list 1–4 → 15 GT3 cars; unlock fields zeroed; every event renumbered; base fame / R$ redistributed (total about +7%), and a few event fields changed (below) |
| 713 `SERIES_TITLE_GT3_EXHIBITION` | 6 tiers, 18 events | 54 tiers (+48), 161 events | the 6 old tiers rewritten (other tracks: e.g. Suzuka → Bathurst, 5 laps, rolling start); 48 new tiers over most tracks; all 15 GT3 cars; this is the earlier "Ultimate GT3 Exhibition" mod the README mentions |

Field names below follow `tools/rr3_event_index.py`'s reader order
(`t0..t3` after the tier name, `a0..a5` after the laps). Meanings are
inferred from values, except where `analysis/economy-rewards.md` gives
them.

- **Tier `t1`, `t2` → 0 in every changed tier.** Develified has values
  like (1, 6), (1, 49): most likely the unlock rule (type, stars needed).
  Zeroed, every tier is open at once (inferred).
- **Event `a3`, `a4`** (base fame and base R$ prize, inferred from their
  values and the reward reads in `economy-rewards.md` §1): GT3 World
  Series sums 66,900 → 71,200 and 356,300 → 379,400; the 150 new GT3
  Exhibition and Le Mans events add 165,700 base fame and 3,341,150 base
  R$ (× the per-position factor). New content, not a multiplier.
- **GT3 World Series only:** `c7` 85 → 84 (106 events), `b0` 1 → 0 and
  `c2` 44–46 → 0 (35 events), `d0` 1 → 0 (9 events). Not identified.
- **GT3 Exhibition:** options become
  `RollingStart;FrontCarStartNodeOffset:40;NodesBetweenCars:1;WarmUpTopSpeed:100;SlipstreamingEnabled`.
- Tier car flags: develified uses 3 and 7 (and 2); the mod writes 3 for
  every car.

## Why the renumbering matters

- **Save progress** (`character.2.dat`) is per event id
  (`tools/rr3_events.py`). With the mod, the old ids' records stay in the
  save but no event uses them. The renumbered events start empty: a
  player who had finished GT3 World Series sees it unfinished and can
  earn its rewards again. Going back to the original file shows the old
  progress again (inferred: the records are not deleted).
- **Our server:** ids 84639..84923 are not in `tables/event-index.csv`.
  `--events` is not on the box today (#931), so CC stores results and
  ghosts for them like any event. With `--events tables/event-index.csv`
  (#931 Q2) they would be dropped.
- **The Monkey Tool** seems to give new ids to every event in a tier it
  writes (all 134 old events of the touched tiers changed, nothing else).
  Inferred from this one file, not from the tool.

## With our servers and builds

- **Our served `events.dat` is a different file** (`plan` + `set` + `lts`
  + `open`, `docs/limited-time-series.md`). Installing the mod puts back
  EA's dates for every WTT and LTS. On builds without `rr3_wtt.py`, the
  WTTs and opened LTS disappear. Builds with `wtt@v2` still shift WTT and
  LTS dates at load, but lose `open`'s changes.
- **The mod stays until we serve a new md5.** The game trusts its cache
  list, not the file on disk, so a hand-copied file stays until a list
  names `data/events.dat.nct` with another md5
  (`analysis/third-party-assets.md`, #931; the repair set proposed there
  would do it per member).
- **iPhones:** the same file would load (same format, version 0x82);
  not checked.
- **Compatible with the lib:** same `events.dat` version (0x82), and the
  reader parses every tier. The community reports it works.

## Decided (Tom, 2026-11-23)

**Not taken in.** The mod's new events stay out of our served `events.dat`, and
multiclass stays an OMP/MP feature (#327, #831). The mod is a player-side
mod we don't support (option 1 below; #931).

## Options that were considered

1. **Leave it as a player-side mod** (#931's policy for `events.dat`:
   ours only, not supported). Warn players that it removes our WTT/LTS
   and resets their progress in the three series; support fix: our file
   back (#931 repair set).
2. **Serve a merged file.** Put the mod's tier changes into our served
   `events.dat` (after `plan`/`set`/`lts`/`open`). Better with the
   original event ids kept for the 54 changed tiers, so no progress is
   lost and no reward repeats. Only the 150 new events would get new ids.
   A tool step would do it (a new `rr3_wtt_dates.py`-style command), and
   the new ids would go in `tables/event-index.csv`.
3. **Don't serve it.** EA's car lists stay as they are.

Taking it in follows #931's rules: re-made with our own tools, not served
as is, and with the author's written permission first.

## How it was checked

```
python3 tools/rr3_nct.py --lib game/develified-libRealRacing3.so.gz game/data/events.dat.nct dev.dat
python3 tools/rr3_nct.py --lib game/develified-libRealRacing3.so.gz <mod>/events.dat.nct mod.dat
```

Then a scratch script (not kept) read both tier lists with the
`rr3_event_index.py` reader, extended to record every field. It compared
the bytes before and after the tier list, tier by tier (by tier id), the
car lists and every event field. Car names come from `tables/car-index.csv`.

## Untested assumptions

- The AI grid is drawn from the tier's car list (the README and players'
  reports say mixed grids work; the lib was not read for this).
- Career progress and rewards are keyed by event id only, so renumbered
  events start fresh and pay again.
- Tier `t1`/`t2` are the unlock rule.
- A newly served `events.dat` md5 replaces the hand-copied mod (#931's
  untested assumption, same case).
