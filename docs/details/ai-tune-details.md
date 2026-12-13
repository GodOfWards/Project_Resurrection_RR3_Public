# AI tune: phase A of the AI overhaul (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../ai-tune.md](../ai-tune.md). Issues #1548 (home), #1549 (spec,
decisions of 2026-12-10). Research: [`analysis/ai-pace.md`](../../analysis/ai-pace.md),
[`analysis/ai-racecraft.md`](../../analysis/ai-racecraft.md),
[`analysis/ai-phase-b.md`](../../analysis/ai-phase-b.md). Tool:
`tools/rr3_ai_tune.py` v1, check `tools/tests/rr3_ai_tune_test.py` (unicorn).

Develified lib md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`. Every site was read
with `llvm-objdump` in six read-only site checks (2026-12-10). Each check
scanned the whole `.text` for branches into the changed words (none, except
where noted) and ran `rr3_patch_sites.py find` (all free). [R] = read in
the disassembly, [I] = inferred. Nothing is tested in game.

## a1: corner-speed target per skill (BrakeEstimate)

**Develified [R]:** 0xbd416c..0xbd4180 computes `s8 = 0.5 + 0.5 × s0 / 100`
(s0 = skill), then 0xbd4184 goes on. The block has three entries: the AI
path (0xbd4140, 0xbd4144, the fall-through from 0xbd4168) and **the
player's brake-assist path** `0xbd410c b 0xbd416c` (car+0x45b set and an
assist level above 0.3; s0 = [car+0x88c], 60.0 from car creation).

**Patched:**

| Address | Develified | Patched | |
|---|---|---|---|
| 0xbd410c | `14000018` b 0xbd416c | `1415f6e7` b 0x1151ca8 | assist path to the cave copy |
| 0xbd416c | `52a85908` mov w8, #100.0 | `1c000081` ldr s1, 0xbd417c | c |
| 0xbd4170 | `1e270101` fmov s1, w8 | `1c000088` ldr s8, 0xbd4180 | E |
| 0xbd4174 | `1e211800` fdiv s0, s0, s1 | `1f012008` fmadd s8, s0, s1, s8 | E + skill × c |
| 0xbd4178 | `1e2c1001` fmov s1, #0.5 | `14000003` b 0xbd4184 | skip the data |
| 0xbd417c | `1e210800` fmul s0, s0, s1 | c, E 0.80: `3b03126e` | data |
| 0xbd4180 | `1e212808` fadd s8, s0, s1 | E, 0.80: `3f4ccccd` | data |
| 0x1151ca8..0x1151cbc | `6ea1bb81 6ea1ba5c 6ea1b800 3d800be0 ad485fe0 6ea1baf7` | the 6 develified block words | assist: develified formula |
| 0x1151cc0 | `3d8047f7` | `17ea0931` b 0xbd4184 | back |

- E = float32(`--easy`), c = float32((1 − E) / 100); the tool checks
  that `fmadd` (one rounding) gives exactly 1.0 at skill 100 and moves c
  by one ulp if not. E 0.80: 0.80, 0.92, 0.97, 1.0 at skill 0, 60, 85, 100.
- The first load segment is readable and executable, so the two data words
  can sit in the code and be read with `ldr s, label`.
- **Registers [R]:** the new block reads s0 and writes s1 and s8 (the
  develified block wrote both; d8 is saved in the prologue). w8 is no
  longer written; its next use (0xbd4184 `ldrb w8`) overwrites it. s0 is
  dead afterwards. s1 now holds c, and every later reader writes it first.
- **Cave:** the free end of the "unreferenced SIMD routine" cave
  0x11517a4..0x1152138 (`tables/lib-code-caves.csv`, requires nothing):
  `omp-leaguecard@v9` ends at 0x1151bf4, `gearbox@v3` starts at 0x1151cc4.
- The emulator test runs the AI block for E 0.70, 0.80, 0.90 at skill
  0..120, and the assist path against develified bit for bit.

## a1b: braking factor 1.0 at every skill (not in the default)

**Develified [R]:** 0xbd42a8..0xbd4304 builds `0.8 + 0.2 × k` (k reaches
1 at skill 60); 0xbd4308 `fmul s8, s8, s0` applies it. Player cars skip
the block (0xbd429c).

**Patched:** 0xbd4308 `1e200908` → `d503201f` (nop). s0 and s1 are dead
afterwards (0xbd4314, 0xbd431c write them).

## menu: Hard sets 85

**Develified [R]:** the AI Skill entry's handler 0xa68568 cycles None (−1)
→ Dead (−2) → Easy (0) → Hard (100) → None; the label is built from
name() 0xa66f68 (−1 "None", 0 "Easy", `cmp w1,#100` "Hard", −2 "Dead",
other "Adaptive") and next() 0xa67044.

| Address | Develified | Patched | |
|---|---|---|---|
| 0xa685a0 | `52800c80` mov w0, #100 | `52800aa0` mov w0, #85 | the tap on Easy sets 85 |
| 0xa67068 | `52800c80` mov w0, #100 | `52800aa0` mov w0, #85 | the label "Toggle to Hard" |
| 0xa66f88 | `7101903f` cmp w1, #100 | `7101543f` cmp w1, #85 | 85 reads "Hard" |

- The two other compares with 100 (0xa68588, 0xa67050) stay: 85 and 100
  both go to None on the next tap.
- **Other readers of the override [R]:** five getters/setters
  (0xbd3b68..0xbd3c1c); none compares with 100. The skill formula divides
  by 100 without a clamp, so 85 is an ordinary value.
- **`settings` part of `rr3_debug_menu.py` (v9) [R]:** the load stores any
  value except −2 (0xe2f374), so a saved 85 loads as Hard. A saved 100 from
  an older build loads as 100 (above the new Hard) and reads "Adaptive"
  until tapped. No change to `rr3_debug_menu.py` needed.

**What else follows skill at 85 instead of 100 [R]** (callers of the
effective skill 0xbd3bb4 and the current skill 0xbd3bac):
- simulated and invented finish times 0x1013cac, 0x101616c, 0x1016518,
  0x102136c: `slow + (fast − slow) × skill / 100` from `.rr_ai`;
- NASCAR SkillVariance 0x102ae94: drift from 85;
- Show Skill in Name 0x1337cec;
- contact grace car+0x890 = 5000 − 42.5 × skill ms (0x1595e98): 1387 ms
  instead of 750 ms;
- the A1 corner factor (0xbd4114) and the A1b braking factor (0xbd42a4,
  full from 60: no change);
- the AI-vs-AI slipstream cut 0xc4e418, 0xc4e5f4, 0xc4eb80, only where its
  D ≠ 0 (Daytona speedway files) [I].

## a2: slide lift at 500 for every AI car

**Develified [R]:** 0xbd41d0 `bl 0x12f4ed8` (downforce flag, `ldrb
w0,[x0,#0x4e0]`); 0xbd41d4 `fmov s0,#0.5`; `tbnz w0,#0,0xbd4208` keeps 0.5
for flagged cars; others get 1.0 (or 0.5 when the tweak 0xcf is set). The
threshold is that multiplier × the float 500.0 at 0x52f910 (also read by
the physics at 0xc2b89c: not changed). Speed check 0xbd424c; the AI lifts
when the slide value [car+0x288]+0x170 reaches it.

**Patched:** 0xbd41d4 `1e2c1000` fmov s0, #0.5 → `1e2e1000` fmov s0,
#1.0: flagged cars get 500 through the develified code. The flag's other
readers (0xc2a120 physics downforce, 0xc2b418 air brake, 0x1424f7c per-node
target) are unchanged. The block runs for both AI types (BrakeEstimate is
called by 1pt5 0xbccd2c and Classic 0xbd357c); human-driven cars return
before it (0xbd41b8).

## a3: first-lap follow window

**Develified [R]:** the ClassicAI factory 0x1008bc0 and the AI1pt5 factory
0x1008da0 hold `fmov s0,#5.0`, stored by 0xbd3bf0 to car+0x748 (start T0);
s1 = 1.0 to car+0x74c (end T1). The blocked test 0xbcf1c0 uses
`T = T0 + clamp((race ms − 20000) / 30000, 0, 1) × (T1 − T0)` and counts
the car ahead as blocking when the time to contact is under T.

**Patched:** both words `1e229000` → `fmov s0, #T`, T 1.5: `1e2f1000`.
fmov holds n/16 × 2^r: 1.0–1.9375 by 1/16, 2.0–3.875 by 1/8, 4.0–5.0 by 1/4.
Other knobs not patched: T1 (0x1008bc4, 0x1008da4), the 20 s start
(0xbcf2c0/0xbcf2c4), the 30 s ramp (0xbcf2b0/0xbcf2b4).

## a4: follow brake → lift

**Develified [R]:**

```
bccd88  bl   0xbce3dc            ; w0 = [AI+8+0x20] (the "blocked" byte)
...
bccd9c  cbnz w8, 0xbccdb4        ; human-driven: skip
bccda0  mov  x0, x22             ; x22 = AI+8
bccda4  bl   0xbce3dc            ; same byte again
bccda8  ldr  x3, [x21, #0x58]    ; the car
bccdac  tst  w0, #1
bccdb0  csinc w23, w23, wzr, eq  ; blocked: decision 1 (full brake)
```

Decisions [R]: 0 drive, 1 full brake (and the target speed), 2 lift
(pedal code 0xbcce7c). **The "blocked" byte has two meanings:** the
follow test sets it, and so does the steering 0xbcd288 while a stuck car
reverses (under 5 m/s for 500 ms: state [AI+8+0xfc] = 1 for 2 s; the full
brake near standstill becomes reverse in 0xc2ad68). A plain "blocked → 2"
would stop stuck cars backing out.

**Patched:**

| Address | Develified | Patched | |
|---|---|---|---|
| 0xbccda0 | `aa1603e0` | `340000a0` cbz w0, 0xbccdb4 | not blocked: decision unchanged |
| 0xbccda4 | `9400058e` | `b940fec9` ldr w9, [x22, #0xfc] | steering state |
| 0xbccda8 | `f9402ea3` | `7100053f` cmp w9, #1 | stuck reverse? |
| 0xbccdac | `7200001f` | `7a411ae4` ccmp w23, #1, #4, ne | else: decision already 1? |
| 0xbccdb0 | `1a9f06f7` | `1a800417` cinc w23, w0, ne | 2 (lift), or 1 |

- w0 still holds the byte from 0xbccd88 (the second call only read it
  again); x3 is still the car from 0xbccd94; w8, w9 and the flags are dead
  afterwards [R]. The state word is read as a word by the game itself
  (0xbcd348).
- The emulator test runs every combination of blocked, decision and state
  against the rule, and develified against "1 whenever blocked".
- 1pt5 only: the Classic AI has its own copy (0xbd35ec..0xbd35fc), not
  changed. The speed match after the physics step (0xc29138..0xc29140)
  can still brake fully.
- These words are the span `ai-phase-b.md` §2.3 kept for the C1 hook
  (speed-matched following): C1 builds on this patch.

## a5: narrower stagger

**Develified [R]** (`finaliseOpponentList` 0x13595c4):

```
k = 1; if mode not in {0xb, 0xc, 0x18}: d = grid − max(count, 3); if d >= 1: k = 42 / d   ; 0x1359de4, udiv
s13 = S − 2.0                                                                         ; 0x135a0d0
each AI slot: step = event spread (+0xcc) if set, else 2.0 × (count >= 3 ? k : 1)     ; 0x135a230..0x135a244
              s13 = clamp(trunc(s13 − step), event min, event max); skill = s13 > 0 ? s13 : tail 0, 2, 4...
```

- The 42 also steps through the "Add Random Opponents" pool (0x1359ea8,
  0x1359f84). **Lowering it is unsafe:** at 42 → 10, k = 0 on 16- and
  22-car grids (flat fields), and with k = 0 that loop can never end once
  the pool holds 3 entries [R]. 0x135a134 `fmov s10,#2.0` is the tail
  step, not the stagger step.

**Patched:** 0x135a240 `1e220100` scvtf s0, w8 → `scvtf s0, w8, #n`
(`0x1e020100 | (64 − n) << 10`): ÷2 `1e02fd00`, ÷4 `1e02f900`, ÷8
`1e02f500`. Span at S = 100 on 10 / 16 / 22-car grids: ÷2 46 / 43 / 42,
÷4 25 / 30 / 23, ÷8 18 / 17 / 23 (today about 84). The field stays in
order, with the player's skill on top. Events with their own spread
(about 10 %) and the HUNTER tweak are not changed; OMP's AI fill (k = 1)
narrows from 2 points a car to 1 (each step is truncated, so a step under
1 still moves 1 point).

## a6: off-line cut dead zone

**Develified [R]** (speed check 0xbd424c, mode 0, every car in normal
races): d = |lateral offset| (m); c = clamp(F × (d − 0.25), 0, 1) with
`fmov s1,#-0.25` at 0xbd4370 and F = `AISplineOffsetCorneringFactor` (1
on road courses); factor = 0.9 + 0.1 × (1 − c), for AI-driven cars only.

**Patched:** 0xbd4370 `1e3a1001` → `fmov s1, #-D`, D 1.0: `1e3e1001`.
The full ×0.9 cut is reached at D + 1/F (2.0 m). Mode 2's own −0.25 at
0xbd43fc (HunterMode) is not changed.

## a7: 1pt5 lateral filter

**Develified [R]** (1pt5 lateral planner 0xbcda6c, only caller the 1pt5
steering): new offset = 0.975 × current + 0.025 × target, the shares from
two mov/movk pairs (the compiler folded 0.025 as 1 − 0.975f, so they add
up to exactly 1.0).

| Address | Develified | Patched (0.05) |
|---|---|---|
| 0xbcdc88 | `5293334c` mov w12, #0x999a | `5286666c` mov w12, #0x3333 |
| 0xbcdc90 | `72a7ef2c` movk w12, #0x3f79, lsl #16 | `72a7ee6c` movk w12, #0x3f73, lsl #16 |
| 0xbcdca8 | `52999809` mov w9, #0xccc0 | `52999a09` mov w9, #0xccd0 |
| 0xbcdcb0 | `72a79989` movk w9, #0x3ccc, lsl #16 | `72a7a989` movk w9, #0x3d4c, lsl #16 |

Kept share = float32(1 − A), moved share = 1 − kept (exact), as the
compiler did. 0xbcdc88 is a branch target (0xbcdc54, 0xbcdc60, 0xbcdc80):
it stays a mov to w12. At 62.5 updates a second, 5 % reaches 95 % of a
move in about 0.9 s (develified 1.9 s) [I].

## Patch sites

`tables/lib-patch-sites.csv` rows `rr3_ai_tune.py` (variant `ai-tune-all`,
every part). `rr3_ai_bench.py`'s nearest site (0xbcdb24) does not overlap.

## Corrections to the research notes

- `ai-pace.md` §10.8 calls 0x135a134 the stagger step: it is the tail
  step; the step is 0x135a240/0x135a244. §10.3: the 42 also sets the
  Random Opponents step.
- `ai-racecraft.md` §2: the blocked byte is (AI+8)+0x20. §7: the stuck
  reverse reaches the pedals through that byte and the follow-brake
  override at 0xbccdb0. §9: the one-instruction lift is unsafe (it drops
  the stuck reverse).
- `ai-pace.md` §8.3: with dead zone D the full cut is at D + 1/F, so 1.25
  m is 0.25 + 1.
