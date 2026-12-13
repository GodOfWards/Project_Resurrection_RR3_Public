# AI racecraft: following, passing, avoidance, contact (research, 2026-12-08)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1542. Companion to `analysis/ai-pace.md` (pace per skill, why
Hard is slow, steering, line, track data, skill sources). Tom,
2026-12-08: racecraft and pace are what the overhaul is about.

**Method:** static analysis of the develified lib (`libRealRacing3.so`
md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) with capstone. [R] = read in
the disassembly, [I] = inferred. **Nothing here is tested in game.**
Builds on `analysis/ai-lap-bench.md` §9.2 (scans, pair table).

## Short answer

- **Every car in a normal race runs the 1pt5 AI** (§1). The Classic AI
  (and its sticky offset) only runs in Sandbox, the car render mode and
  drag races.
- **It has no overtaking logic** (§4). Its only racecraft is obstacle
  avoidance (§5): it steers for the nearest gap at least a car width
  plus 2 m wide, with no preference for the inside of the next corner.
  It moves only 2.5 % of the way there per AI update, so dodges and
  returns to the line are slow.
- **It brakes fully for any car it overlaps and will reach within T**
  (§3). T is 5 s for the first 20 s of a race, falling to 1 s at 50 s.
  Following is mostly brake/throttle bang-bang, and the first lap is very
  cautious. Within 0.75 s of the car ahead, its velocity is also pulled
  toward that car's speed outside the physics (§3, correction
  2026-12-09).
- **It sees only what is ahead or alongside, where it is now** (no
  prediction). While braking it only notices cars within 0.75 m.
- **It never looks behind, so it never defends** (§6), and it never
  drafts on purpose (§4).
- **Contact** (§7): the "loss of control" timers are NASCAR settings.
  Below 5 m/s for half a second it reverses for 2 s; there is no
  respawn. After a hit, a low-skill AI keeps the throttle on in slides
  for longer.
- **The player is treated like any other car** (§8): no rubber banding
  in racecraft either.
- Skill plays almost no part in racecraft. Levers are in §9.

## 1. Which AI runs

| Rule set / mode | Factory | AI |
|---|---|---|
| `RuleSet_ClassicAI` (vtable 0x1ea64c8) | 0x1008a2c | **1pt5** when server variable `NewAIOnAllTracks` ≠ 0 (default **1**; CC does not send it) or track id 100/103/104/122/130/139–143; else Classic [R] |
| `RuleSet_AI1pt5` (0x1ea6560) | 0x1008cec | always 1pt5 [R] |
| `SandboxMode`, `CarRenderGameMode` | 0x102f038 | Classic (0xbd3490) [R] |
| Drag race | 0x100f09c → 0xbd3950 | `CarAiDragRaceClassic` [R] |

- 0x991c8c returns the track id: 0xbce9c4 special-cases ids 95–97
  (`daytona-roadcourse`) at nodes 476–519 and 98–99 (`daytona-motogp`) at
  nodes 326–369 [R]. This settles the open [I] in `ai-lap-bench.md` §9.2.
- **So in normal races every car is 1pt5** [R + default from
  `analysis/server-variables.md`]. Classic-only findings (the sticky
  offset 0x155b550, `ai-pace.md` §8.2) do not apply to normal races. The
  H2H/Hunter/NASCAR Classic vtables have no constructor reference [R].
- Both factories set the per-car follow parameters through 0xbd3bf0
  (`car+0x738`): +0x10 = 5.0, +0x14 = 1.0, +0x18 = 0.55, +0x1c = 0.1,
  +0x20 = 0, +0x24 = 1, +0x25 = 0, +0xc = 0 [R]. NASCARMode (0x1000128)
  instead sets 1.0/1.0 and copies the track settings (§5).

## 2. Order of one 1pt5 update (0xbccc5c)

**Correction (2026-12-10, #1549 site check):** the "blocked" byte is (AI+8)+0x20, and it has two meanings: the follow test sets it, and so does the steering while a stuck car reverses (state [AI+8+0xfc] = 1). The follow-brake override at 0xbccdb0 turns it into decision 1 (full brake), which near standstill becomes reverse. So a one-instruction "blocked → lift" (§9) would stop stuck cars backing out; phase A uses a 5-word version (`docs/details/ai-tune-details.md`, a4).

1. BrakeEstimate 0xbd3fe0 gives the pedal decision: 0 = throttle,
   1 = brake, 2 = lift [R: the pedals at 0xbcce7c write (0, 1) for 1].
2. Steering 0xbcd288 → lateral planner 0xbcda6c, given that decision:
   - track bounds 0xbce5cc;
   - follow scan 0xbcecd0 and side scan 0xbcef38, which fill the
     obstacle list (`sub+0x30`);
   - building the free intervals 0xbd1a4c → 0xbd1a64;
   - choosing the target offset in 0xbce3e4 → 0xbd209c;
   - the filter.
3. If the car is "blocked" (`sub+0x28`, read by 0xbce3dc) and is an AI
   car (`car+0x45b` = 0), the decision becomes **1 = full brake**
   (0xbccd94..0xbccdb0) [R].
4. Pedals 0xbcce7c: still on/off (`ai-pace.md` §7.3).

`car+0x45b` is "human-driven": set by 0xc2d804, which the game calls for
the player's car [R]. When the AI drives the player's car, it never
brakes for "blocked" and skips the start ramp (§3).

## 3. Following: when the AI brakes for a car ahead

Inputs come from the pair table (`ai-lap-bench.md` §9.2), built by
0xb16cd8 over all 43 cars. Entry `[self][other]` (24 bytes) [R]:

| Off | Meaning |
|---|---|
| +0x0 | d: distance along the line, m. Node difference × 8 (0x155cbf4; 8.0 at 0x523720, the node spacing) |
| +0x4 | lateral gap between centres, m (`car+0x1c4` difference) |
| +0x8 | sum of the two half-lengths (`car+0x288+0xed4`), m |
| +0xc | **bumper gap**, m: sign(d) × max(\|d\| − half-lengths, 0). With 1pt5, scaled down by curvature (×1/(1 + 2·Σcurv/16000)) |
| +0x10 | both cars "solid" (`car+0x6da`; cleared in car states 3–7, 0xc280e4) |
| +0x14 | time to contact, s: gap / closing speed (FLT_MAX if not closing). 1pt5 uses a heading-aware version near the car |

**Follow scan 0xbcecd0.** It looks at other cars with gap > −0.2 m and
the solid flag set. Which of them count depends on the pedal decision
from §2 [R]:

| Decision | Cars taken as obstacles |
|---|---|
| Braking (1) | only gap < 0.75 m (nearly touching) |
| Throttle or lift (0/2) | gap < 0.75 m, **or** a car ahead (gap > 0) closing with ttc < 3.5 s |

`car+0x75d` (= 0 in normal races) would add the 3.5 s rule under braking
too. Each car counted goes into the obstacle list with its lateral extent,
ttc, closing speed and d (0xbcf1c0 → 0xbd1c8c). Obstacles outside the
track bounds are dropped [R].

**"Blocked", which means a full brake (0xbcf1c0).** All of these must
hold [R]:
- own speed ≥ 5 m/s;
- ttc ≥ 0;
- d > 0.55 × half-lengths (the other car is mostly ahead);
- the other car is not pulling away by more than 7.5 m/s;
- lateral overlap: \|lateral gap\| < sum of half-widths `+0xed0`
  (car state 9 skips this);
- **ttc < T**. For AI cars, T = 5.0 s in the first 20 s of the race,
  falling linearly to 1.0 s at 50 s. The race clock is `game+0x1b24`:
  ms since the start, reset at 0xb1c834 and advanced by the frame time at
  0xb16600 [I: units].

The planner (0xbd209c, 0xbd24c0..0xbd25b4) also sets "blocked" when the
chosen path still overlaps an obstacle that is ahead and closing [R]. Once
blocked, the margin shrinks (§5).

- **Speed matching exists, but outside the physics** (correction
  2026-12-09, `ai-phase-b.md` §1.6). The follow target (`sub+0x110` →
  `car+0x808`: the slowest car with ttc < 0.75 s) goes to the output, the
  "IsBlocked" debug log (0xc28ff4) **and the car update 0xc29028**. There,
  right after the physics step [R]:
  - new speed = 0.96 × own + 0.04 × the other car's speed along own
    heading, change capped at 0.8 m/s per step, written straight into
    the velocity (`body+0x100`);
  - if the change is < 0.1, the pedals are set to full brake.
  
  This note first said "no speed matching" and that `car+0x808` had no
  reader in the AI's path; both were wrong.
- So in traffic the AI brakes fully until ttc ≥ T, then goes full
  throttle again (bang-bang), while a car closer than 0.75 s is also
  pulled to the other car's speed [I].
- **Start:** with T = 5 s, every AI car brakes whenever it will reach an
  overlapping car within 5 s. That is a large gap at racing speed, and it
  holds for the first 20–50 s of every race [I: effect]. This is a likely
  cause of the AI losing places and pace early.
- **No deliberate drafting** in normal races; see §4.

## 4. Overtaking and drafting suggestions

- **No overtake logic exists for 1pt5 in normal races** [R]. The only
  thing that moves a car off its line is the obstacle avoidance (§5).
  A "pass" happens when the planner's nearest free gap is beside the car
  ahead.
- 0x102c7a4 belongs to `RuleSet_SlipStream` (update 0x102c4d8) [R]:
  - it runs only when `TWEAKABLE_NASCAR_SLIPSTREAMING_ENABLED` is on
    (cell tweak+0x130f0, zeroed at start [R]; mapped from the tweakable
    constructor 0x142c318 [I]);
  - it picks a car ahead to tuck in behind and writes mode 1 with that
    car's lateral position into `car+0x760+0x6c/+0x70` (0xbd3cf4);
  - it holds the pick for `rule+0x448` updates (0x102cea4).
- **The 1pt5 planner overwrites that every update.** On the racing line
  (state 4), 0xbcda6c writes mode 2 with the line offset unless the debug
  switch "Follow Slip Stream Suggestions" (0x1f98458, in bss, so 0) is
  on [R]. A slipstream suggestion is never followed in practice [R].
- AI-vs-AI slipstream strength is cut by skill in the slipstream physics
  0xc4e388 (`NascarSSAiDisadvantage*`: 0.98 on 3 track-settings files,
  0 elsewhere). This applies only when neither car is the player [R].

## 5. Avoidance: how the lateral target is chosen and released

1. **Desired offset.** In mode 2, the line offset `sub+0xe8`
   (0xbcd8b8, [R]) is the blend from the grid's start spline to
   `ai_spline` plus a per-car random bias. The bias is rand − 0.5 times
   `TWEAKABLE_AI_1PT5_ERROR_RANGE` (cell tweak+0xfe50, default 0), so
   after the start it is 0: the line itself.
2. **Bounds** (0xbce5cc):
   - off the line: track edges at the car (`car+0x288+0xf7c/0xf80`);
   - on the line: the narrowest edges over a look-ahead of
     clamp(v/10000, 0.1, 1) × `C+0x64` nodes. `C+0x64` = 12 → ≈ 96 m at
     ≥ 39 m/s, through 0xbd3c74 [R; speed units I].
3. **Free intervals.** Obstacles come from the follow scan (§3) and the
   side scan 0xbcef38. The side scan takes cars inside −2 to +4 car
   lengths that overlap the car lengthwise (gap ≤ 0) or are within 0.2 m.
   They become side walls (0xbcfaf8) [R]. Positions are the cars'
   current ones, with no prediction (0xbd1c8c stores
   left/right/ttc/closing/d) [R].
4. **Planner** 0xbd209c [R/I]:
   - if the desired offset is free, keep it;
   - else go to the nearest side of the blocking interval. It needs a gap
     ≥ 2 × (own half-width + margin), and picks the closer side
     (0xbd2454) with no preference for the inside of the next corner;
   - margin `sub+0x130` = 1.0 m, so a car width plus 2 m;
   - while blocked on the line it shrinks by 0.125 m per update down to
     0.25 m (0xbce4f0..0xbce510), and is reset to 1.0 m once clear.
5. **Filter** (0xbcdc88..0xbcdcd4):
   - new offset = 0.975 × current + 0.025 × target per AI update, not
     scaled by frame time [R];
   - the AI runs every 16 ms physics step (62.5 updates/s,
     `ai-phase-b.md` §1.1), so that is a ~0.6 s time constant and ~2 s
     to 95 %
     [I: rate];
   - the per-update step cap `C+0x68` is INT_MAX (reset 0xbd3cd0) in
     normal races [R].
6. **Release.** When the obstacle leaves the scans, the desired offset is
   the line again, and the same 2.5 % filter brings the car back. The
   offset is not sticky in 1pt5: the sticky offset 0x155b550 is
   Classic [R].

Debug switches (menu 0xbcd0a8), data-initialised:
- "Improved Avoid Walls" 0x1f815d8 = 1: a feed-forward term in the
  filter, off the normal path [R];
- "Improved Follow Racing Line" 0x1f815d9 = 1: the planner marks
  "blocked" when it keeps the target (0xbd23ac) [R];
- "Fix NASCAR Startup Skill Offset" 0x1f815da = 1.

`Max_Per_Frame_Dodge` (track setting → TrackDesc+0x460: 512 in 164
files, 1024 in 3), `Constraint_Look_Ahead` (+0x458) and
`Banking_Adjustment_Multiplier` (+0x45c) reach `C+0x68/+0x64/+0x60` only
through NASCARMode (0x1000440 → 0x10002f0) [R]. `Driving_Style`
(+0x450) likewise sets the off-line factor mode (`car+0x744`) in NASCAR
mode only.

## 6. Defending

None. Both scans drop cars behind: the follow scan needs gap > −0.2 m,
and the side scan only counts cars alongside [R]. Nothing reads the
pair-table entries of cars behind for steering or pedals. The AI neither
blocks nor covers the inside [R/I].

## 7. Contact and recovery

- **Collision response** (`RuleSet_CollisionResponse`, loader 0x100ad94).
  The event parameters `CollisionResponse*` set per-car timers at
  `car+0x288+0xf08` (0x100b5d4):
  - `AiLossSteering` → +0xc;
  - `AiLossThinking` → +0x10;
  - both scaled by 100 × clamp((skill − MinSkill)/(MaxSkill − MinSkill));
  - `MinSkill`/`MaxSkill` default to the track's
    `NascarCollisionMin/MaxSkill` (0/0 on 161 files, 90/100 on 6).
- On car-car contact (0x15974ac → 0xc4f29c), if enabled (`+0x44`, set by
  NASCARMode 0x1000328), the timers become loss × impact intensity:
  - while steering loss runs, the driver skips the AI's steering
    (0xc4f370 at 0xc313b8 / 0xc3149c);
  - while thinking loss runs, the pedals coast: no throttle, no brake
    (0xc4f348 at 0xbccf28) [R].
- Whether any non-NASCAR career event carries this rule set is open. If
  none, contact costs the AI nothing beyond the physics [I].
- **Stuck recovery: a short reverse, no respawn** [R]. In the 1pt5
  steering 0xbcd288 (0xbcd380..0xbcd400; Classic 0x155b0b8):
  - if `|speed|` < 5 m/s (`car+0x288+0x154` / 256) for 500 ms (1500 ms
    when the car is player-driven), the steering state goes to 1 ("reverse")
    for 2000 ms (4000 ms player-driven);
  - it is skipped when `car+0x288+0xeac` > 0xff (not identified);
  - how the reverse flag (`sub+0x20`) reaches the pedals and gearbox was
    not traced. The pedal output's own `+0x1c` is cleared on the
    "thinking loss" coast path (0xbccf14) only.
  
  No respawn or reset to the line exists for AI cars ("Is Stuck"/"Stuck
  Timer" 0x115e128 is the player's controller debug) [R/I]. After a spin
  or an off, the AI steers back to the line point ahead (`ai-pace.md`
  §8.2) with off-track grip (`ai-pace.md` §7.1). A car facing the wrong
  way has no special case [I].
- **Contact grace** (car-vs-car contact 0x1595e98, from 0xb158a8): for
  each AI car in the contact, `car+0x890` = 5000 − 42.5 × skill ms
  (0x1596430..0x15964b4: Easy 5.0 s, skill 50 2.9 s, Hard 0.75 s). It
  counts down in the car update 0xc287ec; while it runs, the AI skips
  the slide lift (0xbd41c0, `ai-pace.md` §8.1) [R]. A low-skill AI keeps
  the throttle on through slides for longer after a hit [I].
- Skill plays no part in following, avoidance or recovery, apart from
  the contact grace above: none of the 1pt5 racecraft code reads skill
  (the 0xbd3bac/0xbd3bb4 callers are pace, slipstream, contact and
  NASCAR) [R].

## 8. Player vs AI

- **The scans treat the player like any other car**: the pair table
  covers all 43 cars; only state and the solid flag filter [R].
- Differences [R]:
  - AI-vs-AI slipstream disadvantage (§4);
  - `CollisionResponsePushoutPlayerMultiplier`, from the track's
    `NascarCollisionPlayerPushoutMultiplier` (1, or 0.4/0.8 on NASCAR
    tracks);
  - the AI driving the player's car skips the "blocked" brake.
- No rubber banding in racecraft either [R].

## 9. Levers for an overhaul (ideas, not designed)

| Lever | Site | Effect | Risk |
|---|---|---|---|
| Start-phase follow ttc 5 s → 1 s | factory constants 0x1008bc0 / 0x1008da0 (`fmov s0, #5.0`) | AI stops braking for cars 1–5 s ahead in the first 50 s | Low/medium: more first-lap contact |
| Blocked ttc T = 1 s | 0x1008bc4 / 0x1008da4 (`fmov s1, #1.0`) | lower = later braking in traffic | Medium: rear-ends |
| Follow brake = full brake | 0xbccda0..0xbccdb0 (`csinc` → 1) | replace with lift (2) or a partial brake | Low for lift (one instruction); partial brake needs the pedal rework (`ai-pace.md` §5) |
| Speed matching | new code at 0xbcf3ec (follow target known), or the pedal controller; the velocity pull at 0xc29028 (0.96 / 0.04, 0.8 m/s cap) | target the speed of the car ahead with the pedals instead of bang-bang plus a velocity edit | Medium: new code |
| Scan under braking (0.75 m only) | 0xbced04 (`cmp w3, #1`) / 0xbced24 (`b.ne`) | AI sees cars ahead under braking: can pass into corners | Medium: dive-bombs |
| Look-ahead 3.5 s ttc | 0xbcee30 / 0xbced30 (`fmov #3.5`) | earlier or later dodges | Low |
| Lateral filter 2.5 % per update | 0xbcdc88 (0.975) / 0xbcdca8 (0.025) | faster dodges and returns | Medium: twitchy steering, physics limits |
| Margin 1.0 m (shrinks to 0.25 m) | 0xbce574 (1.0), 0xbce4f4/0xbce50c | closer side-by-side racing | Medium: more contact |
| Gap side choice | 0xbd2454..0xbd2460 (nearest side) | prefer the inside of the next corner (real overtakes) | New code |
| Defending | none | read pair entries with d < 0 | New code |
| Follow slipstream suggestions | 0x1f98458 = 1, or make the overwrite at 0xbcdab8 respect mode 1 | deliberate drafting (NASCAR rule only) | Needs `RuleSet_SlipStream` and its tweakable on |
| Per-car line variation | tweak `AI_1PT5_ERROR_RANGE` (0xfe50) | cars spread over the track | Low; off-line cut `ai-pace.md` §8.3 |
| Collision loss in normal events | `RuleSet_CollisionResponse` params | contact costs the AI | Server/event data |

## 10. Open

- How often an AI car is "blocked", and how often the velocity pull of
  §3 fires. Needs in-game logging (the "IsBlocked" log 0xbcca98 exists).
  The AI update rate is answered: every 16 ms physics step
  (`ai-phase-b.md` §1.1).
- Whether career events use `RuleSet_AI1pt5` or `RuleSet_ClassicAI`
  (same result while `NewAIOnAllTracks` = 1).
- Whether any non-NASCAR event has `RuleSet_CollisionResponse` or
  `RuleSet_SlipStream`.
- The skill passed to 0x100ad94 (`w3`); the exact roles of pair entry
  +0x10 and car state 9.
- The planner 0xbd209c's mode-1 branch and 0xbcfcec (bounds clamp) were
  read only in outline.
- Tweakable names were matched to cells by their order in the
  constructor; checked for `AI_1PT5_ERROR_RANGE` only.
