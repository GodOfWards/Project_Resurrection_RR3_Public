# Car physics data: which files hold it and how the lib uses it (research, 2026-11-30)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1274. Tom, 2026-11-30: "What files are the ones that have the
values for physics?" Paused on 2026-11-30 with the open questions in §6.

**Method:** the game data was decrypted with `tools/rr3_nct.py`, and the
develified lib (`libRealRacing3.so` md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`)
was disassembled with capstone. The analysis is static only: nothing here
has been tested in game. "Inferred" marks a reading of code that wasn't
followed to the end.

## Summary

- **Each car's own file** (`vehicles/data/<id>_*.bin.nct`) holds its
  **mass**, its **stats** (top speed, 0-60, braking distance, grip, each
  as stock and fully upgraded), its **gear ratios** and its **RPM**
  values.
- **The physics is tuned from the stats, not from engine figures.** The
  gearbox stretches each gear to the car's current top speed stat. The
  drive force uses the top speed and 0-60 stats. Braking deceleration
  comes from top speed and braking distance (v² / 2d). Mass is converted
  from lb to kg and also sets the car's inertia.
- **Upgrades** (`carupgrade.upgrades.nct`) raise the stats by
  percentages. Inferred: that is how an upgrade makes the car faster in the
  physics, not only on the stat bars.
- The car file's **torque-like value** (480 for the Z4 GT3) and the two
  floats beside it are never read through the car data in the physics.
  Inferred: spec sheet only (§6).
- **Not traced yet:** where the tyre model gets its grip, and how the
  suspension and damage files are used (§6).
- **Track side:** the per-track physics keys (`Collision_SlowDown_*`,
  `Banking_Physics_Version`) are in the track files
  `.depot/Tracks/data/<track>-<layout>-<time>-<id>.bin.nct`, which are not in
  the repo ([omp-penalties.md](omp-penalties.md) §A). OMP contact and
  slipstream settings are in `onlinemp.dat`
  ([online-multiplayer.md](online-multiplayer.md),
  [../docs/details/omp-slipstream-details.md](../docs/details/omp-slipstream-details.md)).
  The physics step is lib code ([frame-rate.md](frame-rate.md)).

## 1. The files

All files are in `Android/data/com.ea.games.r3_row/files/.depot/vehicles/data/`
and are `.nct` (decrypt with `python3 tools/rr3_nct.py FILE OUT`). The
shared files below were copied from Tom's phone on 2026-11-30 and are kept
in `game/vehicles/data/` (md5 in ../game/README.md).

| File | Size | Lib loader | What it holds |
|---|---|---|---|
| `<id>_<year>_<make>_<model>.bin.nct` (540) | ~0.9 KB | `CarDesc::load` 0xc64584 | one car: mass, stats, gearbox, sounds, prices, dates (§2) |
| `cardesc.list.nct` | 19.8 KB | `loadCarsFromCarDescList` | the list of car files |
| `car.gearbox.nct` | 2.3 KB | `CarDataManager::loadGearboxData` | 52 gearbox overrides keyed by car id (234 and up); u32 version 3, u32 count; per car: id, gear count, then per gear a ratio, shift fractions and an RPM range (fields inferred) |
| `car.brakes.nct` | 111 B | `loadGearboxData` (the "brake data file") | 5 brake types by name with one flag each: `formula_e`, `generic_carbon`, `generic_race`, `generic_road`, `prototype_carbon`. Inferred: the numbers are in the lib |
| `suspensionbehaviour.suspensiondata.nct` | 75.6 KB | `CarDataManager::loadSuspensionData` | 540 entries (count `0x21c`), one per car, ints and floats; fields not named ("Failed to match suspension data for car: %d") |
| `cardamagethresholds.damage.nct` | 62.6 KB | `loadCarDamageThresholds` | 540 entries, one per car; not decoded |
| `consts.stats.nct` | 1.4 KB | `CarDataManager` (versioned, "consts.stats.nct") | stat ranges per group of car ids (NASCAR, F1, ...): min/max pairs per stat. Inferred: scales for the stat bars |
| `carupgrade.upgrades.nct` | 603.5 KB | `CarUpgradeManager::Load` | upgrade plans (`RACE_03`, `PROD_03`, `NASCAR_STOCK_2015` and per-car plans); 7 parts (Engine, Drivetrain, Body, Suspension, Exhaust, Brakes, Tires & Wheels), each level adds a % of a stat (`Top Speed; 100`, `Grip; 80`, ...) |
| `carparts.parts.nct` | 50.6 KB | - | upgrade part names and descriptions (UI) |
| `custom.tyres.nct`, `custom.suspension.nct`, `custom.wheels.nct` | small | `loadCustomisationDescs` | cosmetic: tyre colour and smoke, ride height, rims |

`carrepairs.repairs.nct` (repair costs) on Tom's phone was edited on
2026-06-02 (`.nct_original` kept beside it). It isn't a physics file and
wasn't checked.

## 2. The car file

The read order is in [hidden-cars.md](hidden-cars.md) ("Where the dates
are in the car file"). The physics fields, with values decoded from three
cars to check them against the real cars:

| Desc field | Type | Meaning | Z4 GT3 (101) | M3 Coupe (109) | Fusion NASCAR (188) |
|---|---|---|---|---|---|
| `+0x58` | str | class | Race | Prod | Race |
| `+0x70` | u32 | performance model (1 Legacy, 2 Power2; [car-pr.md](car-pr.md)) | 1 | 1 | 1 |
| `+0x74` | u32 | ? | 0 | 0 | 2 |
| `+0x5dc` | u32 | **mass, lb** | 2623 | 3649 | 3250 |
| protected `+0x330` / `+0x348` | u32 | **top speed mph**, stock / max | 180 / 197 | 155 / 180 | 189 / 205 |
| `+0x360` / `+0x364` | f32 | **0-60 s**, stock / max | 3.2 / 2.8 | 4.6 / 4.2 | 3.66 / 3.36 |
| `+0x370` / `+0x374` | f32 | **braking ft**, stock / max | 98 / 93 | 110 / 104 | 103 / 93 |
| `+0x378` / `+0x37c` | f32 | **grip g**, stock / max | 1.24 / 1.40 | 0.95 / 1.05 | 1.08 / 1.28 |
| drive string | str | drivetrain | RWD | RWD | RWD |
| `+0x570` | u32 | gear count | 6 | 6 | 4 |
| `+0x574` | u32 | ? | 1 | 1 | 0 |
| `+0x578` / `+0x57c` | f32 | ? (not read by the physics, §6) | 0.86 / 3.75 | 0.87 / 3.85 | 0.8 / 3.7 |
| `+0x580` | u32 | ? torque in Nm (not read by the physics, §6) | 480 | 414 | 450 |
| `+0x584` | u32 | RPM (inferred: redline) | 8200 | 8300 | 9000 |
| `+0x588` | u32 | RPM? | 369 | 295 | 650 |
| `+0x58c` | u32 | RPM (inferred: peak torque) | 5500 | 3900 | 7500 |
| `+0x590` / `+0x594` | u32 | RPM (inferred: rev limit) | 8200 / 8200 | 8300 / 8300 | 9000 / 9000 |
| `+0x598` / `+0x59c` | u32 | RPM (inferred: shift points) | 7530 / 6860 | 7620 / 6940 | 8250 / 7500 |
| `+0x5a0[n]` | f32 × n | **gear ratios** | 3.44 2.15 1.56 1.23 1.01 0.86 | 3.48 2.17 1.58 1.24 1.02 0.87 | 3.2 1.6 1.07 0.8 |
| `+0x5d8` | f32 | used as ratio[top] / `+0x5d8` (§4); equal to 1st gear in these three | 3.44 | 3.48 | 3.2 |
| `+0x5e0` | str | upgrade plan in `carupgrade.upgrades.nct` | RACE_03 | PROD_03 | NASCAR_STOCK_2015 |
| last strings | str | active aero type, brake type (`car.brakes.nct`) | -, generic_race | -, generic_race | NascarAirBrake, generic_race |

Top speed is stored through the lib's protected-value store (0xb5741c),
like prices. The floats `+0x4b0..+0x4dc` go to the engine sound
(0x144c63c, per-sound parameter table), not to the physics.

## 3. Physics init (0xc2e4f8)

This function prints "Failed to load car description. Unable to initialise
physics." when the car has no description (`[car+0x4938]`).

- `physics+0xedc` = `desc+0x5dc` × 0.45359: **mass in kg**.
- `physics+0xed0..+0xed8` = three dimensions copied from `car+0x49b0`
  `+0x8ac..+0x8b4` (fixed point, /256). Inferred: they come from the car
  model.
- 0x1582ce0 builds the **box inertia** from them: m/12 × (a² + b²) per axis
  (`physics+0xb70..+0xb78`), and their inverses (`+0x70..+0x98`).
- If `desc+0x66c` is set, it computes a **braking value from the stats**:
  top speed (`desc+0x348`, mph × 0.447 = m/s) and braking distance
  (`desc+0x370`, ft / 3.281 = m), v² / (2·d), scaled by -1.1 and a global,
  then clamped and stored at `physics+0xf50`.

## 4. Gearbox (init 0x15a5094)

Called from 0xc5f394 and 0x10b3528 with the car description and a top
speed.

- **Top speed:** `(int) stats+0x4c4` × 117 (0x12f4de8; `stats` =
  `[car+0x2d8]`, the car's stats object, whose `+0x4c4..+0x4d0` are top
  speed, 0-100, braking, grip, [car-pr.md](car-pr.md),
  [online-multiplayer.md](online-multiplayer.md) "OMP lap times").
  Inferred: `stats` holds the upgraded values.
- **Gear count:** `desc+0x570`, or the `car.gearbox.nct` entry
  (`desc+0x5d0`, +8) when the car has one.
- **Ratios:** getter 0xc67338 (`CarDesc`): the override entry (32 bytes per
  gear) first, else `desc+0x5a0[i]`. Stored as ratio[top] / ratio[i]
  (`gearbox+0x38`), plus ratio[top] / `desc+0x5d8` (`+0x40`).
- **Speed per gear** (0x15a4cf8): base + fraction × (top speed − base),
  with fraction = the stored ratio. Each gear reaches its share of the
  car's top speed stat, so no torque curve is involved.
- **RPM:** `desc+0x584/+0x58c/+0x590/+0x594` → `gearbox+0xa0/+0x9c/+0xa4/+0xa8`,
  min(`+0x590`, `+0x594`) → `+0x98`; idle default 1500 (`+0x58`).
- The per-tick car physics (0x1588ea0 .. 0x158950c) reads gear ratio 0 and
  `desc+0x59c` to set the RPM between gears (0x15893ac..0x1589420).

## 5. Drive force (0xc289b0)

Per car, from the current stats: top speed (`stats+0x4c4` × 117) and its
vtable slots `+0x38..+0x50`, current speed (`[car+0x288]+0x154/+0x15c`),
and the 0-60 stat (`stats+0x4c8`) mapped as (t − 3.5) / 3 clamped to 0..1.
It returns a drive value with no read of torque.

## 6. Open questions

1. **Grip:** the grip stat getter (`stats+0x4d0`, 0x12f4d44) is called in
   the car physics only at 0x158b080 (grip × 7 × v² / mass, behind a
   byte toggle at `[global+0x6418]`). Where the main tyre model gets its
   grip is not traced. Next: the callers of 0x12f4e04 (grip × 80, one
   caller 0x1425030) and the stats vtable slots used by 0xc289b0.
2. **`+0x578`, `+0x57c`, `+0x580`:** no physics code reads them through
   the description. Only direct loads were searched (`[desc,#off]` after a
   `car+0x4938` or `gearbox+0x20` load), so a copy elsewhere isn't ruled
   out. Next: the showroom spec screen.
3. **`suspensionbehaviour.suspensiondata.nct`** and
   **`cardamagethresholds.damage.nct`:** fields not named. Next: the
   loaders named in §1 and where their per-car entries are read.
4. **`car.brakes.nct`:** which numbers each brake type maps to (in the
   lib).
5. **Track files:** decode one `<track>-<layout>-<time>-<id>.bin.nct` for
   the per-track physics keys (key table 0x1ed3788, 125 keys,
   [omp-penalties.md](omp-penalties.md)).
6. **In game:** changing a car's stock or max stats in its file should
   change how it drives, not just its stat bars. Untested; it needs a test
   build of edited game data, which only Tom can ask for.

## 7. Reproduce

```bash
python3 tools/rr3_nct.py game/vehicles/data/101_2010_bmw_z4_gt3.bin.nct z4.bin
python3 tools/rr3_nct.py game/vehicles/data/car.gearbox.nct car.gearbox
zcat game/develified-libRealRacing3.so.gz > lib.so
```

Disassemble the addresses above with capstone (ARM64; `.text` starts at
0x988000, and the file offsets equal the addresses there). To list
`CarDesc::load`'s reads, find each `bl 0x1375b70` (N bytes) and
`bl 0x137590c` (string) between 0xc64584 and 0xc66270, then the store that
follows each one.
