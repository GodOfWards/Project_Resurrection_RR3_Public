# AI pace: what each AI Skill level does (research, 2026-12-08)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1542. Tom, 2026-12-08: the AI is slow against players in stock
cars, even on Hard; no rubber banding seen. Ahead of an AI overhaul:
*what level of AI pace does each AI debug level set?*

**Method:** static analysis of the develified lib (`libRealRacing3.so`
md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) with capstone. [R] = read in
the disassembly, [I] = inferred. **Nothing here is tested in game.**
Builds on `analysis/race-selector-car-pool.md` §10 (pace inputs, rubber
banding), `analysis/ai-lap-bench.md` and `docs/ai-difficulty.md`.

## Short answer

- **Skill changes two things in a race: how fast the AI takes corners
  and how hard it thinks it can brake.** The corner speeds themselves
  come from each car's own stats (grip, downforce) and the track. Skill
  only scales them.
- **Hard (100) is exactly the AI's own corner limit, never above it.**
  Easy (0) is half of it.

| AI Skill | Skill the car drives with | Corner speed target (× the car's computed limit) | Braking it plans with (× the car's braking) |
|---|---|---|---|
| **Dead** (−2) | 0, and the car never starts driving | - | - |
| **Easy** (0) | 0 | **0.50** | 0.80 |
| skill 20 | 20 | 0.60 | 0.80 |
| skill 50 | 50 | 0.75 | 0.95 |
| skill ≥ 60 | | 0.5 + 0.5 × skill/100 | **1.00** (no gain above 60) |
| **Hard** (100) | 100 for every car | **1.00** | 1.00 |
| **None** (−1) | each car's own: base `clamp(series skill × track scale + track offset, 0, 100) + SkillOffsetPR`, then **staggered** down the field (−2, −4, … about 84 points in all) and clamped to 1..100 (§10.2, §10.3) | 0.5 + 0.5 × skill/100 | as above |
| **Set skill (N)** | sets the series skill to N; each car then as None | as None | as None |

- **Why Set skill (100) feels harder than Hard** (`docs/ai-difficulty.md`
  left this open): the event's opponent stat boosts (`OpponentTopSpeed/
  Acceleration/StoppingPower/GripModifier`) follow the **series** skill,
  not the override. Set skill (100) raises them; Hard leaves them where
  the series skill is [R].
  - **Correction (§10.2):** this note first gave a second reason, that
    `SkillOffsetPR` could lift an opponent above 100. It can't: every AI
    opponent is clamped to 1..100 when it is added to the grid (0x135b148).
  - With None or Set skill, the field is also **staggered** (§10.3):
    at base 100 the AI cars run 96, 94, … down to about 18. Hard puts
    every car at 100.
- **`SkillOffsetPR` is a pre-race adjustment keyed on your car's PR**
  (§3): a curve over (your car's PR − the event's PR) from the event
  data. A car above the event's PR may give the opponents extra skill.
  It is set once when the race loads, not during the race. So it is not
  rubber banding, but it is a form of adaptive difficulty.
- **Why Hard is still slow (§7, added the same day):** not the
  estimates. On tarmac the AI's corner target uses the same grip,
  downforce and banking as the car's physics, and its braking plan uses
  the physics' own braking. At Hard it aims at its car's real limit. The
  time is lost in how it drives to that target: on/off pedals, a
  throttle lift whenever the car slides, its line and its steering. Ways
  to raise pace are in §5.
- **Steering and line (§8):** where the corner targets themselves sit
  below the limit:
  - a flat cut of up to 10 % whenever the car is more than 0.25 m off
    its line;
  - on downforce cars, one grip value (taken at the slowest corner)
    for the whole 48-node lookahead;
  - per-node radii with no smoothing.
  
  The line is one precomputed `ai_spline` per track, the same for every
  car. The slide lift is held at 500 (250 on cars with the downforce
  flag, including every NASCAR car, §11.1); 500 is exactly where the
  physics punishes throttle.
- **Skill sources (§10):** the field stagger, the real SkillOffsetPR
  curves (94 % of events have none), `mgrRacerSettings.bin`, and the
  knobs that need no lib change.
- **Driving leftovers (§11):** the AI uses the player's automatic
  gearbox and has no traction control; the steering cap never binds;
  no reaction time at the start; AI cars don't wear tyres [I].
- **Racecraft** (following, passing, avoidance, contact) is in
  `analysis/ai-racecraft.md`: in normal races every car runs the 1pt5 AI,
  which has no overtaking logic and brakes fully for cars ahead.

## 1. Where skill is read in a race

Car AI skill struct at `car+0x738`: +0 per-car override, +4 current,
+8 normal (`docs/details/ai-difficulty-details.md`).

| Address | What | Skill used |
|---|---|---|
| 0xbd3bb4 | "effective skill": global override if set (Dead → 0), else `+8` | 9 callers, none in the driving loop: opponent set-up, simulated finish times of unfinished AI cars (0x1013cac, 0x101616c, 0x1016518, 0x102136c; `ai-series-skill.md` §2.3), skill drift 0x102ae94, Show Skill in Name 0x1337cec [R] |
| 0xbd3bac | current skill `+4` | **6 callers: the pace code** below, plus 0xc4e388 / 0xc4e574 / 0xc4eb6c (the AI-vs-AI slipstream cut `NascarSSAiDisadvantage*`, `ai-racecraft.md` §4; not pace) [R] |
| 0xbd3c14 (from AI reset 0xbd3320) | `+4` = effective skill (Dead → 0) | called for all 43 cars from 0xb1c644 at race (re)start, and at car creation 0xc27acc [R] |
| 0x102ae94 | `+4` = effective skill + random drift | NASCAR mode only (`race-selector-car-pool.md` §10.7) [R] |

So the global override (Easy/Hard) reaches the pace code through `+4`
when the race starts [R]; a change mid-race takes effect at the next
restart [I]. 0xbd3bac has no other callers, and no other read of `car+0x73c`
was found in the AI code [R]. A read through another base pointer cannot
be ruled out [I].

## 2. The two pace sites

### 2.1 BrakeEstimate 0xbd3fe0 (both AI types: 1pt5 0xbccd2c, Classic 0xbd357c)

For an AI car (`car+0x45b` = 0) above a speed of 2500 (`car+0x288
+0x154`, ~35 km/h [I]) [R]:

```
bd4110  bl   0xbd3bac           ; skill = current skill (+4)
bd4128  scvtf s0, w0
        ; game mode 0x14 (NASCAR) or 0xe, with w3 set:
        ;   skill = min(skill + [global+0x47c], 100)   (not traced)
bd416c  s0 = skill / 100 * 0.5 + 0.5    ; no clamp
bd41b0  bl   0xbd424c(factor = s0, ...)
```

The result (1 = brake now, 2, 0) goes to the AI's driving update [R].

### 2.2 Speed check 0xbd424c

For each lookahead node ahead (`[car+0x288+0xf60]`, 0x18-byte entries)
[R]:

- target = **factor × node speed (`+0x14`)** × (0.9..1.0 from the
  distance to the racing line) + random offset `car+0x854` (0 in career
  races, `race-selector-car-pool.md` §10.7);
- brake if speed² > target², else take off the braking over the node's
  length with deceleration `decel`;
- `decel` = car braking (0x12f9b4c on `car+0x298`) × (0.8 + 0.2 × k),
  k = clamp((skill/100 − 0.2) / 0.4, 0, 1) [R]:

```
bd42a4  bl   0xbd3bac            ; skill
bd42b4  s0 = skill/100 - 0.2 ; / 0.4 ; clamp 0..1
bd42fc  s0 = s0 * 0.2 + 0.8
bd4308  decel *= s0
```

The AI's own brake decision (0xbd3700 → 0xbd424c) calls it with factor
1.0 [R]. Only BrakeEstimate's call carries the skill factor.

## 3. Opponent skill for None / Set skill (0x1358be4)

[R], at the end of the function that logs `"SkillOffsetPR: %f,
SkillOffset: %d"`:

1. Look up the track id (or, for event types above 2, the event type) in
   `mgrRacerSettings.bin`'s lists of `{id, scale, offset}` (12 bytes each,
   §10.4): `skill = clamp(round(series × scale) + offset, 0, 100)`.
2. Player's garage car PR from its stats: `(0.1 × top speed + 8 × (20 −
   0-60) + 0.2 × (250 − braking) + 25 × grip) × 0.4` (the game's PR
   formula); event PR from 0xc68e84.
3. `SkillOffsetPR = curve(player PR, event PR)` (0xc6d390: a list of
   `{PR offset, skill offset}` points from the event data, linear between
   points, last value past the end).
4. `skill += SkillOffsetPR` with no clamp here. The base then goes
   through the field stagger and a 1..100 clamp per AI car (§10.2,
   §10.3).

OPPONENTS (0xb0ad5c) writes the result (`opponent+0x178`) to `+0x740`
and `+0x73c` and sets the speed offset `car+0x854` to 0 [R]. `+0x178` is
clamped to 1..100 before that (§10.2). The curves' real values: §10.5.

## 4. What sets the limit at Hard

Node speeds (0x1424d34, per car, every update; `race-selector-car-pool.md`
§10.3) [R]:

```
node speed = sqrt((a × banking + car+0x888) × node radius)
a = (car grip 0x12f4e04 or 0x12f9e48 + downforce at speed 0xc2a27c) × 60/256
```

(the downforce term is iterated up to 15 times for speed). There is no
safety margin in this formula [R], nor in its inputs (§7).

- **`car+0x888`** is a straight grip offset added to every corner. EA's
  dead benchmark mode (`analysis/ai-lap-bench.md` §2.1) has eight
  `GripTest100_*` profiles that set it to **−5, 1, 2, 2.5, 3, 3.5, 4 and
  5** (0xfeb6c0..0xfebb3c) [R]. That EA tested mostly positive offsets
  hints that they found the AI's corner speeds too low and tried raising
  them [I]. Outside that mode it is 0 [I] (nothing else writes it was
  not checked).
- One data point (`ai-lap-bench.md` §12): at skill 100, Tom's Ligier
  93.09 s against the AI Ligier's 94.46 s (−1.5 %), one lap.

## 5. Levers for an overhaul (ideas, not designed)

| Lever | What it does | Cost / risk |
|---|---|---|
| AI Skill above 100 (override value, 4 bytes, option 2 of `docs/ai-difficulty.md`) | corner targets × (0.5 + skill/200), e.g. 120 → × 1.10; braking stays at 1.00 | The target is already the physical limit (§7), so a higher one asks for more grip than the car has: it may run wide or slide (and lift, §7.3). Only helps if the AI falls short of its target. The menu shows "Adaptive" for any value other than −2/−1/0/100 |
| `car+0x888` grip offset (EA's own GripTest lever) | raises every corner target in the speed formula, scaled by radius | One store per AI car at set-up. Same risk as above, but it is what EA tuned with |
| BrakeEstimate factor (0xbd416c constants) | rescale skill, e.g. 0.7 + 0.3 × skill/100 for a narrower Easy..Hard range | Constant change; Easy gets faster |
| Braking cap (0xbd42ec `fminnm` 1.0) | let skill > 60 brake later than the car's own estimate | The estimate is the physics' own braking (§7.2), so later braking overshoots the corner |
| Slide lift threshold (0xbd4218: 500, or 250 with flag 0x12f4ed8) | the AI lifts the throttle less often on corner exit | Constant at 0x52f910 is shared; patch the compare instead. Effect unknown until measured |
| Pedal control (0xbd3700 and the 1pt5 copy at 0xbcce7c) | partial brake or throttle instead of on/off | Real new code; the largest change |
| Off-line cut (0xbd4474 / 0xbd447c: 0.1 / 0.9; dead zone 0.25 m at 0xbd4370) | soften or remove the up-to-10 % cut, or apply it only on the inside of a corner | Low to medium: a car on the inside may run wide (§8.3) |
| Lift at 500 for every car (0xbd41d4 `fmov s0, #0.5` → `#1.0`) | cars with the 250 threshold stop lifting in the 250..500 band, where the physics gives no throttle penalty | Low (§8.1) |
| Radius smoothing (0x1426138) | raises peak targets on noisy street layouts | Weak elsewhere; over-drives real hairpins (§9.4) |
| Downforce per node (0x1424fd0..0x1425208) | each node's target with downforce at its own speed | New code; downforce cars only; low risk (§8.4) |
| Classic offset back to the line (0x155b5f4) | stop the "sticky" offset after a push | Classic only runs outside normal races (`ai-racecraft.md` §1): little use |
| Skill stagger, flat field, slide-lift flag, contact grace | §10.8, §11.8 | see there |
| Following, avoidance, passing | `ai-racecraft.md` §9 | see there |
| Longer steering look-ahead (8 / 4 m: 0x155b9d8 / 0x155b9cc; 1pt5 0xbcdeb4 / 0xbcdeac) | smoother line at speed | Medium: corner cutting and the off-line cut; unknown |
| SkillOffsetPR / skill table (events.dat) | per-event difficulty with no lib change | Server data; only for None / Set skill |

## 6. Open

- See §8.5 for steering and line.
- Answered on 2026-12-08: the `[global+0x47c]` bonus (§10.1), the
  `opponent+0x178` clamp (§10.2), the SkillOffsetPR curves (§10.5),
  Race Selector with None (§10.6), racecraft (`ai-racecraft.md`).
- Still open: §10.9, §11.9, `ai-racecraft.md` §10.

## 7. Why Hard is slow: the estimates match the physics (2026-12-08)

Tom: go with "why Hard is slow". Question: do the AI's grip and braking
estimates leave a margin below what the car can really do? **On tarmac,
no** [R].

### 7.1 Car state `perf+8` (`car+0x2a0`)

The perf object `car+0x298` has a state at `+8`, set by 0x15889f4 from
the four wheels' surface flags (`+0xcb0`, `+0xcf0`, `+0xd30`, `+0xd70`):
1 on tarmac, 2..5 when more than two wheels are on another surface
(flags 0x800, 0x1000/0x2000, …) [R]. The names of the surfaces were not
read; "off track" is [I].

| Getter | Returns | Off track (state 2..5) |
|---|---|---|
| 0x12f9c78 | top speed mph, 0-60 s, braking ft, grip g, with the car's stat modifiers (`perf+0x14`) | |
| 0x12f9e48 grip | grip × 80 | × 0.75 (states 2..4), × 0.9 (5) |
| 0x12f9b4c braking | 771.6 / (2 × 0.3408 × braking ft) | braking distance × 1.5 |
| 0x12f4e04 | raw desc grip × 80 (no modifiers, no surface) | |

(771.6 = (100 km/h)² in m²/s². With the 60-0 mph stat in feet, this is
0.96 × the deceleration the stat itself describes; 0.3408 next to the
foot's 0.3048 looks like a swapped digit [I]. It does not matter for
the AI: §7.2.)

### 7.2 The physics uses the same numbers

- **Braking:** the car's own physics (0xc2ad68 at 0xc2b094, and
  0xc2abe4) slows the car by brake input × **0x12f9b4c** / 60 every
  frame [R]. So the AI's braking plan (0xbd424c with skill ≥ 60) uses
  exactly the braking the car will have. There is no speed or downforce
  term in either [R].
- **Cornering grip:** the physics' grip (0xc2a2f8, called from
  0xc2b810) is (**0x12f9e48** + downforce 0xc2a0ec with the same inputs
  as the AI's 0xc2a27c) × banking (0x158ff28, the twin of the AI's
  0x1590008) × a per-wheel surface factor (0x15830d8, 1 on tarmac [I])
  × 0.3 only at a standing start [R]. The AI's corner target on tarmac
  (0x1424d34, state 1 → 0x12f9e48) uses the same grip, downforce and
  banking [R].
- **"Node grip factor" 0x1590008 is banking:** grip × tweakable
  `TWEAKABLE_CAR_BANKING_PERCENTAGE` (id 0xc6, or 0xc5 by the name-table rule of §10.7; default 100, set at
  0x144d754) / 100, × a camber term when banking is on [R]. No margin.
- **Off track** the AI's target uses the raw desc grip (0x12f4e04) while
  the physics uses × 0.75: there the AI over-estimates its grip [R].

So at Hard (factor 1.0, braking × 1.0) the AI's targets are its car's
physical limit [R], assuming the node radius is in the physics' units
[I].

### 7.3 How the AI drives to the target (where time can go)

- **On/off pedals** (Classic 0xbd3700, 1pt5 the same code at
  0xbccf70) [R]: the pair (throttle, brake) is (1, 0) by default, **(0,
  1) full brake** when BrakeEstimate answers 1, (0, 0) when it answers 2.
  Above top speed (`car+0x288+0x124` > 0x12f9be0) brake is 1. No partial
  braking or throttle, so no trail braking [R].
- **Brakes to the target, not through it:** BrakeEstimate (0xbd424c)
  brakes whenever the speed is above any node's target ahead, so the car
  arrives at the corner at its limit speed and only then gets throttle
  [R]. A player trail-braking into the apex is not modelled [I].
- **Throttle lift when sliding:** BrakeEstimate answers 2 (no throttle,
  no brake) when `car+0x288+0x170` ≥ 500, or ≥ 250 when the car's stats
  flag 0x12f4ed8 or the debug tweak at table+0x60d0 is set (0xbd41cc..
  0xbd4224; 500.0 is the constant at 0x52f910) [R]. If `+0x170` is slip or yaw [I],
  the AI lifts on every exit where the car steps out, which costs time
  where players keep the throttle [I].
- **Racing line:** target speeds are only as good as the line and the
  node radii (RacingLineGenerator, not read). Off the line the target
  drops to × 0.9 (0xbd436c) [R].
- **Steering:** Classic 0x155afc0 computes the heading from the line;
  not read further. 1pt5 adds `TWEAKABLE_AI_1PT5_ERROR_RANGE` (not
  traced).

**Conclusion:** raising targets (skill > 100, `car+0x888`, later braking)
asks for more grip than the car has. The likely gain is in execution:
the lift-on-slide, partial pedals and the line [I]. Which of them costs
the most is not known without measuring.

## 8. Steering and racing line (2026-12-08)

Two read-only research agents (one on steering, one on the line),
reports checked at the key addresses below. Static only; nothing tested
in game. Checked by hand: 0xc2b8b4 (`+0x170`), 0x155b9cc..0x155b9dc (look-ahead),
0x1426138 constants (0.001 rad, R = 20000), 0x1008be0 (mode 0).

### 8.1 The slide lift (`car+0x288+0x170`)

- Written by the physics' sideways grip step 0xc2b810 (from the car
  update 0xc29514): `+0x16c` = sideways velocity (velocity ·
  side vector), `+0x170` = |sideways velocity| − grip (0xc2b8b4..0xc2b8c8)
  [R]. So it is the **sideways slide speed grip cannot cancel this
  step**, in 1/256 m/s: 500 ≈ 1.95 m/s, 250 ≈ 0.98 m/s [I].
- The physics uses the **same 500** (0x52f910): above it, with throttle
  > 0.1, it adds a yaw kick and cuts grip to × 0.85 or × 0.95 by
  drivetrain (0xc2a5fc, 0xc2b93c..0xc2b978) [R].
- The AI lift (0xbd41cc..0xbd4224) is **held** every update with no
  latch; throttle returns on the first frame below the threshold [R].
  - At 500 it lifts exactly where the physics starts punishing throttle:
    a sensible lift [I].
  - At **250** (desc byte `+0x4e0` via 0x12f4ed8, or tweak 0xcf
    `TWEAKABLE_CAR_DOWNFORCE_OVERRIDE` at table+0x60d0) it also lifts in
    the 250..500 band where the physics applies no penalty [R]: lost
    drive [I]. What `+0x4e0` means (downforce cars?) is open.
- No lift while `car+0x890` > 0: set to `5000 − 42.5 × skill` ms at
  0x159643c..0x15964b4 (in 0x1595e98, a collision response [I]),
  counted down at 0xc287ec [R].

### 8.2 Steering

- **Aim point** (Classic 0x155b868, 1pt5 0xbcde40) [R]:
  - look-ahead = 8 + 4 × clamp((v − 20 m/s) / 30, 0, 1) m: 8 m up to
    72 km/h, 12 m from 180 km/h;
  - 0x1582a28 walks the line by that distance and adds the lateral
    offset; the heading to that point becomes a 16-bit target heading
    at `car+0x7fc`.
- **Heading → yaw** (0xc3137c → 0x158ed1c, shared with the player
  assist) [R]:
  - error × 330/256, clamped to a speed- and car-dependent maximum
    (0xc28998); at the start also divided by 1 + 40t³ (countdown);
  - AI cars skip the player's damping filter, noise and per-wheel
    surface scaling (0x1583178 → 0x1583534).
  
  So it is a P-only controller with no smoothing on the AI side [R].
- **Classic lateral offset** (0x155b550) [R]:
  - offset = 0.975 × old + 0.025 × desired each frame, step capped by
    `ai+0x68`;
  - with avoidance on (`car+0x75c`, always 1) the desired offset is the
    solver 0xbdcff8 run on the current offset; it only pushes away from
    obstacles;
  - the overtake code (0x102c7a4) sets a new target only with
    `ai+0x6c` = 1.
  
  So after a push the Classic AI may keep driving off its line [I], and
  then the off-line cut (§8.3) slows it. **Classic does not run in normal
  races** (`ai-racecraft.md` §1): this applies to Sandbox and drag races
  only. 1pt5 returns to the line through a 2.5 % filter
  (`ai-racecraft.md` §5).
- **1pt5** adds a curvature feed-forward (0xbcd444..0xbcd540), clamps
  the aim to ±10° of the line (0xbcf838..0xbcf89c) and holds a
  line-relative offset [R]. Its error `TWEAKABLE_AI_1PT5_ERROR_RANGE`
  (id 0x21f) defaults to **0.0** (0x144d0c0..0x144d0f4) [R]: no error by
  default.
- Pedals in 1pt5 (0xbcce7c) are the same on/off code as Classic [R].
  No throttle ramp, no cut that depends on steering [R]. Stuck recovery
  (below 5 m/s for 500 ms → reverse 2 s) only matters after crashes [R].
  The AI gearbox: §11.3.

### 8.3 The line

**Note (2026-12-10):** the full cut is reached at dead zone + 1/F (F = `AISplineOffsetCorneringFactor`), so 1.25 m = 0.25 + 1; with a 1.0 m dead zone it is 2.0 m (`docs/details/ai-tune-details.md`, a6).

- **One line per track, the same for every car:** the spline named
  `ai_spline` in the track's `.spline` file (picked in 0xb087d4;
  `nascar_spline` in mode 0x14). Race set-up 0xb09138 gives all 43 cars
  `ai_spline` and `start_spline` (0xbd3cb4); cars start on
  `start_spline` and switch to `ai_spline` (0x155bc60, 0xbce35c) [R].
  No per-car offset or line choice in the line or target path [R].
- **Precomputed** [I]: RacingLineGenerator (0x136fc98..) has no callers
  and its strings say it writes files on Win32. Its method (0x1371a2c)
  is an iterative relaxation that straightens turning angles inside the
  road edges minus `RacingLine_SplineWidth` (100000 iterations, nodes
  about 8 m apart) [R]: a **minimum-curvature line, not a minimum-time
  one** (no speed or downforce weighting, no late apex) [I]. Whether the
  shipped `ai_spline` files came from it is open.
- **Radius** (0x1426138, once per spline at load) [R]:
  `R = segment length / |heading change|` between two nodes, **with no
  smoothing**. R = 20000 below 0.001 rad. Units are world metres, the
  same scale as the physics' grip per tick, so v = √(aR) is consistent
  [R/I]. `Corner_Radius_Version` (TrackDesc +0x434) is not read by any
  of this [R]. Noise in the stored headings goes straight into R [I].
- **Off-line cut** (0xbd432c..0xbd4434) [R]: d = distance from
  `ai_spline` in metres (`car+0x288+0x1c4` / 256). Mode `car+0x744` is
  **0 for every car** (AI factory 0x1008be0 → 0xbd3bf0 with w3 = 0; only
  HunterMode sets another). Mode 0: factor = 0.9 + 0.1 × (1 − clamp(F ×
  (d − 0.25), 0, 1)), F = `AISplineOffsetCorneringFactor` (TrackDesc
  +0x454, per track). It applies to every target in the lookahead, i.e.
  corners up to ~384 m ahead [R/I]. ×0.9 speed is −19 % sideways grip
  used.

### 8.4 Targets below √(aR)

- The off-line cut (§8.3).
- **One grip value per lookahead window** (0x1424fd0..0x1425208) [R]:
  on downforce cars (flag 0x12f4ed8) `a` is worked out once, with
  downforce at the slowest node's speed, and used for all 48 nodes
  (0x158497c). Where a slow corner follows a fast one, the fast one's
  target is too low [I].
- No minimum or smoothing over nodes and no radius clamp other than
  20000 [R]. The braking pass uses `decel + 15 × sin(slope)` (15, not
  9.81; effect [I]).
- `TWEAKABLE_AI_CREST_SPEED_LIMIT_R4`: no reader found [R, limited
  search], so no crest cap [I].

### 8.5 Open

- How often an AI car is > 0.25 m off the line or `+0x170` passes
  250/500 in a normal lap (needs in-game measurement).
- Track data: answered in §9.
- Desc `+0x4e0`, 0x1595e98, the gearbox, the steering cap and the
  start: answered in §11.
- The grip stat's "g" maps to 18.75 per-tick units, not 9.81 m/s²: fine
  for consistency, wrong if read as real g [I].

## 9. Track data: the line, the radii and the off-line factor (2026-12-08)

Tom approved reading the track files. They are not in the repo:
`.spline` files and track settings (`Tracks/data/*.bin.nct`) were read
from devel's Mali asset zip with `tools/rr3_track_grid.py`'s byte-range
reader, into the session scratchpad only (nothing added to `game/`).

### 9.1 Formats

- **`.spline`** (version 10): `ff ff`, u16 version, u32 length + md5
  string, u16 spline count; per spline u32 name length + name, u16 node
  count, then 26-byte nodes: x, y, z (int32, 1/16 m), heading (u16,
  65536 per turn), four int16 road-edge values, cumulative distance
  (u32, /256 = m). Road courses hold `centre_spline`, `start_spline`,
  `ai_spline`, `nascar_spline`. Nodes are 7.8–8.4 m apart.
- **Track settings** (decrypted with `tools/rr3_nct.py`): a list of
  (u32 key hash, u32 length, value string). The key hash is the lib's
  0xd34ea0, Python 2's string hash (`x = c0 << 7; x = x × 1000003 ^ c`
  for each byte; `x ^= length`). The key names are the table of 125
  pointers at 0x1ed3788 that the parser 0x141b1e0 hashes.

### 9.2 Per-track AI settings (167 files, 65 layouts)

| Key | Values |
|---|---|
| `AISplineOffsetCorneringFactor` (F) | **1 on every layout**, except Daytona speedway **0** |
| `RacingLine_SplineWidth` | 1.75 on most; 1.25 on Daytona, Hong Kong, New York, Yas Marina, Brazil, COTA (gp, club), Lime Rock, Monaco, Berlin, Sebring, Singapore; 0 on Richmond |
| `Driving_Style` | Classic; Aggressive on the three Daytona layouts (read only by HunterMode, §8.3) |
| `Max_Per_Frame_Dodge` | 512; 1024 on Richmond |
| `Corner_Radius_Version` | 1 everywhere (no AI reader, §8.3) |

So the off-line cut (§8.3) is the same on every road course: none up to
0.25 m off `ai_spline`, rising linearly to the full × 0.9 at **1.25 m**
[R for the formula, data read]. Daytona speedway has no cut.

### 9.3 `ai_spline` is a real racing line

Against `centre_spline` on the same layout:
- the squared curvature summed over the lap is a median **0.66 ×** the
  centre line's (0.35 Melbourne … 0.93 Daytona speedway / New York 2021);
- it is 0.2–2 % shorter;
- it sits up to 4–11 m from the centre (mean 2–5 m).

That fits the minimum-curvature generator (§8.3) [I]. Whether a
minimum-time line (later apexes) would be faster in this physics is not
known.

### 9.4 Radius noise is small

The AI's radius per node comes from two stored headings (§8.3). Compared
with the curvature from the node positions (3-point circle, same
spacing), per corner peak (710 corners, 60 layouts):

- the AI's peak corner speed is a median **0.3 %** below the geometric
  one (middle half −2.7 % … +5.6 %);
- heading noise is about the same size as position noise (ratio of
  first-difference spreads 0.6–2.8, median ~1.1);
- street layouts run lower: Berlin 9 %, New York 2021 6 %, Yas Marina
  6 %, Singapore 5 %, Leipzig kleiner 5 %, Hong Kong / Melbourne 4 %.

A 3–5 node smoothing would raise peak targets by more (2–15 %), but much
of that is real tight apexes being averaged away, so it would also
over-drive hairpins [I]. **Radius smoothing is a weak lever** except on
the street layouts above.

## 10. Skill sources and knobs (2026-12-08)

Static analysis of the develified lib, `events.dat` (develified, decrypted
with `tools/rr3_nct.py`), the 167 track settings files (§9) and
`mgrRacerSettings.bin` (devel's Mali asset zip). [R] = read, [I] = inferred.

### 10.1 The NASCAR start-spline bonus (`[global+0x47c]`, §2.1)

- The global is the current TrackDesc [R]: the struct the track settings
  parser 0x141b1e0 fills (125 keys, jump table 0x523618). `+0x47c` is
  **`NascarStartSplineSkillOffset`** [R].
- Values: **20** on Indianapolis speedway (2 layouts) and Richmond (3 times
  of day); 0 on the other 160 files [R].
- Applied in BrakeEstimate only, and only when all of these hold:
  - game mode 0x14 (NASCAR) or 0xe (14, Tutorial, `race-selector-runs.md`);
  - the 4th argument is set [R]. Classic AI sets it when AI state `+0xe0`
    == 1. 1pt5 sets it when `+0xe0` != 4, or always when the debug toggle
    "Fix NASCAR Startup Skill Offset" (byte 0x1f815da, default 1) is 0.
    State `+0xe0` is most likely the start spline phase [I].
- `skill = min(skill + 20, 100)` [R]. **At Hard it does nothing**. Below
  Hard it raises corner targets only (not braking), on those two tracks, on
  the start spline.

### 10.2 The chain from series skill to `car+0x738`: there IS a clamp

§3 said that nothing clamps after SkillOffsetPR. **That is wrong for AI
opponents** [R]:

| Step | Address | Clamp |
|---|---|---|
| series skill clamped to the event's `+0xd8..+0xdc` | 0x1358c28 | event min/max (default 0..100) |
| `× track scale + track offset` (from `mgrRacerSettings.bin`, §10.4) | 0x13590b4 | 0..100 |
| `+ SkillOffsetPR` → base `S`, stored in RacerManager `+0x19c` | 0x135921c, 0x135b8f4 | none |
| "Add AI Opponents": one skill per slot, **staggered** below `S` (§10.3) | 0x135a120.. | event `+0xc4..+0xc8` (default 0..100) |
| add opponent 0x135b098 | 0x135b148 | **1..100** |
| slot setter 0x134de84 (slot `+0x178`) | | 0..100 |
| OPPONENTS copies slot `+0x178` → `car+0x740` / `+0x73c` | 0xb0ad60 | none (already ≤ 100) |
| AI reset 0xbd3c14 copies effective skill to `+4` | | |

- **An AI opponent's skill can't exceed 100** [R]. Reason 1 of "why Set
  skill (100) feels harder than Hard" (Short answer) does not hold. Reason
  2 (opponent stat boosts follow the series skill) still does.
- **Exception: friends and time-shifted (TSM) opponents.** "Add Opponents
  for friends" / "with new times" (0x1359afc..0x1359cbc) copy the record's
  skill `+0x7c` through 0x134db00 with no clamp [R]. Where `+0x7c` comes
  from (server time records) was not traced. The game itself refuses to
  upload a result skill above 100
  ("UploadResultTask: Skipped result upload because result skill (%d) > 100").
- A shuffle 0x135f144 (when the player's record `+0xd4` != −1) reassigns
  the same skills among the slots through the clamped setter [R].

### 10.3 The AI field is staggered: only the front cars get the base skill

**Correction (2026-12-10, #1549 site check):** the 42 budget also sets the step through the "Add Random Opponents" pool (0x1359ea8, 0x1359f84); a budget below grid − 3 gives k = 0 (flat field, and that loop can't end). Phase A narrows the field at the step instead (0x135a240; `docs/details/ai-tune-details.md`, a5).

`RacerManager::finaliseOpponentList` 0x13595c4, step "Add AI Opponents"
(0x135a0c0..0x135a318) [R]. With `count` = cars already on the grid
(player plus friends), `grid` = grid size, and `S` = base skill:

- `k = 42 / (grid − max(count, 3))`, integer division
  (0x1359dd4..0x1359dec). k = 1 in game modes 0xb, 0xc and 0x18 (OMP).
- The skill starts at `S − 2`. The 2 is not subtracted for stream type 9,
  which also gives its first car `S` itself (flag `+0x1ac`, 0x1359690).
- For each AI slot, `skill = clamp(trunc(skill − step), min, max)`, where:
  - `step` = event `+0xcc` ("spread") when it is set;
  - otherwise 2 while `count` < 3 and `2k` after that;
  - min/max are the event's `+0xc4`/`+0xc8` (−1 means 0/100).
- Once the skill reaches 0, the remaining slots get 0, 2, 4, …, then the
  1..100 clamp of 0x135b098 applies.

Simulated with the default (no spread, min 0), player only:

| Grid | `S` = 100 | `S` = 80 |
|---|---|---|
| 10 | 96, 94, 82, 70, 58, 46, 34, 22, 10 (mean 57) | 76, 74, 62, …, 2, 1 (mean 38) |
| 16 | 96, 94, 88, …, 22, 16 (mean 58) | mean 38 |
| 22 | 96, 94, 90, 86, …, 22, 18 (mean 58) | 76, 74, 70, …, 6, 2, 1 (mean 38) |

- The 42 is a fixed budget: **the field always spans about 84 skill
  points**, whatever the grid size [R].
- So with None / Set skill, only the first two or three AI cars are near
  `S`; the median AI car is about 40 points below `S`.
- Hard replaces every car's skill with 100 (0xbd3bb4), so it is not
  affected.
- events.dat: **45,551 of 50,374 events (90 %) have no spread** (−99.0)
  [R]. Of the 4,823 that set one, the common values are 1.0 (1,758) and
  2.0 (1,742), with 213 at 0 (every AI at `S − 2`). 783 of the 823
  type-15 events set one.
- Other event values:
  - `+0xc4` min > 0 in 1,086 events, `+0xc8` max < 100 in 261;
  - series skill clamp `+0xd8` > 0 in 3,020 events, `+0xdc` < 100 in 159.
- Event record order (tail of the event reader 0xc678b8, matching
  `rr3_event_index.read_event`) [R]:
  - `[bool → u8, f32, f32]` (`+0xb8`);
  - u32 min (`+0xc4`), u32 max (`+0xc8`), f32 spread (`+0xcc`, default −99.0);
  - u32 `+0xd0`, bool, bool, u32 `+0xd4`, bool, bool;
  - u32 series-skill min (`+0xd8`), u32 series-skill max (`+0xdc`);
  - u32 `+0xa8`, u32 `+0xac`, bool.
- Where each skill sits on the grid ("Change GridLayout", "Sort
  Opponents List", event option `GridArrangement` 0..5) was not traced.
  If the best AI starts at the front, the player meets the weakest cars
  first [I].

### 10.4 Track scale/offset: `mgrRacerSettings.bin`, not events.dat

0x1358be4 reads `mgrRacerSettings.bin` (88 bytes) [R]:

- XOR with a 30-byte key at 0x51befc;
- u32 0xef401658, u32 version, u32 n, n × `{u32 id, f32 scale, i32 offset}`,
  then a second list of the same shape.

| Copy | Version | List 1 (track id: scale, offset) | List 2 (event type) |
|---|---|---|---|
| `files/doc/` | 6 | 22: 1.05, 0; 24: 0.96, 0; 30: 0.85, 0; 31: 1.05, 0; 41: 0.90, 0 | 11: 1.0, 0 |
| `files/.depot/` | 5 | 22: 1.00, **+5**; 24: 0.96; 30: 0.85; 31: 1.05; 41: 0.90 | 11: **0.9**, 0 |

- List 1 is used for event types ≤ 2, keyed by track id. List 2 is used
  for other types, keyed by event type [R].
- Every other track has scale 1 and offset 0. Track ids 22..41 were not
  mapped to names.
- Which copy wins is not traced [I]. `files/doc/` is the player's data
  folder.

### 10.5 SkillOffsetPR curves (stream record, events.dat)

- The curve is the stream record's first point list (`+0x68`, stream
  reader 0xc6aa04) [R]. Record layout:
  - u32 id, str key, u32 type (clamped to 9);
  - str, then three `{u32 n, n × (f32, f32)}` lists at `+0x68`, `+0x80`,
    `+0x98`;
  - then sub-record 0xc70ae0, …
- 0xc6d390 walks the points `(x, y)` until `event PR + x ≥ player PR` and
  interpolates; past the last point it returns the last `y` [R].
- With the streams found (33,045 events):
  - **94 % have no curve** (offset 0);
  - 1,819 events use a curve that adds +1..+36 skill only when the player's
    car is **below** the event PR (−0.2..−2.5 PR); it is 0 at or above it;
  - 116 events have a curve that goes on past 0 and **lowers** the skill by
    up to −4 or −9 when the player is above the event PR.
  - The other two lists (`+0x80`, `+0x98`, y between −5 and +8) are not
    traced.
- So the PR offset mostly catches up a player who is under-powered. It does
  nothing for the usual over-upgraded player [I].

### 10.6 Race Selector with None (0x1400ab4)

- 0x1400ab4 reads EA's AutoPlay script runner (object at 0x1f97048;
  `scripts/play_simple.txt`, `scripts/play_timing.txt`, "Car: %d -
  upg:%d/%d, skl:%d/%d") [R]:
  - for `play_timing.txt`, the skill comes from a table (0x1fb5238);
  - otherwise it is `+0x40 + 10 × +0x48`, clamped 0..100.
- The constructor 0x13fe1e4 sets `+0x40` = 100 and does not write `+0x48`
  [R]. So **every car gets 100** unless a script is loaded [I]: the same as
  Hard.
- OPPONENTS then replaces the skill for cars with a racer slot (§10.2).

### 10.7 Knobs that need no code change

**Tweakables are debug-only.** They live in memory with defaults set at
startup (setup 0x144c728) and are changed by the debug Tweakables menu
(`analysis/debug-menu.md`). No file or server loader was found (only
`camTweaks.dat`, for cameras) [I].

AI-related tweakable names in the lib: `AI_1PT5_ERROR_RANGE`,
`AI_CAN_DRIVE`, `AI_CREST_SPEED_LIMIT_R4`, `AI_PLAYER_AI_SKILL_LEVEL`,
`AI_RECALC_OPPONENTS`, `AI_SKILL_ARRANGEMENT`, `AI_SLOW_DOWN`,
`AI_SPEED_LIMIT`, `AI_SPEED_LIMITER_ENABLED`,
`CAR_SLIPSTREAMING_AI_{BETTERSLIPDISTANCE,FOLLOWWIDTH,OVERTAKEDISTANCE}`,
`CAR_BANKING_PERCENTAGE`, `CAR_DOWNFORCE_OVERRIDE`, `NASCAR_*` (skill
variance, AI skill arrangement, collision AI loss, full-assists target
skill).

Two of these were traced [R]:

- **0x278 `HUNTER_OPPONENT_SKILL_OVERRIDE`** (0x1fb3d48; list None /
  Offset / Override / Staggered) and **0x279 `HUNTER_OPPONENT_SKILL`**
  (0x1fb3d4c; −100..100).
- Despite the name, RacerManager reads them for **every** race (0x13593cc,
  0x13595c4, 0x135b098):
  - Offset gives every AI `clamp(S + N)` (a flat field);
  - Override gives every AI `clamp(N)`;
  - Staggered staggers from N.
- Ids pair with the name string that follows the id store in the name
  table builder 0x142c318 (checked on 0x278..0x27a against their ranges).
  By that rule `CAR_BANKING_PERCENTAGE` would be 0xc5, not 0xc6 as
  §8 says; the reader address there is unaffected.

**Data knobs** (asset data, no lib change):

| Where | Key | Values today | Effect |
|---|---|---|---|
| events.dat event | spread `+0xcc`, min/max `+0xc4/+0xc8` | −99 / 0 / 100 in 90 % | the stagger (§10.3); spread 0 = every AI at `S − 2`; a min floors the field |
| events.dat event | series skill min/max `+0xd8/+0xdc` | 0 / 100 mostly | clamps the series skill |
| events.dat event options | `OpponentModifierSkillLerp` (`65,100` in 696), `OpponentGripModifier` (838 events), `OpponentTopSpeedModifier` (608), `OpponentAccelerationModifier` (152), `OpponentStoppingPowerModifier` (117), `GridArrangement` (387), `SkillVariance*` (631: NASCAR, Gauntlet boss), `CollisionResponse*` | per event | opponent stat boosts that follow the series skill; skill drift |
| events.dat stream | SkillOffsetPR curve `+0x68` | empty in 94 % | PR-based skill offset |
| `mgrRacerSettings.bin` | track / type scale, offset | 6 entries | per-track skill scale |
| track settings `.bin.nct` | `NascarStartSplineSkillOffset` | 0; 20 (5 files) | §10.1 |
| | `AISplineOffsetCorneringFactor` | 1; 0 on Daytona speedway | §9 off-line cut |
| | `Driving_Style` | Classic; Aggressive on 8 Daytona files | reader 0x1376568 (not traced) |
| | `Max_Per_Frame_Dodge` | 512; 1024 Richmond | avoidance (0x12d0a6c, 0x1376568) |
| | `Constraint_Look_Ahead` | 12 everywhere | 0x1376568, 0x137ad74 |
| | `RacingLine_SplineWidth` / `_NascarSplineWidth` | 1.75 / 1.25 / 0 | 0x1376568, 0x155d26c |
| | `Banking_Adjustment_Multiplier` | 10; 15..25 on ovals | 0x1376568 |
| | `Collision_SlowDown_High/LowAssist` | 0.5 / 0.75; 0.2 / 0.5 Daytona speedway | 0x1590578 |
| | `NascarCollisionMin/MaxSkill` | 0/0; 90/100 Daytona speedway, Richmond | reader not found through this global |
| | `NascarSSAiDisadvantage(+Min/MaxSkill)` | 0; 0.98 Daytona speedway | reader not found |
| | `StartSplineEnd_Start/EndNode` | −1 everywhere | 0x155bcb0, 0xbce124 |
| | grid sizes 1..4 laps | 10/16/22/22 | sets `grid` in §10.3 |

Note on the TrackDesc pointer: readers use both `[[g]]` and `[[g]+8]` of
the global 0x1fb5590. Both are TrackDesc structs (same layout) [R]; which
is which was not traced.

### 10.8 Levers (skill)

**Correction (2026-12-10):** 0x135a134 `fmov s10,#2.0` is the tail step (0, 2, 4, … once skill reaches 0), not the stagger step; the step is 2 × k at 0x135a240/0x135a244 (`docs/details/ai-tune-details.md`, a5).

| Lever | Site | Effect | Risk |
|---|---|---|---|
| Narrow the stagger | 0x1359de4 `mov w10, #0x2a` (the 42 budget); 0x135a134 `fmov s10, #2.0` (step and fallback); 0x135a0d0 (initial −2) | e.g. 42 → 10: the field spans about 20 points instead of 84; None / Set skill only | Low: one constant each; the field gets faster on average |
| Spread per event | events.dat `+0xcc` / `+0xc4` | per-event field shape with no lib change | Low; needs a modified events.dat shipped as an asset |
| Flat field via tweak defaults | 0x1fb3d48 / 0x1fb3d4c defaults (registration 0x14e5408 / 0x14e56e8) | every AI at `S + N` or at N, every race | Low to medium; registration argument meaning [I] |
| Let skill go above 100 for None | 0x135b15c (cap 100), 0x134de88 (cap 100) | the PR curve and offsets can push past 100 | Medium: §7, the target is already the physical limit |
| Track scale | `mgrRacerSettings.bin` | per-track skill scale (e.g. ×0.85 on track 30) | Low; data |
| NASCAR start bonus | `NascarStartSplineSkillOffset` | only below 100 | None at Hard |

### 10.9 Open

- Grid order of the staggered skills (GridLayout, `GridArrangement`).
- The series-skill update after a race: answered in
  `analysis/ai-series-skill.md` §1. It is off in every PRR build (part
  `noskillcalc`).
- Which `mgrRacerSettings.bin` copy is read; track ids 22/24/30/31/41.
- The skill `+0x7c` of friend / TSM opponents: from the server's 10419
  rows, 0 on our server (`ai-series-skill.md` §2.3).
- Stream lists `+0x80`, `+0x98`; 17,329 events whose stream the scan did
  not find.
- The `Driving_Style` consumer 0x1376568. Racecraft settings and the
  1pt5 debug toggles are in `analysis/ai-racecraft.md`.

## 11. Driving leftovers (2026-12-08)

The open items of §8.5: desc `+0x4e0`, 0x1595e98, the gearbox, the
steering cap, the start, assists, wear and conditions. Static, same lib.
Car data: the 540 car files in `game/vehicles/data/` (decrypted outside the repo
with `tools/rr3_nct.py`; the tail of each file read backwards
from the last two strings, read order from `CarDesc::load` 0xc64584).

### 11.1 Desc `+0x4e0` is the car's downforce (aero) flag

- `car+0x2d8` is the car's physics-desc object; its init 0x12f4b8c
  copies the `CarDesc` fields `+0x614..+0x628` to `+0x4e0..+0x4f4`, so
  0x12f4ed8 returns **`CarDesc+0x614`**, a u32 bool in the car file just
  before five floats (read at 0xc66000..0xc660a8) [R].
- Its users: the downforce function 0xc2a0ec (no flag and no tweak 0xcf
  → no downforce), the per-node target 0x1424f7c, the slide lift
  0xbd41d0 (§8.1) and an air-brake/drag term 0xc2b418 [R].
- The five floats [R for the formula, I for the names]:
  `+0x618` / `+0x61c` = downforce as a fraction of grip at the low / high
  end (getters 0x12f4ea0 / 0x12f4ebc: grip × 80 × value); `+0x620` /
  `+0x624` = the speed range in mph over which it ramps (smoothstep in
  0xc2a1d4..0xc2a23c, speed × 0x22f / 65536 = mph); `+0x628` = a drag
  value used with the air brake (default 25, `-1` = none).
- **277 of 540 cars have the flag; all 42 NASCAR cars do** [R]. NASCAR:
  0 → 0.4 × grip from 0 to 200 mph. 32 flagged cars have zero downforce
  (`+0x61c` = 0: GT4s, 2020/2021 F1, several classics); they get the
  250 slide-lift threshold without any downforce [R].
- So on NASCAR cars the slide lift fires at 250,
  i.e. earlier than the physics penalty at 500 (§8.1) [R/I].
- Flag set by car id: none below 169; from 169 on, 277 set and 153 not
  [R]. It reads like a newer physics revision, not a class [I].

### 11.2 0x1595e98 is car-vs-car contact

- Called from 0xb158a8 for a pair of cars on the same layer (`+0x694`),
  neither a ghost (`+0x6cc`) [R]. It builds the contact (0x15964bc),
  then the response per mode: NASCAR 0x159684c (when 0xcfe478 = 9),
  0x1597af4 or 0x15974ac [R]; it records the first contact partner in
  `car+0x438` [R].
- **For each AI car in the contact, `car+0x890` = 5000 − 42.5 × skill
  ms** (0x1596430..0x15964b4, effective skill 0xbd3bb4) [R]. It counts
  down by dt in the car update 0xc287ec [R]. While it is > 0 the AI skips
  the slide lift (0xbd41c0) [R].
  - Easy 5.0 s, skill 50 2.9 s, Hard 0.75 s, skill ≥ 118 none [R].
  - So after a hit a low-skill AI keeps the throttle on through slides
    for longer [I: intended as "recover", effect on pace small].

### 11.3 Gearbox: the player's automatic, no skill

- In 0xc29310 every non-player car (`car+0x45b` = 0) gets gearbox mode
  `+0x2a0` = 0 at 0xc294ac, i.e. **the same automatic as a player on
  auto** [R]. Manual (`+0x2a0` 1/2) and
  `TWEAKABLE_TRANSMISSION_STANDARD_RACE_GEAR_SELECTION` are on the player
  branch only [R].
- The automatic (0x15a6670) picks its rule from a race setting
  (`[car+0x278]→+0x4938→+0x644`): 0x15a6314 or 0x15a5b04 [R]. Both
  shift from per-gear tables and the RPM values of the car file (§2 of
  `car-physics-data.md`) [R], with no AI input and no skill read
  (0xbd3bac / 0xbd3bb4 have no gearbox callers) [R].
- The throttle feeds the auto box (0xc2f3cc: throttle > 0.1) [R]. With
  on/off pedals the AI is either at full throttle or off, so it shifts
  like a player who is flat out or lifting [I]. Shift points themselves
  were not compared with an ideal [open].

### 11.4 The steering cap 0xc28998 does not bind in corners

Read [R], numbers [I]:

- Steering units: `car+0xa20` × (π/4) / 2048 = wheel angle (0xc283e0),
  so ±2048 = ±45°; the global clamp is 2048 (`[0x1f6f1b0]`).
- Cap = clamp(8192 × lock(v), 1, 0x555), then a low-speed factor:
  - lock(v) = `+0x604` + t × (`+0x600` − `+0x604`), t = clamp((vmax −
    v) / (vmax × (`+0x5fc` − `+0x5f8`))), vmax = top speed (`+0x4c4`) ×
    117 (mph → 1/256 m/s).
  - Car data: `+0x5f8` = 0, `+0x5fc` = 1, `+0x600` = 1 on all 540 cars;
    `+0x604` = 0 on 456 cars, 0.86..1.0 on 84.
  - 0x555 = 1365 units = **30° of wheel**. For the 456 cars the cap is
    30° up to 83 % of top speed, then falls to 0 at top speed
    (180° × (1 − v/vmax)): 9° at 95 %. For the 84 cars it stays 30°.
  - Low-speed factor: full only above ~4.5 m/s (quick cars) to
    ~12.5 m/s (0-60 ≥ 6.5 s), from `(v − 128)/4` or `/12` blended by
    0-60 time (`+0x4c8`) [R]. It only matters at the start and in
    spins.
- Needed wheel angle ≈ wheelbase / R: a 15 m hairpin ~10°, a 300 m
  sweeper at 95 % top speed ~0.5° [I]. **So the cap never binds in a
  normal corner** [I]; the AI's steering limit is the P gain (330/256)
  and the rate limit (below), not the cap.
- During the countdown the cap is divided by 1 + 40t³, t = remaining /
  3000 ms (`global+0x1f3e8`, 0x158eda0) [R].
- Rate limit: `+0xa20` moves towards the target by dt × 0x2300 / 2048
  per tick (0x158edfc) [R]: 4.375 units/ms if dt is in ms, i.e. full
  30° lock in about 0.3 s [I].

### 11.5 Race start

- **Launch: no reaction time, no random delay, no skill input** [R for
  the code read, I for "none anywhere"]. Pedals are the normal on/off
  ones; the only start-specific changes are the steering cap (§11.4) and
  the line switch below. The 1pt5 AI has one random term at the start,
  a lateral offset of `TWEAKABLE_AI_1PT5_ERROR_RANGE` × (rand − 0.5)
  (0xbce280..0xbce2cc, tweak at `global+0xfe50`), and that tweak is 0
  by default [R].
- **`start_spline` → `ai_spline`** (Classic 0x155bb7c, 1pt5 0xbce03c;
  state in `ai+0xbc` / `ai+0xd8`) [R]:
  - Switch when `body+0xf8c` > 100, or `body+0xf8c` = 0, or race time
    > 20 s [R]. `body+0xf8c` (body = `car+0x288`) is a distance in
    metres [I]; its writer was not found.
  - The new line is blended in over min(floor(100 / 8), `body+0xf90`)
    = up to 12 nodes, about 100 m (node spacing 8.0 at `[0x1f6f320]`)
    [R].
  - Some modes switch at once (race type at `global+0x10c78` in
    {1, 8, 9}, with 0xc2d7c4 "car is AI-driven") [R]; which modes
    those are is open.
  - Track keys `StartSplineEnd_StartNode` / `EndNode` (TrackDesc
    `+0x440` / `+0x444`) would gate the switch to a node range; they
    are **−1 in all 167 track settings files**, so the gate is off [R].
- Rolling start: track keys `NascarWarmUpTopSpeed` (150, or 100 on
  short layouts) and `NascarStartNodeOffset` (20..44) are set
  everywhere; `TWEAKABLE_ROLLING_START_*` look like debug overrides
  (read only in 0x144c7f0) [I]. Not traced.
- `NascarStartSplineSkillOffset` is §10.1; `NascarSSAiDisadvantage*` is
  the AI-vs-AI slipstream cut (`analysis/ai-racecraft.md` §4).

### 11.6 Assists, wear and damage

- **Assists are player-only.** Traction control (getter 0x12f1d50,
  `assists+0x4a`), brake assist (0x12f1c90, `global+0x10ca4`) and
  steering assist are applied in the player's input path 0xc31550 →
  0x115c700 → 0x115c8b0, which AI cars skip (`cbz car+0x45b` at
  0xc31570) [R].
  - The AI has no traction control: its throttle is 1 or 0 straight
    into the physics, and only the slide lift (§8.1) cuts it [R/I].
  - In BrakeEstimate, a player with brake assist above 0.3 uses
    `car+0x88c` instead of skill (0xbd40d4..0xbd4108) [R]. The AI
    always uses skill (§2.1).
- **Tyre and brake wear** (`RuleSet_Degradation`, vtable 0x1ea6858,
  update 0x100e3bc → 0x100e430 / 0x100e6a0, the
  `TWEAKABLE_CAR_DEGRADATION_*` values) tracks **one car**, picked by
  index at set-up (0x100e1c8 → 0xf01c60) [R]. That is the player's car
  [I]. **AI cars do not wear** [I].
- Damage: no path from collision damage to an AI car's performance was
  found (`ai-phase-b.md` §2.5). Correction (2026-12-09): 0xb1c8b0 is not
  `TWEAKABLE_DAMAGE_PLAYER_ENABLED`; it copies an AutoPlay skill cell
  into car 0's skill when `scripts/play_timing.txt` is active.

### 11.7 Wet, night and time of day

- `TWEAKABLE_LIGHTING_WETNESS` and `TWEAKABLE_LIGHTING_IS_RAINING` are
  read only by the lighting code 0x144b418 [R]. There is no wet grip in
  the physics or AI path that was found [I].
- Each time of day has its own track settings file. The AI keys
  (`AISplineOffsetCorneringFactor`, start keys, `Constraint_Look_Ahead`
  = 12) are the same across the times of one layout [R]. There is no
  grip key among the 125 track keys [R]. **So night or dusk does not
  change AI targets** [R/I].
- The `TWEAKABLE_AI_*` debug tweaks (`SPEED_LIMIT`,
  `SPEED_LIMITER_ENABLED`, `SLOW_DOWN`, `CREST_SPEED_LIMIT_R4`,
  `CAN_DRIVE`, `RECALC_OPPONENTS`) have no reads outside tweak set-up
  that an immediate-pattern scan finds [I]; they are not active pace
  limits.

### 11.8 Levers

| Site | Effect | Risk |
|---|---|---|
| Slide lift flag read 0xbd41d0 (`bl 0x12f4ed8` → `mov w0, #0`) | every AI car lifts at 500, like the physics; NASCAR and the other 276 flagged cars stop lifting in 250..500 | Low; AI only (the other three readers are physics and stay) |
| Car data `CarDesc+0x614` per car | turns downforce on/off for that car in physics **and** AI | High: changes the car for players too; server data, not lib |
| `car+0x890` grace (0x1596438..0x159646c) | shorter or no "keep throttle in slides" after contact | Low; small effect |
| Steering cap 0xc28998 | none needed: it does not bind | — |
| Steering rate limit 0x158edfc (0x2300) | faster wheel at corner entry | Unknown; untested whether it limits anything |
| `TWEAKABLE_AI_1PT5_ERROR_RANGE` | random lateral offset for 1pt5 cars | Adds error, not pace |
| Line blend at start (100 m, 20 s) | earlier switch to the racing line | Low; first corner only |
| AI traction control (new code in the pedal step) | partial throttle on wheelspin instead of 1/0 + lift | New code; same family as the pedal lever (§5) |
| Tyre wear for AI | none: the AI does not wear, the player does | A long race favours the AI slightly [I] |

### 11.9 Open

- What `body+0xf8c` is (writer not found), and which race types (1, 8, 9
  at `global+0x10c78`) switch to `ai_spline` at once.
- The two automatic shift rules (0x15a6314, 0x15a5b04) in detail, and
  whether full-throttle shifting costs time against a player.
- Whether damage reduces AI performance: none found (`ai-phase-b.md` §2.5, not exhaustive).
- The rolling start (warm-up speed, node offsets) and the NASCAR start
  keys.
- Collision loss timers and contact: `analysis/ai-racecraft.md` §7.

## Untested assumptions

- That a faster corner target makes the AI faster on track (and not
  just off the road). §7 makes this less likely: the target is already
  the physical limit. The bench can measure it: lap times at Hard vs
  higher skills.
- 0xc2a094, called at the end of 0xbd424c from BrakeEstimate, returns a
  value that is not used, so it does nothing [R]; side effects of
  0xd1b3b4 were not read.
