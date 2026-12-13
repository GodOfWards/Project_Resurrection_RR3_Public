# Snap oversteer: the physics "spin kick" past the grip limit (research, 2026-12-10)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1646 (design). Tom, 2026-12-10: "I'd like to get rid of that snap
oversteer the game does when you should actually just understeer."

**Method:** static. The develified lib (`libRealRacing3.so` md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) disassembled with capstone; the 540
car files in `game/vehicles/data/` decrypted with `tools/rr3_nct.py`
(copies outside the repo). Nothing here is tested in game. [R] = read in
the code, [I] = inferred.

## Summary

- **The snap is a yaw kick in the lateral step** 0xc2b810. When the car's
  sideways speed exceeds its grip by more than **500**, the game adds
  `min(2 × steer × spin × (excess − 500), 1800)` to the car's turn rate
  every 16 ms step [R]. The more you steer and the further past the limit
  you are, the harder it rotates: that is the snap.
- **`spin` depends on the pedals**, the car's **drivetrain** and **engine
  position**, then **per-car values in the car file** (§3) [R].
- **It fires on the throttle and on the brake, almost every car.** Every
  one of the 540 cars has a brake spin (0.17 to 1.0); all but 9 FWD cars
  have a throttle spin (0.1 to 0.86). Only **coasting** (neither pedal
  above 0.1) gives no kick [R] (§4).
- **No kick = the car slides wide.** The physics has one body and no
  front/rear grip split ([ai-phase-b.md](ai-phase-b.md) §1.2). Past the
  limit, the car only loses sideways grip and keeps its turn rate. Without
  the kick it slides outward while pointing where it's steered. That's
  the closest thing to understeer this physics has [I].
- **The direction of the kick** (into the turn) is inferred from EA's
  values: FWD cars get 1.0 on the brake and 0 on the throttle, front-engined
  RWD cars 0.8 on the throttle (power oversteer). The sign conventions of the turn rate and sideways
  speed aren't traced [I].
- **Levers:** kill the kick (1 instruction), cap it (1 instruction), brake
  only (a few instructions), car files only (no lib change), or real
  understeer (new code). See §6. Patch sites are free.

## 1. The lateral step (0xc2b810)

Called from the per-car physics (0xc29310) for every car, AI included
([ai-phase-b.md](ai-phase-b.md) §1.2). `body` = `x2`, the car's physics
body; `car` = `x0`.

| Step | Site | What [R] |
|---|---|---|
| steer | 0xc2b844..0xc2b86c | `s9 = abs(body+0x180) / 2000`, or 0 when `car+0x441` is set. `body+0x180` = 2 × steering (`car+0xa20`, clamped to ±2048 by `[0x1f81e50]`, written at 0x158ee64), so `s9` is 0..about 2 |
| grip | 0xc2b870 | `grip = 0xc2a2f8(...)` → `body+0x168` (car grip + downforce, [ai-pace.md](ai-pace.md) §7) |
| sideways speed | 0xc2b874..0xc2b8b0 | `(vel · right) / 16384` → `body+0x16c` (`body+0x100/+0x104` velocity, `+0x178/+0x17c` the car's right axis) |
| excess | 0xc2b8b4..0xc2b8c8 | `abs(sideways) − grip` → `body+0x170`; grip multiplier 1.0 → `body+0x164` |
| past the limit | 0xc2b8c0 | `excess > 500` (`[0x1f6fcb0]` → 500.0 at 0x52f910, shared with the AI's slide lift, [ai-pace.md](ai-pace.md) §8.1) |
| spin pick | 0xc2b8d4..0xc2b904 | `0xc2a5fc(car, throttle > 0.1, brake > 0.1, &spin, &gripMul)` (`car+0x7f0` / `+0x7f4`) |
| grip loss | 0xc2b90c | `grip ×= gripMul`; `body+0x164 = gripMul` |
| **yaw kick** | 0xc2b910..0xc2b978 | if `s9 × spin > 0`: `k = min(2 × s9 × spin × (excess − 500), 1800)`; `body+0x134 −= k` if sideways > 0, else `+= k` |
| sideways grip | 0xc2b97c..0xc2ba24 | velocity −= right × sign × min(abs(sideways), grip): grip cancels up to `grip` of the slide per step |

`body+0x134` is the car's turn rate: the OMP dead reckoning advances the
heading by it ("0 on straights, ±2800 in corners",
[omp-netcode.md](omp-netcode.md) §3.3). So one step's kick (up to 1800)
is of the same size as a whole cornering turn rate [R/I].

A debug-only path in the same function: when the tweak byte `0x1f9b542`
(tweak id 0x2c2, registered at 0x14e57a4) is set and `s9 > 20/100` with
no brake, the sideways grip is × 30/100 (tweaks 0x2c3 = 20, 0x2c4 = 30).
The byte is in `.bss` and only the Tweakables menu sets it, so it's off in
normal play [R/I].

`car+0x441` (read at 0xc2b848, 0xc313d4, 0xc314b8, 0x115da0c) turns the
kick off. What sets it isn't traced.

## 2. The spin table (0xc2a5fc)

Defaults: spin 0, grip multiplier 1.0. `drive` = `CarDesc+0x6ac` (perf
vslot +0x20, 0x12f4e18), `engine` = `CarDesc+0x6a8` (vslot +0x28,
0x12f4e24). Both are set in `CarDesc::load` from strings in the car file
(0xc665c4..0xc66880) [R]:

- drive: `FWD` 0, `RWD` 1, `RLY` 2, `AWD` 3, else 4;
- engine: `R` 0, `F` 1, `M` 2, `FM` 3, else 4.

| drive | engine | throttle > 0.1 | brake > 0.1 (no throttle) |
|---|---|---|---|
| RWD | F | spin 0.8, grip × 0.85 | spin 0.4 |
| RWD | R, M, FM | spin 0.4, grip × 0.95 | spin 0.8 |
| FWD | F | spin 0, grip × 0.95 | spin 1.0 |
| FWD | other | - | - |
| RLY | any | spin 0.8, grip × 0.8 (vslot +0x30, 0x12f4e30) | spin 0.75 |
| AWD | any | spin 0.4, grip × 0.95 | spin 0.8 |

Then the **per-car overrides** (0xc2a714..0xc2a7a0), each used only when
it isn't negative (sign bit clear, so 0.0 counts):

- `CarDesc+0x608` (vslot +0x58, 0x12f4e7c): spin when throttle > 0.1;
- `CarDesc+0x60c` (vslot +0x60, 0x12f4e88): spin when brake > 0.1 (written
  after the throttle one, so it wins when both pedals are down);
- `CarDesc+0x610` (vslot +0x68, 0x12f4e94): grip multiplier, whatever the
  pedals.

(Vtable slots count from the vtable pointer, 0x1ecb060 for
`LegacyCarPerformance` and 0x1ecb9a0 for `Power2CarPerformance`; both
point slots +0x20..+0x68 at the same getters.)

Before that, 0xd1b35c / 0xd1b398 replace the three values with EA's
**`PHYSICS_OVERRIDE` job feat** globals (`oversteer` = two values →
`0x1f9c49c` / `0x1f9c4a0`, `sideforce` → `0x1f9c4a4`; parser 0xd1acd4,
`PhysicsOverrideFeat.cpp`) when they aren't 0. Legacy and Power2 cars
share these vtable slots [R]. In the game data only nine Race Day jobs in
`jobs.bin` use `oversteer` and seven use `sideforce`; no event in
`events.dat` or `championships.bin` does [R]. So in normal races the car
file decides.

## 3. Where the values are in the car file

`CarDesc::load` (0xc64584) reads, after the PR floats that follow the
`CAR_MANUFACTURER_` and `CAR_NAME_` strings (`tools/rr3_legal_stats.py`
`car_desc`):

```
f32 +0x64c, +0x650 (PR)   u32 +0x654, +0x658   u32 x4 -> bools +0x325 +0x326 +0x380 +0x381
u32 -> bool +0x324        str +0x90, str +0xa8
f32 +0x5f8, +0x5fc, +0x600            (0.0, 1.0, 1.0 in all 540 cars)
f32 +0x604  (vslot +0x50, not traced; 0.0 on 456 cars, 0.86..1.0 on 84)
f32 +0x608  spin, throttle            f32 +0x60c  spin, brake
f32 +0x610  grip multiplier
u32 -> bool +0x327, u32 +0x668, u32 -> bool +0x66c
u32 -> bool +0x614 (downforce flag), f32 +0x618 .. (ai-pace.md §11.1)
```

The drive string (`RWD`) comes right after the six stat floats; the engine
string is the one after the aspiration string (`Nat`) just before the
gearbox block (read order in [hidden-cars.md](hidden-cars.md)).

Z4 GT3 (101): RWD, F, `+0x608` = `+0x60c` = `+0x610` = −1, so the table
applies: spin 0.8 and grip × 0.85 on the throttle, spin 0.4 on the brake.
2019 F1 R.S. 19 (353): RWD, M, file values 0.85 / 0.9 / 0.69: spin 0.85 on
the throttle, 0.9 on the brake, grip × 0.69 past the limit (× 0.66 on the
throttle).

## 4. Census of the 540 cars

Per-car table: [snap-oversteer-cars.csv](snap-oversteer-cars.csv) (table
values, file values, the result for each pedal).

- Layouts: RWD/M 234, RWD/F 150, AWD/M 54, RWD/R 39, AWD/F 21, RWD/FM 21,
  FWD/F 11, AWD/R 3, RLY/F 3, AWD/FM 3, FWD/FM 1.
- **Throttle spin:** 0.4 on 217 cars, 0.8 on 132, 0.85 on 68, 0.62 on 44,
  0.26 on 11, the rest 0.1 to 0.86. **0 on 9 cars only** (FWD hatchbacks:
  Cobalt SS, Focus RS, Veloster, Clio Cup, Megane Trophy R, Integra Type-R,
  Civic Type-R, Golf GTI, Focus ST).
- **Brake spin:** never 0. 0.8 on 217 cars, 0.4 on 129, 0.9 on 63, 0.7 on
  46, 1.0 on 9 (the FWD cars), the rest 0.17 to 0.87.
- 190 cars (151 `Race`, 27 `Supercar`, 12 `Prod`; ids 85..609) set their
  own spins in the file; the rest use the table.
- **Grip multiplier** from the file on 198 cars (0.65 to 1.0; 0.69 on 63,
  the F1 cars among them), applied past the limit whatever the pedals.

## 5. Who it affects

- **Every car on every pedal input**: the player's and the AI's cars share
  this code. The AI brakes with the brake at 1 and plans its braking at the
  limit ([ai-pace.md](ai-pace.md) §7), so it can get the same kick. Any
  change moves the AI's pace and stability [I].
- **Records:** a changed physics makes Time Trial, WTT and OMP times from
  before and after not comparable, and mixed builds aren't fair in OMP.
- **Assists:** traction control cuts the throttle above 0.59 m/s sideways
  ([ai-phase-b.md](ai-phase-b.md) §1.3); it has no effect on the brake
  path.

## 6. Levers

| # | Change | Site | Size | Effect [I] |
|---|---|---|---|---|
| 1 | Kill the kick | 0xc2b910 `fmul s1, s9, s11` → `fmov s1, wzr` | 4 bytes | no rotation past the limit on any car; the car slides wide |
| 2 | Cap the kick | 0xc2b948 `mov w9, #0x44e10000` (1800.0) → a smaller float, e.g. `#0x43960000` (300.0) | 4 bytes | softer snap; value to tune in game |
| 3 | Brake only | 0xc2a5fc: brake spin forced to 0 after the overrides (e.g. a store of 0 at 0xc2a78c..0xc2a7a4 when brake > 0.1) | a few instructions | no snap on corner entry; keeps power oversteer on the exit |
| 4 | Car files | `+0x608` / `+0x60c` = 0.0 in each car file (0.0 counts as set, §2) | game data | no lib change; per-car and per-pedal tuning; every phone needs the files |
| 5 | Real understeer | new code at 0xc2b93c: under braking, pull `body+0x134` toward 0 (never past it) | cave code | the car pushes instead of only sliding |

`rr3_patch_sites.py find` (2026-12-10): 0xc2a2f8..0xc2ba54 and
0x12f4e18..0x12f4ea0 are free.

## 7. Open questions

1. The sign of the kick (§1) and the units of the 500 threshold. One
   in-game test with lever 1 or 2 settles the sign.
2. What sets `car+0x441`.
3. `CarDesc+0x604` (vslot +0x50) and `+0x5f8..+0x600`: readers not traced.
4. The body step's own turn-rate damping (0x1582d7c moves `body+0x134`
   toward 0 behind a flag): how long a kick lasts.

## 8. Reproduce

```bash
zcat game/develified-libRealRacing3.so.gz > lib.so
python3 tools/rr3_nct.py game/vehicles/data/101_2010_bmw_z4_gt3.bin.nct z4.bin
python3 tools/rr3_nct.py game/data/jobs.bin.nct jobs.bin
```

Disassemble 0xc2b810..0xc2ba54, 0xc2a5fc..0xc2a874 and 0x12f4e18..0x12f4ea0
with capstone (ARM64; `.text` file offsets equal addresses). The census reads each car file
like `rr3_legal_stats.car_desc` up to the engine string, then from the PR
floats forward as in §3.
