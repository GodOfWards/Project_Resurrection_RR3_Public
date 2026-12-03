# Grid spots per track

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

How many cars a race can put on the starting grid of each track, and the
tool that counts them (`tools/rr3_track_grid.py`, issue #1112). It sets
the real player limit for online multiplayer rooms.

## Why it matters

Each track has event files in `.depot/gamemodes/`. A race puts every car
on the location whose `gridPosition` value equals that car's grid place
(1 = pole). **A car whose place has no location is never placed. It
starts at the origin, in the air.** The game has no fallback.

Online multiplayer (OMP) and Race Selector P2P use the plain
`<layout>.evt` of the track. The `_mp.evt` files, with 4 spots each,
belong to split screen, not to online play.

## Result (2026-11-25)

Source: devel's Mali and Adreno game data zips (identical `.evt` files),
read with HTTP byte ranges. Full table: `tables/track-grid-spots.csv`
(one row per track id; `seats` = places 1..n all present).

| Spots | Layouts (`.evt` name) |
|---|---|
| 14 | sebring-johnson |
| 20 | sebring-school |
| 22 | catalunya-club, catalunya-gp, catalunya-national, cota-club, cota-gp, dubai-club, dubai-gp, dubai-hill, dubai-international, dubai-national, dubai-oval, hatch-indy, hockenheim-gp, hockenheim-short, indianapolis-roadcourse, leipzig-dynamischkurs, leipzig-groberkurs, leipzig-kleinerkurs, lemans-circuit, lemans-sarthe, limerock-circuit, limerock-south, limerock-west, monza-circuit, monza-jnr, nuerburgring-gp, nuerburgring-mullenbach, redbull-gp, redbull-south, seca-circuit, silverstone-bridge, silverstone-gp, silverstone-national, silverstone-southern, spa-circuit, suzuka-gp, suzuka-west, yasmarina-gp, yasmarina-tute |
| 24 | cota-short, hockenheim-national, hongkong-circuit, melbourne-circuit, newyork-circuit, newyork2021-circuit, nuerburgring-sprint, r3berlin-formulae, suzuka-east |
| 26 | monaco-gp, singapore-circuit |
| 28 | brazil-circuit, sebring-circuit |
| 43 | daytona-motogp, daytona-roadcourse, daytona-speedway, indianapolis-speedway, richmond-circuit |
| 44 | bathurst-circuit |

No layout has gaps or duplicate places. **Every race layout except
sebring-johnson (14) and sebring-school (20) seats 22 or more**, and so
does every track in the OMP rotation files. A Race Selector P2P room can
pick any layout, so those two need a smaller room.

## Running the census again

```
python3 tools/rr3_track_grid.py fetch game/gamemodes      # Mali zip by default; or a URL / local zip
python3 tools/rr3_track_grid.py census game/gamemodes --csv tables/track-grid-spots.csv
python3 tools/rr3_track_grid.py count game/gamemodes/spa-circuit.evt
python3 tools/rr3_track_grid.py show game/gamemodes/spa-circuit.evt
```

To check a phone's own files, copy `Android/data/com.ea.games.r3_row/files/.depot/gamemodes/`
to a folder and run `census` on it. Test: `python3 tools/tests/rr3_track_grid_test.py`.

Details: [details/track-grid-details.md](details/track-grid-details.md).
Design for the player limit: issue #1112, `analysis/mp-player-limit.md`.
