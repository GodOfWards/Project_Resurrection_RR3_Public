# Time Trial: how the live delta works (detailed)

Where the live delta's reference lives, how it is computed, and when it is
updated, and the `best` lap patch bug that made it stale (fixed in `best` v3,
[time-trial-laps-details.md](time-trial-laps-details.md)). Summary:
[time-trial-delta.md](../time-trial-delta.md).

Real Racing 3 v14.0.1, Android arm64 (`com.ea.games.r3_row`, Project Resurrection).

> **One APK for every GPU.** Every address below is in the
> `libRealRacing3.so` (develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`). In
> this library the virtual address equals the file offset.
>
> Based on the latest `develified.apk` available in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997) as of 2026-10-12.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

`TT` below is the `TimeTrialMode` object (vtable `0x1ea9bc0`).

## 1. Where the delta is drawn

1. `TimeTrialMode` ticks a state machine at `TT+0x180`. In state 1 (timed
   lap) the tick at `0x1043420` calls the lap timer (`0x102ea04`), then the
   HUD update at `0x10435f8`.
2. `0x10435f8` runs only when `TT+0x5d1` is set (set when the session starts,
   `0x10454bc`). It asks the ghost object at `TT+0x318` whether a ghost is
   playing (`0x1024a54`).
3. With a ghost: it reads the current lap time from the race timing object
   `TT+0x220` (`RuleSet_StandardRaceTiming`, vtable slot `+0x28`), subtracts
   the lap start offset `TT+0x274`, and calls
   `0x1024670(TT+0x318, time, TT+0x278 - TT+0x27c)`. The result is the delta
   in ms. It is shown as seconds (`/ 1000`) and coloured by its sign.
4. Without a ghost it shows a target time instead (`0x1024788`: the ghost
   record's lap time, or a fixed value from the event).

## 2. How the delta is computed (`0x1024670`)

The ghost object `TT+0x318` holds (offsets inside it):

| Offset | Content |
|---|---|
| `+0x60` | player car |
| `+0x68` | player recording (time per track spline node) |
| `+0x70` | recorder writing `+0x68` while you drive |
| `+0x78` | ghost car |
| `+0x80` | **ghost recording**: time per track spline node, the delta's reference |
| `+0x88` | playback driving the ghost car from `+0x80` |
| `+0xa0` | ghost record (0x98 bytes): `+0x58` id, `+0x60` lap time ms, `+0x8c` data size, `+0x90` packed data |
| `+0xa8`, `+0xc0` | fallback arrays, first time the player and the ghost reached each node |

`0x1024670` takes the player's current spline node (car `+0x288` → `+0x1a8`),
reads the ghost's time at that node and the next one from `+0x80`
(`0x159c134`), interpolates by the distance into the node, and returns
`your lap time - ghost time at this point`. Positive means slower.

If the ghost recording has fewer nodes than the track (`+0x17708` vector
shorter than node count `+0x198`), it uses `0x1024418` instead, which compares
the times stored in the `+0xa8` / `+0xc0` arrays. Those are filled only the
first time a node is passed (slots start at `-1`) and reset only when the
ghost object is set up (`0x1024dec`, called once per session from
`0x10427a8`).

## 3. When the reference is loaded

`0x102502c` loads the ghost: if the record `+0xa0` holds data, it decodes it
into the ghost recording `+0x80` (`0x159c158`) and starts the playback.
It is called from:

- `0x104544c`, inside the lap-start callback `0x10453e8` (the timing
  object's `f1`, called each time a timed lap starts, not only when the
  session starts), so the ghost is reloaded and replayed from sample 0 at
  every lap start, including each lap the `best` patch restarts;
- `0x1045e88`, the Restart handler (restarts the lap timer `0x102eb6c`, then
  reloads the ghost).

Nothing else reloads `+0x80` during a session. (Corrected 2026-11-05 from
`analysis/tt-best-ghost.md`: this section used to say `0x104544c` ran only
at session start.)

## 4. When a new best replaces the ghost

At the end of the race `0x10455b0` calls `0x10251c8(TT+0x318, ..., lap, ref)`
(`0x1045798`), with `ref` = `TT+0x5e0`, the event's stored best (see
section 5). When there is no event, `0x1045768` passes `-1`, so any lap wins.

1. If the ghost's owner (`+0xfc`, the Cloudcell member id; corrected
   2026-10-19, see [analysis/leaderboard-ghosts.md](../../analysis/leaderboard-ghosts.md))
   is the player, the ghost's own lap time
   (`+0xa0` → `+0x60`) becomes the reference instead.
2. If the reference is not faster than the new lap, a new 0x98-byte ghost
   record replaces `+0xa0`, and the player's recording is packed into it
   (`0x159dc90`).

This replaces the record but does not decode it into `+0x80`. The new ghost
becomes the delta's reference when `0x102502c` next runs (new session or
Restart). On which file the record is saved to (the `doc/replays/` folder or
`replayCache.2.dat` are the likely candidates): not checked.

## 5. What the save holds

- `m_careerProgress.m_mEventProgress` → per event `m_bestRaceTime` (ms).
  The Time Trial finish handler (`0x1043b64`) reads it through
  `0x152dc60` / `0x9bb760` into `TT+0x5e0`. The results screen shows your lap
  minus this value, and the `best` lap patch
  ([time-trial-laps-details.md](time-trial-laps-details.md)) compares with it.
  Example from a real save after a session (All Out Attack, Brands Hatch,
  event 17811): `m_bestRaceTime` = 37705.
- `m_trackStats.m_tracks` → per track, a record with `trackId`, `numPlays`,
  `bestLap`, `bestLapCheckpointTimes[3]`, `bestLapCarId`, `bestTimeTrialLap`,
  `bestTimeTrialLapCheckpointTimes[3]`, `bestTimeTrialLapCarId`,
  `bestLeaderboardRank`, `bestInfiniteModeDistance` (serialiser `0x154f394`).
  The functions that update them (`0x1550104`) and read them by mode
  (`0x154f8b4`, `0x154fa68`) have no callers in this library, and every save
  we have, including one written after Time Trial sessions on 2026-10-12, has
  them all at 0. The live delta does not use them.

## 6. Why the delta went stale with the `best` lap patch (v2)

The player recording (`[TT+0x318+0x70]` recorder, its `+0x10` = recording)
holds a vector of node times at recording `+0x17708` (begin, end), one 32-bit
ms value per spline node.

1. The recording is built once per session (constructor `0x159da94`, from
   `0x1024dec`). The constructor fills the node-time vector with `-1`. Nothing
   else sets it back to `-1`.
2. At every lap start the lap-timing object calls `TT` member `0x10453e8`
   (registered at `0x1040fb8` via `0x102e8b4`). It calls `0x102515c`, which
   resets (`0x159fe00`) and starts (`0x159fca4`) the recorder. Neither touches
   the node-time vector.
3. The recorder tick writes the current lap time into a node only if that
   node is still negative:
   ```
   159f778  ldr  x10, [x19, #0x10]        ; recording
   159f77c  mov  w11, #0x17708
   159f784  add  x10, x10, x11            ; &node-time vector
   159f788  ldr  x11, [x10]               ; vector begin
   159f78c  ldr  w11, [x11, x9, lsl #2]   ; times[node]
   159f790  tbz  w11, #31, 0x159f7b8      ; already set -> skip
   ...
   159f7b4  str  w10, [x8, x9, lsl #2]    ; times[node] = lap time
   ```
4. In the unpatched game a Time Trial session has one timed lap, so this is never
   a problem. The `best` lap patch (v2) restarts the lap through `0x102eb08`
   until one beats the stored best. From the second lap on, every node
   already had a time from the first lap, so the vector kept the first lap's
   times while the position samples were recorded fresh.
5. When a later lap beat the best, `0x10251c8` packed this recording into the
   new ghost record (`0x159dc90`; node vector written in the loop at
   `0x159e0a4`). The ghost car then drives the best lap, but the delta
   (`0x159c134` reads the node times) compares against the first lap.

Seen in game on 2026-10-12 and again on 2026-10-13 (Aston Martin Vantage V12,
All Out Attack, Brands Hatch). A best set on the first lap of a session is
saved correctly, which explains why it seemed to fix itself the first time.

**Fix (`best` v3):** before jumping to `0x102eb08` the patch routine sets
every node-time slot back to `-1` (routine listed in
[time-trial-laps-details.md](time-trial-laps-details.md) section 1). A ghost
saved by v2 keeps its wrong times until a new best replaces it.

## 7. Other code that looks related but isn't

- `RuleSet_StandardRaceTiming` (vtable `0x1ea76e0`) contains a load/save of a
  best lap with split times to a file (`0x102e5e4` / `0x102e758`, field
  `+0x158`). Neither function has a caller.
- The red/green split widget at `0xd18e6c` (`green_split_time` /
  `red_split_time`) belongs to `FeatSystem::FastestLapFeat`, used in normal
  races, not the Time Trial delta.

## 8. Open points

- `best` v3 not tested in game yet (it is part of v4, same clear code).
- Whether the pause-menu Restart also leaves node times from before the
  restart (it does not rebuild the recording either). Not checked.
- Which folder holds the ghost file. Its name is `tt_replay<member id>_<car id>`
  (0x9b8438, 0x1024c94); found 2026-10-19, issue #94.

---

Summary: [time-trial-delta.md](../time-trial-delta.md).
