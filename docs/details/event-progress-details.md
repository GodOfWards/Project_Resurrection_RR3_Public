# Reset event progress (detailed)

Where career progress lives in `character.2.dat` and exactly what
`tools/rr3_events.py` changes. Summary: [event-progress.md](../event-progress.md).
Save format basics: [save-file-details.md](save-file-details.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Where progress is stored

`m_careerProgress.m_mEventProgress` is a map object with records `size`,
`mapV2`, `keys` and `values`. `keys` and `values` reference objects holding
one entry per slot. Slot n of `keys` is an event id; slot n of `values`
references the event's record object:

| Field | Meaning | Reset value |
|---|---|---|
| `m_bestResult` | Best finishing position | -1 |
| `m_bestScore` | Best score | -1 |
| `m_bestRaceTime` | Best time, ms | -1 |
| `m_completionTime` | When completed, minutes since 1970-01-01 UTC | -1 |
| `m_bCompleted` | Completed | false |
| `m_bPreviouslyCompleted` | Was completed before | true |
| `m_nTotalRaceTimeMS`, `m_nSeasonId`, `m_nGameVersion`, other flags | | unchanged |

Only the first `size` slots are live. In Tom's save `size` = 55 (his 2014
career plus the races of 2026-10-05); the other 31,482 slots are stale copies
from the community save, which has 31,537 live slots.

The reset values are the game's own "no result" state: its record reset
`0x9b9d84` writes -1 to these four fields (record `+0..+0x17`), and its
best update (`0x9b9e04`) stores a new position or time only if the old one
is -1 or worse, so a 0 would never be replaced (issue #725). Negative ints
are stored as their u32 value (-1 = `81 ff ff ff ff 0f`; the community save
holds a real `m_bestScore` of -8355 written that way), and `list` shows
them signed. Until 2026-11-13 the tool wrote 0, copied from stale slot
56858 (0s with `m_bPreviouslyCompleted` = true); that reset was confirmed
in game (below), but a replayed event's best then never updated. **The -1
reset is not yet tested in game.**

`m_careerProgress.m_nSeenEvents` is a list object: record 0 is `size`, then
one event id per slot. An event that is **not** in the live part shows the
"new" badge. (64 live of 26,358 in Tom's save.)

Not touched by the tool, so series stay unlocked: `m_TierID2UnlockedTime`,
`m_mStreamProgress`, `m_mStreamUnlocked`, `m_nSeenTiers`, `m_nSeenSeries`.

## How the tool picks events

`reset` walks the live progress entries and selects an entry when any of:

- its event id is in `--event`,
- its series id (from `tables/event-index.csv`) is in `--series`,
- its tier id is in `--tier`,
- `--all` is given,

and its series is not in `--keep-series`. A `--event` id with no live
record is an error ("no progress record"). Events never played have no
record and need no reset.

## What `reset` writes, step by step

1. For every selected entry, rewrite the six fields in the table above.
   Ints are written as one type byte `(value << 3) | 1` when below 16,
   otherwise `0x81` + LEB128 of the u32 value (so -1 is
   `81 ff ff ff ff 0f`). Bools as `0x08` / `0x00`. A value can change
   length (e.g. a long time becomes one byte).
2. Rebuild the live part of `m_nSeenEvents` with the selected events left
   out: remaining ids are written into the first slots, and `size` is
   lowered by the number removed. Slots past the new size are left as they
   are (the game ignores them).
3. Apply all edits from the end of the file backwards, so earlier offsets
   stay valid.
4. Write the new file size at header `0x08` and recompute the checksum.
5. Parse the result again (fails loudly if anything is malformed), encrypt,
   write.

Output: `reset N event(s): [...]; M removed from the seen list`.

## Debug menu: Reset Events (trim v13)

`tools/rr3_debug_menu.py` part `trim` v13 (issue #1139, Tom 2026-11-26; not
tested in game). Research: [analysis/event-replay.md](../../analysis/event-replay.md).

**EA's routine.** Every debug-menu **Set Progress** row calls
`0xa6e548(menu, progress, stream)`. It collects the stream's events (every
tier whose `+0x40` is the stream, every event of the tier) and compares the
stream's current % (`0x9bccbc`) with `progress`:

- **lower:** from the last event backwards, `0x9b9d84(record, 1)` (record
  from `0x9bb6d0`, get or create), then recount (`0x9c2d9c`), until the % is
  at or below `progress`. At 0 every event of the stream is reset;
- **higher:** builds and applies race results until the % reaches
  `progress` (auto-complete);
- stores the new % (`0x9bcd04`).

`0x9b9d84(record, 1)` writes -1 to record `+0x00..+0x17` (best result,
codriver result, best time, best score, completion time, qualified
position), 7469 to `+0x1c`, a value from `0x1414f28` to `+0x20`; if the
event was completed it sets `m_bPreviouslyCompleted` (`+0x32`) and clears
`m_bCompleted` (`+0x31`); `+0x33` = `+0x32`. These are the values
`rr3_events.py reset` writes (table above). The menu does **not** touch
`m_nSeenEvents`, so no "new" badge, nor `m_mStreamUnlocked` /
`m_TierID2UnlockedTime`.

**The rows.** One label string, `Set Progress` (`0x3cbaf4`), three
`std::function` callbacks; each reads the top slider (`[menu+0x534]` × 100,
`fcvtzs w1, s0`) and tail-calls `0xa6e548`:

| Row (label) | Callback | Slider read | In trim v12 | In trim v13 |
|---|---|---|---|---|
| `Career|Super Group: [0]|[1]|[2] (id [3]) [4]|Set Progress` (added by `0xe2795c`) | `0xe3ff38` | `0xe3ff50` | hidden | shown, reset only |
| `Character|Early Access|Streams: [0] (id : [1])|Set Progress` (`0xe2795c`) | `0xe40548` | `0xe40560` | hidden | hidden, reset only |
| `Time Trials|WTT|…`, `Time Trials|TTC|…`, `LTS|Community|…` `|Set Progress` (`0xe38998`; stream = descriptor `+0x10`, inferred) | `0xe503a8` | `0xe503c0` | shown, both ways | shown, reset only |

**What v13 changes** (trimmed builds only; the full menu keeps EA's rows):

| Site | Develified | v13 |
|---|---|---|
| `0xe3ff50`, `0xe40560`, `0xe503c0` | `1e380001` `fcvtzs w1, s0` | `52800001` `mov w1, #0` |
| `0x3cbaf4` (12 bytes) | `Set Progress` | `Reset Events` |
| pair list (`0xfed600..0xfed700`) | v10–v12: `Championships|Season ` + `|Add VP` | + `Career|Super Group: ` + `|Reset Events` (52 of 64 words; the pair code is v10's) |

So a tap on any Reset Events row resets that stream to 0 % and never
completes events (v8–v12 let the LTS / WTT / TTC rows complete them with the
slider). The Super Group's other actions (Unlock, Make Visible, View, Set
Active, Unlock Tier) stay hidden. Source: `tools/asm/rr3_debug_menu_filter.s`
(`.prrpairs`).

**Risks (Tom accepts the reward one):**

- whole stream only, no undo: back up the save first;
- trophy rewards for a better finish are probably paid again (the best
  result goes back to -1; no reader of `+0x32` / `+0x33` was found);
- leaderboards: only the phone's own best is cleared, the server keeps its
  times (clearing those is [clear-time.md](../clear-time.md));
- an LTS reset leaves its participation reward marked paid
  (`m_vParticipationRewardsGivenLtsStreamIds`), so its `vp:` points are not
  paid again; a reward car stays owned;
- whether later series lock again when a stream goes back to 0 % is not
  traced.

**Tests.** `tools/tests/rr3_debug_menu_filter_test.py` runs the filter on
Super Group labels (kept in v13, hidden in v12 and earlier, near misses
hidden) and runs each callback in an emulator to `0xa6e548`: progress 0 for
sliders 0, 0.5 and 1 in v13 (0, 50, 100 in v12), stream id unchanged.
Untested in game: what a reset pays on the next race; that a Super Group
stream is one series; that the LTS descriptor's `+0x10` is its stream.

**iPhone.** The iOS binary has the same menu code at other addresses: find
the three Set Progress callbacks again (the `× 100.0` slider read before a
tail call to the Set Progress routine), the `Set Progress` string and the
filter's hook. Nothing carries over by address. Whether `rr3_events.py`
reads an iPhone save is not checked (iOS saves aren't documented here).

## Commands

```sh
python3 tools/rr3_events.py list FILE [--recent N] [--event ID ...] [--series ID ...] [--tier ID ...]
python3 tools/rr3_events.py series FILE
python3 tools/rr3_events.py reset IN OUT [--event ID ...] [--series ID ...] [--tier ID ...] [--all] [--keep-series ID ...]
```

`list` columns: event, done (`m_bCompleted`), pos, score, time ms,
completed (UTC), series, tier, series name / track. `series` columns:
series id, events played, done, events in the series, name.

## Event index

Event ids alone carry no names. `tables/event-index.csv` maps each of the
50,374 events to series id, series key, readable name, tier id, position in
the tier, track, laps and type. It is built from the game's
`data/events.dat.nct`; format and rebuild steps in
[game-data-details.md](game-data-details.md). 31,536 of the 31,537 event
ids in the community save are in the index (69361 is not).

## Tests in game

| Test save (project files) | Change | Result 2026-10-07 |
|---|---|---|
| `saves/test/jss-reset` | `--series 507` (Japanese Sport Showdown) | 5 events at 0 %, not completed |
| `saves/test/reset-all-but-lemans` | `--all --keep-series 732` (Rd Le Mans 2020 kept) | 37 events reset |

The first version (PR #13/#14) did not touch `m_nSeenEvents`; the "new"
badge came with PR #15.
