# libRealRacing3.so — Time Trial lap count

Source: `game/develified-libRealRacing3.so.gz` (RR3 v14.0.1, Android arm64, stripped;
BuildID `2de55b89018a3c996c8ef863db591296`). Earlier notes that led here:
`archive/time-trial-handoff.md`.

All addresses are virtual addresses. For `.data.rel.ro` the file offset is
`addr - 0x1000`; pointers there are zero in the file and filled at load time
from `R_AARCH64_RELATIVE` entries in `.rela.dyn`.

## Class hierarchy (from RTTI)

| RTTI      | Class           | Base                      |
|-----------|-----------------|---------------------------|
| 0x1ea9db0 | `TimeTrialMode` | 0x1ea3080 `SoloMode`      |
| 0x1ea3080 | `SoloMode`      | 0x1e983c8 `GameMode`      |
| 0x1e983c8 | `GameMode`      | 0x1e56a38 `Observable` (+ other bases, vmi) |

The handoff's "nearby" `0xf1ae8c` reference at 0x1ea30b8 is in the vtable of
`AiPerformanceMeasuringMode` (RTTI 0x1ea3288), not SoloMode: a vtable starts
with offset-to-top and RTTI, and the RTTI slot at 0x1ea30a0 points to 0x1ea3288.

## Lap count

- `0xf1ae8c` is `GameMode` vtable slot 2:
  ```
  ldr   w8, [x0, #0x24]
  cmp   w8, #1
  csinc w0, w8, wzr, gt     ; return max(1, this->+0x24)
  ret
  ```
  All 33 `GameMode` subclasses inherit it; none overrides slot 2.
- `+0x24` is the lap count. The GameMode constructor (0xf168e8) stores the
  8-byte constant at 0x49c318 = `{1, 0}` to `+0x24/+0x28`, so the default is
  1 lap. Race modes overwrite it: e.g. the SplitScreenMode constructor
  (0x103a518) stores its lap argument with `str w20, [x19, #0x24]`.
- `TimeTrialMode` constructor (0x1040d9c) calls the SoloMode constructor
  (0xfeae18); neither writes `+0x24`. So Time Trial keeps the default 1 lap.
- Related strings: `Num Laps: %d` (0x3dbe69), `quickRaceLapCount` (0x4086f2),
  `OnScheduleSyncComplete: OK week %d track %d laps %d reward %d` (0x421625;
  this is the Online Multiplayer schedule, 10536, not a Time Trial one: see
  [weekly-time-trial.md](weekly-time-trial.md)).

Tested 2026-10-07: redirecting only this getter to return 10 did **not**
change the race; Time Trial still ended after 1 lap. The race uses a
different value, below.

## Race lap count (the one that ends the race)

- `SetRaceLapCount(game, n)` at 0x10b2d18 clamps n to 1..20 (logs "The lap
  count, %d, is too large. Limiting this to %d.") and stores `game+0x10c80`.
  This is the "1–20 setter" from the handoff.
- At race setup (0xb08944) it is called with `GetModeLapCount(game)`
  (0xb05704), skipped only for mode type 0x17.
- `GetModeLapCount` switches on the mode type at `game+0x10c78` with a byte
  jump table at 0x4b7e24 (base 0xb05748). Results per type: event laps
  (`event+0x20`, loaded from event data with a max-20 warning at 0xc67a2c)
  for 1, 2, 7, 14, 19–22; `[[game+0x54c0]+0x188]+0xf0` for 12 (StandardRaceMode) and 24;
  3 for 0 (EliminationMode) and 15 (DemoMode); **hard-coded 1** for the rest.
- The mode factory (0xb08994, table 0x4b7e86) builds `TimeTrialMode` for
  type **18**, which gets the hard-coded 1.

Tested 2026-10-07: patching this (Time Trial → 10) also had **no** effect.
The race lap count is not what ends a Time Trial.

## What actually ends a Time Trial

`TimeTrialMode` runs a state machine at `+0x180` (tick at 0x10432bc):
0 = waiting for the rolling start, 1 = timed lap, 3 = finished. In state 1 it
ticks a lap-timing object at `+0x1b0` (ctor 0x102ebd0, tick 0x102ea04; the
tick's only caller is 0x1043444, so the class is Time Trial only) and moves
to state 3 once that object's state `[+0]` is 2 (0x102e5d4).

The timing tick counts finish-line crossings in `+0x154`. The crossing that
starts the timed lap resets it to 0. On each later crossing:

```
102ea78  ldr  w8, [x19, #0x154]     ; crossings so far
102ea80  add  w10, w8, #1 ; str ...  ; count this one
102ea8c  tbnz w8, #31, 0x102eb50     ; (develified) skip if negative
         ...record lap time...
102eab8  mov  w8, #2 ; str w8, [x19] ; state 2 = finished
```

So the first crossing after the start always finishes: one lap, hard-wired.

## Patch

`tools/rr3_tt_laps.py patch IN OUT --laps {2,3,5,9,17,unlimited}` replaces
the one instruction at 0x102ea8c with `tbz w8, #k, 0x102eb50`: a crossing
finishes only once bit k of the earlier-crossings count is set, i.e. after
2**k + 1 laps (k = 30 for unlimited, leave via the pause menu). Laps before
the last take the existing "not finished" path, so they are not recorded as
lap times. Nothing else changes. Confirmed in game 2026-10-07 (9-lap build:
laps keep going, the timer keeps counting from the first lap).

`--laps reset` writes `b 0x102eb08` there instead: every crossing takes the
path the first crossing uses to start the timed lap, so the timer restarts
from zero each lap (never finishes). Confirmed in game 2026-10-07.

### Finish on a new best (`--laps best`)

Quitting from the pause menu skips the results flow, so nothing is filed.
This variant keeps lapping until a lap beats the stored best, then lets the
develified finish run so the game files it normally.

- Hook: 0x102eab4 (`ldr x0, [x19, #0x60]`, first instruction after the lap
  is recorded) becomes `b 0x1ac0b40`.
- Cave at 0x1ac0b40, inside zero padding that aligns 0x1ac1000 (0x1ac0b3c..
  0x1ac0fff, executable segment). x19 = timing object = TimeTrialMode+0x1b0.
- v3 (2026-10-13): before the restart branch the cave sets the player
  recording's node-time vector (`[x19+0x1d8]` recorder -> `+0x10` recording ->
  `+0x17708` begin/end, int32 ms) to -1. The recorder tick 0x159f754 only
  writes negative slots and only the recording ctor 0x159da94 sets them, so
  v2 saved ghosts with the session's first-lap node times (stale live delta).
  See docs/details/time-trial-delta-details.md section 6.
- v4 (2026-10-13, issue #6): session validity is `TT+0x5fc` (timing
  `+0x44c`): -1 = valid, 0 = off track, 2 = damage. Set to -1 when the timed
  lap starts (0x1043384). Written only by two TT handlers (vtable pointers at
  file 0x187ed8 / 0x187ef0), each acting only while `TT+0x180 == 1` and the
  field is still -1: 0x1041a74 (off track; `TT+0x5f8` 1 = invalidate, 2 =
  time-penalty mode using `TT+0x614/0x618/0x620`, config keys
  `TT_OffTrackPenaltyMs` 4000, `TT_OffTrackContinuousPenaltyMs` 2000,
  `TT_OffTrackPenaltyIntervalMs` 2000) and 0x1041f90 (damage; float compare at
  0x104204c, threshold not traced). Both log telemetry ("Disqualified": "Off Track" /
  "Damage") and show GAMETEXT_OFF_TRACK_CAPS / GAMETEXT_INVALID_LAP_CAPS on
  the HUD for 10 s (0xf56948). The finish handler reads it (0x1043c4c result
  row 6, 0x10441d4 / 0x1044abc / 0x10457ac skip saving the time when it is
  not -1), which is the "Time not recorded" result. Nothing resets it per lap,
  so v4 checks it first: not -1 -> store -1 and take the clear + restart path.
- v5 (2026-11-05, issue #5): first `ldrb w9, [x19, #0x15c]; cbnz w9,
  finish`. Timing +0x15c is the Watch Replay flag (timing ctor 0x102ebd0
  stores its argument at 0x102ec58; TT+0x5f4 == 1); up to v4 a replayed
  ghost slower than the viewer's best restarted and looped. v5 drops the
  x21 save/restore (x21 = timing+0x70 on entry, 0x102ea50; the finish path
  doesn't read it before the epilogue at 0x102eb5c; restart recomputes it
  for 0x102eb30). 164 bytes, 0x1ac0b40..0x1ac0be4. Listing:
  `analysis/tt-best-ghost.md` section 5 and
  `docs/details/time-trial-laps-details.md` section 1; assembled from that
  source with llvm-mc, external branches fixed up for 0x1ac0b40.
- Stored best: the finish handler 0x1043b64 sets `TT+0x5e0` from
  `lookup(game+0x478 -> 0x152dc60, event = [game+0x113a0])` (0x9bb760, a map
  keyed by `[event]`) `-> +8`, and the results screen shows lap minus that.
  The cave does the same lookup (null-checked) during the session.
- Lap time: 0x102e5bc(timing) after the develified recording calls.

```
str  x21, [sp, #-16]!
mov  x0, x19 ; bl 0x102e5bc ; mov w21, w0      ; lap ms
ldur x8, [x19, #-0x28]                         ; game = [TT+0x188]
ldr  x1, [x8, #0x113a0] ; cbz x1, finish       ; event
add  x0, x8, #0x478 ; bl 0x152dc60 ; bl 0x9bb760
cbz  x0, finish ; ldr w9, [x0, #8]             ; stored best
cmp  w9, #0 ; b.le finish ; cmp w21, w9 ; b.lt finish
ldr  x21, [sp], #16 ; b 0x102eb08              ; restart lap
finish: ldr x21, [sp], #16 ; ldr x0, [x19, #0x60] ; b 0x102eab8
```

First build read the game pointer at x19+0x338 instead of x19-0x28
(TT+0x188) and crashed on the first lap; fixed. With no stored best it finishes after one lap, like
develified. Confirmed in game 2026-10-07 (v2 build): a slower first lap restarted
the timer, the second lap beat the best, the session finished normally and the new
best was saved.

Earlier failed attempts (GetNumLaps vtable slot, GetModeLapCount jump
table) are documented above and are no longer applied by the tool.

`.text` has VMA = file offset. The patched library goes back into the APK at
`lib/arm64-v8a/` and the APK is re-signed.
