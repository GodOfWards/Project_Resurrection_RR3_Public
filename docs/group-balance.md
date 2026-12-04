# Car group balance (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Our OMP car groups are built to the **0.5 stock PR** rule (#1024, #1270).
PR is one number set in each car file. The game's physics runs on the
car's stats instead (top speed, 0-60, braking, grip, mass), so cars of the
same PR can still differ in pace. `tools/rr3_balance_report.py` shows how
much, for one group at a time (#1433). It only reads files; it changes
nothing in the game or on the server.
Detailed version: [details/group-balance-details.md](details/group-balance-details.md).
Findings: [../analysis/group-balance.md](../analysis/group-balance.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU) and its game data.

## 1. Compare the stats (no driving)

Needs the game's car files (`game/vehicles/data/`) and the lib (for the
`.nct` key):

```bash
python3 tools/rr3_balance_report.py stats PRR_GT3_2018_19
python3 tools/rr3_balance_report.py stats PRR_GT3_2018_19 --extra 483   # one more car, for comparison
python3 tools/rr3_balance_report.py stats 319,320,321                   # any car ids
```

Each car's stock stats, with the gap to the group's median. A car far
ahead in top speed but behind in grip will be quick on fast tracks and
slow on twisty ones.

## 2. Compare lap times (on the leaderboard server)

Run next to the leaderboard server (CC), where its `data/` folder is:

```bash
python3 rr3_balance_report.py laps PRR_GT3_2018_19
python3 rr3_balance_report.py laps 319,320,321,322,376,377,414 --since 2026-11-01
```

It reads the best laps per car and track from three places and keeps them
apart: online races (stock cars), Time Trial times (only stock cars), and
Race Selector Time Trial. Banned, test and blocked players are left out.

Per car and track:
- **Top:** the middle of the 5 fastest players' best laps (needs 3+
  players), and its gap to the other cars.
- **Paired:** only players who drove two or more cars of the group on that
  track, each car against that player's own other cars. A player's skill
  cancels out, so this is the fairer figure.

`- %` is faster, `+ %` is slower.

## 3. A test with chosen drivers

`--members 123,456` keeps only those players' laps. Testers drive each
car of the group in **Race Selector › Time Trial** on the same tracks;
the server already keeps those laps (they never reach a leaderboard), so
nothing else needs to change. The protocol is being decided in #1433.

## Status

`rr3_balance_report.py` v1 (2026-12-03), with a test
(`tools/tests/rr3_balance_report_test.py`). `stats` run on the GT3 group
(results in the analysis note). `laps` not run on the server yet.
Nothing tested in game.
