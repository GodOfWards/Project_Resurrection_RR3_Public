# AI lap-time bench for a test build (summary)

A library patch for **test builds only**. It turns every Debug Race
Selector race into an AI lap-time bench: the cars run on stock stats with
no car-to-car contact, and every car's lap times go to a file. Tom asked
for it on 2026-12-03 (#1435), to compare cars inside our custom car
groups without relying on PR.

- v1 (2026-12-03), tested in b64-alpha on 2026-12-04: the grid loads but
  the race never starts.
- v2 (2026-12-05): adds the race start; the game crashed when the race
  loaded (2026-12-05).
- v3 (2026-12-05): EA's benchmark mode is dropped. The race is the
  game's own Cup race, with our pieces added. Tested in b64-alpha on
  2026-12-05: the race runs, the cars drive through each other, and the
  lap file is written (two runs; results below).
- v4 (2026-12-05): v3, plus the AI ignores other cars and nobody
  drafts. Used for the GT3 results below.
- v5 (2026-12-06): v4, plus a car pool: the AI cars come from a list
  of car ids in a file, so one race compares a whole group. Each lap
  line carries that car's own id (#1473). Used for the group results
  below.
- **v6 (2026-12-07, current, untested in game):** v5, plus a per-car
  Balance of Performance (BoP) from a second file: each listed car's top
  speed, 0-60, braking and grip are scaled by a percentage, so a BoP
  value can be measured on the bench before it goes online (#1491,
  step 1).

Research: [../analysis/ai-lap-bench.md](../analysis/ai-lap-bench.md),
car pool [../analysis/race-selector-car-pool.md](../analysis/race-selector-car-pool.md),
BoP [../analysis/omp-bop.md](../analysis/omp-bop.md).
Detailed version: [details/ai-bench-details.md](details/ai-bench-details.md).

> **Not for public builds.** With this patch, every Debug Race Selector
> race is a bench race: stock cars, no contact, the AI ignores other
> cars, no drafting, lap times logged, and (v6) the BoP file applied.

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## What v5 and v6 change

- **When:** in a Debug Race Selector race (event 18130), and never in
  online multiplayer (OMP). Career, Time Trial, OMP and other races are
  unchanged. A switch (EA's unused benchmark flag) is set at race set-up
  for these races and cleared for every other race.
- **The race itself:** unchanged. A Race Selector Cup is built as the
  game's normal Cup race (countdown, lights, rules). v1 and v2 used EA's
  leftover `AiPerformanceMeasuringMode` instead, which lacks the normal
  race set-up: v1's race never started, v2 crashed.
- **Stock cars:** the AI cars in a Race Selector race are already stock:
  the game sets their stats when it loads the opponents, after race
  set-up. The stock-stats change from v3 only affects your own car,
  which also gets its stock stats with the switch on. (Until v4 these
  docs said the AI copies got your upgrades; research #1473 showed they
  don't.) Pool cars get their own stock stats too.
- **No contact:** cars drive through each other. Walls still count.
- **Lap times out:** each lap a car completes (10 s or more, as the game
  counts laps) adds one line to
  `Android/data/<package>/files/doc/ai_bench_laptimes.csv`.
- **EA's own test loop stays off:** with the switch on, a front-end hook
  would start career events by itself. The patch skips it, as v1 did.
- **AI skill:** not patched. Set the debug menu's AI Skill to Hard
  (skill 100 for every AI).
- **The AI ignores other cars (new in v4):** in v3 the AI still slowed
  down behind cars and steered around cars next to it, even though it
  could not touch them. That cost cars in traffic about 2 s a lap. In v4
  the AI no longer looks at other cars at all: it drives its racing line
  as if alone. It still keeps off the walls.
- **No drafting (new in v4):** no car gets a slipstream speed boost from
  the car in front, and the AI no longer moves over to chase a
  slipstream.
- **Car pool (new in v5):** if `files/doc/ai_bench_pool.txt` holds car
  ids, the AI cars take them in turn: AI car 1 gets the first id, car 2
  the second, and so on; after the last id the list starts again. With
  7 ids and 42 AI cars, each car runs 6 times, spread over the grid.
  Without the file (or with no valid id in it) the AI cars are copies of
  your car, as before. Your own car is never changed.
- **BoP (new in v6):** if `files/doc/ai_bench_bop.txt` lists a car, every
  car with that id in a bench race (pool cars, AI copies and your own
  car) gets its four stats scaled by the listed percentages. It uses the
  game's own stat modifier (the one EA's `Opponent…Modifier` event keys
  and the `STATS_OVERRIDE` job feat use), added when the race car gets
  its stats. Without the file, or for a car not listed, nothing changes.
  Only bench races: OMP and every other race never read the file.

One line per lap, no header; the file grows race after race:

```
car id, car index, lap, lap ms
336, 7, 2, 93412
```

- `car id`: the id of the car that drove the lap (v5). `-1` if the game
  has no car desc for it. (v3, v4 wrote the car you picked in the
  garage on every line.)
- `car index`: the car's slot in the race (0..42).
- `lap`: 1 = first lap.
- `lap ms`: that lap's time in milliseconds.

There is no track column: note the track for each run yourself (or
rename the file between runs).

## The pool file (v5)

`Android/data/<package>/files/doc/ai_bench_pool.txt`, plain text:

- car ids separated by spaces, commas or new lines (any character that is
  not a digit separates two ids);
- `#` starts a comment, to the end of the line;
- order matters: AI car *i* gets id number (*i* − 1) mod *n*;
- at most 64 ids; the rest are ignored;
- an id the game has no car for is skipped (the others close up);
- the game reads the file again for every AI car while the race loads,
  and keeps nothing. Change it between races (no restart needed);
- delete it (or empty it) to get copies of your car again.

Example: the GT4 group `PRR_GT4_2018_19` (its six car ids from
`tools/rr3-omp-groups.json`) plus car 591:

```
# PRR_GT4_2018_19 + 591
336 333 334 337 369 335 591
```

Copy it to the phone:

```
adb push ai_bench_pool.txt /sdcard/Android/data/com.ea.games.r3_row/files/doc/ai_bench_pool.txt
```

(`Permission denied`: [adb-guide.md](adb-guide.md) Part 6.)

**Pool cars must already be on the phone.** The game downloads the race's
cars before it picks the opponents, and it doesn't know about the pool.
Race each pool car once in the Race Selector first, or use Settings →
Download All. A car whose files are missing fails to load ("Failed to
load opponent car" in the log); what the race does then is unknown. A
hook that adds the pool to the download list comes later.

**Keep pools to about 8–10 different cars** until a test shows more is
fine. Every different car model loads its own meshes and textures; 42
different models may run out of memory.

**Car › ALL ONE CAR must be off:** with it on, the game takes the AI
stats from your car instead of each car's own. The pool file is still read
with it on: the AI drive the pool's cars, at your car's pace. (With
your own car the only pool car, it makes no difference: one Mercedes
AMG GT3 run with it on and one with it off gave the same lap within
0.012 s.) Both switches default to
off and reset when the game restarts. Up to `trim` v13 (e.g. b64-alpha
with trim@v13) the limited debug menu doesn't show ALL ONE CAR or RANDOM
OPPONENT CARS (the Car list starts at ALL HIGH LOD), so they stay off
(Tom, 2026-12-06); from `trim` v14 (issue #1473) it shows both, so you
can check them (the full menu always did). In v14 and the full menu
neither button shows ON or OFF (EA's menu has no value for them: RANDOM
OPPONENT CARS ends in a bare colon) and ALL ONE CAR's text is very
large; from `trim` v15 (issue #1473) they read **One Car: ON/OFF** and
**Random Opp: ON/OFF**. RANDOM OPPONENT CARS gives each
opponent a random car from every car in the data, unreleased ones too,
and those may not be downloaded; what it does together with a pool is
not checked. Keep it off for a bench.

## The BoP file (v6)

`Android/data/<package>/files/doc/ai_bench_bop.txt`, plain text, one
line per car:

```
car id, top speed %, 0-60 %, braking %, grip %
```

- Each value scales that stat: `stat × (1 + value / 100)`. The stats are
  the car's own (top speed in mph, 0-60 in s, braking distance in ft,
  grip in g), as the game derives the physics from them.
- **Signs:** top speed and grip: a negative value is **slower**. 0-60
  (a time) and braking (a distance): a **positive** value is **slower**.
  So "2 % slower on all four" is `-2, 2, 2, -2`.
- Numbers: `-2`, `+1.5`, `0.25`, `.5`. Separators: commas, spaces, tabs,
  `;`, `%`.
- `#` starts a comment, to the end of the line.
- Missing values count as 0 (`570, -1` changes only top speed); values
  after the fifth are ignored.
- Each value is limited to −50..+50.
- One value set per car id. If a car has several lines, the last one
  counts.
- The game reads the file again each time a car gets its stats while a
  bench race loads, and keeps nothing. Change it between races (no
  restart, no new build).
- Delete it (or empty it, or comment the line out) for no BoP.

Example, the Ferrari 499P 2 % slower on all four stats:

```
# car, top speed, 0-60, braking, grip
570, -2, 2, 2, -2
```

Copy it to the phone as the pool file:

```
adb push ai_bench_bop.txt /sdcard/Android/data/com.ea.games.r3_row/files/doc/ai_bench_bop.txt
```

PR shown in menus doesn't change (it comes from the upgrade level, not
the stats), and nothing is written to the garage or the save: the
modifier lives on the race car's stats, which the game frees after the
race.

### First BoP test (v6, #1491)

Goal: show that the modifier moves AI lap times, and by how much per %.

1. Pool file: the hypercar pool `559 563 567 570 605`.
2. Run without a BoP file first (the reference), then each step below,
   on the same track, one race each (How to run a bench, below).
3. BoP file: `570, -2, 2, 2, -2` (the 499P 2 % slower on all four).
4. Then one stat at a time:
   - `570, -2, 0, 0, 0` (top speed);
   - `570, 0, 2, 0, 0` (0-60);
   - `570, 0, 0, 2, 0` (braking);
   - `570, 0, 0, 0, -2` (grip).
5. Per run: the 499P's lap (mean best lap of its AI copies) and its gap
   to the reference run. The other four cars should not move (a check
   that only car 570 is changed).
6. Results to `tables/ai-bench-results.csv` and #1491.

Rename `ai_bench_laptimes.csv` after each run, as below, with the BoP in
the name (e.g. `ai_bench_PRR_HYPER_Daytona_bop570-ts2.csv`).

## How to run a bench (v5, v6)

v3 and v4 were tested this way (2026-12-05), one race per car. With v5
and a pool file, one race covers the whole group.

1. With a pool file: put it on the phone (above); any car will do in the
   garage. Without one: pick the car in the garage, stock (no upgrades);
   Race Selector gives the AI copies of it.
2. Debug menu: AI Skill = Hard. Race Selector: AI level 100. One
   Interlagos run at a lower level was 0.07–0.14 s a lap faster than the
   runs at 100 (Tom, 2026-12-06), so a run below 100 can't be compared.
3. Debug Race Selector: a Cup race, 3 laps, 42 opponents, on a track with
   43 grid spots. Daytona Road Course is the only road course with 43
   (`tables/track-grid-spots.csv`). On other tracks, set the opponents
   to the grid spots minus one (Laguna Seca, Silverstone: 22 spots, 21
   opponents; Interlagos: 28 spots, 27; Bathurst: 44 spots, up to 43).
4. Start the race. The race only ends when your own car finishes: with
   your car parked, the AI keeps driving after its 3 laps. The file stops
   at the set lap count, so leave the race once every AI car has
   finished (or drive your car to the finish).
5. Without a pool: repeat for every car of the group, into the same
   file: each line carries the car id.
6. Rename the file after the group, then copy it off the phone:
   ```
   adb shell mv /sdcard/Android/data/com.ea.games.r3_row/files/doc/ai_bench_laptimes.csv /sdcard/Android/data/com.ea.games.r3_row/files/doc/ai_bench_PRR_GT3_2018_19_LagunaSeca.csv
   adb pull /sdcard/Android/data/com.ea.games.r3_row/files/doc/ai_bench_PRR_GT3_2018_19_LagunaSeca.csv
   ```
   - Name: `ai_bench_<group key>_<Track>.csv`. Use the group key from `tools/rr3-omp-groups.json` / #1270.
   - A second file for the same group gets a suffix (`_run2`).
   - The bench starts a new `ai_bench_laptimes.csv` for the next group.
   - `Permission denied`: fix the `files/doc` folder
     ([adb-guide.md](adb-guide.md) Part 6). The fix only helps files
     written after it.
7. Per car: each AI car's best lap from laps 2 and 3, then the mean over
   that car's AI copies (all 42 without a pool; with a pool, the lines
   with that car id). Leave out car index 0 (your own car) and lap 1.
8. Keep the file in `tables/ai-bench/` and add one row per car to
   `tables/ai-bench-results.csv`.

### Results

- **v3 (2026-12-05), Ferrari 488 GT3, two runs.**
  - The file matches the game's results screen to the millisecond.
  - The AI still steered around nearby cars, so the back half was about
    2 s slower than the front.
  - Medians of the top five best laps were 96.567 s and 96.536 s.
- **v4 (2026-12-05), GT3 group, one run per car.**
  - Within one run, each car's 42 copies are within about 0.02 s (sd).
    The front and back halves of the grid are equal.
  - Full table: `tables/ai-bench-results.csv`; raw files in
    `tables/ai-bench/`; discussion in #1433.

`PRR_GT3_2018_19`, Daytona Road Course, mean best lap of 42 AI copies:

| Car | Stock PR | Lap (s) | Gap (s) |
|---|---|---|---|
| Bentley Continental GT3 (414) | 65.40 | 95.365 | — |
| McLaren 720S GT3 (377) | 65.40 | 95.592 | +0.227 |
| *BMW M4 GT3 (483), not in the group* | *66.85* | *95.953* | *+0.588* |
| Lamborghini Huracán GT3 (319) | 65.22 | 95.999 | +0.634 |
| Porsche 911 GT3 R (376) | 65.30 | 96.089 | +0.724 |
| Ferrari 488 GT3 (321) | 65.20 | 96.430 | +1.065 |
| Acura NSX GT3 (320) | 65.20 | 96.734 | +1.369 |
| BMW M6 GT3 (322) | 65.21 | 96.836 | +1.471 |

Laguna Seca, mean best lap of 21 AI copies (22 grid spots), the gap
also as % of the fastest lap, Daytona's % for comparison:

| Car | Stock PR | Lap (s) | Gap (s) | Gap % | Daytona % |
|---|---|---|---|---|---|
| Bentley Continental GT3 (414) | 65.40 | 73.131 | — | 0.00 | 0.00 |
| *BMW M4 GT3 (483), not in the group* | *66.85* | *73.238* | *+0.106* | *0.15* | *0.62* |
| Porsche 911 GT3 R (376) | 65.30 | 73.498 | +0.367 | 0.50 | 0.76 |
| McLaren 720S GT3 (377) | 65.40 | 73.735 | +0.604 | 0.83 | 0.24 |
| Lamborghini Huracán GT3 (319) | 65.22 | 73.807 | +0.676 | 0.92 | 0.66 |
| BMW M6 GT3 (322) | 65.21 | 73.823 | +0.692 | 0.95 | 1.54 |
| Ferrari 488 GT3 (321) | 65.20 | 73.829 | +0.698 | 0.95 | 1.12 |
| Acura NSX GT3 (320) | 65.20 | 73.850 | +0.718 | 0.98 | 1.44 |

Silverstone GP (21 AI copies), and the gap % on all three tracks with
their average, sorted by the average:

| Car | Stock PR | Silverstone (s) | Gap (s) | Daytona % | Laguna % | Silverstone % | Average % |
|---|---|---|---|---|---|---|---|
| Bentley Continental GT3 (414) | 65.40 | 103.513 | — | 0.00 | 0.00 | 0.00 | 0.00 |
| *BMW M4 GT3 (483), not in the group* | *66.85* | *103.802* | *+0.289* | *0.62* | *0.15* | *0.28* | *0.35* |
| McLaren 720S GT3 (377) | 65.40 | 104.312 | +0.799 | 0.24 | 0.83 | 0.77 | 0.61 |
| Porsche 911 GT3 R (376) | 65.30 | 104.150 | +0.637 | 0.76 | 0.50 | 0.62 | 0.63 |
| Lamborghini Huracán GT3 (319) | 65.22 | 104.608 | +1.095 | 0.66 | 0.92 | 1.06 | 0.88 |
| Ferrari 488 GT3 (321) | 65.20 | 104.709 | +1.196 | 1.12 | 0.95 | 1.16 | 1.08 |
| Acura NSX GT3 (320) | 65.20 | 104.833 | +1.320 | 1.44 | 0.98 | 1.28 | 1.23 |
| BMW M6 GT3 (322) | 65.21 | 104.877 | +1.364 | 1.54 | 0.95 | 1.32 | 1.27 |

The group spans 1.47 s at Daytona, while its stock PR spans 0.20. PR gets the order
roughly right, but hides the size of the gaps. The BMW M4 GT3 was kept
out of the group for its PR (66.85, 1.45 above the rest), yet it is only
third at Daytona, behind both 65.40 cars, and second at Laguna Seca.
The Continental is fastest on both tracks. The 720S is second at Daytona
but fourth at Laguna Seca: the order depends on the track. Not yet checked:
- tracks beyond Daytona Road Course, Laguna Seca and Silverstone GP;
- repeatability between runs (checked with v5, below);
- whether AI lap times rank cars the way human lap times do.

#### `PRR_GT3_2018_22` with a pool (v5, 2026-12-06)

Group since 2026-12-06 (#1270): Huracán, 488, 911, 720S and M4
(319 321 376 377 483); the Acura NSX GT3 (320) was added to the pool
for Interlagos and Bathurst as a comparison. One race per track,
b64-alpha (lib d2b60e0a, trim@v15), AI level 100.

- **Repeatability:** the Daytona pool run (42 AI cars) gave 720S 95.583,
  M4 95.946, Huracán 95.984, 911 96.104, 488 96.422 s, within 0.015 s
  of each car's v4 one-car run. At Interlagos two runs agree within
  0.03 s per car; the table uses their mean.
- **Interlagos** (27 AI cars): M4 81.499, 911 81.740, 720S 81.786,
  Huracán 81.952, NSX 82.112, 488 82.115 s.
- **Bathurst** (21 AI cars): 720S 109.110, M4 109.202, 911 109.377,
  Huracán 109.430, 488 109.739, NSX 109.937 s.

Gap as % of the group's fastest car on each track (Daytona, Laguna Seca
and Silverstone from the v4 runs above), sorted by the average:

| Car | Stock PR | Daytona | Laguna | Silverstone | Interlagos | Bathurst | Average |
|---|---|---|---|---|---|---|---|
| BMW M4 GT3 (483) | 66.85 | 0.38 | 0.00 | 0.00 | 0.00 | 0.08 | 0.09 |
| McLaren 720S GT3 (377) | 65.40 | 0.00 | 0.68 | 0.49 | 0.35 | 0.00 | 0.30 |
| Porsche 911 GT3 R (376) | 65.30 | 0.52 | 0.36 | 0.34 | 0.30 | 0.24 | 0.35 |
| Lamborghini Huracán GT3 (319) | 65.22 | 0.43 | 0.78 | 0.78 | 0.56 | 0.29 | 0.57 |
| Ferrari 488 GT3 (321) | 65.20 | 0.88 | 0.81 | 0.87 | 0.76 | 0.58 | 0.78 |
| *Acura NSX GT3 (320), not in the group* | *65.20* | *1.19* | *0.84* | *0.99* | *0.75* | *0.76* | *0.91* |

The group spans 0.58–0.88 % per track (the old seven-car group:
0.98–1.54 %). The 488 is last of the five on every track; the M4 is
fastest on average although its stock PR is 1.45 above the others. The
NSX is last or level with the 488 everywhere.

#### `PRR_GT4_2018_19` with a pool (v5, 2026-12-06)

The group's six cars (334 336 333 337 369 335) plus the Nissan Z GT4
(591, stock PR 49.47) as a candidate. One race per track, b64-alpha
(lib d2b60e0a, trim@v15), AI level 100; 27 AI cars at Interlagos, 21
on the other tracks.

Lap (s) and gap as % of the BMW M4 GT4, the group's fastest car on
every track, sorted by the average:

| Car | Stock PR | Bathurst | Interlagos | Laguna | Silverstone | Average % |
|---|---|---|---|---|---|---|
| *Nissan Z GT4 (591), not in the group* | *49.47* | *113.047 (−2.39)* | *84.481 (−1.62)* | *77.150 (−0.31)* | *108.741 (−1.22)* | *−1.39* |
| BMW M4 GT4 (369) | 48.67 | 115.819 (0.00) | 85.871 (0.00) | 77.391 (0.00) | 110.089 (0.00) | 0.00 |
| Aston Martin Vantage GT4 (334) | 48.55 | 116.277 (0.40) | 86.197 (0.38) | 77.530 (0.18) | 110.472 (0.35) | 0.33 |
| Chevrolet Camaro GT4R (335) | 48.70 | 116.577 (0.65) | 86.151 (0.33) | 77.413 (0.03) | 110.470 (0.35) | 0.34 |
| Audi R8 LMS GT4 (337) | 48.55 | 116.628 (0.70) | 86.252 (0.44) | 77.541 (0.19) | 110.510 (0.38) | 0.43 |
| Porsche 718 Cayman GT4 Clubsport (333) | 48.41 | 116.603 (0.68) | 86.335 (0.54) | 77.805 (0.53) | 110.678 (0.53) | 0.57 |
| Mercedes AMG GT4 (336) | 48.32 | 116.631 (0.70) | 86.439 (0.66) | 78.005 (0.79) | 110.967 (0.80) | 0.74 |

The group spans 0.66–0.80 % per track, about as much as the GT3 group.
Stock PR gets the order right except the Camaro (highest PR, third).
The Nissan Z GT4 is faster than every group car on every track, by
more than the group's own spread on three of the four, so it stays out
of the group (Tom, 2026-12-06).

#### `PRR_GTE_2016_18` with a pool (v5, 2026-12-06)

The group's five cars (251 214 215 265 299), one race per track,
b64-alpha (lib d2b60e0a, trim@v15), AI level 100; 21 AI cars at
Silverstone GP, 42 at Bathurst and Daytona Road Course.

Lap (s) and gap as % of the fastest car on each track, sorted by the
average:

| Car | Stock PR | Silverstone | Bathurst | Daytona | Average % |
|---|---|---|---|---|---|
| Porsche 911 RSR (251) | 78.17 | 96.672 (0.00) | 100.602 (0.00) | 87.831 (0.00) | 0.00 |
| Ferrari 488 GTE (215) | 77.96 | 97.552 (0.91) | 101.057 (0.45) | 87.841 (0.01) | 0.46 |
| Aston Martin Vantage GTE (265) | 78.17 | 97.091 (0.43) | 101.178 (0.57) | 88.429 (0.68) | 0.56 |
| Ford GT Le Mans (214) | 77.91 | 97.846 (1.21) | 101.385 (0.78) | 88.334 (0.57) | 0.86 |
| BMW M8 GTE (299) | 78.25 | 97.859 (1.23) | 102.031 (1.42) | 89.663 (2.09) | 1.58 |

The Porsche is fastest on every track (the Ferrari ties it at Daytona).
The BMW M8 GTE, the highest stock PR of the group, is last on every
track, 1.23–2.09 % behind; without it the four cars span 0.68–1.21 %.
The group stays as it is (Tom, 2026-12-06).

#### `PRR_MC_GT4_LMP3` with a pool (v5, 2026-12-06)

The multiclass group with the BMW M4 GT4 (369) added (decided on #327,
2026-12-06): 603 598 336 333 334 337 335 369. Daytona Road Course,
**8 laps**, 42 AI cars, b64-alpha (lib d2b60e0a, trim@v15), AI level 100.
Best lap of laps 2–8; the GT4 gap is to the M4 GT4:

| Class | Car | Stock PR | Lap (s) | Gap (s) | Gap % |
|---|---|---|---|---|---|
| LMP3 | Duqueine D08 LMP3 (598) | 78.46 | 94.458 | — | 0.00 |
| LMP3 | Ligier JS P320 (603) | 78.83 | 94.654 | +0.196 | 0.21 |
| GT4 | BMW M4 GT4 (369) | 48.67 | 101.047 | — | 0.00 |
| GT4 | Aston Martin Vantage GT4 (334) | 48.55 | 101.676 | +0.629 | 0.62 |
| GT4 | Porsche 718 Cayman GT4 Clubsport (333) | 48.41 | 101.726 | +0.679 | 0.67 |
| GT4 | Mercedes AMG GT4 (336) | 48.32 | 101.758 | +0.711 | 0.70 |
| GT4 | Audi R8 LMS GT4 (337) | 48.55 | 101.999 | +0.952 | 0.94 |
| GT4 | Chevrolet Camaro GT4R (335) | 48.70 | 102.116 | +1.069 | 1.06 |

- **No drift over a longer race:** each car's mean lap stays within
  about 0.05 s from lap 2 to lap 8, and the best of laps 2–3 gives the
  same table within 0.04 s. 3 laps are enough.
- The two LMP3s are 0.21 % apart, in the opposite order to their PR.
- The GT4 class spans 1.06 % here (0.66–0.80 % on the four tracks of the
  GT4 runs above); without the M4 GT4, 0.43 %.
- The player's own Ligier (car 0, left out) did a 93.091 s lap, 1.6 s
  under the AI Ligier: one sign that a human can beat the AI's pace.

#### Dec 8 merge week: GT4 + LMP3 and `PRR_LMDH` (v5, 2026-12-07)

For the laps of the Dec 8 merge week (#1212): the GT4 + LMP3 pool
(603 598 336 333 334 337 369 335) on League C and B's three tracks, and
`PRR_LMDH` (567 563 559) on League A's. b64-alpha (lib d2b60e0a), 3 laps,
AI level 100. One file for all races:
`tables/ai-bench/ai_bench_2026-12-07_dec8-week.csv` (line ranges in that
folder's README). Lap = best of laps 2–3, mean over a car's copies.

| Track | LMP3 lap (s) | GT4 lap (s) | GT4 / LMP3 |
|---|---|---|---|
| Interlagos | 80.50 | 86.18 | 1.071 |
| Nürburgring GP (dawn) | 101.69 | 108.89 | 1.071 |
| Daytona Road Course (night) | 94.57 | 101.74 | 1.076 |

| Track | Acura ARX-06 (567) | Porsche 963 (559) | BMW M Hybrid V8 (563) | Spread |
|---|---|---|---|---|
| COTA GP | 102.303 | 102.565 | 103.137 | 0.81 % |
| Sebring | 94.756 | 95.325 | 95.802 | 1.10 % |
| Indianapolis Road Course | 66.992 | 67.237 | 67.501 | 0.76 % |

- **GT4 laps are 7.1–7.6 % longer than LMP3 laps** on every track (the
  4 / 3 lap split of #1212 assumed about 20 %, from other cars). With
  equal laps the LMP3s finish about 20–25 s ahead over 3–4 laps.
- **Time of day doesn't change lap times:** Daytona night is within
  0.02 s per car of the 2026-12-06 noon run.
- The M4 GT4 is the fastest GT4 again (0.2–0.7 % ahead of the next GT4).
- The LMDh order is the same on every track: ARX-06, 963, M Hybrid V8.
- Race time (AI pace: mean lap 1 from grid slots 1–22, plus the mean lap
  for each further lap):

  | Track | 3 laps | 4 laps | 5 laps |
  |---|---|---|---|
  | Interlagos, LMP3 / GT4 | 4:09 / 4:27 | 5:30 / 5:54 | 6:50 / 7:20 |
  | Nürburgring GP, LMP3 / GT4 | 5:12 / 5:33 | 6:53 / 7:22 | – |
  | Daytona Road Course, LMP3 / GT4 | 4:52 / 5:14 | 6:26 / 6:56 | – |
  | COTA GP, LMDh | 5:10 | 6:52 | – |
  | Sebring, LMDh | 4:53 | 6:28 | – |
  | Indianapolis Road Course, LMDh | 3:31 | 4:38 | 5:45 |

  Players are faster than the AI (the player's Ligier was 1.6 s a lap
  under the AI Ligier on 2026-12-06), so real races run a little shorter.

#### `PRR_L3_HYPERCAR` with a pool (v5, 2026-12-06/07)

The group's five cars (559 563 567 570 605), AI level 100: Daytona Road
Course and Bathurst (42 AI cars, 3 laps), Interlagos (27 AI cars, 4
laps). Lap (s) and gap as % of the fastest car on each track:

| Car | Stock PR | Daytona | Bathurst | Interlagos |
|---|---|---|---|---|
| *Ferrari 499P (570), out of the group since 2026-12-07* | *90.93* | *83.825 (0.00)* | *96.345 (0.00)* | *73.230 (0.00)* |
| Acura ARX-06 (567) | 84.53 | 84.721 (1.07) | 97.519 (1.22) | 74.531 (1.78) |
| Peugeot 9X8 (605) | 87.32 | 85.329 (1.79) | 98.078 (1.80) | 74.424 (1.63) |
| Porsche 963 LMDH (559) | 85.42 | 85.262 (1.71) | 98.003 (1.72) | 74.707 (2.02) |
| BMW M Hybrid V8 (563) | 84.24 | 85.761 (2.31) | 98.567 (2.31) | 75.087 (2.54) |

The Ferrari was fastest on every track by 1.07–1.63 %, more than the
other four span (0.89–1.23 %), so it left the group (Tom, 2026-12-07,
#1270). `PRR_LMDH` (Acura, Porsche, BMW) spans 0.75–1.23 %.

#### One car at a time: Mercedes AMG GT3 and Acura NSX GT3 (2026-12-08)

Pool of one id, AI level 100, One Car off.

- **Acura NSX GT3 (320), Interlagos, 27 copies: 82.127 s.** The two
  `PRR_GT3_2018_22` pool runs (4 copies each) gave 82.112 s: a pool
  race and a one-car race agree within 0.015 s.
- **Mercedes AMG GT3 (237, stock PR 60.23):** Daytona Road Course
  92.713 s (42 copies), Interlagos 80.992 s (27), Laguna Seca 74.522 s
  (21). Gap to the GT3 cars benched on the same track (negative =
  Mercedes faster):

| Car | Daytona | Interlagos | Laguna Seca |
|---|---|---|---|
| Bentley Continental GT3 (414) | −2.78 | — | +1.90 |
| BMW M4 GT3 (483) | −3.38 | −0.62 | +1.75 |
| McLaren 720S GT3 (377) | −3.01 | −0.97 | +1.07 |
| Porsche 911 GT3 R (376) | −3.51 | −0.92 | +1.39 |
| Lamborghini Huracán GT3 (319) | −3.42 | −1.17 | +0.97 |
| Ferrari 488 GT3 (321) | −3.85 | −1.37 | +0.94 |
| Acura NSX GT3 (320) | −4.16 | −1.38 | +0.91 |
| BMW M6 GT3 (322) | −4.26 | — | +0.95 |

The Mercedes is the fastest GT3 benched at Daytona by about 3–4 % and
the slowest at Laguna Seca by about 1–2 %, a swing of about 5 % (other
GT3 cars move under 1 % between tracks), with a PR five points below
them. It fits no group as it is; its pattern (fast tracks with long
straights good, twisty tracks bad) suggests a high top speed and little
cornering grip (not checked), a case for the separate BoP stats (#1491).

**Human vs AI:** the player's own car (car 0, left out of every table)
lapped 1.3–3.8 s under the AI copies of the same car in these runs (NSX
at Interlagos: 78.367 against 82.127 s). AI lap times compare cars;
they don't show how fast a human can drive them.

## How to apply

```
python3 tools/rr3_ai_bench.py check libRealRacing3.so
python3 tools/rr3_ai_bench.py patch libRealRacing3.so libRealRacing3.patched.so
python3 tools/rr3_ai_bench.py patch libRealRacing3.patched.so back.so --restore
```

`patch` writes v6. `--version 1` to `5` write the older versions, for
testing only (v1: the race never starts; v2: crash when the race loads;
v3: works, but the AI reacts to traffic; v4: no pool, and the car id is
the garage car's; v5: no BoP file).

The input may be gzipped. Emulator check:
`python3 tools/tests/rr3_ai_bench_test.py` (needs unicorn).

## Untested assumptions (test in game)

v6:

- Every car in a bench race gets its stats through `Car::setPerformance`
  (research: race set-up and the opponents' loading both call it), so the
  BoP reaches pool cars, AI copies and your own car.
- The game derives the gearing, drive force, braking and grip from the
  four stats after the modifier is added, so the BoP changes real pace
  on track. Top speed and grip may not change pace as much as the % says
  (drag and the tyre model were not traced).
- The AI's lap shows the BoP: the AI drives from the same stats.
- The switch stays set after a bench race until the next race's set-up
  clears it. If a menu (for example a showroom) builds a car's stats in
  between, a listed car gets the BoP on that temporary copy too; nothing
  is saved.
- AI cars built with an upgrade percentage use a stats kind that ignores
  modifiers (checked in the lib: its add-modifier does nothing). Bench
  AI cars are built stock, so this should not happen in a bench race.

v5:

- In a Race Selector Cup the game loads the AI cars one by one for car
  slots 1 to 42 and each gets the pool car: its own model, livery, name
  and stock stats, as career races already do with mixed grids.
- 42 different models is untested (6 models load fine, below).
- A pool car whose files are not on the phone: what happens is unknown
  (see above).
- Without a pool the logger gives your car's id on every line, as v4.
- Results screen, car names, sounds and grid order with a pool: per car
  in career races already; not checked here.
- The game keeps the player's car id in the opponent record (only the
  car itself changes). Nothing found reads that record later; not
  traced.

v4:

- With the AI ignoring other cars, the cars at the back lap about as
  fast as the front cars (no more 2 s lost in traffic). Then the median
  of the whole field can replace the front ~10 cars.
- The AI drives through the car ahead without slowing down. With contact
  off this is harmless; it has no other side effect (for example, a car
  stopping or leaving the track).
- Drafting really is off for every car (it may already have been off in
  Cup races; v4 makes sure either way). One debug-only code path can
  still switch it on for a car on Daytona Speedway; it is not expected
  to run in a bench race.

v3:

- The AI copies were already stock (research #1473; Tom knew it). The
  stock-stats change affects only your own car.
- The race goes on to the end of the AI's laps while the player's car is
  parked (in the test Tom drove to the finish).
- The car picked for Race Selector is the current career car (as the
  selector times feature assumes), so `car id` is the right car (v3,
  v4). The test wrote 321 on every line for the Ferrari 488 GT3; not
  checked against the car list.

Confirmed in the test: the lap time is the lap just completed (it matches
the results screen), and identical AI cars at the front finish within
about 0.6 s of each other.

Confirmed for v5 (2026-12-06, b64-alpha with trim@v15): a pool of 5 and
of 6 GT3 cars loads, each car drives at its own pace, and `car id` is
the right car. Each car's pool lap at Daytona is within 0.015 s of its
v4 one-car run. With Car › ALL ONE CAR on, every pool car drives at your
car's pace (first pool run).
