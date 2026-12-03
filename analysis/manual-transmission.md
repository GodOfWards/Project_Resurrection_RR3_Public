# Gears and manual shifting (research, 2026-10-13)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static reading of `game/develified-libRealRacing3.so.gz` (RR3 14.0.1, arm64,
stripped), the `libRealRacing3.so` of the latest `develified.apk` from the
Project Resurrection Discord. All addresses are for that
file (one APK for every GPU). Nothing here is tested in game yet.

## Short answer

- **Gears are simulated.** Every car has a real gearbox: gear count, a ratio
  per gear, RPM, neutral and reverse. Ratios come from `car.gearbox.nct`
  (loader near 0xc5afc8, error "CarDataManager::loadGearboxData unable to
  load gearbox data file"). Normally the game shifts for you.
- **A manual mode already exists in the code.** The transmission has a mode
  field. Mode 2 turns off automatic gear selection, and the car then only
  changes gear when something calls the game's own "change gear by ±1"
  function. Drag Race uses that function for its on-screen up/down paddles,
  and the car input code uses it for two controller/keyboard actions.
- **What's missing for normal races:** nothing switches the player's car to
  mode 2, and there are no shift buttons on the touch HUD outside Drag Race.

## The transmission object

`car + 0x450` points to the transmission. Fields used below:

| Offset | Meaning | Evidence |
|---|---|---|
| +0x28 | gear count | debug panel "Gear Count" (0x15a89dc) |
| +0x2c | current gear, 0-based, -1 = neutral | debug panel "Current Gear" (0x15a89f8); HUD text "Gear: N" if negative, else "Gear: %d" with +1 (0xb1b7b4) |
| +0x30 | reverse flag (byte) | HUD "Gear: R" (0xb1b7c0) |
| +0x54 | requested gear | written by the shift function below |
| +0x2a0 | **gear selection mode** (0, 1 or 2) | see below |
| +0x2a4 | "gear change pending" byte | set by the shift function |

Constructor/reset tail (0x15a4430..0x15a4458) copies the mode from tweakable
`0x268` into `+0x2a0` for **every** transmission (player and AI):

```
15a4430  adrp x8, 0x1f6d000 ; ldr x8, [x8, #0x670]   ; tweakables table
15a4438  mov  w9, #0x12100                           ; entry 0x268 (0x78 bytes each)
15a4448  ldr  x9, [x8, #8] ; ldr w9, [x9]            ; current value
15a4454  str  w9, [x19, #0x2a0]                      ; transmission mode
```

Tweakable `0x268` is named `TWEAKABLE_TRANSMISSION_STANDARD_RACE_GEAR_SELECTION`
(name at 0x391247, registered at 0x1440d1c). Next to it: `0x267`
`TWEAKABLE_TRANSMISSION_REPORTING` and `0x269`
`TWEAKABLE_TRANSMISSION_MANUAL_REVERSAL_SPEED_LIMIT_KPH`. The only code that
sets `0x268` is the eSports demo mode setup (0xd00df0, sets it to 1 and the
reversal limit to 20 km/h).

### What the modes do

- **0** (default): fully automatic.
- **1**: automatic, plus a controller can switch between first gear and
  reverse when nearly stopped (below the reversal speed limit). Used by the
  eSports demo.
- **2**: manual. The transmission update (0x15a66fc) skips the automatic gear
  choice when the mode is 2, and the low-speed checks at 0x15a4a10 and
  0x15a4e24 stop dropping to neutral.

### The shift function

`ChangeGear(transmission, delta)` at **0x15a7df0**: adds `delta` to the
requested gear (+0x54), clamps it to -1..gearCount-1, sets the pending flag
(+0x2a4). It does nothing if `[[x0+0x18]+0x10]` is set. Callers:

| Caller | What |
|---|---|
| 0xc2968c, 0xc296c0 | car input update, controller/keyboard actions |
| 0x1011020, 0x1012124, 0x1012260, 0x101243c, 0x1012708 | Drag Race (`RuleSet_DragRace`, incl. its touch paddle handler) |

No AI driver in normal races calls it. So **mode 2 on an AI car would leave it
stuck in one gear**; a patch must set mode 2 for the player's car only.

### Controller/keyboard shift actions (car input update, 0xc293a8..0xc296c8)

The input code checks whether input actions **0x22** and **0x23** have any
binding (0x115fae0). If either has none, it writes **0** into the player's
transmission mode every frame (0xc294ac `str wzr, [x8, #0x2a0]`), but only
when the mode is not already 0: at 0xc29378/0xc2937c a mode of 0 skips the
whole block (found 2026-11-25, gearbox v1 bug, #955). If both are
bound, then in mode 2 action 0x22 shifts up (+1) and action 0x23 shifts down
(-1, refused if it would over-rev, checked through 0x15a6e8c / 0x15a5a18 /
0x15a4d64); in mode 1 they switch between first and reverse. Which physical
buttons (if any) map to 0x22/0x23 on Android was not found yet.

## Other things seen

- Drag Race has a full manual UI: paddles from `DragRaceControls.xml`
  ("Missing paddles in drag race!"), shift ratings `GAMETEXT_EARLY_SHIFT` /
  `GOOD_SHIFT` / `LATE_SHIFT`, tweakable `TWEAKABLE_DRAGRACE_GOOD_SHIFT_ZONE`.
- ImGui car debug panel (0x15a8600..0x15a9200): Current/Smoothed RPM, Force
  RPM, Gear Count, Current Gear, a per-gear table with "Edit Gear Ratio", and
  a "Gear Speed vs RPM Plot". ImGui is not reachable in the release build as
  far as we know.
- The pause screen has developer buttons ("Toggle Tweakables", "Toggle
  ImGui", Win, Lose; code near 0x14dfa14) and the lib has a
  `FrontEnd2::TweakablesMenu`. What shows them was not traced; if it can be
  opened, mode 0x268 could be changed live, but see the 0x22/0x23 reset
  above.
- `GearsChangedFeat` counts gear changes for jobs/feats.
- The control settings named "Manual" (`GAMETEXT_CONTROL_METHOD_MANUAL`,
  `..._TOUCH_WHEEL_STEER_MANUAL`) are manual **acceleration**, not gears.
- Not about gears, but noted for tire wear (issue #36): code near 0x100dbe8
  reads `DegradationTires`, `TireWearRate`, `TireSkidMultiplier`,
  `BrakesWearRate` and shows `quest_hud_tyre_alert.png` /
  `quest_hud_brake_alert.png`.

## What a manual-gearbox patch needs (proposal, not built)

1. **Player car in mode 2, AI untouched.** Patch the input update instead of
   the tweakable: where it now writes 0 to `+0x2a0` (0xc294ac), write 2, and
   let the rest of that block run the mode-2 path. This input code appears to run only
   for the human-driven car (inferred, not checked), so AI keeps mode 0.
2. **Shift input on touch.** Normal races have no shift buttons. Options,
   simplest first:
   - Tap zones: in the race HUD touch handling, treat a tap in a fixed screen
     area as up/down and call `ChangeGear(car+0x450, ±1)` from a code cave.
     **Layout (Tom, 2026-10-13):** the two buttons sit just above the pedals,
     crossed over: **upshift above the brake (left)**, **downshift above the
     gas (right)**. While accelerating the right thumb is on the gas, so the
     free left thumb upshifts; while braking the left thumb is on the brake,
     so the free right thumb downshifts. Where the pedal touch areas are
     defined is not found yet (`hud/hud_accel.png` / `hud/hud_brake.png` are
     loaded at 0xb0c794 / 0xb0c7e0, in what looks like a controls-hint
     overlay next to `GAMETEXT_ACCELERATE` / `GAMETEXT_BRAKE`; the real pedal
     zones may be elsewhere).
   - Real paddles: add two buttons to the race HUD, copying how Drag Race
     loads its paddles from `DragRaceControls.xml`. More work (GUI XML + new
     handler).
   - Controllers: find where actions 0x22/0x23 get their bindings; if a
     gamepad can already send them, step 1 alone may be enough for gamepad
     players.
3. **Show the gear.** The HUD already has a gear readout (`lcd_gear`,
   `GAMETEXT_GEAR_UPPERCASE`); check it in game before adding anything.
4. **Make it optional**, like the other patches (a part in a tool), since a
   forced manual gearbox is slower for most players.

Open questions to settle before building: the HUD touch entry point for
step 2, whether `[[transmission+0x18]+0x10]` blocks shifting in some race
states, and whether a mode-2 car can launch from a standing start (gear 0 vs
neutral).

## Update 2026-11-19

How the race turns touches into brake and gas for each control method, the
screen size, and a hook for invisible shift zones (touch begin `0xb1db08`):
[touch-shift-zones.md](touch-shift-zones.md). PhilouFox's lib v15j adds a
Transmission switch that sets tweakable `0x268` game-wide (AI included):
[philoufox-lib.md](philoufox-lib.md). Not in b59; open for the next build (Tom, 2026-11-19).
