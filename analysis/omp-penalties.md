# OMP collision penalties: wall slowdown and the timed OMP penalty (research, 2026-11-16)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #838. Tom, 2026-11-16: "We need to look into a way to disable
collision penalties in online multiplayer, at least the wall collision
ones." In game: a wall hit slows the car, more for a harder or faster hit.

**Method:** static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) with `llvm-objdump`. Nothing here
has been tested in game. "Inferred" marks a reading of code that wasn't
traced to the end.

## Summary

An OMP wall hit can slow the car in two independent ways:

| # | Mechanism | Where | Applies to | Can be switched off by |
|---|---|---|---|---|
| A | **Physics wall slowdown**: on a wall hit, the car's speed is cut by up to 50 % × a per-track factor, scaled by how head-on the hit is | car wall response 0x1590458, block 0x15904c8..0x15905d0 | every mode, player-controlled cars only (AI exempt) | a lib patch only (data can't do it, see below) |
| B | **OMP timed penalty** "reduced speed": any damage above `OMP_DamagePenaltyThreshold` (default 0) gives a 5 s reduced-speed penalty (`OMP_CollisionPenaltyTime`, default 5000 ms); corner cutting gives one too | `P2PMultiplayerMode` (OMP), penalty object at `mode+0x360` (0x100417c), update 0x1002710 | OMP only | data (`onlinemp.dat` `corner_cutting_penalty` 0), server variables (CC does not send them yet), or a lib patch |

**Tested in game (Tom, 2026-11-18): what players see is B.** In OMP a wall
hit shows the "reduced speed" message with a countdown, even for a light
scrape. Offline the same hit feels like normal physics, no penalty, so A is
not noticeable. Tom reports that the countdown is longer for a harder hit.
The code below gives a fixed start time per penalty type instead; see
"Penalty time (follow-up, 2026-11-18)".

## A. Physics wall slowdown (all modes)

Function 0x1590458 (car wall collision response; `x19` = car physics
context, `[x19+0x8]` = car physics, `x22` = car):

1. Gate (0x15904c8): `ldrb w8, [x22, #0x45b]`; `cbz` skips the block.
   Car `+0x45b` is written only by 0xc2d804 (`car+0x45b = flag && !autopilot`,
   46 callers, e.g. 0x1001b68 for the OMP player car): the
   **player-controlled** flag (inferred). AI cars never get this slowdown.
   0x9a5d54 must also return true (wall contact, normal in `sp+0x20`).
2. Speed `s10` = |velocity| (`physics+0x100`, 2 × i32, /256 = m/s),
   direction `v9` = velocity / speed. Only when speed > 1 m/s and the car
   moves into the wall: `s12` = dot(wall normal, direction) < 0.
3. Track factor `s13` (0x1590544..0x15905a8): starts at **1.0**. With a
   track loaded (`[[[GOT 0x1f6d648]]]`), it reads an assist level through
   0x12f1c90 on `[CGlobal]+0x10ca4`: value **1.0** → `s13 = track+0x438`
   (`Collision_SlowDown_HighAssist`), value **0.3** →
   `s13 = track+0x43c` (`Collision_SlowDown_LowAssist`); any other value
   keeps 1.0. Which assist that is (steering or braking) is not traced.
4. New speed (0x15905ac..0x15905d0):
   `speed' = max(speed × (1 + 0.5 × dot × s13), 1.0)`, written back as
   `direction × speed'` to `physics+0x100`. The direction is unchanged:
   the bounce itself is done elsewhere; this block only takes speed away.
   A head-on hit (`dot` = −1) with `s13` = 1 halves the speed; a 20°
   glancing hit loses about 17 %.
5. After the block, whatever happened in it: impact components from the
   stack arguments are subtracted from `physics+0x1d0/+0x1d4`, the wall
   timer `physics+0xeac` (`m_bWallCollisionTimer`, named by the replay
   check at 0x1584474) is reset to 0, damage (0xc2d700) and impact
   energy (`physics+0xeb0`) are applied. These are not part of the
   slowdown and are not touched by the options below.

**Track settings.** `Collision_SlowDown_HighAssist` and `..._LowAssist`
are keys 88 and 89 in the track settings key table at 0x1ed3788
(125 keys: `File_Name`, cameras, `Banking_Physics_Version`, skybox, ...).
Loader 0x141b1e0, jump table 0x523618: key 88 → `atof` → `+0x438`
(0x141b6e8), key 89 → `+0x43c` (0x141c144). Defaults from the track
description constructor 0x1419c88 (0x1419df4/0x1419e38, constant at
0x49bd50): **High 0.5, Low 0.75**. Track files are on the phone, not in
the repo, so the per-track values are not known.

**Why data can't switch it off:** setting both track keys to 0 only
covers the two assist presets; every other assist value uses the hard
1.0 in the lib. It would also change every mode, not just OMP.

### Lib patch option (A)

Branch at **0x15904c8** (the `+0x45b` load) to a cave that also skips the
block when the game mode is OMP (`[game+0x10c78]` = 0x18, as in
`omp-contact@v2`) and the server switch is on, then continues at
0x15904cc or jumps to 0x15905d4 (block skipped). One instruction
replaced, everything after 0x15905d4 (damage, wall timer) stays.
`rr3_patch_sites.py find 0x15904c8 0x15905d4`: **free**. Cave: taken
from `rr3_patch_sites.py caves` at patch time (nothing is reserved; other
patches, e.g. #831, also take caves). Untested.

## B. OMP timed penalty (OMP only)

**Penalty object** (0x50 bytes, built by 0x100417c, at `P2PMultiplayerMode+0x360`;
rebuilt on restart at 0x1001b80). Server variables read with 0x9a2530
(`ServerVariableService`, `analysis/community-screen.md`):

| Field | Server variable | Default |
|---|---|---|
| `+0x3c` | `OMP_CornerCuttingPenaltyTime` | 5000 ms |
| `+0x40` | `OMP_CollisionPenaltyTime` | 5000 ms |
| `+0x44` | `OMP_OffTrackPenaltyTime` | 0 |
| `+0x48` | `OMP_OffTrackPenaltyThresholdTime` | 0 |
| mode `+0x384` (float, 0x1001548) | `OMP_DamagePenaltyThreshold` | 0.0 |

**Trigger** (0x100344c, `P2PMultiplayerMode` vtable slot 42, `s0` =
damage, inferred): when `w1|w2` = 0, the race is running (`mode+0x170`
= 1) and `threshold < damage`, it sets `penalty+0x1` (collision pending).
With the default threshold 0, **any damage** counts, from a wall or a
car. The caller was not found (virtual call).

**Update** 0x1002710 (each frame, from 0x100240c):
- 0xf7f990: penalties are on when `omp+0x3d4` ≠ 0 and the byte at
  `[GOT 0x1f70ad8]` is 0 (inferred: a debug "no penalty" switch, #690).
  `omp+0x3d4` is **`corner_cutting_penalty`** from `onlinemp.dat`
  (loader store 0xf73768; our file: 2). It is the penalty **mode**, not a
  corner-cutting time: 0 = off, 1 = a path at 0x1002820 (not traced),
  2 = timed penalties.
- Mode 2 (0x1002e1c): collision only → `+0x40`; corner cut only →
  `+0x3c`; both → the larger; else `+0x44`. A time < 1 gives no penalty
  (0x1002e80).
- Applying it: `penalty+0x30` = time; 0xbac684(`omp+0x168`, 1, time)
  (inferred: tells the other phones, message 45 `GAME_TIME_PENALTY`);
  player car `+0x699` = 1; HUD message `GAMETEXT_OMP_PENALTY_REDUCED_SPEED`
  with the time (0xf56948). With `enable_player_penalty_ghost` (`omp+0x3de`,
  0 in our file) the car is also ghosted (mode 4).
- Car `+0x699` (read at 0x1587314): sets control mode 2 on the car's
  `+0x298` object (0x12f9b34) for the penalty's length: the reduced speed
  (inferred). At the end (0x1002f9c): `+0x699` = 0, 0xbac684(…, 0, 0).

### Ways to switch B off

1. **Data, no lib patch:** `onlinemp.dat` `corner_cutting_penalty` 0
   (by asset update, like #383). Turns off all OMP timed penalties
   (collision, corner cutting, off track). Global for everyone with the
   file, not per league.
2. **Server variables:** `OMP_CollisionPenaltyTime` 0 (collision only;
   corner cutting stays) or `OMP_DamagePenaltyThreshold` very large.
   CC does **not** answer subsync 10712 today (the variables map stays
   EA's old `vars.dat` or empty). Answering it replaces the whole map, so
   every variable we want kept must be in the answer. Global, read at
   race setup, not per room or league.
3. **Lib patch, per league:** in a cave, return 0 from the enable check
   (0xf7f990 callers) or skip the trigger at 0x100344c when the server
   switch is on. Sites free (`find 0x100344c 0x1003480`,
   `find 0x1002778 0x1002780`).

## Penalty time (follow-up, 2026-11-18)

Tom's test says a harder hit gives a longer countdown. The code does not
pass the size of the hit into the penalty time:

- **Trigger** 0x100344c..0x100347c: compares damage `s0` with the threshold
  `mode+0x384` and only sets the byte `penalty+0x1` to 1. The damage value
  is not stored anywhere.
- **Getters:** 0xf7f9b8 returns `omp+0x3d4` (`corner_cutting_penalty`, the
  mode). 0xf7f990 is `omp+0x3d4 ≠ 0 && [GOT 0x1f70ad8] == 0`, but it gates
  only the corner-cutting detection (0x1002778..0x1002c90). A collision
  flag reaches the mode switch at 0x100280c even when 0xf7f990 is false.
  This corrects the reading of 0xf7f990 in section B: the GOT byte doesn't
  stop collision penalties.
- **Time chosen** in mode 2 (0x1002e1c..0x1002e78), from fields filled once
  when the penalty object is built (0x100417c, read through
  `ServerVariableService` 0x9a2530):

  | Flags this frame | Time | HUD label |
  |---|---|---|
  | collision only | `+0x40` `OMP_CollisionPenaltyTime` (default 5000) | `GAMETEXT_TT_TIME_PENALTY_COLLISION` |
  | corner cut only | `+0x3c` `OMP_CornerCuttingPenaltyTime` (default 5000) | `GAMETEXT_OMP_CORNER_PENALTY` |
  | both | the larger of the two | label of the larger |
  | neither (off-track timer `+0x38` ≥ `+0x48`) | `+0x44` `OMP_OffTrackPenaltyTime` (default 0) | `GAMETEXT_TT_TIME_PENALTY_OFF_TRACK` |

- **Applied** only if the time is ≥ 1 and **larger than what is left** of
  the running penalty (`+0x30`, 0x1002e88). A second hit during a penalty
  never extends it unless its time is larger. The HUD call 0xf56948
  (label, `GAMETEXT_OMP_PENALTY_REDUCED_SPEED`, time) runs for each local
  HUD (list in `x2`, stride 0x1fb0).
- **Countdown:** `+0x30` minus the frame time (`w1`) each frame
  (0x1002f5c). At ≤ 0: `+0x30` = −1, 0xbac684(…, 0, 0), car `+0x699` = 0,
  and the HUD call with time 0 (0x1002f9c..0x1003040).
- **Mode 1** (0x1002820, not used: our `onlinemp.dat` has 2): shows
  `GAMETEXT_OMP_CORNER_PENALTY` + `GAMETEXT_DISQUALIFIED_CAPS` (5000 ms
  hard-coded) once. That is a disqualification, not a timed penalty.

So a longer countdown for a harder hit can only come from a different
**type** of penalty, not from the hit itself (inferred, untested):
1. A hard hit pushes the car off its line, so the same frame also flags
   corner cutting (or the off-track timer runs out), and the larger time
   wins. With the defaults the times are equal (5000 / 5000 / 0), so this
   gives a different number only if the server variables differ.
2. **The phone's cached `vars.dat`.** CC doesn't answer 10712, so the phone
   keeps the last map EA sent (`analysis/daily-races.md`). If EA set
   `OMP_CollisionPenaltyTime` and `OMP_CornerCuttingPenaltyTime` to
   different values, the two types give different countdowns.
3. Something not traced: the label on screen would tell. A collision
   penalty shows `..._COLLISION`, a corner cut `OMP_CORNER_PENALTY`.

**Check on the phone:** the HUD label and the starting number for a light
and a hard hit, and the debug menu's `server_variables` window
(`analysis/community-screen.md`), if the build still has it: the `OMP_*`
values held now.

**What this means for the off-switches** (the code above, untested):
- `onlinemp.dat` `corner_cutting_penalty` 0: the mode switch (0x100280c)
  matches neither 1 nor 2, so no penalty of any type is applied. Works
  whatever the times are.
- `OMP_DamagePenaltyThreshold` large: the collision flag is never set. Corner
  cutting and off track stay as they are.
- `OMP_CollisionPenaltyTime` 0: no penalty for a collision alone, but a hit
  that also flags corner cutting still gets the corner-cutting time.
- Any 10712 answer must also carry every other variable the phone holds
  now. No `vars.dat` is in the repo; one pulled from a phone that synced
  with EA, or the `server_variables` window, would show them.

## Wall hit or car hit (#838 step 2, 2026-11-23)

Tom (2026-11-23): no penalty for wall hits, keep car hits. Traced from the
damage to the trigger (static analysis; untested in game):

1. **Car damage** 0xc2ba64 (x0 = car, w1 = damage, x3 = the other car or
   null, s0 = a float): the debug log "Player damage: type:%s new
   damage:%d" (0x41e90c) prints `car ` (0x3ed4cc) when x3 ≠ null and
   `wall` (0x405b99) when it is null (0xc2bb20). Then it fills a payload
   `{u32 a, u32 damage, float s0}` at `sp+0x20` and notifies the car's
   listeners with event 0 (0x12ed244 at 0xc2bca4):
   - **another car (x3 ≠ null): `a` = 1**, always notified (0xc2bc74);
   - **no other car (wall, barrier, object): `a` = 0**, notified only
     when 0x157feec allows it: damage ≥ 1 and at least 2001 ms since the
     last such notice (`car+0x360` timer, `+0xc0`).
2. **Listeners:** the car's listener list is a vector of 24-byte records
   `{listener, u32 kind, u64 data}` at subject `+0x8..+0x10` (add
   0x12ed038, notify 0x12ed244: `listener->vtable[0](event, payload,
   kind, data)`). `GameModeHelper` (vtable 0x1e98500, ctor 0xf1c23c, in
   the global object at `+0x11d90`) registers with every car, kind 0 and
   data = the car's index (0xf1c0c8, called with the car array, stride
   0xaa0).
3. **Helper** 0xf1c254, kind 0, event 0: `ldp w8, w3, [payload]; ldr s0,
   [payload, #8]` and calls the game mode's slot 0x150 (thunk 0xf15104)
   with `w1` = car index, `w2` = `a`, `w3` = damage, `s0` = the float.
4. **Trigger** 0x100344c: `orr w8, w2, w1; cbnz w8, ret`. So the timed
   penalty is only ever set for **car index 0 (the player's car, inferred)
   and `a` = 0 (no other car)**, then `threshold < s0`.

**Result: a car-to-car hit never starts the OMP timed penalty**, with or
without car contact. Only non-car hits do (walls, barriers, other
objects). So `OMP_DamagePenaltyThreshold` 1000000000 (CC v6.40,
`--server-vars`) removes exactly the wall penalty, and no lib patch is
needed to keep car hits unpenalised. A penalty **for** car hits never
existed; adding one would be a lib patch (e.g. make the trigger ignore
`a`), which would also need a new threshold, since the server threshold
then blocks both.

Not traced: whether a remote OMP car (solid with `omp-contact@v2`) reaches
0xc2ba64 with x3 set (assumed: the same car-vs-car path), and what the
float `s0` is (the impact, inferred; it is what the threshold compares).

## Answering 10712: what the other server variables do (2026-11-18)

Written when the threshold option was chosen (corner cutting must stay;
Tom, 2026-11-18). Static analysis, untested.

- **How the threshold is read:** at race setup (0x1001508..0x1001548),
  through the float getter 0xc371c8. The default 0.0 is turned into a
  string, looked up with `GetString` 0x13c2654 and parsed back. The
  corner-cutting and off-track paths don't read it.
- **What the lib reads:** about 120 keys through three getters (int
  0x9a2530: 134 calls, float 0xc371c8: 6, string 0x13c2654: 27). Groups:
  ads (`ADS_*`), ping servers (`PingServer*`), OMP (`OMP_*`: penalty times
  and threshold, `OMP_MatchmakingTimeoutMS`, `OMP_ScheduleOffset`,
  `OMP_LoanCarIndexMap`, ...), Time Trial penalties (`TT_*`), kill
  switches (`Maintenance_KillSwitch`, `HelpShift_KillSwitch`,
  `QuestUnlockSystem_KillSwitch`), Community links, LTS, RRTV, quests,
  shop. Every key has a default in the lib. The keys were found from the
  nearest string before each call; the default values were not read
  reliably.
- **What clearing changes:** a 10712 answer clears the map before filling
  it (community-screen.md). A phone that never got a 10712 reply already
  runs every key on its default. Before CC v6.40 that was every phone,
  unless it kept a `vars.dat` from EA's server or from the community
  server before ours (what that server sent is not known). So an answer
  with only `OMP_DamagePenaltyThreshold` changes nothing else on such a
  phone. On a phone with a cached map, it drops those values back to the
  defaults (inferred: the same state as a fresh install).
- **Testing on one phone, no server change:** the debug menu's
  `server_variables` window (0x13c2e98..0x13c3190) has
  `Add new Server Variable (Local Only)`. Adding
  `OMP_DamagePenaltyThreshold` = `1000000000` and racing OMP should give no
  wall penalty while a corner cut still gives one. The same window shows
  the `OMP_*` values a phone holds (the countdown question in "Penalty
  time"). Whether the window is reachable in our trimmed debug menu is not
  checked.

## Server switch per league (design question)

`omp-contact` gets its switch from StartMatch field 6 (`omp+0x41c`, only
fields 3–6 are copied, 0xf7af84). A penalty switch could:
- use bits of field 6 (bit 0 contact, bit 1 no wall slowdown, bit 2 no
  timed penalty). `omp-contact@v2` tests `≠ 0`, so it would need a
  version that tests bit 0 first; or
- find another reply field that reaches the OMP object (not traced).

Overlap with the Design session "NASCAR: collisions on by default":
`RuleSet_CollisionResponse` (0x100ad14, `CollisionResponse*` and
`NascarCollision*` keys from the event and track) is built only by
`NASCARMode` (0xfffd1c). It is not part of OMP and not changed here.

## Open questions

- ~~Which one Tom sees~~: **B** (Tom, 2026-11-18; see Summary).
- Why the countdown is longer for a harder hit: the HUD label and start
  number for a light and a hard hit, and the phone's `OMP_*` server
  variables (see "Penalty time").
- The assist read by 0x12f1c90 and the values 1.0 / 0.3 (likely the
  steering or braking assist presets).
- Whether OMP events have damage on (B needs damage > threshold).
- Mode 1 of `corner_cutting_penalty` (0x1002820).
- Whether the debug `server_variables` window is reachable in our builds.
- ~~The caller of slot 42 (0x100344c) and its `w1`/`w2` arguments~~:
  traced, see "Wall hit or car hit" (`w1` = car index, `w2` = 1 for a car
  hit, 0 for anything else).
