# PhilouFox's lib: what it changes (research, 2026-11-16)

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

A player, PhilouFox, posted his own `libRealRacing3.so` on the Project
Resurrection Discord (2026-11-13, thread "Regarding VP issue in events") and
offered it for us to use ("feel free to share"). He said it holds a VP fix,
an "economy rework", every song per race, no muffled engine in the cockpit
view, and slipstream in all of career. This note lists every byte it
changes and what each change does. Static reading only, nothing tested in
game. Economy issue: #797; VP: #648.

## Short answer

- **Base:** our **b55-stable** (`rr3_build.py patches` reads the build tag
  `PRR b55-stable` and every PRR patch of that build). His lib md5
  `fd6a0735e67bd5c2cefac32ac0b490cb`, same size as develified.
- **His own changes:** 7 ranges outside every site in
  `tables/lib-patch-sites.csv`. They don't overlap any of our sites
  (`rr3_patch_sites.py find`).
- **No economy change in the lib.** No price, cost or reward code or data
  is touched. The economy rework is in his game data files (`complet.zip`,
  received 2026-11-16, see [His data files](#his-data-files-completzip)).
- **VP "add" button fix:** a crash fix in the routine that adds VP to a
  round. It's the routine every VP award goes through, not only the button's.
  It doesn't fix the re-used-event problem (#648).

> **Newer lib:** PhilouFox's second lib ("v15b", received 2026-11-18) keeps
> these 7 ranges and adds many more. See
> [The v15b lib](#the-v15b-lib-2026-11-18) below.

## The 7 changed ranges (develified → his)

| File offset | Bytes | Where | What |
|---|---|---|---|
| `0x9b494c` | `a0 01 00 b4` → `80 00 00 b4` | add-VP routine `0x9b4848` (RoundState, `Championships/RoundState.cpp`) | **VP**: `cbz x0` on an empty listener now skips to the next one (`0x9b495c`) instead of `0x9b4980` (throw `bad_function_call`, i.e. a crash) |
| `0xc09e40` | `20 01 40 39` → `e0 03 1f 2a` | audio listener settings (`audio/ListenerSettings.cpp`) | `ldrb w0,[x9]` → `mov w0, wzr`: a listener flag forced to 0. Probably the **cockpit muffling** (inferred from the file and his description) |
| `0xc09e88` | `29 01 40 39` → `e9 03 1f 2a` | same, next function | `ldrb w9,[x9]` → `mov w9, wzr`, same flag, and its `cbz` then always skips the muffled branch |
| `0x10af030` | `bl 0x10a2738` → `b 0x987700` | race music start | jumps to cave 1 (**music**) |
| `0x987700`–`0x987904` | 516 bytes in zero padding | cave 1 | copies a table of 9 offsets, shuffles it with the game's random routine (`0x10a2738`, Fisher–Yates), queues all 9 `audio/music/Ryan_Kurt_*.mp3` (strings in the cave) through the player's queue call (`vtable+0x30`, gain 1.0), returns to `0x10af0c4` |
| `0x144d1b4` | `strb wzr,[x8]` → `bl 0x987900` | race setup init (near the AI `checkered` difficulty strings), object `+0x6e68` | the flag at `+0x6e68` starts as 1 instead of 0. Probably **slipstream in career** (inferred from his description, not traced) |
| `0x987900`–`0x98790c` | 12 bytes | cave 2 | `mov w9,#1; strb w9,[x8]; ret` |

### The cave he used

`0x9876c4`–`0x988000` (2,364 bytes) is the zero padding between the end of
`.eh_frame` and the start of `.text`, inside the first (read + execute)
`PT_LOAD`. Nothing references it. It is **not in
`tables/lib-code-caves.csv`** yet. If we use it, it needs the usual dead-code
proof and a row there (its `requires` is empty: no tool has to free it).

## The VP routine (`0x9b4848`)

`RoundState` add-VP, `(this, amount, type)`: type 1 adds to the counter at
`+0x98` (VP Other), type 0 to `+0x80` (VP Permanent), clamped at
`0x7fffffff`. Then it calls every listener in a `std::list` of
`std::function` at `this+8`. An empty `std::function` goes to `0x9b4980`,
which is `std::__throw_bad_function_call` (a `bl` to a no-return
routine). His patch skips empty listeners.

Callers (every VP award, not only the debug menu):

| Call | From |
|---|---|
| `0x9d3fd8` (tail `b`) | VP reward, `Character/Reward_VP.cpp` (series completion, quest goals, WTT/TTC `vp:` strings) |
| `0xa316e8` | round hub (`VP Gained`, `Start VP`, `Is Bonus`) |
| `0xb882a4` | `EventMapScreen` |
| `0xa81aa8` | debug menu `SetupChampionshipCheats` (`Championships › Season › Round › Add VP`, analysis/debug-menu-entries.md) |
| `0x9b43e4` | ImGui inspector on the round state (`Add##VP`, `Show Earn Popup`): the window in his screenshot |

Open: which listener can be empty, and when. Normal play pays VP today
without crashing (b42 WTT test, #648), so the empty listener is probably
only there when the button is used from a screen that registered none
(inferred). Skipping an empty `std::function` is safe whatever the cause.

## The re-used-event VP problem

PhilouFox's explanation (event 960 "Hybrid Highway" sits in Season 1 R1,
Season 2 R5 and Season 4 R8 in `championships.bin`; the game takes the first
match, the newest season) and #648's reading (the event's `vp:` reward
string names one round, the newest) give the same symptom: the old round
shows the event completed with no VP. His lib doesn't change this. It
only lets players add the VP by hand through the debug inspector. #648
option A (lower the short rounds' tier thresholds in `championships.bin`)
still covers it with no build. Which of the two lookups actually decides
the round was not checked here.

## What we'd take (design, Tom to decide)

- **VP crash fix:** a 4-byte patch, new tool or a part of an existing one.
  Useful only if the VP add entry is reachable (it isn't in the limited
  menu, `trim`).
- **Music, cockpit sound, slipstream:** separate options, later. Each
  needs its own trace before it becomes a tool. The flags at `0xc09e40/88` and
  `+0x6e68` are only named by inference.
- **Economy:** in his data files (below). Nothing to take from the lib.

Decided (Tom, 2026-11-18):
- Tools that re-make PhilouFox's patches go in **`tools/mods/`**: an
  external mod, not the dev team's own work. `rr3_patch_sites.py` and
  `rr3_build.py` only import tools from `tools/` today, so the first such
  tool also teaches them `tools/mods/`. His lib itself, if kept, goes in
  `game/mods/philoufox/` (binaries stay in `game/`).
- Credit: every doc, tool and changelog entry from his work names him
  ("Based on PhilouFox's mod; re-made by Project Resurrection").
- Which features come first is open (see [The v15b lib](#the-v15b-lib-2026-11-18)).
- VP (Tom, 2026-11-18, #648): take the crash fix as
  `tools/mods/rr3_vp_listener.py` v1, together with `rr3_debug_menu.py`
  `trim` v10 (Championships › Season › Round › Add VP only in the limited
  menu), as a stopgap; the real fix of the re-used-event lookup stays in
  #648. Guide: `docs/add-vp.md`.

## His data files (`complet.zip`)

Received from Tom, 2026-11-16: 549 entries, `.depot/economy.bin`,
`.depot/crew.bin`, `data/{achievements,championships,jobs}.bin.nct`,
`data/events.dat.nct` and 536 car files `vehicles/data/*.bin.nct`. All are
RC4 like every `.nct` (`rr3_nct.py` decrypts the two `.depot` files too).
Each was compared with Tom's copy in `game/` (develified game data).

| File | What he changed | Economy? |
|---|---|---|
| car files (536) | **288 gold prices and 167 M$ prices halved**, rounded down (`price_gold`, `price_m`, `rr3_car_unlocks.py parse`; the M$ cars also have a second M$ value right after the four prices, halved too). R$ prices unchanged. **81 cars keep their gold price**, all with ids ≤ 208 (older cars; why is unknown). **51 sale end dates set to 0**: exactly the 51 sale-expired NASCAR/Supercars cars of #600's `dates` part. The 3 WRC reveal dates and every unlock requirement are unchanged | yes |
| car files (missing) | **139 i20 WRC, 572 Yaris WRC, 587 Puma Rally1 and 363 AMG GT-R Safety Car are not in his set**, so they keep EA's prices. These are his "3 rally cars that refuse to go down in price" | — |
| `jobs.bin` | **4,235 of 4,267 quest-task `GOLD:N` strings set to 0**, same length (`GOLD:10` → `GOLD:00`). Probably the gold cost to skip a quest task (the lib has `GAMETEXT_SKIP_QUEST_HEADING` and `…INSUFFICIENT_CURRENCY_TO_SKIP_QUEST`; not traced). Quest rewards (`MDOLLARS:…`, `…_REWARD_…`) unchanged. Plus 13 quest dates | yes (free skips, inferred) |
| `.depot/economy.bin` | **one byte**: file offset `0x104a2`, 1 → 2. That is `Economy+0x318`, the divisor `getConvertedUpgradeCost` applies to currency type 3 (see below). Every other byte is the same as develified (`game/depot/economy.bin`) | yes |
| `.depot/crew.bin` | 3 of 20 i32 lowered: #4 1,636 → 100, #9 44,388 → 100, #11 5,924 → 36 (develified `game/depot/crew.bin`). Meaning not traced (crew hire costs, inferred) | probably |
| `championships.bin` | every round's start set to 2026-11-01 00:00 UTC and its duration to 320,889,600 s (ends 2037-01-01): **all rounds open at once** for ten years. VP tiers unchanged | no (#648, #651) |
| `events.dat` | `SlipstreamingEnabled` added to every event rules string that didn't have it (about 31,000; about 19,000 already had it). This is the whole +630 KB. **Every reward amount unchanged** (gold, R$, M$ and VP sums equal) | no (slipstream) |
| `achievements.bin` | 5,262 bytes → 8 (an empty list) | no |

So slipstream in career comes from `events.dat`; the lib flag at
`0x144d1b4` is something else or a second switch (not traced).

### `economy.bin`: the upgrade cost divisor

`economy.bin` is read field by field by the Economy constructor (from about
`0xd0bf10`; version check at `0xd0f7f4`, `Economy::Economy(): Version
mismatch`), each value through `0x1375b70` (4 bytes) into a fixed member.
Around his byte:

| File offset | Develified | Read at | Member |
|---|---|---|---|
| `0x10486`–`0x10492` | 2.0f ×4 | `0xd0d700`–`0xd0d764` | `+0x24c`..`+0x258` (floats) |
| `0x10496` | 1 | `0xd0d770` | `+0x25c` (bool, `!= 0`) |
| `0x1049a` | 100000 | `0xd0d7a4` | `+0x310` |
| `0x1049e` | 3600 | `0xd0d7c0` | `+0x314` |
| **`0x104a2`** | **1** (his: 2) | `0xd0d7dc` | **`+0x318`** |
| `0x104a6` | 0 | `0xd0d7f8` | `+0x31c` |
| `0x104aa` | 75 | `0xd0d814` | `+0x320` |
| `0x104ae` | 0.05f | `0xd0d830` | `+0x324` (float: confirms the alignment) |

`Economy::getConvertedUpgradeCost(currency, cost)` (`0xd10aa0`, switch on
`currency` 0..5, table at `0x4cbca4`):
- **type 1:** `cost / [+0x314]` (3600), at least 1. Costs of 10 to 49 are
  then rounded to a multiple of 5.
- **type 2:** `cost` unchanged.
- **type 3:** `cost / [+0x318]` (`0xd10b60`).
- **other types:** an error (`Currency type not supported`).

So his change **halves every upgrade cost of currency type 3**. Which
currency that is wasn't traced. Type 2 is probably R$ (unchanged) and type
1 probably gold (an R$ cost / 3600). That would make type 3 M$ (inferred).
R$ upgrade costs themselves come from `vehicles/data/carupgrade.upgrades.nct`
(loaded at `0x10b107c`), which is **not in his set**. So in his files only
one currency's upgrade costs go down, not "R$, M$ and gold".

`crew.bin` is static data too, loaded at start-up by the same kind of
loader (`0xcf7fa4`, from `0x10b10ac` and `0x10b1f64`) right after
`carparts` and `carupgrade`.

## The v15b lib (2026-11-18)

Received from Tom, 2026-11-18: `lib.zip` with `lib/libRealRacing3.so` (md5
`89bf7bc79f3a735ea4250a8cd20d1947`, same size as develified) and
`gui_assets/2048x1536/hud/drag_race/sprites_0.rgb.pvr.z` (md5
`097afdb02f985cda50fab12fbc685d07`). Two READMEs came with it: his
technical one ("patch summary (v15b)") and a player-facing one ("what this
mod adds"). The older pack `rr3_mod_complet.zip` (its README lists a
`lib/libRealRacing3.so`, but the zip holds none) brings data files, a
different sprite sheet (md5 `63fe9441…`), the atlas, `camTweaks.dat` and
`joystick_config.txt`. Tom: the lib in `lib.zip` is the valid one.

Static reading only. Nothing in this section is tested in game.

### Base

`rr3_build.py patches`: build tag `PRR b55-stable`, every b55-stable PRR
patch present (WTT dates 2026-11-17). Byte compare with develified, minus
every range in `tables/lib-patch-sites.csv`: **51 ranges** remain, none
inside one of our sites. The 7 ranges of his first lib are all still there,
unchanged.

### What each change does

Addresses are virtual addresses. For `.text` and the first `PT_LOAD` they
equal file offsets; `.data` is at file offset −0x2000.

**Economy and menus**

| Address | Bytes (develified → v15b) | What it does | README check |
|---|---|---|---|
| `0x12fe35c` | `fcvtzs w2, s0` → `mov w2, #1` | In `0x12fe270`, the crew training cost (level → `DenominationQuantity`): the computed price is replaced by 1. Callers: the driver and principal training popups (`MotorsportCrew…TrainingConfirmationPopup.cpp`), the crew card, the crew ImGui inspector, **and `Car::GetTotalValue`** (`0xca41c0`, `0xca425c`, `CharCar.cpp:455`), which sums the training cost of every level of the car's crew. So a car's total value also counts each crew level as 1 | right ("1 gold"; the currency is whatever the cost's denomination is, not checked). Side effect on car value not mentioned |
| `0xeed05c` | `tbz w0,#0,0xeed160` → `nop` | My Garage (`GAMETEXT_SKIP_WAIT_TIME`, `MyGarageScreen`): the "car still in delivery" result of a virtual call (`+0x98`) is ignored | right |
| `0xeed0ac` | `cbz w8,0xeed254` → `b 0xeed254` | same function: the branch on the car's byte `+0x327` is always taken | right |
| `0xdcb340`, `0xdcb3a0` | `tbz w0,#0,0xdcb4f0` → `nop` | `EventsScreen.cpp` purchase flow (`CarPurchaseScreen`, `NewCarPurchasedScreen`): two "stop here" checks removed | right |
| `0xdcb3c0` | `cbz w8,0xdcb400` → `b 0xdcb400` | same, car byte `+0x327` again | right |
| `0xd6a10c` | `adrp…` (error log) → `mov w8,#48; b 0xd6a128` | `CarPurchaseScreen.cpp:1426`: when the server variable `Showcase_SaleLengthHrs` is **0 or missing**, use 48 h instead of logging "One-time sales are no longer supported…". A value set by the server still wins | partly: it's a default, not forced. Which value our CC sends is not known (`analysis/community-screen.md`) |
| `0xd6621c` | `tbz w20,#0,0xd66284` → `b 0xd66284` | car-purchase analytics event (`Referrer Menu`, `Credit Type`, …) never sent | right |
| `0x9b494c` | `cbz x0,0x9b4980` → `cbz x0,0x9b495c` | **unchanged from his first lib**: the add-VP routine skips an empty listener instead of `bad_function_call` (see [The VP routine](#the-vp-routine-0x9b4848)) | **wrong.** Both READMEs say "Reward already claimed! is skipped so the reward is granted". That string is used at `0x9b4a04`, in the next function (`0x9b4984`), which is **not changed** |
| `.data 0x1f89a1c` (file `0x1f87a1c`) | `1.0f` → `0.8f` | debug-menu sale creator default multiplier | not checked beyond the bytes |

**Audio**

| Address | Bytes | What it does | README check |
|---|---|---|---|
| `0x10af030` → `0x987700` | `bl 0x10a2738` → `b 0x987700` | unchanged from his first lib. The original picks 3 tracks; the cave copies a table of 9 string offsets to the stack, shuffles it (Fisher–Yates with the game's random routine `0x10a2738`, `w0 % (i+1)`), queues all 9 `audio/music/Ryan_Kurt_*.mp3` through the player's `vtable+0x30` (gain 1.0), returns to `0x10af0c4`. It uses `x22`/`x23`, which the host function saves and restores | right. Only `Ryan_Kurt_Connected.mp3` is named in the develified lib; whether the other 8 MP3s are on a phone was not checked |
| `0xc09e40`, `0xc09e88` | `ldrb w0/w9,[x9]` → `mov w0/w9, wzr` | the tweakable at `+0x11908` of the tweakables object is **`TWEAKABLE_LISTENER_DSP_ENABLED`** (named at `0x144004c`). Both readers now get 0, so `0xc09e4c` (`ListenerSettings.cpp`, called from `0xc0a4b4`, `0xc14564`, `0xc16abc`, `0x145e0e4`) skips the listener DSP | right (technical README). The player README doesn't list it. That it's the cockpit muffling is still inferred |
| `0x15a67dc` → cave `0x387b80` | `ldrb w22,[x21,#0x2a5]` → `b 0x387b80` | **not in either README's table.** In manual mode (`[x21+0x2a0] == 2`), the engine's "on load" flag comes from `[x21+0xbc] > 0.125` (inferred: throttle above 12.5 %) instead of byte `+0x2a5`. The flag feeds `0x15a7810`, `0xc18328` and a byte at `+0xf4` | this is probably the player README's **"correct engine sound in manual mode"** (inferred). The technical README still lists the "electric" F1 sound as a known issue |

**Slipstream**

| Address | Bytes | What it does | README check |
|---|---|---|---|
| `0x144d1b4` → `0x987900` | `strb wzr,[x8]` → `bl 0x987900` | unchanged from his first lib. `+0x6e68` is **`TWEAKABLE_CAR_SLIPSTREAMING_ALL_MODES`** (named at `0x14332b8`), now 1 by default | right. This confirms the first lib's guess |
| `0xc4dd4c` | — | **not changed in this lib** (`b.ne 0xc4ddf0` is still there) | **wrong:** both his READMEs list the NASCAR slipstream model for all races. It isn't in this lib |

**Manual gearbox**

| Address | Bytes | What it does | README check |
|---|---|---|---|
| `0xc29628`, `0xc29660` → `0x987a00` | `bl 0x115f71c` → `bl 0x987a00` | upshift (control `0x22`) and downshift (`0x23`): the wrapper reads the **held** state (`0x115f958`) and makes its own edge from the previous frame's state in `.bss 0x1fc7f00`/`0x1fc7f01` | right |
| `0xc295d0` → `0x987a3c` | `ldr x8,[x19,#0x450]` → `b 0x987a3c` | downshift allowed when the gear (`+0x2c`) > 0. In neutral or reverse, only when `|[[x19+0x288]+0x154]| < 500` | the README's "below 5 km/h" isn't shown: the unit of `+0x154` was not traced (if it's the README's own speed unit ×900/65536, 500 is about 6.9 km/h) |
| `0xc29370` → `0x387200` | `ldr x8,[x19,#0x450]` → `b 0x387200` | every frame: if controls `0x22` **and** `0x23` are both held (rising edge, `.bss 0x1fc7f08`), switch the tweakable at `+0x12100` between 2 (manual) and the saved value (`.bss 0x1fc7f10`), and write it to the transmission (`+0x2a0`, `+0x2a4` = 0) | right, but it's "upshift + downshift held together", whatever buttons are mapped to them. A + X only with his `joystick_config.txt`. That `+0x12100` is `TRANSMISSION_STANDARD_RACE_GEAR_SELECTION` is his claim, not checked |

**Tachometer HUD**

| Address | Bytes | What it does | README check |
|---|---|---|---|
| `0xf6f628` → `0x987b00` | `ldp x20,x19,…` → `b 0x987b00` | end of the `StandardHud` constructor (`0xf6ed90`, `car.hudplanes`, 11 callers) → cave that creates the widgets (`operator new` at `0x1e17b40`, `0xf63050`) and returns to `0xf6f62c` | right |
| `.rela.dyn`, 16 `R_AARCH64_RELATIVE` addends | vtable slots 3 and 10 | `EnduranceHud`, `ConeChallengeHud`, `HotLapsHud`, `EliminationHud`, `HunterHud`, `SpearASpudHud`, `SpeedRecordHudLayout` → stubs `0x387800`–`0x3878b8`; `StandardHud` → `0x3878c4` (slot 3) and `0x987cec` (slot 10) | right (classes read from the typeinfo names) |
| `0xf61874`, `0xf61890` | two constants of about 0.65 → `0.5f` | needle pivot | right |
| `0xf6191c`, `0xf61920`, `0xf61930`, `0xf61934` | `-120, 196, 76, 44` → `-180, 194, 14, 21.5` | needle angles | right (−180° start, +14°, +14 + 21.5 = 35.5°) |
| cave `0x387ba0` | new | reads a byte at `+0x10ce1` of a global (`[0x1f6d5d8]`; inferred: the metric option) → speed factor 900 (km/h) or 559 (mph), and the label `KM/H` or `MPH` (strings at `0x387ca4`) | **not in the technical README** (it says km/h only). Matches the player README's "follows the mph / km/h option" |

### Caves and memory he uses

| Range | Where | Notes |
|---|---|---|
| `0x387200`–`0x387cac` | padding between the end of `.rela.plt` (`0x3871e8`) and `.rodata` (`0x388000`), first `PT_LOAD` (R+X) | the technical README lists up to `0x387b78`; `0x387b80`–`0x387cac` (engine sound, unit, label, plane helpers) is missing from it |
| `0x987700`–`0x987fc0` | the `.eh_frame`/`.text` padding of his first lib | now almost full: free only `0x9876c4`–`0x987700` and `0x987fc0`–`0x988000` |
| `.bss` `0x1fc7e10`–`0x1fc7f90` | **past the end of the segment** (`p_vaddr + p_memsz` = `0x1fc7a99`), inside its last page | works only because the loader zero-fills the rest of the last page. Not part of the ELF's declared memory. The README lists `0x1fc7e00`–`0x1fc7f20`, but `0x1fc7f80`/`0x1fc7f88` are used too |

None of these is in `tables/lib-code-caves.csv`, and none overlaps a PRR
site or cave.

Risks seen in the code (static, inferred):
- The HUD widget is allocated again with `new` whenever the cached HUD key
  changes (`0x387bcc`); the old one is never freed. That's a small leak per
  race.
- His pack README says the speedometer "is extremely sensitive for screen
  resolution, any mismatch and game crash or corrupt HUD". The placement in
  the caves uses fixed constants.

### Which README is right

Neither matches this lib exactly:

| Claim | Technical (v15b) | Player | Lib |
|---|---|---|---|
| VP: "Reward already claimed" skipped | yes | yes | **no**: empty-listener crash fix |
| NASCAR slipstream model in all races | yes | (implied) | **not present** |
| Correct manual engine sound | no (known issue) | yes | **present** (`0x15a67dc`, inferred) |
| Speed unit follows mph/km/h | no (km/h) | yes | **present** (`0x387ba0`) |
| Listener DSP off | yes | no | present |
| Showcase 48 h | "forced" | "48 hours" | only when the server sends none |
| +5 % grip, more cars in the dealership, R$/M$ reward boosts | no | yes | **not in the lib**: data files (events.dat, car files), not part of this check |

So the player README describes a newer lib than the technical one, but both
carry the VP error. A corrected list is the tables above.

## Method

`rr3_build.py patches` on his lib (base and PRR patches), then a byte
compare with develified, minus every range in `tables/lib-patch-sites.csv`;
each remaining range disassembled (capstone) and named from the strings its
function references. Tools: scratch scripts, not kept.

Data files: each `.nct` decrypted with `rr3_nct.py` and compared with
`game/`: car files field by field (`rr3_car_unlocks.parse`), the others by
changed 32-bit words and by changed or added strings.

## v15j (2026-11-19)

PhilouFox's lib v15j (md5 `98cbedeb0a6e3ea177a08c7321f880a5`; an earlier
build of the same day, "BOUTON", md5 `d039797f…`, differs only at
`0xd66214`) is v15b plus:

| Address | What |
|---|---|
| `0xd66214` | `bic w20, w20, w8` → `nop`: the VIP offer after every paid car purchase (`docs/vip-always.md`, `tools/mods/rr3_vip_always.py`). `0xd6621c` (his v15b analytics skip) is develified again |
| `0xd9de84` → cave `0x387e44` | Settings › Display screen setup: also sets his new Transmission switch (widget `0x520aea0e`, `SWITCH_MANUAL_GEARBOX`) from the gear-selection tweakable (`+0x12100` == 2) and loads `/sdcard/Android/data/com.ea.games.r3_row/files/rr3gearbox.txt` once |
| `0xd9e298` → cave `0x387ebc` | the screen's button handler: a tap on that switch sets the tweakable to 2 or back to the saved value and writes `0`/`1` to the file |
| `0x387208`, `0x387cc0`..`0x387fa5` | his per-frame A+X cave now also applies a pending switch change to the player's transmission mid-race |

Plus `DisplayMenu.gui` (42,041 bytes): EA's file (40,984 bytes, md5
`ed4df075…`, from Tom's phone) with the HUD tab's rows moved up (labels
y −0.22/0.135 → −0.27/−0.03, switches −0.1/0.25 → −0.155/0.09) and a label
"Transmission" + the switch (Auto / Manual) added below. Nothing else.

The tweakable is copied into **every** car's transmission at race start
(`0x15a43ac`, AI included; analysis/manual-transmission.md), so his switch
may leave AI cars in one gear (inferred). Ours will set the player's car
only (Tom, 2026-11-19: Settings switch + drag-race paddles for touch, one
release).
