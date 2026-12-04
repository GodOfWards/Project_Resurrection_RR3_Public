# Race lap limit and the Race Selector lap slider (research notes)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static analysis of the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`),
2026-10-20. Builds on [docs/details/time-of-day-and-lap-limit-details.md](../docs/details/time-of-day-and-lap-limit-details.md)
section 2. Nothing patched, nothing tested in game.

## 1. Two limits, not one

| Limit | Where | Develified |
|---|---|---|
| Race Selector lap slider range | `DebugRaceSelectScreen` setup, `0xd98970` `mov w1,#1` / `0xd98974` `mov w2,#0xa`, then `bl 0x107e538` (slider SetRange) | **1..10** |
| Race lap count clamp | `SetRaceLapCount` `0x10b2d18`: `0x10b2d2c` `cmp w3,#0x15`, `0x10b2d54` `mov w3,#0x14` (`0x10b2d4c` `mov w4,#0x14` is only the log argument) | 1..20 |

So the develified selector slider stops at **10**, not 20. Raising only the
slider past 20 gives a race clamped to 20 (with a log line); raising only
the clamp changes nothing in the selector. A selector race above 10 laps
needs the slider patch; above 20 it also needs the clamp patch.

No tool in `tables/lib-patch-sites.csv` touches either site (checked
against b30's patch list).

## 2. Slider path, end to end

- Slider widget id 20040 (`0x4e48`). Screen setup looks it up (vtable
  `+0x28`), dynamic_casts it to the slider class, stores it at
  `screen+0x348`, calls SetRange(1, 10), then sets its position from
  `screen+0x298` (`0x107ee94`).
- Slider class (ctor around `0x107e47c`): `+0x288` float position 0..1,
  `+0x290` min, `+0x294` max (both int32, default 0..10 from `0x49c3d0`).
  SetRange `0x107e538(slider, a, b)` stores min(a,b), max(a,b).
  GetValue `0x107edcc` = `min + (int)(pos * (max - min) + 0.5)`.
- Change handler `0xd98068`: widget 20040 -> `GetValue` -> `screen+0x298`.
  (Widget 2006665 -> `screen+0x29c`, range 0..42, is the other slider,
  read at start as `+0x14`.)
- Start: `0xd980f4` passes `screen+0x288` as `this` to `0x9f5634`, which
  writes `[this+0x10]` (= `screen+0x298`) to event 18130 `+0x20` at
  `0x9f5b0c`. Race setup `0xb08948` `GetModeLapCount` -> `0xb08954`
  `SetRaceLapCount` -> `game+0x10c80`.

All of it is plain int32. Nothing on this path limits the number below
what the two immediates allow.

## 3. How far the instructions can go

- Slider max: `mov w2,#imm16` -> up to 65535 in one instruction.
- Clamp: `cmp w3,#imm12` -> limit+1 up to 4095, so at most **4094 laps**
  without changing the instruction shape; `mov w3,#imm16` is no issue.
- Slider resolution: the value is rounded from a 0..1 float over the
  slider's width. At 99 or so each lap is still several pixels; at
  hundreds, single laps become hard to pick by touch. A cosmetic limit,
  not a crash.

## 4. Downstream, for a long race

- Readers of `game+0x10c80`: rechecked all 10 `#0xc80` constructions; the
  list in the details doc stands (`0x15522f4` is an unrelated destructor
  loop). All plain int compares or prints.
- Finish check `0xff1674`: per-car laps done `+0x528` int32, `+1`,
  compared with the count.
- Lap timer getters around `0x102b2a0`–`0x102b2d8` keep last/best lap
  values, not a per-lap list. No per-lap array found on these paths.
- `CarReplay` race recording: traced 2026-10-20 (issue #117), see
  [race-replay.md](race-replay.md). Each car's recording stops cleanly at
  3000 samples (about 10 minutes), memory is fixed at race start, and race
  replays are never saved to disk. **Not a risk for long races.**
- Timers: if race time is kept as float milliseconds, precision drops
  past roughly 4.6 hours (2^24 ms). Not checked which type is used.
- HUD lap text and results with 3-digit counts: layout may clip. Cosmetic.

## 5. Suggested patch

Now `tools/rr3_race_laps.py` v1 (2026-11-05, N = 99), see
[docs/race-laps.md](../docs/race-laps.md).

| Address | Develified | Patched (example N = 99) |
|---|---|---|
| `0xd98974` | `mov w2,#0xa` | `mov w2,#N` |
| `0x10b2d2c` | `cmp w3,#0x15` | `cmp w3,#N+1` |
| `0x10b2d4c` | `mov w4,#0x14` | `mov w4,#N` (log only) |
| `0x10b2d54` | `mov w3,#0x14` | `mov w3,#N` |

Four instructions, no code cave. N can be any value up to 4094.
`rr3_patch_sites.py find` (2026-10-20): all four sites free.

## 6. Rooms and championships: 21–99 laps (2026-11-30, #1269)

Question 1 of #1269: is 20 laps the game's limit for a room, or only
ours? Static analysis plus a read of the servers. Nothing tested in game.

### 6.1 The game: 99 on every current build

- StartMatch (10626) reply field 3 → `WiFiGame::SetNumLaps` `0x12e8ec4`:
  a plain `str w19,[x20,#0xf0]` (int32, no check).
- Race setup → `GetModeLapCount` `0xb05704`. Mode types 12 and 24 (jump
  table `0x4b7e24`, entry 12 → `0xb05778`) read
  `[[[game+0x54c0]+0x188]+0xf0]`, i.e. the WiFiGame lap count. So an
  online race goes through `SetRaceLapCount` and its clamp, like a career
  race (§1). Unlike Time Trial, the race really ends on that count (the
  finish check `0xff1674`, §4); not tested above 20.
- `race-laps` (clamp 20 → 99) is in **every Android build b51–b62** and
  in **iOS i13–i15** (`rr3_ios_race_laps.py`). A phone on such a build
  races up to 99 laps from StartMatch. A phone on an older build is cut
  to 20.
- The lobby's lap byte (`LOBBY_NUM_LAPS_CHANGED`, i8) and
  `CURRENT_LAP_COUNT` (54, i16 laps) both hold 99.
- So **20 is no longer the game's limit**. The comment on CC's
  `PLAYER_ROOM_LAPS = (1, 20)` ("the game's lap clamp") dates from
  before `race-laps`.

### 6.2 Where 20 (or less) still comes from

| Place | Limit | Effect on a 21–99 lap round |
|---|---|---|
| CC `PLAYER_ROOM_LAPS` (v6.78, site's player rooms) | 1–20 | Site form refuses it. Server-only change. |
| `rr3_custom_rooms.py` (admin file, `laps` and `races`) | 1–99 | Already fine. |
| MP selector join decode (`rr3_mp_server.py:773`) | 1–99 | Already fine. Event `-1000 - 4096 × track - 16 × laps` holds up to 255 laps. |
| Selector slider (`race-laps`) | 1–99 | Already fine. |
| EA `events.dat` | ≤ 20 | Career only; rooms don't use it. |

### 6.3 What breaks on a long race (servers)

| Rule | Value | Breaks when |
|---|---|---|
| CC settle cap `settle_cap()`: laps × 5 min, **at most `SETTLE_CAP_MAX_S` = 60 min** after the start | 60 min | **Any race over 60 min.** CC settles at 60 min; whoever hasn't reported is DNF with no time. 99 laps of a 50 s oval is about 82 min; 99 laps of a 2 min road course is over 3 h. **This is the real blocker.** |
| CC late finishers `SETTLE_AFTER_S` (#709): settled 5 min after the first finished report | 5 min | A lapped car on a long lap (Nordschleife, over 5 min) is still on the track. Grows with spread, not with laps alone. Proposal 18 in #1269 covers it. |
| Lib: 30 s countdown for the others after the first finisher (`0x1004718`; **seen in game 2026-12-04, §6.7**) | 30 s | Any race length: a car more than 30 s behind is stopped and reported as status 2 ("left") with the winner's time + 30 s, which CC stores as `left` with no time. More common in endurance. |
| CC time check `omp_time_ok`: laps × 15 s (v6.90, #1284; was 30 s) … laps × 10 min | – | Fine for 99 laps. |
| CC `OMP_LATE_S` = 180 s (report after start + time) | – | Fine. |
| MP `REPLAY_MAX_S` = 30 min | 30 min | The replay file (#691) is closed after 30 min: a long race is cut. |
| MP `CUSTOM_KEEP_S` = 30 min after start | 30 min | The room drops out of `--custom-rooms-live` 30 min after it starts (ROOMS panel and Live box). Results don't depend on it (not traced in depth). |
| MP lap times file | – | **No rows for custom rooms** (`record_lap` skips `room.custom`), so no best laps for rounds today. Matters for a fastest-lap bonus (#532), not for the lap limit. |
| u32 race time in ms (14, FinishedMatch) | 49 days | Fine. |

### 6.4 Still unknown (the in-game test answers these)

- ~~A room race over 20 laps really runs to its count and ends normally.~~
  Yes at 25 laps (§6.7).
- HUD "LAP n/N" and results with 2-digit counts don't clip. Fine at
  25 laps (§6.7); "99/99" not seen yet.
- No other phone-side timer ends a long OMP race (none found; not searched
  in full).
- Race clock as float ms loses precision past about 4.6 h (§4). Only a
  99-lap race on a long track gets close.
- Connection and battery over an hour or more (#1269 "disconnects").

### 6.5 What a fix needs (none needs a lib patch)

1. CC: `SETTLE_CAP_MAX_S` to fit the round, e.g. laps × the track's
   slowest sensible lap, at most about 8 h; or a per-room cap from the
   championship round. **Server-only.**
2. CC: `PLAYER_ROOM_LAPS` to (1, 99) for championship rounds (keep 20 for
   quick player rooms if wanted); fix the comment. **Server-only.**
3. MP: `REPLAY_MAX_S` above the longest round, or accept cut replays.
   **Server-only.**
4. #709 / proposal 18 for late finishers. **Server-only.**
5. Rooms need every phone on b51+ / i13+ (player rooms already need b62).

### 6.6 Test plan (Tom)

Two phones (more if handy), Android b62 or iOS i15, private admin room
on **Richmond** (track 87, a short oval, 43 grid spots; a lap is about
20–25 s, estimated, not measured). At that pace even 99 laps (about
35–40 min) stays under CC's 60 min settle cap, so every step runs
before any server change. Entry in `data/rr3-custom-rooms.json`:

    {"id": "laps-25", "name": "Lap test 25", "open": "<T-10min>Z", "start": "<T>Z",
     "track": 87, "laps": 25, "league": 1, "size": 2, "min_players": 2,
     "private": true, "members": [<member ids>], "rated": false}

1. **25 laps** (about 10 min). Check: the grid shows "LAP 1/25"; the
   HUD and results don't clip; the race ends after lap 25 on both
   phones, not at 20; both report. Logs: `mp.log` for the room; CC's
   `settled` line with both times and `finished`; the race on the site.
2. **50 laps** (about 20 min), only if 25 works. Same checks, plus: let
   the second phone finish more than 30 s behind the first, to test the
   lib's 30 s countdown (§6.3).
3. **99 laps** (about 35–40 min), only if 50 works. Same checks, plus
   "LAP 99/99" fits on the HUD. If the real lap is slower than about
   36 s, 99 laps passes 60 min and CC settles it as DNF (§6.3): then note
   the lap time and stop at 60 min, or wait for the settle cap fix.

Note per run: phones and builds, laps, lap time, whether the race ended
on its count, any clipping, disconnects, and the `settled` line.

### 6.7 Results in game

**Run 1: 25 laps, 2026-12-04 (Tom).** Private admin room `laps-25` on
Richmond (track 87), two Android phones on b62, contact on, unrated.
Match 777775796.

- CC sent StartMatch (10626) with track 87, **laps 25** to both phones.
  The race ran to lap 25 on both phones, not 20; the HUD showed the
  25-lap count in full; the results screen showed both positions and
  times; no disconnects.
- Winner: 620.483 s, about 24.8 s a lap (Tom's estimate: about 22 s).
  CC v6.90's 15 s floor (#1284) let it through as `finished`.
- **The 30 s countdown is real.** The second phone's race stopped by
  itself shortly after the winner finished (Tom), and its FinishedMatch
  row for itself was **status 2 (left), 650.583 s**: the winner's time
  + 30.1 s. CC settled the match with every report (`settled (all)`)
  and stored that phone as `left`, **no time**. The winner's report for
  the same phone had status 1 and no time.
- So a car cut off by the countdown looks like a quitter to the server,
  except that it carries a time. #1269 system design point 5 (cars
  still running are classified by laps completed) is needed for every
  round, not only long ones. Whether a real quit (status 2) ever
  carries a time is not checked.

Still to run: 50 and 99 laps (lap count and HUD only; the 30 s question
is answered).

