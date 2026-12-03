# Cars hidden by a date (research, issue #600)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Source: `game/develified-libRealRacing3.so.gz` (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`).
All addresses are virtual addresses in that lib. Research 2026-11-10; nothing
here has been tested in game yet.

## Summary

- Each car's own description file, `vehicles/data/<id>_<year>_<make>_<model>.bin`,
  holds **three 64-bit Unix times**. `CarDesc::load` reads them into
  `CarDesc+0x308`, `+0x310` and `+0x318`.
- The game compares them with **"now"**, from `0x14163f4`: the cached
  Cloudcell server time, or the phone clock plus the offset when Override
  Server Time is on (see [debug-menu.md](debug-menu.md)).
- No server-side override was found: the only writer found for these
  fields is `CarDesc::load` (`0xc654c4`, `0xc65508`, `0xc65524`). The other
  64-bit stores to `+0x308/0x310/0x318` in the lib are to other objects
  (UI, Cloudcell init). This was checked by their surrounding strings, not
  exhaustively. So the dates come from the car files.
- "Now" is late 2026, so any EA *release* date has already passed. The cars
  that are still hidden are the ones whose **sale has expired** (`+0x310`),
  the ones marked **never** (`+0x308 = -1`), and any with a **reveal date
  still in the future** (`+0x318`).
- Result: **56 cars carry a date**. **51 are sale-expired** (NASCAR, Supercars),
  **3 WRC cars are not revealed until 2027-10-01**, 2 are open, and none is
  "never". Table: [hidden-cars.csv](hidden-cars.csv).

## The three dates

| Field | Check (function) | Meaning | Where it acts |
|---|---|---|---|
| `+0x308` "available from" | `0xc67058`: `0` → open; `-1` → never; else open once `v <= now` | Purchase lock | `Characters::Unlocks::AddTimeLock(CarDesc*)` `0xcc7188`. It is called for every car by `Unlocks::Initialise` (`0xcc6248`) and adds a lock whose test (`std::function` vtable `0x1e594a8`, `operator()` `0xccb16c`) is `0xc67058(car, now)`. Lock text: `-1` → `GAMETEXT_SPECIAL_LOCKED_CAR_NEVER` "This car is currently unavailable for purchase."; a date → `GAMETEXT_SPECIAL_LOCKED_CAR` "Check back soon for a chance to unlock this car!" (the date is passed to the text, `0x1413eb8`). The buy path checks it again (`0x154839c`, log "Attempting to purchase car that should be in a time locked state") |
| `+0x310` "sale ends" | `0xc67084`: `v != 0 && v <= now` → expired | Sale expiry: the car leaves the showroom | Manufacturer/showroom list `0xd57640`: an expired car is **skipped** unless the player owns it. Store car slots `0xd55f94`/`0xd5600c`, pit-lane buy button `0xd69758`, car market loans `0xc957dc`, Garage `0x1548198` (expired and not owned → "You can no longer buy this car", `GAMETEXT_EXPIRED_BUY_CAR`); quests `0xf89cc0`; deep link `0xa3c99c`. 12 callers in all |
| `+0x318` "reveal" | `0xc670a0`: `v == 0 \|\| v <= now` → revealed | Reveal/release date | Career streams `0xc6c83c` (a stream of type 0, 7 or 8 is shown only if at least one of its cars is revealed; same function as the "Hiding expired non Motorsports series" log), quest car lists `0xf8bea4`, a friends/car screen `0x1494f90` |

The three checks are leaf functions with 5 to 7 instructions each, at
`0xc67058..0xc670b8`.

### Where the dates are in the car file

The file is `.nct`-encrypted; `CarDesc::load` opens it with the `.nct`
loader `0x12bc330`, so `tools/rr3_nct.py` decrypts it. All 540 files are
version `0x47` (the only one the loader accepts). Little-endian; `u32`; `str` =
u32 length + bytes; reads by `0x1375b70` (N bytes) and `0x137590c` (string), in
this order (read with this order, all 540 files parse to the end of the dates):

```
u32 version (0x47)          u32 car id (+0)        str year, str make, str model
u32 +0x50                   str +0x58 ("Prod")
u32 +0x70, +0x74, +0x5dc, u32, u32 (each fills a bitset), u32 +0x368, +0x36c
f32 x6 (+0x360, +0x364, +0x370..+0x37c)
str drive ("RWD"), str x3 (engine sounds +0x388/+0x3a0/+0x3b8)
u32 x4 (+0x3d0..)           str x2 (+0x3e0, +0x3f8)    u32 x3 (+0x410..)
str x6 (+0x420..+0x498)     u32 x12 (+0x4b0..+0x4dc)   str x2 (+0x4f0, +0x508)
u32 x4 (+0x4e0..+0x4ec)
u32 n, n x (str, str)  -> +0x540      (0xc66ac4)
u32 n, n x (str, str)  -> +0x558      (0xc66ac4)
u32 +0x520, str +0x528, str
u32 x12 (+0x570 = gear count n, ..+0x59c), f32 x n (gear ratios +0x5a0)
u32 +0x5d8, str +0x5e0 ("PROD_01"), str +0x118 (unlock requirement, below)
u32 -> bool +0x130
s64 +0x308  available from   (0xc654c4)
u32 +0x13c, str +0x140
s64 +0x310  sale ends        (0xc65508)
s64 +0x318  reveal           (0xc65524)
... (rest of the file not needed here)
```

## Car table: [hidden-cars.csv](hidden-cars.csv)

From Tom's phone (`.depot/vehicles/data/`, 540 car files, 2026-11-10;
the same on every GPU). "Now" = 2026-11-10.

**56 cars have a date; 484 have none. No car is "never" (`-1`).**

| State on 2026-11-10 | Cars | Which |
|---|---|---|
| **Sale expired** (`+0x310` passed): out of the showroom unless owned | 51 | NASCAR 2015-2023 (188-208, 243-245, 274-276, 315-317, 407-413, 431-438, 524-526, 556-558), Supercars/Bathurst 2016-2018 (228-230, 256-258, 293-295). Sale ends 2019-01-01, 2019-04-02, 2021-02-01, 2022-02-01, 2023-01-01 or 2024-01-01 |
| **Not revealed yet** (`+0x318` = 2027-10-01, sale ends 2028-01-01) | 3 | 572 2024 Toyota Yaris WRC, 587 2024 Ford Puma Rally1 WRC, 589 2024 Hyundai i20 N Rally1 Hybrid |
| Open (available-from already passed) | 2 | 300 1968 Porsche 909 Bergspyder (2018-10-13), 586 2024 Formula 1 Valente (2024-11-07) |

The CSV lists all 540 cars (made by `tools/rr3_car_unlocks.py list --all
--csv`, "now" 2026-11-10): the three dates, the state, the requirement
(without its text) and the prices (`price_r` R$, `price_m` M$,
`price_gold`). Every car has a price: R$ plus gold (370 cars) or R$ plus
M$ (170). Model folders on Tom's phone: `game/vehicles/vehicles-list.txt`
(20 of the 56 dated cars are there; the others download their pack on
first use).

### A second gate, not a date: the unlock requirement (`+0x118`)

Each car file also has an unlock requirement string,
`TYPE:id[;TYPE:id]^GAMETEXT_…` (one car, 2022 Seasons, has two
`^` texts). `Unlocks::Initialise` passes it with the bool `+0x130` to
`0xcc6e9c` (call at `0xcc623c`), just before `AddTimeLock`. Type counts
(first entry) over all 540 cars: none 160, ROUND 142, QUEST 88, LTS 70,
NOTLOCKED 60, PRIZEONLY 11, GAUNTLET 9. 320 cars carry a locking type.
The bool `+0x130` is 1 only on the 60 NOTLOCKED cars and on 586.

**How the lock works** (traced 2026-11-10, issue #600):

- `0xcc8268` splits the string into entries (0x50 bytes each). `0xcc6e9c`
  compares each entry's type with `GAUNTLET` (`0x3dc231`), `QUEST`
  (`0x46ab30`), `LTS` (`0x3e3e0e`), `PRIZEONLY` (`0x4490d2`), `NOTLOCKED`
  (`0x3d34f9`) and `ROUND` (`0x3c1dd0`), and calls that type's
  `Characters::Unlocks::AddOverride_<TYPE>`. Each adds one or two `Lock`s
  (0x70 bytes: a `std::function<bool()>` test and two texts) to the car's
  lock list.
- A car's locks are its per-car list (map at `Unlocks+0x20`) plus its time
  locks (map at `Unlocks+0x38`), built by `0xcc5e9c`. `0xcc5d24` and
  `0xcc5f74` walk them: **the car is locked as soon as one test fails**,
  and that lock's text is shown.
- The tests (`std::function` vtables, `operator()`):

| Type | Override (handler) | Lambda vtable, test | The test passes when |
|---|---|---|---|
| GAUNTLET | `0xcc8770` | `0x1e59528`, `0xccb2d0` | the gauntlet's state (`0xfd4898`) is 4, completed. Text `GAMETEXT_LOCKED_CAR_COMPLETE_GAUNTLET_TO_WIN` |
| QUEST | `0xcc8bc0` | `0x1e595a8`, `0xccb4b4` and `0x1e59628`, `0xccb610` | two locks: a quest check (`0xf88bd0`), and a stored quest time `< now`. Text `GAMETEXT_LOCKED_CAR_COMPLETE_QUEST_TO_WIN`; "Invalid quest name in Quest Unlock string" if the quest is missing |
| LTS | `0xcc9398` | `0x1e596a8`, `0xccb6e4` | the stream's state at now (`0xc35110`) is 3 |
| PRIZEONLY | `0xcc983c` | `0x1e59728`, `0xccb7a8` | **never** (`mov w0, wzr`) |
| NOTLOCKED | `0xcc9b50` | `0x1e597a8`, `0xccb818` | always (`mov w0, #1`) |
| ROUND | `0xcc9e64` | `0x1e59828`, `0xccb8a0` | a stored round time `< now` |

So QUEST, LTS and ROUND locks depend on the event and its time, which our
replays (`jobs.bin`, `events.dat`, `championships.bin`) move into the
future again. GAUNTLET needs the gauntlet done, and PRIZEONLY never opens.
An **empty** string adds no override: the car gets only the locks of an
ordinary car (`Initialise` lambdas `$_0`..`$_3`, vtables
`0x1e592a8`/`0x1e59328`/`0x1e593a8`/`0x1e59428`, tests `0x153ea90`, `0x9bc164` (used by both `$_1` and `$_2`) and `0x9bc1fc`;
not traced further). That is what
`rr3_car_unlocks.py` part `locks` writes.

### Clock note

All three dates use "now" (`0x14163f4`). On a phone running Offline mode
with Pin date (or the debug Server Time Offset) set to a date before
2019, the expired cars come back by themselves. In 2026 the WRC cars stay
hidden until 2027-10-01.

## Decision and tool (issue #600)

Tom, 2026-11-10: data-only, all 54 dated cars, and make every car
available. Tool: `tools/rr3_car_unlocks.py` v1 ([docs/car-unlocks.md](../docs/car-unlocks.md)).
Part `dates` writes 0 for each hiding date. Part `locks` empties the
requirement string of the 320 locked cars. Both together write 326 files,
served by CC's asset update. Not tested in game.

The lib alternative, not chosen: two one-instruction changes,
`0xc67084` always "not expired" and `0xc670a0` always "revealed"
(`0xc67058` needs none, since no car is "never"). It would need a build,
and it would not reach the requirement locks.

Clearing `reveal` on the 3 WRC cars can also bring back career streams of
type 0, 7 or 8 that were hidden only because none of their cars was
revealed (the 2025 Seasons round, LTS 1360).
