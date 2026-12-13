# OMP impossible laps: where the NASCAR half-lap times come from (research, 2026-12-09)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1433 (found while collecting the AI overhaul's human reference,
#1549). `rr3_balance_report.py laps PRR_NASCAR_NEXTGEN` gave the 2023
Camry a best lap of 41.9 s at Laguna Seca (AI Hard 79.9 s) and 49.6 s at
Daytona Road Course (AI Hard 99.8 s). Tom: "Look into what causes the
Camry impossible laps".

**Method:** read how CC and MP record OMP laps (`rr3_cc_server.py`,
`rr3_mp_server.py`), then a read-only script on the box
(`prr_badlaps.py`, scratch, not in the repo) over
`data/rr3-omp-results.jsonl` and `data/mp-laps.jsonl`, 2026-11-01 to
2026-12-09. It flags every NASCAR car's OMP best lap under 85 % of the
median best for that car and track, and prints the first 12 such races
with the MP lap rows of the flagged players. Member ids were shown only as
a salted hash; none are in this note. [R] = read in the data, [I] =
inferred, [?] = open.

## Short answer

- **Not a server or report bug.** The best lap is the phone's own: each
  54 (`CURRENT_LAP_COUNT`) and the 14 (`GAME_PLAYER_FINISHED_RACE`) carry
  the phone's best lap; MP logs them with its own receive time, CC joins
  them to the settled race (`OmpLaps.laps`) and keeps the lower of the
  two. CC checks the race time (≥ 30 s a lap), never the best lap. In
  every flagged race the gap between the phone's 54s at MP matches the lap
  the phone reports (Laguna 41.9 s lap: 54s at +47.4 s and +89.3 s), so
  the laps really were driven that fast, the right race was joined, and
  the report read them correctly [R].
- **Few laps, few players:** 18 flagged player rows in 22,562 OMP races,
  14 players, all in 3-lap races of week 2968 (2026-11-24 to 11-30) [R].
  They are enough to break the Camry's "best" and top-5 figures, because
  those take the fastest laps.
- **Two kinds** (12 races shown):
  1. **Car stats changed during the race** (3 players, 6 of the shown
     rows): the car data the phone sends at the finish is far off the car's
     own, while its start data is normal [R]. A modified car [I].
  2. **Normal car data, impossible laps:** Laguna Seca laps of 42–48 s
     (2 players), and Daytona Road Course laps of 79–87 s (5 races, 6
     players). No shortcut halves Laguna Seca, so its laps point to a
     change the car data doesn't show [I]. Daytona Road Course may have a
     route that skips part of the infield [?].
- **Not caught today:** the report leaves out players on the ban, tester
  and block lists, and still showed players A and D's laps (Laguna Seca
  50.6 and 41.9 s), so at least those two are on none of them [R].

## 1. How a lap gets into the OMP results

- MP v0.31+ (`record_lap`, `lap_line`) appends each relayed 54 (lap
  count, best lap ms) and the sender's own 14 (race ms, best lap ms) to
  `--laps-file`, with the room's lap id, launch time, member ids and its
  own receive time `t` [R].
- CC v5.95+ (`OmpLaps`) reads that file; at settle `find()` takes the room
  with exactly the race's member ids whose launch is nearest after the
  match start (−120 s .. +1800 s), and `laps()` turns one player's rows
  into `best_lap_ms`, `laps_ms` and `laps_how` [R].
- `best_lap_ms` = the lower of the last 54's best and the 14's best. Both
  come from the phone; nothing compares them with the track or the car
  [R].
- The only check is on the race time: ≤ 0, under laps × 30 s or over laps
  × 10 min = no time, DNF [R]. A 3-lap race of 132.6 s passes.

## 2. Car data at the finish (kind 1)

Each player row keeps `sent`: the car id and 4 floats the phone sends
about its own car in StartMatch (`start`) and FinishedMatch (`finish`)
(CC v5.93, S3). Read as top speed (mph), 0–60 (s), braking (ft), grip
(g), the same order as the car's showroom stats [I].

Every honest 2023 Camry sends `finish` = 184.0, 3.34, 95.0, 1.12; Mustang
182.0, 3.36, 95.0, 1.13; Camaro 182.0, 3.32, 94.0, 1.11 [R]. `start` is
211.0, 2.85, 81.0, 1.29 for every Camry, also for honest players: why the
start data differs from the finish data is not explained [?].

| Race (track) | Player | Laps (s) | `finish` | Normal `finish` |
|---|---|---|---|---|
| 1586520589 (Laguna Seca, Camry) | A | 72.3, **50.6**, 43.2 | 312.2, **0.04**, 26.1, **5.32** | 184.0, 3.34, 95.0, 1.12 |
| 409885800 (Laguna Seca, Camry) | B | 93.3, 72.5, **69.9** | 184.0, **1.94**, 95.0, **7.92** | same |
| 697994302 (Indy Road Course, Mustang) | B | 73.4, **69.3**, 87.4 | 195.7, 2.26, 91.8, **6.63** | 182.0, 3.36, 95.0, 1.13 |
| 797542486 (Indy Road Course, Mustang) | B | **69.3** (left after lap 1) | 212.3, 1.76, 84.3, **3.73** | same |
| 318316438 (Daytona Road Course, Camry) | C | 59.0, **49.7**, 52.5 | 184.0, 3.14, 95.0, **1.52** | 184.0, 3.34, 95.0, 1.12 |
| 1869079501 (Indy Road Course, Mustang) | C | 99.6, **69.2**, 77.0 | 196.8, **0.96**, 95.0, **4.73** | 182.0, 3.36, 95.0, 1.13 |

- The `start` data of these players is the normal one, so the change
  happens after StartMatch, during the race [R].
- Players B and C did it in more than one race and more than one car [R].
- The Time Trial side of the report already drops a time whose car stats
  are "off the car's usual (modified car?)"; the OMP side has no such
  check [R].

## 3. Normal car data, impossible laps (kind 2)

**Laguna Seca** (Camry median 83.3 s):

| Race | Player | Laps (s) | MP gaps between 54s (s) |
|---|---|---|---|
| 1193655903 | D | **47.2, 41.9, 43.4** (race 132.6) | 44.0, 41.9, 43.4 |
| 410378069 | E | 90.2, 103.6, **47.5** | lap 3: 47.5 |

- Player D's first lap, from a standing start, is 47 s. Laguna Seca is a
  closed loop with no cut that saves half a lap, and the car data is
  normal, so the car moved about twice as fast as it can [I]. What was
  changed is not visible in the data (a game-speed or physics change on
  the phone, a debug tweakable, or something else) [?].
- Player E drove two normal laps, then one at about half the time [R].

**Daytona Road Course** (medians: Camry 102.9, Mustang 104.4, Camaro
103.1 s; AI Hard 99.8–100.2 s):

| Race | Car | Laps (s) |
|---|---|---|
| 724342469 | two Camrys | 93.4, **83.2**, 85.5 / 94.6, **87.3**, 89.2 |
| 226226782 (private) and the same pair's next three rooms | Camaro ×2 | 91.3, **86.3** / then 84–85, then 105–114, then 82.5–88 |
| 643486216 | Mustang | 99.2, **79.2, 79.1** |
| 1058935810 | Mustang | 85.0, 86.4, **81.9** |

- 14–24 % under the median and 13–21 % under AI Hard, with normal car
  data [R]. The same pair laps 84–85 s in one race and 105–114 s in the
  next, so it is chosen, not a car or phone property [I].
- The layout lies inside the Daytona speedway; a route that skips part
  of the infield would fit [?]. Not checked on the track or a replay. In
  OMP a corner cut gives a 5 s reduced-speed penalty and the lap still
  counts (`analysis/omp-penalties.md`, B) [R].

## 4. What could be done (not decided, nothing written)

1. **Report (`rr3_balance_report.py`):** drop OMP laps whose `sent.finish`
   differs from the car's usual (as Time Trial already does), and laps
   under a floor (for example 85 % of the car and track median, or of the
   car's `.rr_ai` skill 100 lap); count both in `left out`.
2. **CC:** hold or flag OMP results with a changed `sent.finish`, or a
   best lap under a floor, as the Time Trial hold rules do. Needs a
   decision (#1433 or a new issue).
3. **Moderation:** a box-only run that prints the member ids of these
   players for staff, not posted anywhere.
4. **Daytona Road Course:** check in game or in a replay whether a
   shortcut exists, and whether OMP penalises it.

## 5. Open

- What the `start` car data is, and why it differs from `finish` for
  every player.
- The 5 flagged races not shown in full.
- Which builds the flagged players used (CC knows the build of each
  request; not read).
- Why all flagged races fall in week 2968: whether the NASCAR group was
  only raced online that week, or the players stopped.
