# Frame rate and physics: is the simulation scaled with FPS? (research notes)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static analysis of the develified lib (`game/develified-libRealRacing3.so.gz`,
md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), 2026-11-10, issue #613. Prompted by
a player's report "the physics are scaled with FPS". Nothing patched, nothing
tested in game. Addresses are virtual addresses.

## Summary

- **In normal play the physics do not depend on frame rate.** The race uses a
  fixed timestep with an accumulator: the car physics always step 16 ms
  (62.5 Hz) of simulated time, however many frames are drawn. A phone at
  30, 60, 90 or 120 FPS simulates the same race.
- **Frame time is limited to 100 ms** before it reaches the game update. Below
  10 FPS the game runs in slow motion (the simulation gets 100 ms per frame
  although more real time has passed). Lap times are still correct in game
  time, but the driver has more real time to react.
- **The game's own "Fix Physics Steps" cheat button makes the physics scale
  with FPS.** When it is on, every frame runs exactly one 16 ms step, so game
  speed = FPS / 62.5: about 0.96× at 60 FPS, 0.48× at 30 FPS, 1.92× at
  120 FPS. It is in the pause menu's cheat panel
  (`PauseMenu::CreatePauseTweaksCheatButtons`). This is the only path found
  where speed follows FPS.
- **Race and lap time are game time** (the sum of the 16 ms steps), not frame
  counts and not the real clock.
- **None of our tools changes any of this**, and nothing in `tables/builds.csv`
  touches the frame rate or the timestep.

## 1. Frame time (dt)

| Step | Address | What it does |
|---|---|---|
| JNI frame | `Java_..._MainActivity_onViewRenderJNI` 0x12b3614 → 0x12aea7c | once per drawn frame |
| dt | 0x12aec78..0x12aecb8 | dt = now − last frame, in ms, from the app clock (0x10b2f5c, app vfunc +0x38). A negative dt becomes 16 |
| app update | 0x12b4448 → 0x1405868 | passes dt on |
| **clamp** | **0x1405acc** | `cmp w20,#0x64 ; csel` : **dt = min(dt, 100)** |
| game update | 0x13b6d44 (called at 0x1405b20) | → race state update 0x10afd44 → 0xb16024 |
| time scale | 0xb16130..0xb165a0 | dt × a game-speed factor (a blend of two values from a slow-motion effect, normally 1), rounded |
| race clock | 0xb16600 | game+0x1b24 += dt |
| physics | 0xb16630 → 0xb150d0 | accumulator, below |

Two calls before the clamp may change dt (0xf01708 at 0x1405910 and
0x109e454 at 0x1405a8c); not looked at. They come before the clamp, so the
100 ms limit holds either way.

The game also keeps a smoothed frame time at game+0x1b28
(`(old × 99 + dt) / 100`, held between 16 and 66 ms) and frame time
statistics for telemetry (`average_fps`, `fps_avg`). These measure the frame
rate; they do not drive the physics.

## 2. Physics step: fixed timestep with an accumulator (0xb150d0)

```
step  = [0x5057a4]                  ; int 16 (ms)
accum = game+0x104f8
b151a8  ldrb w8, [fixed_flag]       ; 0x1f973d8, "Fix Physics Steps"
b151bc  csel w8, dt, step, eq       ; flag off: accum += dt
                                    ; flag on : accum += 16 (one step per frame)
b151c4  while (accum >= 16) {       ; loop b152c0..b152bc
            per car: 0x133b0a4(car, 16, game)  ; car physics, 16 ms
            accum -= 16
        }
```

- The step is always 16 ms. The leftover (`accum < 16`) is carried to the next
  frame, so over time the simulation runs at real speed (above 10 FPS).
- There is no limit on steps per frame inside the loop; the 100 ms limit on dt
  bounds it at 7 steps per frame (100 ms plus the carried leftover).
- A second accumulator with the same step (0xb02f2c, field game+0x104f8 too)
  serves another mode; same logic, no FPS dependence.
- The car's race clock: car+0x420 += 16 inside the car step (0x133b974), while
  the race runs. Lap and race times come from game time.

At high frame rates some frames run no physics step (for example at 120 FPS
about every second frame). The car's on-screen position is then from the last
step. This changes smoothness and input delay by at most one step (16 ms), not
speed or grip.

## 3. "Fix Physics Steps" (fixed_flag 0x1f973d8)

- `.bss` byte, 0 at every game start; not saved.
- Only writer: 0x14e935c (`eor w9,w9,#1`, a toggle), the std::function
  `PauseMenu::CreatePauseTweaksCheatButtons(GuiComponent*)::$_12` (vtable
  0x1edf600). Its button is labelled "Fix Physics Steps" (0x47f045), created
  at 0x14e0d44.
- `CreatePauseTweaksCheatButtons` (0x14df6b4) is called by `PauseMenuManager`
  (0x14df1a4) right after the pause menu creates its `GuiCheatProtector`
  (0x14df0bc; see [debug-menu.md](debug-menu.md)). **Not yet known:** when the
  panel is shown, and whether our debug-menu builds (protector forced on,
  third corner tap opens without the password) open it in the pause menu.
  `rr3_debug_menu.py --limited` filters only the main cheat screen's
  `AddCheat` entries; the pause panel is a separate set of buttons.
- Also read by the debug overlay (0x13ba2ec, text "fixed physics step").

Effect with the flag on, with game time measured in 16 ms steps:

| Frame rate | Game speed | 60 s of real driving gives |
|---|---|---|
| 30 FPS | 0.48× | 28.8 s of game time |
| 60 FPS | 0.96× | 57.6 s |
| 62.5 FPS | 1.00× | 60 s |
| 90 FPS | 1.44× | 86.4 s |
| 120 FPS | 1.92× | 115.2 s |

Lap times are game time, so a lap shows the same time whatever the speed, but
at 30 FPS the player drives the lap in slow motion.

## 4. Frame cap

- "System|Toggle Framerate Cap - Capped: " (0x4951b5) is added by the main
  cheat screen setup at 0xe1bf94. It is a System entry, so every
  `--limited` trim hides it; the full debug menu shows it. What it toggles was
  not traced; it cannot change the physics speed (section 2).
- `maxFPS`, `minFPS`, `averageFPS`, `lastFPS` (0x15c3fcc..) are JNI field ids of a
  Java performance-stats object, not a limiter.
- No `eglSwapInterval` call in the lib. The frame pacing is likely on the Java
  side (`game/dex`, not read). Device profiles in game data were not looked at.

## 5. Multiplayer (OMP)

Each phone simulates its own car and reports its own times; the MP server
relays positions ([online-multiplayer.md](online-multiplayer.md)). Normal frame
rates make no difference. A phone in slow motion (flag on, or below 10 FPS)
would fall behind the others in real time while still reporting normal-looking
game times. A phone with the flag on at 90–120 FPS would run ahead
(1.4–1.9×). The server could catch both by comparing the reported race time
with the real time between race start (msg 61) and finish.

## 6. Who can exploit it

| Case | Who | Effect |
|---|---|---|
| Normal play, any FPS ≥ 10 | everyone | none |
| Phone below 10 FPS (very weak phone, throttled, or slowed on purpose) | anyone | slow motion: easier laps, same-looking times |
| "Fix Physics Steps" on, phone capped at 30 FPS | whoever can open the pause cheat panel | slow motion at 0.48×: much easier laps, times look normal (TT, WTT, leaderboards) |
| Same, at 90–120 FPS | same | the game runs faster; harder, no gain in TT; in OMP the car runs ahead of the others |

## 7. Fix options

1. **Lib: remove the "Fix Physics Steps" path** (make 0xb151bc always use
   dt, or make the toggle at 0x14e935c a `ret`). Small, one site, for every
   build. Recommended if the in-game test shows the pause panel opens on our
   builds.
2. **Lib: raise the 100 ms clamp** (0x1405acc) so a slow phone doesn't get
   slow motion. Risky: a long hitch would then run many physics steps in one
   frame. Not recommended; sub-10 FPS isn't drivable anyway.
3. **Server (#606):** compare the race time a phone reports with the real
   time the server saw (OMP start → finish; for TT/WTT, the time between the
   race start and the result upload, if the game sends one). Catches slow
   motion whatever the cause.
4. **Do nothing for normal FPS:** the fixed timestep already makes 30/60/90/120
   FPS phones equal.

## 8. Phone test plan (no save edits)

1. Same car and track, Time Trial, on a phone that can do 60 FPS: drive one
   lap normally and film the screen with a second phone. Compare the HUD lap
   time with the video's length for that lap. Expected: equal (±0.1 s).
2. Repeat on a phone running much slower (low battery saver, or a weaker phone).
   Expected: equal above 10 FPS.
3. On a debug-menu build: open the pause menu in a race and triple-tap a
   corner. Write down whether a tweaks panel with "Fix Physics Steps" appears.
   If it does: turn it on, drive, and film again. Expected: HUD time and video
   length differ by the factor in section 3. Restart the game afterwards
   (the flag resets).
4. Ask the player who reported it which of these matches what they saw.

## Open questions

- Q1: the reporter's exact observation (issue #613).
- Q2: Does the pause cheat panel open on our builds (full and `--limited`)?
- Q3: What does "Toggle Framerate Cap" toggle, and where is the frame pacing
  (Java)? Does game data choose a cap per device?
- Q4: What do 0xf01708 and 0x109e454 do to dt before the clamp?
