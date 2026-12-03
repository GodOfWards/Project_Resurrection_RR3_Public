# Hidden and locked cars made available (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Detailed version: [details/car-unlocks-details.md](details/car-unlocks-details.md).
Research: [analysis/hidden-cars.md](../analysis/hidden-cars.md), table of all
540 cars: [analysis/hidden-cars.csv](../analysis/hidden-cars.csv). Issue #600.

## What it does

Every car has its own description file, `vehicles/data/<id>_….bin.nct`. Two
things in that file keep a car away from players:

- **Dates.** A sale end date takes the car out of the showroom once it has
  passed (51 cars: NASCAR 2015–2023, Supercars 2016–2018). A reveal date
  hides it until then (3 WRC cars, until 2027-10-01).
- **Unlock requirements.** Win it in a quest, LTS, Seasons round or
  gauntlet, or "prize only" (320 cars).

`tools/rr3_car_unlocks.py` clears both in copies of those files: the dates
that hide a car become 0, and the requirement string is emptied. The cars
then behave like any other showroom car and are bought with their own
price (R$ plus gold or M$; every car has one). CC sends the changed files to
phones through its asset update, so **no build is needed**.

**Status:** tool v1 written 2026-11-10, checks only. Not deployed, not
tested in game (#259).

## Who gets it

- Android phones that take CC's asset update (it is sent with
  `events.dat`).
- **Not iPhones:** CC sends them no asset updates.
- The change shows after the game restarts. Locks are built when the game
  starts.

## Make the files

```sh
# copy .depot/vehicles/data/ from a phone (the repo has Tom's copy in game/vehicles/data/)
python3 tools/rr3_car_unlocks.py list game/vehicles/data                 # what is hidden or locked
python3 tools/rr3_car_unlocks.py patch game/vehicles/data OUT            # dates + locks, 326 files
python3 tools/rr3_car_unlocks.py patch game/vehicles/data OUT --parts dates   # only the 54 dated cars
```

`OUT/vehicles/data/` then holds only the changed car files. Copy `OUT/` into
the asset update folder (try the tester set, `--asset-test`, first).
`--lock-types PRIZEONLY,GAUNTLET` clears only some requirement types, and
`--cars 572,587` only some cars.

## Side effects

- **Event replays:** players can buy cars that our replayed quests, LTS and
  Seasons rounds (`jobs.bin`, `events.dat`, `championships.bin`) offer as
  prizes. Winning one still gives it free.
- **OMP, WTT/LTS, ghosts, leaderboards, CC's car list:** car ids don't
  change and the server needs nothing new. Clearing the WRC reveal date can
  also show career streams that were hidden only because those cars were
  unrevealed.
- **Older builds:** any Android build that gets the asset update picks it
  up. Nothing to rebuild.

---

Detailed version: [details/car-unlocks-details.md](details/car-unlocks-details.md).
