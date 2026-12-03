# Cars: own, VIP, remove upgrades (detailed)

Where garage cars live in `character.2.dat` and exactly what
`tools/rr3_cars.py` changes. Summary: [cars-and-vip.md](../cars-and-vip.md).
Save format basics: [save-file-details.md](save-file-details.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Where cars are stored

`m_garage.m_cars` references an object whose records come in triples, one
triple per slot, in slot order:

| Record | Meaning |
|---|---|
| `IDX:[n].*m_pCar` | Reference to the car object |
| `IDX:[n].m_nTimesRaced` | Races with this car |
| `IDX:[n].m_nTimesWon` | Wins |

The tool goes by position (record 3n, 3n+1, 3n+2), not by name: slot ids are
shared between tables, so in some saves the name table resolves them to
another table's prefix (`EVTID:[..]`, `TIER_[..]`).

Only the first `m_garage.nCarCount` slots are live. Tom's save: 33 live of
540; the other 507 are stale VIP, fully upgraded copies from the community
save (540 live, all owned and VIP). All 540 cars of the game have a slot in
saves built on the community save.

Car object fields used:

| Field | Meaning |
|---|---|
| `m_carDescId` | Car id (see [car-index.md](../car-index.md)); small int, so ids below 15 are stored as id + 1 (370Z, id 8, is stored as 9) |
| `m_bEnabled` | **Owned.** Bool `0x08` / `0x00`. Tom's garage count in game (3/297 Road + 1/243 Motorsport) matched the 4 live slots with it set. Other live slots are cars raced without owning (e.g. car 381, 20 races) |
| `m_PowerPlayerState.m_Upgrades` → `m_bVIPService` | **VIP.** One-byte bool `0x08` / `0x00` |
| `m_PowerPlayerState.m_Upgrades` → `m_upgradeCurrentStage` | Object with `IDX:[k]` (level per upgrade category) and `TIME:[k]` / `WAIT:[k]` (pending upgrade timers) |

`m_garage.m_customisationInventory` holds one fixed-size group of records
per car (first record `m_nCarId`), live up to `m_garage.nInventoryCount`.

`m_vDelayedVIPCarSelectionStack` (`nCarID`, `eVipTier`, `ePendingState`) is a
queue of pending VIP car rewards, **not** the VIP state. Setting
`m_bVIPService` alone is enough (tested).

## Small ints

Records with type low bits `001` and bit 7 clear appear to store value + 1
(a 5-entry list has size 6, unset timers read 1, a fresh car's upgrade
stages read 1). The tool shows stored − 1 for those. LEB128 ints (`0x81`)
are stored as is (`nCarCount` 33 = 33 live slots).

## What each command writes

**`vip IN OUT --car ID ... [--off]`** / **`--all`**
- For each live slot whose car id matches (or every live slot with `--all`),
  set the `m_bVIPService` type byte to `0x08` (or `0x00` with `--off`).
- Same length, nothing moves: 1 byte per car plus the checksum.
- A car not in the live garage is an error.

**`own IN OUT --car ID ... [--stock]`**
- Already live and owned: nothing to do.
- Live, not owned: set `m_bEnabled` to `0x08`.
- Only a stale slot: set `m_bEnabled`, then swap the value bytes of the
  car's three slot records with those of the first stale slot (position
  `nCarCount`), so the car becomes the first stale slot; field ids stay in
  place. Do the same for its `m_customisationInventory` group (matched by
  `m_nCarId`) with the group at position `nInventoryCount`. Raise
  `nCarCount` and `nInventoryCount` by one.
- The car arrives as stored in that slot (community save: VIP, fully
  upgraded). `--stock` then runs `stock` on it.
- No slot at all: error; such a car can't be added this way.

**`stock IN OUT --car ID ...`**
- For a live car, every record in `m_upgradeCurrentStage` (levels and
  `TIME`/`WAIT` timers) is set to type byte `0x09` (small int, stored value
  1 = 0), as on a never-upgraded car. VIP is not touched.

Every write: edits applied from the end backwards, header size updated,
checksum recomputed, result parsed again, then encrypted.

## Commands

```sh
python3 tools/rr3_cars.py find TEXT ...
python3 tools/rr3_cars.py list FILE [--all]
python3 tools/rr3_cars.py vip IN OUT (--car ID ... | --all) [--off]
python3 tools/rr3_cars.py own IN OUT --car ID ... [--stock]
python3 tools/rr3_cars.py stock IN OUT --car ID ...
```

`list` columns: slot, car, live, own, vip, raced, won, name, upgrade stages.

## Tests in game (2026-10-07)

| Test save (project files `saves/test/`) | Change | Result |
|---|---|---|
| `vip-car-114` | VIP on car 114 only (2 bytes: flag + checksum) | Nissan Silvia shows VIP; flag alone is enough |
| `own-challenger-34` | own 34 (live slot) | Challenger owned, not VIP |
| `own-370z-8` | own 8 (stale slot swapped in) | 370Z owned, VIP, maxed |
| `own-cobalt-2-stock` | own 2 `--stock` on the 370Z save | Cobalt SS owned, VIP, no upgrades |

## History

- PR #16: decoded the garage and VIP flag; `list`, `vip`, `own`; ids
  below 15 decoded as id + 1.
- PR #17: `stock` and `own --stock` (VIP without maxed upgrades).
- PR #22: car names from the car index; `find`.
- The third-party "VIP all cars" edit in `saves/outdated/` set
  `m_bVIPService` on 25 cars **and** added the same 25 ids to the delayed VIP
  stack; the tests above showed the stack isn't needed.
