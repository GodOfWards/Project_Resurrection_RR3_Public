# Car positions for the radar: every car's place, heading, class and progress per frame (research, 2026-12-07)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1521, the car side of the radar design #1519 (the HUD side,
`HudMinimap` and drawing, is #1520). Static reading of the develified lib
(md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`, `llvm-objdump`), on top of the
notes it names. Nothing here is tested in game. "Inferred" marks a reading
not traced to the end. §2a was measured from MP's replays on the box. No patch, no build.

`game` = `[[GOT 0x1f6d5d8]]` throughout. `car(i)` = `[game+0x5508] + i*0xaa0`.
`phys(i)` = `[car(i)+0x288]`. `R` = the OMP mode's race-order rule set,
`mode+0x178` (omp-class-position-details.md §1).

## Summary

| Q | Answer |
|---|---|
| 1. Car list | 43 cars × 0xaa0 at `[game+0x5508]` (pointers at `[game+0x5510]`); `[R+0x18]` cars in this race. The hook point with cars, progress and HUD at hand: the ranking **0x10177e4**, called every update by the rule set's update 0x1017364 (OMP: from the mode's update, 0x10022d8). `R+0x10` gives the HUD |
| 2. Position, heading | `car+0xc8`/`+0xcc` = x/y on the ground, `+0xd0` = height; i32, 1/256 m. Heading `car+0x104`, 2²⁴ per turn; forward `(−sin h, −cos h)`, right `(−cos h, sin h)`, not mirrored (measured, §2a). Remote cars: written every frame from the newest network sample (no smoothing found; see §2) |
| 3. Car size | Per car: `phys+0xed0` (half width, inferred) and `phys+0xed4` (half length, inferred), same units as the position; from the car's description. A fixed 4.5 × 2 m box is fine for a radar |
| 4. Class | As `omp-classpos@v1`: roster slot → car index with 0x12e7e4c, class = `slot+0x2e4`. AI cars have no slot: class 0. The local car has its own slot: its class |
| 5. Leave out | Index ≥ `[R+0x18]`; `car+0x6cc` set (empty grid spot or disconnected player); finished: `R+0x40[i] ≥ R+0x20`. The Time Trial ghost is not an OMP car: the OMP gate keeps it off |
| 6. Progress | `R+0x70[i]` = lap × node count + node, kept smooth across the lap line in OMP. Laps `R+0x40[i]`, node `phys+0x1a8`, nodes per lap `phys(0)+0x198`, inside the node `phys+0x1c8`. Speed: `phys+0x100`/`+0x104`, 1/256 m/s |
| 7. OMP gate | The `omp-classpos@v1` gate: 4 loads, 3 tests, no call. Cheap enough every frame. `rr3_omp.py stock` tests something else (the OMP state, plus TTC); not the one to reuse |

## 1. The car list and a per-frame hook point

- **The cars.** `[game+0x5508]` is an array of 43 `Car` objects, 0xaa0
  bytes each (mp-player-limit.md). `[game+0x5510]` holds 43 pointers to the
  same cars; the pair loop 0xb157e0 walks it. Cars past `[R+0x18]` (the
  race's car count) are not in the race.
- **The local car** is index 0 (inferred: the HUD list below has one HUD
  per local player, and the ranking gives the HUD to car indices below its
  count).
- **Who calls the ranking.** `0x1017364(R, dt)` is the rule set's update.
  For each car it updates laps (in OMP, `R+0x40[i]` and `R+0x58[i]` come
  from the remote slot's `+0x1b8`, 0x1017594), runs the per-car timers
  (`R+0x88`, 0xb8 each), calls 0x1017608 and then the ranking 0x10177e4
  (0x10175e4). 12 callers, all game modes' updates; the OMP mode
  (`P2PMultiplayerMode`) calls it at 0x10022d8 with its frame time (and at
  0x1005c74 with 100).
- **What the ranking has at hand** (0x10177e4):

  | Where | Holds |
  |---|---|
  | `R+0x8` | `game` (so `[R+0x8]+0x5508` = cars) |
  | `R+0x10` | HUD list: `u32` count of local players, then at `+0x8` the HUDs, 0x1fb0 each; HUD of car i = `[[R+0x10]+8] + i*0x1fb0` when i < count (0x1017b7c..0x1017b98) |
  | `R+0x18` | cars in the race |
  | `R+0x20` | laps in the race (a car with `R+0x40[i] ≥ R+0x20` has finished) |
  | `R+0x28[i]` | rank of car i (0-based) |
  | `R+0x40[i]` | laps done by car i |
  | `R+0x70[i]` | progress of car i (§6) |

- **Hook point for the radar.** The ranking runs every update, already in
  OMP, with every car, every car's progress and the local HUD reachable
  from `R` alone. Two places fit:
  - **The end of 0x10177e4**, after the rank loop (0x1017ba0, before the
    event post `0x12ed244(…, 10, …)`): runs every update, rank change or
    not. `R` is in x19 there.
  - **Not the `SetPosition` call** at 0x1017b30 (`omp-classpos@v1`'s
    site): it runs only when the local rank changes.

  The drawing itself belongs to the HUD's own update or draw (#1520); the
  car side can just leave a per-frame list (car index, dx, dy, heading,
  class, lap state) where the widget reads it. Which of the two runs
  later in the frame is #1520's question.

## 2. Position and heading

- **Position:** `car+0xc8`, `+0xcc`, `+0xd0`, i32, **1/256 m** (msg 12
  sends `+0xc8`/`+0xcc` and MP's replays confirm metres/256,
  omp-replays.md §8).
  - **Up is `+0xd0`.** The ground plane is `+0xc8`/`+0xcc`: msg 12 and the
    ghost recorder keep only those two, the car overlap test 0x159616c
    works in those two only, and the ghost playback writes 0 to `+0xd0`
    (0x159fb18). The pair loop's rough test uses all three (|Δ| ≤ 0x5db =
    5.9 m on each axis, 0xb15854..0xb15898).
  - The radar needs only `dx = xB − xA`, `dy = yB − yA` (in 1/256 m).
- **Heading:** `car+0x104`, i32, **2²⁴ per turn** (omp-replays.md §1.3);
  `car+0xfc` and `+0x100` are the other two angles (pitch, roll,
  inferred). Unwrapped: it keeps counting over the race; for a radar only
  `(hB − hA) mod 2²⁴` and the player's own heading matter.
- **The game's own sin/cos:** the overlap test (0x1595f40..0x1596020)
  takes a 256-entry i16 table at `[game+0x1b08]` (Q14, linear
  interpolation with the heading's bits 8..15), index `h >> 16` and
  `(h >> 8) + 0x4000 >> 8` (a quarter turn on). It then projects the
  relative velocity on `(t[h], t[h+¼])` and its perpendicular, so the
  forward axis is one of `±(sin h, cos h)`. Static reading left the sign
  and the handedness open; MP's replays settled both (§2a).

### 2a. Forward and right, measured (box, 2026-12-07)

Tom ran a read-only script on the box over the newest replay (event 9003,
The Gauntlet Season 2 Boss, Nürburgring Sprint, 3 laps, 5 cars; the
script is in the #1521 comments). For every msg 12 sample over 30 m/s it
compared the velocity's direction with the 8 sin/cos candidates, and it
summed the path's turning in (x, y).

| Result | Reading |
|---|---|
| Forward | **`(−sin h, −cos h)`**, h = `car+0x104` × 360/2²⁴ (msg 12: whole degrees). Match 1.000 on 4 cars and 0.998 on the fifth (over 30 m/s on 352..1454 samples each); next best candidate 0.37 |
| Heading vs turning | h increases when the car turns clockwise in (x, y) drawn with x right, y up (slot 1: h +1081°, path −1078° over the race) |
| Mirror | the path turned about −360° per lap in that view, i.e. clockwise, and the Nürburgring GP circuit runs clockwise: **(x right, y up) is the track seen from above, not mirrored** |

So, with h the player's heading and (dx, dy) = other car − player (1/256 m):

- forward `f = (−sin h, −cos h)`; **ahead** = `dx·fx + dy·fy`;
- right `r = (−cos h, sin h)` (f turned a quarter turn clockwise);
  **right** = `dx·rx + dy·ry`;
- the other car's heading on a car-up radar is `hB − hA` (clockwise
  positive).

The last sample of slots 0, 3 and 4 is exactly 116° (after the race,
probably a post-race reset), so the "unwrapped" heading can jump at the
end of a race; reduce it mod 360° (or mod 2²⁴ in the lib) before use.

The check rests on one track. The game's (x, y) frame is the same for
every track (one formula in the lib), so one track is enough unless a
track file is itself mirrored (none known).
- **Remote cars, rendered position.** A connected remote player's car runs
  the normal car update; its consumer 0xc29818 takes the newest network
  sample and `SetPosition` 0xc2d888 (0xc2def4) writes `+0xc8..+0xd0`,
  `+0xfc..+0x104` and `phys+0x100..` every frame (omp-contact.md, step 2).
  So the fields above **are** what the screen shows and what collisions
  use. Whether the shown car is drawn from these fields with extra visual
  smoothing was not traced (not needed: a radar at 4.5 samples a second
  of truth matches what collisions see). Samples arrive about every
  200 ms, so a remote car's position moves in steps of up to about 10 m
  at 180 km/h unless the car's own physics carries it between samples
  (inferred: it does, as the consumer only overwrites on a new sample).

## 3. Car size

- `phys+0xed0`, `+0xed4`, `+0xed8` are copied from the car's description
  (`[[car+0x278]] + 0x49b0 + 0x8ac/0x8b0/0x8b4`, 0xc2e554..0xc2e570;
  also 0xb0b078..0xb0b0b0 from `+0x525c`/`+0x5260`).
- The overlap test uses `ed0 × √2` (0x16a0a/2¹⁶) and `ed4 − ed0` with the
  heading's sin/cos (0x15960b8..0x1596168), in the same units as the
  position (1/256 m). Reading: `ed0` = half width, `ed4` = half length,
  `ed8` = height (inferred; the actual values were not read from data).
- **For the radar a fixed size is enough:** about 4.5 m × 2 m (the
  omp-collision-count.md default). The per-car fields are there if the
  design wants real proportions (two loads per car).

## 4. Class per car

Exactly the `omp-classpos@v1` path (omp-class-position-details.md §3):
`mp = [[game+0x54c0]+0x188]`; for slot s = 0..42, `slot = mp + 0x158 +
s*0x308`, skip when `byte [slot+0x1c4] == 0`, `i = 0x12e7e4c(mp, slot)`
(car index, −1 if none), class = `u32 [slot+0x2e4]`.

- **AI cars:** no roster slot, no map entry: class 0 (neutral colour).
- **The local car:** it has its own slot (`slot+0x8b` set, omp-contact.md),
  mapped like the others, so it gets its own class (the HUD's own class
  position relies on that).
- **Cost.** 43 calls of 0x12e7e4c (a map lookup) every frame is wasteful.
  The roster does not change during a race except for leavers, so fill a
  `cls[43]` table once (first frame, or when `[R+0x18]` changes) and read
  it per frame. Where to keep 172 bytes across frames is a patch-design
  question (a cave's .bss-like spare, or the rule set's own padding).

## 5. Cars to leave out

| Car | Test | Note |
|---|---|---|
| Not in this race | index ≥ `[R+0x18]` | |
| The player's own car | index 0 (inferred) | the radar's centre |
| Empty grid spot, disconnected (quitter, #774) | `byte [car+0x6cc] != 0` | in OMP `+0x6cc` means "no live driver": set for a car with no slot and for a slot with `+0x7e` (disconnected) (omp-contact.md step 2). The ranking skips these cars too (0x1017a7c, 0x1017a90) |
| Finished | `R+0x40[i] ≥ [R+0x20]` | the ranking's own test (0x1017a98..0x1017ab4). Whether a finished car stays on track (cool-down lap) or vanishes was not traced; the design decides whether to draw it |
| Lagging or no-contact opponents | collision mode `car+0x6d4` = 4/6, `+0x6da` = 0 | **shown** (#1519): the radar ignores these. Do not reuse the pair loop's `+0x6da` test |
| Left or finished slot, ghost map | rule set `+0x28` map (omp-contact.md) | ghost-mode cars of players who left; normally already `+0x6cc` |
| Time Trial ghost | not an OMP car | Time Trial is another mode; with the OMP gate (§7) its ghost never reaches the radar. Its playback (0x159fa80..) writes a `Car` (`+0xc8`, `+0xd0` = 0), so an AI-race radar would need it traced (`PlayerGhostRuleSet`) |

Retired (gave up mid-race) is the same as disconnected in OMP (the slot
leaves). Cars not yet loaded: before the first ranking there is no list
to read; during the race every index < `[R+0x18]` is a loaded `Car`.

## 6. Track progress per car (blue flag)

- **Progress** `P(i)` = `R+0x40[i] × N + node(i)`, built at
  0x1017880..0x1017890: `N` = `[phys(0)+0x198]` (nodes per lap, from car
  0), `node(i)` = `[phys(i)+0x1a8]` (the spline node msg 12 sends).
- **OMP lap-line smoothing.** A remote car's lap comes from its slot
  (`+0x1b8`, set by msg 54) and its node from its samples, so the two can
  disagree for a moment at the line. In OMP only (MP active 0xbb08cc and
  mode 24), the ranking picks lap − 1, lap or lap + 1, whichever gives the
  progress closest to last frame's (0x10178f4..0x1017964), and stores the
  result in **`R+0x70[i]`**. That is the value to use: one i32 per car,
  continuous across the line.
- **Inside a node:** `[phys+0x1c8]`, the ranking's tie-break (higher =
  ahead, 0x1017ad8). The track-distance helper **0xd1464c** turns two
  (node, sub) positions into a float: `(Δnode × 16 + (subA − subB) >> 10)
  × 3.2812` (Δnode wrapped to ±N/2 by 0xb14934). The units of `+0x1c8`
  and of the result are **not settled** (3.2812 is feet per metre, but a
  16-unit node does not match a lap of about 880 nodes; node spacing is
  probably not uniform).
- **"A lap ahead."** Car B is a lap (or more) ahead of the player A when
  `P(B) − P(A) > N / 2` (more than half a lap ahead in progress while
  physically near on the radar). That needs only `R+0x70` and `N`.
- **Gap behind, metres.** On a radar range (tens of metres) the straight
  line `√(dx² + dy²)` from §2 is exact and cheaper than the spline. For
  "behind or ahead", project `(dx, dy)` on the player's forward axis.
- **Speed:** `phys+0x100`/`+0x104` = velocity x/y, i32, **1/256 m/s**
  (msg 12 sends them; confirmed on the box, omp-replays.md §8). For a
  remote car the same fields are written from its samples every frame
  (§2). **Time gap** ≈ distance / closing speed, closing speed = the
  relative velocity projected on the line between the cars (or simply the
  other car's speed along the player's forward axis minus the player's).

## 7. OMP gate and cost

- **`omp-classpos@v1`'s gate** (and `omp-contact`'s): `[game+0x10c78] ==
  0x18` (mode 24, OMP), `oc = [game+0x54c0]` not NULL, `mp = [oc+0x188]`
  not NULL. 4 loads, 3 compare-and-branch, no call, no stack. Fine every
  frame. The ranking already tests the same mode value itself
  (0x10178e0) plus 0xbb08cc (MP active), so a hook inside the ranking can
  reuse that.
- **`rr3_omp.py stock`** tests the OMP state `[[GOT 0x1f6dac0]]+0x4cc` in
  3..8 (and, v2, a running TTC event). It is meant for building the car's
  performance record and also covers TTC; not the gate for a race HUD.
- **Per-frame cost of a radar pass** (estimate): 1 gate + up to 42 cars ×
  (a `+0x6cc` byte, 3 position/heading loads, a distance test against the
  range box) + the in-range cars' class from the `cls[]` table. A few
  hundred instructions per frame: negligible next to the ranking's own
  insertion sort.

## Open (to settle before a patch)

1. ~~Forward axis sign and handedness~~ Settled on the box, 2026-12-07
   (§2a): forward `(−sin h, −cos h)`, right `(−cos h, sin h)`, not
   mirrored.
2. ~~Units of `phys+0x1c8` and 0xd1464c's result~~ Settled 2026-12-08
   ([relative-gaps.md](relative-gaps.md) §2): `+0x1c8` = fraction into the
   node, Q14; node `+0x10` = distance from node 0, 1/256 m; 0xd1464c counts
   nodes, not metres.
3. The car size values in data (`desc+0x49b0+0x8ac..`), if the design wants
   real car sizes.
4. Whether a finished car stays on track in OMP (§5).
5. The local car is index 0 (inferred from the HUD list).
6. Where a patch keeps `cls[43]` and the per-frame car list for the widget
   (patch design, with #1520).
