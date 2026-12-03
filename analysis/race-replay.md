# Race replay recording (research notes)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #117. Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`), 2026-10-20. Nothing patched, nothing
tested in game. Question: do long races (up to 99 laps, issue #116) need
replay recording or saving switched off?

**Answer: no.** The recorder stops by itself when full, its memory is fixed
when the race starts, and race replays are never written to disk.

## 1. Classes

| Class | Size | Notes |
|---|---|---|
| `CarReplay` (one recording) | `0x17728` | ctor `0x159da94`, dtor `0x159dc14`. `+0` sample count; parallel arrays of 3000 entries: `+0x8` / `+0x2ee8` floats, `+0x5dc8` / `+0x7538` / `+0x8ca8` u16, `+0xa418` u16, `+0xbb88` / `+0xea68` floats, `+0x11948` u16, `+0x130b8` int time, `+0x15f98` u16 flags. `+0x17708` node-time vector. |
| Recorder (one per car) | `0x1540` | ctor `0x159dc34(rec, game, car, carReplay)`. `+0x8` car, `+0x10` its `CarReplay`, `+0x1c` clock (ms), `+0x20` time of the last sample, `+0x3c` state (2 = recording). |
| `RuleSet_Replay` | | vtable `0x1ea73a0`, ctor `0x102705c`. `+0x20..0x28` vector of 24-byte entries {car, `CarReplay*`, recorder*}, filled at `0x10274dc`–`0x1027528` for every car. `+0x39` = playing back, `+0x3a` = active. |

`RuleSet_Replay` is created by 10 game modes (ctor called at `0xb2212c`,
`0xb24c34`, `0xff9560`, `0xffcb44`, `0x10012ac`, `0x102fdcc`, `0x10343b8`,
`0x1037298`, `0x103ba7c`, `0x10411bc`). Time Trial does not use it: it has
its own recorder and `CarReplay` (`0x1024e48`–`0x1024f48`) for the ghost.

## 2. Recording

`RuleSet_Replay` update `0x1028008(this, dt)`: returns if `+0x3a` is 0. If
not playing back (`+0x39` = 0), it calls the recorder tick `0x159f504(rec,
dt)` for every car (loop at `0x1028080`).

Recorder tick `0x159f504`:

    159f520  ldr  w8, [x0, #0x3c]   ; state
    159f524  cmp  w8, #0x2          ; not recording -> return
    159f540  add  w8, w9, w8        ; clock += frame time
    159f548  cmp  w9, #0xc9         ; < 201 ms since last sample -> skip
    159f55c  cmp  w8, #0xbb7        ; count > 2999 -> skip (buffer full)
    ...                             ; write sample [count] into each array
    159f738  add  w9, w9, #0x1      ; count++
    159f7a8  cmp  x9, x10, asr #2   ; node-time write is bounds-checked
    159f7ac  b.hs ret

- One sample about every 0.2 s (rounded up to the next frame), at most
  3000. That is roughly **10–11 minutes** per car. After that the tick still
  runs but adds nothing. Nothing is written past the arrays.
- The node-time vector (`+0x17708`) is indexed by track node and
  bounds-checked, so it does not grow with laps.
- `0xc57a68` (also called per sample) updates a fixed set of slots.
- Memory: one `CarReplay` + recorder per car, about 101 KB each, allocated
  when the ruleset starts. For a full grid that is about 4 MB, the same for
  1 lap or 99.

The game's own 20-lap races on long tracks already run past 10 minutes, so the
"buffer full" path is already used by the unpatched game.

## 3. Saving

- The `CarReplay` writer `0x159dc90` has two callers, both in the Time
  Trial ruleset (`0x10247cc`, `0x10252bc`). These are the Time Trial ghosts.
- `RuleSet_Replay` only *loads* replays (`0x159c158` at `0x1027840`,
  `0x1027e60`) for playback. It never writes one.
- `replays/event_%d_member_%d.replay` (`0x486400`) and the "Saved
  replay/ghost" writer (`0xcf9850`, called only from `0x137e2e8`) belong to
  the ghost cache: downloaded leaderboard ghosts (issue #94).

So a normal race's recording stays in memory and is freed with the race.
Nothing is saved, so there's nothing to turn off.

## 4. If it were ever wanted anyway (not recommended)

- **Recording off for races only:** skip the record loop in
  `RuleSet_Replay` update, at `0x1028078` (`cmp x21,x23; b.eq 0x102820c`) ->
  `b 0x102820c`. Time Trial ghosts are unaffected (separate call
  `0x1024xxx` -> `0x159f504`). Risk: any playback of the race recording
  (pit-lane replay button, `PITLANE_REPLAY_*`) would then play an empty
  recording. Not traced whether that is safe.
- **Only above 20 laps:** the same skip behind a check of `game+0x10c80`.
  Needs a code cave.
- **Do not** patch the recorder tick `0x159f504` itself: Time Trial ghost
  recording uses it too.
- The debug strings `Replay|Allow Cams In Race`, `Replay|Hide UI` and
  `Replay|Purge replays from cache` (menu setup `0xe1c918`–`0xe1c990`) are
  about cameras, the UI and the ghost cache. None turns recording off.

## 5. What a long race will show in game (expected, untested)

- Any replay of the race covers only the first ~10 minutes.
- No crash or memory growth from recording.

## 6. Fastest lap of a race as a ghost file (Tom's option 2, 2026-10-21)

**Superseded (Tom, 2026-10-21):** Time Trials only, no custom recorder.
See section 7. Kept for the recorder API and the TT save path.

Goal: leave the race replay as it is, and save the player's fastest lap
of a race the way Time Trial saves its ghost. Static analysis only.

### 6.1 Recorder API (one per car, `0x1540` bytes)

| Address | What |
|---|---|
| `0x159dc34(rec, game, car, carReplay)` | ctor |
| `0x159fca4(rec)` | start recording: state `+0x3c` = 2 (at `0x159fcc8`) |
| `0x159f504(rec, dt)` | tick, one sample per ≥201 ms (section 2) |
| `0x159fe00(rec)` | reset: clock `+0x18`/`+0x1c` = 0, last sample `+0x20` = 0, node `+0x2c` = -1, and if recording, count = 0. Does **not** clear the node-time vector (`+0x17708`); the TT `best` v3/v4 caves write -1 to it themselves |
| `0x159f80c(rec, 1)` | start playback (state 1) |
| `0x159eb1c(rec)` | stop (state 0) |
| `0x159eacc(rec)` | is playing back |
| `0x159dc90(rec, 0, record, ...)` | serialize the recording into a ghost record |

`CarReplay` ctor `0x159da94(obj, nodeCount)`, nodeCount =
`[car+0x288]+0x198` (as at `0x1024e5c`).

### 6.2 How Time Trial saves its ghost

TT finish (`0x1045740`–`0x1045a40`, TT mode object = x19):

1. `0x10251c8(TT+0x318, …, event id, lap ms, …)`: if the lap beats the
   current ghost, allocate a `0x98`-byte record and serialize the recorder
   into it (`0x159dc90` at `0x10252bc`). It's kept at ghost object `+0xa0`,
   in memory, for the next lap's ghost car.
2. `0x10247ac` serializes again into the record at `TT+0x538` for the
   upload (issue #94, `analysis/leaderboard-ghosts.md` section 3).
3. `0x137d750(ReplayCache = game+0x171d0, event id, lap ms, record)` →
   `0x137d870` puts it in the cache (0x70-byte entries) → `0x137e1dc` →
   `0xcf9850` **writes it to disk** as
   `replays/event_<event>_member_<member>.replay` (`0x486400`).
   (Correction 2026-10-21, issue #106: `tt_replay<member>_<car>` is the
   ghost owner's **livery** file, not a ghost; see leaderboard-ghosts.md
   section 6.) Livery: (`0x137cb84` →
   `0x9b77c4`).

So a race-lap ghost could reuse the serializer (`0x159dc90`) and the
cache save (`0x137d750`) unchanged.

### 6.3 Proposed design (not built)

A separate recorder for the **player car only**. `RuleSet_Replay` and its
recordings stay untouched, so the race replay is unchanged.

1. **Race start** (after `RuleSet_Replay` sets up its cars,
   `0x10274dc`–`0x1027528`): allocate one `CarReplay` + recorder for the
   player (~101 KB), start recording (`0x159fca4`).
2. **Every frame** (in `RuleSet_Replay` update `0x1028008`, record branch):
   also tick our recorder (`0x159f504`).
3. **Each lap end** (finish check `0xff1674`, player car only): lap time
   from the car's lap timer. If faster than the best so far: serialize
   into our record (`0x159dc90`) and keep the time. Then reset the recorder
   (`0x159fe00`) and set the node-time vector to -1, as `best` v4 does.
   Lap 1 starts from a standing start, so it's probably best skipped.
4. **Race end**: if a record exists, save it with `0x137d750` (or a file of
   our own, see 6.4). Free our objects.

Size: several hooks (race start, frame, lap end, race end, cleanup) and a
code cave of a few hundred bytes. Much larger than the lap-limit patch.

### 6.4 Open questions (Tom)

- **What is the file for?** Only to keep it, to race against it as a ghost,
  to upload it to the leaderboard, or to watch it? Only Time Trial reads
  ghosts today. Nothing would load a ghost saved under a race event's id.
- **Name clash:** Race Selector races all use event 18130, the same id as
  selector Time Trials (and `rr3_selector_times.py` swaps per track+car).
  Saving under 18130 would overwrite the TT ghost. Needs its own name or key.
- **Lap 1** (standing start): skip it?
- **Other cars:** player only (proposed), or also the AI's fastest laps?

### 6.5 Untested assumptions

- A lap recorded in a race plays back correctly as a ghost. TT laps are
  flying laps too, so likely, but the start-of-lap state isn't traced.
- `0xff1674` is reached for the player in every race mode that uses the
  99-lap count.
- Freeing our recorder at race end is enough. Destructor order isn't traced.

## 7. Time Trial ghosts in long sessions (2026-10-21)

Scope (Tom): Time Trials only, no new recorder. Question: in a long TT
session (`rr3_tt_laps.py`), is the uploaded or saved ghost only the
fastest lap, or does it hold the whole session?

**Answer: with `best` (and `reset`) it's already only one lap.** The develified
game resets and restarts the player's recorder at the start of every timed
lap:

    102eb08  start a new timed lap (lap timer tick; `best` v4 and `reset`
             jump here on every restart)
    102eb38  ldr x0, [x19, #0x30]; blr [x0+0x30]   ; lap-start callback
    1040fb8  (TT setup) registers TT method 0x10453e8 as that callback
             (std::function from 0x1f74798, stored by 0x102e8b4 at timer+0x10)
    10454ac  0x10453e8 -> 0x102515c(TT+0x318) when TT+0x5f4 == 0
    1025170  0x159fe00(recorder)  reset: clock 0, sample count 0
    1025178  0x159fca4(recorder)  start recording

So every timed lap is recorded from sample 0. The 3000-sample limit
(~10 min) applies per lap. The session ends on the lap that triggers the
finish, and that recording is the one serialized, uploaded and saved
(section 6.2). With `best` that is the new fastest lap.

`0x159fe00` doesn't clear the node-time vector. That's why `best` v3/v4
write -1 to it on restart (time-trial-laps-details.md, `clear`). It's
consistent with this.

By variant:

| `--laps` | Ghost uploaded/saved |
|---|---|
| `best` | the lap that beat the best: one lap |
| `reset` | none (never finishes) |
| `2`..`17` | the whole N-lap run, cut at ~10 min (no restart between laps) |
| `unlimited` | none (never finishes) |

Evidence in game: b30 (`best` v4) saved and submitted the third lap of a
session as the best, and its ghost played back "finishing where it should"
(issue #94, `tables/builds.csv` b30). That fits a per-lap reset.

Untested assumption: `TT+0x5f4` is 0 in a normal Time Trial (if it is 1
the reset is skipped). Not traced what sets it.

**No patch needed for `best`.** Only the fixed-lap variants record more
than one lap. They aren't recommended and their time saving is already
marked "unclear" in docs/time-trial-laps.md.

### 7.1 Ghost naming on the Race Selector (point 2)

All Race Selector events are 18130, so own ghosts clash per track:
- ReplayCache key and file: `replays/event_<event>_member_<member>.replay`
  (event = 18130 for every track).
- ~~Downloaded ghosts: `tt_replay<member>_<car>`~~ Correction (issue #106):
  that is the owner's livery file, per car, so the track doesn't matter.
  See leaderboard-ghosts.md section 6.

Tom's preference: name by `trackID_carID`. A formula like
`car*track + car + track` would collide (car 1, track 5 and car 2,
track 3 both give 11). `<track>_<car>` or `car | track<<16` (what
`rr3_selector_times.py` already uses for its records) are unique. This
belongs with the Race Selector times work (issues #48, #106), not this
issue.
