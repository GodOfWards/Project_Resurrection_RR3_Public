# ImGui stat overrides: the Racers window, DebugCarPerformance, and what the server sees (research, 2026-12-07)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1498 (show modified cars in TT, WTT and OMP results); also #635
(debug menu blocked in online and leaderboard races) and #771 (t8/t9).

Trigger: a player's video (2026-12-03). In a career Speed Record race at
Suzuka (event 2056, BMW 1 Series M Coupé) they pressed the pause panel's
**Toggle ImGui** and raised `OverrideTopSpeed` from 179 to 218.4 mph in the
**Racers** window. The result was 354 km/h; the car's card afterwards still
showed the stock stats.

**Method:** the develified lib (`libRealRacing3.so` md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`), static disassembly with capstone:
ADRP+ADD/LDR string and GOT cross-references, `bl` callers, function bounds
from `.eh_frame_hdr`, vtables and RTTI names from `.rela.dyn` (§9). [dis] =
read in code; [I] = inferred. **Nothing here is tested in game.**

## Summary

- **This corrects [debug-menu.md](debug-menu.md):** the ImGui windows are not
  display-only. The Racers window edits a car's performance.
- The Racers window edits a **`DebugCarPerformance`**
  (`src/power/DebugCarPerformance.cpp`). That is a copy of the race car's
  performance object that takes its place on the car. Its `Override*`
  entries point at the copy's own stat fields, which are the fields the
  physics reads (top speed `+0x4c4`, acceleration `+0x4c8`, braking
  `+0x4cc`, grip `+0x4d0`, oversteer, understeer, …) [dis].
- **Two ways to attach it:** the ImGui car window's **"Attach Debug
  Performance"** button, on any car picked with "Selected Car", opponents
  included; or opening the Tweakables menu, which always attaches it to the
  player's car [dis].
- **It lasts for one race.** Every race load gives the player's car a fresh
  performance object from the garage car, so an override can't be set in a
  career race and carried into a WTT [dis].
- **ImGui itself does carry over.** "Toggle ImGui" flips one global byte.
  Nothing resets it, and the ImGui windows are drawn from the app's main
  loop with no race-mode check. `menu@v2` (#635) blocks only the corner
  taps. So ImGui turned on before a TT, WTT or OMP race is probably still on
  screen and usable in that race, where the override can be attached and
  set [dis + I; needs an in-game test].
- **The server can't see it in Time Trials.** The 10451 upload's four stats
  come from a new performance object built from the garage car, not from the
  race car. **t8 never sees a debug override** [dis]. t9 (ghost top speed)
  sees a top-speed override above +5 %. Nothing sees an acceleration,
  braking or grip override.
- **OMP:** FinishedMatch reads the race car's own stats object
  ([omp-bop.md](omp-bop.md) §8 [R]), so an override is reported there. No
  live OMP check uses those numbers yet (#606 O6).

## 1. The Racers window

| Address | What |
|---|---|
| 0x136f488..0x136fa78 | Racers window (`RacersImGuiDebugMenu`): checkboxes Display Static Stats / Dynamic Stats / PR / Main Stats, filter, then per race car (array `[[GOT 0x1f6d5d8]+0x5508]`, stride 0xaa0): Name, Car, Skill, AI Node, Speed, then `perf->vslot+0x88(…, flags)` on `[car+0x2d8]` |
| 0x12fa048 | Dynamic Stats section (the car's `+0x298` stats block) |
| 0xb15960..0xb16024 | the car window (window id 0x12, "Selected Car", "Focused Car", race cam) that hosts the Racers list (0xb15d60 `bl 0x136f488`) and the **"Attach Debug Performance"** button (0xb15e0c; tooltip "Replaces the static performance object with one which can be edited.") |

The window calls slot `+0x88` (draw) of whatever performance object is on the
car. `LegacyCarPerformance` / `Power2CarPerformance` draw read-only stats.
`DebugCarPerformance`'s slot `+0x88` (0x12f8b40, header "CarPerformance:
Debug") draws the editable `Override*` list seen in the video.

## 2. DebugCarPerformance

- Vtable 0x1ecaee8 (RTTI `19DebugCarPerformance`, 0x1ecafe0). Slot 0
  0x12f5d90 (clone), slot `+0x88` 0x12f8b40 (draw with editors).
- Factory 0x12f5d24: `new` 0x550 bytes, constructor 0x12f5e00 copies every
  value from the source performance object through its getters (slots
  `+0x20..+0x68` → `+0x520..+0x54c`), then builds a map at `+0x510` of
  entries {name, value, pointer to the field}:

| Entry | Field (in the debug object) |
|---|---|
| `OverrideTopSpeed` | `+0x4c4` (the top speed the gearbox and drive force read, [car-physics-data.md](car-physics-data.md) §4–5) |
| `OverrideAcceleration` | `+0x4c8` |
| `OverrideStoppingPower` | `+0x4cc` |
| `OverrideGrip` | `+0x4d0` |
| `OverrideDriveType`, `OverrideEngineMountType` | enums (not traced) |
| `OverrideOversteer` | `+0x528` |
| `OverrideOversteerBraking` | `+0x52c` |
| `understeerMinSpeed` | `+0x534` |
| `understeerMaxSpeed` | `+0x538` |
| … | more entries follow up to 0x12f8310 (not listed) |

- 0x12f5d64: "Fake PR not supported for Debug Car Performance."
- `+0x4f8` holds the performance object it replaced (see §3).

## 3. How it is attached

`Car::AttachDebugPerformance` (inferred name) 0xc28e98 [dis]:
1. `DebugCarPerformance` from `this->[+0x2d8]` (0xc28ec4 `bl 0x12f5d24`);
2. moves the **player car's** (`cars[0]`) performance pointer into the new
   object's `+0x4f8` and clears `cars[0]+0x2d8`;
3. puts the new object on `this+0x2d8` and deletes the one that was there.

Step 2 always takes car 0's object, so attaching it to an opponent
probably leaves the player's car with no performance object (likely a
crash) [I].

Callers:
- 0xb15e24: the car window's "Attach Debug Performance" button, on the car
  picked by "Selected Car" (`cars + index × 0xaa0`);
- 0x14e4574 (in 0x14e4400, reached from 0x14e2ce8 → 0x14e3718): the
  Tweakables menu setup. It attaches to `cars[0]` when that car doesn't
  have one yet, then registers the overrides as tweakables (0x12f8418;
  setter 0x14e8168 → 0x12f86f8). Whether the Tweakables menu opens on our
  builds is open ([debug-menu.md](debug-menu.md), `+0x1c0`).
- 0x14e81b4: the tweakable setter, which attaches it the same way if needed.

## 4. Lifetime: one race

- The race `Car` owns its performance object: constructor 0xc27400 clears
  `+0x2d8`, destructor 0xc277c4 deletes it, `Car::SetPerformance` 0xc2816c
  replaces it.
- Race loading (0xb05810, `LOAD_STATE_*`, "Loading Race Event") calls
  0xb091d4, which builds a new performance object for the player's car
  from its garage car (0xb09b2c `bl 0x12f443c`) and sets it
  (0xb09b40 `bl 0xc2816c`) [dis].
- So the next race load drops the debug object and its overrides. Not
  checked: whether **Restart** (same race, no reload) keeps it [I: probably
  yes].

## 5. The ImGui switch

- One byte, 0x1fa2ba9 (GOT 0x1f6e7a0). Written only by the pause panel's
  Toggle ImGui (`CreatePauseTweaksCheatButtons $_0` 0x14e885c) and the main
  menu entry 189 **System › ImGui toggle** (0xa76a50). Both flip it; nothing
  clears it [dis].
- Readers: 0x10fa070 (ImGui main menu bar), 0x10fa53c (per-window "begin":
  draws when the byte or another flag GOT 0x1f76030 is set), 0xcd5e6c (an
  input handler that returns early while ImGui is on), 0x109c72c (the
  hardware-keyboard debug keys; it is also a third writer, see §10.1)
  [dis].
- The windows are drawn every frame from the main loop:
  0x140616c → 0x13b9b5c → 0x13b0498 → 0xb15960 (car window) and the other
  windows. No check of race mode, event type or OMP state on that path [dis].
- `menu@v2` (#635) gates `GuiCheatProtector`'s release handler (the corner
  taps). It doesn't read or clear this byte.
- `trim` (limited builds) hides entry 189: no label its filter keeps
  starts with "System|" (`tools/asm/rr3_debug_menu_filter.s`). The pause
  panel's Toggle ImGui isn't a menu entry, so it stays. That's the button
  in the video.

**Consequence [I]:** ImGui on (from a career race or the menu) → start a
WTT, a Time Trial or an OMP race → the ImGui windows are still there →
Attach Debug Performance → edit the overrides during that race. The
corner-tap block never comes into it. The video shows the Racers window
still on screen during the start lights (about 0:50).

## 6. What the server receives

> **Correction (2026-12-07, [legal-car-stats.md](legal-car-stats.md) §1):**
> the 10451 stats are not the garage object's below. That object only
> feeds the degraded-car gate. The record sends a snapshot of the **race
> car's** stats, taken at track load (`GameMode::TrackLoaded` 0xf14940,
> protected floats `[game+0x10d88]+0xa0..+0xe8`). OMP FinishedMatch reads
> the same snapshot (0xf14ce0..0xf14f20 is inside 0xf14940) [I]. The
> snapshot is taken before any debug override can be attached, so neither
> the 10451 record nor, probably, FinishedMatch shows an override. Edited
> car or upgrade files do show in both.

| Upload | Stats source | Sees an override? |
|---|---|---|
| TT/WTT result 10451 (`UploadResultTask::Start` 0xf4bca0) | 0xf4c03c..0xf4c094: finds the garage car by id (0x153ecd0), builds a **new** performance object from it (0x12f5028 → 0x12f443c), reads top speed / 0-60 / braking / grip (0x12f4df4 / dfc / d4c / d44 = `+0x4c4/+0x4c8/+0x4cc/+0x4d0`) | **no** [dis]: the garage car's stats are sent |
| TT/WTT ghost | positions | top speed only, through t9 (> 1.05 × usual for > 2 s) |
| OMP FinishedMatch | the race car's stats object (0xf14ce0..0xf14f20, [omp-bop.md](omp-bop.md) §8 [R]) | **yes**, the overridden values [I from omp-bop.md] |

The 10451 path does see **edited game data**: the new object is built from
`CarDesc` (the car file) and the upgrade plan, so edited stats in those
files are reported (that is what t8 caught on 2026-11-16, #771).

## 7. What this means for #1498

- Server rules can't catch an acceleration, braking or grip override in TT
  or WTT: the record carries the garage stats and the ghost shows only
  speed. Tightening t8 (#1498 C1) doesn't help against this route.
- The fix has to be in the lib. The choices from #1498 A1, now concrete:
  - (a) `noimgui`: both writers of the byte (0x14e885c, 0xa76a50) do
    nothing. ImGui is gone in public builds.
  - (b) `menu@v2` also makes the ImGui draw skip (or clears the byte) in
    gated races, so ImGui stays usable in career and Race Selector races.
  - (c) make the "Attach Debug Performance" button (0xb15e24) and the
    Tweakables attach (0x14e4574, 0x14e81b4) do nothing. ImGui stays as a
    viewer; no car can get a `DebugCarPerformance`. Three call sites, and
    it closes the route in every mode.
- (c) is the most precise and doesn't depend on race-mode detection. (a)
  is the simplest. Both close the route for good, because a new race
  always starts without an override (§4).

## 8. In-game tests (Tom)

1. Career race: Toggle ImGui, leave it on, quit. Start a career **Time
   Trial** (gated by `menu@v2`). Is the ImGui window still there, and can
   it be touched?
2. If yes: Attach Debug Performance, raise OverrideAcceleration, finish
   the lap. Does the car pull harder? Does the server's 10451 record (CC
   `race-history`) show the garage stats?
3. Career race with an override set, then the next race (a reload): is
   the override gone?
4. Optional: Restart with an override set. Is it kept?

## 9. Reproduce

```bash
zcat game/develified-libRealRacing3.so.gz > lib.so
md5sum lib.so    # 0e8cc145c5a8b5d9e8ee9a4cb9483793
```

- Strings: `OverrideTopSpeed` 0x47577a, `RacersImGuiDebugMenu` 0x454330,
  `Attach Debug Performance` 0x469d8c.
- Their uses: ADRP + ADD with the same register (`.text` 0x988000, file
  offsets equal addresses).
- Function bounds: `.eh_frame_hdr` at 0x616db8 (table of initial location
  and FDE pointers, both datarel sdata4; the FDE's pc range is at +12).
- Vtables and RTTI: `.rela.dyn` R_AARCH64_RELATIVE addends. GOT 0x1f79180
  → vtable 0x1ecaed8 + 0x10; typeinfo at vtable − 8 → name
  `19DebugCarPerformance`.
- Callers: scan `.text` for `bl` / `b` whose target is the address.

## 10. Patch session (2026-12-07): `menu@v3`, open items settled

#1498 A1(b) is built as `rr3_debug_menu.py` part `menu` v3
([docs/details/debug-menu-details.md](../docs/details/debug-menu-details.md),
part `menu` v3). Below: the four items the patch session had to settle.
Static, develified lib, same method as §9 [dis]; nothing tested in game.

### 10.1 The second draw flag (GOT 0x1f76030)

- GOT 0x1f76030 holds 0x1fa2ba8 (R_AARCH64_RELATIVE), the byte just before
  the ImGui switch 0x1fa2ba9. It is in `.bss` (zero at start).
- Every reference to GOT 0x1f76030 in `.text` (adrp of page 0x1f76000
  followed by `ldr …, #0x30` on the same register, checked one by one): only
  the two readers 0x10fa0a8 (menu bar) and 0x10fa574 (window begin), both
  `ldrb` then `and w8, w8, #1`. No adrp+add or direct store to 0x1fa2ba8.
  No writer at all: it stays 0, and players can't set it (short of a
  memory edit). v3 gates it anyway, since both readers OR it with the
  switch before the gated branch.
- A third writer of the switch, not in §5: the hardware-keyboard debug-key
  handler 0x109c72c (called from the app's key-down / key-up handlers
  0x13b8e5c / 0x13b8f98) flips 0x1fa2ba9 at 0x109c82c..0x109c83c on a key
  (key table `+0x1c` / `+0x20`), but only when byte 0x1f83df0 (`.data`,
  1) is 0 or cheats are allowed (`bl 0x10e87c4`, `+0x561`, eSports demo
  only). So not reachable in normal play. v3 covers it anyway (it gates
  the reads, not the writers).

### 10.2 Gate sites: drawing and input together

- Every game ImGui window found goes through 0x10fa53c before ImGui's own
  Begin (0x1109fe4): the windows of 0x13b0498 (frame path 0x140616c →
  0x13b9b5c → 0x13b0498), the car window 0xb15960 (Racers 0x136f488 is
  called only from 0xb15d60 inside it; Attach Debug Performance 0xb15e24),
  the Tweakables-mode windows 0x14cb278 → 0x14d8954. Direct Begin calls
  outside ImGui's own code sit inside such a window, or have no direct
  caller (vtable), except the RecPack debug popups (0x13f4060,
  "RecPackDebugInfo" / "RecPackPotentialPacks", shown while
  `[obj+0x78]` / `[obj+0x80]` is set by a gated window; store debug only).
- Sites: 0x10fa0bc and 0x10fa584 (`orr w8, w8, w9`, the switch OR'd with
  the second flag, just before each reader's `cbz w8`) and 0xcd5ee8
  (`ldrb w8, [x8]` of the switch in the touch handler, before its `cbnz w8`
  return). Each becomes a `bl` to a stub that does the replaced instruction
  and then, if the flag is on, tail-calls `menu_gate`, so w8 = 1 where the
  corner taps are allowed and 0 where they are blocked. In a gated race:
  nothing drawn, and the touch handler goes on to give the touch to the
  game (consistent: no invisible ImGui eating touches). The frame site
  0x13b9b5c was not used: gating it alone would still leave 0xcd5e6c
  dropping touches.
- The touch handler reads only the switch, not the second flag.

### 10.3 Which events set `event+0xa1` (the 10451 upload gate)

- The event constructor 0xc6775c (callers 0xc6e378 in the event loader
  0xc6da90, and 0xa6a9bc) stores `w9 = 0x100` at `+0xa0`
  (0xc677e4..0xc677ec): `+0xa0` = 0, **`+0xa1` = 1 for every event**.
- The loader's per-event parse 0xc678b8 writes `+0xa0` (0xc67b4c) but not
  `+0xa1`. No other store to an event's `+0xa1` was found (every
  `strb`/`sturb`/wider store covering 0xa1 in the event code 0xc40000..
  0xcb0000, and every `add …, #0xa1`).
- 0xc67fb4 (run over every event by 0xc6f204) clears it for an LTS event
  (stream type 7) whose stream is not in the LTS manager's map (0xc4080c,
  `[mgr+0x5e8]` hash map: an inactive stream), and for stream type 9.
- So statically **every non-LTS event passes the TSM gate, career races
  included**; this corrects [race-stats.md](race-stats.md) §1 ("career:
  nothing"). It doesn't reach a leaderboard: CC's `add_history` keeps only
  mode 13 (Time Trial) records of known events. Every mode-13 event is a
  Time Trial in race mode 18 and is gated (except the Race Selector's
  18130, whose results CC drops). **No event outside the `menu_gate` list
  reaches a leaderboard; the gate is not widened.** Not checked: the
  server log for 10451 records with mode != 13 (would confirm career
  uploads).

### 10.4 The Tweakables route (0x14e4574)

- The Tweakables menu is created only by 0x13bd268, and only when the game
  state `game+0x1c0` is 1 (in a race; set by 0x13b6000, 45 callers). The
  car window is drawn only in that state too (0x13b04d8).
- Callers of 0x13bd268: the pause panel's Toggle Tweakables (bound call,
  [debug-menu.md](debug-menu.md)), blocked in gated races by `menu@v2`;
  and the hardware-keyboard debug keys 0x109d3d8 / 0x109d410 (keys at
  `+0x3bc` / `+0x3c0` of the key table), **with no cheats check**.
- It can't be carried into a race: every state change (0x13b6000) resets
  `game+0x1800`, the open Tweakables menu (0x13b6084 `bl 0x1058e98` with
  null), so leaving a career race closes it.
- The attach itself runs when the menu is built (0x14e2b60 → … →
  0x14e4574) or from its setter (0x14e81b4), so a gated race reaches it
  only through the keyboard route. **Open:** whether the debug-key handler
  is ever enabled on a phone (its key table `[[app+8]+0x1840]`, byte `+8`;
  the handler is `[app+0x170]`) and needs a hardware keyboard anyway. If it
  is, gating 0x13bd268's create path with `menu_gate` would close it
  (needs Tom). **Done** (Tom, 2026-12-07): `menu@v4` gates the create path
  at 0x13bd298 (`tweak_gate`, 0xfeea40), so neither caller opens Tweakables
  in a gated race; the handler's enable byte is still not traced, and no
  longer matters for this.

### 10.5 Tests

- Emulator: `tools/tests/rr3_debug_menu_gate_test.py` (191 checks).
- In game (Tom, #259): ImGui on in a career race, then a career Time Trial
  and a WTT: no ImGui, touches steer the car; back in a career race, ImGui
  is there again.

