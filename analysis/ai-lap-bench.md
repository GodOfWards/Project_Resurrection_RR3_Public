# AI lap-time bench: EA's AiPerformanceMeasuringMode (research, 2026-12-03)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1435 (follows #1433). Tom, 2026-12-03: a test-only build where a
Race Selector Cup race runs 42 AI copies of the selected car, 3 laps, no
contact, no upgrades, with every car's lap times logged.

**Method:** static analysis of the develified lib (`libRealRacing3.so`
md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) with capstone, xrefs from
adrp/add pairs and `R_AARCH64_RELATIVE` relocations. **Nothing here is
tested in game.** "Inferred" marks a reading not followed to the end.

## Short answer

- **EA left an AI benchmark mode in the lib:** `AiPerformanceMeasuringMode`
  (typeinfo 0x1ea3288, vtable 0x1ea30a8, constructor 0xfeb4a4, 0x250
  bytes). When its flag is set, **every race** is built as this mode
  instead of its own (`game_DoSetupGameMode` 0xb088fc, before the mode
  switch). It makes **all cars AI-driven, the player's included**, gives
  them one AI skill, and appends **every car's lap times** to
  `laptimes.csv`.
- **Its first profile, `Benchmark100`, is what Tom described:** AI skill
  100 for every car (min = max = 100). EA ran it over 43 cars (`0x2b`).
- **AI lap times very likely follow the car's stats.** EA built this mode
  to time AI laps, with eight `GripTest100_*` profiles that change one
  per-car value (`car+0x888`) from −5 to +5. That only makes sense if AI
  pace answers to the car. This is evidence, not proof: the in-game test
  shows it (43 identical cars should finish close together).
- **What stands in the way** (each a patch): the flag is never set in the
  lib; when set, a menu hook also starts career events on its own; cars
  are set to **100 % upgraded**; the CSV path is relative (no writable
  folder on Android); car contact is not switched off. §4 lists them.

## 1. How the mode is switched on

| Address | What |
|---|---|
| 0xfeb2b8 | getter of a static at 0x1fa0530 (guard 0x1fa0528, init: byte +0 = 0, +4 = 0, +8 = −1) |
| 0xfeb314 | returns byte `[0x1fa0530]`: **the flag** |
| 0xb0896c..0xb08990 | in `game_DoSetupGameMode`: flag set → `new` 0x250, constructor 0xfeb4a4, stored at `game+0x11bb0+0x1d8`; the normal mode switch is skipped |
| 0x14c10b8..0x14c10c8 | in 0x14c0338 (front end, inferred: a menu update): flag set → 0xfeb31c |
| 0xfeb31c | **career stepper**: walks series (`[game+0x10da8]`, 0xc772e4 count, 0xc772ec get) and their events; on the 60th type-2 event starts it (0x14a55f8, 0x13b6000); at the end prints "finished testing" and stops the app |

No code writes the flag (only 0xfeb2dc reads its address; no GOT
entry). EA must have set it in internal builds.

## 2. What the mode does

### 2.1 Profiles (constructor, 0xfeb5b4)

A vector of 0x38-byte profiles at `mode+0x1c0..+0x1c8`, current one at
`+0x1d8`:

| +0 type | +8 name (string) | +0x20 skill min | +0x24 skill max | +0x28, +0x2c, +0x30 | +0x34 |
|---|---|---|---|---|---|
| 1 | `Benchmark100` | 100 | 100 | 0, 0, 0.0 | 0 |
| 0 | `GripTest100_m5`, `_1`, `_2`, `_2pt5`, `_3`, `_3pt5`, `_4`, `_5` | 100 | 100 | (not read) | a float per test, to `car+0x888` |

When a race ends (0xfec2cc) the next profile is taken and the race runs
again; after the last one, 0x10b3d44 (inferred: leave the race).

### 2.2 Race start (0xfebe60, vtable slot)

For each of the 43 car slots (`[game+0x5508]`, stride 0xaa0) that holds a
car:
1. `0x12f462c(cardesc, 100.0)` builds a stats object at **100 %
   upgrades** (0x1309918: each stat = stock + (max − stock) × value / 100,
   e.g. top speed `+0x330` / `+0x348`) and `0xc2816c(car, stats)` applies
   it.
2. AI skill `car+0x73c` and `car+0x740` = min + (max − min) × (42 − i) /
   42: all 100 for both profile types.
3. `0x1185a24(car+0x854, +0x28, +0x2c, +0x30)`, `car+0x888` = `+0x34`.
4. `0xc2d734(car, 0)`, `0xc2d804(car, 0)` (not player-controlled:
   `car+0x45b` = 0, the "Player AI" switch's path, `debug-menu.md`) and
   `SetDriving(car, 1)` (0xc2d77c).

It also makes a 43-car timing object (0x1017f38, 0xc0 bytes, at
`mode+0x178`).

### 2.3 Lap times (0xfec330, per frame while `+0x1b8` = 1)

For each car whose lap count went up: `0xfec1b4(mode, lap, car index,
lap ms)` with the lap time from the timing object (0x101691c(i), vfunc
+0x20). 0xfec1b4 does `fopen("laptimes.csv", "a")` and writes

    "%d, %s, %d, %d, %d\n"  = event id, profile name, lap, [car + 0xa90], lap ms

(`car + 0xa90`: not identified; inferred a per-car id or grid number).
Also `aiperformancepos.csv` (`"%s, %d, %d, %d, %d,\n"`) and
`performancenodebynode.csv`: positions along the track, not traced.

**The path is relative.** An Android app's working directory is `/`,
so `fopen` fails (inferred), and `fwrite` is then called with NULL:
likely a crash.

## 3. The other questions of #1435

- **Q1 grid:** the mode handles up to 43 cars. Race Selector already
  gives the AI the player's car (Tom). Grid spots: 43 only on
  `daytona-roadcourse`, `daytona-motogp`, `daytona-speedway`,
  `indianapolis-speedway`, `richmond-circuit`; 22 on most road courses
  ([../tables/track-grid-spots.csv](../tables/track-grid-spots.csv)).
  **Daytona Road Course is a road course with 43 spots**: the first
  test track.
- **Q4 upgrades:** the mode itself sets 100 % (2.2 step 1). One value to
  change: `mov w25, #0x42c80000` (100.0) at **0xfec034** → 0.0 gives
  stock stats.
- **Q3 contact:** `SetCollisionMode(car, mode)` 0xc280e4: modes 3–7
  clear `car+0x6da`, and the pair loop 0xb157e0 skips such a car
  ([omp-contact.md](omp-contact.md)). Whether an offline race resets the
  mode later is not checked, so the safer patch is in the pair loop:
  skip every pair while the flag is set.
- **Q5 lap times out:** the mode already writes them; only the path
  needs changing (to `files/doc/`, the folder our patches already use for
  `race_selector_times.dat`). For OMP later: MP already gets each
  player's best lap (#638 S1); every lap would need a phone-side upload.
- **Q6 player car:** probably not needed: the loop covers every car slot,
  so the player's car is made AI too and becomes the 43rd sample
  (inferred: the player's car is one of the 43 slots).

## 4. Patch (written: `tools/rr3_ai_bench.py` v1, 2026-12-03)

Doc: [../docs/ai-bench.md](../docs/ai-bench.md) and
[details](../docs/details/ai-bench-details.md). What the outline became:

1. **Switch:** no menu toggle. At 0xb0896c a cave function sets the flag
   on every race setup: 1 when the race mode is not OMP (0x18) and the
   current event is 18130 (every Debug Race Selector race), else 0.
   That is why it is for test builds only.
2. **Career stepper off:** 0x14c10c8 → nop.
3. **Stock:** 0xfec034 → `mov w25, wzr` (0.0).
4. **One profile:** 0xfec638 → `b 0xfec6b4`. The profile-end test never
   passes, so `Benchmark100` runs until the race is left. (0xfec2cc, the
   first idea, has no caller.)
5. **Path:** the four fopen calls → a cave function that opens
   `files/doc/ai_bench_<name>`, and `/dev/null` if that fails.
6. **No contact:** 0xb157e0 → a cave stub that skips the pair loop
   (to 0xb158b0) while the flag is set.

Cave 0xfee444..0xfee514, after `omp-slipstream@v1`.

## 5. Open

- Car field `+0xa90` in the CSV line.
- What 0x10b3d44 does after the last profile; whether a Cup race (not a
  single race) runs one race per round with the mode.
- Whether skill variance (`RuleSet_SkillVariance`, `AISkillVariance`) or
  the unread tweakables `TWEAKABLE_AI_SLOW_DOWN` (id 0x218) and
  `TWEAKABLE_AI_SPEED_LIMIT` (0x21c) apply in this mode. No direct read
  of either value was found (tweakable value = table + 0x78 × id − 0x38).
- AI avoidance (`CarAIAvoidance`) still acts with contact off; 43 cars in
  traffic lose time on lap 1. Use each car's best lap, laps 2–3.
- Hypothesis only: EA may have used `Benchmark100` lap times to set PR.
  Not checked.
