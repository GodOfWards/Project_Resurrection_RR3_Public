# AI lap-time bench files

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

These are the raw lap files from the AI lap-time bench
([docs/ai-bench.md](../../docs/ai-bench.md), #1435), as pulled from the
phone. One row per car per group is in
[`../ai-bench-results.csv`](../ai-bench-results.csv).

Each line (written by `ai-bench@v3` and later) is `car id, car index,
lap, lap ms`:
- `car id`: the car picked in the garage;
- `car index`: the grid slot, 0 = the player's own car (leave it out);
- `lap`: 1 = the first lap (standing start; leave it out).

A file is named after its car group and, since the Laguna Seca run, its
track: `ai_bench_<group key>_<Track>.csv`, plus a suffix such as `_run2`
for a second file. The Daytona Road Course files predate the track suffix.

| File | Bench | Build | Date | Contents |
|---|---|---|---|---|
| `ai_bench_2026-12-05_488-v3_nsx-v4.csv` | v3, then v4 | b64-alpha | 2026-12-05 | lines 1–129: Ferrari 488 GT3 (321), v3 run; lines 130–256: Acura NSX GT3 (320), v4 run (the GT3 table uses this run). Before the group naming rule |
| `ai_bench_PRR_GT3_2018_19.csv` | v4 | b64-alpha (lib d6f291e2) | 2026-12-05 | `PRR_GT3_2018_19` at Daytona Road Course, 3 laps, 42 AI cars: M6, Huracán, 488, 911, 720S, Continental (the NSX is in the file above) |
| `ai_bench_PRR_GT3_2018_19_M4.csv` | v4 | b64-alpha (lib d6f291e2) | 2026-12-05 | BMW M4 GT3 (483, stock PR 66.85), same set-up; kept out of the group in #1270, run for comparison |
| `ai_bench_PRR_GT3_2018_19_LagunaSeca.csv` | v4 | b64-alpha (lib d6f291e2) | 2026-12-05 | the group plus the M4 at Laguna Seca, 3 laps, 21 AI cars (22 grid spots): M4, Continental, 720S, Huracán, 911, 488, NSX, M6 |
| `ai_bench_PRR_GT3_2018_19_SilverstoneGP.csv` | v4 | b64-alpha (lib d6f291e2) | 2026-12-06 | the group plus the M4 at Silverstone GP, 3 laps, 21 AI cars (22 grid spots): M6, Continental, M4, 911, 720S, Huracán, 488, NSX |

The v3 488 run in the first file has two runs' worth of results screen
times but only one run's lines (the other run's file could not be read
by ADB; [docs/adb-guide.md](../../docs/adb-guide.md) Part 6).

Pool runs (ai-bench@v5, `files/doc/ai_bench_pool.txt`; #1473). In the
first one Car › ALL ONE CAR was on, so every AI car drove at the
player's car's pace; it is kept but not used. The others had it off.

| File | Bench | Build | Date | Contents |
|---|---|---|---|---|
| `ai_bench_PRR_GT3_2018_22_Daytona_pool.csv` | v5 | b64-alpha (lib 3c4e681f) | 2026-12-06 | pool 319 321 376 377 483, Daytona Road Course, 42 AI cars, player's car M4 GT3 (483). Every car ran within 0.09 s of the M4's pace |
| `ai_bench_PRR_GT3_2018_22_Daytona_run2.csv` | v5 | b64-alpha (lib d2b60e0a, trim@v15) | 2026-12-06 | same pool, ALL ONE CAR off. Each car within 0.015 s of its v4 one-car run. The first 42 lines (car 337, Audi R8 LMS GT4, lap 1 only, 120–150 s) are from another race (which one is not known); leave them out |
| `ai_bench_PRR_GT3_2018_22_Interlagos.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 319 321 376 377 483, Interlagos, 27 AI cars. **Race Selector AI level not at 100** (Tom): 0.07–0.14 s a lap faster than the runs below; not used |
| `ai_bench_PRR_GT3_2018_22_Interlagos_run2.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 319 321 376 377 483 320 (NSX added), Interlagos, 27 AI cars, AI level 100 |
| `ai_bench_PRR_GT3_2018_22_Interlagos_run3.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | as run2; within 0.03 s of it per car |
| `ai_bench_PRR_GT3_2018_22_Bathurst.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 319 321 376 377 483 320, Bathurst (Mount Panorama), 21 AI cars (44 grid spots), AI level 100 |
| `ai_bench_PRR_GT4_2018_19_Bathurst.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 336 333 334 337 369 335 591 (`PRR_GT4_2018_19` plus the Nissan Z GT4), Bathurst (Mount Panorama), 21 AI cars (44 grid spots), AI level 100 |
| `ai_bench_PRR_GT4_2018_19_Interlagos.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 336 333 334 337 369 335 591 (`PRR_GT4_2018_19` plus the Nissan Z GT4), Interlagos, 27 AI cars, AI level 100 |
| `ai_bench_PRR_GT4_2018_19_LagunaSeca.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 336 333 334 337 369 335 591 (`PRR_GT4_2018_19` plus the Nissan Z GT4), Laguna Seca, 21 AI cars, AI level 100 |
| `ai_bench_PRR_GT4_2018_19_SilverstoneGP.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 336 333 334 337 369 335 591 (`PRR_GT4_2018_19` plus the Nissan Z GT4), Silverstone GP, 21 AI cars, AI level 100 |
| `ai_bench_PRR_GTE_2016_18_SilverstoneGP.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 251 214 215 265 299 (`PRR_GTE_2016_18`), Silverstone GP, 21 AI cars, AI level 100 |
| `ai_bench_PRR_GTE_2016_18_Bathurst.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 251 214 215 265 299 (`PRR_GTE_2016_18`), Bathurst (Mount Panorama), 42 AI cars, AI level 100 |
| `ai_bench_PRR_GTE_2016_18_Daytona.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 251 214 215 265 299 (`PRR_GTE_2016_18`), Daytona Road Course, 42 AI cars, AI level 100 |
| `ai_bench_PRR_MC_GT4_LMP3_Daytona.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 603 598 336 333 334 337 335 369 (`PRR_MC_GT4_LMP3` with the M4 GT4, #327), Daytona Road Course, **8 laps**, 42 AI cars, AI level 100. The last 5 lines are the player's own Ligier (car 0; lap 1 includes waiting on the grid) |
| `ai_bench_2026-12-07_dec8-week.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-07 | seven races in one file, for the Dec 8 merge week (#1212); a race ends where the lap number drops back to 1. Lines 1–126: pool 603 598 336 333 334 337 369 335, Interlagos, 42 AI cars on 28 grid spots: slots 29–42 run in pairs with identical laps and a lap 1 about 50 s slow, so the rows use slots 1–28 only. 127–189: same pool, Nürburgring GP dawn, 21 AI cars. 190–315: same pool, Daytona Road Course night, 42 AI cars (within 0.02 s per car of the 2026-12-06 noon run). 316–378: pool 567 563 559 (`PRR_LMDH`), COTA GP, 21 AI cars. 379–441: same pool, 44 s laps: not the Indianapolis road course (probably the oval); not used. 442–522: same pool, Sebring, 27 AI cars. 523–588: same pool, Indianapolis road course (the re-run), 22 AI cars. AI level 100 |
| `ai_bench_PRR_L3_HYPERCAR_Daytona.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | pool 559 563 567 570 605 (`PRR_L3_HYPERCAR`), Daytona Road Course, 3 laps, 42 AI cars, AI level 100 |
| `ai_bench_PRR_L3_HYPERCAR_Bathurst.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-06 | same pool, Bathurst, 3 laps, 42 AI cars; the player drove the Ferrari 499P (car 0) |
| `ai_bench_PRR_L3_HYPERCAR_Interlagos.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-07 | same pool, Interlagos, **4 laps**, 27 AI cars |
| `ai_bench_237_Daytona.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-08 | pool 237 (Mercedes AMG GT3) alone, Daytona Road Course, 42 AI cars, **One Car on** (your car was most likely the Mercedes too: same laps as run2 within 0.012 s); not used |
| `ai_bench_237_Daytona_run2.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-08 | as above, One Car off |
| `ai_bench_237_Interlagos.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-08 | pool 237, Interlagos, 27 AI cars |
| `ai_bench_237_LagunaSeca.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-08 | pool 237, Laguna Seca, 21 AI cars (cars 20 and 21 have no lap 3: the race ended first) |
| `ai_bench_320_Interlagos.csv` | v5 | b64-alpha (lib d2b60e0a) | 2026-12-08 | pool 320 (Acura NSX GT3) alone, Interlagos, 27 AI cars. Every AI car's lap 1 is in the file twice (race started twice); lap 1 is not used |

AI overhaul baseline (#1549, Phase 0), ai-bench@v5 pool, one car per run (pool = that car's id), 21 AI cars, 3 laps, two phones. Split into runs where the lap numbers restart. No car 0 (player) lines in either file.

| File | Bench | Build | Date | Contents |
|---|---|---|---|---|
| `ai_bench_baseline_A15.csv` | v5 | b64-alpha (lib d2b60e0a), Galaxy A15 | 2026-12-09 | AI Skill **Hard**. Runs in file order: 1–2 Acura NSX GT3 (320) Silverstone GP (twice); 3 Corvette C8 (430) Silverstone GP; 4 Corvette C8 Laguna Seca; 5 Camry NASCAR 2023 (557) Laguna Seca; 6 Camry NASCAR 2023 Silverstone GP |
| `ai_bench_baseline_A35.csv` | v5 | b64-alpha (lib d2b60e0a), Galaxy A35 | 2026-12-09 | Run 1 Acura NSX GT3 Silverstone GP **Hard** (control); then **Easy**: 2 NSX Silverstone GP; 3 NSX Laguna Seca; 4 Corvette C8 Laguna Seca; 5 Corvette C8 Silverstone GP; 6 Camry Silverstone GP; 7 Camry Laguna Seca |
