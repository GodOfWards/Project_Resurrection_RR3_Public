# EA debug menu (detailed)

How the developer debug menu is built, how EA opened it, what keeps it
closed in the release build, and the changes `tools/rr3_debug_menu.py`
makes to open it (parts `menu` and `race`). Its other parts (`nosales`,
`settings`, `noskillcalc`, and `trim` for `--limited`, the debug menu limited) are in
[ai-difficulty-details.md](ai-difficulty-details.md). Summary: [debug-menu.md](../debug-menu.md). Research notes:
[`analysis/debug-menu.md`](../../analysis/debug-menu.md).

> **One APK for every GPU.** Target: `lib/arm64-v8a/libRealRacing3.so` from
> RR3 v14.0.1, the latest `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (BuildID `2de55b89018a3c996c8ef863db591296`, develified md5
> `0e8cc145c5a8b5d9e8ee9a4cb9483793`). In `.text`, address = file offset.
> Ghidra loads this library at base 0x100000, so its addresses are 0x100000
> higher (Ghidra `0x209d6d8` = `0x1f9d6d8` here).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Status: confirmed in game 2026-10-12 on the combined build plus this patch.
Tom opened it from the main menu by tapping quickly in the bottom-right corner
of the screen, to the right of the messages (envelope) icon, which matches the
corner zones described below. **Any corner works** (Tom, 2026-10-28, b45):
three quick taps in any of the four corners open the menu. Individual entries are not all tested.

## How it was found

Static analysis of the develified library only (Ghidra and `llvm-objdump`), no
outside source. In order:

1. **Start: the label list.** Tom's Ghidra decompile of `_INIT_48` showed a
   static initializer filling an array with strings such as
   `Character|Unlock + Own Everything`. These are plain text in `.rodata`
   (for example `Debug Race Selector: ` at file offset 0x441530).
2. **Who uses the array.** Following references to the array (0x1f9d6d8) led
   to the function that adds each label as a button (0xe1d8bc) and to the
   handler table next to it (0x1e78b70).
3. **Class name.** That function is called through a vtable (0x1e78918).
   The vtable points to C++ type info (RTTI), which keeps class names as
   plain text in mangled form, for example
   `N9FrontEnd219MainMenuCheatScreenE`. That gave the name
   `MainMenuCheatScreen`. EA's build also left source paths as plain text,
   for example `E:\dev\builds\r3_update_a\source\src\frontend2\MainMenuCheatScreen.cpp`
   (0x38ec32).
4. **Who opens it.** Following who calls the screen's "show" vtable slot
   (0x128) through manager+0x420 led to two places: the `GuiCheatProtector`
   tap logic (0x10e8aa0) and `onCheatInputDone` (0x10e85e0).
5. **The password.** `onCheatInputDone` is a function the library exports
   for Java, so its full name is in the export list (`.dynstr`, offset
   0x7dcd). Its code loads one string address and passes it, together with
   the typed text, to `strcmp`:
   ```
   10e8668: adrp x1, 0x3f7000
   10e866c: add  x1, x1, #0x812      ; x1 = "Ironmint" (0x3f7812)
   10e8670: mov  x0, x20             ; x0 = text the player typed
   10e8674: bl   strcmp
   10e8678: cbnz w0, 0x10e86c0       ; no match -> skip
   ```
   So the password was found by reading the comparison, not by scanning for
   odd strings. (On its own, `Ironmint` does not stand out among the
   library's tens of thousands of strings.) The name likely mixes Firemint and
   IronMonkey, the two studios merged into Firemonkeys; that part is a
   guess.
6. **The gate.** The same functions check byte +0x561 before doing anything.
   Searching for code that writes +0x561 found only `ESportsDemoBase`
   (0xd01010). The race selector was found the same way, by listing the
   callers of the cheats-allowed getter 0x10e87c4.

### Where the strings are

All plain ASCII, not encrypted, in the uncompressed `libRealRacing3.so`
(offsets are file offsets in the develified build):

| String | Offset | Section | Bytes / note |
|---|---|---|---|
| `Ironmint` | 0x3f7812 | `.rodata` | `49 72 6f 6e 6d 69 6e 74 00` |
| `Java_com_firemint_realracing_MainActivity_onCheatInputDone` | 0x7dcd | `.dynstr` | export name Java calls |
| `...\src\frontend2\MainMenuCheatScreen.cpp` | 0x38ec32 | `.rodata` | leftover source path |
| `Debug Race Selector: ` (first menu label) | 0x441530 | `.rodata` | |
| `N9FrontEnd221DebugRaceSelectScreenE` | 0x4d204c | `.rodata` | RTTI class name |

Any hex editor shows them, or in Termux:
`strings -t x libRealRacing3.so | grep -E 'Ironmint|MainMenuCheatScreen'`.
The logic (taps, flag checks) is compiled ARM64 code in `.text` and needs a
disassembler to read.

### Hex extract: the password and the code that checks it

A binary has no line numbers. Positions are byte offsets in the file; the
"row" is what a hex editor shows at 16 bytes per row, counting row 1 at
offset 0 (row = offset / 16 + 1). Develified `libRealRacing3.so`.

**The password string**, rows 259,969–259,971 (offsets 0x3f7800–0x3f782f).

As a hex editor shows it:
```
003f7800  66 6f 72 6d 20 74 6f 20 74 65 78 74 00 43 6c 69  form to text.Cli
003f7810  70 00 49 72 6f 6e 6d 69 6e 74 00 4c 6f 63 6b 65  p.Ironmint.Locke
003f7820  64 4c 61 72 67 65 00 52 61 63 69 6e 67 44 69 66  dLarge.RacingDif
```
Translated: row 259,970, from its third byte (offset 0x3f7812):
```
49 72 6f 6e 6d 69 6e 74 00
I  r  o  n  m  i  n  t  (00 = end of string)
```
The text around it belongs to unrelated strings stored next to it.

**The code that checks it**, rows 1,108,071–1,108,072 (offsets
0x10e8660–0x10e867f), inside `onCheatInputDone`.

As a hex editor shows it:
```
010e8660  08 84 55 39 e8 02 00 34 61 98 ff f0 21 48 20 91  ..U9...4a...!H .
010e8670  e0 03 14 aa ff bd 34 94 40 02 00 35 60 2a 41 f9  ......4.@..5`*A.
```
Translated (each 4 bytes is one ARM64 instruction, stored little-endian, so
`08 84 55 39` is the instruction word 0x39558408):
```
10e8660  08 84 55 39  ldrb w8, [x0, #0x561]  ; read the cheats-allowed flag
10e8664  e8 02 00 34  cbz  w8, fail          ; flag 0 -> stop
10e8668  61 98 ff f0  adrp x1, 0x3f7000      ; x1 = page holding the password
10e866c  21 48 20 91  add  x1, x1, #0x812    ; x1 = 0x3f7812 = "Ironmint"
10e8670  e0 03 14 aa  mov  x0, x20           ; x0 = text the player typed
10e8674  ff bd 34 94  bl   strcmp            ; compare the two strings
10e8678  40 02 00 35  cbnz w0, fail          ; different -> stop
10e867c  60 2a 41 f9  ldr  x0, [x19, #0x250] ; match -> continue, open the menu
```
The ASCII column of the code rows is meaningless: those bytes are machine
code, not text. The password is only visible at the address the code points
to.

Reproduce in Termux:
```sh
od -A x -t x1z -j 0x3f7800 -N 48 libRealRacing3.so
od -A x -t x1z -j 0x10e8660 -N 32 libRealRacing3.so
```

## The menu

- **Labels.** A static initializer (Ghidra `_INIT_48`, 0xe19598) builds an
  array of 317 (0x13d) `std::string` labels at 0x1f9d6d8, written
  `Category|Sub|Item` (for example `Character|Unlock + Own Everything`).
  Entry 0 is `Debug Race Selector: `.
- **Screen.** Class `FrontEnd2::MainMenuCheatScreen` (vtable 0x1e78918,
  constructor 0xe1d374, 0x5e0 bytes). `MainMenuManager` always creates it at
  startup (0x14c0244) and keeps it at manager+0x420.
- **Handlers.** 0xe1d8bc adds every label as a button, each with a handler
  taken from a table of member function pointers at 0x1e78b70 (16 bytes per
  entry). 294 handlers contain real code; 23 are a bare `ret` (for example
  `Character|Simulate failed VIP purchase`, `Career|Tutorial|Placeholder`).
  Example: `Character|Unlock + Own Everything` is entry 15, handler 0xa67184.
- **Run-time entries.** After the static entries (`0xe1d8bc`), the menu
  builder (`0xe27700`) calls 22 setup functions (`0xe27830`..`0xe278f8`)
  that add more entries through AddCheat (`0xe266d8`) and `0xe2f9f8`: for
  example the rest of the AI category (skill override, series skill),
  Time, Ads, Metagame Debugging, Daily Rewards, Web Browser, and one entry
  per wallet, car, quest, product or WTT/TTC/LTS series. `Be Rich` (14) and
  `AI|Placeholder` (50) are static entries. The menu also has the skill
  slider (widget id 999) and the CLEAR / SAVE / RUN MACRO buttons
  (`0xe2f70c`). Every entry, static and run-time:
  [analysis/debug-menu-entries.md](../../analysis/debug-menu-entries.md).

## How EA opened it (develified)

A `GuiCheatProtector` widget (vtable 0x1eb8f30, constructors 0x10e880c and
0x10e88c0) sits in screens. Code creates one in the cheat screen (0xe27258)
and in `PauseMenuManager` (0x14df0bc). GUI layout XML can add more (factory
id 0x66, registered at 0x14a6b30); the main menu has one, as the in-game
test showed.

1. **Touch** (0x10e8d30): flags the touch at +0x258 if it lands within 1/10
   of the screen width of any of the four screen corners.
2. **Release** (0x10e8dbc): if cheats are allowed (see below), counts corner
   taps in +0x260. The counter starts at -1. The first tap arms it, and each
   tap resets a timer (+0x25c, advanced by 0x10e8a40). If more than 500 ms
   (0x1f5) pass, the counter goes back to -1. The third quick tap calls
   0x10e8aa0.
3. **Prompt** (0x10e8aa0): if the global "unlocked" flag (0x1fa2b28, through
   GOT 0x1f75d20) is already set, it opens the menu at once. Otherwise it
   calls Java `showCheatInput` to show a text box.
4. **Password** (`Java_com_firemint_realracing_MainActivity_onCheatInputDone`,
   0x10e85e0): compares the text with `Ironmint` (0x3f7812). On a match it
   opens the menu (manager+0x420, vtable slot 0x128) and sets the unlocked
   flag.

## What keeps it closed

Steps 2, 3 and 4 first check byte +0x561 of the game settings object (from
`[[GOT 0x1f6d5d0]+0x28]`, vtable slot 0x80, then slot 0x20). The getter
0x10e87c4 returns the same byte and has 13 other callers. The only game code
found that writes it is `ESportsDemoBase` (0xd01010), which sets it to 1
when bit 60 of its settings bitset is set. In normal play it stays 0, so
corner taps do nothing.

## The patch

Part `menu`: two changes, both inside `GuiCheatProtector` code. Byte +0x561 and its getter
are left alone, so the other 13 checks behave as develified.

| Address | Develified | Patched | Effect |
|---|---|---|---|
| `0x10e8dfc` | `08 84 55 39` `ldrb w8, [x0, #0x561]` | `28 00 80 52` `mov w8, #1` | Corner taps count |
| `0x10e8ab4` | `37 74 00 b0` `adrp x23, 0x1f6d000` | `f3 03 00 aa` `mov x19, x0` | Prompt function: |
| `0x10e8ab8` | `f7 ea 42 f9` `ldr x23, [x23, #0x5d0]` | `74 74 00 b0` `adrp x20, 0x1f75000` | load the address of the |
| `0x10e8abc` | `f3 03 00 aa` `mov x19, x0` | `94 92 46 f9` `ldr x20, [x20, #0xd20]` | unlocked flag and jump |
| `0x10e8ac0` | `e8 02 40 f9` `ldr x8, [x23]` | `39 00 00 14` `b 0x10e8ba4` | to its own "unlocked" path |

The path at 0x10e8ba4 is the function's own: it hides the protector, opens
the menu through manager+0x420, sets the unlocked flag through `x20`, and
returns through the normal epilogue. The function's prologue (0x10e8aa0 to
0x10e8ab0) is unchanged, so the registers it restores are the ones it saved.
Java (`showCheatInput`, `isCheatInputShown`) is never called, so the patch
does not depend on the APK's Java code, and no password is needed.

20 bytes change in total. md5 of the result:

| Input | Output md5 |
|---|---|
| Develified | `c588cffef4a2d17cb3dc78156fae500d` |
| Combined build `08a93af7fac3497a3a2a5c457d2e5ab5` | `026aa5a6a091fc4482e9cc9f5f06d760` (confirmed in game) |
| Combined build, `--parts menu,race` (default) | `f787b4e4c5f59797a0a04675a14b7709` (confirmed in game 2026-10-13) |

`check` reports develified, patched or partly patched, and the tool refuses a
library whose bytes at these addresses are neither. `--restore` writes the
develified instructions back; restoring the combined build gives back
`08a93af7fac3497a3a2a5c457d2e5ab5` exactly.

A result with part `nosales` develified is refused unless all of SetupSaleCheats
(0xe2f2b4..0xe2f70c, 1112 bytes) is develified again (sha256
`a05a3e38...514271cd`): with `nosales` develified the menu builder calls that
function, and code of `settings`, `trim` or `rr3_username.py` there would
crash it. Restore `rr3_username.py` first.

## Part `menu` v2: no menu in online and leaderboard races (issue #635)

Anti-cheat (#606, #613), Tom 2026-11-10. **Not tested in game.**
`menu@v2` was the default from 2026-11-10 (v3 since 2026-12-07,
below); `--menu-version 2` writes it, `--menu-version 1` writes v1
(the table above).

**What changes for the player.** The three corner taps do nothing during:
- an OMP match (public, invite, and Race Selector P2P);
- any LTS race: WTT, TTC, plain and community LTS, championship / Seasons
  rounds;
- any Time Trial, career TTs included, since every Time Trial uploads its
  result and ghost.

Normal career races and every Race Selector race (its Time Trials
included) keep the menu, and so do all menus outside a race. "During"
means while a game mode exists: the race, its pause menu and its results.
The block covers both things the taps open: the debug menu (cheat screen)
and the pause menu's tweak panel (Win, Player AI, Lose, Restart, Dmg Opp 5X,
Fix Physics Steps, ...).

**Why one site is enough.** The main menu and the pause menu use the same
`GuiCheatProtector` class, so the same release handler (0x10e8dbc). Every
tap is checked at 0x10e8dfc before the tap counter moves. The pause menu
puts its tweak panel inside the protector's own hidden panel (`+0x250`,
filled at 0x14df14c / 0x14df198, then `CreatePauseTweaksCheatButtons`
0x14df1a4), and the third tap shows that panel. Research:
[analysis/debug-menu.md](../../analysis/debug-menu.md), "Blocking the menu
in online and leaderboard races".

| Address | Develified | v1 | v2 |
|---|---|---|---|
| `0x10e8dfc` | `08 84 55 39` `ldrb w8, [x0, #0x561]` | `28 00 80 52` `mov w8, #1` | `45 0f fc 97` `bl 0xfecb10` |
| `0x10e8ab4..0x10e8ac4` | (table above) | (table above) | the same as v1 |
| `0xfecb10..0xfecbb4` | dead benchmark-table function | develified | `menu_gate`, 41 instructions |

`menu_gate` ([tools/asm/rr3_debug_menu_gate.s](../../tools/asm/rr3_debug_menu_gate.s))
returns `w8` = 1 (the tap counts) or 0 (the handler's own `cbz w8` skips
it). It is a leaf that uses only `x8`..`x15`; the handler saved `x30`
and keeps only `x19` and `w8` after the call. Its test, in order:

1. OMP object `[[GOT 0x1f6dac0]]`, state `+0x4cc` in 3..8 (a match in
   progress, the test `rr3_omp.py` `stock` uses) → blocked.
2. Game `[[GOT 0x1f6d5d8]]`; game mode `[game+0x10d88]` 0 (no race) →
   allowed. The event pointer `[game+0x113a0]` is not cleared after a
   race, so it is read only while a mode exists.
3. Race mode `[game+0x10c78]` 24 (online multiplayer) → blocked.
4. Event `[game+0x113a0]`; null → allowed.
5. Race mode 18 (Time Trial) and event id `[event+0]` not 18130 (the Race
   Selector's event) → blocked.
6. Stream `[[event+0x130]+0x108]`, type `+0x30` 7 (LTS) → blocked. The
   TT finish tests the same field at 0x1044b28.
7. Otherwise → allowed. A null tier or stream pointer is allowed.

The cave: `rr3_patch_sites.py caves` lists 0xfec9c4..0xfede6c (dead
function, no `requires`); `settings` v5's `pin_saved` ends at 0xfecb10, so
v2 takes 0xfecb10..0xfecbb4. Check: `tools/tests/rr3_debug_menu_gate_test.py`
runs the handler with the gate in an emulator for every case above (and
v1: every case counts).

**What it does not cover:**
- The clock (Time Add/Remove, WTT Set rows, Pin date) is changed in the
  main menu before the race; with Override Server Time YES the phone's own
  date does the same. The server's week check (#606 T1) covers that.
- A toggle set in an allowed race could stay on in a later blocked one.
  Fix Physics Steps and Player AI are removed for that reason (parts
  `nophysfix` and `noplayerai`, below). Debug pause only resumes the game
  and leaves nothing behind. The other toggles (Free cam, Orbit cam, Player
  Skill +/-, Toggle Tweakables / ImGui) were not traced. ImGui is
  covered since `menu` v3 (below); Tweakables in the same section.

## Part `menu` v3: ImGui hidden in the same races (issue #1498)

Anti-cheat, Tom 2026-12-07 (#1498 A1(b)). **Not tested in game.**
`menu@v3` was the default on 2026-12-07 until v4 (below); `--menu-version 3` writes it, `--menu-version 2` v2,
`--menu-version 1` v1. Research: [analysis/imgui-stat-overrides.md](../../analysis/imgui-stat-overrides.md)
(§5 and §10).

**Why.** The pause panel's Toggle ImGui flips one global byte that nothing
resets, so ImGui turned on in a career race (or by the main menu's System ›
ImGui toggle, entry 189) was still drawn, and still took input, in a later
WTT, Time Trial or OMP race, where v2 only blocks the corner taps. Its car
window has **Attach Debug Performance** and the **Racers** window edits
`OverrideTopSpeed`, `OverrideAcceleration`, `OverrideStoppingPower`,
`OverrideGrip`, ... of the race car; the 10451 upload (and probably OMP
FinishedMatch) sends a snapshot of the race car's stats taken at track load,
before any override, so the server never sees it
([analysis/legal-car-stats.md](../../analysis/legal-car-stats.md) §1).

**What changes for the player.** In every race `menu_gate` blocks (the v2
list: OMP states 3..8, online mode 24 with Race Selector P2P, every LTS
race, every Time Trial except the Race Selector's, event 18130) no ImGui
menu bar or window is drawn, and the game takes the screen touches. The
switch itself is left as it is: after the race ImGui is back. Career and
Race Selector races keep ImGui. A mode added to `menu_gate` later is covered
too.

**Where ImGui reads its switch** (byte 0x1fa2ba9, GOT 0x1f6e7a0):

| Reader | What it does with it |
|---|---|
| 0x10fa070 (main menu bar, from the frame at 0x1406354) | draws the bar if switch OR second flag; else skips to its end (0x10fa4e0) |
| 0x10fa53c (per-window begin, 70+ callers) | returns false, so the window isn't drawn, unless switch OR second flag |
| 0xcd5e6c (touch input handler) | returns before giving the touch to the game while the switch is on |
| 0x109c72c (hardware-keyboard debug keys) | flips the switch on a key, only when cheats are allowed (`+0x561`, eSports demo only; guard byte 0x1f83df0 = 1) |

The second flag is the byte 0x1fa2ba8 (GOT 0x1f76030), bit 0: the lib has
no writer for it (`.bss`, only the two reads above), so it stays 0; v3
gates it anyway. Every game ImGui window found goes through 0x10fa53c: the
car window 0xb15960 (Racers, Attach Debug Performance), the other windows
of 0x13b0498, the Tweakables-mode windows 0x14cb278. The only Begin call
outside it is the RecPack debug popup (0x13f4060), shown only after a gated
window opened it (store debug info, no car stats).

**The patch:**

| Address | Develified | v2 | v3 |
|---|---|---|---|
| `0x10e8dfc`, `0x10e8ab4..` | (v2 table) | (v2 table) | the same as v2 |
| `0xfecb10..0xfecba0` | dead benchmark-table function | `menu_gate` (first 36 of 41) | `menu_gate`, 36 instructions |
| `0xfecba0..0xfecbb4` | dead benchmark-table function | `menu_gate` (last 5) | `imgui_orr` 0xfecba0, `imgui_ldrb` 0xfecba8 |
| `0x10fa0bc` | `08 01 09 2a` `orr w8, w8, w9` | develified | `b9 ca fb 97` `bl 0xfecba0` |
| `0x10fa584` | `08 01 09 2a` `orr w8, w8, w9` | develified | `87 c9 fb 97` `bl 0xfecba0` |
| `0xcd5ee8` | `08 01 40 39` `ldrb w8, [x8]` | develified | `30 5b 0c 94` `bl 0xfecba8` |

Code: [tools/asm/rr3_debug_menu_gate_v3.s](../../tools/asm/rr3_debug_menu_gate_v3.s).
`menu_gate` makes the same checks in the same order as v2 (list above); it
is 5 instructions shorter because it adds 0x10000 to the game pointer once
(`add x10, x10, #0x10, lsl #12`) and reads `+0xd88`, `+0xc78`, `+0x13a0`
from there instead of building each offset with `mov`/`movk`. That frees
the room for the two entries in v2's own slice (the cave has no other free
room big enough):

```
imgui_orr:  orr  w8, w8, w9      // the replaced instruction
            b    imgui_test
imgui_ldrb: ldrb w8, [x8]        // the replaced instruction
imgui_test: cbnz w8, menu_gate   // on: w8 = 1 where allowed, 0 where blocked
            ret                  // off: w8 = 0, as before
```

The check runs every frame, at the reads, not at the toggle. The callers
saved `x30` in their prologues; `menu_gate` uses only `x8`..`x15` and no
FP registers, and none of the three sites keeps anything in `x9`..`x15`
across the call (the window begin's `x0`, `x1`, `s0`, `s1`, window id,
flags and size, are untouched). When ImGui is off, the cost is one `b` and
one `cbnz`.

**Check:** `tools/tests/rr3_debug_menu_gate_test.py` runs the lib's own
code for each case of the v2 list: the corner tap (v3 gives v2's result),
the menu bar's and the window begin's reads (from the GOT loads to the
branch), and the touch handler from its start. With the switch or the
second flag on: drawn and touches to ImGui where allowed, hidden and
touches to the game where blocked; develified and v2 draw in every case.

**What it does not cover:**
- A `DebugCarPerformance` attached in an allowed race lasts until the next
  race load, which builds a new performance object (analysis note §4); a
  Restart without a reload probably keeps it (not checked). Restart keeps
  the same event and mode, so a career race stays allowed.
- Tweakables (the other route to `DebugCarPerformance`, 0x14e4574): the
  pause panel's Toggle Tweakables is blocked by v2 in these races, and the
  Tweakables menu can't be carried in: every game state change
  (0x13b6000, which also sets the in-race state `game+0x1c0` that the menu
  needs) resets it (0x13b6084). The hardware-keyboard debug keys
  (0x109c72c, keys at `+0x3bc` / `+0x3c0` of its key table) also toggle
  Tweakables, with no cheats check; whether that handler is ever enabled
  on a phone (byte `+8` of its key table) was not traced (#1498). Closed
  in `menu` v4 (below).

## Part `menu` v4: no Tweakables menu in the same races (issue #1498)

Anti-cheat, Tom 2026-12-07 ("gate the Tweakables keyboard route too").
**Not tested in game.** `menu@v4` is the default since 2026-12-07;
`--menu-version 3` writes v3.

**Why.** Opening the Tweakables menu attaches a `DebugCarPerformance` to
the player's car (0x14e4574) and lists its `Override*` stats as
tweakables. The menu is created by one function, the toggle 0x13bd268,
which has two callers: the pause panel's Toggle Tweakables (blocked in
gated races since v2) and the hardware-keyboard debug-key handler
0x109c72c (0x109d3d8, 0x109d410), which checks no cheats flag. With a
keyboard on the phone, if that handler is enabled (not traced), a key
could open Tweakables in a WTT or OMP race.

**What changes.** In every race `menu_gate` blocks, the toggle no longer
creates the menu, whoever calls it. In career and Race Selector races it
works as before; closing an open menu (its first branch) is unchanged.

**The toggle** (develified): if a menu is open (`game+0x1800`), reset it
(close); else, only if the game state `game+0x1c0` is 1 (in a race),
`new` 0x270 bytes, construct it (0x14e2b60) and store it.

| Address | Develified | v4 |
|---|---|---|
| `0x13bd298` | `08 c0 41 b9` `ldr w8, [x0, #0x1c0]` | `ea c5 f0 97` `bl 0xfeea40` |
| `0xfeea40..0xfeea50` | dead benchmark function (cave 0xfedf4c..0xfeeb98) | `tweak_gate`, 4 instructions |
| v3's sites | (v3 table) | the same as v3 |

[tools/asm/rr3_debug_menu_tweak_gate.s](../../tools/asm/rr3_debug_menu_tweak_gate.s):

```
tweak_gate: ldr  w8, [x0, #0x1c0]   // the replaced instruction: game state
            cmp  w8, #1             // in a race?
            b.eq menu_gate          // yes: w8 = 1 allowed, 0 blocked
            ret                     // no: w8 unchanged (not 1: no menu)
```

The toggle's own `cmp w8, #1` / `b.ne` (0x13bd29c, 0x13bd2a0) then
creates the menu only for w8 = 1. The toggle saved `x30`; after the call
it uses only `w8`, `x19` (game+0x1800) and `x20`, so `menu_gate`'s
`x9`..`x15` are free. The cave's free part starts at 0xfeea40
(`rr3_patch_sites.py caves`; the cave has no `requires`), within a
`b.eq` of `menu_gate` (0xfecb10).

**Check:** `tools/tests/rr3_debug_menu_gate_test.py` runs the toggle on the
game object for every case of the v2 list (operator new, the constructor
and the reset stubbed): v4 creates the menu in a race only where the
debug menu is allowed, never out of a race, and closes an open one
everywhere; develified and v3 create it in every race.

## Part `nophysfix`: Fix Physics Steps removed (issue #635, #613)

The pause tweak panel's "Fix Physics Steps" toggles a `.bss` byte
(0x1f973d8) that makes every frame run exactly one 16 ms physics step, so
the game runs at FPS / 62.5 (slow motion at 30 FPS:
`analysis/frame-rate.md` on branch `claude/fps-physics-research`). The
byte stays set until the game restarts, so turning it on in a career race
would carry it into a WTT, past the `menu` v2 block. Every build: the
toggle returns at once.

| Address | Develified | Patched |
|---|---|---|
| `0x14e935c` | `28 54 00 d0` `adrp x8, 0x1f6f000` | `c0 03 5f d6` `ret` |

The button still shows and does nothing; the flag stays 0. Not tested in
game.

## Part `noplayerai`: the pause panel's Player AI removed (issue #635)

Tom, 2026-11-18. Every build. **Not tested in game.**

- The button's std::function (vtable 0x1edf280, `operator()` 0x14e8df8)
  toggles tweakable **#46** (0x146007c(46)), posts
  `GuiEvent_TweakableUpdate`, then `GuiEvent_ResumeGame`.
- Tweakable #46 is a byte in the global tweakables table
  `[[GOT 0x1f6d670]]`: entry 46 at `+0x1590` (0x78 bytes each), value at
  `+0x15d0`, pointer to it at `+0x15d8`. The tweakables setup 0x144c728
  sets it to its default (`.bss` 0x1fb5858) at startup and from the "reset
  tweakables" entry (#0x32b); no race start resets it.
- Every race start reads it: 0xc2d804(car, w1) sets `car+0x45b` =
  (#46 off) && w1. About 50 race-setup sites in many game modes call it,
  the Time Trial one at 0x104555c. Other readers: 0xb1c858 (race load),
  0xd6071c (UI).
- So, turned on in a career race (where `menu` v2 lets the panel open), it
  stayed on in the next WTT, TTC or OMP race. Most likely the AI then
  drives the player's car (not confirmed in game).
- 0x14de000 has the same body but no reference was found (dead code).
- "Debug pause" (`operator()` 0x14e8f34, vtable 0x1edf300) only posts
  `GuiEvent_ResumeGame` (0x10e939c, the normal resume path 0xb10604): no
  flag, nothing carried over, left as it is.

| Address | Develified | Patched |
|---|---|---|
| `0x14e8df8` | `ff 83 01 d1` `sub sp, sp, #0x60` | `c0 03 5f d6` `ret` |

The button still shows and does nothing; #46 stays at its default. Check:
`tools/tests/rr3_debug_menu_gate_test.py` (develified, the body toggles #46
and posts its events; patched, it returns at its first instruction).

## Part `nowin`: the pause panel's Win removed (#606 A8)

Tom, 2026-11-11: the pause tweak panel's **Win** button finished the race
at once, so it goes in every race, not only in the races `menu` v2 keeps
the panel closed in (career and Race Selector races too; Race Selector
P2P rooms are covered either way). Every build. **Not tested in game.**

- `CreatePauseTweaksCheatButtons` (0x14df6b4) makes the button at
  0x14dfbf4 (label "Win", 0x430ea4). Its action is a 0x40-byte callback
  made just before (0x14dfb60..0x14dfb98) that binds a member function
  through GOT 0x1f7aa00 = **0x14e889c**, with the pause menu as `this`.
  That GOT slot is the function's only reference.
- 0x14e889c gets the current race object (0xf95024 on `[GOT 0x1f6d720]`,
  or 0xfd6430), calls 0x1169310(race, 1) (the finish, not traced
  further), then 0x10f796c(this+0x290) (closes the panel).

| Address | Develified | Patched |
|---|---|---|
| `0x14e889c` | `fd 7b be a9` `stp x29, x30, [sp, #-0x20]!` | `c0 03 5f d6` `ret` |

The button still shows and does nothing. Check:
`tools/tests/rr3_debug_menu_gate_test.py` (the develified function runs on
to its callees; patched, it returns at its first instruction).

## Part `race`: Debug Race Selector (confirmed in game 2026-10-13)

The first menu entry, `Debug Race Selector: OFF/ON`, only flips a global
flag (handler 0xa685c4, flag 0x1f9d460 through GOT 0x1f6e598). The button
that opens the selector (`BTN_DEBUG_RACE`, screen `DebugRaceSelectScreen`,
settings `quickRaceLapCount`, `quickRaceDifficulty`,
`quickRaceOpponentsEnabled`) is shown only when that flag is on **and** the
cheats-allowed getter 0x10e87c4 returns true. The `menu` part leaves the
getter alone, so with only `menu` the button stays hidden (seen in game
2026-10-13: flag ON, no new button on the career event map).

The `race` part changes the three calls that decide it:

| Address | Develified | Patched | Where |
|---|---|---|---|
| `0xd9bfe8` | `f7 31 0d 94` `bl 0x10e87c4` | `20 00 80 52` `mov w0, #1` | ESportsMainMenu (0xd9bf40) |
| `0xdb6e20` | `69 c6 0c 94` `bl 0x10e87c4` | `20 00 80 52` `mov w0, #1` | EventMapScreen (0xdb6afc) |
| `0xd983b0` | `05 41 0d 94` `bl 0x10e87c4` | `20 00 80 52` `mov w0, #1` | DebugRaceSelectScreen check (0xd983a0) |

The first two show the button. With only those two (md5
`56913634e777a1f82f133d4219e19d3d`) the white Σ button appeared on the career
screen in game (2026-10-13), but tapping it did nothing.

Why: tapping the button (id 20300, handler in EventMapScreen 0xdb58a8) goes to
the screen named `DebugRaceSelectScreen`. That screen (vtable 0x1e6a6c0,
typeinfo 0x1e6aa18) runs a check at 0xd983a0 (vtable slot 21): if the
cheats-allowed getter returns false it calls 0x14a4f3c, which pops every
screen back to the root, so the selector closes straight away. The third
change makes that check always pass.

The getter and its other 10 callers (debug overlays, a track export tool and
other developer code) stay develified. On the combined build with `menu` the result
with all three is md5 `f787b4e4c5f59797a0a04675a14b7709`. Confirmed in game
2026-10-13: tapping Σ opens the selector and any race mode can be started.
`--parts menu` builds without it.

### Keeping Debug Race Selector ON between starts (part `settings` v2, issue #102)

Research 2026-10-21 (`analysis/debug-menu.md`), not tested in game.

- **The flag** is one byte at `0x1f9d460` in `.bss` (GOT `0x1f6e598`,
  `R_AARCH64_RELATIVE`). `.bss` is zeroed when the library loads and nothing
  saves the byte, so the entry is OFF after every start.
- **Only writer:** the entry's handler `0xa685c4`:
  `ldrb w9, [x8]` ; `eor w9, w9, #1` ; `strb w9, [x8]` (`0xa685dc`..`0xa685e4`),
  then `bl 0xe32728` (menu refresh, `x0` = the cheat screen, kept in `x19`)
  and `b 0xa679a0` (the common tail of 4 handlers). Nothing else is set up.
- **Readers:** ESportsMainMenu (`0xd9bfe0`), EventMapScreen (`0xdb6e18`,
  method `0xdb6afc` in the vtable at `0x1e6c600`) and the entry's ON/OFF
  label (`0xe32a70`). They read the byte when the screen or the label is
  built, so setting it at the profile-load moment that part `settings`
  already uses (`0x12f1c0c`, at startup) is early enough.

Part `settings` v2 keeps it in the same file as AI Skill. The hook:

| Address | Develified | Patched |
|---|---|---|
| `0xa685e4` | `09 01 00 39` `strb w9, [x8]` | `3a 1c 0f 14` `b 0xe2f6cc` (`race_toggle`) |

`race_toggle` does the same `strb`, calls `settings_save`, sets `x0` back
from `x19` and jumps to `0xa685e8`. File format, code and every byte:
[ai-difficulty-details.md](ai-difficulty-details.md#keeping-the-settings-between-game-starts-parts-settings-and-noskillcalc).
v4 moves this hook to `0xa685e8` (below).

### Keeping Override Server Time (part `settings` v4, issue #195)

Research 2026-10-22 (`analysis/online-multiplayer.md`, "Debug menu Time"),
code 2026-10-27, not tested in game.

- **What it does:** **Time > Override Server Time** YES makes the game's
  time function `0x14163f4` return the phone's clock (`time(NULL)`) plus
  **Server Time Offset**, instead of Cloudcell's server time. With our
  servers the server time never arrives (`GET /time` gets no answer,
  issue #197), so with NO the Online Multiplayer cards stay frozen.
- **The switch** is one byte at `0x1fb5520` in `.bss` (GOT `0x1f6dcf8`), so
  it is NO after every start; nothing in the game saves it.
- **Only writer in normal play:** the entry's handler `0xa68848`, which has
  no stack frame: `ldrb w9, [x8]` ; `eor w9, w9, #1` ; `strb w9, [x8]`
  (`0xa68850`..`0xa68858`), then `b 0xe32728` (the menu refresh, `x0` =
  the cheat screen). The `MachineLearningEnvironment` constructor
  (`0x9fd278`, a test mode) also sets it to 1.

**Decided (Tom, 2026-10-27):** YES by default for everyone; a player can
set it to NO, and that is kept. YES whenever the file has no value for it
(no file, or a file from v1-v3). Server Time Offset and Force Unreliable
Time are not kept. Force Unreliable has no effect in develified libs, whose
"is the time reliable" check at `0x1416554` always answers yes; every Time
entry is listed in [analysis/debug-menu.md](../../analysis/debug-menu.md),
"Time submenu" (#439).

Part `settings` v4 keeps the byte in the same file (20 bytes, `+0x10`).
The hooks on the two toggles:

| Address | Develified | Patched |
|---|---|---|
| `0xa6885c` | `b3 27 0f 14` `b 0xe32728` | `9c 1b 0f 14` `b 0xe2f6cc` (`toggle_saved`) |
| `0xa685e8` | `50 28 0f 94` `bl 0xe32728` | `39 1c 0f 94` `bl 0xe2f6cc` (`toggle_saved`) |

Both come after the handler's own `strb`, where `x0` is still the cheat
screen. `toggle_saved` saves `x0` and `x30`, calls `settings_save`, puts
them back and jumps to the refresh `0xe32728`, which then returns where it
would have (the Race Selector handler at `0xa685ec`, the Override Server
Time handler to its caller). At startup `settings_load` sets the byte to
the saved value, or to `1` when the file has none. File format, code and
every byte:
[ai-difficulty-details.md](ai-difficulty-details.md#keeping-the-settings-between-game-starts-parts-settings-and-noskillcalc).

Untested assumption: the profile load moment (`0x12f1c0c`) comes before
the first call to `0x14163f4` that matters (the OMP cards), and nothing
resets the byte in between. Not traced.

### The game log switch (part `settings` v7, issue #904)

**PRR › Log (restart)** is the ON/OFF for the game log
([game-log.md](../game-log.md)). ON by default. Research, and why entry 204:
[analysis/game-log-file.md](../../analysis/game-log-file.md) §13.

**How the menu shows values:** the refresh `0xe32728` switches on the
static entry index through two jump tables:
- `0x4d9566`: entries 21–314, dispatch at `0xe32974`;
- `0x4d97b2`: entries 186–296, from `0xe33060`.

A new entry would need its own case, so v7 reuses one.

**Entry 204, `System › Show Info Log `:**
- **Label:** at `0x3ba009`, 21 characters, read only by the label
  initializer (`0xe1bc28`). It becomes `PRR|Log (restart):   ` (same
  length; the words `0x3ba008..0x3ba020` keep their first and last bytes).
  `trim` keeps every `PRR|` label, so the limited menu shows it
  (`rr3_debug_menu_entries.py LIB --kept --category PRR` lists 186, 196
  and 204).
- **Byte:** `0x1f83b80`, GOT `0x1f6e5c0`, `.bss`, 0 at load. In v7 it
  means 1 = log ON.
- **Handler** `0xa690cc`: flips the byte, then `b 0xe32728` at `0xa690e0`
  → `b 0xe2f6cc` (`toggle_saved`: write the file, then the refresh). The
  refresh appends `(ON)` / `(OFF)` (`0xe32eb8`; strings `0x430aab`,
  `0x3d40aa`).
- **The byte's only game reader:** EA's info logger `0x109fa18` (`vprintf`
  + `__android_log_vprint`, tag `libRealRacing3`, 911 callers). At
  `0x109fa60`, `ldrb w8, [x8]` → `mov w8, #0`, so EA's info lines stay
  off, as in develified. A later option is to keep the reader, so log ON
  also turns those lines on.

**File:** the same 28-byte file, still version 4. Flags (`+0x14`) **bit 2
= log OFF**, so no file or an older one means ON.

**Code** (`tools/asm/rr3_debug_menu_settings.s` v7): v6 plus two words.
- `0xe2f42c`, the end of `fill_record`: `stp w10, w8, [x0, #16]` → `b
  log_fill`. `log_fill` ORs in bit 2 = NOT the byte, then does the store.
- `0xe2f3e4`, `settings_load`'s `9: mov w0, #1` → `bl log_load`. `log_load`
  sets the byte to NOT bit 2, or to 1 when the record's magic isn't
  `RRDM`, and returns `w0 = 1`. Every path of `settings_load` ends there.
- `log_fill` and `log_load` are 19 words at `0xfed800..0xfed84c`, in the
  benchmark-table cave (`0xfec9c4..0xfede6c`, free from `0xfed7c4`).

New patch sites: `0x3ba008..0x3ba020`, `0xa690e0`, `0x109fa60`,
`0xfed800..0xfed84c`. `tools/rr3_patch_sites.py check`: no overlaps.

**Test:** `tools/tests/rr3_debug_menu_settings_test.py`.
- Every v6 check passes with v7 code while the log is ON (the same
  files).
- The log suite: tap ON → OFF → ON; restarts; saves from the other
  toggles keep the bit; no file, older files and a wrong magic give ON;
  v6 code ignores bit 2.

Not tested in game.

### The soundtrack switch (part `settings` v8, issue #957)

**PRR › Old soundtrack** switches between RR3's 2013 soundtrack and EA's
14.0.1 one. ON (old) by default. Research, the 2013 files and their md5s:
[analysis/music-switch.md](../../analysis/music-switch.md) §6. Decided by
Tom (2026-11-23):
- the menu song (`Menu_Music.mp3`, the old one served since #207) and the
  intro logos song (`IntroLogos.mp3`, EA's) never change;
- with the old soundtrack, the garage plays the menu song.

| Song | Old soundtrack (ON) | New soundtrack (OFF) |
|---|---|---|
| Menu, intro logos | unchanged | unchanged |
| Garage (`0x10b3a64`) | `audio/music/Menu_Music.mp3` | `audio/music/Garage_Music.mp3` |
| Loading (`0x10b3b04`) | `audio/music/LoadingScreen.mp3` (the 2013 song, #207) | `audio/music/LoadingScreen_EA.mp3` |
| Intro film (`0x10b3c74`) | `audio/music/2013/IntroCinematic.mp3` | `audio/music/IntroCinematic.mp3` |
| Race (`0x10af030`) | the 13 old race songs, shuffled, all queued | the track file's 3 songs, as before |

The 12 old race songs are `audio/music/2013/<name>.mp3`. The 13th, the
Psychemagik remix, is the menu song file. The served files are listed in
the analysis note §6.3; the server must have them, or the patched phone
asks for files it doesn't have (what FMOD then does is not traced).

**Entry 216, `System › Simulate Track Load Fail: `:**
- **Label:** at `0x473990`, 33 characters. It becomes
  `PRR|Old soundtrack:` padded with spaces to 33 (words
  `0x473990..0x4739b4`; the last word keeps the next label's first bytes).
- **Byte:** `0x1fb56a0`, GOT `0x1f6e560`, `.bss`. In v8 it means **0 = old,
  1 = new**: the byte is 0 before the settings load, so the first songs of
  a start (intro film, loading) are already the old ones.
- **Shown value:** the entry's own case in the refresh compares the byte
  with 0 (`0xe33974`, `cmp w10, #0`; then `csel` at `0xe33a0c` picks `OFF`
  on equal). v8 makes it `cmp w10, #1`, so the label shows ON at 0.
- **Handler** `0xa67140`: flips the byte, then `b 0xe32728` at `0xa67154`
  → `b 0xe2f6cc` (`toggle_saved`).
- **The byte's game readers:** two in track load, `0x14297c8` and
  `0x1429a94` (`ldrb w8, [x8]`; when 1 they clear a pointer: the simulated
  failure) → `mov w8, #0`.

**File:** the same 28-byte file, still version 4. Flags (`+0x14`) **bit 3
= old soundtrack OFF** (= the byte), so no file or an older one means ON.

**Code** (`tools/asm/rr3_debug_menu_settings.s` v8): v7 plus two words in
`.cave_log` and a new `.cave_music`.
- `0xfed810` (`log_fill`'s store) → `b music_fill`: ORs in bit 3, then
  stores the flags.
- `0xfed844` (`log_load`'s `mov w0, #1`) → `b music_load`: sets the byte
  from bit 3 (0 when the magic isn't `RRDM`), returns `w0 = 1`.
- `pick_garage`, `pick_loading`, `pick_intro`: each replaces the `add x1,
  x1, #lo` after the song's `adrp x1`, just before the player's queue call
  (`bl`; `x8` holds the vtable and is kept, `x30` is saved by the screen
  function). Each makes the same path, then swaps it for the other set's.
- `race_music`, from `0x10af030` (`bl 0x10a2738`, the first of the two
  calls the race-music function makes to the game's random routine to
  shuffle the track's 3 songs). New soundtrack: the same call, then back
  to `0x10af034`. Old soundtrack: a table of 13 offsets → 13 paths on the
  stack, Fisher–Yates with `0x10a2738` (`j = random % (i + 1)`), all 13
  queued on the player (`[x19]+0x30`, gain 1.0), then `0x10af0c4` (the
  function's play call and its string clean-up). `x25`/`x26` are saved and
  restored. PhilouFox's race-music mod changes the same word
  ([philoufox-lib.md](../../analysis/philoufox-lib.md)), so the two can't
  be on one lib; v9 does what his mod does for the new soundtrack (below).
- `.cave_music` is 1,052 bytes at `0x9876c8..0x987ae4`, in the zero padding
  between `.eh_frame` and `.text` (`0x9876c4..0x988000`, first PT_LOAD,
  R+X; new row in `tables/lib-code-caves.csv`, no `requires`).
  `rr3_patch_sites.py check` now accepts a code cave in such padding of an
  executable segment.

New patch sites: `0x473990..0x4739b4`, `0xa67154`, `0xe33974`,
`0x14297c8`, `0x1429a94`, `0x10b3a64`, `0x10b3b04`, `0x10b3c74`,
`0x10af030`, `0x9876c8..0x987ae4`; `0xfed800..0xfed84c` changes.

**Test:** `tools/tests/rr3_debug_menu_settings_test.py`.
- Every v7 check passes with v8 code while the old soundtrack is ON.
- The soundtrack suite:
  - the switch: tap old → new → old; restarts; saves from the other
    toggles keep the bit; no file, older files and a wrong magic give old;
    v7 code ignores bit 3;
  - the three screen picks, in both sets;
  - the race music: new = one random call and back to `0x10af034`; old =
    all 13 songs queued once each, in the shuffled order, then the play
    call; registers and `sp` as they were.

Not tested in game. Untested assumptions:
- the game downloads the new paths, `2013/` subfolder included;
- the music player takes 13 queued songs (PhilouFox's mod queues 9);
- a change applies at the next song.

#### Both soundtracks shuffle (part `settings` v9, issue #957)

**Credit:** based on PhilouFox's race-music mod
([philoufox-lib.md](../../analysis/philoufox-lib.md)): at the same call
(`0x10af030`) his lib queues the 9 Ryan Kurt songs, shuffled, instead of
the track's 3. Re-made by Project Resurrection in our own settings
version, so the two no longer conflict.

Decided by Tom (2026-11-23):
- the new soundtrack always shuffles: no choice of per-track songs;
- the 3 Formula E songs join the shuffle on every track.

| Race music | v8 | v9 |
|---|---|---|
| Old soundtrack (ON, default) | the 13 old race songs, shuffled | the same |
| New soundtrack (OFF) | the track file's 3 songs | all 12 of EA's race songs, shuffled |

The 12 new songs are the 9 `Ryan_Kurt_*.mp3` (`Ryan_Kurt_Connected.mp3`
is the lib's own string at `0x48ddaf`) and the 3 `Formula_E_EJ_*.mp3`.
They are already on every phone, so nothing new is served.

**Code:** only `.cave_music` changes (`0x9876c8..0x987cd4`, 1,548 bytes).
- `race_music` picks a table (old: 13, new: 12) and runs the same copy,
  Fisher–Yates and queue loops for both, with the count in `x27` (`x25` to
  `x27` saved and restored). Then `0x10af0c4`, as in v8.
- `new_songs` follows `race_songs`. `pick_loading` and `pick_intro` keep
  their addresses, but their two `adr` words change, because the strings
  they point to moved.
- The hooks, the entry, the file (flags bit 3) and the default (old) are
  v8's.

**Test:** the v8 soundtrack suite runs again on v9 code. The new
soundtrack's race music must queue all 12 songs, each once, in the
shuffled order, and a different random sequence must give another order.

Not tested in game. Untested: that the music player takes 12 or 13
queued songs.

With YES the game's time is the phone's clock: changing the phone's date
changes it, including which limited-time events are live (issue #38).

## Race Selector: Hot Laps crashes (EA removed the mode)

Picking **Hot Laps** in the Debug Race Selector shows the loading screen,
then the game crashes (issue #40). The cause is in EA's code, not in our
patch. EA removed Hot Laps and left part of it behind.

Crash log (seen twice, same stack): SIGSEGV, null pointer read at `0x2a0`,
on the GL thread. Backtrace in the library: `0xdf61c4` ← `0xb15390` ←
`0xb0c344` ← `0xb0680c` (level loading).

What happens, in order:

1. **No game mode is created.** `game_DoSetupGameMode` (0xb088fc) picks the
   mode object from the race's mode number at race-state `+0x10c78`
   (jump table at 0x4b7e86, base 0xb089b8). Mode **11** goes to 0xb08ae4,
   which only logs `Hot Laps Mode No Longer Supported`
   (`game_state_levelloading_share.cpp:2396`) and creates nothing. Mode 12 does
   the same for `Online Multiplayer Tournament Mode No Longer Supported`.
2. **Loading still runs the Hot Laps start.** In `LOAD_STATE_FINISH_CARS`
   (`game_DoFinishCarSetup`, 0xb0b400), if the mode is 11 (check at
   0xb0c2fc) the game simulates 3000 ms of the race in advance (3000 / tick
   length calls of the race update 0xb150d0). This is likely the flying
   start of a hot lap.
3. **The cameras don't exist yet.** The race update reads the camera manager
   (race-state `+0x10558`, the object with `Race Camera` / `Replay Camera`)
   and asks it for camera 2 (getter 0xdf61c0, reads `+0x290 + 8*index`). That
   manager is created only later, in `LOAD_STATE_PLAYMENU`
   (`game_InitPlayMenuItems`, 0xb1d054: `new` 0x550 bytes, stored at
   `+0x10558`). So the pointer is null, and `null + 0x290 + 2*8 = 0x2a0` is
   the fault address in the log.

Normal modes never take the step 2 path, so they never touch the cameras
during loading.

**Can it be fixed?** Skipping step 2 would get past this crash, but the race
would still have no game mode object. EA deleted the Hot Laps mode code, so
it would most likely crash or misbehave later. Making it work would mean
writing the mode again. For now, don't pick Hot Laps (and probably not Online Multiplayer
Tournament either, removed the same way but not tested) in the selector.
Part `modes` (below) hides both.

## Part `modes`: Hot Laps and Tournament hidden (issue #40)

Written 2026-11-05 for the public build (Tom's decision: the limited menu
must not reach Hot Laps). Tom also decided that Tournament goes too, and
that the part is in every build. **Not tested in game.** Emulator check:
`python3 tools/tests/rr3_debug_menu_modes_test.py` (needs unicorn).

### Where the selector's modes come from

Both selector UIs read one table of 31 `int` mode numbers in `.data`,
VA `0x1f80b20` (file offset `0x1f7eb20`: in this lib `.data` VA = file
offset + 0x2000, unlike `.text`). Nothing writes it. Develified order:

`16, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 18, 22, 23, 24, 25, 26, 27, 28, 29, 20, 21, 19, 30`

Hot Laps (mode 11) is index 12 and Tournament (mode 12) is index 13. The
mode names come from 0x9f5194: mode *m* is entry *m* + 5 of the list it
builds (`GAMETEXT_HOT_LAPS`, `GAMETEXT_TOURNAMENT`, ...). Index 0 is mode
16, `SANDBOX`.

| Reader | Address | What it does |
|---|---|---|
| indexOf(mode) | 0x9f53a0 | linear search of all 31 slots, -1 if missing |
| modeAt(index) | 0x9f5624 | `table[index]` |
| inline | 0x9f6378, 0x9f64a0, 0x9f706c, 0x9f7504, 0x9f7518 | `table[index]` |
| ImGui combo `Select Mode:` (DebugRaceSelectorUI) | 0x9f6fdc..0x9f7044 | index 0..30 (`cmp x27, #0x1f` at 0x9f6ff0) |
| DebugRaceSelectScreen (the screen the Σ button opens) | 0xd989e8..0xd98adc | row vector at screen `+0x328`, 40-byte entries, sized to 31; fill loop over **mode** 0..30, entry `indexOf(mode)`, name at `+0`, mode at `+0x18` |
| its rows | 0xd984c4 | one button per vector entry, button pointer at entry `+0x20` |
| Start Race (button 20034) | 0xd980cc | starts `vector[+0x294].+0x18` (0x9f5634) |

The selected indexes are saved in `DebugRaceSelect.2.cfg`. The loader is
0x9f4c08 with its base in x19: the screen's base is `+0x288`, so the mode
index is cfg `+0xc` = screen `+0x294`; the ImGui object's base is `+8`, so its
mode index is at `+0x14`. Nothing checks the saved index against the table.

### What changes (file offsets; `.text` offset = VA)

| File offset | Develified | Patched |
|---|---|---|
| `0x1f7eb50` (VA 0x1f80b50, 19 words) | `11 12 13 14 15 17 18 22 23 24 25 26 27 28 29 20 21 19 30` | `13 14 15 17 18 22 23 24 25 26 27 28 29 20 21 19 30 16 16` |
| `0x9f6ff0` | `7f 7f 00 f1` `cmp x27, #0x1f` | `7f 77 00 f1` `cmp x27, #0x1d` |
| `0xd98a04` | `7f 79 00 f1` `cmp x11, #0x1e` | `7f 71 00 f1` `cmp x11, #0x1c` |
| `0xd98a0c` | `e8 03 80 52` `mov w8, #0x1f` | `a8 03 80 52` `mov w8, #0x1d` |
| `0xd98a20` | `5f 61 13 f1` `cmp x10, #0x4d8` | `5f 21 12 f1` `cmp x10, #0x488` |
| `0xd98a28` | `35 61 13 91` `add x21, x9, #0x4d8` | `35 21 12 91` `add x21, x9, #0x488` |
| `0xd98a80..0xd98ac0` | fill loop body, 16 words (below) | the same, reordered (below) |
| `0x9f4e30` | `b0 8b 50 94` `bl 0x1e17cf0` (fclose) | `b0 de 46 94` `bl 0x1bac8f0` |
| `0x1bac8f0..0x1bac904` | zero padding | clamp, 5 words (below) |

1. **Table:** modes 11 and 12 are taken out, the rest move up two slots, and
   the two freed slots at the end get 16, the same mode as index 0. Index *i*
   < 12 is unchanged; 12..28 now hold the modes of develified 14..30. A saved
   index therefore points at a different mode after the patch (the next one
   in the list), never at a removed one.
2. **ImGui combo:** loops 29 entries.
3. **Screen vector:** sized to 29 entries (`0x488` = 29 × 40 bytes).
4. **Screen fill loop:** develified, it made the name string first and then
   wrote the entry at `indexOf(mode)`. With modes 11 and 12 missing,
   indexOf returns -1 and the entry would go 40 bytes in front of the
   vector. The patched loop calls indexOf first and skips a missing mode
   before any string is made:

   ```
   develified                          patched
   d98a80 mov  w0, w21                 mov    w0, w21
   d98a84 stp  xzr, xzr, [sp]          bl     0x9f53a0         ; indexOf
   d98a88 str  xzr, [sp, #0x10]        tbnz   w0, #31, 0xd98a74 ; not in the table: next mode
   d98a8c str  w21, [sp, #0x18]        ldr    x8, [x20]
   d98a90 bl   0x9f5194 ; name         smaddl x22, w0, w25, x8 ; entry
   d98a94 mov  x1, x0                  stp    xzr, xzr, [sp]
   d98a98 mov  x0, sp                  str    xzr, [sp, #0x10]
   d98a9c bl   0x15da06c ; string      stp    x21, xzr, [sp, #0x18] ; mode; and the old str xzr, [sp, #0x20]
   d98aa0 mov  w0, w21                 mov    w0, w21
   d98aa4 str  xzr, [sp, #0x20]        bl     0x9f5194         ; name
   d98aa8 bl   0x9f53a0 ; indexOf      mov    x1, x0
   d98aac ldr  x8, [x20]               mov    x0, sp
   d98ab0 mov  x1, sp                  bl     0x15da06c        ; string
   d98ab4 smaddl x22, w0, w25, x8      mov    x1, sp
   d98ab8 mov  x0, x22                 mov    x0, x22
   d98abc bl   0x1c67638 ; assign      bl     0x1c67638        ; assign
   ```

   Words: `e0 03 15 2a`, `47 72 f1 97`, `60 ff ff 37`, `88 02 40 f9`,
   `16 20 39 9b`, `ff 7f 00 a9`, `ff 0b 00 f9`, `f5 ff 01 a9`,
   `e0 03 15 2a`, `bc 71 f1 97`, `e1 03 00 aa`, `e0 03 00 91`,
   `6f 05 21 94`, `e1 03 00 91`, `e0 03 16 aa`, `df 3a 3b 94`.
   x22 is callee-saved and set again on every pass. `stp x21, xzr` writes
   the mode (the upper half of x21 is 0) plus the zeros at `sp+0x20`, and
   also zeros `sp+0x1c`, which the develified loop never wrote. Each of the
   29 entries is filled once, with the same name and mode as develified.
5. **Saved index clamp:** Start Race reads `vector[saved index]`, so a saved
   29 or 30 would read past the 29-entry vector. The loader's `bl fclose`
   now goes to a cave (zero padding after a `ret`, 0x1bac8f0..0x1bac940 in
   `tables/lib-code-caves.csv`, no `requires`):

   ```
   1bac8f0 ldr  w8, [x19, #0xc]   ; 68 0e 40 b9  saved mode index
   1bac8f4 cmp  w8, #29           ; 1f 75 00 71
   1bac8f8 csel w8, wzr, w8, hs   ; e8 23 88 1a  29 or more (unsigned, so -1 too) -> 0
   1bac8fc str  w8, [x19, #0xc]   ; 68 0e 00 b9
   1bac900 b    0x1e17cf0         ; fc ac 09 14  fclose, returns to 0x9f4e34
   ```

   x8 is free there (0x9f4e34 sets it again); x0 (the FILE) isn't touched.
   It runs only when the file opened; with no file the indexes keep their
   start value.

Other modes in the list are unchanged. Only Hot Laps and Tournament log
"No Longer Supported" in `game_DoSetupGameMode`, but other modes could fail
in ways nobody has tested yet.

To remove: `python3 tools/rr3_debug_menu.py patch IN OUT --parts modes --restore`.

## Race Selector: Time Trial times shared by every race (issue #41)

Seen in game: a Time Trial started from the selector doesn't register a lap
time on some tracks (BMW M4 GT3 at Sebring and Lime Rock).

**Cause: every selector race is the same event.** The selector doesn't make a
new event. Its start function (0x9f5634, called with the mode and track
picked on screen) does this:

1. It looks up career series **9995** (`DEBUG_RACE_SELECTOR`, "Debug Race
   Selector": `mov w1, #0x270b` at 0x9f571c, lookup 0xc786b8). That series is
   in `events.dat.nct` with one event, **18130** (Laguna Seca, 1 lap; see
   [`tables/event-index.csv`](../../tables/event-index.csv)).
2. If the series exists (it does), it takes its first event and overwrites
   that event's mode (`str w0, [x20, #4]` at 0x9f5ab0), track (0x9f5ab4 to
   0x9f5b00, stored at `+8`), lap count (`+0x20`) and start settings, then
   starts it (0x135a844 at 0x9f5dc8). The event id at `+0` stays 18130.
3. Only if series 9995 is missing does it search all career events for one
   with the same track and mode (loop 0x9f584c to 0x9f5984). If none
   matches it shows `Event not found` / "No event found with those settings.
   Start non-event race anyway?". With the current game data this search
   never runs.

The game keeps one result record per event id. When a Time Trial ends, the
finish handler 0x1043b64 reads the stored best from the records table
(`game+0x478+0x9f0`, lookup 0x9bb760 keyed by the event id at
`[game+0x113a0]`, value `+8`). So every selector race, whatever the car,
track or mode, reads and writes the **same record, event 18130**. In the save
this is the `m_bestRaceTime` of event 18130 (`rr3_events.py list` shows it as
`time ms`; field match inferred, not checked byte by byte).

**Why only some tracks.** The installed build has the Time Trial `best`
patch ([time-trial-laps.md](../time-trial-laps.md)): it restarts the lap until
one beats the stored best of the current event. Once a selector race on a
short track (or a short mode) has stored a low time for event 18130, a lap on
a longer track can never beat it, so the lap keeps restarting and is never
filed. Tracks driven before that low time was stored worked. Seen in game
(2026-10-13): starting the M4 GT3 at Lime Rock, the loading screen showed
the best time set earlier at Brands Hatch, which fits one shared record.
Tom's save has not been read yet.

**No ghost or delta either.** Also seen at Lime Rock: no ghost car and no
live delta. That fits the same cause. A ghost is saved only when a session
finishes with a new best (`0x10251c8`, see
[time-trial-delta-details.md](time-trial-delta-details.md)), and the lap
never finished there. The ghost loader (`0x1025308`) also throws away a ghost
whose event id isn't the expected one ("Trying to load replay for the
incorrect event") or whose car isn't in that event's car list ("Trying to
load replay with incorrect car for event"). The ghost file name is built
from two ids (`tt_replay` + `[0]_[1]`, 0x1024c78 to 0x1024ca0); which ids
was not traced. Without a ghost the delta can't be drawn.

**What to do.**

- Without a library change: reset event 18130 in the save before a Time
  Trial on a new track or car, with the existing tool:
  ```sh
  python3 tools/rr3_events.py list character.2.dat --event 18130
  python3 tools/rr3_events.py reset character.2.dat character.2.new.dat --event 18130
  ```
  Back up `files/doc/character.2.dat` first, then put `character.2.new.dat`
  in its place under the name `character.2.dat`
  ([event-progress.md](../event-progress.md)). The first lap then finishes
  and is stored, as on a first Time Trial. Not tested in game yet.
- Possible library change (not built): make the `best` patch finish after
  one lap when the event id is 18130, so selector Time Trials always end like
  develified. The record would still be shared, so the "best" shown is the best of
  all selector races, not of this track.

## Race Selector: a best per track and car (issue #48)

Research 2026-10-14; option 4 written as `tools/rr3_selector_times.py` on
2026-10-15 ([race-selector-times-details.md](race-selector-times-details.md),
not tested in game). Addresses are for the `develified.apk`
library.

### What the game stores per event

**Result record.** The records table (`game+0x478` → `0x152dc60` → manager)
is a `std::map<int, EventProgress>` keyed by event id. Lookup `0x9bb760`
walks the tree (key at node `+0x20`) and returns node `+0x28`, or null when
the event has no record. The record is 0x38 bytes, field offsets from its
save writer `0x9ba608` (the names it writes into `character.2.dat`):

| Offset | Field |
|---|---|
| +0x00 | `m_bestResult` |
| +0x04 | `m_codriverResult` |
| +0x08 | `m_bestRaceTime` (ms, what Time Trial compares) |
| +0x0c | `m_bestScore` |
| +0x10 | `m_completionTime` |
| +0x14 | `m_qualifiedPosition` |
| +0x1c | `m_nGameVersion` |
| +0x20 | `m_nSeasonId` |
| +0x28 | `m_nTotalRaceTimeMS` (64-bit) |
| +0x30 | `m_jobComplete` |
| +0x31 | `m_bCompleted` |
| +0x32 | `m_bPreviouslyCompleted` |
| +0x33 | `m_bDirty` |

No pointers inside, so the whole record can be copied as 56 bytes.

**Ghost file.** The Time Trial ghost is named `tt_replay` + `<a>_<b>`
(`0x1024c74` to `0x1024ca0`, format `[0]_[1]` built by `0x9b8438`), with
`a` = ghost object `+0xfc` and `b` = the car id (`[car]`). `+0xfc` is
compared with the current event's id when a ghost is loaded (`0x1025220`),
so `a` is the event id (inferred from that compare). Selector ghosts are
therefore `tt_replay18130_<car>`: one per car, shared by every track. The
folder the file is written to was not traced yet.

> **Correction (2026-10-19, issue #94).** The value compared at `0x1025220`
> is the player's Cloudcell **member id** (same call chain as `ReplayCache`
> 0x137c150, whose cache files are `event_<event>_member_<member>.replay`),
> and the event id is ghost `+0xf8` (looked up at `0x1024bb8`, "Event with id
> %d not found"). So `a` = `+0xfc` is the ghost owner's member id and own
> ghosts are `tt_replay<member>_<car>`, one per car for **all** events.
> Details: [analysis/leaderboard-ghosts.md](../../analysis/leaderboard-ghosts.md)
> section 2. Effect on `rr3_selector_times.py`: see
> [race-selector-times-details.md](race-selector-times-details.md).

### Options

1. **Use a real career event for the track.** If series 9995 is missing,
   the selector already searches career events with the same track and
   mode and starts the first match as it is (loop `0x9f584c` to
   `0x9f5984`, start `0x135a844` at `0x9f5a38`). Patching the series id
   (`mov w1, #0x270b` at `0x9f571c`) would turn that on. Rejected: times,
   results and rewards would go into real career progress (with a car the
   event may not allow), tracks or modes without such an event get the
   "No event found" dialog, and the selector's lap count and start
   settings are ignored.
2. **Give each race its own event id.** Writing a made-up id into the
   event's `+0` would give separate records and ghosts, but other code
   looks events up by id (the ghost loader already checks it), so unknown
   ids risk crashes. The made-up records would also be written into
   `character.2.dat`. Rejected as too risky without much more tracing.
3. **Add events to `events.dat.nct`.** Real new events, one per track,
   would work with develified code, but the selector only ever uses the first
   event of series 9995, so the library would need changing too, and the
   file would have to be changed on every install. Possible later, more
   work than option 4.
4. **Swap the record when a selector race starts (recommended).** Keep
   event 18130. Hook the selector's start call (`bl 0x135a844` at
   `0x9f5dc8`; there `x1` = the event, already set to the picked track,
   and `w2` = the car from `0x1372f90`). The new code:
   1. reads our file `files/doc/race_selector_times.dat` (same folder as
      `character.2.dat` and `debug_menu_settings.dat`);
   2. copies the current record of event 18130 (the last selector race)
      into the file under the key saved there last time (track, car);
   3. copies the stored record for the new (track, car) into event
      18130, or the reset state (`rr3_events.py reset` values) if there is
      none;
   4. renames `tt_replay18130_<car>` to a per-track name for the old key
      and back for the new key (`rename` is in the library's imports,
      PLT `0x1e18e00`);
   5. writes the file with the new key and calls `0x135a844` as before.

   Everything after that is develified: the loading screen, the Time Trial
   `best` patch, the results screen and the ghost all use event 18130,
   which now holds this track and car's record. The key includes the car
   because with the `best` patch a faster car's time would otherwise block
   a slower car on the same track (the same problem as issue #41).
   The game save only ever holds the record of the last selector race, as
   now. One place to hook, no change to `events.dat.nct`.

   Limits of option 4: if event 18130 has no record yet (a save where no
   selector race was ever finished), step 3 is skipped and the first race
   creates it as usual. Uploads to the local leaderboard server are still
   sent as event 18130 for every track. The track id is read with
   `0x991c8c` on the event's `+8` (as the fallback loop does) and the car
   id as returned by `0x1372f90` (inferred to be the id, not an index).

## Entries to be careful with

From the labels. What each handler does exactly is not traced.

| Entry | Why |
|---|---|
| Character › Clear local save | Deletes the profile |
| System › Clear Cache & Exit | Deletes cached game data and quits |
| System › Test Crash - Native / Platform Specific | Crashes the game on purpose |
| Cloudcell › Connect Sandbox / Connect Stage, Change sandbox host name | Point the game at EA's internal servers |
| Character › Unlock Everything, Unlock + Own Everything, Unlock All Tracks, Give driver levels, Clear money & gold | Change the save |
| Career › Bypass Locked Series, Win tapped event | Change event progress |
| Car › ALL ONE CAR, RANDOM OPPONENT CARS | Change every later race's opponents until switched off or the game restarts (bytes `game+0x16ea1` / `+0x16ea2`, not saved): ALL ONE CAR gives every AI car the player's car and stats; RANDOM picks from every car in the data, unreleased ones too (a car that isn't downloaded fails to load). In the limited menu since `trim` v14; from v15 they read `One Car: ON/OFF` and `Random Opp: ON/OFF` (EA's menu shows no value for them) ([ai-difficulty-details.md](ai-difficulty-details.md#trim-v10-to-v15)) |

---

Summary: [debug-menu.md](../debug-menu.md).
