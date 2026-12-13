# AI phase B prep: partial pedals, room for new code, damage (research, 2026-12-09)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Home issue: #1548 (AI overhaul). Prep for phase B (new pedal code) and
phase C (racecraft code). Companion to `analysis/ai-pace.md`,
`analysis/ai-racecraft.md` and `analysis/ai-series-skill.md`.

**Method:** static analysis of the develified lib (`libRealRacing3.so`
md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) with capstone;
`tables/lib-code-caves.csv`, `tables/lib-patch-sites.csv`,
`tools/rr3_patch_sites.py caves` and `find`. [R] = read in the
disassembly or tables, [I] = inferred. **Nothing here is tested in
game.**

## Short answer

- **Partial pedals need only a new controller, no physics change** (§1).
  - The AI and the player write the same two floats, throttle `car+0x7f0`
    and brake `car+0x7f4`, every 16 ms physics step (62.5 Hz), and the
    physics reads them unfiltered.
  - Drive force = engine force × throttle; brake force = braking ×
    brake / 60. Both linear.
  - **Catches:** throttle ≤ 0.1 gives no drive at all (coasting with
    engine drag); throttle > 0.1 cancels the brake that step; the slide
    and launch penalties only see "pedal > 0.1", not how much.
  - **No wheel slip, lock or ABS, and no combined grip:** braking never
    costs lateral grip, so true trail braking does not exist in this
    physics. A partial brake at turn-in just slows the car less.
- **The player's assists are on/off** (§1.3): traction control cuts the
  throttle to 0 above 0.59 m/s sideways; brake assist *is* the AI's
  BrakeEstimate. Touch throttle is on/off; only a gamepad is analog.
- **The AI already matches the speed of a car close ahead, outside the
  physics** (§1.6): within 0.75 s, its velocity is pulled 4 % per step
  toward the other car's speed (at most 0.8 m/s per step), with the
  pedals on full brake. This corrects `ai-racecraft.md` §3.
- **Room for new code** (§2):
  - the caves in the table have about 900 bytes free, in small pieces;
  - **71 KB of dead EA telemetry code** (0x1d3dd60..0x1d4f844) passes
    the full no-callers check and can become new caves;
  - the pedal controller can also replace the 480-byte pedal step it
    hooks (0xbcce7c).
- **Hooks are one `bl` each** (§2.3): pedals 0xbccdc8, pace decision
  0xbccd2c, follow brake 0xbccda4..0xbccdb0, planner 0xbcecd0 / 0xbcdb84 /
  0xbce4c4. All free in the patch-sites table, except 0xbcdb24 (the AI
  bench).
- **Per-car state** (§2.4): 760 free bytes in the zero-filled tail of the
  last RW page (0x1fc7b08..0x1fc7e00), enough for 43 cars × 16 bytes.
- **Damage** (§2.5): no path from collision damage to an AI car's
  performance was found. Any stat loss would change its physics and its
  targets together (one getter).

## 1. Partial pedals and the player's assists

### 1.1 The pedal output and its path into the physics

Per physics step (fixed 16 ms: `[0x1f6d660]` → 0x5057a4 = 16) the game
loop 0xb15684 runs, for each of the 43 cars [R]:

| Step | Address | What |
|---|---|---|
| 1 | 0xc28338 | car pre-step (wheels) |
| 2 | 0xb16cd8 | pair table (`ai-racecraft.md` §3) |
| 3 | 0xc28758 → 0xc31550 | **input**: the driver object D = `car+0x710`. For an AI car (`car+0x45b` = 0) it runs the AI (0xbd336c) with output **D+0xe0 = `car+0x7f0`**. For the player, the AI runs into a shadow output D+0x108 and the controls (0x115c700) write `car+0x7f0` |
| 4 | 0xc28f90 → 0xc29310 | gearbox, then **physics**: drive/brake 0xc2ad68, lateral and slide 0xc2b810 |
| 5 | 0xc28f90 at 0xc29028 | speed match for a followed car (§1.6) |

- **The AI runs every physics step** (16 ms, 62.5 Hz) [R; the 16 as the
  step is I]. 0xbd336c walks a list of behaviours (`D+0x28+0xa0`) and
  calls each one's update (vtable +0x10) on the same output [R]; in
  normal races the list holds the 1pt5 driver (vtable 0x1e53f78, update
  0xbccc5c) [I: one entry].
- This settles the "AI update rate" open item of `ai-racecraft.md` §10:
  the 2.5 % lateral filter runs 62.5 times a second, a ~0.6 s time
  constant [I].

**Output struct at `car+0x7f0`** (written by 0xbccc5c / 0xbcce7c) [R]:

| Off | car+ | Type | Meaning |
|---|---|---|---|
| +0x00 | 0x7f0 | float 0..1 | throttle |
| +0x04 | 0x7f4 | float 0..1 | brake |
| +0x08 | 0x7f8 | float | target speed of the node that decided the brake (from 0xbd424c), only on the brake path |
| +0x0c | 0x7fc | int | steering target (read into `body+0x1b8` by 0xc31468) |
| +0x18 | 0x808 | int | followed car id, or −1 (§1.6) |
| +0x1c | 0x80c | byte | cleared by the AI; set by the physics' reverse logic |
| +0x1d | 0x80d | byte | "blocked" (`ai-racecraft.md` §3) |
| +0x1e | 0x80e | byte | on the racing line (state 4) |
| +0x20 | 0x810 | int | pedal decision 0/1/2 |

**The AI pedal step 0xbcce7c** (one caller, 0xbccdc8; Classic 0xbd3700 is
the same code) [R]:

1. default (throttle, brake) = (1, 0);
2. coast (no throttle, no brake) while the "thinking loss" timer runs
   (NASCAR collision rule);
3. brake = 1 above top speed when `car+0x699` is set;
4. decision 2 → throttle 0 (lift); decision 1 → (0, 1) (full brake);
5. on the brake path, `0xbd424c(factor 1.0)` is run again for the
   target speed (+0x08).

Only the values 0 and 1 are ever written [R].

### 1.2 What the physics does with the pedals

Drive and brake (0xc2ad68, called from the per-car physics 0xc29310) [R]:

| Rule | Site | Effect |
|---|---|---|
| Drive force only if throttle > 0.1 (and `car+0x440` = 0) | 0xc2ae04, 0xc2af74 | throttle 0..0.1 = no drive |
| Drive force = engine force × throttle | 0xc2aaf4 → 0xc2a874 (last `fmul s1, s0, s8`) | **linear** in throttle |
| Brake force only on the no-throttle path, if brake > 0 | 0xc2b088 | throttle > 0.1 → brake ignored that step |
| Brake force = braking (0x12f9b4c) × brake × 1/60, × 2 if `car+0xa5c` | 0xc2b090..0xc2b0e8 | **linear** in brake; not capped by grip |
| Brake > 0.1 at very low speed → reverse | 0xc2ae68.. | reverse logic (`car+0x80c`, `+0x494` timer) |
| Neither pedal > 0.1 → engine-braking drag (car file `+0x628`, default 25) | 0xc2b3bc..0xc2b480 | coasting slows the car |
| Force applied along the heading: `body+0x100 += heading × force` | 0xc2b57c..0xc2b5a4 | no wheel model |

Lateral (0xc2b810) [R]:

- `+0x168` grip (0xc2a2f8), `+0x16c` sideways speed, `+0x170` = |sideways
  speed| − grip.
- Above **500** (`[0x1f6fcb0]` → 0x52f910 = 500.0), 0xc2a5fc picks a grip
  multiplier and a spin term from the drive layout and **two booleans:
  throttle > 0.1, brake > 0.1** (e.g. grip × 0.85 or × 0.95, spin 0.4 /
  0.8 / 1.0) [R].
- Launch: below 8 m/s with throttle > 0.1 on some drive layouts, grip ×
  0.3 (0xc2a3cc..0xc2a428) [R].
- **No combined grip**: lateral grip does not depend on how much brake
  or throttle is applied [R].

Other readers of the pedals, all with the same 0.1 threshold [R]:
- the automatic gearbox (0xc2f3cc, `ai-pace.md` §11.3);
- 0x1588cf8 (body step: effects or sound [I]).

### 1.3 The player's assists

**Player pedals** (0x115c700, only when the car is human-driven) [R]:

- Touch: throttle = 1 or 0 (0xb131a4, 0x115ca88). **On/off, like the
  AI** [R].
- Gamepad: the trigger value, clamped 0..1, so analog (0x115ca18..) [R].
- Then 0x115cde4 (gamepad brake), and, when the AI drives the pedals
  (`car+0x459`, i.e. full brake assist), **the AI's own BrakeEstimate**
  (0xbd3fe0) [R]:
  - 1 → (0, 1) full brake;
  - 2 → (1, 0) full throttle (auto accelerate [I]).
  
  With brake assist above 0.3, BrakeEstimate uses `car+0x88c` instead of
  skill (`ai-pace.md` §11.6).

**Traction control** (getter 0x12f1d50: `assists+0x4a`, a bool) [R]:

- in 0x115cad0..0x115cb4c: if TC is on and the mode allows it
  (0xf1c43c), **throttle = 0 when |`body+0x15c`| > 150 + 450 × (1 − f)²**;
- `body+0x15c` = sideways speed (1/256 m/s; written by 0x158247c,
  `+0x154` forward, `+0x15c` sideways);
- f = 1 − 0.01 × the collision value at `body+0xf08+0x1c` (0xc4f310),
  1 normally, so the threshold is **150 = 0.59 m/s sideways**.

**Brake assist** (0x12f1c90): returns the assist level (`assists+0x2c`).
It switches the player's car to the AI's BrakeEstimate, above [R].

**Can the AI use them?** [R/I]
- TC reads only `body+0x15c`, the collision struct and a mode flag. It
  could run on an AI car unchanged, but it is a full throttle cut, much
  like the AI's own slide lift.
- Brake assist *is* the AI's code already.
- The player-only state is the assists object (global `+0x10ca4`) and the
  controller list; an AI version would take the rule, not call the
  function.

### 1.4 Signals a new controller can read

All per car, updated every step [R]:

| Signal | Where | Units |
|---|---|---|
| forward speed | `body+0x154` (previous `+0x158`) | 1/256 m/s |
| sideways speed | `body+0x15c` (previous `+0x160`) | 1/256 m/s |
| grip limit | `body+0x168` | per-step units (`ai-pace.md` §8.5) |
| sideways speed (float) | `body+0x16c` | same |
| slide excess | `body+0x170` = \|side\| − grip | same; 500 = physics penalty |
| slide grip factor | `body+0x164` | 1.0 when not sliding |
| target speed per lookahead node | `[body+0xf60]` entries (0x18 bytes, `+0x14` speed) | node speed (`ai-pace.md` §2.2) |
| braking getter | 0x12f9b4c on `car+0x298` | as the physics |
| contact grace | `car+0x890` | ms (`ai-pace.md` §11.2) |

(`body` = `car+0x288`.) There is no wheel-slip ratio or wheel lock to read:
the physics has none.

### 1.5 Sketch of the smallest controller (sizing only, no code)

**Hook:** replace the body of the pedal step 0xbcce7c (1pt5, 0xbcce7c..
0xbcd05c = 480 bytes, one caller) and its Classic twin 0xbd3700. Same
inputs: x0 AI sub-object, w2 decision (0/1/2), x3 car, x4 output. Both
ranges are free in `tables/lib-patch-sites.csv` [R].

**Inputs:**
- v = forward speed;
- the lookahead nodes, the current corner target and the decel
  (0xbd424c already walks them and returns the limiting node's target
  speed);
- the slide excess `+0x170`;
- the decision from BrakeEstimate (to keep the skill scaling).

**Outputs:** throttle and brake at `car+0x7f0/+0x7f4`.

**Rules it must respect:**
- never both: throttle > 0.1 disables the brake;
- 0..0.1 throttle = coasting with engine drag; a "partial lift" must stay
  above 0.1 or it becomes a coast;
- in a slide the physics penalty only sees > 0.1. So a partial throttle
  in a slide costs the same grip as full throttle: easing to ≤ 0.1 is the
  only way to avoid it.

**Shape:**
- brake = clamp((v² − v_t²) / (2 × d × decel), 0, 1) near the braking
  point, instead of 1;
- throttle on exit = clamp(k × (500 − `+0x170`) / 500, 0.1+, 1),
  instead of 0 at 250/500.

That is a few dozen instructions and fits in the 480 bytes it replaces
[I]. Code caves are nearly full (`rr3_patch_sites.py caves`: a few
hundred bytes free in total). 0xc2971c..0xc29810 (248 bytes), an
unreferenced copy of the speed-match code (§1.6), is a possible new cave
[I: no bl or pointer reference found].

### 1.6 Found in passing: the AI's hidden speed match

In 0xc28f90, right after the physics step (0xc29028..0xc29140) [R]:

- if `car+0x808` ≠ −1 (the followed car: the slowest car ahead with
  ttc < 0.75 s, from the AI output +0x18, written only for AI cars with
  `car+0x440` = 0);
- the car's speed is set directly:
  new speed = 0.96 × own speed + 0.04 × the other car's speed along own
  heading, change capped at 0.8 m/s per step, applied to `body+0x100`
  (velocity);
- if the change is < 0.1 (slowing, or barely speeding up), the pedals
  are set to (0, 1) full brake.

So the AI does match the speed of a car close ahead, but **by editing
its velocity outside the physics** (4 % per 16 ms step), not with the
pedals [R]. 0xc2971c is a second, unreferenced copy of the same code.
`ai-racecraft.md` §3 ("no speed matching", "readers of `car+0x808` are
outside the AI") should be corrected: the reader is this velocity edit
[R].

### 1.7 Levers (phase B)

| Lever | Site | Effect | Risk |
|---|---|---|---|
| Partial-pedal controller | replace 0xbcce7c (480 bytes) and 0xbd3700 | partial brake into corners, partial throttle on exit; no physics change | Medium: new code in place; must respect the 0.1 band and throttle-or-brake |
| Slide lift as partial throttle | inside the new controller (replaces the lift at 0xbd4218 / `ai-pace.md` §8.1) | less time lost on exit | Gains little in a slide: the penalty is on/off at 0.1 |
| AI traction control | the TC rule (sideways speed > 0.59 m/s → cut) in the controller | same as the player's TC | Low; on/off like today's lift |
| Hidden speed match | 0xc29028.. (`cmn w9, #1` / the 0.96 / 0.04 constants) | AI keeps or loses its velocity edit behind a car | Phase C (racecraft): it is the AI's real following |
| Pedal dead band | physics 0xc2ae04 etc. (0.1 constants) | — | Not needed; would change players too |

### 1.8 Open

- Whether the behaviour list (`D+0x28+0xa0`) ever holds more than the 1pt5
  driver in a normal race (another behaviour could post-process the
  pedals).
- `car+0x440`, `car+0x699`, `car+0xa5c` (double braking), `car+0xa5d`:
  what they mean.
- 0xc2a5fc's drive-layout cases in detail (desc vtable +0x20 / +0x28).
- The engine force curve 0xc4eae4 / 0xc98b20 (shape vs speed and gear).
- The tweakable cell 0x1fb77d0 behind `[0x1f70168]` (0xc28938: when > 0, a random full brake for any car, AI included, with chance value/10 per step; bss, 0 by default [I]).
- How often the hidden speed match (§1.6) fires in a race, and how much
  speed it takes off (in-game logging).

## 2. Room for new code, hook points, data and damage

### 2.1 The caves today

`python3 tools/rr3_patch_sites.py caves` (2026-12-08) [R]:

| Cave | Size | Requires | Free now |
|---|---|---|---|
| 0xe2f2b4 SetupSaleCheats | 1,112 | `rr3_debug_menu.py nosales` | 12 (0xe2f700) |
| 0x109b634 dead loader | 144 | – | 20 (0x109b6b0) |
| 0x1ac0b3c padding | 1,220 | – | 4 + 16 |
| 0x1b4ff08 padding | 120 | – | 20 (0x1b4ff6c) |
| 0x1bac8f0 padding | 80 | – | 0 |
| 0x1bb4c88 padding | 120 | – | 0 |
| 0x1c117b0 padding | 80 | – | 24 (0x1c117e8) |
| 0x1583704 physics compare (debug) | 4,004 | – | 8 (0x15846a0) |
| 0xfec9c4 benchmark table | 5,288 | – | 24 in five pieces |
| 0x9876c4 padding before .text | 2,364 | – | 4 + **320** (0x987ec0..0x988000) |
| 0x11517a4 SIMD routine | 2,452 | – | **208** (0x1151bf4..0x1151cc4) |
| 0xfedf4c benchmark table 2 | 3,148 | – | **188** (0xfeea50..0xfeeb0c) |

Total free: about 900 bytes. The AI bench (`ai-bench@v6`) uses
0xfee444..0xfeea40, and the gearbox mod the end of the 0x11517a4 cave
(0x1151cc4..).

### 2.2 New caves

**Method** [R]. A whole-`.text` scan for functions (from `.eh_frame_hdr`)
with no way in: no `b`/`bl`/`b.cond`/`cbz`/`tbz`/`adr`/`ldr`-literal
target in the range from outside it, no relocation of any type
(`RELATIVE`, `ABS64`, `GLOB_DAT`, `JUMP_SLOT`) or `.dynsym` symbol in it,
and **no `adrp` of its pages whose following `add`/`ldr` lands in it**.
This is the same check the caves table records. The first three checks
alone flag 12,269 functions (1.57 MB). The `adrp` page check removes
some: for example the run 0x19574e8..0x1959244 fails it (0x195725c →
0x19575a0). So every new cave needs this full check, not the quick one.
The existing caves 0xfec9c4 and 0x11517a4 pass it, as a control.

Candidates that pass the full check (2026-12-08) [R; meaning I]:

| Range | Size | What it is | Notes |
|---|---|---|---|
| **0x1d42ee0..0x1d4b388** | **33,960** | EA telemetry ("Pin") event builders, 124 functions: `account_type`, `campaign_id`, `challenge_id`, `client_state`, `destination_id`, … | EA's telemetry servers are gone; nothing calls these |
| **0x1d3dd60..0x1d42cd0** | **20,336** | Pin event builders, 74 functions: `game_start`, `page_view`, `mode_enter`, `mode_exit`, `milestone`, `level_name`, … | same family |
| **0x1d4b524..0x1d4f844** | **17,184** | Pin device profile and more, 41 functions: `hardware_profile`, `cpuCoreCount`, `deviceModel`, `choice_id`, … | same family |
| 0x16cca18..0x16cf4d8 | 10,944 | 42 functions, no strings | meaning not traced |
| 0x1758ecc..0x175a6ec | 6,176 | 5 functions, no strings | meaning not traced |
| 0xbdfaac..0xbe003c | 1,424 | AI module, 2 functions | in the AI code |
| 0xbdb348..0xbdb818 | 1,232 | AI times writer (`"%s%s-%s_times_%s.txt"`) | debug output, in the AI code |
| 0xbd678c..0xbd6b0c | 896 | AI module, 2 functions (calls 0xbdee8c, 0xbdf4a4) | in the AI code |
| 0xbd3cfc..0xbd3fe0 | 740 | vector helper that appends 43 entries | just before BrakeEstimate |
| 0xbaf3d8..0xbafb18 | 1,856 | debug page "Game Protocol Debugging" | debug only |
| 0xd02058..0xd02b28 | 2,768 | e-sports config loader (`/esports_configuration.txt`) | unused mode |

- The gaps 0x1d42cd0..0x1d42ee0 and 0x1d4b388..0x1d4b524 between the
  telemetry runs hold live functions; they stay.
- **Location does not matter:** `bl`/`b` reach ±128 MB, and the whole
  `.text` is 21 MB. A cave in the telemetry runs is as good as one in the
  AI code [R].
- **Unwind data:** the dead functions' FDEs stay in `.eh_frame`, as for
  the caves in the table. Code in a cave must not throw or be unwound
  through. Plain AI per-frame code does neither [I].
- **Declaring them:** each new cave becomes one row of
  `tables/lib-code-caves.csv` (range, kind `code`, what, why dead,
  `requires` empty, how checked, source note). `check` then verifies its
  bytes against the develified lib.
- **Not useful as caves:**
  - the Classic AI. It still runs in Sandbox, the car render mode and drag
    races (`ai-racecraft.md` §1);
  - the AI debug menu 0xbcd0a8 (104 bytes, called from 0x13b0518) and the
    "IsBlocked" log 0xbcca98 (168 bytes, called from 0xc29004). Both are
    small and still called.

### 2.3 Hook points

The 1pt5 update 0xbccc5c..0xbcce0c (every call is a `bl`) [R]:

| Site | Call | Arguments | Use |
|---|---|---|---|
| 0xbccd2c | BrakeEstimate 0xbd3fe0 | x0 = AI+0x160, x1 = car, x2 | wrap: read or replace the pace decision (0 throttle, 1 brake, 2 lift) |
| 0xbccd74 | steering 0xbcd288 (only when car+0x45a set) | x0 = AI+8, x1, x2 = &steer, w3, w4 = decision | wrap: steering changes |
| 0xbccd88 / 0xbccda4 | "blocked" test 0xbce3dc | x0 = AI+8 | 0xbccda4 + 0xbccdb0: the follow brake (C1: speed-matched following) |
| **0xbccdc8** | **pedals 0xbcce7c** (only when car+0x459 set) | x0 = AI, **w2 = decision**, x3 = car, **x4 = output** | **phase B: the pedal controller**. Output: `+0` throttle and `+4` brake (floats, written as one `str d0`), `+8`, `+0xc` steering, `+0x1d` blocked |

The planner 0xbcda6c (phase C) [R]:

| Site | Call | Note |
|---|---|---|
| 0xbcdb24 | follow scan 0xbcecd0 | **used by `rr3_ai_bench.py` v4–v6** (test builds). Hook the scan's entry 0xbcecd0 instead (free) |
| 0xbcdb30 | side scan 0xbcef38 | free |
| 0xbcdb64 | free intervals 0xbd1a4c | free |
| 0xbcdb84 | target choice 0xbce3e4 (→ planner 0xbd209c at 0xbce4c4) | free; overtakes and defending |

`rr3_patch_sites.py find` on 0xbccc5c..0xbcce0c, 0xbcce7c..0xbcd288,
0xbcd288..0xbcda6c, 0xbcecd0..0xbcf1c0, 0xbd209c..0xbd2700,
0xbd3700..0xbd3800 (Classic pedals), 0xbd3fe0..0xbd4600 (BrakeEstimate),
0xc2a000..0xc2bc00 (physics forces) and 0xc31550..0xc31700 (player input):
**all free**. 0xbcda6c..0xbce3e4: only 0xbcdb24 (bench). Nearby: the debug
menu's `settings` part writes the effective-skill getter (0xbd3b68 /
0xbd3b74), and the gearbox mod writes 0xc29378 / 0xc294b0 [R].

- A new pedal controller needs the target speed and the distance to it.
  BrakeEstimate returns only the decision, so the cave must redo the node
  walk of 0xbd424c, or a second hook inside 0xbd424c must save them [I].

### 2.4 Where per-car state can live

| Place | Size | Evidence | Notes |
|---|---|---|---|
| **Tail of the last RW page** 0x1fc7a99..0x1fc8000 | free: 0x1fc7aa0..0x1fc7b00 (96), **0x1fc7b08..0x1fc7e00 (760)**, 0x1fc7fa8..0x1fc8000 (88) | the loader zero-fills it (`docs/details/news-poll-details.md`). In the develified lib none of the 1,122 `adrp` uses of page 0x1fc7000 land past 0x1fc7a99 [R]. Our users: news-poll 0x1fc7b00; gearbox mod 0x1fc7e00..0x1fc7fa0 | 43 × 16 bytes = 688 fits. Zero only at load, so the code must reset it each race. `tables/` does not track data bytes yet |
| A block from `operator new` (0x1e17b40) | any | the game allocates cars with it (`mov w0, #0xaa0; bl 0x1e17b40`, 0xb00f94) | needs 8 bytes in the tail for the pointer |
| car+0x894, car+0x89c | 4 + 4 | no `ldr`/`str` anywhere has an immediate of exactly 0x894 or 0x89c; the car constructor 0xc27400 writes 0x888 and 0x890 as 32-bit | look like alignment padding, but an 8- or 16-byte access in car code cannot be ruled out [I] |

Cars: one array at `game+0x54f8`, 0xaa0 bytes each, index = (car −
base) / 0xaa0 (0xf01c60) [R]. So a 43-entry table keyed by that index
works.

### 2.5 Damage

- **Performance comes from one getter** 0x12f9c78 (used by the grip
  0x12f9e48 and braking 0x12f9b4c getters). It reads the desc stats, then
  applies two `PerformanceModifier` lists (`perf+0x18`, `perf+0x2c`,
  0x1309aa8) when `perf+0x14` is set [R]. The AI's targets read the same
  getters (`ai-pace.md` §7). **So any stat loss on an AI car, from damage
  or anything else, changes its physics and its targets together** [R].
- **Wear** (`RuleSet_Degradation`): set-up 0x100e1a0 takes one car,
  index `[mode+0xc]` through 0xf01c60, stored at `rule+0x40`. The update
  0x100e3bc → 0x100e430 / 0x100e6a0 works only on that car [R]. That is
  the player's car [I].
- **Collision damage** tables ("Average damage ratio for car: %d
  legacy/new" 0x100b9f8; "wall collision damage" 0x100c288) belong to
  `RuleSet_CollisionResponse` (NASCAR-type, `ai-racecraft.md` §7) [R/I].
- **No reader was found that turns visual damage into a stat loss for an
  AI car** [I: not exhaustive]. The post-race `CarDamageTask` (repair
  cost, `m_fDamageSeverity`) is the player's garage.
- **Correction to `ai-pace.md` §11.6:** 0xb1c8b0 is not
  `TWEAKABLE_DAMAGE_PLAYER_ENABLED`. When the AutoPlay script
  `scripts/play_timing.txt` is active, it copies the tweakable cell
  `+0xfa90` into car 0's skill (`+0x740`, `+0x73c`) [R].

### 2.6 Levers

| Lever | Site | Effect | Risk |
|---|---|---|---|
| New cave: telemetry run | 0x1d42ee0..0x1d4b388 (34 KB) | room for the pedal controller and all of phase C | Low: unreferenced, full check passed; one caves-table row each |
| New cave: AI-module dead code | 0xbdfaac, 0xbdb348, 0xbd678c, 0xbd3cfc | small helpers next to the AI | Low |
| Pedal hook | 0xbccdc8 `bl 0xbcce7c` → `bl cave` | phase B controller; can call the old pedals first | Low (one instruction) |
| Pace-decision hook | 0xbccd2c `bl 0xbd3fe0` → `bl cave` | phase A/B: read or change the decision | Low |
| Follow hook | 0xbccda4..0xbccdb0 | C1 speed matching | Low |
| Planner hooks | 0xbcecd0 (scan entry), 0xbcdb84, 0xbce4c4 | C2 overtakes, C3 defending | Medium: the bench overlaps 0xbcdb24 |
| Per-car table | 0x1fc7b08..0x1fc7db8 | 43 × 16 bytes of state | Low; reset per race |

### 2.7 Open

- The full cave check was run per range by a scratch script. The
  caves-table rows still need it per final range (and the `checked`
  text).
- What the 10,944- and 6,176-byte runs (0x16cca18, 0x1758ecc) are.
- The pedal output fields `+8` and `+0x1c`. How the physics takes partial
  pedal values: §1.
- Damage: the `RuleSet_CollisionResponse` damage consumers, and whether
  `TWEAKABLE_DAMAGE_PLAYER_ENABLED` (name ref 0x143d518, tweakable table
  0x142c318) gates AI damage.
