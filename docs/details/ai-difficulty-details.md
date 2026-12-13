# AI difficulty (details)

Summary: [../ai-difficulty.md](../ai-difficulty.md).

> **One APK for every GPU.** Every address is for `libRealRacing3.so` from the
> latest `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`). `.text` addresses equal
> file offsets; `.data` addresses are file offset + `0x2000`.

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

## The debug menu entry

`FrontEnd2::MainMenuCheatScreen::SetupAiCheats` (`0xe29260`) adds the **AI**
category, four buttons in this order:

| Button (label string) | Handler | What it does |
|---|---|---|
| `AI Skill: [0] \n Toggle to [1]` (`0x3a8ebe`) | `0xa68568` | cycles the global override below |
| `Current Skill [0]\nin [1]` (`0x3fea62`) | `0xa6c790` | the skill stored for the current series (map at game state `+0x478`, getter `0x152de3c`, keyed by series id): adds 10 (0, 10, ... 100, then back to 0) |
| `Set skill ([0])\nfor [1]` (`0x3ee528`) | `0xa6c8b8` | sets that series skill to `round(menu+0x534 * 100)`; for one special event type (`+0x30 == 6`) it goes to `0xfd3040` instead |
| `Show Skill in Name (now [0])` (`0x4739fa`) | - | shows each opponent's skill in its name |

`menu+0x534` is the menu's **slider** at the top of the debug menu: a widget
with id 999 created by the menu builder itself (`0xe274f8`, before any
`Setup*Cheats` call). Its event handler (`0xe3aef4`, vtable slot
`0x1e78b10`) stores `(value - min) / (max - min)` there (min/max at
`+0x52c`/`+0x530`). "Set skill (100)" means the slider is at the right end.
The series skill is saved: the save reader uses `m_CareerSkill` (`0x152fa0c`,
next to the getter) and `m_nStreamSkillList` (`0x13733dc`, next to
`0x1372f90` which the handlers call) (inferred from where the names are
used).

Hard (override 100) and Set skill (100) are different: the override replaces
every AI car's skill with 100, while the series skill is what the game uses
to build each opponent's own skill (with offsets such as `SkillOffsetPR`,
`SkillVariance`). Tom found Hard easier than Set skill (100) in game
(2026-10-13); the exact formula is not traced yet.

### The AI Skill override

| Function | Address | What it does |
|---|---|---|
| get global AI skill | `0xbd3b78` | returns the `int` at `0x1f815f0` (through GOT `0x1f6fca8`) |
| set global AI skill | `0xbd3b68` | writes it; only caller is the button handler |
| button handler | `0xa68568` | reads the value, writes the next one, refreshes the menu (`0xe32728`) |
| level name | `0xa66f68` | `-1` "None", `-2` "Dead", `0` "Easy", `100` "Hard", anything else "Adaptive" |
| next level | `0xa67044` / inline in `0xa68578` | None → Dead → Easy → Hard → None |

The value is in `.data` (file offset `0x1f7f5f0`) with start value
`ff ff ff ff` (`-1`, None). Nothing saves it, so it is None again after every
start.

## How races use it

Each car object has a small AI skill struct at `car + 0x738`:

| Offset | Meaning |
|---|---|
| `+0x0` | per-car override (`-1` = none) |
| `+0x4` | current skill |
| `+0x8` | the car's normal skill, set when opponents are loaded (for example `0xb0ad70`, `0xb09550`) |

- `0xbd3b90`: effective override = per-car override, or the global value
  when the per-car one is `-1`.
- `0xbd3bb4` (9 callers in race code): skill used for driving. Override `-2`
  (Dead) gives `0`; `-1` (None) gives the car's normal skill (`+0x8`); any
  other value is used as is.
- `0xc2d77c`: with override `-2` the car's driving flags (`+0x459`,
  `+0x45a`) are not switched on, so Dead AI cars stay where they are.
- Example user, `0x1013f90`: skill goes to `0x13478f4`, which returns
  `a + (b - a) * skill / 100` (multiply by `0x51eb851f`, shift 37). So skill
  is a percentage between a parameter's minimum and maximum: Easy (`0`) is
  the minimum of every parameter, Hard (`100`) the maximum. Values between 0
  and 100 should give levels in between (inferred from this code, not tested
  in game).

## Option 1: debug menu limited (`tools/rr3_debug_menu.py --limited`)

Until 2026-10-19 this was a separate tool, `rr3_ai_menu.py`; it is now the
`--limited` option of `rr3_debug_menu.py`, with the same bytes. Part `menu`
(called `open` in the old tool) makes the triple-tap open the menu, and
part `race` (the white Σ race selector button) is the same three
instructions as in [debug-menu-details.md](debug-menu-details.md). Part
`trim` is below.

The menu shows, as in the full debug menu: **Debug Race Selector** (top
level), the **AI** category with its four buttons, the slider, and the whole
**Character** category (Unlock + Own Everything, Own All Cars, Clear local
save, Give money/gold/XP, Wallet, Early Access, Save game, and the rest).
Everything else gets no button. (Tom asked for the race selector and
Character on 2026-10-13, after the AI-only version `b17`.)

### How the menu adds its buttons

The menu is built by the function at `0xe27304`-`0xe278d0`: it creates the
menu's own widgets (close and sort buttons, the slider), then one call to
`0xe1d8bc` (the 317 static entries, labels in a table at `0x1f9d6d8`; its
tail call `0xe1db64` makes their handlers and adds them in a loop at
`0xe26684`), then 19 `Setup*Cheats` calls, then the macro buttons.

Every button, static or not, goes through one function, `0xe266d8`
(AddCheat: menu, label, handler; returns the entry's index). It splits the
label at `|` into categories ("Character|Wallet|..." is Character › Wallet),
makes the button, stores it at `menu+0x450[index]` and adds 1 to the counter
at `menu+0x4e8`. The readers of that button list (`0xe2b33c`, the refresh
`0xe32728`) skip empty slots; `0xe3b288` reads slot 0, which is Debug Race
Selector (static entry 0) and is kept.

### Steps, in order

1. `0xe266d8`: `ec 0f 17 fc` `str d12, [sp, #-0x90]!` → `4d 23 00 14`
   `b 0xe2f40c`.
2. `0xe2f40c`-`0xe2f48c` (33 words, inside SetupSaleCheats, right after the
   `settings` code): the filter from
   [`tools/asm/rr3_debug_menu_filter.s`](../../tools/asm/rr3_debug_menu_filter.s).
   If the label (libc++ `std::string`) starts with `AI|`, `Character|` or
   `Debug Race Selector`, it runs the replaced instruction and continues at
   `0xe266dc` (the button is made as usual). Otherwise it returns the
   counter's value and adds 1 to it, without making a button, so every
   entry keeps the same index as in the full menu (handlers are wired by
   index). The handler object of a skipped entry is not freed (a few KB per
   menu build).
3. In `0xe27700`, each of these `bl` becomes `1f 20 03 d5` `nop` (setup
   functions with no AI or Character entry):

   | Address | Develified bytes | Calls | Adds |
   |---|---|---|---|
   | `0xe27838` | `4f 04 00 94` | `0xe28974` | Car Market |
   | `0xe27840` | `a3 05 00 94` | `0xe28ecc` | Rec Packs |
   | `0xe27850` | `07 40 f1 97` | `0xa7786c` | Championship VP |
   | `0xe27858` | `f0 40 f1 97` | `0xa77c18` | Tutorial skips |
   | `0xe27868` | `e4 09 00 94` | `0xe29ff8` | Metagame Debugging |
   | `0xe27870` | `8b 0d 00 94` | `0xe2ae9c` | Balance Pass |
   | `0xe27878` | `3f 0e 00 94` | `0xe2b174` | Time (reset, add days/hours) |
   | `0xe27880` | `c5 10 00 94` | `0xe2bb94` | Championships |
   | `0xe27888` | `99 14 00 94` | `0xe2caec` | Cloudcell |
   | `0xe27890` | `e3 14 00 94` | `0xe2cc1c` | Daily Rewards |
   | `0xe27898` | `75 16 00 94` | `0xe2d26c` | Time Trials |
   | `0xe278a8` | `49 1b 00 94` | `0xe2e5cc` | OMP |
   | `0xe278b0` | `71 1c 00 94` | `0xe2ea74` | WTT / TTC / LTS |
   | `0xe278b8` | `6c 3c f1 97` | `0xa76a68` | MTX / Products |
   | `0xe278c0` | `7d 1e 00 94` | `0xe2f2b4` | Sales: part `nosales` since b23 (its code is reused for our caves) |
   | `0xe278cc` | `90 1f 00 94` | `0xe2f70c` | CLEAR / SAVE / RUN MACRO buttons |

   RUN MACRO (`0xa74b90`) replays entries by index from `cheat_macro.bin`, so
   the macro buttons stay off. Still called, with the filter hiding their
   other entries: `0xe27830` (`0xe2795c`: Character › Early Access › Streams,
   plus Career super groups), `0xe27848` (`0xa76e38`: Character › Wallet),
   `0xe27860` (SetupAiCheats) and `0xe278a0` (`0xe2d3b8`: Character › Clear
   purchased packs, plus Spectating, Time Penalty, Main Menu and others).
4. Part `race`: `0xd9bfe8` `f7 31 0d 94`, `0xdb6e20` `69 c6 0c 94` and
   `0xd983b0` `05 41 0d 94`, each `bl 0x10e87c4` (cheats allowed?) →
   `20 00 80 52` `mov w0, #1`, as in [debug-menu-details.md](debug-menu-details.md).

### trim v2 (issue #225, 2026-10-28)

The v1 filter fills its place in SetupSaleCheats (`0xe2f40c..0xe2f490`;
`rr3_username.py` starts at `0xe2f490`), so v2 moves it:

1. `0xe266d8`: `str d12, [sp, #-0x90]!` → `8b 76 1d 14` `b 0x1584104`.
2. `0x1584104..0x1584250` (332 bytes, then zeros to `0x1584304`, the
   tool's slice of the dead physics-state compare, cave
   `0x1583704..0x15846a8` in `tables/lib-code-caves.csv`): the same filter
   code with more prefixes: `AI|`, `Character|`, `Debug Race Selector`,
   `Web Browser|PRR`, `Time|`, `Time Trials|WTT|`, and eight full labels
   `Car|Damage Car`, `Car|Degrade Car`, `Car|Repair Car`,
   `Car|Remove Upgrades From All Cars`, `Car|Remove Upgrades From Car`,
   `Car|Remove Car`, `Car|Remove All Cars`, `Car|Toggle VIP` (Tom's choice,
   2026-10-28). `0xe2f40c` stays develified, so v2 doesn't need `nosales`.
3. The skipped calls of step 3, except `0xe27878` (`0xe2b174`, Time: Add /
   Remove Days, Hours, Minutes, Seconds, Reset) and `0xe278b0` (`0xe2ea74`,
   TTC and WTT), which run again; the filter keeps only `Time|` and
   `Time Trials|WTT|` from them. Their other helper, `0xe2f9f8`, goes
   through AddCheat and only records a refresh function for the index in a
   map at `menu+0x578`, as it does 23 times in the calls v1 keeps.

The Car entries, `Time|Override Server Time: ` and `Time|Force
Unreliable:` are static entries (labels built at `0xe1a1a8..0xe1b664` by
the static initializer), so the filter alone decides them. `Time|` does not
match `Time Trials|...`. Labels read from the develified `.rodata`.

`tools/tests/rr3_debug_menu_filter_test.py` runs the filter (v1 and v2) on
the patched develified lib in unicorn with these labels, short and long
`std::string`s: kept labels continue at `0xe266dc` after the replaced
instruction, others return the next index and raise the counter by one;
it also checks which setup calls are nop. Not tested in game (does the
WTT submenu list its series, does anything in Time or Time Trials expect
an entry the filter hid).

`--restore` puts every develified word back: on develified, `patch` then `--restore`
gives develified exactly; on `b10` + `rr3_debug_menu.py --limited`, `--parts
nosales,trim,settings,noskillcalc --restore` gives `b10`
(`f787b4e4c5f59797a0a04675a14b7709`) exactly.

Risk (why it needs a test): code that reads a skipped entry's button
without checking for an empty slot would crash when the menu opens; none
was found, but not every path was traced.

Test library `b18` (2026-10-13): `b06` (`08a93af7fac3497a3a2a5c457d2e5ab5`,
0.3.0, no debug menu) + all five parts, md5
`8fb79795311ad590cddfaa0261cbe35b`, file
`patched/libRealRacing3-b18-ai-menu-v3.so.gz` in the project files.
**Confirmed working in game** (Tom, 2026-10-13). Superseded, never tested: `b17` (`bdbb0412...`, AI category
only, made by skipping the static entries), `b16` (`a1248b60...`, same with
the earlier `player_profile` storage) and `b15` (part `ai` of
`rr3_debug_menu.py`, AI Skill only: **not for testing**). (`b13`/`b14` are
taken by the Time Trial `best` v4 builds of PR #53.)

What to check in game:

1. Triple-tap opens the menu; it shows the slider, **Debug Race Selector**,
   **AI** (AI Skill, Current Skill, Set skill, Show Skill in Name) and
   **Character**, and nothing else.
2. Character has the same entries as in the full debug menu (Wallet and
   Early Access included), and e.g. Own All Cars works.
3. Debug Race Selector ON shows the white Σ button on the career hub and a
   race starts from it.
4. AI Skill cycles None → Dead → Easy → Hard → None and the label follows.
5. Moving the slider changes the number in **Set skill (N)**; tapping it
   sets the series skill (check with Current Skill).
6. A race on Easy is clearly slower AI than on Hard; Dead AI don't leave the
   grid.
7. After closing and reopening the game, AI Skill is what it was (part
   `settings`) and the series skill stays (part `noskillcalc`).

### trim v3 (issue #215, 2026-11-04)

For a "legit" run (Tom, #288 decision 1: corners cut only on purpose,
never by one accidental tap), v3 keeps the v2 code, sites and setup calls
and changes only the prefix list (Tom's checklist in issue #215):

1. `0xe266d8`: same as v2, `8b 76 1d 14` `b 0x1584104`.
2. `0x1584104..0x15842a0` (412 bytes, then zeros to `0x1584304`): the
   v2 code; prefixes `AI|`, `Character|Unlock Everything`,
   `Character|Unlock Next Series`, `Character|Save game`,
   `Character|Validate user data`, `Debug Race Selector`,
   `Web Browser|PRR`, `Time|`, `Time Trials|WTT|` and seven full Car labels
   (v2's without `Car|Toggle VIP`). Words: `FILTER3` in the tool, built from
   `tools/asm/rr3_debug_menu_filter.s`.
3. The same skipped calls as v2. The run-time Character entries (Wallet,
   Early Access › Streams, Clear purchased packs) are still added by their
   setup calls, and the filter hides them.

Hidden in Character: Unlock + Own Everything (15), Own All Cars (16),
Lock All Streams (18), Unlock All Tracks (20), Give XP (21), Give driver
levels (22), Almost level (23), Spend Money & Wrenches (24), Give money
(25), Give gold (26), Clear money & gold (27), Clear local save (29),
Graceful / Gradual Resume (30, 31), Simulate failed VIP purchase (32),
Toggle Mtx Purchase Made (33), Check for update (35), View Server Popups
(36), Export Save Size Breakdown (37), Early Access Reset / Enable /
Disable (38-40). Indexes: static label table, read with
`tools/rr3_debug_menu_entries.py`.

Checks: `tools/tests/rr3_debug_menu_filter_test.py` (v1, v2, v3, every
static Character label and the run-time templates), and
`rr3_debug_menu_entries.py LIB --kept --runtime` on the patched develified
lib lists exactly those 15 static entries plus Time, WTT and PRR Website.
`--trim-version 2` still gives the v2 lib byte for byte. Not tested in game.

### trim v4 (issue #318, 2026-11-04)

v3 plus a submenu for the two unlock entries (Tom: one stray tap must not
apply them, and the submenu button is blue):

1. Sites of v3.
2. `.rodata`, same-length label edits (each string is read only by the label
   initializer, `0xe199a8` and `0xe19a14`, with fixed-length loads):
   - `0x473908`: `20 45 76 65` (" Eve") → `7c 45 76 65` ("|Eve"):
     `Character|Unlock Everything` → `Character|Unlock|Everything`.
   - `0x4631b8`: `20 4e 65 78` (" Nex") → `7c 4e 65 78` ("|Nex"):
     `Character|Unlock Next Series` → `Character|Unlock|Next Series`.
3. The filter at `0x1584104` (372 bytes, then zeros to `0x1584304`): v3's
   prefixes, with the two full Unlock labels replaced by `Character|Unlock|`.
   Words: `FILTER4` in the tool.

Why the submenu is blue: AddCheat (`0xe266d8`) splits the label on `|`;
every part but the last gets a button cloned from the template at
`menu+0x448` (`common/btn_store_blue.png`), the entry itself the one at
`menu+0x440` (`common/btn_store.png`) (`analysis/debug-menu.md`, "Submenus
by label and button colour"). Indexes don't change.

Checks: filter test (v1-v4; it reads the renamed labels back from the
lib), `rr3_debug_menu_entries.py` on the v4 lib shows
`Character|Unlock|Everything` and `Character|Unlock|Next Series` kept;
`--trim-version 3` still gives the v3 lib byte for byte; `--parts trim
--restore` gives the lib without `trim` exactly. Not tested in game (how a
two-entry submenu looks).

### trim v5 (issue #215, 2026-11-06)

v4 plus two prefixes (Tom, 2026-11-06, after the limited-menu review for
the next build):

1. Sites of v4 (AddCheat hook, the two `.rodata` Unlock labels, the setup
   calls).
2. The filter at `0x1584104` (388 bytes, then zeros to `0x1584304`): v4's
   prefixes, then `Party Play|` and `PRR|` before the list's closing zero.
   Words: `FILTER5` in the tool. The code words are v2–v4's (`adr` to the
   list unchanged). 31 words of the slice stay free.
   - `Party Play|` keeps the ten static entries 256–265: Force 1 Player,
     Force 2/3/4 Players, Force Zero Players, Force Num Players, Force Max
     Players, Force AI Drivers, Enable AI Opponents:, AI Opponent Count:
     (`docs/party-play.md`, #126/#145; #288 decision 9).
   - `PRR|` keeps a category of our own. No label starts with it yet; new
     entries of ours (offline switch #309, ...) take it, so `trim` needs no
     new version for them. The planned External Browser entry of #345
     needs neither: `Web Browser|PRR…` is already kept.

Checks: filter test (v1–v5; Party Play labels and made-up `PRR|` labels
kept by v5 only; near misses such as `Party Play`, `PRR`, `PRR Website`
hidden), `rr3_debug_menu_entries.py --kept` on the v5 lib: 25 static
entries (v4's 15 + Party Play's 10); `--trim-version 4` still gives the v4
lib byte for byte; `--parts trim` on a v4 lib gives the v5 lib;
`--restore` gives develified exactly. Party Play needs no Setup call that
`trim` skips: its ten entries are static (labels only in the static
initializer, `0xe1c600..0xe1c7c8`; handlers wired by `0xe1db64`), and the
menu refresh (`0xe32728`) has no value for "Enable AI Opponents: " or
"AI Opponent Count: " in the full menu either, so both labels look the
same with and without `trim` (static check 2026-11-06,
`analysis/debug-menu.md` "Party Play labels and the menu refresh"). Not
tested in game.

### trim v6 (issue #215, 2026-11-07)

v5 with three Car entries out and one Character entry in (Tom,
2026-11-07):

1. Sites of v5 (AddCheat hook, the two `.rodata` Unlock labels, the setup
   calls). No `.rodata` change for the new entry: it keeps its own label.
2. The filter at `0x1584104` (348 bytes, then zeros to `0x1584304`): v5's
   prefixes with these changes. Words: `FILTER6` in the tool, built from
   `tools/asm/rr3_debug_menu_filter.s`. The code words are v2–v5's (`adr`
   to the list unchanged). 41 words of the slice stay free.
   - Added after `Character|Validate user data`: the full label
     `Character|Give driver levels` (29 bytes with its zero). The static
     label of entry 22 is `Character|Give driver levels ` (`0xa6e2cc`, a
     trailing space), so the prefix matches it. A plain entry, not in the
     Unlock submenu: one driver level per tap (Tom, known from the full
     menu), a convenience for a player who wiped their save.
   - Removed: `Car|Remove Upgrades From All Cars` (68), `Car|Remove Car`
     (72), `Car|Remove All Cars` (73). Car keeps Damage Car (64), Degrade
     Car (65), Repair Car (66) and Remove Upgrades From Car (69): upgrades
     can't be bought for real money any more, so losing one car's costs
     nothing that can't be earned again.

Checks: filter test (v1–v6; v6 keeps `Character|Give driver levels` with
and without the trailing space and hides near misses such as
`Character|Give driver level`, `Car|Remove Upgrades From`, and the three
removed Car labels), `rr3_debug_menu_entries.py --kept --runtime` on the
v6 lib: 23 static entries (0, 17, 19, 22, 28, 34, 50, 64, 65, 66, 69, 109,
110, 256–265); `--trim-version 5` still gives the v5 lib of the previous
tool byte for byte; `--parts trim` on a v5 lib gives the v6 lib;
`--parts trim --restore` gives the lib without `trim`; `--restore` of every
part gives develified exactly. `rr3_patch_sites.py check`: no overlaps.
Not tested in game (#259).

### trim v7 (issue #590, 2026-11-09)

v6 with two Character / Car entries and the rest of Time Trials back in
(Tom, 2026-11-09):

1. Sites of v6 (AddCheat hook, the two `.rodata` Unlock labels, the setup
   calls; the Time Trials call `0xe278b0` already runs since v2). No
   `.rodata` change: the new entries keep their own labels.
2. The filter at `0x1584104` (388 bytes, then zeros to `0x1584304`): v6's
   prefixes with these changes. Words: `FILTER7` in the tool, built from
   `tools/asm/rr3_debug_menu_filter.s` (the build line in its header; the
   same line rebuilds v6's words exactly from the v6 source). The code words
   are v2–v6's. 31 words of the slice stay free.
   - Added after `Character|Give driver levels`: the full label
     `Character|Clear money & gold` (entry 27, handler `0xa6786c`). One tap
     sets R$ and gold to 0; Tom accepts that.
   - `Time Trials|WTT|` becomes `Time Trials|`: the whole Time Trials menu.
     Static entries 53 EnableLiveDON (`0xa707fc`), 54 Force Version Reset
     (`0xa711a4`), 55 Force Season Reset (`0xa71278`), 56 Clear Formula E
     Signup (`0xa713a4`), and the TTC and WTT entries `0xe2ea74` adds.
     It also shows five entries that `0xe2d3b8` adds at run time (the
     menu builder's call at `0xe278a0`, which every `trim` version keeps
     for `Character|Clear purchased packs`): `Time Trials|Spectating|`
     Allow Ghost Spectating, Ghost Spectating intro banim, Allow Full
     Customisations, and `Time Trials|Time Penalty|` Allow Time Penalty,
     Force Time Penalty everywhere. Found after v7 was merged (2026-11-12,
     #683, from `analysis/debug-menu-entries.md`): the `--runtime` check
     below lists only label strings in `.rodata`, and these labels are
     built from parts, so it did not show them. Kept (Tom, 2026-11-12).
   - Added after `Car|Remove Upgrades From Car`: `Car|Toggle VIP` (75,
     handler `0xa6b2b4`), as in v2. Car keeps 64, 65, 66, 69, 75.
3. Tool fix (no byte of any version changes): `--parts trim` alone on a lib
   with `settings@v5` cleared trim v1's old place (`0xe2f40c..`) back to
   develified, which is settings v5's code since #309; the tool now leaves
   it, as `settings` already did for trim v1.

Not chosen: Character › Wallet › Clear All. Its label is built at run time
(`Character|Wallet|<name>` + "Clear All", `0xa776a8`), so a prefix that
keeps it also keeps Earn Capped and Earn Bonus; keeping it alone needs new
filter code.

Checks: filter test (v1–v7; v7 keeps the three new labels and every
Time Trials label, hides near misses such as `Character|Clear money`,
`Time Trials` without the bar, `Car|Toggle VI`, and `Character|Clear local
save`; `--parts trim` on a v6 lib gives the v7 lib),
`rr3_debug_menu_entries.py --kept --runtime` on the v7 lib: 31 static
entries (0, 17, 19, 22, 27, 28, 34, 50, 53–56, 64, 65, 66, 69, 75, 109, 110,
186, 196, 256–265; 186 and 196 are settings v5's PRR entries), runtime
templates `Time Trials|`, `Time Trials|TTC|`, `Time Trials|WTT|` (not the
Spectating / Time Penalty entries, see above);
`--trim-version 6` gives the v6 lib of the previous tool byte for byte, and
`--parts trim --trim-version 6` on the v7 lib gives it back;
`--parts trim --restore` gives the full-menu lib; `--restore` of every part
gives develified exactly. Settings and modes tests pass.
`rr3_patch_sites.py check`: no overlaps, table unchanged. Not tested in
game (#259).

### trim v8 (issue #690, 2026-11-12)

v7 with Time Penalty hidden and the rest of the list Tom ticked in #683
(Tom, 2026-11-12). Players must not be able to switch time penalties off.

1. **Filter in a new slice.** v8's list (37 labels) takes 214 words with the
   code, more than v2–v7's 128-word slice at `0x1584104`. The same code,
   built from `tools/asm/rr3_debug_menu_filter.s` with
   `ld.lld -Ttext=0xfecc00`, goes to its own slice `0xfecc00..0xfed000`
   (1024 bytes, zeros after the list) of the dead benchmark-table function
   (cave `0xfec9c4..0xfede6c`, no `requires`; `menu` v2's gate ends at
   `0xfecbb4`). Words: `FILTER8` in the tool. The AddCheat hook at
   `0xe266d8` becomes `b 0xfecc00` (`0x1407194A`); `0x1584104..` stays
   develified in v8.
2. **Time Penalty hidden.** The filter only keeps by prefix, so
   `Time Trials|` is replaced by the full labels of 53 EnableLiveDON,
   54 Force Version Reset, 55 Force Season Reset, 56 Clear Formula E Signup
   and the prefixes `Time Trials|WTT|`, `Time Trials|TTC|`,
   `Time Trials|Spectating|`. `0xe2d3b8` builds the penalty labels as
   `Time Trials|` (`0x473aad`) + `Time Penalty|Allow Time Penalty`
   (`0x3d407f`) / `Time Penalty|Force Time Penalty everywhere` (`0x41f86c`),
   which match none. Both are hidden: Force could be switched off too if it
   ever starts on (its default is not traced).
3. **Car Market.** Prefix `Car Market|`. The menu builder's call `0xe27838`
   (`bl 0xe28974`) runs again (no longer nop). `0xe28974` adds one submenu
   per car, per Car Market group and under New This Update, through
   `0xa75ad0`, which gives each car 13 actions (labels `[car]|View Stats`,
   `|Unlock`, `|Ownership`, `|View In Market`, `|Set Upgrades`,
   `|Set Driver`, `|Add Driver XP`, `|Set Driver Level`,
   `|Add Principal XP`, `|Set Principal Level`, `|Tuning Event`,
   `|Set Tuning`, `|Toggle VIP`; handlers not traced). It also adds
   `Car Market By Version|...`, which stays hidden (a space follows
   "Car Market" there, not `|`).
4. **The other ticked entries**, full labels or prefixes: `LTS|` (51, 52 and
   the Community rows of `0xe2ea74` with their per-series actions),
   `Quests|Reload jobs data` (48), `Car|ALL HIGH LOD` (60),
   `Car|Load all LODs` (61), `Car|Remove Upgrades From All Cars` (68),
   `Car|Remove Car` (72; does not match 73 Remove All Cars),
   `Car|Lend Car` (76), `Car|Return All Cars` (77), and
   `Customisation|Unlock All` / `Lock All` / `Enable Tyres` /
   `Enable Ride Height` / `Enable Profiles` (239, 240, 242, 243, 245).

Other routes to switch penalties off (lib strings searched for penalty,
disqualification and off-track labels): no other debug menu entry but OMP ›
Disable Idle Disq (143), hidden in every `trim` version. Open: the pause
tweak panel's Toggle ImGui (EA's developer windows, not traced; the lib has
penalty tweakables such as `TWEAKABLE_TIMETRIAL_PENALTY_MAXDAMAGE`); `menu`
v2 blocks the panel in TT, LTS and online races only (#690).

Checks: filter test (v1–v8; v8 keeps every ticked label, hides both Time
Penalty labels, `Time Trials|` alone, `Car Market By Version|...`,
`Car|Remove All Cars`, `Customisation|Enable Interface` and other near
misses; v8's hook and slice, v2–v7's slice develified in v8 and v8's in
v1–v7; `--parts trim` on a v6 or v7 lib gives the v8 lib; the test's
emulator step limit is now 20000, as v8's list is longer),
`rr3_debug_menu_entries.py --kept --runtime` on develified + `--limited`:
46 static entries (0, 17, 19, 22, 27, 28, 34, 47, 48, 50–56, 60, 61, 64–66,
68, 69, 72, 75–77, 109, 110, 186, 196, 239, 240, 242, 243, 245, 256–265;
186 and 196 are settings v5's PRR entries) and the run-time groups
`Car Market|`, `LTS|Community|`, `Time Trials|WTT|`, `|TTC|`,
`|Spectating|`; `--trim-version 7` gives main's v7 lib byte for byte, and
`--parts trim --trim-version 7` on the v8 lib gives it back;
`--parts trim --restore` gives the full-menu lib; `--restore` of every part
gives develified exactly. Settings, modes and gate tests pass.
`rr3_patch_sites.py update` (trim v8 added to its variants) and `check`: no
overlaps. Not tested in game (#259).

### trim v9 (issue #717, 2026-11-13)

v8 plus the whole Character › Wallet submenu (Tom, 2026-11-13, for
b57-stable).

1. Sites of v8 (hook `b 0xfecc00`, slice `0xfecc00..0xfed000`, the two
   Unlock labels, the setup calls with Car Market running). No new site.
2. The filter list gets one prefix after `Character|Clear money & gold`:
   `Character|Wallet|`. Words: `FILTER9` in the tool (218 of the slice's
   256 words), built from `tools/asm/rr3_debug_menu_filter.s` with the same
   `ld.lld -Ttext=0xfecc00` line (it rebuilds main's v8 words exactly from
   the v8 source).
3. The Wallet entries are added at run time by the menu builder's call
   `0xe27848` (`0xa76e38`), which every `trim` version runs: labels
   `Character|Wallet|[0]|[1]` (one submenu per wallet, actions Earn Capped,
   Earn Bonus, Spend, Reset Daily Earn, Use M$ popup) and
   `Character|Wallet|[0]` + Clear All (`0xa776a8`). Handlers not traced;
   Earn Capped / Earn Bonus give currency by their names. Tom accepts that.

Checks: filter test (v1–v9; v9 keeps the Wallet templates and made-up
wallet labels, hides near misses such as `Character|Wallet` without the
bar; `--parts trim` on a v6, v7 or v8 lib gives the v9 lib);
`rr3_debug_menu_entries.py --kept --runtime` on develified + `--limited`:
the same 46 static entries as v8, plus the run-time templates
`Character|Wallet|[0]` and `Character|Wallet|[0]|[1]`; `--trim-version 8`
gives main's v8 lib byte for byte and `--parts trim --trim-version 8` on the
v9 lib gives it back; `--parts trim --restore` gives the full-menu lib;
`--restore` of every part gives develified exactly; `contents()` reports
`trim@v9`. Settings, modes and gate tests pass. `rr3_patch_sites.py update`
(trim v9 added to its variants) and `check`: no overlaps. Not tested in game
(#259).

### trim v10 to v15

- v10 to v12 (issue #648): Championships › Season › Round › Add VP, the
  filter's second list of (prefix, suffix) pairs at `0xfed600`, 1,000 VP
  per tap: [add-vp-details.md](add-vp-details.md).
- v13 (issue #1139, 2026-11-26): the pairs get `Career|Super Group: ` +
  `|Reset Events`; the three Set Progress callbacks pass 0 instead of the
  slider (`0xe3ff50`, `0xe40560`, `0xe503c0`: `fcvtzs w1, s0` →
  `mov w1, #0`); their label `0x3cbaf4` reads `Reset Events`. Every byte
  and why: [event-progress-details.md](event-progress-details.md#debug-menu-reset-events-trim-v13).
  Checks: filter test (v13 keeps the Super Group Reset Events labels, v12
  and earlier hide them; the callbacks run in an emulator to `0xa6e548`
  with progress 0); `--trim-version 12` gives main's v12 lib byte for
  byte and `--parts trim --trim-version 12` on the v13 lib gives it back;
  `--parts trim --restore` gives the full-menu lib; `--limited --restore`
  gives develified exactly; `rr3_debug_menu_entries.py --kept`: the same
  48 static entries as v12; `contents()` reports `trim@v13`. Not tested in
  game.
- v14 (issue #1473, Tom 2026-12-06): v13 plus two Car entries for the AI
  lap-time bench ([ai-bench.md](../ai-bench.md)): `Car|ALL ONE CAR`
  (entry 58, handler `0xa67fe0`, byte `game+0x16ea1`) and `Car|RANDOM
  OPPONENT CARS: ` (59, `0xa68004`, byte `game+0x16ea2`; the label ends
  with the value). What they do: [race-selector-car-pool.md](../../analysis/race-selector-car-pool.md)
  §2.1–§2.3. Two prefixes, `Car|ALL ONE CAR` and `Car|RANDOM OPPONENT
  CARS`, go after `Car|Load all LODs` in the filter's list
  (`tools/asm/rr3_debug_menu_filter.s`): `FILTER14`, 228 of the slice's 256
  words at `0xfecc00` (v13: 218); words 0–132 are v13's, the rest move by
  ten. Same code, same pairs, no new site. Public builds get it too (Tom).
  The two bytes live in the game object and are not saved: they reset
  when the game restarts. Whether one left on carries into an OMP race
  (the menu itself is hidden there, `menu` v2) is not tested.
  Checks: the asm source rebuilt with llvm-mc / ld.lld gives `FILTER14`
  word for word; filter test (v14 keeps both labels, `: NO` / `: YES`
  too, and hides near misses; v13 and earlier hide them);
  `--trim-version 13` gives main's v13 lib byte for byte and `--parts trim
  --trim-version 13` on the v14 lib gives it back; `--parts trim
  --restore` gives the full-menu lib; `--limited --restore` gives
  develified exactly; `rr3_debug_menu_entries.py --kept`: 50 static
  entries (v13's 48 plus 58, 59); `contents()` reports `trim@v14`;
  `rr3_patch_sites.py update` (trim v14 added) and `check`. Not tested in
  game.
- v15 (issue #1473, Tom 2026-12-06): v14 with both bench entries
  readable. Tom's screenshot (b64-alpha, trim@v14): ALL ONE CAR in a
  very large font, RANDOM OPPONENT CARS ending at its colon. Two causes:
  - **Text size:** every debug button sizes its text to fit its box.
    The refresh sets the text with `0x14bafe4(button, text, -1)`; the
    label's layout (`0x10d67bc`) searches for the largest size that fits,
    and when the text would be under 0.3 of the box height (or holds a
    newline) the label switches to its two-line mode (`+0x304` = 2,
    latched by `+0x2d9`). So a short text like `ALL ONE CAR` (11
    characters) fills the button, and a long one (`Remove Upgrades From
    All Cars`) comes out small. No size per entry, no flag to set.
  - **No value:** the menu refresh `0xe32728` gives entries 58, 59 (and
    EA's 60 ALL HIGH LOD, 61 Load all LODs) no case: the first switch
    (`0x4d9566`) sends them to `0xe32a7c`, then `0xe330ec` (entries up
    to 185: only 43, 85, 86 have a case), the default `0xe334c8`, and
    they reach `0xe32f10`, which sets the label's last part as it is.
    Nothing is appended, in the full menu either; the `: ` of `RANDOM
    OPPONENT CARS: ` is EA's, with no value after it.
  - **Fix:** `0xe330ec` `cmp w22, #0x2b` → `b 0xfeeb0c` (`0x1406EE88`).
    New code `menu_values` (`tools/asm/rr3_debug_menu_values.s`, 21
    words and the four strings, `0xfeeb0c..0xfeeb98`, the last 140
    bytes of cave `0xfedf4c..0xfeeb98`; `rr3_ai_bench.py` fills that
    cave from the other end): w22 = 58 → byte `game+0x16ea1`, text
    `One Car: ON` / `One Car: OFF`; w22 = 59 → `game+0x16ea2`, `Random
    Opp: ON` / `Random Opp: OFF` (game = `[[GOT 0x1f6dc88]]`, as the
    handlers `0xa67fe0` / `0xa68004` read it); then `b 0xe32f20`, where
    the refresh calls `0x14bafe4` with `x1` = the text and frees its
    own string. Any other entry runs the replaced `cmp` and goes on at
    `0xe330f0`. x8–x11 are scratch there. The handlers already end in
    the refresh, so a tap updates the text; opening the category runs
    the refresh too. Labels, filter and pairs as v14.
  Checks: the asm rebuilt with llvm-mc / ld.lld gives `VALUES_V15` word
  for word; filter test (v15 keeps and hides the same labels as v14; the
  refresh runs in an emulator from `0xe330ec` for entries 58 and 59 with
  each byte 0 / 1 and reaches `0xe32f20` with the right text, other
  entries reach `0xe330f0` with the replaced `cmp`'s flags; v14 leaves
  both sites develified); `--trim-version 14` gives main's v14 lib byte
  for byte and `--parts trim --trim-version 14` on the v15 lib gives it
  back; `--limited --restore` gives develified exactly; `contents()`
  reports `trim@v15`; `rr3_patch_sites.py update` and `check`. Not tested
  in game.

## Keeping the settings between game starts (parts `settings` and `noskillcalc`)

Tom, 2026-10-13: debug menu settings are not persistent. The two AI settings
reset for different reasons.

### AI Skill: lives only in memory

The override (`0x1f815f0`) is never saved, so it is None after every start.
Part `settings` keeps it in **our own file**,
`files/doc/debug_menu_settings.dat` (next to `character.2.dat`). Tom's
decision (2026-10-13): don't store our settings in the game's saves, to
avoid any risk of corrupting `player_profile.2.dat`; the file is meant to
hold more debug-menu settings later. Since v2 (issue #102) it also holds
the **Debug Race Selector** ON/OFF, which is a `.bss` byte (`0x1f9d460`)
and so OFF after every start too
([debug-menu-details.md](debug-menu-details.md#keeping-debug-race-selector-on-between-starts-part-settings-v2-issue-102)).
Since v4 (issue #195) it also holds **Time > Override Server Time**, YES
unless the player saved NO
([debug-menu-details.md](debug-menu-details.md#keeping-override-server-time-part-settings-v4-issue-195)).
Since v5 (issue #309) it also holds the two PRR entries **Offline** and
**Pin date** and the pinned time
([offline-mode-details.md](offline-mode-details.md)).

Versions (`check` knows all six, `patch` writes v6; `--settings-version
1|2|3|4|5` writes an older one for testing; `rr3_build.py patches` shows
`settings@v6`):

| Version | Keeps | File | Status |
|---|---|---|---|
| v6 | as v5, but a saved Dead leaves AI Skill as it is (no longer resets a Dead set in the menu at the next profile save, #911) | 28 bytes, version 4 (unchanged) | Emulator test passes; not tested in game |
| v5 | as v4, plus PRR Offline and Pin date (flags, pinned time); not with trim v1 | 28 bytes, version 4 | Emulator test passes; not tested in game |
| v4 | as v3, plus Override Server Time (YES when the file has no value) | 20 bytes, version 3 | Emulator test passes; not tested in game |
| v3 | as v2, but a saved Dead (`-2`) loads as None (`-1`); also resets Dead at every profile save (#911) | 16 bytes, version 2 (unchanged) | Builds b39..b42 |
| v2 | AI Skill + Debug Race Selector | 16 bytes, version 2 | Builds b35..b37 |
| v1 | AI Skill | 12 bytes, version 1 | Build b23 (untested) |

File format, little-endian, 28 bytes (v4 code: the first 20, version `3`;
v2/v3 code: the first 16, version `2`; v1: the first 12, version `1`):

| Offset | Size | Value |
|---|---|---|
| `+0x0` | 4 | magic `52 52 44 4d` ("RRDM") |
| `+0x4` | 4 | version, `4` (v4: `3`, v2/v3: `2`, v1: `1`) |
| `+0x8` | 4 | AI Skill override: `-1` None, `-2` Dead, `0` Easy, `100` Hard |
| `+0xc` | 4 | Debug Race Selector: `0` OFF, `1` ON (v2 on) |
| `+0x10` | 4 | Override Server Time: `0` NO, `1` YES (v4) |
| `+0x14` | 4 | flags: bit 0 Offline, bit 1 Pin date (v5) |
| `+0x18` | 4 | pinned time, unix seconds (v5; a save keeps the file's value unless Pin date was just turned on) |

v1-v3 code: a missing, short (under 12 bytes) or wrong-magic file is
ignored (AI Skill stays None, the toggle OFF). A 12-byte v1 file sets AI
Skill and leaves the toggle OFF, so an existing file carries over. The
toggle is set only from a 16-byte file; any value but `0` reads as ON
(`1`), because the handler flips the byte with `eor #1`. v1 code reads the
first 12 bytes of a v2 or v4 file and still sets AI Skill; v2/v3 code reads
the first 16 bytes of a v4 file.

v4 code first fills the record with the current values and Override
Server Time YES, then reads the file over it. So a shorter file (v1, v2)
leaves the values it lacks as they are and gives YES; no file gives YES;
a wrong magic changes neither AI Skill nor the toggle and gives YES. Any
Override Server Time value but `0` reads as YES. A later version may append
fields; a loader reads only the ones it knows.

Code: [`tools/asm/rr3_debug_menu_settings.s`](../../tools/asm/rr3_debug_menu_settings.s)
(build line at its top; v1-v3 in git history), v4 in two pieces inside
`SetupSaleCheats` (`0xe2f2b4`-`0xe2f70c`):

| Range | Bytes | What |
|---|---|---|
| `0xe2f2b4`..`0xe2f408` | 340 (85 words; `0xe2f408` stays develified) | `settings_save`, `settings_load` (`0xe2f2fc`), `fill_record` (`0xe2f3a0`: the current values into the 20-byte record, shared by load and save), `open_file` (`0xe2f3d0`: path + `fopen`, shared) |
| `0xe2f6cc`..`0xe2f700` | 52 (13 words) | `toggle_saved` (both menu toggles), the path format `"%sdebug_menu_settings.dat"`, `record_head` (`0xe2f6f8`: "RRDM" + version 3) |

v1-v3: `0xe2f2b4`..`0xe2f40c` (344 bytes: `cave_set`, `settings_load` at
`0xe2f2c4`, `settings_save` at `0xe2f36c` (v2 `0xe2f368`), `open_file`) and
v2/v3 `0xe2f6cc`..`0xe2f6f8` (44 bytes: `race_toggle` and the path). The
first range ends where the `trim` filter starts (`0xe2f40c`); the second
starts where `rr3_username.py` ends (`0xe2f6cc`). v1 used only the first
range (the path string at its end). `SetupSaleCheats`, which part `nosales` makes
unreachable (its only call, `0xe278c0`, becomes nop; this was part of `trim`
until b23, so `settings` also works with the full menu). It calls only functions the game
already imports or has:

| What | Address |
|---|---|
| doc folder path, returns `".../files/doc/"` (70 callers) | `0x12a57f0` |
| `snprintf`, `fopen`, `fread`, `fwrite`, `fclose` (PLT) | `0x1e19830`, `0x1e17ce0`, `0x1e17ea0`, `0x1e17d80`, `0x1e17cf0` |
| mode strings `"w"`, `"r"` (the ones `cheat_macro.bin` uses) | `0x404cda`, `0x42e7fe` |

Hooks, v4:

| Address | Develified | v4 | What |
|---|---|---|---|
| `0xbd3b74` | `c0 03 5f d6` `ret` | `d0 6d 09 14` `b 0xe2f2b4` | AI Skill setter: after its own `str w0`, `settings_save` |
| `0x12f1c0c` | `c0 03 5f d6` `ret` | `bc f5 ec 17` `b 0xe2f2fc` | `settings_load` (as hook 2 below) |
| `0xa685e8` | `50 28 0f 94` `bl 0xe32728` | `39 1c 0f 94` `bl 0xe2f6cc` | Debug Race Selector handler, after its `strb`: `toggle_saved` |
| `0xa6885c` | `b3 27 0f 14` `b 0xe32728` | `9c 1b 0f 14` `b 0xe2f6cc` | Override Server Time handler, after its `strb`: `toggle_saved` |

`toggle_saved` (`stp x0, x30` ; `bl settings_save` ; `ldp x0, x30` ; `b
0xe32728`) keeps `x0` (the cheat screen) and the return address, writes the
file and then does the menu refresh the handler would have done. v4 leaves
`0xbd3b68` and `0xa685e4` develified. Moving those two hooks is what made
room: the setter now stores the value itself (no `cave_set`), and both
toggles share one stub (no `race_toggle`).

Hooks v1-v3, in order:

1. Setter `0xbd3b68` (`adrp x8` ; `ldr x8, [x8, #0xca8]` ; `str w0, [x8]` ;
   `ret`; first word `e8 9c 00 90`) → `d3 6d 09 14` `b 0xe2f2b4`
   (`cave_set`): store `w0` in the global as before, then `settings_save`
   (`0xe2f36c`; v2 `0xe2f368`, v1 `0xe2f354`) writes the file.
2. Last `ret` of the profile load/save function `0x12f1130` (`0x12f1c0c`,
   `c0 03 5f d6`) → `ae f5 ec 17` `b 0xe2f2c4` (`settings_load`): read the
   file, set the global, return `1` like the original. This is only used as
   a moment when storage is ready; the profile is not read or changed. It
   also runs after each profile save, when the file already matches.
3. v2 only: the Debug Race Selector handler's `strb w9, [x8]` (`0xa685e4`,
   `09 01 00 39`) → `3a 1c 0f 14` `b 0xe2f6cc` (`race_toggle`): the same
   `strb`, then `settings_save`, `mov x0, x19` (the cheat screen, for the
   menu refresh `bl 0xe32728` that follows) and `b 0xa685e8`.

v3 (issue #168): after reading AI Skill, `settings_load` turns `-2`
(Dead) into `-1` (None): `cmn w9, #2` ; `csinv w9, w9, wzr, ne` (at
`0xe2f330`). The setter still saves Dead, so Dead lasts until the game is
closed (**wrong, see v6 below**: the hook also runs after every profile save, so Dead
lasted only until the next save), and a file written by v2 with Dead in it loads as None. Why: Dead
also stops the other players' cars in Online Multiplayer
([analysis/online-multiplayer.md](../../analysis/online-multiplayer.md),
"Remote cars and the AI Skill override Dead"). The two words come from
load and save each reaching both GOT entries (`0x1f6e598`, `0x1f6fca8`)
through one `adrp 0x1f6e000` instead of two, so the code is still 86
words; `settings_save` moves from `0xe2f368` to `0xe2f36c` and
`race_toggle`'s `bl` follows it.

v4 (issue #195): Override Server Time is kept too (see
[debug-menu-details.md](debug-menu-details.md#keeping-override-server-time-part-settings-v4-issue-195)).
To fit 85 words, besides the moved hooks: one `adrp 0x1f6d000` reaches all
three GOT entries (`0x1f6dcf8` +`0xcf8`, `0x1f6e598` +`0x1598`,
`0x1f6fca8` +`0x2ca8`), the 8-byte record head is one literal in the second
range (one `ldr` in `fill_record` and one in `settings_load` instead of
`movz`/`movk`), and load and save build the record with the same
`fill_record`.

The tool refuses `settings` without `nosales`. Switching versions (`--parts
settings --settings-version N`) first puts every site of any version
back to develified, so a v4 lib becomes exactly the v1, v2 or v3 one and
back.

Emulator check: `python3 tools/tests/rr3_debug_menu_settings_test.py`
(needs unicorn). It runs the v6, v5, v4, v3 and v2 code with the develified setter,
both handlers and the profile function's `ret` with each version's hooks,
with the file functions in Python, and checks the cases above (no file,
tap ON/OFF, AI Skill change, restart, v1 and v2 files, wrong magic, short
file, value 5, Override Server Time YES/NO kept, v3 code on a v4 file, v1
code on v2 and v4 files). It can't show that the game reads the flags after
the load moment; only a test in game does.

Why not EA's own `cheat_macro.bin` code (`0xa74ac0` / `0xa74b90`): it opens
the bare name `"cheat_macro.bin"`, a path relative to the process's working
folder, which on Android is not the app's folder, so it can't be used as is.

Earlier version (build `b16`, superseded): stored AI Skill + 1 in the
`quickRaceDifficulty` field of `player_profile.2.dat` (settings object
`*(GOT 0x1f6d5d8) + 0x10ca4`, field `+0x28`). If `b16` was installed, that
field may hold a value now; nothing outside the Debug Race Selector reads
it.

### settings v6: Dead survives profile saves (issue #911, 2026-11-18)

Tom on b57 (`settings@v5`): AI Skill set to Dead before a normal career
event, and the AI drove at normal pace. Cause, from static analysis of the
develified lib ([analysis/ai-skill-dead.md](../../analysis/ai-skill-dead.md)):

- The load hook sits on the last `ret` of `0x12f1130`, which has two
  callers: `0x13a5260` (load, `SaveManager.cpp:912`) and `0x13a2038`
  (SaveManager's update/save path, `SaveManager.cpp:387`). So
  `settings_load` runs at start **and after every profile save**.
- v3-v5's load turns a saved `-2` into `-1` and stores it to AI Skill. The
  setter has just saved Dead, so the next profile save (going into an event
  saves the profile) puts AI Skill back to None before the grid is set up.
  None = each car's normal skill: normal pace.
- Nothing else in the lib changes the outcome: the only per-car override
  writer is `0xb0a9f4` (stores `-2`), and the driving flags `+0x459/+0x45a`
  are written only by `SetDriving 0xc2d77c`.

v6 keeps the AI Skill global as it is when the file says Dead, instead of
writing None. At start the global is None (`.data` start value), so a
saved Dead still starts as None (the #168 protection); during a session,
Dead survives saves. One word, the rest as v5:

| Address | v5 | v6 |
|---|---|---|
| `0xe2f378` | `29 11 9f 5a` `csinv w9, w9, wzr, ne` | `60 00 00 54` `b.eq 0xe2f384` (skip the `ldr`/`str` of AI Skill) |

`0xe2f374` (`cmn w9, #2`) sets the flags; `0xe2f384` is the next value
(Race Selector), which reads `w11` and `x10`, both set before the branch.
Source: `tools/asm/rr3_debug_menu_settings.s` (label `7`). Emulator test:
after setting Dead, a load with no restart keeps Dead in v6 and turns it
into None in v3-v5; a saved Dead loaded over another value keeps that
value. Not tested in game. In-game check of the cause (any build since
b39): set Dead, run a career event, open the menu: it shows None (#259).

### Set skill / Current Skill: recalculated after every race

The series skill is stored with the career, but the game changes it after
each race. The skill manager (singleton, getter `0x1335d78`, object at
`0x1fb3658`) has a byte at `+0x5`, "Skill Calculation" (logged at
`0x1336c34` as Enabled/Disabled). Its constructor `0x133869c` sets it on:
`0x13386cc` `mov w11, #0x101` (`2b 20 80 52`) ; `0x13386f0`
`strh w11, [x0, #0x4]` (bytes `+0x4` and `+0x5` = 1). After a race,
`0xf4c338` reads it and skips the skill update (`[SKILL] Pre: %d [Result:
%d] Post: %d`, `0xf4c418`) when it is 0. The only other writer is the debug
menu's Metagame Debugging › Disable Skill Calculation (`0xa70efc`), and it is
not saved.

**Decision (Tom, 2026-10-13): always off in AI builds.**

- Always off (chosen, part `noskillcalc`): `0x13386cc` → `mov w11, #0x1` (`2b 00 80 52`), one word. Then
  a series skill set with Set skill stays, and every series the player never
  set keeps the skill it has now. Adaptive difficulty is gone for that
  build.
- Off only once the player has used Set skill (not chosen): needs a saved flag (for
  example a spare bit in the same settings field) set by the Set skill
  handler `0xa6c8b8` and checked by a cave at `0xf4c338`, plus a way to turn
  it back on, for which the AI category has no free button.

## Option 2: fixed difficulty per build (not built)

Change the 4 bytes at file offset `0x1f7f5f0` from `ff ff ff ff` (`-1`) to:

| Level | Bytes |
|---|---|
| Easy (`0`) | `00 00 00 00` |
| `50` (in between, inferred) | `32 00 00 00` |
| Hard (`100`) | `64 00 00 00` |

No code changes. Every race then starts with that skill; without the menu
players can't change it, so it means one APK per difficulty. Values above
100 would go past Hard (the formula doesn't clamp); untested.

## Option 3: menu with a chosen start value

Options 1 and 2 together: the build starts on, say, Easy and players can
still switch. Fixes the reset to None at every start for players who want a
fixed level. Note the menu's cycle only knows None, Dead, Easy and Hard; a
start value like 50 shows as "Adaptive" and the next tap goes to None.

## Option 4: a Settings screen option (not attempted)

Would need a new button and text in an existing GUI layout plus a code cave
to store and apply the value. Much more work than 1–3 for the same result.
