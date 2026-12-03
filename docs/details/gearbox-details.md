# Manual gearbox for touch players (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Every changed byte of `tools/mods/rr3_gearbox.py` v3 (issue #955; v2 is in
b62-stable and stops the AI cars, §5.4; v1 is in
b61-stable and never set manual, §5.4).
Summary: [gearbox.md](../gearbox.md). Based on PhilouFox's mod (Discord,
2026-11-19); re-made by Project Resurrection. Research:
[touch-shift-zones.md](../../analysis/touch-shift-zones.md),
[manual-transmission.md](../../analysis/manual-transmission.md),
[philoufox-lib.md](../../analysis/philoufox-lib.md) (v15j).

`libRealRacing3.so` v14.0.1 arm64, develified build (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Static analysis and emulator checks
(`tools/tests/rr3_gearbox_test.py`). v1 was tested in game (b61-stable,
2026-11-25: it did nothing, §5.4); **v2 is not tested in game**.

## 1. What differs from PhilouFox's v15j

| | v15j | ours (v3) |
|---|---|---|
| Who gets the manual box | game-wide tweakable `0x268`, copied into **every** car at race start (`0x15a43ac`, AI included) | the player's car only (the input update's mode test and write, `0xc29378`, `0xc294b0`) and only with a tilt method |
| Shifting on touch | none in normal races (his per-frame cave only applies a pending switch change) | invisible zones (part `zones`) |
| Where the choice is kept | `/sdcard/Android/data/com.ea.games.r3_row/files/rr3gearbox.txt` (absolute path, ROW only) | `files/doc/gearbox.dat` from the game's doc-folder getter |
| Runtime flag | `.bss` bytes `0x1fc7f10`/`0x1fc7fa0` (not checked as free) | tweakable `0x267`'s own value (§3) |
| GUI | his `DisplayMenu.gui` | the same file, byte for byte, rebuilt from EA's (§6) |

His switch hooks (`0xd9de84`, `0xd9e298`) and widget (`0x520aea0e`,
`SWITCH_MANUAL_GEARBOX`) are the ones used here.

## 2. Sites

v3 (current):

| Part | Site | Develified | v3 |
|---|---|---|---|
| `switch` | `0xd9de84` | `eb980b94` `bl 0x1084230` | `90cf0e94` `bl 0x1151cc4` (gb_setup) |
| `switch` | `0xd9e298` | `013440b9` `ldr w1, [x0, #0x34]` | `a3ce0e14` `b 0x1151d24` (gb_handler) |
| `zones` | `0xb1db08` | `f55a40f9` `ldr x21, [x23, #0xb0]` | `bfd01894` `bl 0x1151e04` (gb_zones) |
| `mode` | `0xc29378` | `08a142b9` `ldr w8, [x8, #0x2a0]` | `8fa21494` `bl 0x1151db4` (gb_mode_pre) |
| `mode` | `0xc294b0` | `1fa102b9` `str wzr, [x8, #0x2a0]` | `4ca21494` `bl 0x1151de0` (gb_mode) |
| every part | `0x1151cc4..0x1152138` | 285 words of the unreferenced SIMD routine | `tools/asm/rr3_gearbox.s` (sha256 of the words `d5bfab59…cd53e2`) |

v2 (b62-stable; `check` reads it, `patch` upgrades it, `--version 2`
writes it for testing): `switch` `9bcf0e94` `bl 0x1151cf0`, `aece0e14` `b
0x1151d50`; `zones` `bfd01894`; `mode` `91a21494` `bl 0x1151dbc`,
`4da21494` `bl 0x1151de4`; cave `0x1151cf0..0x1152138`, 274 words (sha256
`0d76a4ff…3ecbd7`), the same code with a `want_mode` that doesn't check
the car.

v1 (b61-stable; `check` still reads it, `patch` upgrades it, `--version 1`
writes it for testing): no `0xc29378` site; `switch` `accf0e94` `bl
0x1151d34`, `bfce0e14` `b 0x1151d94`; `zones` `c1d01894`; `mode`
`4ba21494` `bl 0x1151ddc`; cave `0x1151d34..0x1152138`, 257 words (sha256
`4344b84b…6da8d5`), the same code without `want_mode`/`gb_mode_pre`.

(Bytes as in the file, little-endian.) The cave is the end of
`0x11517a4..0x1152138` (`tables/lib-code-caves.csv`, requires nothing).
`omp-leaguecard` uses its start (v9: `0x11517a4..0x1151bf4`); the gap
between (v3: `0x1151bf4..0x1151cc4`, 208 bytes) is left for it to grow.
v1 first sat at `0x1151938`, right after league card v5; it moved before
its first merge so the two don't overlap. Every part writes the whole
cave (the parts share the flag and file code); `--restore` puts the cave
back with the last part. A lib with the other version's code is first put
back to develified (its parts kept), then written in the asked version.

Routines in the cave (v3):

| Address | Routine | Called from |
|---|---|---|
| `0x1151cc4` | gb_setup | `0xd9de84` |
| `0x1151d24` | gb_handler | `0xd9e298` (b) |
| `0x1151d54` | as_switch (`__dynamic_cast` to GuiSwitch) | gb_setup, gb_handler |
| `0x1151d6c` | want_mode(car) (2 for car 0 with Manual and a tilt method, else 0) | gb_mode_pre, gb_mode |
| `0x1151db4` | gb_mode_pre | `0xc29378` |
| `0x1151de0` | gb_mode | `0xc294b0` |
| `0x1151e04` | gb_zones | `0xb1db08` |
| `0x1151f98` | flag_ptr | gb_flag, gb_set |
| `0x1151fb8` | gb_flag (reads the file once) | gb_setup, want_mode, gb_zones |
| `0x1151ff4` | gb_set (flag + file) | gb_handler |
| `0x1152028` | open_file | read_file, write_file |
| `0x1152060` | read_file | gb_flag |
| `0x11520d0` | write_file | gb_set |
| `0x1152128` | `"%sgearbox.dat"` | open_file |

Lib functions called: `0x1084230` switch set-state(switch, state,
animate), `0x1e17c80` `__dynamic_cast`, `0x10b2c04` GetControlMethod,
`0x12f0ee0` IsTiltMethod, `0x15a7df0` ChangeGear, `0x15a6e8c` /
`0x15a5a18` / `0x15a4d64` (the input update's over-rev check),
`0x12a57f0` doc folder, `0x1e19830` snprintf, `0x1e17ce0` fopen,
`0x1e17ea0` fread, `0x1e17d80` fwrite, `0x1e17cf0` fclose, mode strings
`0x404cda` `"w"` and `0x42e7fe` `"r"` (the same as
`rr3_debug_menu.py settings`).

## 3. The flag

Our caves are read-only code, so the switch needs a writable word that
nothing else uses. The gearbox (v1, v2) uses the value of the debug tweakable **`0x267`
`TWEAKABLE_TRANSMISSION_REPORTING`**.

- Tweakables object: `[[GOT 0x1f6d670]]`. Entry `k`'s value is the int at
  `k * 0x78`, its value pointer at `k * 0x78 + 8` (registration
  `0x1440c44..0x1440ce4`: `+0x12090 = &(+0x12088)`, the value zeroed).
  So `0x267`'s value is `+0x12088`, read through `+0x12090`.
- Readers of the value, searched by the `0x12088` immediate (`mov`/`movk`
  pairs over `.text`) and by `mov wN, #0x267`: the registration, the
  tweakables setup `0x145a9d4` (generic per-entry code `0x145f924`), and
  **one game reader, `0x15a5260`** in the transmission setup:
  `if (value >= 1) 0x15a459c(...)`, which writes a gear report to the
  log (`0x109faec`).
- It stores `0x80000000 | manual`: **bit 31 = the file was read**, bit 0
  = Manual. The value is then negative, so `0x15a5260` sees `< 1` and
  skips the report, as in develified (value 0). The value 0 (start, or a
  tweakables reset) means "not read yet": the next user reads the file
  again, so a reset can't lose the choice.
- Generic tweakable code (the debug Tweakables menu, `0x145f924`) may
  show or touch every entry; not reachable in release builds as far as
  we know.

## 4. The file

`<doc dir>gearbox.dat`, where the doc dir comes from `0x12a57f0`
(".../files/doc/", the folder of `character.2.dat`; the same getter as
`files/doc/debug_menu_settings.dat`). Not a game save.

| Offset | Size | Value |
|---|---|---|
| +0 | 4 | `"RRGB"` (`52 52 47 42`) |
| +4 | 4 | version, 1 |
| +8 | 4 | 0 Auto, 1 Manual |

Read once, at the first need (the Display screen's setup, the first race
frame's mode write, or the first touch): `fopen(path, "r")`, `fread` 12
bytes into a zeroed record, `fclose`. Manual only if the magic is
`RRGB`, the version is not 0 and +8 is not 0; no file, a short file or
anything else = Auto. Written (`"w"`, 12 bytes) each time the switch is
tapped.

## 5. The hooks

### 5.1 Switch setup, `0xd9de84` (part `switch`)

The Display screen's setup `0xd9ddb0` sets each switch from its setting
with `0x1084230(switch, state, 0)`; `0xd9de84` sets the `[x19+0x2d0]`
switch (the same hook as v15j). gb_setup makes that call, then:

```
x0 = screen->vtable[+0x28](screen, 0x520aea0e, 0, 0)   ; find by id (as 0xd9d690)
x0 = __dynamic_cast(x0, [GOT 0x1f6dc98], [GOT 0x1f71790], 0)   ; GuiSwitch (as 0xd9d6ac)
if (x0) 0x1084230(x0, gb_flag(), 0)
```

`x19` (the screen) is only read; `x20` is saved and restored. No widget
`0x520aea0e` (EA's `DisplayMenu.gui`) → only the original call.

### 5.2 Switch handler, `0xd9e298` (part `switch`)

The screen's button handler `0xd9e25c(screen, event w1 → w20, widget)`
casts the widget and loads its id at `0xd9e298`. Develified ignores an
unknown id (event 3 falls to `0xd9e590`, the epilogue). gb_handler:

```
w1 = [x0+0x34]                                 ; the original load
if (w1 != 0x520aea0e || w20 != 3) goto 0xd9e29c
if ((x0 = as_switch(x0))) gb_set([x0+0x2a1])   ; new state, 1 = Manual
goto 0xd9e590                                  ; restores x19, x20, x29, x30; ret
```

Event 3 and `[switch+0x2a1]` are what the screen's other switches use
(e.g. `0xd9e4e0`). State 1 = Manual, as in v15j (his setup sets 1 when
the gear tweakable is 2). EA's switches name their labels the other way
round (`OnLabel="GAMETEXT_OFF"`), so state 1 should show `OffLabel`
"Manual" (inferred; test 1).

### 5.3 Shift zones, `0xb1db08` (part `zones`)

In OnTouchBegin `0xb1da64(G, touch)`, after the drag race listeners and
the GUI hit test. Registers (analysis/touch-shift-zones.md §4): `x19`
touch, `x20` G, `x23 = G+0x10560`, `w25` x, `w24` y (pixels); `x21` is
the result (`cbz x21` → no pedal slot). gb_zones keeps `x19..x28` but
`x21` (it saves `x26..x28`).

1. `x21 = [x23+0xb0]` (the original load).
2. Leave it unless `x21` is 0, the brake widget `[x23+0x18]` or the gas
   widget `[x23+0x20]` (another hit = a HUD component of the controls
   manager).
3. Leave it if `[x23] != [x23+8]` (a listener: the drag race paddles,
   registered at `0x100fb94`).
4. Leave it unless gb_flag() = 1 and IsTiltMethod(GetControlMethod()).
5. The screen object S = `[0x1fb5c10]` (GOT `0x1f6df18` holds the address
   of that variable); W, H = `[S+8]`, `[S+0xc]`, as the game reads them
   (touch input `0x13b913c`, which converts raw touches with them, and the
   layout code `0x10b22e8`). Leave it if S is NULL or W or H is <= 0.
   **v1 read `[0x1fb5c10+8]` (one load short), so its zones never matched
   on a phone** (b61-stable, 2026-11-25: "just brake"). The research note
   and v1's test had the same mistake. Zones, all compares in integers (`100*x` against `p*W`),
   half-open `[lo, hi)`:

   | Method | x | Up y | Down y |
   |---|---|---|---|
   | 0 Tilt A, 8 Tilt C, 9 Tilt C flipped | `100x >= 80W` | `100y < 50H` | `100y >= 50H` |
   | 2 Tilt B | `29W <= 100x < 71W` | `42H <= 100y < 70H` | `70H <= 100y < 98H` |

   Outside: leave it.
6. In a zone: `x21 = 0` (no pedal for this finger), then shift car 0
   (`[G+0x5508]`, transmission `tr = [car+0x450]`) only if: the car and
   `tr` exist, `car+0x80c` (reversing) is 0, `[tr+0x2a0] == 2` (manual)
   and `[tr+0x2c] == [tr+0x54]` (no shift under way; the input update
   shifts only then, `0xc29404`).
   - Up: `if (gear < [tr+0x28] - 1) ChangeGear(tr, +1)`.
   - Down, copied from `0xc29588..0xc295dc`: not from neutral (`-1`);
     `0x15a6e8c(tr)`, `0x15a5a18(tr, gear, 0)`, `0x15a4d64(tr, gear-1, 0)`
     → s0, then `if (s0 < [tr+0xa4]) ChangeGear(tr, -1)`.

### 5.4 Mode, `0xc29378` and `0xc294b0` (part `mode`)

The car input update `0xc29310(car, dt)` runs for **every car of the
race**: the race loop `0xb156e8` calls the car update `0xc28338` for each
slot of `[G+0x5508]` (0xaa0 apart), and that calls `0xc29310`
(`0xc28888`). Only a car driven by an input callback leaves early
(`[car+0x45d]`, set at `0xc2da40` when a `std::function` is installed at
`car+0x460`, cleared at `0xc2db38`; it is called at `0xc29348`): replays,
remote players. AI cars take the path below. Then:

```
0xc29370  x8 = [car+0x450]              ; the transmission
0xc29374  if (!x8) goto 0xc294b4
0xc29378  w8 = [x8+0x2a0]               ; the mode          <- v2: bl gb_mode_pre
0xc2937c  if (!w8) goto 0xc294b4        ; Auto: nothing more
0xc29380  if (!bindings(car+0x710) ...) goto 0xc294ac    ; 0x115c5bc
          ... actions 0x22 / 0x23 bound (controllers): the game's own
          manual shifting, 0xc293f8..
0xc294ac  x8 = [car+0x450]
0xc294b0  [x8+0x2a0] = 0                ; touch: back to Auto  <- bl gb_mode
```

**Why v1 did nothing (b61-stable, 2026-11-25: "Manual does nothing, the
game stays on automatic in every layout"; two bugs: this one, and the
zones' screen size, §5.3 step 5).** Every car starts a race in
mode 0 (tweakable `0x268`, copied at `0x15a43ac`). v1 only replaced the
write at `0xc294b0`, which is after the test at `0xc2937c`: with mode 0
the update leaves at `0xc2937c` and never gets there, so the mode stayed
0 and the zones (mode 2 only) never shifted. v1's emulator check started
at `0xc294ac`, past that test, so it didn't see it.

v3 (v2 without the car test):

```
gb_mode_pre (0xc29378):  if (want_mode(car)) [x8+0x2a0] = 2;  w8 = [x8+0x2a0]
gb_mode     (0xc294b0):  [x8+0x2a0] = want_mode(car)          ; 2 or 0
want_mode(car):          car == [G+0x5508] (car 0; G = *[GOT 0x1f6d5d8], NULL: 0)
                         && gb_flag() && IsTiltMethod(GetControlMethod()) ? 2 : 0
```

`car` is `x19` in `0xc29310` (`mov x19, x0` at `0xc29334`). Car 0 is the
car the touch controls drive (UpdateTouchControls reads car 0's flags,
OnTouchBegin's zones shift it).

**Why v2 stopped the bots (b62-stable, 2026-11-28: "using manual
transmission causes the bots in races to not be able to move").** v2's
`want_mode()` checked only the switch and the control method, which are
the same for every car, so every AI car going through the update was put
in mode 2 too. AI cars have no bindings either, so `0xc294b0` kept them
there, and nothing shifts an AI car in manual: they stayed in the gear
they started in. This note had said AI cars leave at `0xc29344`; that
exit is the input callback, not the AI.

With Manual and a tilt method the mode is 2 before the test, so the
update goes on; touch players have no bindings, so it reaches `0xc294b0`,
which keeps 2. Without Manual nothing changes: gb_mode_pre is the
original load, gb_mode writes 0 as develified. `x8` is kept on each
routine's stack; nothing after `0xc29378` (`0xc29380` sets `x0`) or
`0xc294b0` (`0xc294b4` reloads `x8`) reads `x0..x18`. Tweakable `0x268`
is not touched, and v3 answers 0 for every car but car 0, so AI cars
stay in mode 0. Players with both actions
bound (controllers) take the game's own manual path with mode 2.

The switch polarity (state 1 = Manual) was checked on 2026-11-25: the
GuiSwitch parser (`0x1084670`) puts `OnLabel` in the label at `+0x2c0`
and `OffLabel` at `+0x2b8`; set-state `0x1084230` gives the two labels
fonts 0 / 2 and moves the knob (both labels stay visible). EA's speed
switch (`OnLabel` MPH) logs "Speedometer MPH" and stores 0 for state 0
(`0xd9e8ac`): state 0 = `OnLabel`, state 1 = `OffLabel`, here "Manual".

## 6. The GUI file

`gui` decrypts EA's `DisplayMenu.gui` (RC4, key from the lib,
`tools/rr3_nct.py`; format: [analysis/gui-format.md](../../analysis/gui-format.md)),
edits the XML and encrypts it again. EA's file: 40,984 bytes, md5
`ed4df075720067b48a828c084b3866eb` (Tom's phone). Result: 42,041 bytes,
md5 `71c4ff842a19708d8c0bd2c34e8c5544`, the same as PhilouFox's file
(the tool refuses any other result).

Changes (1-based lines of EA's decrypted XML; each is a `GuiTransform`
`y`):

| Lines | What | y |
|---|---|---|
| 17, 29, 32 | HUD tab label row 1 | -0.22 → -0.27 |
| 20, 23, 26 | label row 2 | 0.135 → -0.03 |
| 41, 44, 47 | switch row 1 | -0.1 → -0.155 |
| 35, 38, 68 | switch row 2 (68 = SWITCH_AUTO_CONTRAST) | 0.25 → 0.09 |

Then, after line 69 (SWITCH_AUTO_CONTRAST's `</GuiSwitch>`), six lines:

```xml
<GuiLabel type="11" id="1376446991" text="Transmission" font="Conduit_Medium" r="255" g="255" b="255" ... anchor="8" ... bestFit="true" ...>
	<GuiTransform x="0.0351288" ... y="0.24" ... width="0.25" ... height="0.07" ... child_anchor="Center" parent_anchor="Center" />
</GuiLabel>
<GuiSwitch type="127" id="1376446990" id_string="SWITCH_MANUAL_GEARBOX" OnLabel="Auto" OffLabel="Manual" sound="menu_click_toggle">
	<GuiTransform x="0" ... y="0.36" ... width="0.180556" ... height="0.120643" ... child_anchor="Center" parent_anchor="Center" />
</GuiSwitch>
```

(full attributes in the tool, `GUI_NEW`). "Transmission", "Auto" and
"Manual" are plain text, not `GAMETEXT_` keys: English in every language.

The file goes to `files/.depot/gui/processed/DisplayMenu.gui` (by hand) or
the server's `assets/` folder (asset update), as the splash layouts
([splash-logo.md](../splash-logo.md)). Without it the lib parts change
nothing on screen: no switch, the flag stays as the file says (Auto when
there is no file).

## 7. Emulator checks

`tools/tests/rr3_gearbox_test.py` (unicorn) runs the lib's own code at
each hook with the cave, GetControlMethod, IsTiltMethod and ChangeGear for
real: 4,290 touches per lib (every method 0..10, every zone edge, two
screen sizes) against a reference of the table above; the shift rules
(top gear, neutral, over-rev with the lib's own block `0xc29588..0xc29610`
on the same state, mode, reversing, pending shift, no car, other widgets,
drag listener, switch off); the mode: the input update from `0xc29370`
(before its mode test) to `0xc294b4`, from mode 0, 2 and 7, every method,
Manual on and off, for car 0 and an AI car, on develified, v1 (ends in 0
from mode 0: the b61 bug), v2 (the AI car ends in 2: the b62 bug) and v3
(2 for car 0 only; no game object: 0); v1 and v2 are also read, upgraded
and restored by the tool; the file (bad magic, version
0, short file, read once, re-read after a reset); the switch setup and
handler. The GUI edit is checked against PhilouFox's diff, and `gui` on
EA's file (`game/gui/DisplayMenu.gui`, added 2026-11-24) gives
PhilouFox's md5 `71c4ff842a19708d8c0bd2c34e8c5544`.

## 8. Open points (test in game)

1. **Reverse.** In mode 2 the zones never engage reverse. The controller
   path does (`0xc2967c..0xc29690`: down from neutral when nearly stopped
   sets `car+0x80c`), and the pedal code at `0xc2ae24..0xc2b1d0` also
   handles `car+0x80c` when the mode isn't 0 (not traced). If a stopped
   car can't reverse with the brake in Manual, a later version can copy the
   controller's neutral → reverse step.
2. HUD buttons of the other managers (`G+0x10ba0`, `G+0x10b70`,
   `G+0x10d88`) still get the touch after a zone shift; which buttons sit
   in a zone is not known.
3. Car 0 = the local player in every mode (OMP, replays): inferred.
4. Standing start: the gear at the start in mode 2 (1st or neutral).
5. Gamepad players with `0x22`/`0x23` bound: their mode comes from
   tweakable `0x268` (0), so Manual does nothing for them.
