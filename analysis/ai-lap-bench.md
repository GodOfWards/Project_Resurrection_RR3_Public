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

## 5. b64-alpha: the race never starts (2026-12-04), fix written (v2, 2026-12-05)

**Test** (Tom, b64-alpha = b62 + `ai-bench@v1`): Race Selector Cup on
Daytona Road Course. The whole grid loads; no clock, no countdown, no
lights; nothing moves. No crash or error in logcat after the track loads.

**Cause** (static, develified lib):
- `AiPerformanceMeasuringMode` derives from `GameMode`, not from
  `StandardRaceMode_Base`. The countdown and the race start belong to
  `StandardRaceMode`.
- The bench's per-frame slot 45 (`0xfebe60`) does run (`GameMode::Update`
  `0xf15670` calls it every frame). It sets the cars up, sets them to
  driving and sets its own state `+0x1b8` = 1 at `0xfec160..0xfec164`.
- It never runs the start sequence every race mode runs after its
  countdown (StandardRaceMode `0x103ca50..0x103ca84`; also
  `0xffdee0..0xffdef8`, `0x1031534..0x103154c`):
  - `0xf166dc(mode, 4)`: race phase = racing;
  - `0x12ed244(mode, 1, 0)`: Observable notify "race started";
  - `0xf1ac0c(mode)`: GameMode race start (sets `mode+0x104`; race clock).

**Fix: written** as `tools/rr3_ai_bench.py` v2 (`ai-bench@v2`,
2026-12-05): `0xfec160` → `bl` to `bench_start` (`0xfee514`), which sets
`+0x1b8` = 1 and makes the three calls in that order; `0xfec164` → nop.
Details: `docs/details/ai-bench-details.md` §7. Not in a build, not
tested in game.

**Not known** (only an in-game test of v2 shows it): whether anything
else the countdown does first is also needed (e.g.
`0xc0015c(game+0x1f2a0, 1)`), and whether the phase must pass through 2
and 3 first.

## 6. v2 test: crash when the race loads (2026-12-05)

**Seen (Tom, a build with `ai-bench@v2`):** the game crashes while the
race loads. Tombstone: SIGSEGV, null pointer + `0x49c`, GL thread.
Backtrace (lib offsets): `0xf15740` (`GameMode::Update`) → `0xfec160`
(our `bl`) → `0xfee52c` (the v2 stub) → `0xf16874` (in `0xf166dc`, phase
change) → `0xfea57c` (phase object: tell each listener) → **`0xb35ca8`**.

**Why (static):**

- `0xb35c58` is `RuleSet_RaceMetrics`' phase handler (vtable `0x1e4b378`,
  slot 3). For phase 4 it reads `[this+0x20]` → `+0x49c`; `+0x20` is null.
- `GameMode`'s constructor (`0xf168e8`, at `0xf16bf8`) creates that rule
  set for every mode and registers it with the phase object
  (`mode+0x128`, `0xfea208`).
- Its `+0x20` is set only by its init method (`0xb35e24`:
  `+0x20 = 0xf01c60(info, info+0xc)`, a car slot: cars + index × 0xaa0).
  The modes call that init for all their rule sets through `0xfea708(mode
  rule sets, &info)`, with a 0x38-byte info they fill with the setters
  `0xf01c00..0xf01c2c` (`+0` cars, `+8`/`+0xc` two ints, `+0x10`, `+0x18`,
  `+0x20`, `+0x28` (StandardRaceMode: its countdown `+0x250`), `+0x30`).
  18 callers (StandardRaceMode `0x103c5c0`, `0xffd3c8`, `0x102f3f8`, ...),
  **none in the bench mode**.
- So the bench mode never initialises the rule sets. v1 never changed
  phase, so nothing read them; v2's phase 4 does, and the first rule set
  that needs its car crashes.

**What it means:** EA's mode lacks more than the start calls. It was
built for EA's own test flow, and the race set-up every other mode does
(rule-set info and init, countdown) is missing. Each missing piece shows
up only in game, one build at a time.

## 7. Option B: a normal Cup race plus our pieces (research, 2026-12-05)

Tom chose B after the v2 crash: EA's bench mode is dropped. A Race
Selector Cup is built as the game's own mode, and only three pieces are
added. All addresses are in the develified lib.

### 7.1 The Cup is StandardRaceMode

Mode type 2 (Cup) is built by the factory switch at 0xb08994 (table
0x4b7e86) as StandardRaceMode (ctor 0x103d994; also mode 13;
[offline-laps.md](offline-laps.md) §2). Its per-frame slot 45 (0x103c974)
calls the timing update 0x1017364 (at 0x103ca90 and 0x103cb20). That
update is the only caller of the lap-crossing code 0x1016b98 (at
0x1017400). Countdown, rule sets and race start are the game's own, so
none of §5 and §6 applies.

### 7.2 Upgrades of the AI copies

Race set-up 0xb091d4, per car (x23 = index, x26 = car, x27 = game+0x10520,
x20 = game+0x10bb8):

- Car desc: for every mode but 0x17 and 0xc, every car gets
  `[game+0x10bb0]`, the player's car desc (0xb09448). That is why the
  selector grid is copies of the player's car.
- x21 = 0x1547e68(game+0xa50), the player's garage car.
- Stats (0xb09aa8..0xb09bb4):
  - script name `scripts/play_timing.txt` (string 0x42edd4, compared at
    0xb09aec): `0x12f462c(desc, pct)` with pct from 0x1400b40 (timing
    script only, not our case);
  - else, if the garage car's desc (0xca430c) is this car's desc and
    `[game+0x113b0] == -1` (0xb09b0c..0xb09b14), and the byte
    `[game+0x98]` is 0 (0xb09bc8): **`0x12f5170(garage car+0x190, garage
    car)` = base stats plus the garage car's upgrades** (0xb09bd0);
  - otherwise `0x12f443c(desc)`, which builds the desc's **base (stock)
    stats** (0x12f5170 calls it first, then applies the upgrades with
    the stats' vfuncs +0xd0 and +0xd8).
  - Then 0xc2816c(car, stats) at 0xb09b40.

So in a selector Cup every AI copy gets the player's own upgrades, for
every car index. **To make them stock:** while our flag is set, don't take
the branch at 0xb09b14 (`b.eq 0xb09bb8`); fall through to 0xb09b18, which
goes to 0x12f443c. It is 5 MB from the cave, out of `b.cond` range, so:
0xb09b14 → `b stub`; stub: `b.ne 0xb09b18`; flag set → `b 0xb09b18`;
else `b 0xb09bb8`. w8 is dead on both paths (reloaded at 0xb09b24 and
0xb09bb8). The player's car gets stock stats too (it is parked anyway).

### 7.3 Lap logger without state

In 0x1016b98, after a lap is accepted (current lap ≥ 10000 ms at
0x1016ccc), the valid-lap count is raised (0x1016ce4: w22 = old count),
the lap is closed (0x102dc10) and the "lap completed" event 9 is built at
sp+0x10 {car w20, lap index w22, -1, final-lap byte, timer}. Hook
**0x1016d50** (`ldr x0, [x19]`) → `bl bench_lap`:

- on entry x19 = timing, w20 = car index, w22 = lap index (0 = first
  lap), x8 = this car's timer (timer vfunc +0x20 = last lap ms);
- the stub returns with x0 = [x19], as the replaced load; nothing
  caller-saved is live after it (x8, x9 reloaded at 0x1016d64/0x1016d6c);
- flag clear: only the load. Flag set: open
  `files/doc/ai_bench_laptimes.csv` with the cave's bench_fopen (append),
  write one line, fclose (0x1e17cf0). One open per lap (43 × 3 = 129).
- Rejected laps (< 10 s) never reach the hook.

Line (proposed): `car id, car index, lap, lap ms`. The car id comes as in
selector-times@v2+ (in b62): `[[game+0xae8] + 24 × [game+0xcd8]] + 0x40`
(0x153db98; -1 index = none). Track id is optional (selector-times gets it
with 0x991c8c).

### 7.4 What stays and what goes

- Keep bench_setup's test (not OMP, event 18130) and the flag, but return
  0 so the factory builds the normal mode. The flag byte is EA's mode
  static (0x1fa0530); every reader of it (0xfeb314) must be checked, and
  v1's skips of EA's front-end loop kept if any still read it.
- Keep bench_pairs (no contact; it reads the flag).
- Drop: the stepper and profile sites, the fopen sites (EA's mode is
  never built) and v2's bench_start.
- Skill 100: no patch; Tom sets the debug menu's AI Skill to Hard (global
  override 0x1f815f0 = 100), and noplayerai keeps his own car parked.
- Sites and cave space to be checked with `rr3_patch_sites.py find` and
  `caves` in the patch session.

### 7.5 Untested assumptions

- `[game+0x113b0] == -1` in a selector Cup (if not, the copies already
  get stock stats and the 0xb09b14 site does nothing).
- Timer vfunc +0x20 gives the lap just closed by 0x102dc10.
- The race goes on to the AI finishes while the player's car is parked
  (it may wait for the player; Tom then quits after the last AI lap).
- The selector car is the current career car (`+0xcd8`), as
  selector-times assumes.

### 7.6 v3 written (2026-12-05)

`tools/rr3_ai_bench.py` v3 (`ai-bench@v3`): bench_setup answers 0,
0xb09b14 → `stub_stock`, 0x1016d50 → `bench_lap`; EA's mode sites back to
develified; bench_pairs and the stepper nop kept. Found while writing it:

- The flag's only readers are our site 0xb08970 and the front end at
  0x14c10bc (EA's career stepper), so the stepper nop stays.
- Timer vtable 0x1ea76e0: vfunc +0x20 (0x102e4f8) returns `[timer+0x60]`,
  which 0x102dc10 writes when it closes the lap.
- 0x1e181b0 and 0x1e185c0 are `__fwrite_chk` and `__strlen_chk`; v3 uses
  `fwrite` 0x1e17d80 and snprintf's length.

Details: `docs/details/ai-bench-details.md` §3.6–3.7, §8. Emulator test
passes; not in a build, not tested in game.

## 8. v3 test in b64-alpha (2026-12-05)

Lib af06f763, own-key APK 46d158ba (`tables/builds.csv`, b64). Tom: Race
Selector Cup, Ferrari 488 GT3 (car id 321, stock in the garage), Daytona
Road Course, 42 AI cars, 3 laps, AI Skill Hard. He drove car 0 himself,
letting the field go first.

- The race starts, the AI drives, cars pass through each other, and the
  race ends normally with the results screen.
- `ai_bench_laptimes.csv`: 129 lines (43 cars × 3 laps), car id 321 on
  every line. The lap ms match the results screen's best laps exactly
  (96.442, 96.460, 96.567, 96.611, 96.708), so timer vfunc +0x20 is the
  lap just closed (§7.5).
- ADB could not read the file at first: `files/doc` was `2000 2000`
  without the setgid bit ([adb-guide.md](../docs/adb-guide.md) Part 6).

| Lap | AI cars | Fastest | Slowest | Mean | sd |
|---|---|---|---|---|---|
| 1 | 42 | 103.757 | 118.158 | 112.78 | 4.43 |
| 2 | 42 | 96.375 | 100.347 | 98.15 | 1.12 |
| 3 | 42 | 96.442 | 104.429 | 98.52 | 2.28 |

- The AI still reacts to nearby cars with contact off (Tom saw it).
  Cars 1–13 lap 96.4–97.0 s on lap 3; best laps of cars from the back
  half average 98.8 s against 96.7 s for the front half.
- Two runs, top five best laps: 96.442 / 96.460 / 96.567 / 96.611 /
  96.708 and 96.425 / 96.474 / 96.536 / 96.562 / 96.605. The medians are
  96.567 and 96.536 s (0.031 s apart).
- Method: per car, the median best lap (laps 2–3) of the front ~10 AI
  cars.
- Still untested: the stock-stats site (the car was stock), and a race
  with the player's car parked.

## 9. v4 research: AI that ignores other cars (2026-12-05)

Goal: in bench races the AI drives as if alone, so traffic no longer
costs the back of the field about 2 s a lap (§8). Read-only research;
[R] = read in the disassembly, [I] = inferred. Nothing tested in game.

### 9.1 CarAIAvoidance is dead code

- Typeinfo 0x1e54000 (name 0x4c021c), base CarAISubSystem (0x1e53fa0).
- Vtable 0x1e53fc8: slots are `ret`, `ret`, `str wzr, [x3, #0xc]`,
  `ret`, delete. Nothing references the vtable (no GOT entry, relocation
  or adrp), so it is never built. Patching it would change nothing [R].

### 9.2 Where the AI reacts to other cars

- Each car gets one live AI subsystem from factory 0x1008a2c, kept in the
  vector at car+0x738+0xa0 [R]. Two types:
  - **CarAi1pt5** ("new AI"): vtable 0x1e53f68, update 0xbccc5c;
  - **CarAiClassic** (and the H2H, Hunter, NASCAR and drag variants):
    update 0xbd34dc.
- Which type a car gets: 1pt5 when "NewAIOnAllTracks" is on, or when the
  id from 0x991c8c is 100, 103, 104, 122, 130 or 139–143; otherwise
  Classic [R]. That this id is the track is [I]. Both types are gated.
- Per frame: car update 0xc28900 → driver 0xc31550 → 0xbd336c (AI cars
  from 0xc3164c) → subsystem update `blr x8` at 0xbd33b8 [R].
- Output to car+0x7f0: +0 throttle, +4 brake, +0xc steering [I].
- Each AI type has two scans over the 43 cars ([game+0x5510], pair table
  game+0x5520 + self×0x408 + other×0x18) [R]:
  - a follow scan (slow behind the car ahead, "blocked" flag, car to
    follow): 1pt5 0xbcecd0, Classic 0x155c5a0;
  - a side scan (lateral obstacles): 1pt5 0xbcef38, Classic inline
    0x155c470..0x155c53c (runs while car+0x75c is set, always 1).
- Everything the scans fill (obstacle lists, blocked flags, follow
  pointers) is cleared every frame before they run, so skipping them
  leaves no stale state [R].
- The speed planning (0xbd3fe0, 0xbd424c) never reads other cars [R].
- Slipstream/overtake suggestion 0x102c7a4 (both types): moves the AI
  towards another car's slipstream [I: name and tweakables].
  0x102cde8 writes mode 0 (racing line) through 0xbd3cf4 [R].

### 9.3 Proposed v4 sites

Each site is one instruction; x16 is free at all three [R].

| Site | Develified | v4 | Flag set |
|---|---|---|---|
| A 0xbcdb24 (1pt5) | `bl 0xbcecd0` (0x9400046b) | `bl stub_a` | skip both scans: go on at 0xbcdb34 |
| B 0x155c46c (Classic) | `bl 0x155c5a0` (0x9400004d) | `bl stub_b` | skip follow and side scans: go on at 0x155c540 |
| C 0x102c820 (both) | `tbz w0, #0, 0x102cde8` (0x36002e40) | `b stub_c` | take 0x102cde8 (racing line) |

```
stub_a: adrp x16, FLAG; ldrb w16, [x16, :lo12:FLAG]; cbnz w16, 1f
        b 0xbcecd0            // tail call: returns to 0xbcdb28
     1: b 0xbcdb34            // x30 is reloaded from the frame at 0xbcdcfc
stub_b: (same) b 0x155c5a0 / 1: b 0x155c540   // x30 restored at 0x155c580
stub_c: tbz w0, #0, 1f; adrp x16, FLAG; ldrb w16, [x16, :lo12:FLAG]
        cbnz w16, 1f; b 0x102c824
     1: b 0x102cde8
```

- None of the three addresses is in `tables/lib-patch-sites.csv`.
- Cave: the existing ai-bench cave (dead benchmark filler
  0xfedf4c..0xfeeb98) is within `bl` range of all three sites. Use it if
  `rr3_patch_sites.py caves` shows room. Two more dead copies were found
  if needed (nothing references them [R]): 0xbcec24..0xbcecd0 (172 bytes)
  and 0x155c82c..0x155c954 (296 bytes). Neither is in
  `lib-code-caves.csv` yet.
- The AI still keeps away from walls; only other cars are ignored.

### 9.4 Not covered

- **Drafting speed** (physics slipstream, setting "SlipstreamingEnabled",
  string used at 0xf02c38) is not AI behaviour. Tom decided (2026-12-05)
  to gate it too: v4 site D, §11.
- The pair-table builder 0xb16cec..0xb17190 would be one global site, but
  slipstream and other systems share the table. Not proposed.
- No debug switch for avoidance exists. "Follow Slip Stream Suggestions"
  (0x1f98458) is 0. TWEAKABLE_AI_RECALC_OPPONENTS was not traced.

### 9.5 Untested assumptions

- Field meanings (throttle/brake/steer, mode 0 = racing line).
- 0x102c7a4 is the AI slipstream/overtake suggestion.
- With the scans off, AI cars that close up drive into the car ahead
  without slowing. With contact off they pass through, so laps should
  approach the front cars' clean-air times.

## 11. v4 drafting: one gate on "is slipstream on?" (2026-12-05)

Read-only research for v4 site D (Tom approved gating drafting,
2026-12-05). [R] = read in the disassembly, [I] = inferred. Nothing
tested in game.

### 11.1 Where drafting is decided

- GameModeHelper "is slipstream on?" **0xf1c450** [R]: answers 1 when
  the mode's vtable slot +0x68 says yes (base 0xf17050:
  `TWEAKABLE_CAR_SLIPSTREAMING_ALL_MODES`, game+0x6e68; NASCAR and OMP
  have their own, `analysis/omp-nascar-mode.md` §1), or when the mode
  has a rule set named "slipstream" (lookup in mode+0x128, 0xfea4c0).
- Its 10 callers (all `bl`, no other reference found) [R]:

| Caller | Function | What it does with the answer |
|---|---|---|
| 0xc4e7f4 | 0xc4e788, per-car slipstream update (called from the car update at 0xc29018, obj = car+0x2e0) | clears its outputs (+0x1c..+0x33) first, then computes the effect only when on (or obj+0x74 > 0) |
| 0xc4ea68 | 0xc4ea08, physics multiplier (car physics 0xc2aa44, 0xc2b1f8) | off: returns the input unchanged; on: input × (1 + obj+0x28) |
| 0xc4e9c8 | 0xc4e980, "slipstream active for this car" | read by the AI suggestion 0x102c81c (v4 site C's w0) |
| 0xc4e188, 0xc4eb30, 0xc4ec28 | 0xc4e134 (from 0xc4dfd4), 0xc4eae4, 0xc4ebd8 (from the debug render 0x1593868) | effect queries [I] |
| 0xc4edf4 | 0xc4ed90 | game-level, behind tweakable game+0x45a0 [I: audio or camera] |
| 0xf61108, 0x13456dc | OMP, HUD | [I] |
| 0x1593720 | 0x15936b4 | debug render (behind game+0x6df0, then 0xc4dd24) |

- The slipstream functions in 0xc4e… first check the master
  tweakable game+0x6df0 (one before ALL_MODES in the 0x78-byte tweakable
  table; probably `TWEAKABLE_CAR_SLIPSTREAMING`) [R/I], then
  "helper says on, or obj+0x74 > 0" [R].

### 11.2 Site D

- **0xf1c450** `sub sp, sp, #0x40` (0xD10103FF) → `b stub_d`. Flag set:
  `mov w0, wzr; ret` (off). Flag clear: the replaced instruction, then on
  at 0xf1c454. x16 is free at a function entry [R].
- One site covers every car and every caller; the pair-table builder
  (0xb16cec..0xb17190) is not touched.
- `rr3_patch_sites.py find 0xf1c450 0xf1c454`: free.
- With D, site C's w0 (0xc4e980) is already 0 in a bench race (unless
  obj+0x74 > 0, below), so C mostly stays as a second guard [R].

### 11.3 Stale state

- 0xc4e788 clears its outputs (+0x1c effect, +0x20, +0x24, +0x28
  acceleration change, +0x2c, +0x30) every frame before the gate [R],
  so nothing is left over even if the flag changed mid-race. +0x34 (a
  smoothed value) is not cleared, but it is only read inside the "on"
  branch [R]. 0xc4ea08 stores nothing [R].
- The flag is set at race set-up (bench_setup) and doesn't change during
  a race, so with D the effect is never computed in a bench race.

### 11.4 obj+0x74 (car+0x354): the one bypass

- All gates are "helper || obj+0x74 > 0" [R]. car+0x354 is set to 0 at
  car set-up (0xc274d8, 0x1599630) [R].
- Its only other store [R]: 0xbda3a4 in the state machine 0xbd9b1c
  (called from 0xbdbb28 ← 0xbd69f0, inside 0xbd67e8). It writes 1.0 in
  some states when the track is `daytona-speedway` (0x1347c3c). 0xbd67e8
  returns at once unless the debug byte 0x1f984ec is set (.bss, never set
  in normal play: `analysis/tutorial.md`, `analysis/omp-contact.md`) [R].
  So this is a debug/test path [I]; in a bench race car+0x354 stays 0 and
  D covers everything [I].

### 11.5 Untested

- Whether Cup races had drafting on at all before v4 (the tweakables'
  default values were not read). D makes it off either way.
- That no other code reads a cached "slipstream on" from before the race
  (static reading: every caller asks each frame).
- car+0x354 stays 0 in a bench race (§11.4).

## 12. v4 test and first group: GT3 (2026-12-05)

Build: b64-alpha, lib d6f291e2 (ai-bench@v4). Raw files are in
`tables/ai-bench/`, one row per car in `tables/ai-bench-results.csv`,
discussion on #1433.

- **The patch works.** The AI ignores other cars, and the cars pass
  through each other. Run 1 (Acura NSX GT3): laps 2–3 have an sd of
  0.020–0.025 s over 42 cars (v3: about 1.2 s). Front half 96.733 s,
  back half 96.735 s.
- **Ending the race:** with the player's car parked, the race never ends.
  The timing code skips a car once it has done all its laps
  (0x1016bd0), so the file stops at the set lap count.
- **GT3 group** (`PRR_GT3_2018_19`, Daytona Road Course, one run per car):
  - Continental 95.365, 720S 95.592, Huracán 95.999, 911 96.089,
    488 96.430, NSX 96.734, M6 96.836 s.
  - Spread 1.47 s, against a stock PR spread of 0.20.
  - Order roughly by PR; the exception is the Huracán (65.22) ahead of
    the 911 (65.30).
  - BMW M4 GT3 (483, stock PR 66.85, kept out of the group in #1270):
    95.953 s, third, between the 720S and the Huracán. Its PR lead of
    1.45 does not show as pace on this track.
- **Laguna Seca** (same set-up, 21 AI cars: 22 grid spots):
  - Continental 73.131, M4 73.238, 911 73.498, 720S 73.735, Huracán
    73.807, M6 73.823, 488 73.829, NSX 73.850 s; sd 0.013–0.028 s.
  - Group spread 0.72 s (0.98 %), against 1.47 s (1.54 %) at Daytona.
  - The Continental is fastest on both tracks. The M4 is second here
    (third at Daytona). The 720S drops from second to fourth. The last
    four cars are within 0.04 s of each other.
  - So the order depends on the track. A group's balance needs
    several tracks.
- **Silverstone GP** (2026-12-06, 21 AI cars):
  - Continental 103.513, M4 103.802, 911 104.150, 720S 104.312, Huracán
    104.608, 488 104.709, NSX 104.833, M6 104.877 s; sd 0.015–0.025 s.
  - Group spread 1.36 s (1.32 %).
- **Average gap over the three tracks** (% of the fastest lap): Continental
  0.00, M4 0.35, 720S 0.61, 911 0.63, Huracán 0.88, 488 1.08, NSX 1.23,
  M6 1.27. The Continental is fastest on all three. The M4 is second on
  average. The 720S and 911 swap places by track. The order follows
  stock PR within the group except the Huracán (65.22, ahead of three
  cars at 65.20–65.21).
- **v5 pool, `PRR_GT3_2018_22`** (2026-12-06, b64-alpha lib d2b60e0a,
  trim@v15; group 319 321 376 377 483, NSX 320 added for comparison):
  - Daytona pool run with ALL ONE CAR off: 720S 95.583, M4 95.946,
    Huracán 95.984, 911 96.104, 488 96.422 s. Each car within 0.015 s
    of its v4 one-car run, so a pool run equals one run per car.
  - Interlagos (27 AI cars), two runs at Race Selector AI level 100
    agree within 0.03 s per car; mean: M4 81.499, 911 81.740, 720S
    81.786, Huracán 81.952, NSX 82.112, 488 82.115 s.
  - A third Interlagos run (the first one made) was at a lower AI level
    (Tom did not note which). Every car was 0.07–0.14 s a lap *faster*
    than at 100, in the same order. Not explained; the level may change
    more than the skill (not traced).
  - Bathurst (21 AI cars): 720S 109.110, M4 109.202, 911 109.377,
    Huracán 109.430, 488 109.739, NSX 109.937 s.
  - Average gap over the five tracks: M4 0.09 %, 720S 0.30, 911 0.35,
    Huracán 0.57, 488 0.78, NSX 0.91. Group spread per track 0.58–0.88 %.
- **v5 pool, `PRR_GT4_2018_19`** plus the Nissan Z GT4 (591) (2026-12-06,
  same build, AI level 100; Bathurst, Interlagos, Laguna Seca,
  Silverstone GP):
  - Average gap behind the BMW M4 GT4: Vantage 0.33 %, Camaro 0.34,
    Audi 0.43, Cayman 0.57, Mercedes 0.74. Spread per track 0.66–0.80 %.
    The M4 GT4 is fastest and the Mercedes last on every track.
  - Nissan Z GT4: ahead of the M4 GT4 by 0.31 % (Laguna Seca) to 2.39 %
    (Bathurst), 1.39 % on average. Its lead is largest on the tracks
    with long straights (top speed? not checked). Kept out of the group.
  - sd per car 6–45 ms with 3–4 copies.
- **v5 pool, `PRR_GTE_2016_18`** (2026-12-06, same build, AI level 100;
  Silverstone GP, Bathurst, Daytona Road Course):
  - Average gap behind the Porsche 911 RSR: Ferrari 0.46 %, Aston
    0.56, Ford 0.86, BMW M8 1.58. Spread per track 1.23–2.09 %.
  - The M8 (stock PR 78.25, the group's highest) is last on all three
    tracks; without it the spread is 0.68–1.21 %. Group kept as it is.
- **v5 pool, `PRR_MC_GT4_LMP3` with the M4 GT4** (Daytona Road Course,
  8 laps, 42 AI cars):
  - No drift: per car, the mean lap of each lap 2–8 stays within about
    0.05 s, so tyre wear or fuel load (if modelled for the AI) don't
    change the result; 3 laps are enough.
  - LMP3: Duqueine 94.458, Ligier 94.654 s (0.21 %, against PR order).
  - GT4: M4 GT4 101.047, then 0.62–1.06 % (Vantage, Cayman, Mercedes,
    Audi, Camaro).
  - The player's Ligier did 93.091 s, 1.6 s under the AI Ligier (one
    lap; human vs AI pace not studied).
- **v5 pool, `PRR_L3_HYPERCAR`** (2026-12-06/07; Daytona RC, Bathurst,
  Interlagos): Ferrari 499P fastest on every track by 1.07–1.63 %; the
  other four span 0.89–1.23 %. The Ferrari left the group (#1270).
- **One car at a time** (2026-12-08): the Acura NSX GT3 alone at
  Interlagos (27 copies) 82.127 s against 82.112 s in the pool runs, so
  pool and one-car races agree. The Mercedes AMG GT3 (237, PR 60.23):
  Daytona 92.713, Interlagos 80.992, Laguna Seca 74.522 s: about 3–4 %
  faster than every benched GT3 at Daytona, 1–2 % slower at Laguna Seca.
  No other car swings so much between tracks.
- **Human vs AI:** the player's car (car 0) lapped 1.3–3.8 s under the
  AI copies of the same car (Ligier, Ferrari 499P, Mercedes, NSX). The
  AI's pace compares cars; it is not a human's pace.
- **Not measured yet:**
  - the stock-stats site (every car was stock in the garage);
  - what the Race Selector AI level does to the AI.

## 14. AI overhaul baseline: Easy and Hard (2026-12-09)

Phase 0 of the AI overhaul (#1549, home #1548). Bench v5 (b64-alpha lib
d2b60e0a), one car per run, 21 AI cars, 3 laps; Hard on a Galaxy A15, Easy
on a Galaxy A35, with an NSX Hard control run on both. Raw files:
`tables/ai-bench/ai_bench_baseline_A15.csv` and `_A35.csv`; one row per
run in `tables/ai-bench-results.csv`.

Mean flying lap (laps 2–3, all AI cars) against EA's `.rr_ai` flying lap
(skill 100 for Hard, skill 0 for Easy; `ai-series-skill.md` §4):

| Car | Track | Hard | `.rr_ai` S100 | Easy | `.rr_ai` S0 | Easy / Hard |
|---|---|---|---|---|---|---|
| Acura NSX GT3 (320) | Silverstone GP | 104.862 / 104.853 (A15), 104.848 (A35) | 104.808 | 150.746 | 150.711 | 1.438 |
| Acura NSX GT3 | Laguna Seca | 73.850 (§12) | 73.832 | 106.417 | 106.370 | 1.441 |
| Corvette C8 (430) | Silverstone GP | 113.887 | 113.839 | 177.809 | 177.749 | 1.561 |
| Corvette C8 | Laguna Seca | 80.403 | 80.333 | 123.240 | 123.233 | 1.533 |
| Camry NASCAR 2023 (557) | Silverstone GP | 112.442 | 112.398 | 171.576 | 171.589 | 1.526 |
| Camry NASCAR 2023 | Laguna Seca | 79.888 | 79.860 | 119.783 | 119.790 | 1.500 |

- **Every run is within 0.09 % of EA's `.rr_ai` value** (sd per run 25–62
  ms). So Hard = skill 100 and **Easy = skill 0** [R], and the bench
  reproduces EA's reference table: for any car and layout the baseline
  (AI alone, stock) can be read from `.rr_ai` without running it [I].
- **The two phones agree:** NSX Silverstone GP Hard 104.862 / 104.853
  (A15) and 104.848 (A35), within 0.014 s. Lap times do not depend on the
  phone [R].
- **Easy is 44–56 % slower per lap than Hard**: 1.44 for the GT3, 1.50–1.56
  for the road car and the NASCAR car.
- **Lap 1** (standing start, 21-car grid) is 5–13 % over the flying lap
  at Hard and 4–11 % at Easy, rising with the grid slot.
- **No player laps:** neither file has car 0 lines, so there is no human
  reference from these runs. The earlier runs (§12) had the player 1.3–3.8
  s a lap under the AI copies.
- Not measured: traffic (the bench AI ignores other cars).

### 14.1 Human reference (2026-12-09)

Three sources; the AI Hard figures are EA's `.rr_ai` skill 100 flying lap,
which the bench matches within 0.1 % (§14).

**Tom, Race Selector Time Trial** (b64-alpha; stock cars; best lap of
a short run, about 0.5 s left on the track by his own account; no assists,
tilt B at sensitivity 3):

| Car | Track | Tom | AI Hard | Gap |
|---|---|---|---|---|
| Camry NASCAR 2023 (557) | Silverstone GP | 109.962 | 112.442 (bench) | −2.2 % |
| Camry NASCAR Sprint 2016 (205) | Silverstone GP | 109.732 | 113.872 (`.rr_ai`) | −3.6 % |

**Players online, GT3 group** (`rr3_balance_report.py laps
PRR_GT3_2018_19 --since 2026-11-01` on the box, 2026-12-09; OMP races,
stock cars, no slipstream in OMP; banned, test and guest players left
out; 12–25 players per car and track). Best = the fastest player's best
lap; top 5 = the median of the 5 fastest players' best laps:

| Track | Car | AI Hard | Best | Top 5 |
|---|---|---|---|---|
| Suzuka GP | Huracán GT3 (319) | 106.513 | 101.121 (−5.1 %) | 101.504 (−4.7 %) |
| Suzuka GP | NSX GT3 (320) | 106.788 | 101.398 (−5.0 %) | 102.096 (−4.4 %) |
| Suzuka GP | 488 GT3 (321) | 106.711 | 101.067 (−5.3 %) | 101.788 (−4.6 %) |
| Suzuka GP | M6 GT3 (322) | 106.876 | 101.782 (−4.8 %) | 104.560 (−2.2 %) |
| Monza | Huracán GT3 | 99.627 | 92.823 (−6.8 %) | 93.385 (−6.3 %) |
| Monza | NSX GT3 | 100.166 | 93.375 (−6.8 %) | 94.723 (−5.4 %) |
| Monza | 488 GT3 | 99.990 | 93.678 (−6.3 %) | 93.966 (−6.0 %) |
| Monza | M6 GT3 | 100.298 | 94.404 (−5.9 %) | 96.261 (−4.0 %) |
| Silverstone GP | Huracán GT3 | 104.577 | 98.439 (−5.9 %) | 100.318 (−4.1 %) |
| Silverstone GP | NSX GT3 | 104.808 | 99.544 (−5.0 %) | 100.000 (−4.6 %) |
| Silverstone GP | 488 GT3 | 104.676 | 98.865 (−5.6 %) | 99.543 (−4.9 %) |
| Silverstone GP | M6 GT3 | 104.874 | 99.475 (−5.1 %) | 100.931 (−3.8 %) |

**Players online, NASCAR group** (`rr3_balance_report.py laps
PRR_NASCAR_NEXTGEN --since 2026-11-01`, same day and filters; only the 2023
cars were raced online; about 900–1000 players per car and track, Camaro
about 300). The 2023 Camry (557) is left out on every track, and "best" is
left out where it is an impossible lap: those come from modified or
cheating phones (`analysis/omp-impossible-laps.md`):

| Track | Car | AI Hard | Best | Top 5 |
|---|---|---|---|---|
| Laguna Seca | Mustang 2023 (556) | 79.750 | 74.993 (−6.0 %) | 75.636 (−5.2 %) |
| Laguna Seca | Camaro 2023 (558) | 79.992 | 75.161 (−6.0 %) | 76.249 (−4.7 %) |
| Indy Road Course | Mustang 2023 | 79.024 | - | 75.235 (−4.8 %) |
| Indy Road Course | Camaro 2023 | 79.453 | 74.790 (−5.9 %) | 75.545 (−4.9 %) |
| Daytona Road Course | Mustang 2023 | 100.100 | - | 96.842 (−3.3 %) |
| Daytona Road Course | Camaro 2023 | 100.166 | - | 96.901 (−3.3 %) |

- **The top online players are 3–6 % faster than AI Hard** (top 5: GT3
  4–6 %, NASCAR 3–5 %), the fastest 5–7 % [R]. Laps set in race traffic, so if anything the gap is
  understated. Time Trial agrees: the 488 at Monza Day, best of 21
  players, 96.518 (−3.5 % against Monza noon's Hard; different time of
  day, not the same layout file checked).
- **For the scale (#1548):** a Pro (100) that matches the top 5 online
  needs about 5–6 % over today's Hard; a single good driver (Tom) is 2–4 %
  over it [I].
- **Petra's laps are not used** (Tom, 2026-12-10): Corvette C8 at both
  tracks and the 2023 Camry at Laguna Seca, no assists, tilt, stock cars,
  1.6–4.2 % slower than AI Hard. Tom doesn't trust laps slower than the
  AI; they stay in #1549 for the record.
- **Monza has the largest gap** (6–7 %): long straights and heavy braking
  into chicanes. Where the AI loses the time is not measured [?].
- **Race Selector Time Trial laps are not in the bench CSV:** the bench
  flag is set (event 18130), but no car 0 line was written, so Time Trial
  does not pass through `bench_lap`'s site. Whether the bench's stock
  stats apply in Time Trial is not traced. The selector best is in
  `files/doc/race_selector_times.dat`, keyed by the current garage car,
  and written when the next selector race starts
  (`docs/race-selector-times.md`).

## 13. Open

- Car field `+0xa90` in the CSV line.
- What 0x10b3d44 does after the last profile; whether a Cup race (not a
  single race) runs one race per round with the mode.
- Whether skill variance (`RuleSet_SkillVariance`, `AISkillVariance`) or
  the unread tweakables `TWEAKABLE_AI_SLOW_DOWN` (id 0x218) and
  `TWEAKABLE_AI_SPEED_LIMIT` (0x21c) apply in this mode. No direct read
  of either value was found (tweakable value = table + 0x78 × id − 0x38).
- AI avoidance (`CarAIAvoidance`) still acts with contact off and costs
  the back of the field about 2 s a lap (§8). v4 design: §9, drafting
  §11; `ai-bench@v4` written, untested in game.
- Hypothesis only: EA may have used `Benchmark100` lap times to set PR.
  Not checked.

