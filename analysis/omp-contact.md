# OMP contact: why `omp-contact@v1` gives no collisions (research, 2026-11-16)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #471. Patch: `tools/rr3_omp_contact.py` v1 (`omp-contact@v1`, PR #736),
docs [../docs/omp-contact.md](../docs/omp-contact.md). Earlier research:
[online-multiplayer.md](online-multiplayer.md), sections "Remote cars never
collide", "Follow-up" and "Server switch for contact".

**Method:** static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) with `omp-contact@v1` applied (the
b57 lib's bytes at these addresses). Nothing new was tested in game.
"Inferred" marks what the code suggests but was not followed to the end.

## The test (Tom, 2026-11-15, #471)

Two phones (members 1000, 1001) on PRR b57-stable signed with Tom's key.
CC v6.12 answered StartMatch with field 6 = 1 (`contact on`) to both,
in two matches. The cars passed through each other, and the other car
looked **see-through, as in a normal OMP race**.

Tom's APK (`rr3-work\out\rr3-b57.apk`, md5 `12ed2ac8…`) holds the lib
`b46b1bcc921b694f0d0a8e040a186ee4`: the b57 lib with `omp-contact@v1`
(2026-11-16). The wrong-lib hypothesis is out, assuming the phones were
installed from that APK.

## Short answer

**The OMP race mode switches contact off a second way, which v1 does not
touch.** Each frame, the anti-griefing rule set `RuleSet_P2P_AntiGriefing`
sets the **collision mode of every other player's car to 6** (4 for a
lagging one). Modes 3–7 clear the car's `+0x6da` byte, and the pair
loop skips any car with `+0x6da` = 0. That check comes before the
`+0x6cc` checks and the pair check that v1 changes. So no pair with a
remote player's car ever reaches the v1 code, whatever field 6 says.

**Update (step 2, 2026-11-16):** in OMP a *connected* remote player's
car is **not** network-controlled (`+0x6cc` = 0). Only a disconnected
player's car is. So v1's `+0x6cc` changes don't matter for connected
players, and the rule set's mode is the **only** thing ghosting them.
The remote car's position is written from the relayed samples each frame
through `SetPosition`. See "Step 2" below.

**The see-through look comes from the same mode (step 3, likely).** The
car's collision mode sets its draw opacity: 6 gives a distance-based
fade, 4 gives 0.5, and 0 gives fully solid. See "Step 3" below.

## What v1's side does (all as designed)

- **Field 6 reaches `omp+0x41c`.** Reader 0xce76a8 stores reply fields
  3–6 at R+0x20..+0x2c (stack 0x240..0x24c). Both StartMatch callbacks,
  0xf7acd4 (at 0xf7ad80) and 0xf7b004 (at 0xf7b0b0), call 0xf7af54 with
  `omp+0x3f0`. That copies R+0x20..+0x2f in one 16-byte store
  (0xf7af84), so field 6 lands at `omp+0x41c`. No other store to
  `omp+0x41c` in the OMP code (0xf60000..0xf90000).
- **The game mode is 0x18 in OMP:** `[game+0x10c78]` = 24 (online
  multiplayer, `analysis/debug-menu.md`). The force-scale code at
  0x1597618 checks the same value.
- **The pair check's earlier gates pass for a network car** (0x1595e98,
  before the patched 0x1595ee4):
  - `+0x694` must be equal on both cars. Its only store is a clear
    (0xc27640).
  - 0xbd723c is a global debug byte (0x1f984ec), the same for every pair.
  - `+0x69c`: the pair is skipped only when both cars are above 2000.
    This is a timer that the per-car tick 0xc28338 adds to (0xc28670).
    That tick returns at once for a network car (0xc28364), so a remote
    car's timer doesn't grow.

## The anti-griefing rule set

- **Created by the OMP race mode setup** 0x1000ec0 (callers 0xb2f744,
  0xbb255c), at 0x1001420..0x1001478. It is a 0x58-byte object, vtable
  from GOT 0x1f6f568 (= 0x1e49d88, typeinfo name
  `24RuleSet_P2P_AntiGriefing`), registered under the name
  `p2p_anti_griefing` (0x3e6b83), with:
  - `+0x38` = `[game+0x54c0]` (the online MP object);
  - **`+0x50` = 6** (0x1001468, 0x1001474): its default collision mode.
- **It is skipped only when the byte 0x1f9fae0 is set**
  (`[GOT 0x1f70ad0]`, checked at 0x1001400). That byte's only store is
  0xd007ac, in the startup reset 0xd00334, which stores the same w24 as
  the bytes next to it. The value is inferred to be 0 (a debug switch).
  So in normal play the rule set is created for every OMP and P2P race.
- **Tick 0xb2bdfc** (vtable slot 0x1e49dd0): it runs only while the MP
  state 0x12e7824 is non-zero (0xbb08cc). For each car in its list
  (`+0x40..+0x48`, set by 0xb2bdb8), it finds the room slot by car
  `+0x49c` (0x12e7f0c, 0x12e6524):
  - no slot (AI): skipped. A slot with `+0x8b` set: skipped (inferred:
    the phone's own slot, which keeps its race-start mode 0).
  - Slot state 0x12ecd88 is the **connection quality**: 0 = fine;
    1 or 2 = lagging (time since the slot's last packet, `+0x8`, over
    1000 ms, or latency `+0x64` over 301 ms; worst level kept in
    `+0x70`); 3 = no data for over 1000 ms (`+0x18`); 0 when `+0x8b` or
    `+0x8c` is set.
  - A car whose slot left or finished (`+0x7c/+0x7d/+0x7e`), or whose
    slot state is 2, may be put in the rule set's ghost map (`+0x28`).
    This applies when `[car+0x288]+0xec8` is set and `+0x1ac` ≥ 3.
  - Then: mode **4** when the car is in the ghost map, when its slot state
    is 1 (lagging), or when `enable_opp_penalty_ghost` (`omp+0x3dd`) is set and
    0x12ecfbc(slot) is true. **Else mode `[this+0x50]` = 6** (0xb2c050).
  - `SetCollisionMode(car, mode)` 0xc280e4 (0xb2c058), **every frame**.
- **`SetCollisionMode` 0xc280e4:** writes `+0x6d4` = mode and sets
  `+0x6d9`/`+0x6da` to 1. For modes 3..7 it then clears **`+0x6da`**
  (0xc28118). Mode 1 also sets `+0x6db`; mode 8 has its own branch.
- **Pair loop** 0xb157e0: `cbz w9` on `+0x6da` for car A (0xb15810) and
  car B (0xb1584c). These two checks are not changed by v1, and they run
  before the pair check 0x1595e98. So with mode 6 (or 4) on every remote
  player's car, no pair with a remote car is ever checked.

So develified OMP has two layers of ghosting: `+0x6cc` (network car;
removed by v1 when field 6 is set) and the rule set's mode 6 (not
touched). Either layer alone stops all contact.

## The see-through look (inferred)

0x159bea4 (called from 0x159be2c) reads the car's collision mode `+0x6d4`
and writes a float at `[x0]+0x5318` (0x15787c4). Jump table 0x52f91c,
modes 1..7:

| Mode | Value |
|---|---|
| 0, 8, others | 1.0 |
| 2, 3 | 1.0 (0x159bee0, 0x159bf1c) |
| 4, 5 | 0.5 |
| 6 | Distance-based (0x159bf24): from the distance to the nearest car that has no `+0x6cc` and has `+0x6da` set (0x159bf9c), between 3000 and 20000 (or 6000 and 90000, by the event at car `+0x63c`/`+0x634`). Not negated. |
| 1 | The same, negated (0x159bf28 with w8 = 1). |
| 7 | From `+0x848` (a timer up to 1999). |

A step 1 "correction" said this runs only for the phone's own car,
because 0xc29b18 skips network-controlled cars. That was wrong: connected
opponents are not network-controlled (step 2), so it runs for them. Step 3
traces the value to the draw: it is the car's draw opacity (likely).

## What a fix would need (sketch, not designed)

A separate patch session (`omp-contact@v2`). After step 2, the mode
change below is likely **all** v2 needs for connected players; v1's five
sites are not needed for them (they only act on network-controlled cars)
and are harmless:

- **Rule set mode:** replace `ldr w1, [x19, #0x50]` at **0xb2c050** with
  a branch to a cave: when the game mode is 0x18 and `[omp+0x41c]` ≠ 0,
  use mode **0** (solid, contact), else `[x19+0x50]` as now. Mode 4 for
  cars in the ghost map (players who left, penalties) and for lagging
  slots (state 1) stays as it is. Whether a lagging player should also
  get contact is a design choice: with our relay latency, state 1 may be
  common (latency over 301 ms), so testers could still see ghosts.
  The check runs every frame, so a later non-contact race goes back to 6.
  - Alternative: patch the default 6 in the constructor (0x1001468). It
    is simpler, but it runs once per race setup, so it would need the
    switch set before the race mode is built. Not checked.
- **Cave space:** v1 uses 0xfed000..0xfed080, and #639 starts at 0xfed080.
  Use `rr3_patch_sites.py caves` and `find` on 0xb2c050.
- **To check in the patch session:** that mode 0 on a remote car doesn't
  change anything else that `+0x6d4` drives (0xc2a034 mode 5, 0x1345b38
  mode 2, 0x115d2ac modes 1/3); and what 0xc2813c
  (`+0x2a4` == 1) does for mode 0.
- **Force scale (45%):** v1's `force_scale` scales when either car has
  `+0x690` or `+0x6cc` set. A connected remote car has `+0x6cc` = 0, so
  player-vs-player hits get the 45% only if `+0x690` is set on one of the
  cars, which is not known. Otherwise they get full force. The v2 cave
  could key the scale on the switch instead.

## Not traced / open

- Where a remote car's position is written: answered in step 2.
- Where opponents are drawn see-through: answered in step 3 (likely).
- Whether the rule set's car list (`+0x40`) is every race car (inferred
  from 0xb2bdb8 copying a begin/end pair).
- The value at 0x1f9fae0 in a running game (inferred 0).

## Step 1: a remote car's position (research, 2026-11-16)

Question (Tom, 2026-11-16): before designing v2, is a remote car's
position, as read by the collision code, kept up to date? The pair loop
compares `+0xc8/+0xcc/+0xd0` (0xb15854..0xb15898), and the overlap test
uses `+0xc8/+0xcc` (0x159616c), `[+0x288]+0x100/+0x104` and the size
`[+0x288]+0xed0/+0xed4`.

**Answer: not found statically. Not settled.** (Answered in step 2.)

What was established:

- **Every per-car update skips a network car** (`+0x6cc`):
  - the race tick 0xb15684's per-car calls 0x1585a2c, 0xc28338 (physics
    and the `+0x69c` timer), 0xc28758 and 0xc28f90;
  - the once-per-tick 0xb16cd8 (0xb16e04);
  - 0xc29b18, 0xc2c41c, 0xc2d000, 0xc2d0b0 and 0x1587000.

  So nothing in the normal car update moves a remote car.
- **The sample queue** (handler 0xbab894, called from the dispatcher
  0xbafca0 at 0xbb0378): each `GAME_POS_UPDATE` appends a 0x60-byte
  sample to the vector at car `+0x38/+0x40/+0x48`. Layout:

  | Offset | Content |
  |---|---|
  | +0x00 | valid byte, set to 1 |
  | +0x04, +0x08, +0x0c, +0x10, +0x1c, +0x24 | i16 values widened to i32 |
  | +0x14, +0x18 | u32 (position, inferred) |
  | +0x20 | u32, or an i16 scaled by 46667.0 (by `[ctx]`) |
  | +0x38, +0x39 | the two flag bits |
  | +0x40 | the handler's w3 (12 from this caller) |
  | +0x48 | arrival time (0x1462744) |
  | +0x50 | 0 |
  | +0x58 | sender's time |

  After appending, the handler calls the virtual function `+0x38` of
  `[ctx+0x40]` (0xbabcf4..0xbabd00). That is the likely consumer; its
  class was not identified.
- **Only the handler indexes the queue** by car number
  (`[game+0x5508] + i*0xaa0`, then `+0x38/+0x40`). No other code was
  found reading it, by field pattern (`+0x14/+0x18/+0x1c/+0x48` of one
  base) or by two-sample interpolation offsets.
- **Writers of car `+0xc8`** checked and ruled out:
  - `SetPosition`-like 0xc2d888 (sets `+0xc8..+0xd0`, `+0xfc..+0x104`
    and `[+0x288]+0x100..`): callers are debug keys (0x109e25c), setup
    and resets (0xcffbb0, 0x101fabc). **Correction (step 2): 0xc2def4
    is the network sample path, not a reset;**
  - the ghost-replay playback 0x159f490 (0x159fb20): replay records;
  - the car-list builder 0xb117dc.

  The 100 or so other `+0xc8` stores were not checked one by one.

**What this means for v2:** the mode fix (0xb2c050) is needed in any
case, but it may not be enough. If the remote car's `+0xc8` is stale
(for example still at the grid), the pair loop's distance test fails and
cars still pass through each other. If it is current, v2 needs only the
mode fix. Static analysis did not settle it. The remaining routes:
- name the class behind `[wifigame+0x40]` (where the WiFi game object
  stores it) and read its `+0x38` method;
- or trace the draw path of a car, which must read the remote car's
  shown position from somewhere.

## Step 2: the sample consumer, by the listener route (research, 2026-11-16)

Tom (2026-11-16): follow the listener the position handler notifies.

**The listener is a dead end.** The handler's context is the sub-object
`netmgr+0x168` of the online MP manager (`[game+0x54c0]`, built at
0x14044e0 by 0xbb0bcc; the context is set by 0xbae488). So
`[ctx+0x40]` = `netmgr+0x8`, a secondary base. Its vtable is
`[GOT 0x1f6fb88]+0x108` = 0x1e529c0, and its method `+0x38` is 0xbb09b0
→ 0x1464470 → 0x146a53c, a network-clock getter. It does not read the
queue.

**The consumer: 0xc29818** (a car method). It is found by its loop over
car `+0x38/+0x40` in steps of 0x60 and has one caller, 0xc29210, in the
per-car update **0xc28f90**. For each sample it:
- sets the age `+0x34` = clamp(`[car+0xc0]` − sender time, ±30000), or
  adds dt for an already-seen sample;
- sorts the queue (0xc2fab4) and drops the samples it no longer needs
  (memmove 0x1e17e60);
- when the car is driven (`+0x459`/`+0x45a`, and `+0x45b` or the global
  `[GOT 0x1f6f930]`), applies the newest one:
  - 0xc2db7c copies it into the second physics state `[car+0x290]`
    (sample +0x0c → `+0x100`, +0x04 → `+0x180`, +0x20/+0x24 → `+0x134`
    and others);
  - the sample is copied to `car+0x50..+0xa0`;
  - 0xc2de10 then calls **`SetPosition` 0xc2d888 at 0xc2def4**, which
    writes `+0xc8..+0xd0`, `+0xfc..+0x104` and `[car+0x288]+0x100..`.
    These are exactly the fields the pair loop and the overlap test read.

**0xc28f90 returns at once when `+0x6cc` is set**, so the consumer runs
only for cars that are *not* network-controlled. Remote cars move on
screen in OMP, so a connected remote player's car must have `+0x6cc` = 0.
The code agrees:

- **The OMP race mode is `P2PMultiplayerMode`.** The online MP manager's
  method 0xbb24d8 allocates 0x388 bytes and calls 0x1000ec0
  (0xbb255c), whose vtable comes from GOT 0x1f74348 = 0x1ea5808,
  typeinfo `18P2PMultiplayerMode`. The same constructor creates the
  anti-griefing rule set.
- **Its method 0x1001cbc** (vtable slot 0x200) goes through cars 0..42.
  It sets `SetNetworkControlled(car, [slot+0x7e])` for a car with a room
  slot (0x12e68e0), and 1 for a car without one (0x1001d3c). The other
  OMP writers (0x1001f80 in 0x1001d8c, slot 0x1f0; 0x100394c) also set 1
  only when `[slot+0x7e]` is set.
- **`[slot+0x7e]` = disconnected** ("Peer Disconnected", 0xbb6fb8; also
  0xbb007c, 0xbb3a6c, 0xff3ce8; online-multiplayer.md "OMP results
  row"). The "player left" handler 0xbade68 sets network control at
  0xbadfd0 only for such a slot.

So in OMP, `+0x6cc` means "no live driver": an empty grid slot or a
disconnected player. **A connected remote player's car runs the normal
car update, its physics included, and takes its position from the
samples every frame.** The earlier reading
(online-multiplayer.md "Remote cars never collide": "on every phone,
every other player's car is network-controlled") holds for the local
WiFi mode (0x100fc84 marks cars 1..3 by local index), not for connected
OMP players. Not traced: when slot 0x200 (0x1001cbc) is called. The
conclusion rests on the consumer's gate and on remote cars moving on
screen.

**Consequences for v2:**
- The collision position of a remote car is live: written by
  `SetPosition` from each newest sample, on top of its own physics. The
  step 1 worry (a stale position) does not apply (inferred from the code
  path, not tested).
- **The only gate left for connected players is the rule set's mode**
  (6, or 4 when lagging), which clears `+0x6da`. With mode 0, the pair
  loop and pair check are reached as for two local cars, with no v1
  change needed.
- Contact is still one-sided and late. Each phone pushes the remote car
  in its own physics, then the next sample (`SetPosition`) puts it back
  where its owner says it is. So a hit moves your car, and the other car
  snaps back (inferred).
- Force scale: see "What a fix would need".

## Step 3: the see-through look (research, 2026-11-16)

Tom (2026-11-16): look into the see-through look. The other car looked
see-through in the contact test, as in every OMP race.

**Answer (likely): the collision mode that the anti-griefing rule set
sets also sets the car's draw opacity.** Mode 6 fades an opponent as it
gets close to you, mode 4 draws it at half opacity, and mode 0 draws it
solid.

- **The chain runs every frame for a connected opponent:**
  - 0xb150d0 (per-frame, callers include 0xb16630 and 0xb0fcdc) calls
    0xc29b18 at 0xb1522c;
  - 0xc29b18 skips only network-controlled cars, which a connected
    opponent is not (step 2), and calls 0x159bd70 at 0xc29b58;
  - 0x159bd70 always ends with `b 0x159bea4` (0x159be2c), passing
    x0 = `[car+0x278]`, x1 = the car, x2 = the car array, w3 = the car
    count (`[game+0x10c84]+1`).
- **0x159bea4 turns the car's mode `+0x6d4` into a float at
  `[[car+0x278]]+0x5318`** (store 0x15787c4), table above:
  - modes 0, 2, 3, 8: 1.0;
  - modes 4, 5: 0.5;
  - mode 6: a fade by the distance to the nearest car that is neither
    network-controlled nor ghosted (`+0x6da` set), i.e. on each phone,
    your own car. The result is (d − lo) / (hi − lo), clamped, from 0
    (close) to 1 (far). d is the squared distance from `+0xc8/+0xd0` with
    a 1/256 scale, in 8-bit fixed point, and lo/hi are 3000/20000 (or
    6000/90000, by the value at `[x4+0x63c]`/`+0x634`). If positions are
    in 1/256 m, that is about 3.4 m to 8.8 m. Units not verified.
  - mode 1: the same fade, negated.
- **The value is used for drawing the car:**
  - 0x156d064 (callers include 0xc2c22c, 0xc4fc94, 0xc5132c) builds a
    per-car draw state and puts the value at `+0x30` (0x156d0b8..0x156d0c0),
    next to calls to the renderer `[GOT 0x1f6df50]` (vtable `+0x2d8`,
    `+0x508`);
  - the car methods 0xc2bf58 (called from 0x13bfa6c, 0x13bfab8) and
    0xc2c440 skip their draw calls (0xc910c0, 0x1572da8) when the value
    is 0, so a fully faded car is not drawn at all;
  - 0x1575c08 skips when it is 0; 0x15764cc skips when it is negative;
  - 0xf5e6f0 multiplies another factor by its absolute value.
- Not traced: the step from the draw state's `+0x30` to the shader
  parameter `car_alpha` (parameter id 6 in the name table built at
  0xcf3200; `ghost_car` is id 18 and `ghost_car_brake_lights` id 19). So
  "opacity" is inferred from the values (1.0, 0.5, a distance fade, 0 =
  not drawn) and from these readers, not from the shader binding.

**For v2:** with the switch on, mode 0 instead of 6 makes 0x159bea4 give
1.0, so contact opponents would be drawn solid, as Tom asked (#471,
item 5), with no extra drawing patch (inferred). A lagging opponent kept
at mode 4 would still be drawn at 0.5.

## Step 4: checks for v2 (patch session, 2026-11-16)

Done while writing `omp-contact@v2` (`tools/rr3_omp_contact.py`). Static
reading of the develified lib only, not tested in game.

**Registers at 0xb2c050.** After 0xb2c054 the tick does `mov x0, x21;
bl 0xc280e4` (SetCollisionMode takes x0 and w1 only, and itself writes
w8..w10), then `b 0xb2be78`. From there the loop reaches 0xb2bea0 (`ldrb
w8, [x0, #0x8b]`) before reading w8 again, and x9 is written before any
read. So x8/x9 are free in the cave (so are x10/x11).

**What mode 0 changes on a car** (SetCollisionMode 0xc280e4, mode 0 vs
mode 6): `+0x6d4` = 0 instead of 6, and `+0x6da` = 1 instead of 0. In both
modes `+0x6d9` = 1, `+0x6db` = 0, and 0xc2813c makes the same call
(`+0x2a4` == 1 → 0x12f9b34 with w1 = 0). Readers of `+0x6d4` (every `ldr
w, [x, #0x6d4]` in the lib) that tell 0 or 6 apart:

| Reader | Test | Effect for a mode-0 opponent |
|---|---|---|
| 0x159bea4 | mode → opacity | 1.0: drawn solid (step 3) |
| 0xb1c3f0 | `== 0` and the flag `[game+0x10ba9]` | calls 0xc2bf0c (→ 0x159ba94 on the car's renderer), as for local cars. Only for the view's own car: harmless for contact (step 5). |
| 0xc2d920 (in `SetPosition` 0xc2d888) | `== 0` and `w5` bit 0 | sets **mode 5** and `+0x848` = 1500 (see below) |
| 0x19ce048 and others past 0x19c0000 | `== 0` | other classes (Nimble), not car objects |

The readers named in the spec only test other modes: 0xc2a034 (5),
0x1345b38 (2), 0x115d2ac (1/3), 0xb11ef8/0xb14efc/0xf5a684 (3),
0xbccf30/0xbcf328/0xbd37b4/0x155cafc (9), 0xc28808/0xc2b1d8/0x1023e80.. (8),
0xf5f5d0 (4), 0x158737c (1). Unchanged for mode 0 vs 6.

**A snapped opponent is solid at once.** 0xc2de10 (the network sample
path) calls `SetPosition` with `w5` = 1 at 0xc2def4 only when the newest
sample is far from where the car is shown (squared distance / 16 >
`[x12+0x130]`, 0xc2deb8). For a mode-0 car `SetPosition` then switches it
to mode 5 (a short ghost, opacity 0.5, `+0x6da` = 0) with a 1500 timer, as
the game does after a reset. In develified OMP this never happens (mode 6).
With v2 the anti-griefing tick puts mode 0 back on the next frame, so the
snapped car is solid again at once and can land overlapping your car
(pushed apart by the 45% impulse). Whether that feels bad is for the game
test. Possible later change, not in v2: leave a car at mode 5 while its
timer runs (`[x21+0x6d4]` == 5 → keep 5).

**Force scale.** 0x1597634 scales by the percentage only when
`[[x23]+0x54d0]` is 0 (else 1.0); unchanged by v2. x8 is reloaded at
0x1597634 and on the 0x1597664 path, so the cave may use it.

## Step 5: the two open points of step 4, Android and iOS (research, 2026-12-09)

The two points step 4 left open, also left open by the iOS port
(`ios/docs/details/ios-patch-details.md` section 52, PR #965). Static
reading only: the develified lib (md5 `0e8cc145…`) and the iOS i09-alpha
executable (`game/ios/RealRacing3-i09-alpha.gz`, md5 `28bd72f3…`
unpacked). No iOS tool writes any address read here, so these are i00's
bytes. Nothing was tested in game. The iOS car offsets are Android's + 0xc
(mode `+0x6e0`, flags `+0x6e5..+0x6e7`, timer `+0x850`) or + 8 (`+0x280`
renderer, `+0x6d8` network flag), as section 52 found.

### 5.1 The 0xb1c3f0 reader: only the view's own car, a draw pass

0xb1c3f0 sits in 0xb1c25c, a per-view draw function (its only caller is
0x13bf030; x1 = the view, cars at `[view]`, count `[view+8]`, one car at
`[view+0x10]`, camera at `[view+0x18]`). It draws in three passes
(0xcf7be4 with 3, 4 and 5):

| Pass | Cars | Call |
|---|---|---|
| 0xb1c3a4..0xb1c400 | **only the car equal to `[view+0x10]`**, not network-controlled (`+0x6cc` = 0), visible (0x156440c), `+0x28` set, the flag `[game+0x10ba9]` set **and mode 0** | 0xc2bf0c → 0x159ba94 |
| 0xb1c434..0xb1c46c | every such car | 0xc2bf30 → 0x159bb1c |
| 0xb1c4a4..0xb1c4e8 | every such car **except** `[view+0x10]` | 0xc2d638 |

So the mode test applies to one car per view, the view's own car. 0x159ba94
draws it unless the camera is one of the inside views (`[cam+0x63c]`, or
`[cam+0x634]` when that is -1, in the set 1, 3, 5, 7, 27, 28, 30 and the
car's `+0x45b` set). Its draw call 0x15764cc then skips the car again when
it is the player's car (`+0x49c` = `[game+0x54f0]`) in views 1, 27 or 28.
The flag `[game+0x10ba9]` is set to 1 at 0x14c0eb8 when a setting
(`[[[GOT 0x1f6d648]]]+0x140`) is on; 0x1579674 reads it too.

**For contact:** an opponent reaches this pass only if it is the view's own
car, that is if the camera follows an opponent. Your own car is already
mode 0 in OMP, as in any race. If an opponent were the view's car, mode 0
gives it the extra draw a local car gets: a drawing change, nothing in
physics or collisions. **Harmless; no change needed.** Which car fills
`[view+0x10]` was not followed to its writer (inferred: the car the camera
follows).

**iOS twin: 0x10009e018** in the same function (loop 0x10009dfd0..
0x10009e030): the car equal to `[view+0x10]`, `+0x6d8` bit 0 clear,
visible (0x10095ae04), `+0x30` = 1, then the flag `[game+0xfe89]` (= Android
`+0x10ba9`) and the mode merged into one test (`cmp w8,#1; ccmp w9,#0,#0,eq`),
then `bl 0x10094dcf8` (= 0xc2bf0c: `+0x6e5` = 1 → 0x10098eef4 with
`+0x473`). Same rule, same conclusion.

### 5.2 Snap to mode 5: confirmed on both, at most one frame

| Step | Android | iOS |
|---|---|---|
| network sample path; snaps when squared distance / 16 > `[x+0x130]` | 0xc2de10, test 0xc2deb8 | 0x10094f380, test 0x10094f40c |
| its `SetPosition` call with `w5` = 1 | 0xc2def4 | 0x10094f448 |
| `SetPosition` | 0xc2d888 | 0x10094ee50 |
| mode 0 and `w5` → mode 5, `+0x6d9`/`+0x6e5` = 1, `+0x6da`/`+0x6e6` = 0 | 0xc2d920..0xc2d958 (`tbz w21,#0`) | 0x10094eeec..0x10094ef20 (`cbz w20`: any non-zero `w5`) |
| timer 1500 | `+0x848` | `+0x850` (0x10094ef44) |
| timer runs out, mode 5 → 0 | 0xc2a034 | 0x10094c020..0x10094c050 |
| `SetCollisionMode` stores the mode with no check of the old one | 0xc280e4 (`str w1,[x0,#0x6d4]`) | 0x10094a358 (`str w1,[x0,#0x6e0]`) |

So on both, a far network sample switches a mode-0 opponent to mode 5 (a
ghost for 1500), and the anti-griefing tick's next call stores mode 0 again,
because `SetCollisionMode` overwrites any mode. The car is a ghost for at most
the rest of that frame and can then be solid while overlapping your car;
the 45% impulse pushes the two apart. The leftover timer does nothing: it
only acts on mode 5 (0xc2a034, 0x10094c024). In develified OMP (mode 6) the
snap never sets mode 5. **Whether the push feels bad is still for the game
test** (#259).

**Possible v3 (sketch, not designed or approved):** keep a car in mode 5
while its timer runs, and the game's own timer (0xc2a034 / 0x10094c020)
returns it to 0. In `cave_mode`, the contact-on branch's `mov w1, wzr`
becomes:

```
ldr  w9, [x21, #0x6d4]      // iOS: #0x6e0 (x21 = the car on both)
cmp  w9, #5
csel w1, w9, wzr, eq        // 5 stays 5, else 0
```

That's two more words. Android's cave holds 32 words (0xfed000..0xfed080,
#639 from 0xfed080) and v2 uses 29, so 31 fit. iOS: 26 of the slot's 32
words (0x102b4fc00..0x102b4fc80) are used, so 28 fit. No new site. Calling
`SetCollisionMode(5)` again each frame writes the same flags `SetPosition`
set and leaves the timer alone (it doesn't touch `+0x848`/`+0x850` before
0xc2813c on Android / 0x10094a384 on iOS; the rest of Android's
0xc2813c path was not read). Only worth doing if the game test finds the
snap push bad.
