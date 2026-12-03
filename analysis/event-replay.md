# Replaying completed events: what the debug menu already does

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Tom, 2026-11-26: how can players replay events after completing them? Is
there a debug-menu entry for it, and is it in the trimmed menu?

Develified lib, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`; addresses as
`llvm-objdump` shows them. Static analysis only: **nothing here is tested
in game.**

## 1. Answer in short

- A completed career event can already be raced again; what a replay
  can't give back is the 0 % state, the "new" badge and first-time results.
  Save-only reset: `tools/rr3_events.py reset` ([docs/event-progress.md](../docs/event-progress.md)).
- **EA's debug menu already resets events:** every **Set Progress** row
  with the top slider at **0** resets the stream's events, last to first,
  with the game's own record reset (§3). There is no "reset event" or
  "replay" label.
- Trim v12 keeps **Set Progress only on the WTT / TTC / LTS rows**
  (`Time Trials|WTT|`, `|TTC|`, `LTS|Community|`, since trim v8). It hides
  `Career|Super Group: ...|Set Progress` (no Career category) and
  `Character|Early Access|Streams: ...|Set Progress`.
- LTS **Clear progression** does *not* reset events (§4).

**Decided (Tom, 2026-11-26, #1139):** trim v13 shows Career › Super Group ›
… › Set Progress, makes every Set Progress row reset-only in trimmed builds
and relabels it **Reset Events**; repeatable trophy rewards are accepted.
Patch: `tools/rr3_debug_menu.py` `trim@v13`
([docs/event-progress.md](../docs/event-progress.md)).

## 2. Where the Set Progress rows are

All three rows use the one label string `Set Progress` (0x3cbaf4) and a
`std::function` that calls **0xa6e548(menu, round(slider × 100), stream id)**:

| Row | Added at | Callback | Stream id from |
|---|---|---|---|
| `Career|Super Group: [0]|[1]|[2] (id [3]) [4]|Set Progress` (format 0x46326a) | 0xe283e8 in 0xe2795c | 0xe3ff38 (vtable 0x1e7ad00) | the row's stream |
| `Character|Early Access|Streams: [0] (id : [1])|Set Progress` | 0xe28844 in 0xe2795c | 0xe40548 (vtable 0x1e7af00) | the stream |
| WTT / TTC / LTS row `|Set Progress` | 0xe39460 in 0xe38998 | 0xe503a8 (vtable 0x1e7df78) | `+0x10` of the series descriptor from 0xc36368 (inferred: its stream) |

Each callback: `s0 = [menu+0x534]` (the top slider, 0..1), `× 100.0`,
`fcvtzs w1` at 0xe3ff50 / 0xe40560 / 0xe503c0, then `b 0xa6e548`.

`Character › Lock All Streams` (entry 18, 0xa67a5c) builds the same kind of
callback per stream (0xa7b75c): it locks the stream (0x9bcadc) and calls
0xa6e548 with **0 %**, so it resets every stream's events.

## 3. What 0xa6e548 does

1. Current % = 0x9bccbc(career progress, stream). Equal to the target → nothing.
2. Collects the stream's events: every tier whose `+0x40` is the stream
   (0xc772e4 / 0xc772ec), every event of the tier (0xc6f1bc).
3. **Target above current** (0xa6e710..0xa6e7f4): for each event, record
   get-or-create (0x9bb6d0), reset (0x9b9d84), then build and apply a race
   result (0xf2b310, 0xf2aef0, 0xf2c9a4, 0xf2dfac, 0xf2ec58) until the %
   reaches the target: an **auto-complete**. Whether it pays rewards is not
   traced.
4. **Target below current** (0xa6e8a0..0xa6e900): from the **last** event
   backwards, `0x9b9d84(record, 1)`, then recount (0x9c2d9c), until the %
   is at or below the target. 0 % resets every event of the stream.
5. Stores the new % (0x9bcd04).

**Record reset 0x9b9d84(record, w1):**

| Offset | Field | Written |
|---|---|---|
| +0x00, +0x04, +0x08, +0x0c, +0x10, +0x14 | best result, codriver result, best time, best score, completion time, qualified position | -1 |
| +0x1c | game version | 7469 |
| +0x20 | from 0x1414f28 (season id, inferred) | |
| +0x31 | `m_bCompleted` | 0 (when w1 = 1) |
| +0x32 | `m_bPreviouslyCompleted` | 1 if it was completed |
| +0x33 | (not named in the serializer) | = +0x32 |

Same values as `rr3_events.py reset` (it also writes -1 and leaves
`m_bPreviouslyCompleted` true). Neither touches `m_nSeenEvents` (the "new"
badge: `rr3_events.py` removes the event from it, the menu doesn't),
`m_mStreamUnlocked` or `m_TierID2UnlockedTime`.

Field names from the serializer 0x9ba608 (`m_bPreviouslyCompleted` string
0x3f4949 at 0x9ba818, field `+0x32`).

## 4. LTS Clear progression (0xe51ea0)

`Clear progression` (0x4416a0, added at 0xe3a410 in 0xe38998) calls
0xc3bfe4(LTS manager, &id), which returns the series' `LTSProgression`
(map at manager `+0x30`), then **0xc3d144** on it: stores a new time at
`+0`, `-1` at `+0x18`, 0 at `+0x1c` (half-word), `+0x20`, and 1 at
`+0x24`. Then 0xe32728 (menu refresh, inferred). It only clears the LTS
block's popups and state (analysis/limited-time-series.md §6.7), **not**
the event results and not `m_vParticipationRewardsGivenLtsStreamIds`.

## 5. Rewards on a replayed event (open)

No reader of `+0x32` / `+0x33` was found next to the record lookups
(0x9bb760, 0x9bb6d0); the one hit (0xf4751c) is a sponsor popup object.
The best-result getter 0x9b9ce4 returns `+0x00` (or the codriver result).
After a reset the best result is -1, so **trophy rewards for a better
finish are likely paid again**. Not traced; to check in game (R$ and gold
before and after one replay).

## 6. Special events

"Special events" are streams too: the analytics event `Special Event
Started` (0x4979dd, at 0x140df80) logs `streamPerc:`. LTS series and the
Super Group's Bonus, Quest, EXCL. and MOTSPT groups are reset the same way
(Set Progress 0). An LTS reset leaves its participation reward marked paid
(the `vp:` points are not paid again) and its `LTSProgression`
untouched; the reward car stays owned.

## 7. iPhone

The iOS binary has the same menu code at other addresses: find the
`Set Progress` callbacks again (the `× 100.0` and the tail call to the
Set Progress routine). Nothing carries over by address. Whether the
save-only `rr3_events.py` reads an iPhone save is not checked.
