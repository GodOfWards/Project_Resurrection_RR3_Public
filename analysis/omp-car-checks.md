# OMP car checks: a car outside the rotation, a modified car (research, 2026-11-17)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #606 (cheat detection; this note adds two OMP rules, O5 and O6).
Tom, 2026-11-17: a player ("SUPERMADFINGER (2)") won an OMP race at
Silverstone in a modified Volkswagen XL Sport, a car that was not in the
rotation. Question: how can we detect this?

**Method:** reading our server code (`rr3_cc_server.py` v6.26,
`rr3_mp_server.py`) and docs. No lib work, no box data. Nothing here is
tested.

## Why the game lets it happen

The phone picks its OMP car from the car group of the week's event,
read from its own `data/onlinemp.dat` (`analysis/online-multiplayer.md`,
"Q7"). That file sits in the game data in `Android/data/`, which neither
key attestation nor the build gate covers (they cover the APK). A
player who edits the group, or the car's data, races what they like. The
phone checks nothing that the server can rely on, so the check has to be
on the server.

## What the server already receives

| Where | Field | Kept today |
|---|---|---|
| MP, message 4 `LOBBY_CAR_CHANGED` | i16 car id per phone | `c.car`; only checked against `tables/car-index.csv` (v0.22) |
| CC, StartMatch 10626, field 9 | (player value, car id) for every player in the room | open match `starters` |
| CC, StartMatch tail | u32 current car + 4 floats (car figures, not traced) | `sent.start` (v5.93, #638 S3) |
| CC, FinishedMatch 10532 | the sender's car id + 4 floats (top speed, 0-100, braking, grip) | `sent.finish`, copied to the settled player row |
| CC, settled record | `players[].car`, `time_ms`, `best_lap_ms`, `laps_ms` | `data/rr3-omp-results.jsonl` |

CC also knows the room's car group: `omp_room_group()` (v6.17, #821)
gives it from the event and the starters' league. But CC keeps the
group → car-ids map only long enough to check the schedule at start-up
(`load_schedule(..., omp_groups(--omp-data))`). **Nothing compares a
starter's car with the group today.**

## O5: car in the room's group (catches "not in rotation")

At StartMatch, each starter's car must be in the room's allowed cars:
- the cars of `omp_room_group()` (the event's `cars`, or the league's
  group);
- plus the event's `classes` cars (multiclass, #327) and `ios_cars` for
  iPhones;
- the union of the event's groups when the starters are in different
  leagues (`omp_room_group` returns None);
- skipped for Race Selector P2P and detached rooms (no group).

Also: the FinishedMatch car (`sent.finish[0]`) must equal the StartMatch
car (no swap mid-race).

Needs: CC keeps the groups map from `--omp-data`, and that file must be
**our** asset-update `onlinemp.dat` (it holds the `PRR_` groups, #383).
Check that `cc.args` on the box has `--omp-data`.

Two places to act (Tom to choose):
- **Flag in CC** (small): the player's row gets `"car_ok": false`, the
  result is DNF and not rated, one log line `omp car N not in group G`.
  The race still happens and the opponents see it.
- **Refuse in MP** (larger): CC writes the allowed cars per event window
  to a file, as it does for `--omp-classes` (v6.22). MP checks message 4
  against it and keeps the player out of the room (or relays "no car").
  The race never happens. Bonus: MP's `c.car` and CC's starter car
  should match; a mismatch hints at a forged sync.

## O6: car stats (catches a modified car)

The Time Trial rule t8 (v6.14, #771) already holds a TT result whose
four car stats are better than what trusted members sent for that car at
that PR. OMP sends the same four floats in FinishedMatch, but no PR
(the StartMatch floats may hold it; not traced). Proposal:
- Flag (log only first) an OMP result whose stat is better than the
  **best** value any trusted member's TT record has for that car, at any
  PR, on any of the four axes, by more than a small margin (1%, to tune).
  "Best at any PR" is the fully upgraded car, so a legal car never passes
  it.
- If OMP is stock in the live build (`rr3_omp.py` part `stock`, untested),
  compare with the stock values instead: tighter.
- Weak spots: a car that no trusted member has driven in TT has no
  reference (logged as "no reference"); a mod that only changes what the
  physics uses and not these figures is not seen. For those, the lap
  floor O1 and the replay top speed (#691, #771's t9 for OMP) are the
  backup.

## Checking this race now (read-only, on the box)

Car 479 is the Volkswagen XL Sport in `tables/car-index.csv` (named
"Golf XL Sport" there; assumed to be the same car). Every settled OMP
race with that car, its players, times and sent figures:

    python3 -c "import json
    for r in map(json.loads, open('data/rr3-omp-results.jsonl')):
        if any(p.get('car') == 479 for p in r['players']):
            print(r['id'], r['week'], r['track'], r['laps'], [(p['member'], p['car'], p.get('position'), p.get('time_ms'), p.get('sent')) for p in r['players']])"

The week and the schedule then tell whether 479 was in that week's group.

## Open questions (Tom)

1. O5: flag in CC, refuse in MP, or both (CC first)?
2. A flagged player's result: DNF and not rated? Are the opponents rated
   as if they were absent?
3. Is OMP stock in the live build? (Decides O6's reference.)
4. O6: log only first, then a hold, as t8?

## Untested assumptions

- The car id CC gets in StartMatch is the car the phone actually raced
  (the other phones' results screen shows the name from the same id).
- The FinishedMatch floats use the same units as the 10451 record's
  stats (t8's reference).
- Car 479 is the car the screen calls "Volkswagen XL Sport".
- The player edited `onlinemp.dat` or the car data (not confirmed; the
  server checks don't depend on how).
