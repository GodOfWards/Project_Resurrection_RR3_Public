# Hidden and locked cars made available (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../car-unlocks.md](../car-unlocks.md). Research with every address:
[analysis/hidden-cars.md](../../analysis/hidden-cars.md). Issue #600. Based on
the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) and Tom's car
files (`.depot/vehicles/data/`, 2026-11-10, in `game/vehicles/data/`).

## 1. The car file

`vehicles/data/<id>_<year>_<make>_<model>.bin.nct`, one per car (540).
`.nct`-encrypted, so `tools/rr3_nct.py` decrypts it. `CarDesc::load`
(`0xc645a0`) reads it in one pass:

- a u32 version, which must be `0x47`;
- then the fields in the order given in
  [analysis/hidden-cars.md](../../analysis/hidden-cars.md#where-the-dates-are-in-the-car-file);
- strings are a u32 length + bytes.

The tool reads in the same order (`parse()`), so it finds each field's
offset in every file. The fields it uses:

| Field | Type | CarDesc | Meaning |
|---|---|---|---|
| requirement | string | `+0x118` | `TYPE:id[;TYPE:id]^GAMETEXT_…` |
| available from | s64 | `+0x308` | 0 none, -1 never, else not before |
| sale ends | s64 | `+0x310` | once passed, the car leaves the showroom unless owned |
| reveal | s64 | `+0x318` | hidden until then |
| prices | u32 x4 | — | R$, ?, M$, gold, right after the reveal date |

## 2. What changes (`patch`)

**Part `dates`.** Each date that hides or locks a car is written as 0
(8 bytes in place, size kept):

- available from: if it is -1 or still ahead;
- sale ends: always (a passed one hides the car now, a future one would
  later);
- reveal: if it is still ahead.

On 2026-11-10 that is 54 cars: 51 with an expired sale, and the WRC cars
572, 587 and 589.

**Part `locks`.** The requirement string becomes empty (u32 length 0, and
its bytes are dropped). This happens only when the string names a locking
type (`QUEST`, `LTS`, `ROUND`, `GAUNTLET`, `PRIZEONLY`) and every type it
names is one of `--lock-types` (default all five). That is 320 cars. A car
with no requirement gets only the locks every ordinary car has (159 EA cars
have none). `NOTLOCKED` strings stay; their lock always passes.

Every changed file is read again with `parse()` before it is written,
encrypted like the input, under its own name, into `OUT/vehicles/data/`.
Unchanged cars are not written. Default (both parts): 326 files.

## 3. Why it works (lib)

- Dates: the tests `0xc67058` (available from), `0xc67084` (sale ends) and
  `0xc670a0` (reveal) treat 0 as "no date". Their callers are the showroom
  list `0xd57640`, store slots, the buy path `0x1548198` and others
  (analysis §"The three dates").
- Requirement: `Unlocks::Initialise` (`0xcc6248` in its per-car loop)
  passes the string to `0xcc6e9c`. That function splits it and calls one
  `AddOverride_<TYPE>` per entry. Each adds locks whose test must pass;
  `0xcc5d24` reports a car as locked when any lock's test fails. An empty
  string adds none.

## 4. Deploy (deploy coordinator)

1. `python3 tools/rr3_car_unlocks.py patch <phone copy of .depot/vehicles/data> OUT`
2. Copy `OUT/vehicles/` into the tester set (`--asset-test DIR`). Every
   file of the normal set must be in it too, since the test set replaces
   the normal one for testers.
3. After a tester's in-game check, copy it into the `--asset-update` folder.

## 5. Not checked yet

- That a car file sent by asset update replaces the phone's copy in
  `.depot/vehicles/data/` (as `events.dat` does). Test in game, #259.
- The base locks of an ordinary car (`Initialise` lambdas `$_0`..`$_3`,
  tests `0x153ea90`, `0x9bc164`, `0x9bc1fc`). A car without a requirement
  gets the same as EA's 159 such cars.
- Whether the showroom lists every car. The list `0xd57640` also filters
  on `CarDesc+0x50` (`0xc64574`, value 1400).
- Whether devel's asset storage has the packs of cars that aren't on a
  phone yet (36 of the 56 dated cars weren't on Tom's phone).

## 6. Test

`python3 tools/tests/rr3_car_unlocks_test.py`, on the 540 real files: the
read order, the 2026-11-10 states, that `dates` changes only the three
8-byte dates, that `locks` changes only the string, the 326-file default
that leaves nothing hidden or locked, `--cars`, a decrypted input and the
refusals.
