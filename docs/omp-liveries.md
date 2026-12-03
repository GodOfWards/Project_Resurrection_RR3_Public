# Players' liveries in online multiplayer (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1027. Detailed version:
[details/omp-liveries-details.md](details/omp-liveries-details.md).
Research: [analysis/omp-liveries.md](../analysis/omp-liveries.md).

**Status:** written 2026-11-23, `rr3_cc_server.py` v6.43 (step 1) and
v6.44 (step 2), check `tools/tests/rr3_cc_liveries_test.py`. **Not tested in game**,
not deployed. v7.03 (2026-12-03) adds the checks below ("Safety").

**Decided (Tom, 2026-11-23):**
- every player's livery is shown to everyone by default;
- moderation is the in-game report plus a staff block list;
- it covers OMP and Race Selector P2P.

## What it is for

In online multiplayer, other players' cars race in stock paint today.
The game was made to show each player's own livery (paint, vinyls,
wheels) to the others. It needs a server that collects the liveries and
hands them out when a match starts, and ours did neither.

Liveries you paint as PNG textures (`rr3_livery.py`,
[liveries.md](liveries.md)) are files on your own phone. They never go
to other players.

## How it works

1. **Upload (step 1, done):** at start, the game sends the livery of each
   car you changed. With `--liveries`, our server keeps the newest one per
   player and car.
2. **Show (step 2):** when a match starts (OMP or a Race Selector P2P
   room), the server sends each phone the other players' liveries for the
   cars they race. The game puts them on the opponents' cars by itself.
3. **Moderation:** a player can report a livery in game. Staff see the
   reports with `--liveries-report` and block a player, or one player's
   car, in `blocked.txt`. A blocked livery is never sent: others see that
   car in stock paint.

No game patch is needed for either step, and no new build. iPhones have
the same code, so they should work the same (not checked).

## For the server

Start CC with `--liveries data/liveries`. Options:
- `--liveries-max-bytes N`: largest file kept;
- `--liveries-blocked FILE`: the block list (default
  `data/liveries/blocked.txt`);
- `--liveries-no-relay`: store only, send nothing.

Staff: `--liveries-report` lists reported liveries.

## Safety (v7.03)

A livery file is passed from one player's phone to the others' games
unchanged, so a broken or crafted file reaches every opponent's game.
The server checks the format of ghosts, but not yet of liveries: the
format is not known well enough
([analysis/omp-liveries.md](../analysis/omp-liveries.md) §8). Until it
is:
- only cars in the game's car list (`--cars`) are kept and sent;
- each player keeps at most `--liveries-max-cars` cars (default 600, above
  the game's ~540 cars);
- `--liveries-no-relay` stops sending liveries to anyone;
- `blocked.txt` can stop a player (`member N`), one car (`member N car C`)
  or a build (`build PRR p`: uploads from builds whose label starts with
  that, e.g. PC builds, are not kept).

The build label is sent by the game itself, so a `build` line only stops
clients that report their real build; a member line stops a player
whatever they run.

**Storage (v6.51):** one zip per player (`data/liveries/<member>.zip`).
Before v6.51 it was one file per car, about 58 per player. Run
`--liveries-pack` once to convert the old folders; it is safe while the
old CC runs. Nothing is deleted for age. Details:
[cloudcell-test-server.md](cloudcell-test-server.md), "Player liveries".

## Still to check in game

- The phone's 10545 gets status 1 and stops re-sending unchanged cars.
- File sizes in the CC log: a normal car, a car with many vinyls.
- A restored cloud save, or a member move, then a livery change: the new
  file arrives.
- Two phones in OMP: each sees the other's paint and vinyls. Then the
  same in a Race Selector P2P room, and with an iPhone.
- A blocked livery shows as stock paint. A report shows up in
  `reports.jsonl`.
