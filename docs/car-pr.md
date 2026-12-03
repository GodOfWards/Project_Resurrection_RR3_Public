# Car PR (summary)

`tables/car-pr.csv` gives every car's **stock PR** (no upgrades) and its
**fully upgraded PR**, read from the game's car files the way the game
computes PR. Use it to build car groups of similar PR (OMP leagues, #705).
Detailed version: [details/car-pr-details.md](details/car-pr-details.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU) and its game data.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## How the game gets a car's PR

PR is not computed from engine power or weight. Each car file
(`vehicles/data/<id>_*.bin.nct`) holds two numbers, a **minimum PR** and a
**maximum PR**. The game places the car between them by how far it is
upgraded:

    PR = min PR + (max PR − min PR) × upgrade progress

Upgrade progress is 0 for a stock car and 1 with every upgrade fitted. So
**stock PR = min PR** and **fully upgraded PR = max PR**. This holds for both
kinds of car in the game: the older "Legacy" cars (465) and the newer
"Power2" cars (75: Formula 1, Formula E, NASCAR, GTE, LMP).

## Make or read the table

    python3 tools/rr3_car_pr.py table              # writes tables/car-pr.csv
    python3 tools/rr3_car_pr.py show 119 122 123   # a few cars

Columns: `car_id`, `name`, `class` (Prod, Supercar, Race), `perf` (Legacy or
Power2), `stock_pr`, `max_pr`, `file`.

Examples:

| id | car | stock PR | max PR |
|---|---|---|---|
| 119 | 1967 Chevrolet Camaro SS | 3.4 | 19.7 |
| 122 | 1967 Shelby Cobra GT500 | 3.4 | 19.0 |
| 123 | 1969 Dodge Charger R/T | 1.9 | 14.6 |
| 124 | 1971 Dodge Challenger R/T | 0.2 | 9.8 |
| 38 | 2006 Bugatti Veyron 16.4 | 69.479 | 82.611 |
| 382 | 2020 Porsche 911 RSR | 63.7 | 83.0 |

## Status

Tool v1 (#719), read from the lib and game data on 2026-11-13. **Not yet
checked against the showroom** (Tom, #719). How many decimals the
showroom shows is not traced: the game adds 0.01 before showing a PR, so
3.4 may show as 3.40 or 3.41.
