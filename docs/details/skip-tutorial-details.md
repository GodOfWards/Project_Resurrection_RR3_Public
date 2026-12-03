# Skip the tutorials: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../skip-tutorial.md](../skip-tutorial.md). Issue #429. Research:
[`analysis/tutorial.md`](../../analysis/tutorial.md).
Develified lib: md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`. Static analysis with
capstone on the develified lib (2026-11-07). Emulator check:
`tools/tests/rr3_skip_tutorial_test.py` (unicorn). Not tested in game.

## 1. The boot decision

The splash state machine (`0x13ce200`, `splash.cpp`) calls `0x13cead0`
once. For a new player it chooses between EA's skip and the onboarding:

| Address | Code | What |
|---|---|---|
| 0x13ceaf0 | `bl 0xcfead4` | game-mode check; no mode object in normal play → 0 |
| 0x13ceb0c | `ldr w9, [x8, #0x47c]` / `cbz` | tutorial state (Character + 4); not 0 → return 0 |
| 0x13ceb28..0x13ceb64 | `0xbd723c`, `0x1400a8c`, `[global+0x78]+0x18`, `0xbb13b0` | any set → return 0 |
| 0x13ceb70 | `bl 0xcfea60` (holder, 87) | game-mode feature 87 (on in normal play) |
| 0x13ceb78..0x13ceb80 | `adrp`/`ldr x8, [x8, #0x9e0]`/`ldrb w8, [x8]` | byte `0x1f9d6d5` (`.bss`, never written) |
| **0x13ceb84** | **`cbz w8, 0x13ceb9c`** | byte 0 → start the onboarding |
| 0x13ceb88 | `bl 0xa69ff4` | EA's skip |
| 0x13ceb8c | `mov w0, wzr` … `ret` | return 0: the splash goes on to the menu |
| 0x13ceb9c | `bl 0x13b5ec4` | start the first race (event 7629, Startup Race, Laguna Seca), return 1 |

## 2. EA's skip `0xa69ff4`

1. Return if the tutorial state is already 20.
2. `0x15340f4(char, 1)`: service/upgrade FTUE (tips 0, 7, 11, 66, telemetry).
3. If the garage (`0x152d9d4`) is empty (`0x153fe98` == 0) and car 114 is
   not owned (`0x153ecd0(garage, 114, 2)`): find its record
   (`0x153ecd0(garage, 114, 7)`, `0xc933a4` if needed), `0xc5c558(…, 114, 0)`,
   `0xcc5c30`, then add it with `0x153ed64(garage, car, 1, …, 1)`; then
   `0x1548004(global+0xa50, 0, 1)` and `0x152c2e0(char, 1)`.
4. `0x9a4d04`: the goal counters of quests 2, 19, 75 and **77 `F1Academy`
   (Road to Formula 1)** set to their goal counts (feature 40).
5. `0xc7ae50` CareerHelper::CompleteTutorial: time stamp at Character +
   0xe04, state 20 through the setter `0x152beec`, `0x1395ac4`, `0xc7aecc`.
6. **`0xa675a8`**: developer money: 5,000,000 (currency type 2), 5,000
   (type 1) and 5,000,000 (third type), source 3, through `0x152bdcc`.
7. Save request (`b 0x13a14b8`).

`0xa69ff4` has one caller (`0x13ceb88`). `0xa675a8` has two: `0xa6a124`
(here) and `0xa672ac` (a debug menu handler, `MainMenuCheatScreen`
slot 33), which keeps it.

## 3. The patch (v1)

| Address | Develified | Patched | Bytes |
|---|---|---|---|
| 0x13ceb84 | `cbz w8, 0x13ceb9c` | `nop` | `c8 00 00 34` → `1f 20 03 d5` |
| 0xa6a124 | `bl 0xa675a8` | `nop` | `21 f5 ff 97` → `1f 20 03 d5` |

With the first nop, a new player always goes on to `0x13ceb88` (the skip).
With the second, step 6 is gone; steps 1–5 and 7 run as EA wrote them.

The tool refuses a lib whose two words are neither all develified nor all
patched. `contents()`: `''` develified, `skip-tutorial` patched.

## 4. Emulator check

`tools/tests/rr3_skip_tutorial_test.py` runs the lib's own code for
`0x13cead0`, `0xa69ff4`, `0xc7ae50` and `0x152beec`. Every other call is a
logged stub with a fixed answer (GetCharacter, the garage, car lookups, the
boot checks, "no GUI"). It checks:

| Case | Result |
|---|---|
| new player, develified | `0x13b5ec4` called, returns 1, state 0 |
| new player, patched, empty garage | skip runs, state 20, car 114 looked up and added (`0x153ed64`), `0xa675a8` not called, `0x13b5ec4` not called, save request last, returns 0 |
| new player, patched, one car | as above, no car lookup or add |
| existing player (state 20 or 4), patched | only `0xcfead4` is called, state unchanged, returns 0 |
| `0xa69ff4` alone | develified calls `0xa675a8`, patched does not |

It does not check what the stubbed functions do in the real game (garage,
save, GUI), or the menu a skipped player lands on: only a test in game does.

## 5. Patch sites

`tables/lib-patch-sites.csv` rows `rr3_skip_tutorial.py` / `skip-tutorial`:
`0x13ceb84..0x13ceb88` and `0xa6a124..0xa6a128`. No overlap with other
tools; no code cave.

## 6. Open points (from the research)

- `0x9a4d04`'s quests 2, 19, 75, 77 (77 = Road to Formula 1): whether their
  rewards are lost.
- Starting R$ and gold of a new player (not checked).
- Tips other than service/upgrade may still show once each.
- The four unidentified boot checks (§1) could stop both paths in some
  cases; then the player gets the same as today.
