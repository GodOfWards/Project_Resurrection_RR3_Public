# Tutorials: how the game runs them and how to skip them (research, 2026-11-07, issue #429)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Tom (2026-11-06): "Need to find a way to just skip the tutorials, they're
pointless." Static research on the develified lib (md5 `0e8cc145...`,
Android, RR3 14.0.1). Nothing here is tested in game, and no emulator run
was made.

## Short answer

- **"Tutorial done" is one int in the player's save**:
  `Character::m_nTutorialCompletionState` (Character + 4; the Character
  object is at global + 0x478, so the field is at global + 0x47c).
  **20 = done**, 4 = "orientation" (the last onboarding step), 0 = new
  player. It is saved in the character save with the other `m_*` fields and
  is not a server value.
- The 14.0.1 first-start flow (update 2026-11-07, below): the **Startup
  Race** (event 7629, Laguna Seca), then the **Road to Formula 1** (quest 77
  `F1Academy`: three goals at Yas Marina in a lent F1 car), whose end
  completes the tutorial, then the Rookie Championship quests. The
  Rookie Championship onboarding
  (`RookieChampionship::RookieChampionshipManager`) has a choice
  between Road Collection (lent **Nissan Silvia S15**, car 114) and
  Motorsport (lent **Porsche 718 Cayman GT4 Clubsport**), the login screen
  (#348), and the "offboarding" popups. Seasons and the persistent career
  ("countless series") are locked until it ends. Tutorial bubble tips are
  tracked separately in a bit array (`m_TutorialTipDisplayState`).
- **EA left a complete auto-skip in the lib, switched off**. At first start
  (splash), for a new player, the game either starts the tutorial or, if a
  static byte is set, runs EA's own skip routine `0xa69ff4` and goes
  straight to the menu. That byte is in `.bss` and nothing in the lib writes
  it, so the skip never runs. The skip routine marks the tutorial done, gives
  the Silvia S15 if the garage is empty, and also calls a developer
  money grant (`0xa675a8`, 5,000,000 + 5,000 + 5,000,000 of three
  currencies) that must not reach players.
- **Recommendation: a lib patch tool**, two instructions, no cave: turn the
  branch on and remove the money call (spec below). Server and debug menu
  options are weaker (compared below).

## Where the state lives and who changes it

| Address | What |
|---|---|
| `0x10ab9a8` | GetCharacter(): returns the Character (global + 0x478). 745 callers |
| `0x152f240` | Character serializer (save and load; called from the save manager at `0x13a1744`, file `character` `.dat`). `m_nTutorialCompletionState` at `0x15301d0` is Character + 4; `tutorialTipCount` / `m_TutorialTipDisplayState` follow |
| `0x152beec` | SetTutorialCompletionState(char, n): if the Rookie manager is not active, calls `0x1384a94` on it; stores n at Character + 4; refreshes the GUI (`0xf1e35c`) |
| `0xc7ae50` | `CareerHelper::CompleteTutorial()` (`CareerHelper.cpp:234`): if state != 20, sets Character + 0xe04 to a time (`0xd20d54`), state = 20, then `0x1395ac4(obj, 0)`; always `0xc7aecc(char)` and a GUI refresh. `0xc7ae18` is the same with a log "completed without being in the 'orientation' state" when state != 4 |
| `0x13833cc` | RookieManager::IsActive(): enabled byte (+8) set, rookie state (+0xc) != 5 and tutorial state != 20. 169 callers (the onboarding gates) |
| `0x1384b38` | RookieManager finish: enabled = 0, tutorial state = 20, marks tutorial tips 0..145 as seen (except 8, 62, 63), rookie state = 5, saves, checks server variable `activate_rookie_crash_fix`, GUI calls, telemetry `Progression` / `CompleteTutorial` / `Tutorial Name` = `Rookie Championship` / `Is_Rookie` = `Yes` |
| `0x152c1c8` | Character::SetTutorialTipSeen(tip, on): bit in `m_TutorialTipDisplayState` (max 192 tips, "Tutorial tip %d does not fit") |
| `0x13a14b8` | save request (sets the dirty flag of the save manager, global `0x1f6d818`) |

Writers of the state (`0x152beec` callers):

| Call site | Value | Context |
|---|---|---|
| `0xdb8284` | 4 if state <= 3 | IntroScreen (onboarding reaches "orientation") |
| `0xc7ae88` | 20 | CompleteTutorial |
| `0x1383374`, `0x1384b6c`, `0x13860cc` | 20 | Rookie manager (finish paths; `0x13860cc` when its own step reaches 5) |
| `0xe05a80`, `0xe568e4` | 0 | `MainMenuPAXDemo` / `MainMenuPromotional` (demo menus) |

Readers that compare with 20 (right after GetCharacter): `0x9a4df8`,
`0x9a4e8c`, `0x9a4f14` (feature gates: "tutorial done, or N races of the
tutorial series done"), `0xa58864`, `0xea0ef0`, `0xea1b60`, `0xf9f744`,
`0x13833ec`, `0x13cf0ac`, `0x1409f80`, `0x1492aa8`; `0xf9f5d0` (state <= 19,
`Quests::TutorialQuestManager`). Others read global + 0x47c directly
(`0xa679b8`, `0xa6a020`, `0x10ac118`, `0x13ceb0c`). Not all readers were
followed.

The tutorial series is looked up by name at `0x9a485c`: `F1Academy` if
it exists in the career data, else `RacingSchoolBasicsClassic`.

### Who calls CompleteTutorial

20 call sites. Most are EA's demo and kiosk modes setting up a
"post-tutorial" player: `AutomatedSoakDemo`, `ESportsControlCentre`,
`MachineLearningEnvironment`, `ManufacturerDemo`, `McLarenShadowProjectDemo`,
`AndroidTvDemo`, `AppleRetailDemo`, both AppleTv party demos,
`CommunityPromoDemo`, the eSports demos, `PAXDemo`, and the PAX/Promotional
main menus. The others: the debug menu (`0xa679f4`, `0xa6a120`),
`GarageOverviewScreen` (`0x13b5dc0`, when state != 20 under a condition not
read), a loader that reads `/timeEvent.bin` (`0x1401df8`) and `SettingsMenu`
(`0x1516aa8`). A cloud profile restore (`GAMETEXT_PROFILE_RESTORE`,
`0xcce2a0`/`0xcce2a8`) calls the Rookie finish paths instead.

## The boot decision (splash)

`0x13ce200` is the splash state machine (`splash.cpp`, bound to
`ServerVariableService`'s sync callback). One step calls `0x13cead0`,
which decides whether the first tutorial runs:

```
13cead0  if feature_check(mode holder) (0xcfead4)   -> return 1
13ceb08  if tutorial state (global+0x47c) != 0       -> return 0   (not a new player)
13ceb24  if 0xbd723c() / 0x1400a8c(...) / [global+0x78]+0x18 / 0xbb13b0()  -> return 0
13ceb68  if !feature_on(mode holder, 87)             -> return 0
13ceb78  w8 = byte [GOT 0x1f799e0] = 0x1f9d6d5 (.bss)
13ceb84  cbz w8, 0x13ceb9c        ; c8 00 00 34
13ceb88  bl  0xa69ff4             ; EA's auto-skip
13ceb8c  return 0
13ceb9c  0x13b5ec4(global)        ; start the onboarding
         return 1
```

The caller (`0x13ce760`) moves the splash on to the next step when the
result is 0. `0x13b5ec4` is also called at `0x10ac130` (only when the state
is 0) and `0x13a54e8` (after a reset); it was not read further, but every
path to it is "new player".

- The byte `0x1f9d6d5` is in `.bss` (zero at load). Its only reference is
  the GOT entry `0x1f799e0`, read once at `0x13ceb7c`; no code writes it
  (no GOT write, no direct `adrp` access found). So **the skip branch is dead
  in this build**: a new player always gets the tutorial.
- Feature bit 87 is on in normal play (game-mode feature set: all 90 bits on
  except 1, 3, 39, 41, 45..48, 65, 67, 68, 80, 88; see
  [leaderboard-username.md](leaderboard-username.md), "Bit 30"). `0xcfead4`
  asks the mode object, and normal play has none. The other four checks
  (`0xbd723c` = byte `0x1f984ec`, `0xbb13b0` = int via GOT `0x1f6fb90`,
  `0x1400a8c`, `[global+0x78]+0x18`) were not identified.

## EA's auto-skip `0xa69ff4`

```
if state (global+0x47c) == 20: return
SkipServiceUpgradeFTUE(char, 1)               ; 0x15340f4: tips 0, 7, 11, 66 (+ 0x153b2bc, not read)
if garage car count (0x153fe98) == 0:
    if car 114 not owned (0x153ecd0 with flags 2, then 7):
        add car 114 to the garage (0x153ed64 ..., 1, ..., 1)   ; Nissan Silvia S15
    0x1548004(global+0xa50, 0, 1); 0x152c2e0(char, 1)          ; not read
0x9a4d04()                                     ; tutorial quests 2, 19, 75, 77 done, below
CompleteTutorial()                             ; 0xc7ae50, state = 20
0xa675a8()                                     ; DEVELOPER MONEY
save request
```

- `0x9a4d04`: when feature bit 40 is on (it is in normal play), takes four
  **quests** (`jobs.bin`, list at GOT `0x1f6d720`, looked up by id with
  `0xf94e00`) and sets each one's goal counter (+0x358) to its goal count
  (`0xf8f214`): 2 `RacingSchoolBasicsClassic`, 19 `NASCAR_Academy`,
  75 `RacingSchoolBasicsLotus`, **77 `F1Academy`** (the Road to Formula 1).
  (Corrected 2026-11-07: the first version of this note read these ids as
  career series.)
- `0xa675a8` (also called by a debug menu entry, `MainMenuCheatScreen`
  slot 33): credits 5,000,000 (type 2), 5,000 (type 1) and 5,000,000 (third
  type, not read) through `0x152bdcc` with source 3, then more calls
  (`0xd20d54`..`0xd11048`, `0xcab28c`) not read. This is a test grant.
- `0xa69ff4` has one caller (`0x13ceb88`). It is in the debug menu code range
  (`analysis/debug-menu.md`) but is not a menu entry.

## The debug menu entries

`MainMenuCheatScreen::SetupTutorialCheats` (`0xa77c18`; `rr3_debug_menu.py` part
`trim` makes its call at `0xe27858` a nop, see
[docs/details/ai-difficulty-details.md](../docs/details/ai-difficulty-details.md))
adds five buttons; handlers are `std::function` lambdas `$_55`..`$_60`
(operator() at vtable + 0x30):

| Label | Handler | Does |
|---|---|---|
| `Career\|Tutorial\|Skip Tutorial` | `0xa81d20` → `0xa679a0` | if state != 20: SkipServiceUpgradeFTUE, `0x9a4d04`, GUI refresh, save, CompleteTutorial, refresh EventMapScreen. **No car, no money** |
| `Career\|Tutorial\|Skip Persistent Content FTUE` | `0xa81d90` → `0x153aee0` | tips 119, 120, 121, 133 |
| `Career\|Tutorial\|Skip Seasons FTUE` | `0xa81e0c` → `0x153ae4c` | tips 107..110, 112..115, 117 |
| `Career\|Tutorial\|Reset FTUE` | `0xa81e88` → `0x152b34c` ... | not read |
| `Career\|Tutorial\|Skip Servicing + Upgrades FTUE` | `0xa81f38` → `0x15340f4(char, 1)` | tips 0, 7, 11, 66 + telemetry; then `0x153b2bc` (not read) |

The debug menu only opens from the main menu, which a new player reaches
after the first onboarding race, so it cannot skip the first race.

## What the tutorial gives

From game text (`game/text/decrypted`), not traced in code:

- A lent car for the onboarding quest: Silvia S15 (Road) or Porsche 718
  Cayman GT4 Clubsport (Motorsport), kept if the player finishes that event
  ("Complete the Track Day - Rookie Induction ... to earn the Nissan Silvia
  S15").
- The Rookie Induction series rewards: BMW 1 Series M Coupe (Road) or
  Mercedes-AMG C63 DTM (Motorsport). These are normal career events and stay
  playable after a skip ("Complete the rest of Rookie Championship for more
  cars").
- `m_IsOnboardingTTCGoldRewarded` (Rookie manager save field): some gold
  for an onboarding Time Trial; amount not found.
- Unlocks: Seasons ("You've unlocked Seasons") and the persistent career
  are locked until the Rookie Championship onboarding ends.

## Options

| | How | For | Against |
|---|---|---|---|
| **(a) lib patch** | Turn on EA's dead skip branch and drop the money call | EA's own flow: runs at first start before any race, gives a car, goes to the menu; 2 words, no cave; patch sites free | Not the Rookie finish path, so most tutorial tips stay unseen (callouts may still appear), rookie state is not 5. Untested |
| (a2) lib patch, Rookie finish | As (a), plus call `0x1384b38` (needs a small cave) | Same end state as a profile restore: all tips seen, rookie state 5 | Calls GUI code at splash time (`activate_rookie_crash_fix` hints at crashes there). More to test |
| (b) server | No server value controls the state. The only server route is a cloud profile restore (`0xcce2a0`), i.e. handing the player a save | - | Gives the player a premade save: off-limits (CLAUDE.md) and heavy |
| (c) debug menu | Keep `Career\|Tutorial\|Skip Tutorial` in the limited menu (`trim`) | No new code | First race still runs; no car; the entry list is public-facing |
| (d) data | Remove the onboarding from career data | - | The flow is in code, gated by the save state; data changes would not stop it |

## Recommendation and spec draft (for a Patch session, after Tom approves)

New tool `tools/rr3_skip_tutorial.py`, v1:

| Address | Develified | New | Why |
|---|---|---|---|
| `0x13ceb84` | `c8 00 00 34` `cbz w8, 0x13ceb9c` | `1f 20 03 d5` `nop` | always take EA's skip for a new player |
| `0xa6a124` | `21 f5 ff 97` `bl 0xa675a8` | `1f 20 03 d5` `nop` | no developer money |

`rr3_patch_sites.py find` on `0x13ceaf0..0x13cebb0`, `0xa69ff4..0xa6a148`,
`0xa675a8..0xa67868`, `0x1384b38..0x1384e00`: all free.

Expected effect: a new player (state 0, no save) goes from the splash to
the main menu, with the Silvia S15, state 20, Seasons and career unlocked as
after the onboarding. An existing player (state != 0) is not affected: the
decision returns before the patched branch.

## Risks and open questions

1. **Untested**: the whole `0xa69ff4` path has probably never run in a
   release build. Test on a fresh install (no save) and on an existing save.
2. Starting money: does a new player have R$ and gold, and is the Silvia
   enough to enter the first career events? Not checked.
3. `0x9a4d04` marks quests 2, 19, 75, 77 done (counter only): are their
   rewards lost? Quest 77 is the Road to Formula 1 (below); 2, 19, 75 are
   older academies (`CareerDeprecated`).
4. Tips (**seen in game 2026-11-07: popups show; Tom: fine, UI only, no
   fix**): only the service/upgrade tips (0, 7, 11, 66, and whatever
   `0x153b2bc` sets) are marked seen; other callouts
   (`GAMETEXT_*_TUTORIAL_CALLOUT`, Seasons and persistent content FTUEs) may
   still show once each. (a2) or adding the Seasons/persistent tips would
   cover them.
5. Rookie manager state stays as for a new player (state not 5, enabled byte
   set); every `IsActive` gate (169 callers) still returns false because the
   tutorial state is 20. Rookie screens that read the rookie state directly
   were not checked.
6. Lost rewards: the lent car's "keep it" quest, the onboarding TTC gold,
   and job feat `JobFeats_COMPLETE_TUTORIAL` (`0xd225e0`, feat table) may never
   be earned. Achievements were not traced.
7. Telemetry (`Progression` events) goes to EA's analytics, unaffected by us.
8. The PRR username popup (leaderboard) and the PRR secret (first server
   contact) don't depend on the tutorial. The onboarding login screen (#348,
   `RookieChampionship::SocialLoginScreen`) is skipped with the rest.
9. OMP: `GAMETEXT_OMP_INVITE_ERROR_IN_TUTORIAL` exists; with state 20 the
   player is never "in tutorial". Not traced further.
10. The four unidentified boot checks (`0xbd723c`, `0x1400a8c`,
    `[global+0x78]+0x18`, `0xbb13b0`) could stop both the tutorial and the
    skip in some cases (then nothing changes from today).

## Update 2026-11-07: the Road to Formula 1 (three F1 tasks)

Tom: on a fresh install the game makes you do "three F1 tasks" before the
career; skip that too. Static, develified lib; not tested in game.

**What it is.** Quest 77 `F1Academy` in `jobs.bin` (`rr3_quests.py list
--all`: `Career` type), shown as **Road to Formula 1** (`GAMETEXT_F1ACADEMY_*`):
one stage, three goals at Yas Marina (series 622, events 38524..38526) in a
lent Formula 1 Debut Car: complete a lap, finish an Autocross, place top
three in a Cup race. "Complete the Road to Formula 1 to unlock Motorsports
Career and Road Collection" (the Rookie quests 173
`QuestRookieRoadCollection` and 174 `QuestRookieMotorsports`).

**The first-start order** (new player, develified):

1. `0x13cead0` → `0x13b5ec4`: the first race, game mode 14, event id from
   GOT `0x1f79838` = `.rodata` `0x4cbb78` = **7629, Startup Race (Laguna
   Seca)**.
2. IntroScreen sets the state to 4 ("orientation", `0xdb8284`).
3. The Road to Formula 1. Its manager is `Quests::TutorialQuestManager`
   (vtable `0x1ea1900`; slot 12 `0xf9f56c` acts only for quest id 77). When
   it completes, slot 6 `0xf9f5ac` calls `0xc7ae18` (CompleteTutorial, which
   logs if the state is not 4) when the state is <= 19: **state 20**.
4. Then the Rookie Championship quests (Road / Motorsport choice).

**Gates.** `0x9a47a0` = "is quest id 77". `0x9a485c` returns the tutorial
quest (`F1Academy`, else `RacingSchoolBasicsClassic`). The gates
`0x9a4dd8`, `0x9a4e74`, `0x9a4efc` return true when the state is 20, and
otherwise compare that quest's goal counter (`0xf87704` = +0x358) with a
threshold (`0x9a4e74`/`0x9a4efc` are called from `0xf3c0b8`/`0xf3c2d4` and
`0x14c07c0..0x14c07f4`).

**What `skip-tutorial` v1 already does about it.** v1 runs EA's skip
`0xa69ff4` at step 1 instead of the Startup Race. That routine:

- sets quest 77's goal counter to its goal count (`0x9a4d04` → `0xf8f214`;
  feature 40 is on in normal play);
- sets the state to 20 (CompleteTutorial), so every gate above is open
  without looking at the quest, the Rookie manager is inactive
  (`0x13833cc` reads 20), and `TutorialQuestManager`'s completion code never
  runs (it only acts below 20).

So, read statically, **v1 already skips the Road to Formula 1** together
with the Startup Race. No v2 is needed for it. What a fresh install showed so
far was the develified game; no build carries `skip-tutorial` yet.

Open (in-game test, #259):

- whether the Road to Formula 1 card still shows as an optional quest (a
  counter at the goal count should read as complete; not traced to the
  screen);
- whether the lent F1 car or the quest's own reward is missing afterwards
  (the counter is set without the race rewards). **In game 2026-11-07
  (Tom, fresh install with `skip-tutorial` v1):** no Road to Formula 1, and
  the F1 car **is** in the garage next to the Silvia S15, and it is
  **owned**, not a loan (Tom, 2026-11-08). EA's skip only adds car 114, so
  the F1 car comes from elsewhere (not traced);
- whether `0xf8f214`'s count is all three goals (it reads the list of
  `[quest+0x2d8]`; for a one-stage quest that should be the stage's goals).

