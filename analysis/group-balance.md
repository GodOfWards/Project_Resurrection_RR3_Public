# Car group balance: stats and lap times inside a group (#1433)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1433. Tom, 2026-12-03: "I may have reason to believe that the PR
values are not indicative of proper balance". Layers 0 and 1 first, GT3
first (`PRR_GT3_2018_19`, #1270). Tool: `tools/rr3_balance_report.py` v1
(guide: [../docs/group-balance.md](../docs/group-balance.md)).

**Method:** layer 0 reads each car's stock stats from its car file
(develified game data in `game/vehicles/data/`, decrypted with the
develified lib's `.nct` key; field layout from
[car-physics-data.md](car-physics-data.md) §2 and
[hidden-cars.md](hidden-cars.md)). Static only: **nothing here is tested in
game**, and no lap time has been measured yet (layer 1 runs on the box).

## 1. Why equal PR doesn't mean equal pace

- **Stock PR is not computed from the stats.** It is the car file's own
  *min PR* float ([../docs/car-pr.md](../docs/car-pr.md), #719). EA set it;
  how is not known.
- **The physics runs on the stats.** Gears are stretched to the top speed
  stat, drive force comes from top speed and 0-60, braking deceleration
  from top speed and braking distance (v² / 2d), and mass sets the inertia
  ([car-physics-data.md](car-physics-data.md) §3–5).
- So two cars of the same PR can have a different mix (more top speed,
  less grip), and which one is faster depends on the track.

## 2. GT3 (`PRR_GT3_2018_19`): stock stats

`python3 tools/rr3_balance_report.py stats PRR_GT3_2018_19 --extra 483`.
Gap = against the group's median (top speed, grip: + is better; 0-60,
braking, mass: − is better). The 2022 M4 GT3 (483, *) is not in the group
(#1270 decision 5); shown for comparison.

| Car (id) | Stock PR | Top mph | 0-60 s | Brake ft | Grip g | Mass lb |
|---|---|---|---|---|---|---|
| 2018 Lamborghini Huracán GT3 (319) | 65.22 | 174 (+1.2 %) | 3.03 (−0.7 %) | 96 (0.0 %) | 1.63 (−1.2 %) | 2731 (−0.7 %) |
| 2018 Acura NSX GT3 (320) | 65.20 | 170 (−1.2 %) | 3.02 (−1.0 %) | 97 (+1.0 %) | 1.65 (0.0 %) | 2868 (+4.3 %) |
| 2018 Ferrari 488 GT3 (321) | 65.20 | 172 (0.0 %) | 3.07 (+0.7 %) | 96 (0.0 %) | 1.65 (0.0 %) | 2750 (0.0 %) |
| 2018 BMW M6 GT3 (322) | 65.21 | 170 (−1.2 %) | 3.10 (+1.6 %) | 95 (−1.0 %) | 1.66 (+0.6 %) | 2844 (+3.4 %) |
| 2019 Porsche 911 GT3 R (376) | 65.30 | 172 (0.0 %) | 3.05 (0.0 %) | 96 (0.0 %) | 1.67 (+1.2 %) | 2722 (−1.0 %) |
| 2019 McLaren 720S GT3 (377) | 65.40 | 176 (+2.3 %) | 3.04 (−0.3 %) | 97 (+1.0 %) | 1.62 (−1.8 %) | 2656 (−3.4 %) |
| 2018 Bentley Continental GT3 (414) | 65.40 | 175 (+1.7 %) | 3.07 (+0.7 %) | 100 (+4.2 %) | 1.70 (+3.0 %) | 2800 (+1.8 %) |
| 2022 BMW M4 GT3 (483) * | 66.85 | 172 (0.0 %) | 3.10 (+1.6 %) | 96 (0.0 %) | 1.71 (+3.6 %) | 2976 (+8.2 %) |

All seven are RWD with 6 gears. Spread inside the group: **stock PR 0.20**,
but top speed 3.5 %, 0-60 2.6 %, braking 5.3 %, grip 4.9 %, mass 8.0 %.

### What the stats predict (to be checked by lap times)

- **McLaren 720S:** top speed +2.3 %, lightest, least grip. Expected ahead
  on power tracks, behind in long corners.
- **Bentley Continental:** second-highest top speed (+1.7 %) **and** the most
  grip (+3.0 %), but the longest braking (+4.2 %). The likeliest car to be
  ahead overall except on stop-and-go tracks. **Suspect #1.**
- **Huracán:** like the 720S, less so (+1.2 % top, −1.2 % grip).
- **NSX and M6:** lowest top speed (−1.2 %) and heaviest (+4.3 %, +3.4 %);
  the M6 also has the slowest 0-60. Expected behind on power tracks. The M6
  brakes best.
- **488 and 911 GT3 R:** at the median; the 911 has a little more grip.

Stock PR places the 720S and Bentley highest (65.40), which agrees in
direction, but a 0.20 PR spread looks too small for these gaps. Whether it
is depends on lap times (§3).

### Limits

- **Grip:** where the main tyre model gets its grip is not traced; the
  grip stat is read in one physics spot only
  ([car-physics-data.md](car-physics-data.md) §6.1). The grip column may
  matter less (or more) than it looks.
- **Mass:** drive force is computed from the stats without the mass
  (§5 there); mass sets inertia. How much the 8 % mass spread costs is not
  known.
- **Not read:** per-car suspension and damage data (fields not named),
  brake types, aero. Any of them can change lap times at equal stats.

## 3. Lap times (layer 1): to run on the box

`rr3_balance_report.py laps` reads CC's files (read-only):
- **OMP:** `rr3-omp-results.jsonl`, each player's `best_lap_ms` (MP's lap
  rows, CC v5.95+), car and track. OMP races are stock (`omp=…+stock`).
  `PRR_GT3_2018_19` itself was shipped on 2026-12-01
  ([../tables/omp-group-shipped.csv](../tables/omp-group-shipped.csv)), but
  the tool goes by car id, so races of EA groups with these cars count too.
- **Time Trial:** `rr3-race-history.jsonl`. It keeps **every** 10451 record
  before any filter (CC v5.93), so not only each member's best. Kept only
  when stock (PR within 0.05 of the stock PR) and the car stats equal the
  car's usual ones.
- **Race Selector Time Trial:** the same file, event 18130. CC keeps these
  records in the race history even though it drops them from the
  leaderboards (`IGNORED_EVENTS`), with the track id in f3 (#725). **So a
  tester run (layer 2) needs no CC change:** testers drive Race Selector
  TT, and `laps … --members` reads their laps (cap: 500 history lines per
  member per UTC day, `RACE_HISTORY_DAY_MAX`, CC v7.04).

Two figures per car and track: **top** (median of the 5 fastest members'
bests, 3+ members) and **paired** (only members who drove 2+ group cars on
the track, each against their own median; driver skill cancels out).

**Results:** not run yet. To be added here with the date, the CC data's
date range and the command.

## 4. Open

- Run layer 1 on the box for GT3 (deploy coordinator / Tom), add the
  results to §3, then decide on layer 2 (#1433).
- Whether f3 of a Race Selector record uses the same track ids as OMP
  (`track-names.csv`): assumed from #725, not checked against a record.
- The other #1270 classes: `stats PRR_GT4_2018_19`, `PRR_GTE_2016_18`,
  `PRR_LMP3`, `PRR_LMDH`.
