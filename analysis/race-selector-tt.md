# Race Selector Time Trial: debug event 18130 (issue #725)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Research 2026-11-13, develified lib, CC v6.02. Static analysis; not tested in
game. Earlier work: [debug-menu.md](debug-menu.md) (#41, #48, #106),
[leaderboard-ghosts.md](leaderboard-ghosts.md) §6, [race-stats.md](race-stats.md) §3.

## 1. Event id

Every Debug Race Selector race, Time Trial included, is **event 18130**
(series 9995 `DEBUG_RACE_SELECTOR`, tier 97748; in events.dat a 1-lap,
type-2 race at Laguna Seca). Start function `0x9f5634(this, mode, track)`
looks up series 9995 → event 18130 and overwrites mode (`+4`, `0x9f5ab0`),
track (`+8`), laps (`+0x20`) and start settings, then starts it
(`0x135a844` at `0x9f5dc8`). The id at `+0` is not changed. One id for every
track and car; nothing is built at run time.

Fallback when series 9995 is missing: the first career event with the same
track (`0x991c8c` of `+8`) and mode (`0xc735b8` of `+4`), skipping
`[tier+0x44] == 2`. Not reached with the current data.

## 2. Differences from a normal Time Trial

| | Normal TT | Selector TT |
|---|---|---|
| Event id | the track's TT event (type 13) | 18130 |
| Car list, rewards, stream flags | the TT's tier | 18130's (not decoded) |
| Laps | events.dat (+ `tt-laps`) | lap slider (1–10; 99 with `race-laps`) |
| Phone best | per event | one for all; per track+car with `selector-times@v2`/`@v3` |
| Own ghost | per event | one `replays/event_18130_member_0.replay` |
| 10451 upload | event = TT id, mode 13 | event = 18130, mode 13, **f3 = track** |

## 3. 10451 f3 is the track id

Upload builder at `0xf4cec0`: `[[GOT 0x1f6d648]]` (global `0x1fb5590`)
→ `+0` current track object → `+0x30` protected int → `0x991c8c`. The
same object holds the track list at `+0x28`, read by the selector UI with
its track index (`0x9f74ac`). The ghost record's `+0x54` gets the same value
(`0x159e1e0`–`0x159e1f4`). The ghost loader checks it against the event's
track ("Replay Track '[0]' (id [1]) is not valid", `0x3df372`).

`+1` at `0xf4d028`–`0xf4d03c` when byte `0x1f9fa00` (GOT `0x1f722d8`) is
set. Its only writer is `0xe53e80` (flips it, then refreshes the menu at
`0xe32728`). That's the debug menu entry **Cloudcell › Modify Track Id On
Upload** (string `0x3ee5f1`, registered at `0xe2e154`). Off by default.

`race-stats.md` §3 listed f3 as "unknown": it is the track id, +1 with that
toggle.

The leaderboard request (10477: event id, a, b) and the ghost request
(10476) carry no track, so the server can't tell which track's selector
board a phone is asking for.

## 4. CC v6.02

- `IGNORED_EVENTS = {18130}` (v5.5, #153). `Times.add_history` skips
  18130 before `hold_reasons`, so no stored time, no mail, no hold.
  The log line is `(dropped N Race Selector result(s))`.
- 10477 → no rows; 10694 → 1, ghost not kept; 10476 → no ghost; site
  and friends paths skip 18130; nothing for clear own time to clear.
- `RaceHistory` (#638) writes every 10451 record, 18130 included,
  with f3. Nothing reads it yet.

## 5. Options

| | What | Cost | Build |
|---|---|---|---|
| A | Leave as is | 0 | no |
| B | Site page/API: 18130 race-history records grouped by f3 and car; track-id → name map from normal TT records or ghosts | small | no |
| C | Own ghost per track+car (leaderboard-ghosts.md §6.4 option 1, #106) | medium | yes |
| D | Skip the 9995 branch: the fallback picks a career event (real boards; career records/rewards; any car on real boards, #635) | medium, risky | yes |
| E | One new event per track in events.dat + lib (#191) | large | yes |

In-game per-track selector boards from the server alone aren't possible
(no track in 10477/10476).

## 6. Why selector TT laps always ended (fixed in `selector-times@v3`)

Tom, b55: a selector TT ends after the first lap, even on a track and car
already raced. Two causes:

- `0xda2954` (leaderboard row setup, used by the TT loading and results
  screens) syncs the player's own record with the server row
  (`0xda2a64 bl 0xf4b960` "result still unsent?" → return; rank ≥ 0 →
  `0x9b9e04` forced store; else `0xcd8578()` → `0x9b9d84` reset to -1).
  CC sends no 18130 rows, so the record is reset each time.
- `selector-times@v2` wrote 0 as "never raced"; the best update stores a
  value only over -1 or a worse one, so 0 was never replaced.

`rr3_selector_times.py` v3: `0xda2a64` → `sel_gate` (18130 → return 1, no
sync; others → `0xf4b960`), "never raced" = -1, entries with 0 loaded as
-1. `rr3_events.py reset` writes -1 too. Emulator check only; not tested in
game. Details: [docs/details/race-selector-times-details.md](../docs/details/race-selector-times-details.md).

## 7. Not traced

- 18130's car list, rewards and stream flags (fields past those that
  `rr3_event_index.py` reads); whether a selector TT pays R$ or gold.
- Option D's fallback in game.
