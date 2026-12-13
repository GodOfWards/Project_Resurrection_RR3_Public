# Car pool for Race Selector Cup bench races (research, 2026-12-06)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1473 (follows #1435, the AI bench, and #1433, balance tests). Tom,
2026-12-06: *"research if we can select which cars to run in race
selector, in a cup race. Something like a pool to have the race selector
cup mode to grab from"*.

Goal: a Debug Race Selector Cup bench race (`ai-bench@v4`,
[ai-lap-bench.md](ai-lap-bench.md)) takes its AI grid from a chosen pool
(for example `PRR_GT4_2018_19` plus extra cars). One race then compares a
whole group, instead of one race per car.

**Method:** static analysis of the develified lib (`libRealRacing3.so`
md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) with capstone. `.text` VA = file
offset; `.data.rel.ro` VA = offset + 0x1000, `.data`/`.bss` VA = offset +
0x2000. **Nothing here is tested in game. No code, no build.** "Inferred"
marks a reading not followed to the end.

## Short answer

- **Yes, with one hook.** The game already builds AI cars with their own
  car: career races do it. Race set-up (0xb091d4) first gives every car
  the player's desc. Then the loading state OPPONENTS (0xb0a584) re-inits
  each AI car with its own desc, livery, name and stats. A selector Cup
  runs the same code. Its AI are copies only because every opponent
  record holds the player's car (§2).
- **EA left a debug version:** *Car › RANDOM OPPONENT CARS* (byte
  `game+0x16ea2`) gives each opponent a random car from the whole car
  list (§2.2). A pool is the same idea with our list.
- **Car desc by id:** `0xc5c558(mgr, id, 0)`, mgr = `[0x1f9b680]` (GOT
  0x1f6d678). Any car in the data, owned or not (§1).
- **Proposed hook: 0xb0aed0** in 0xb0a584 (`mov x1, x22`). It is the last
  point before the AI car's livery, car init and stats, and every
  opponent path goes through it. One stub can set the pool desc and force
  stock stats there (§3).
- **Pool source:** our own file `files/doc/ai_bench_pool.txt` (car ids)
  is the simplest and safest (§4).
- **Lap logger:** each car's own id is `[[[[car+0x278]]+0x4938]]` (§5).
- **Risks:** pool cars must already be on the phone (the download state
  runs before the opponents are chosen), and memory with many different
  models (§6).
- **Side finding:** the AI copies' stats in a selector Cup are set by
  0xb0a584 (stock), not by race set-up, so `stub_stock` (0xb09b14,
  ai-bench@v3+) only changes the player's car. Tom already knew the AI
  copies were stock (§7).

**Decided (Tom, 2026-12-06):** pool source = our own file in
`files/doc/` (§4 A), created as needed. No download-list hook yet; it
comes once everything else is set up (§6).

## 1. Car descs

- The car-desc manager is the global `[0x1f9b680]` (GOT 0x1f6d678). Its
  desc pointers are a vector at `+0xf8..+0x100`, sorted by car id
  (`desc+0` = car id). A second list sits at `+0x110`.
- `0xc5c558(mgr, id, extra)`: binary search by car id. With `extra` = 1
  it also searches `+0x110`. Returns 0 if the id is not found. About 260
  callers.
- `0xc5c514(mgr, i, extra)`: desc by list index.
- `0xca430c(garage car)`: the garage car's desc, via `c5c558(mgr,
  [gcar+0x40], 0)`. `garage car+0x40` is the car id, the one the bench
  logger writes today.
- `desc+0x670` → car data; `+8` there is the car code string
  (`asset_list_vehicle_<code>.txt`, car names).

## 2. How the AI grid is built

Level loading (`game_UpdateLevelLoading`) states, from the name table
0x1e48628: … 9 DOWNLOAD_CARS, 12 GAMEMODE, 13 BEGIN_GET_OPPONENTS, …,
25 INITIALISE_CARS, 26 PLAYER, **27 OPPONENTS**, 28 CUBEMAP (car sounds),
…, 30 FINISH_CARS. The car set-up chain (also called in one go from
0xb0ce40) is:

1. 0xb091d4 **race set-up**: every car gets `[game+0x10bb0]`, the
   player's desc (0xb09448 → `c2f2b4(car, desc, …)` at 0xb09818). Stats
   at 0xb09aa8..0xb09bb4 ([ai-lap-bench.md](ai-lap-bench.md) §7.2).
2. 0xb09c44 **opponent table** (§2.1).
3. 0xb0a584 **OPPONENTS**: one opponent per call (state 27, 0xb05b84),
   car index `[game+0x1a38]` up to `[game+0x10c84]` (§2.3).

Game modes (name list 0x9f5194, mode *m* = entry *m* + 5): 0 Elimination,
1 Head to Head, **2 Cup**, 3 Endurance, …, 12 Tournament, …, 23 Split
Screen MP, 24 P2P (OMP). So 0xb091d4's "mode 0xc" path (per-index desc
`0x12e9af8` → `0xc5c558`) is the removed Tournament mode, and "mode
0x17" (per-car table at `[game+0x10bb8+0x90]`) is split-screen. Neither
is reachable from a selector Cup.

### 2.1 Opponent table (0xb09c44)

- Count: `[game+0x10c84]` = mode vfunc +0x20 = car count − 1
  (StandardRaceMode: 0xb244e0 → +0x18 = 0xff5fc4).
- Record *i* (0-based) at `game+0x113c0 + 0x98 × i`. The car id is set
  with `0x134be98(record, id)` at 0xb09e9c. Profile *i* comes from
  `0x135b9a8(game+0x12d50, i)`.
- Desc for every record (x21), before the loop:
  - byte `game+0x16ea1` set (*Car › ALL ONE CAR*): `[game+0x10bb0]`;
  - else `c5c558(mgr, [game+0x113b0], 0)`;
  - `[game+0x113b0]` = −1: mode vfunc +0x28 (StandardRaceMode: 0xb244ec
    returns 0). A null desc then takes the profile's car
    (`profile+0x94`, 0xb09fa4).
- Byte `0x1f984ec` (getter 0xbd723c): "AI trainer" mode, 42 opponents,
  name "AI TRAINER CAR". Its only setter, 0xbd7248, has no caller and no
  pointer in the lib, so the byte stays 0 (`.bss`). Dead.

### 2.2 RANDOM OPPONENT CARS (byte `game+0x16ea2`)

0xb09df8: `ldrb w8, [x20, #1]` (x20 = `game+0x16ea1`). When set, each
record gets `x21 = c5c514(mgr, random(count of all descs), 0)`
(0xb09e00..0xb09e30). Debug menu *Car › RANDOM OPPONENT CARS* (handler
0xa68004, [debug-menu-entries.md](debug-menu-entries.md) #59). It draws
from **every** desc, including hidden and unreleased cars.

### 2.3 OPPONENTS (0xb0a584)

Per call, car index `w19` (1..42), car `x = [game+0x5508] + 0xaa0 × w19`,
record `w19 − 1`:

- 0xb0a718: `x22 = c5c558(mgr, record car id, 1)`.
- 0xb0abec: `profile = mode vfunc +0x30(w19 − 1)` (StandardRaceMode:
  0x103dbd0 → 0x101d5d4). If there is a profile, mode vfunc +0x28 is 0
  and ALL ONE CAR is off, then `x22 = c5c558(mgr, profile+0x94, 1)`
  (0xb0ac40), the profile's car. The profile also gives the stats inputs:
  `s8` = upgrade % (`+0x98`), `s12..s9` = stat targets (`+0x9c..+0xa8`).
- Every path reaches 0xb0aebc (0xb0ac00, 0xb0abe8 and 0xb0b394 jump
  there):
  - 0xb0aed8: livery `0x1348f08(game+0x1f390, x22)` → `0xc281c0(car,
    livery)`. If the car has no livery: "No valid livery found for car:
    %s index: %d. Defaulting to livery 0." (0xb0af50).
  - 0xb0af8c: **`c2f2b4(car, x22, …)`**: the car's model is (re)set to
    this desc. On failure: "Failed to load opponent car: %s" (0xb0afb8),
    and the loop goes on.
  - 0xb0b0e4..0xb0b118: stats, with `s12 > 0` → `0x12f4808(x22, 4
    targets)`; else `s8 > 0` → `0x12f47cc(x22, s8)`; else
    **`0x12f443c(x22)`** (stock). With ALL ONE CAR they come from car 0
    instead (0xb0b050).
  - 0xb0b1d0: `0xc2816c(car, stats)`, the same setter race set-up uses.
  - 0xb0b218: the record is updated from the local copy, then
    `[game+0x1a38] += 1`.

`c2f2b4` → `0x159c058` → `0x156b26c` (CarAppearance, "Couldn't find the
mesh group for %s"). It stores the desc at `CarAppearance+0x4938`
(0x156b514), with `CarAppearance = [[car+0x278]]`.

## 3. Where a pool goes

### 3.1 Proposed: 0xb0aed0 (in OPPONENTS)

`0xb0aed0: mov x1, x22` → `bl pool_desc`. State there: x0 =
`game+0x1f390` (set at 0xb0aecc), x8 = `[game+0x5508]`, x9 = 0xaa0 (both
used at 0xb0aed4), x19 = car index, x20 = game, x22 = the desc chosen so
far. The stub:

- flag clear (byte 0x1fa0530, the bench flag) or no pool: `mov x1, x22`,
  return;
- else: `d = c5c558([0x1f9b680], pool[(x19 − 1) % n], 0)`; if `d` ≠ 0
  then `x22 = d`. Set `s8 = 0`, `s12 = −1` (d8/d12 are the caller's
  live stats inputs, so 0xb0b104 falls to `0x12f443c(x22)`, stock stats
  of the car's own desc). `mov x1, x22`. Return with x0, x8, x9
  preserved.

Why there:

- It is after the record and profile choices, so it works whichever
  branch the selector takes (§2.3). It is also the last point before the
  livery, car init and stats, which all read x22. So the car gets its
  own livery, model and stats with no other site.
- Stock stats come from the same stub. No second site is needed for AI
  cars.
- `rr3_patch_sites.py find 0xb0aed0 0xb0aed4`: free. Nothing in
  0xb09c44..0xb0b3a0 is written by any tool.

Not covered: the record copy at 0xb0b218 keeps the old car id (the
player's). Nothing found reads it later, but that is not traced (results
screen, replay). If it matters, the stub can also write the id into the
caller's local copy (`[sp+0x120]`, as used at 0xb0b21c).

### 3.2 Alternative: the RANDOM OPPONENT CARS branch (0xb09df8)

Replace the random pick with `pool[i % n]`, so the opponent records hold
the pool cars. It is cleaner for the records, but 0xb0a584 may still
replace the desc with a profile's car (0xb0ac40) if the selector has
profiles. Not traced, so this is less sure than §3.1. Stats would still
need a site.

### 3.3 Race set-up (0xb091d4) needs nothing

Its desc for AI cars is replaced by OPPONENTS anyway, as in every career
race. Two places compare against `[game+0x10bb0]` rather than the car's
own desc (stats 0xb09b20, livery copy 0xb09b70). They only matter for
car 0 (the player's car, parked).

## 4. Where the pool comes from

| Source | How | Cost | Safety |
|---|---|---|---|
| **A. Own file** `files/doc/ai_bench_pool.txt` (recommended) | car ids separated by spaces, commas or new lines; `fopen`/`fgets`/`strtol` (PLT 0x1e17ce0, 0x1e18ad0, 0x1e17d50), opened with the cave's `bench_fopen` like the lap file | small | No file or empty file = today's copies. Ids with no desc are skipped (`c5c558` = 0). Any mix of cars, in any order. |
| B. OMP group key from the phone's `onlinemp.dat` | `std::map<string, …>::find` 0xf83d9c on `[[GOT 0x1f6dac0]]+0x288`; node value at `+0x38` = vector (8-byte entries, desc pointers, inferred from the loader's `c5c558` at 0xf72b6c). The OMP object is built at game start (0x10ac998, ctor 0xf723bc → loader 0xf7284c), so it is there offline. | medium | Needs a key from somewhere (a file again, or a fixed string per build). Only the groups in the file: no "group plus extra cars". iPhones lack our `PRR_` groups (not a concern for an Android test build). |
| C. Debug menu choice | a new entry or a row in the selector UI | large | UI work. No gain over A for a test build. |

A PC helper (for example `rr3_ai_bench.py pool PRR_GT4_2018_19 483`)
can write the file from `tools/rr3-omp-groups.json` plus extra ids. Tom
pushes it with adb (`adb-guide.md` Part 6 for `files/doc`).

**Storage:** the cave is code (read-only). The ids need writable memory,
or none at all:

- read the file in the stub on every call (42 opens at load; the lap
  logger already opens once per lap); or
- read it once in `bench_setup` into a spare `.bss` area (EA's dead
  benchmark mode has statics near the flag 0x1fa0530, not checked).

The patch session picks one. Cave space: 1284 bytes free after
ai-bench@v4 (0xfee694..0xfeeb98, `rr3_patch_sites.py caves`).

**Order on the grid:** car *i* gets `pool[(i − 1) % n]`. With 42 AI and a
pool of 7, each car runs 6 times, spread through the grid. With v4 (no
traffic) the grid slot only changes lap 1.

## 5. Each car's own id in the lap logger

- `bench_lap` (0x1016d50) has w20 = timing car index. The timing update
  0x1017364 walks cars 0..`[timing+0x18]` − 1, which is also the car
  array's order. So timing index = car index (inferred; it fits the b64
  logs, where car 0 is the player's car).
- Id: `game = [[GOT 0x1f6d5d8]]` (0x1fb2688); `car = [game+0x5508] +
  0xaa0 × index`; `app = [[car+0x278]]`; `desc = [app+0x4938]`; `id =
  [desc]` (32-bit). Null-check app and desc and write −1 if either is 0.
  The race update reads the same chain (0xb15e7c..0xb15e84 `ldr w1,
  [desc]`).
- The line format stays `car id, car index, lap, lap ms`. Only the id's
  source changes, from the garage car to the car's own desc. Without a
  pool it gives the same value as today (every car is the player's car).

## 6. Risks

- **Car files must be on the phone.** DOWNLOAD_CARS (state 9) runs long
  before OPPONENTS (27). Its list (0xb0772c..0xb07db8) is the player's
  desc plus the event's car vector (`[game+0x113a0]+0x130 → +0xa8`), and
  every Tournament car for mode 12. Pool cars are not on it. EA's RANDOM
  OPPONENT CARS has the same gap.
  - A missing car: `c2f2b4` fails, "Failed to load opponent car" is
    logged and the loop goes on. What the race does with that car
    (invisible, crash) is unknown.
  - Safe use: a pool of cars that are already on the phone (each raced
    once in the selector, or Settings → Download All).
  - Or a second hook at 0xb0772c (free) that appends the pool descs to
    the download list.
- **Memory.** Every distinct model loads its own meshes and textures.
  Career and OMP grids mix several models (OMP up to the player limit),
  so 6–8 models over 42 cars is likely within what the game handles.
  42 *different* models has never been done by EA as far as we know: it
  may run out of memory or load slowly. Advice: keep the pool to about
  8–10 distinct cars until a test says more is fine.
- **Load time:** one model load per distinct car, plus livery and sound
  set-up. Expected to be like a career race with mixed cars.
- **Sounds, physics, grid:** car sounds load in CUBEMAP (state 28, after
  OPPONENTS) and physics comes from each car's own desc and stats.
  Career races already run mixed grids this way. Nothing found assumes
  one model for the whole grid. Not checked in game.
- **Bench fairness:** each car keeps its own livery (mass is not a
  livery matter). Skill is the global AI Skill (Hard = 100) for all.

## 7. Side finding: who sets the AI copies' stats today

OPPONENTS (0xb0a584) calls `0xc2816c(car, stats)` at 0xb0b1d0 for every
AI car (1..42), after race set-up's call at 0xb09b40. So in a selector
Cup the AI stats come from 0xb0a584:

- stock (`0x12f443c`), unless the opponent profile sets an upgrade %
  (`0x12f47cc`) or stat targets (`0x12f4808`);
- the player's car's stats only with ALL ONE CAR.

So [ai-lap-bench.md](ai-lap-bench.md) §7.2's "every AI copy gets the
player's own upgrades" holds for car 0 only, and `stub_stock` (0xb09b14)
changes only the player's car. **Tom (2026-12-06): we already knew the
AI copies were stock.** No in-game check needed.

## 8. Untested assumptions

- 0xb0a584 runs for car indices 1..42 in a selector Cup. The start is
  `[sp+4]` stored at 0xb0a4a4 = mode vfunc +0x10 (0xf1ae8c,
  `max(1, [mode+0x24])`, the human car count); the end is
  `[game+0x10c84]`.
- Whether selector opponents have a profile (vfunc +0x30 non-null), and
  what its `+0x98..+0xa8` hold. §3.1 doesn't depend on it, as long as
  the stub forces s8/s12.
- `c2f2b4` loads a different model on a car that race set-up already
  set up with the player's model. Career races do exactly this, so it is
  expected to work.
- The OMP group map's node value is a vector of desc pointers (§4 B).
- Timing index = car index (§5).

## 9. Next

- Decided (Tom, 2026-12-06): own file (§4 A), created as needed; no
  download-list hook yet (later, once everything else is set up).
- Decided (Tom, 2026-12-06), pool file spec:
  - `files/doc/ai_bench_pool.txt`, plain text: car ids separated by
    spaces, commas or new lines; `#` starts a comment.
  - AI car *i* gets id `(i − 1) % n`; at most 64 ids.
  - No file, an empty file or no valid ids → copies, as today. Unknown
    ids are skipped.
  - The stub reads the file for each AI car; nothing is stored.
- Then a patch session: `rr3_ai_bench.py` v5 = v4 + `pool_desc` at
  0xb0aed0 + logger id from the car's own desc. Pool cars must already
  be on the phone until the download-list hook exists (§6). Sites and caves checked again with
  `rr3_patch_sites.py find` / `caves` there.

## 10. Pool run: every car ran at the M4's pace (research, 2026-12-06)

First pool run (Tom, 2026-12-06, #1473): b64-alpha, lib 3c4e681f
(`ai-bench@v5`, `trim@v14`), Daytona Road Course, 42 AI, pool `319 321
376 377 483`, garage car BMW M4 GT3 (483), stock. The grid was mixed and
each car's own id was logged, but the five cars' mean laps were within
0.09 s (single-car runs: 0.84 s), all close to the M4's 95.953 s
(`tables/ai-bench/ai_bench_PRR_GT3_2018_22_Daytona_pool.csv`).

Read-only research, develified lib (md5 `0e8cc145…`). [R] = read in the
disassembly, [I] = inferred. Nothing tested in game. No code, no build.

### 10.1 Short answer

- **Most likely cause: Car › ALL ONE CAR was on.** With the byte
  `game+0x16ea1` set, OPPONENTS (0xb0a584) skips each car's own stats
  and gives every AI car **a copy of car 0's stats** (the player's M4)
  [R]:
  - 0xb0b048 `ldrb w8, [x25]` (x25 = `game+0x16ea1` on every path into
    0xb0aebc; the profile path saves it at 0xb0ac18 and restores it at
    0xb0b38c) [R];
  - set → 0xb0b050: `stats = [[game+0x5508]+0x2d8]`, car 0's stats,
    then its vfunc +0 (0x12fc848), which builds a new stats object from
    **that stats' own desc** (`stats+0x4a8`, the M4) and copies its
    modifier lists [R]; then 0xb0b11c..0xb0b1d0 as usual, ending in
    `0xc2816c(car, stats)`.
  - The v5 stub at 0xb0aed0 still sets the pool desc, so the model,
    livery, mass and size are the pool car's and the logged id is right.
    Only the stats (engine, gearbox, grip, top speed, the AI's corner and
    braking speeds) are the M4's.
- **It fits the numbers.** The M4 rows match the M4's single-car run
  (+0.001 s). The other four are 0.03–0.09 s slower than the M4, in a
  tight group: M4 stats on a heavier or larger body. Mass and size are
  set per desc after the model loads (0xc2e4f8: `desc+0x5dc` mass,
  wheel positions and size from CarAppearance into the physics object
  `car+0x288 +0xed0..+0xedc`) [R]. Without ALL ONE CAR (§10.2–10.6),
  every pace input found is the car's own, so the cars would not
  converge [I].
- **Why it was on is a guess.** `trim@v14` (in b64-alpha) shows ALL ONE
  CAR in the limited menu, and `docs/ai-bench.md` says to check it. Its
  label shows no state, and its handler 0xa67fe0 just flips the byte
  (`eor w10, w10, #1`) [R]. One press to "see" it turns it on. The byte
  is in the game object and is 0 after a game restart. **Tom: was it
  pressed before the pool run?**
- **Rubber banding:** none found on the Cup's path (§10.7). The only
  in-race change to an AI car's skill is EA's random skill drift
  (`AISkillVariance`), and only NASCAR mode builds it.

### 10.2 Lead 1: what race set-up (0xb091d4) leaves behind

Race set-up gives every car the player's desc. For each car, OPPONENTS
redoes or ignores what it built [R]:

| Race set-up builds | Address | OPPONENTS (0xb0a584) | Pace? |
|---|---|---|---|
| model, CarAppearance | 0xb09818 `c2f2b4` | redone, 0xb0af8c `c2f2b4(car, x22)`. `c2f2b4` only loads the appearance (0x159c058) and stores the desc at `CarAppearance+0x4938` | no |
| mass, size, wheel positions in `car+0x288` | 0xb098a8 `c2e4f8` | redone, 0xb0b214 `c2e4f8` from the new desc | yes, per car |
| stats `car+0x2d8` (engine, gearbox, grip; the perf cache `car+0x298` is cleared by 0xc2816c → 0x12f9b40 and rebuilt on demand) | 0xb09b40 | replaced, 0xb0b1d0. Own desc, or a copy of car 0's with ALL ONE CAR | yes |
| skill `car+0x73c/+0x740` from 0x1400ab4 (the same for every car) | 0xb09550 | replaced only when the opponent has a profile (0xb0ad70, profile+0x178) | no: AI Skill Hard overrides it (0xbd3bb4) |
| paint and customisation `car+0x360` (the garage car's `+0x270`; 0xd32de8 debug colours) | 0xb0952c | not touched | no [I] |
| driver data `car+0x510..+0x5c0` from `game+0x1550..+0x1600` | 0xb09964..0xb09a04 | not touched | no [I] |
| flags `+0x41c`, `+0x68d`, `+0x68e` via 0xc27fd8 | 0xb0982c.. | `+0x41c` redone (0xb0b020) | no [I] |

Car objects, including the physics object (`car+0x288`, 0xfb8 bytes) and
the AI skill struct, are made by 0xc27acc with no desc. Nothing in them
is built from the player's car [R].

### 10.3 Lead 2: AI speed planning is per car

- AI subsystem factory 0x1008a2c: one per car, given that car's physics
  `car+0x288` (0x1008b80) [R].
- **Corner speeds** (lookahead, 0x1424d34, the class at `car+0x288
  +0xf58..`): every update, for each spline node ahead, it computes a
  speed from **that car's** stats `[car+0x2d8]` (0x12f4d44 grip, then
  0x1590008 with the node's curve) and perf `car+0x298` (0x12f9de0,
  0x12f9e48, 0x12f4e04) [R]. Nothing is cached per race or shared
  between cars [R]. The list (`car+0x288+0xf60`, 0x18-byte entries) is
  sized at physics reset (0x1584a0c → 0x1424c80) [R].
- **Braking** (0xbd3fe0 "BrakeEstimate", 0xbd424c): uses the car's own
  perf (0x12f9b4c on `car+0x298`), speed (`car+0x288+0x154`), the
  lookahead entries above, and the skill (`car+0x738+4`, 0xbd3bac) [R].
- Racing line generation (RacingLineGenerator, 0x1370xxx) is track
  geometry. No car input was seen, and it was not followed further [I].

So the AI's target speeds come from each car's own stats. With ALL ONE
CAR on, those stats are the M4's for every car, so every AI plans the
M4's speeds [I].

### 10.4 Lead 3: OPPONENTS re-inits the physics

Yes, through the stats: `0xc2816c(car, stats)` replaces `car+0x2d8` and
clears the perf cache. After the model has loaded, 0xc2e4f8 sets mass,
inertia and size from the new desc [R]. No other per-car physics object
is built from a desc. The stats object holds the engine, gearbox and
grip models (0x12f443c: sub-objects at `+0xa8`, `+0x178`, `+0x350`; init
from the desc by vfunc +0xf0) [R].

### 10.5 Lead 4: values shared by the whole race

- `0x1400b40` (pct): only for the script `scripts/play_timing.txt`
  (0xb09aec). Not a Cup [R].
- `0x1400ab4`: one skill for every car (race set-up, 0xb0953c). Overridden
  by AI Skill Hard [R].
- **Opponent modifiers** (0xb0a740..0xb0a9d4, only with a current event
  `[game+0x113a0]`): four values `OpponentTopSpeedModifier`,
  `…AccelerationModifier`, `…StoppingPowerModifier`, `…GripModifier`
  from the event's `OpponentModifierSkillLerp` table at the series skill
  (0x1372f90, clamped 0..100). They are added to the stats (vfunc +0x70
  0x12fc708 → 0x1309aa8 type 2) as a **share of each car's own desc
  stats** (`desc+0x330..+0x37c`). Every car gets the same percentage, so
  the differences stay [R].
- **Event stream type 9** (0xb0aa38): the upgrade % `s8` comes from the
  player's garage car stats. The v5 stub sets `s8 = 0`, so it does not
  apply to pool cars [R].
- `game+0x16ea1` ALL ONE CAR: the cause in §10.1 [R].

### 10.6 Lead 5: career mixed grids

Career races build their AI in the same OPPONENTS state with ALL ONE CAR
off: each car's own desc (record or profile) and own stats, with the
profile's upgrade % or stat targets [R]. That is why career grids have
per-car pace. A pool car with ALL ONE CAR off takes the same path, with
stock stats [I].

### 10.7 Rubber banding

Tom (2026-12-06): *"Research also if rubber banding exists, I want to get
rid of that completely"*.

**No catch-up keyed on the player's car or the gap to it was found on
the path a Race Selector Cup uses.** What exists:

- **AI skill.** Each car has `car+0x738`: +0 override (−1 none), +4
  current, +8 normal [R]. The current skill is set when the car is made
  (0xbd3320 → 0xbd3c14) and when opponents load (0xb09550, 0xb0ad70)
  [R]. With AI Skill Hard the global override 100 wins (0xbd3bb4) [R].
- **`AISkillVariance` (random skill drift), NASCAR only.**
  `RuleSet_SkillVariance` (vtable 0x1ea7548; tweakables `SkillVariance`,
  `SkillVarianceFallOffMin`, `…FallOffMax`, `SkillVarianceInterval`)
  gives each car an `AISkillVariance` subsystem (0x102b190 → 0xbd31b4).
  Its update 0x102ae94 sets current skill = skill + a random value
  between −variance/2 and +variance, redrawn every interval (0x1185a3c)
  [R]. Nothing in it reads positions or gaps [R], so it is a drift, not
  a rubber band. The rule set is built in only one place, 0xfffe24 in
  the **NASCARMode** constructor (0xfffb3c, mode 20) [R]. No other
  constructor or pointer exists [R]. StandardRaceMode (the Cup, ctor
  0x103d9fc) adds only the "grid" rule set [R].
- **Per-car random speed offset** `car+0x854`, added to corner speeds in
  0xbd424c. It is set to a 0..0 range at OPPONENTS (0xb0ad90, profile
  path) [R] and at car creation (0xc27770) [I], so it is 0 [I]. Not
  gap-based [R].
- **Tweakables** `TWEAKABLE_AI_SLOW_DOWN` (id 0x218),
  `TWEAKABLE_AI_SPEED_LIMIT` (0x21c), `…_SPEED_LIMITER_ENABLED` (0x21b):
  registered at 0x143d5xx..0x143d7xx. The only reader found is the debug
  menu (0xa5d690, the limiter switch) [R]. No race code reads their
  values [R].
- Other strings checked: `aiperformancepos.csv` (EA's dead bench mode,
  0xfec390), `Boosted Threshold` (front end 0xd1e874), `m_iHandicap`
  (save reader 0x152faec), `eSpeedLimiting` (debug output 0xc29150).
  None is a catch-up [R].
- **In-game hint:** in the v4 runs the back half of the grid was as fast
  as the front (96.733 / 96.735 s, §12 of `ai-lap-bench.md`), with the
  player's car parked a lap or more behind. A rubber band keyed on the
  player would slow the AI down there [I].

**To remove:** nothing found on the Cup's path. If Tom wants NASCAR's drift
gone too: 0x102af08 `add w8, w0, w20` (`0800140b`) → `mov w8, w20`, so
current skill = skill with no drift (`rr3_patch_sites.py find 0x102af08
0x102af0c`: free). That is a separate patch, and only matters in NASCAR
races.

### 10.8 Proposed fix for v6

1. **Check first (no patch):** restart the game (the byte resets to 0),
   don't touch Car › ALL ONE CAR, and run the same pool again. If the
   pool means spread back towards the single-car results (0.84 s), §10.1
   is confirmed. If they still bunch at the garage car, §10.1 is wrong
   and the next suspects are the leftovers in §10.2 marked "no [I]".
2. **v6: make the pool immune to ALL ONE CAR.** In `pool_desc`, on the
   path that uses a pool car (where it sets s8/s12, 0xfee7a4), add
   `adr x25, <a zero byte in the cave>`. Then 0xb0b048 and 0xb0b0d4 read
   0, and the pool car gets its own stock stats even with the switch on.
   - Safe: x25 is only read at 0xb0b048 and 0xb0b0d4 after 0xb0aed0 on
     this call. The caller's epilogue restores x25 from its frame
     (0xb0b298), and the profile path's reload (0xb0b38c) runs before
     0xb0aebc [R].
   - No new site. Cave: 4 bytes more (+ a zero byte if none is kept
     already). The bench cave has 892 bytes free after v5
     (`rr3_patch_sites.py caves`: 0xfee81c..0xfeeb98).
   - Without a pool (no file), nothing changes: ALL ONE CAR works as EA's
     switch.
   - Alternative: a second site 0xb0b048 (`ldrb w8, [x25]` → `bl stub`
     that answers 0 when the flag and pool are active). `find 0xb0b048
     0xb0b04c`: free. One more site for the same result, so (2) is
     preferred.
3. **Docs:** `docs/ai-bench.md` should say plainly that pressing ALL ONE
   CAR turns it on (no label change), and that a restart clears it.

### 10.9 Untested assumptions

- ALL ONE CAR was on in the pool run (§10.1). If it was off, the cause
  is still open.
- The residual 0.03–0.09 s comes from mass and size per model (0xc2e4f8)
  [I].
- `car+0x854` offset is 0 on the no-profile path (0xc27770 arguments
  read as 0) [I].
- No rubber band in the AI updates (0xbccc5c 1pt5, 0xbd34dc Classic):
  their calls were listed, but not every callee was read.
- Racing line generation has no car input (§10.3) [I].
