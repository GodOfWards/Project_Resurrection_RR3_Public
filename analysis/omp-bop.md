# Per-car Balance of Performance in OMP races (research, 2026-12-07, #1491)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), static analysis
with capstone. Nothing here is tested in game. **[R]** = read in the code,
**[I]** = inferred (not followed to the end). No patch tool and no build.

## Short answer

Yes, and the game already has the mechanism. Every car's stats object
(`CarPerformance`, the object at `car+0x2d8`) keeps a **list of
`PerformanceModifier`s** (EA's `power/PerformanceModifier.cpp`), and every
recompute applies them to the four stats the physics is tuned from: **top
speed, 0-60, braking distance, grip**. EA uses this list for the
`OpponentTopSpeedModifier` / `…GripModifier` event keys (AI only) and the
`STATS_OVERRIDE` job feat (player car). A BoP is one more modifier on that
list, added only while an OMP match is in progress, with values per car
id.

- **Hook:** one site, either the entry of `Car::setPerformance` 0xc2816c
  (every race car: player, AI, remote) or the player-car site 0xb09be8 in
  level loading. Both are free in `tables/lib-patch-sites.csv`. See §5.
- **Values:** a modifier of type 4 scales each stat by `1 + v/100`, so
  "−1.5 % top speed, +2 % 0-60" is four numbers per car.
- **Physics:** the four stats feed the gearbox (stretched to the top speed
  stat), the drive force (top speed and 0-60), braking (top speed and
  braking distance) and grip ([car-physics-data.md](car-physics-data.md)).
  The modifier changes the stats object itself, so every reader sees it
  [R]. Mass is not in the modifier (§6).
- **PR in menus is untouched:** PR comes from the upgrade fraction, not
  the stats ([car-pr.md](car-pr.md)) [R].
- **MP:** each phone simulates only its own car [I], so each phone needs
  the BoP for its own car. Every phone must use the same values: same lib
  table, or the same server file (§7).

## 1. The stats object and its modifiers

`CarPerformance` (base ctor 0x12f4a68; factory 0x12f443c picks the
subclass from `desc+0x70`): Legacy (vtable 0x1ecb050), Power2 (0x1ecb990),
and a fixed-percent kind for AI (0x12f462c, vptr GOT 0x1f79170) [R].

| Offset | Holds |
|---|---|
| `+0x498..+0x4a4` | stock stats from the desc: top speed (mph), 0-60 (s), braking (ft), grip (g) (init 0x12f4b8c) |
| `+0x4a8` | the car's desc (`[desc+0]` = car id, as 0xc5c558 compares) |
| `+0x4b0` | one modifier (20 bytes), set with 0x12f4c68 (copies it, then recomputes) |
| Legacy `+0x538/+0x540`, Power2 `+0x4f8/+0x500` | **the modifier list** (vector of 20-byte modifiers) |
| `+0x4c4..+0x4d0` | **current stats**, what everyone reads (getters 0x12f4df4, 0x12f4dfc, 0x12f4d4c, 0x12f4d44; int top speed 0x12f4de8) |

**Add a modifier:** vtable slot +0x70 (Legacy 0x12fc708, Power2
0x130ab88) pushes it onto the list and recomputes [R].

**Recompute:** vtable slot +0xe0 (Legacy 0x12fc5b0, Power2 0x130dbc4)
starts from the stock stats plus upgrades, runs each modifier through
0x1309aa8, and writes `+0x4c4..+0x4d0` [R]. The list is applied last,
after the upgrade and the `+0x4b0` modifier.

**PerformanceModifier** = `{u32 type; f32 top_speed, accel, braking, grip}`
(clear 0x1309a90). Apply 0x1309aa8 switches on the type (jump table
0x51ae3d) [R]:

| type | effect on each stat `s` (desc stock `s0`, desc max `s1`) |
|---|---|
| 0 | none (logs "Calculation type was not set" when a value is not 0) |
| 1 | `s += v × (s1 − s0)` (share of the upgrade range) |
| 2 | `s += s0 × v / 100` (percent of stock; the Opponent…Modifier keys) |
| 3 | `s += v` (absolute; `STATS_OVERRIDE`, `RuleSet_Degradation`) |
| 4 | `s ×= 1 + v / 100` (percent of the current value) |

For a BoP, type 4 is the natural one. Signs: top speed and grip, higher
is faster. For 0-60 and braking, a **positive** value is a **slower** car
(longer time, longer distance).

## 2. Who adds modifiers today (EA's own users)

- **Opponent modifiers** (0xb0a740..0xb0a9d4, opponent set-up 0xb0a584):
  event keys `OpponentTopSpeedModifier`, `…AccelerationModifier`,
  `…StoppingPowerModifier`, `…GripModifier`, type 2, AI cars only
  ([race-selector-car-pool.md](race-selector-car-pool.md) §10.5;
  `tables/fuel-events.csv` has events using them).
- **`STATS_OVERRIDE` feat** (`FeatSystem/…/StatsOverrideFeat.cpp`, name
  `JobFeats_STATS_OVERRIDE`, feat id 0xc7). Its parser 0xd2e980 reads
  `topspeed`, `acceleration`, `braking`, `grip` into four globals
  (0x1f9c4e0..0x1f9c4ec). In level loading, 0xd2ebdc turns them into a
  type 3 modifier when the current job has feat 0xc7 (0xd29498), and
  0xb09bfc adds it to the player's car [R]. One set of values for the
  whole game, not per car. UI readers 0xd2ec8c, 0xd2ed30, 0xd2ee30,
  0xd2ef30 (from 0xde4b1c..0xde4b44) show the overridden stats [R].
- **`PHYSICS_OVERRIDE` feat** (`PhysicsOverrideFeat.cpp`, parser around
  0xd1ad00): `oversteer`, `sideforce`, `downforce`, into globals at page
  0x1f70000. Handling, not the four stats. Not traced further.
- **Car-level runtime modifiers** (not on the stats object): the car's
  stats view `car+0x298` (getter 0x12f9c78) applies two more modifiers
  when `car+0x2ac` is set: `car+0x2b0` (from 0x1573600, type 2, desc
  `+0x62c..`) and `car+0x2c4` (copied from `car+0xa7c`, which
  `RuleSet_Degradation` 0x100e3bc writes, type 3) [R]. Only some readers
  go through this view. The gearbox (0x10b348c) and the drive force
  (0xc289b0) read the stats object directly [R], so this layer is **not**
  a good BoP site.

## 3. How the race cars get their stats (level loading)

Level loading 0xb05810 [R]:

1. 0xb05b84 → opponent set-up 0xb0a584 (AI; Opponent…Modifier added
   here).
2. 0xb0665c → race-car set-up 0xb091d4, per slot: the player's own car
   gets `0x12f5170(garage car+0x190, garage car)` = stock plus its
   upgrades (this is where `rr3_omp.py` stock's 0x1311b30 runs), then the
   feat modifier (0xb09be8 / 0xb09bfc). Every other slot gets
   `0x12f443c(desc)` (stock) or `0x12f462c(desc, pct)`. Then
   `Car::setPerformance` 0xc2816c(car, stats) at 0xb09b40 [R].
3. 0xb08258 → 0x10aec88 → gearbox init 0x10b348c, which reads the top
   speed from `car+0x2d8` [R]. It runs after step 2 [I, from the call
   order in 0xb05810], so a modifier added in step 2 reaches the gearing.

Physics init 0xc2e4f8 (mass, inertia) runs before `setPerformance`
(0xb098a8) [R].

`Car::setPerformance` 0xc2816c: stores the new object at `car+0x2d8`,
frees the old one, re-binds the view `car+0x298` (0x12f9a90, 0x12f9b40).
13 callers: 0xb09b40, 0xb0b1d0 (opponents), 0xb291b8, 0xb2a354, 0xbda378,
0xd61724, 0xfec0ec (AI bench mode), 0xffdf64, 0xffee14, 0x102d298,
0x103b270, 0x14d8fbc, 0x14d91b4 [R]. Two places write `car+0x2d8` without
it: car load 0xc2f1f4 (a stock object that set-up then replaces) and
0xc28e98 (wraps the player car's object in `DebugCarPerformance`, debug
only) [R].

## 4. Q4: what each phone simulates

- Remote cars are marked network-controlled (`SetNetworkControlled`,
  `car+0x6cc`). Their positions come from the relay (msg 12 samples at
  `car+0x38`), they skip every car-to-car check
  ([online-multiplayer.md](online-multiplayer.md) "Remote cars never
  collide"), and on this phone they get **stock** stats from their desc
  (0xb091d4, not the local garage car) [R].
- So each phone drives only its own car's physics. Remote cars follow the
  samples [I: the sample reader was not found, see "Remote cars and the
  AI Skill override"].
- **Consequence:** a BoP only has to change the local car on each phone.
  Each phone shows the others where their own phones put them, so a BoP'd
  car looks right everywhere, **if every phone has the patch and the same
  values**. A phone without it races un-BoP'd. The server's build-label
  allowlist can keep old builds out of OMP.

## 5. Candidate hook sites

All free (`tools/rr3_patch_sites.py find`, 2026-12-07): 0xb09bdc..0xb09c00,
0xb0a740..0xb0aa60, 0xd2ebdc..0xd2ec8c, 0x1309aa8..0x1309d30,
0x12fc708..0x12fc848, 0x130ab88..0x130acc8, 0xc2816c..0xc281c0. The AI
bench writes 0xb09b14 (the branch just before 0xb09bdc), not these.

**A. 0xb09be8 `bl 0xd2ebdc` → `bl cave` (player car only).** The cave
calls 0xd2ebdc, then, if the OMP state is 3..8 and the car id
(`[[x24+0x4a8]]`, x24 = the new stats object) is in the table, overwrites
the out-modifier with `{4, ts, acc, brk, grip}`. 0xb09bfc then adds it as
usual. One word in place. The `STATS_OVERRIDE` feat is lost in that race,
which only matters if a job feat 0xc7 is ever active in OMP (none known).
Doesn't reach the bench's AI cars (they come from 0xb0a584).

**B. Entry of `Car::setPerformance` 0xc2816c (every race car).**
`stp x29,x30,[sp,#-0x20]!` → `b cave`. The cave reads `stats = [x1]`,
looks up `[[stats+0x4a8]]` and, when gated on, calls vslot +0x70
(`[[stats]+0x70]`) with the modifier, then runs the moved `stp` and goes
back to 0xc28170. Covers the local car, AI and remote cars (harmless:
remote cars follow samples), and the AI bench's pool cars (0xb0b1d0,
0xfec0ec), so one table serves OMP **and** the bench (Q6), gated on "OMP
state 3..8 **or** bench flag". Also reaches 0x14d8fbc / 0x14d91b4
(showroom-type paths, [I]) only while the gate is on.

Recommended: **B**, because the bench is the way to test values before
they go online, and B needs no second site for it.

Gate: the OMP state check is the one `rr3_omp.py` stock v2 uses
(`[[GOT 0x1f6dac0]]+0x4cc` in 3..8), which already runs at this point of
level loading (stock is confirmed in game). Scope §8.

Caves (`rr3_patch_sites.py caves`, 2026-12-07): 0xfedf4c (752 bytes
free), 0x9876c4 (324), 0x11517a4 (208). Code for B is about 30–40
instructions. A table in the lib is 20 bytes per car (id plus four
floats); 30 cars ≈ 600 bytes.

## 6. Other levers (not proposed now)

- **Mass:** `physics+0xedc` = `desc+0x5dc` × 0.45359, set by physics init
  0xc2e4f8 before `setPerformance`. A weight BoP needs its own site
  there. It also changes inertia (0x1582ce0).
- **Handling:** the `PHYSICS_OVERRIDE` globals (oversteer, sideforce,
  downforce) are game-wide, not per car. Not traced.
- **Gearbox overrides** (`car.gearbox.nct`) are per car but in game data,
  so they apply everywhere, not only in OMP.

## 7. Q3: where the values come from

1. **Table in the lib cave** (simplest). Every value change is a new
   build, which is slow for tuning.
2. **`onlinemp.dat` settings block** (asset update, same file on every
   phone). The loader 0xf73070 reads key/u32 pairs and compares each key
   with its 24 known names. An unknown key appears to be skipped [I]. A
   key such as `bop_<carid>` with four packed signed bytes (tenths of a
   percent) would carry the values, but the lib would need a second hook
   in that loader to keep them, plus writable space for the table. That
   is more design work: no data cave is in `lib-code-caves.csv` yet.
3. **Per match from our servers** (StartMatch reply or MP lobby). The
   most flexible option, but it needs new protocol parsing. Not
   recommended for a first version.

Suggested path: 1 for the first bench tests, then 2 once values settle.
Tom decides.

## 8. Q2 and Q7: scope and side effects

- **Only during the race:** the modifier lives on the race car's stats
  object, which is freed with the race. Garage, save and menus are never
  written [R].
- **PR:** the PR shown in OMP car select and menus comes from the upgrade
  fraction (0xca4400 → 0xca79a8 slot +0x80) [R]. It doesn't change.
- **Stat bars:** the bars read the global record from 0x1311b30, not the
  race object, so they don't change [I].
- **FinishedMatch:** the four "car stats" floats and `m+0x88`
  (`0.4 × (…)`, the PR formula) are read from the race car's stats at
  0xf14ce0..0xf14f20 ([online-multiplayer.md](online-multiplayer.md)
  "OMP lap times"), so **BoP'd stats are reported** [R]. Our CC server
  doesn't rate on them [I]. Ratings use places.
- **WTT/TTC:** if the gate also took the competition LTS (as stock v2
  does), Time Trial uploads (10451) would send BoP'd stats. The CC
  server's hold **t8** (stats better than trusted members' for that
  car) would then hold any result from a car the BoP makes faster
  (`rr3_cc_server.py` docstring). Keep BoP to **OMP only** unless the
  server learns the BoP table.
- **Lap records and leaderboards:** OMP lap times stay OMP-only (#523).
  A BoP changes what a car does in OMP, not its TT times.

## 9. Q5: iOS

The same C++ is in the iOS executable, and `ios/tools/rr3_ios_omp.py`
already has a `stock` twin (v1.1, untested on an iPhone). A BoP for i15+
iPhones would be an executable patch of the same function, found in the
i09 binary. The values can come from the same source, if that source is
data (`onlinemp.dat`) rather than a lib table. Data alone (no executable
patch) can't do it: the only data-driven modifiers are the Opponent… keys
(AI only) and the feats (job system, not OMP).

## 10. Q6: testing with the AI bench

The bench (`rr3_ai_bench.py` v5) races AI copies built by opponent set-up
0xb0a584 → `setPerformance` 0xb0b1d0 [R]. With site B gated on the bench
flag as well, the pool cars get the same BoP, and a value can be measured
on the box before it goes online. With site A, the bench needs its own
site in 0xb0a740..0xb0a9d4 (EA's Opponent…Modifier call already adds a
modifier there).

The AI drives from the same stats, so a BoP'd car's AI lap shows the BoP
[I]. How the AI's line and speed targets use the stats was not traced.

## 11. Untested assumptions

1. Remote cars in OMP are not simulated from their stats; they follow
   relay samples (§4).
2. Gearbox init runs after `setPerformance` in level loading, so the
   gearing follows a BoP'd top speed (§3).
3. A type 4 modifier on top speed changes the car's real top speed on
   track. The gearbox stretches to the stat, but drag and the speed cap
   were not traced. The same holds for grip: the main tyre model's grip
   source is still open ([car-physics-data.md](car-physics-data.md) §6).
4. The OMP state is 3..8 when level loading calls `setPerformance`
   (it is for 0x1311b30 in the same pass, confirmed by stock).
5. Unknown `onlinemp.dat` setting keys are skipped (§7 option 2).
6. Stat bars in OMP car select don't show the BoP (§8).

## 12. Open questions for Tom

1. Site A (player car only) or B (every race car, covers the bench)?
2. Values from a lib table first, or straight to `onlinemp.dat`?
3. Four stats only, or also mass (a second site, §6)?
4. OMP only, or also WTT/TTC (needs a CC server change for hold t8)?
5. One value set per car id, or per car per group (the same car in two
   groups with different BoP)?

## Reproduce

```bash
zcat game/develified-libRealRacing3.so.gz > lib.so
```

Disassemble with capstone (ARM64; `.text` file offsets equal addresses).
Vtables are R_AARCH64_RELATIVE relocations in `.rela.dyn` (an object's
vptr is vtable + 0x10). Typeinfo names: `19RuleSet_Degradation`,
`19DebugCarPerformance`, `14CarPerformance`. Strings: `PerformanceModifier.cpp:54`
(0x421750), `STATS_OVERRIDE parameter of (%s) is invalid` (0x4063f6),
`topspeed` 0x3e5b88, `acceleration` 0x438afd, `braking` 0x41f053, `grip`
0x416c0e, `OpponentTopSpeedModifier` (referenced at 0xb0a7fc).
