# Car upgrade prices: `carupgrade.upgrades.nct` and how the lib prices an upgrade (research, 2026-12-05)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1464 (R$ car upgrades at half price through the asset update). This
note reports facts only. The rules (straight half, rounding, which cars) are
for the design session on the same issue.

**Method:** develified `vehicles/data/carupgrade.upgrades.nct`
(`game/vehicles/data/`, 603,513 bytes, md5
`c31fbe397366427de58052a8cdb1b3ee`, Tom's phone 2026-11-30, `game/README.md`)
was decrypted with `tools/rr3_nct.py`. The develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) was disassembled with capstone. The
analysis is static only: nothing here has been tested in game. "Inferred"
marks a reading of code that wasn't followed to the end.

## Short answer

- **The file holds no per-car or per-upgrade R$ prices.** Every R$ upgrade
  cost is computed from **one shared table of 70 numbers**: 7 car-price
  brackets × 10 upgrade levels (decrypted offsets `0x122..0x239`). The cost
  also depends on 7 per-part multipliers (from the same file), the car's R$
  price and one float in each car's own file. The 329 upgrade plans
  (`PROD_01`, `RACE_03`, per-car plans) hold parts, levels, stat gains and
  part names, but no amounts.
- **That table also sets the gold (instant) upgrade price** of the same
  cars. Gold is the same lookup (with the car's gold scale), converted by
  `Economy` (÷3600, at least 1, rounded to 5s between 10 and 49). Halving
  the table halves both R$ and gold upgrade costs, before gold's rounding.
- **M$ cars (170 of 540) don't use that table**, for cash or gold. Their
  upgrades cost M$ from a separate per-level fraction list in the file.
  `economy.bin`'s divisor already halves those M$ costs
  (`rr3_economy.py upgrades`). Their gold price comes from the same
  fraction formula.
- **Upgrade wait times come from a second table** keyed on the car's R$
  price, not from the cost. Halving the cost table leaves wait times
  unchanged.
- **Checks:** the loader checks only the version (u32 = 1005; any other
  value logs an error and calls `exit(1)`). There is no size or hash check
  in the lib. The asset update's own md5 comes from the list CC builds from
  the file it serves. A missing file makes the loader return silently.
- **Not shipped today:** neither the Android set (`assets/`) nor the iOS set
  (`assets-ios`) contains this file. No repo tool writes it. Every phone
  runs the develified copy from its game data.
- **Server:** neither CC nor MP reads or checks upgrade prices.

## 1. File format (version 1005)

Little-endian. Strings are `u32 length + bytes`. Tables are stored
**column by column**: all rows of column 0, then all rows of column 1, and
so on. The order below is the loader's (`CarUpgradeManager::Load`,
0x15572a8).

| Decrypted offset | Content | Manager field | Develified |
|---|---|---|---|
| `0x000` | u32 version, must be 1005 (`sub w4, w8, #0x3e8; cmp w4, #5` at 0x1557334) | - | 1005 |
| `0x004` | u32 n0, then n0 names, then 10 columns × n0 u32 | `+0xd8`, `+0xe0` | 5 stat-gain curves `FAST`, `SLOW`, `SLOWER`, `LINEAR`, `ANTISLOWER`, 10 values each summing to 100 (the % of a part's stat gain per level, inferred) |
| `0x102` | u32 n1, then **11 columns × n1 u32**: the **cost table** | `+0xe8` (stride 0x2c), `+0xf0` | n1 = 7 (below) |
| `0x23a` | u32 n2, then 11 columns × n2 u32: the **time table** | `+0xf8`, `+0x100` | n2 = 11 (below) |
| `0x422` | f32 | `+0x104` | 5.0 (not traced) |
| `0x426` | u32 n3, then n3 × (str part, str text key, f32, f32, f32) | map at `+0x138` | 7 parts (below) |
| `0x581` | u32 n4, then n4 × f32: **M$ level fractions** | `+0x108` | 10 values |
| `0x5ad` | u32 n5, then n5 plans (0x155191c each) | `+0xc8` (stride 0x70), `+0xd0` | 329 plans |

### Cost table (`+0xe8`)

Column 0 is the bracket (the car's R$ price × the car's cash scale, §2).
Columns 1..10 are the base cost of upgrade levels 0..9. Value `col c`,
`row r` is at `0x106 + (c × 7 + r) × 4`. The **70 cost values** are at
`0x122..0x239`; the 7 bracket values are at `0x106..0x121`.

| Bracket | L0 | L1 | L2 | L3 | L4 | L5 | L6 | L7 | L8 | L9 |
|---|---|---|---|---|---|---|---|---|---|---|
| 25,000 | 3,200 | 4,800 | 7,300 | 10,900 | 16,400 | 24,600 | 37,000 | 55,500 | 83,200 | 124,900 |
| 100,000 | 4,400 | 6,600 | 9,900 | 14,850 | 22,250 | 33,400 | 50,100 | 75,150 | 112,750 | 169,150 |
| 200,000 | 8,800 | 13,200 | 19,800 | 29,700 | 44,550 | 66,800 | 100,200 | 150,350 | 225,500 | 338,300 |
| 500,000 | 22,000 | 33,000 | 49,500 | 74,250 | 111,350 | 167,050 | 250,550 | 375,850 | 563,800 | 845,750 |
| 1,000,000 | 44,000 | 66,000 | 99,000 | 148,500 | 222,750 | 334,100 | 501,150 | 751,750 | 1,127,650 | 1,691,500 |
| 2,000,000 | 88,000 | 132,000 | 198,000 | 297,000 | 445,500 | 668,250 | 1,002,350 | 1,503,550 | 2,255,300 | 3,383,000 |
| 10,000,000 | 440,000 | 660,000 | 990,000 | 1,485,000 | 2,227,500 | 3,341,250 | 5,011,850 | 7,517,800 | 11,276,700 | 16,915,050 |

### Time table (`+0xf8`)

Column 0 is the car's **R$ price** (not scaled). Columns 1..10 are the wait
in minutes for levels 0..9 (×60 = seconds, 0x155431c). Rows: 50,000 (2, 5,
10, 25, 60, 150, 240, 240, 240, 240) up to 10,000,000 (720, 1440, 2160,
2880, …). The full table can be printed by decrypting the file; it is not
needed for prices.

### Parts (map at `+0x138`)

| Part | Text key | Cost multiplier, R$/gold | Cost multiplier, M$ cars | Third value (not traced) |
|---|---|---|---|---|
| Engine | `UPGRADE_AREA_ENGINE` | 1.2075 | 1.1075 | 48 |
| Drivetrain | `UPGRADE_AREA_DRIVETRAIN` | 1.1235 | 1.0915 | 45 |
| Body | `UPGRADE_AREA_BODY` | 0.8925 | 0.9925 | 36 |
| Suspension | `UPGRADE_AREA_SUSPENSION` | 1.03 | 1.0012 | 41 |
| Exhaust | `UPGRADE_AREA_EXHAUST` | 1.0185 | 0.812 | 41 |
| Brakes | `UPGRADE_AREA_BRAKES` | 0.7875 | 0.7875 | 32 |
| Tires & Wheels | `UPGRADE_AREA_TIRES_WHEELS` | 0.945 | 0.945 | 38 |

M$ level fractions (`+0x108`): 0.028, 0.045, 0.06, 0.08, 0.12, 0.15, 0.18,
0.22, 0.26, 0.33.

### Plans

Each plan is a name, then 8 part slots with rows of per-level data: part
names, curves, stat gains (`Top Speed; 100`), part item names (`Mid-Spec
ECU`), and short codes `" G"` (3,596 in the file) and `" L"` (138). The
reader is 0x155191c. Neither the plans nor the codes feed the cost function
(§2). What `" G"` and `" L"` mean was not traced.

## 2. The cost function (0x1553c7c)

`cost(mgr, part, level, car, kind, sale)` (kind 0 = cash, 1 = gold),
called by 0x15539d4. That function prices every level twice: cash at
0x1553ae8 (kind 0), gold at 0x1553bec (kind 1).

1. `type = car+0x1a8`: the car's buy currency, set by `CarDesc::load` at
   0xc656a8: **1** if the second gold value (`at+4` in
   `economy-details.md` §2) > 0, **3** if the M$ price (`at+8`) ≥ 1, else
   **2**. Develified: 288 type 1, 82 type 2, 170 type 3.
2. `m` = the part's multiplier: first float, or the second for type 3.
3. `v = R$ price × scale`. `R$ price` = `car+0x158` = the car file's
   `at+0`, through the protected-value store (0xc65598). `scale` is a
   float from the car file: `car+0x65c` for cash, `car+0x660` for gold
   (read at 0xc6617c / 0xc66198). Their file offsets were not mapped.
4. **Type 3 (M$ cars):** `cost = round(m × v × frac[level])`, currency M$.
5. **Other types (R$ and gold-bought cars):** find the first bracket row
   whose column 0 is greater than `v`. Take row 0's value if it is the
   first row; otherwise interpolate linearly between the row above and this
   one at column `level + 1`. Then `cost = m × that`, rounded to the
   nearest 100 (`(x + 50) / 100 × 100`, 0x1553ee4). Currency R$.
6. If `cost` is 0, or `v` is not below the last bracket (10,000,000): log
   an error and use **1,000**. No develified car has an R$ price ≥
   10,000,000. A scale above 1 could still push `v` past it; not checked.
7. `Economy::getConvertedUpgradeCost` (0xd10aa0): gold (kind 1) ÷3600, at
   least 1, rounded to 5s between 10 and 49. R$ is unchanged. M$ is ÷ the
   `economy.bin` divisor (`economy-details.md` §4).
8. If `sale` is set: × a per-car factor from the sales manager (0x13942ec,
   type 1, default 1.0; inferred: upgrade sales). Then +0.5 and truncated.
9. At least 1.

Example (cash scale 1.0, R$ price 2,000,000, Engine): level 0 =
88,000 × 1.2075 = 106,300; level 9 = 3,383,000 × 1.2075 = 4,085,000. All
7 parts × 10 levels for that car total 69,855,400 R$, if its plan uses
every level.

## 3. Upgrade time (0x15541d4)

- Gold: 0 (instant).
- R$: the first time-table row whose column 0 is above the car's raw R$
  price (no interpolation), column `level + 1`, × 60 seconds. If no row
  matches or the value is 0: log, 60 s.
- M$: `Economy` 0xd10c14 applied to the cost (not followed).

So for R$ upgrades the **wait doesn't depend on the cost table**.

## 4. What else reads the price

Every reader goes through 0x15539d4 / 0x1553c7c. Identified by the strings
in each calling function:

| Call site | Function (from its strings) |
|---|---|
| 0xf229f4, 0xf22aa4 | `UpgradesScreen.cpp`: the upgrade screen, slow (cash) and instant (gold) price |
| 0xf3d994 | pit lane after a race (`PITLANE_UPGRADES_BTN`) |
| 0xf28e74 | `GAMETEXT_INSTANT_DELIVERY` screen |
| 0xc36e44 | `LimitedTimeSeries.cpp`: "upgrade skip cost" for LTS |
| 0xca405c | `CharCar.cpp` `Car::GetTotalValue`: a car's total value includes its upgrades |
| 0x12fa7d4 | `LegacyCarPerformance.cpp` |
| 0x1520da4, 0x1556a30 | debug views (`Slow Price`, `Instant Price`, `Slow Upgrade Multiplier`) |
| 0xdcc7f4, 0xf262b8, 0x12fb4f4 | not identified |

So a change to the cost table reaches every one of these at once. Only the
cost function reads the cost table (`+0xe8`/`+0xf0`) and the M$ fractions
(`+0x108`). The time table (`+0xf8`/`+0x100`) is read only by the time
function. The other reads in the manager are the loader and the destructor
(0x1556fe4).

**`economy.bin` and car prices:** `rr3_economy.py cars` halves the car
files' gold and M$ prices but keeps `at+0` (the R$ price). The cost uses
only `at+0`, so the economy tool's `cars` part doesn't change upgrade
costs. Its `upgrades` part (÷ divisor) acts on M$ upgrades only.

## 5. Loading and checks

- Loaded by `CarUpgradeManager::Load` (0x15572a8), called with
  `vehicles/data/carupgrade.upgrades.nct` from start-up at 0x10b1088 (the
  data-loading function that also loads `jobs.bin`, `carparts`, `crew.bin`).
  It is called again at 0x10b1e4c, from a function that reloads
  `vehicles/data/` files; when that runs was not traced.
- The file goes through the common `.nct` reader 0x12bc330 (RC4, no
  checksum; `analysis/gui-format.md`).
- **Version:** must be exactly 1005. Otherwise it logs
  `CarUpgradeManager::Load(): Version mismatch…` (0x3f9585) and calls
  `exit(1)` (0x155830c): the game closes.
- **Missing file:** the reader returns 0 and Load returns without data
  (0x1557304 → 0x15582b0). What the game then does was not followed.
- **No size or hash check** in the lib. The loader reads field by field
  with the counts in the file. A file with the same layout and other
  numbers has the same size.
- The asset update checks each downloaded file against the md5 in the list
  (`analysis/asset-download.md` §3). CC builds that list from the files it
  serves, so a changed file served by CC passes.

## 6. Which copy phones run

- The repo's copy is develified game data from Tom's phone (2026-11-30).
  Whether it differs from EA's 14.0.1 file, or between GPU data sets, was
  not checked. The 540 car files are the same on every GPU (`game/README.md`).
- **Android asset set (`assets/`):** no `carupgrade.upgrades.nct`
  (`docs/details/ios-asset-set-details.md` §3, 566 files on 2026-11-24; and
  no later mention in `docs/server-box.md`). Its `vehicles/data/` holds
  only the 326 car files and `custom.decals.nct`.
- **iOS set (`assets-ios`):** built from Android's set, so not there either.
  Whether the iOS app bundle's copy matches the Android one was not checked
  (the car files do match, `ios-asset-set-details.md`).
- **Repo tools:** none writes it (`rr3_economy.py` writes `economy.bin`,
  car files, `jobs.bin`, `events.dat`, `ttr.dat`).
- **Precedent for the delivery:** `data/onlinemp.dat.nct` from the asset
  update took effect after a full game restart (tested 2026-11-06,
  `multiplayer-details.md` §5e). The live set also serves files under
  `vehicles/data/` (the 326 car files). This file is loaded at start-up the
  same way (inferred: a new copy counts after a restart). Not tested.

## 7. Open (not traced)

- File offsets of the car's cash and gold scales (`car+0x65c`, `+0x660`),
  and their values per car.
- Meaning of the plans' `" G"` / `" L"` codes and of each part's third
  value (48, 45, …) and the f32 at `0x422` (5.0).
- The three unidentified price readers (§4) and when the reload at
  0x10b1e4c runs.
- What `Car::GetTotalValue` is shown or used for.
