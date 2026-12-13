# Debug menu: every entry (develified lib)

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Develified `libRealRacing3.so` (BuildID 2de55b89018a3c996c8ef863db591296),
2026-11-10. Static analysis and emulation only; not checked in game. How the
menu works: [debug-menu.md](debug-menu.md); summary for players:
[docs/debug-menu.md](../docs/debug-menu.md).

## How this list was made

- **Static entries (317, `#` column).** `tools/rr3_debug_menu_entries.py LIB
  --runtime` runs the label initializer `_INIT_48` (`0xe19598`) in unicorn and
  reads the labels (`0x1f9d6d8`) and handlers (`0x1e78b70`). Index = handler
  table index. On the develified lib every one is shown.
- **Run-time entries (`rt` column, setup function address).** The menu builder
  (`0xe27700`) calls `0xe1d8bc` (static entries), then 22 setup functions
  (`0xe27830`..`0xe278f8`). Each was run in unicorn with AddCheat
  (`0xe266d8`) and the add-with-refresh helper (`0xe2f9f8`) hooked to log
  their labels; game data is empty in the emulator. Functions that loop
  over game data (wallets, cars, quests, series, products, ad placements)
  build one entry per item at run time: those are written as templates
  (`[0]`, `[wallet]`, ...) since the lib has no fixed list. Functions that
  stopped early in the emulator (`0xe2795c`, `0xe28974`, `0xe28ecc`,
  `0xa7786c`, `0xe29260`, `0xe2bb94`, `0xbbf494`, the Draper part of
  `0xe2d26c`) are filled from the strings their code references, so their
  nesting is **inferred**.
- `X / Y` in one row = several sibling entries.
- The menu also has: the skill **slider** (widget id 999, `0xe274f8`) at the
  top, and the **CLEAR MACRO / SAVE MACRO / RUN MACRO** buttons
  (`0xe2f70c`; RUN MACRO replays entries from `cheat_macro.bin`).
- Order: categories in the order they first appear in the label table, then
  run-time-only categories. The game sorts or groups as it adds them; the
  on-screen order was not checked.
- Labels ending in `: ` get a value appended by the refresh (`0xe32728`),
  when the refresh has a case for them: 59 and 61 (Car) have none and
  show a bare `: ` (analysis/debug-menu.md, "Button text size").

Totals: 317 static entries under 47 top-level labels (`Debug Race
Selector: ` and `Be Rich` are top-level buttons, not categories), plus 98
run-time rows (many expand to one entry per item) adding 3 categories
(`Car Market By Version`, `Daily Rewards`, `Web Browser`).


## Debug Race Selector: 

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 0 | `Debug Race Selector: ` | `0x0a685c4` |  |

## Firebase

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 1 | `Firebase › RemoteConfigValues › LevelGating` | `0x0a6d1dc` |  |
| 2 | `Firebase › RemoteConfigValues › MTXTile` | `0x0a6d9e0` |  |
| 3 | `Firebase › RemoteConfigValues › AdFeature` | `0x0a6d508` |  |
| 4 | `Firebase › RemoteConfigValues › Rookie Championship` | `0x0a6d744` |  |

## RookieChampionship

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 5 | `RookieChampionship › LoadLoginScreen` | `0x0a780a4` |  |
| 6 | `RookieChampionship › LoadRestoreSaveScreen` | `0x0a780b4` |  |
| 7 | `RookieChampionship › Enable` | `0x0a7818c` |  |
| 8 | `RookieChampionship › Disable` | `0x0a781a0` |  |
| 9 | `RookieChampionship › LoadHUB` | `0x0a781b4` |  |
| 10 | `RookieChampionship › Set Offboarding` | `0x0a781c8` |  |
| 11 | `RookieChampionship › Unlock Cards › Enable` | `0x0a783ac` |  |
| 12 | `RookieChampionship › Unlock Cards › Disable` | `0x0a783e4` |  |
| 13 | `RookieChampionship › Skip ` | `0x0a7841c` |  |

## Be Rich

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 14 | `Be Rich` | `0x0a672ec` |  |

## Character

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 15 | `Character › Unlock + Own Everything` | `0x0a67184` |  |
| 16 | `Character › Own All Cars` | `0x0a672f0` |  |
| 17 | `Character › Unlock Everything` | `0x0a67468` |  |
| 18 | `Character › Lock All Streams` | `0x0a67a5c` |  |
| 19 | `Character › Unlock Next Series` | `0x0a67d20` |  |
| 20 | `Character › Unlock All Tracks` | `0x0a672c8` |  |
| 21 | `Character › Give XP ` | `0x0e3be14` |  |
| 22 | `Character › Give driver levels ` | `0x0a6e2cc` |  |
| 23 | `Character › Almost level ` | `0x0a6e404` |  |
| 24 | `Character › Spend Money & Wrenches` | `0x0a68530` |  |
| 25 | `Character › Give money: ` | `0x0e3c5f8` |  |
| 26 | `Character › Give gold: ` | `0x0a6e460` |  |
| 27 | `Character › Clear money & gold` | `0x0a6786c` |  |
| 28 | `Character › Save game` | `0x0a67880` |  |
| 29 | `Character › Clear local save` | `0x0a67894` |  |
| 30 | `Character › Graceful Resume` | `0x0a678e0` |  |
| 31 | `Character › Gradual Resume` | `0x0a678fc` |  |
| 32 | `Character › Simulate failed VIP purchase` | `0x0a754d4` |  |
| 33 | `Character › Toggle Mtx Purchase Made` | `0x0a67918` |  |
| 34 | `Character › Validate user data` | `0x0a67948` |  |
| 35 | `Character › Check for update` | `0x0a67964` |  |
| 36 | `Character › View Server Popups` | `0x0a67980` |  |
| 37 | `Character › Export Save Size Breakdown` | `0x0a67890` |  |
| 38 | `Character › Early Access › Reset` | `0x0a78068` |  |
| 39 | `Character › Early Access › Enable` | `0x0a78078` |  |
| 40 | `Character › Early Access › Disable` | `0x0a78090` |  |
| rt | `Character › Early Access › Streams: [0] (id : [1]) › Unlock Tier / Set Progress` | `0xe2795c` | one per Early Access stream |
| rt | `Character › Wallet › [wallet] › Earn Capped / Earn Bonus / Spend / Reset Daily Earn / Use M$ popup` | `0xa76e38` | one submenu per wallet (currency) |
| rt | `Character › Wallet › Clear All` | `0xa76e38` |  |
| rt | `Character › Clear purchased packs` | `0xe2d3b8` |  |

## Career

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 41 | `Career › Reload event data` | `0x0a70ba4` |  |
| 42 | `Career › Win all events` | `0x0a69ca0` |  |
| 43 | `Career › Win tapped event` | `0x0a69ef4` |  |
| 44 | `Career › Tutorial › Placeholder` | `0x0e3d730` |  |
| 45 | `Career › Bypass Locked Series` | `0x0a67fcc` |  |
| 46 | `Career › Reset Whats New Intro` | `0x0a704ac` |  |
| rt | `Career › Super Group: [0] › [1] › [2] (id [3]) [4] › Unlock / Make Visible / View / Set Active / Unlock Tier / Set Progress` | `0xe2795c` | one submenu per stream group (Main, Bonus, Quest; tags EXCL., MOTSPT); actions per group |
| rt | `Career › Tutorial › Skip Tutorial` | `0xa77c18` |  |
| rt | `Career › Tutorial › Skip Persistent Content FTUE` | `0xa77c18` |  |
| rt | `Career › Tutorial › Skip Seasons FTUE` | `0xa77c18` |  |
| rt | `Career › Tutorial › Reset FTUE` | `0xa77c18` |  |
| rt | `Career › Tutorial › Skip Servicing + Upgrades FTUE` | `0xa77c18` |  |
| rt | `Career › Last Seen Whats New Version : [0]` | `0xa77c18` |  |
| rt | `Career › Show Events Completed` | `0xe2d3b8` |  |
| rt | `Career › Force new series names` | `0xe2d3b8` |  |

## Car Market

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 47 | `Car Market › New This Update › View All` | `0x0a6a61c` |  |
| rt | `Car Market › [1] › [2] [3]` | `0xe28974` | one per car, per Car Market group |
| rt | `Car Market › New This Update › [1] [2] [3]` | `0xe28974` | one per new car |

## Quests

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 48 | `Quests › Reload jobs data` | `0x0a70d08` |  |
| rt | `Quests › [0] › [1] › ...` | `0xe2bb94 (via 0xe312b0)` | one per quest; actions not traced |

## Metagame Debugging

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 49 | `Metagame Debugging › Reload jobs data` | `0x0a70d08` |  |
| rt | `Metagame Debugging › Enable / Disable Debugging Mode` | `0xe29ff8` | label shows the action |
| rt | `Metagame Debugging › Enable / Disable Progression` | `0xe29ff8` |  |
| rt | `Metagame Debugging › Enable / Disable Servicing` | `0xe29ff8` |  |
| rt | `Metagame Debugging › Enable / Disable Skill Calculation` | `0xe29ff8` |  |
| rt | `Metagame Debugging › Auto Car Upgrade (Quest): [0]` | `0xe29ff8` | ON/OFF |
| rt | `Metagame Debugging › Show / Hide CCMember And Event Ids` | `0xe29ff8` |  |
| rt | `Metagame Debugging › Brake Assist Skill Override: [0]` | `0xe29ff8` | ON/OFF |
| rt | `Metagame Debugging › Print All Car Upgrades` | `0xe29ff8` |  |
| rt | `Metagame Debugging › Balance Pass › [0]` | `0xe2ae9c` | DISABLED or the balance pass entries |
| rt | `Metagame Debugging › Balance Pass › Clear All` | `0xe2ae9c` |  |

## AI

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 50 | `AI › Placeholder` | `0x0e3d730` |  |
| rt | `AI › AI Skill: [0] ⏎  Toggle to [1]` | `0xe29260` | global skill override (ai-difficulty.md) |
| rt | `AI › Current Skill [0]⏎ in [1]` | `0xe29260` | series skill +10 |
| rt | `AI › Set skill ([0])⏎ for [1]` | `0xe29260` | series skill = slider |
| rt | `AI › Show Skill in Name (now [0])` | `0xe29260` | ON/OFF |
| rt | `AI › Show Stats in Name (now [0])` | `0xe29260` | ON/OFF |
| rt | `AI › Target Result in Name (now [0])` | `0xe29260` | ON/OFF |
| rt | `AI › Amalgamate` | `0xe29260` | EA build-server tool; does nothing on a phone (see below) |

### AI › Amalgamate (static analysis, 2026-11-13)

Not checked in game. Label `AI|Amalgamate` (prefix `0x7c4941` = `AI|` at
`0xe2928c`, name `0x3f6923`), added unconditionally by SetupAiCheats at
`0xe29f48` (AddCheat `0xe266d8`). Its std::function is
`SetupAiCheats()::$_45` (vtable `0x1e7b900`, operator() `0xe44094`), which
calls `0xa6cae4` with the menu, a tail jump to `0xbd78dc`.

What `0xbd78dc` does: it belongs to EA's AI lap-time simulation code (the
same area has `AiGeneticOptimizer`, `ai_simulation[%s].log`,
`Warning: %s skidded %f metres ...`). For every entry of the list at
`0x1f9b680`+0xf8 (tracks, inferred; getter `0xc5c514`) it:
1. builds the path `<dir><track>.aitimes.json` and reads it line by line
   (`0xbd7b90` -> `0xbdc320`);
2. for every car in `0x1fb5590`+0x28, once per car, `fopen(..., "r")`s
   `<dir><car>-<...>_times_<track>.txt` or `<dir><car>_times_<track>.txt`
   and reads AI lap times with `fscanf` (`0xbd7db0`);
3. merges them into one JSON text per track (`0xbd8ae4`) and writes it to
   an fstream built for `<dir><track>.aitimes.json` (`0xbd9344`).

`<dir>` is the pointer at `0x1f81628` = `"../../../../hudson/ai_times/"`,
a relative path into EA's Hudson build server. So "Amalgamate" = merge the
per-car AI lap-time files from simulation runs into one `.aitimes.json`
per track, a tool for EA's build machines.

On a phone: an Android app's working directory is `/`, so the path is
`/hudson/ai_times/...`, which does not exist: every `fopen` returns NULL
and is skipped. `0xbdc320` builds the `.aitimes.json` path but no open
call follows it in the code, so the read finds nothing and the write
fails without effect. Everything it builds is local (`sp+0x50`) and freed
at the end. It touches no save, no settings file, no AI skill value
(`0x1f815f0`, series skill map) and no network.

- **Safe to tap:** yes, inferred. Cost: one failed `fopen` per car per
  track, so a short pause at most. No save risk, no online needed.
- **In our limited menu:** yes. Every `trim` version (v1-v9) keeps all
  labels starting with `AI|`, so the button shows in the limited menu.
- **Useful to us:** no. It needs EA's simulation output files, which we
  don't have, and it changes nothing in game. It doesn't touch AI
  balancing. Hiding it would need a new `trim` version (the filter keeps
  the `AI|` prefix whole); it's harmless, so that can wait for another
  trim change.
- In-game check (optional, only if wanted): back up the save, open the
  limited menu, AI › Amalgamate, then race once: no change to the AI
  Skill / Current Skill labels, no crash, the save loads as before.

## LTS

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 51 | `LTS › Default Schedule` | `0x0a66e30` |  |
| 52 | `LTS › Reload Ui Descriptions` | `0x0a66e40` |  |
| rt | `LTS › Community › [id] - [start date]⏎ [?] › <actions>` | `0xe2ea74` | one row per LTS series |
| rt | `LTS › Community › Disable Rewards Sync: [N]` | `0xe2ea74` |  |
| rt | `LTS › Community › Disable Counter Sync: [N]` | `0xe2ea74` |  |
| rt | `LTS › Community › Download ALL` | `0xe2ea74` |  |

## Time Trials

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 53 | `Time Trials › EnableLiveDON` | `0x0a707fc` |  |
| 54 | `Time Trials › Force Version Reset` | `0x0a711a4` |  |
| 55 | `Time Trials › Force Season Reset` | `0x0a71278` |  |
| 56 | `Time Trials › Clear Formula E Signup` | `0x0a713a4` |  |
| rt | `Time Trials › Spectating › Allow Ghost Spectating` | `0xe2d3b8` |  |
| rt | `Time Trials › Spectating › Ghost Spectating intro banim` | `0xe2d3b8` |  |
| rt | `Time Trials › Spectating › Allow Full Customisations` | `0xe2d3b8` |  |
| rt | `Time Trials › Time Penalty › Allow Time Penalty` | `0xe2d3b8` |  |
| rt | `Time Trials › Time Penalty › Force Time Penalty everywhere` | `0xe2d3b8` |  |
| rt | `Time Trials › WTT › [id] - [start date]⏎ [?] › <actions>` | `0xe2ea74` | one row per WTT series; actions below |
| rt | `Time Trials › TTC › [id] - [start date]⏎ [?] › <actions>` | `0xe2ea74` | one row per TTC series |

## Championships

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 57 | `Championships › Placeholder` | `0x0e3d730` |  |
| rt | `Championships › Season [0] › Round [1] › Current VP` | `0xa7786c` | info row |
| rt | `Championships › Season [0] › Round [1] › Add VP` | `0xa7786c` |  |
| rt | `Championships › [0] › [1]` | `0xe2bb94` | one per championship, groups Career / Other |

## Car

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 58 | `Car › ALL ONE CAR` | `0x0a67fe0` |  |
| 59 | `Car › RANDOM OPPONENT CARS: ` | `0x0a68004` |  |
| 60 | `Car › ALL HIGH LOD` | `0x0a68028` |  |
| 61 | `Car › Load all LODs: ` | `0x0a6804c` |  |
| 62 | `Car › Upgrade all cars` | `0x0a69a38` |  |
| 63 | `Car › Set Upgrade %⏎ LEGACY` | `0x0a69b60` |  |
| 64 | `Car › Damage Car` | `0x0a6a298` |  |
| 65 | `Car › Degrade Car` | `0x0a6a31c` |  |
| 66 | `Car › Repair Car` | `0x0a6a360` |  |
| 67 | `Car › Disable Damage` | `0x0a6a27c` |  |
| 68 | `Car › Remove Upgrades From All Cars` | `0x0a6a48c` |  |
| 69 | `Car › Remove Upgrades From Car` | `0x0a6a540` |  |
| 70 | `Car › + Upgrade PR Weight: ` | `0x0a6b134` |  |
| 71 | `Car › - Upgrade PR Weight: ` | `0x0a6b15c` |  |
| 72 | `Car › Remove Car` | `0x0a6a84c` |  |
| 73 | `Car › Remove All Cars` | `0x0a6a8dc` |  |
| 74 | `Car › Show damage data postrace` | `0x0a6a8e0` |  |
| 75 | `Car › Toggle VIP` | `0x0a6b2b4` |  |
| 76 | `Car › Lend Car` | `0x0a6b2e8` |  |
| 77 | `Car › Return All Cars` | `0x0a6b42c` |  |
| 78 | `Car › Set Rental Time Remaining` | `0x0e3bf00` |  |
| 79 | `Car › Play Animation` | `0x0a6b370` |  |

## Rec Packs

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 80 | `Rec Packs › Clear Rec Packs` | `0x0a6b3f8` |  |
| 81 | `Rec Packs › Show Potential Packs` | `0x0a6b410` |  |
| 82 | `Rec Packs › Debug Buy Popup` | `0x0a6e0d0` |  |
| rt | `Rec Packs › Products › [0] › [1]` | `0xe28ecc` | one per product |
| rt | `Rec Packs › Single Car › [0]` | `0xe28ecc` | one per car (Stream progress / Car purchase) |
| rt | `Rec Packs › Multi Car › [0] › [1]` | `0xe28ecc` | one per pack |

## GluRevSDK

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 83 | `GluRevSDK › Show Info` | `0x0a6dcac` |  |
| 84 | `GluRevSDK › Helpshift: ` | `0x0a6e0b8` |  |

## Demo Type

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 85 | `Demo Type › Current X` | `0x0a7546c` |  |
| 86 | `Demo Type › Set to X` | `0x0a75470` |  |

## Drive

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 87 | `Drive › Give Drive Pts ` | `0x0a6abec` |  |
| 88 | `Drive › Take Drive Pts ` | `0x0a6ac18` |  |
| 89 | `Drive › + Max Drive Pts: ` | `0x0a6ac68` |  |
| 90 | `Drive › - Max Drive Pts: ` | `0x0a6acb4` |  |
| 91 | `Drive › + Drive Pts R$ Div: ` | `0x0a6ad08` |  |
| 92 | `Drive › - Drive Pts R$ Div: ` | `0x0a6ad48` |  |
| 93 | `Drive › + Drive Pts Entry Min Inc: ` | `0x0a6ada4` |  |
| 94 | `Drive › - Drive Pts Entry Min Inc: ` | `0x0a6ade4` |  |
| 95 | `Drive › Enable Refill on Level Up: ` | `0x0a6ae48` |  |
| 96 | `Drive › Enable Reimburse: ` | `0x0a6ae60` |  |
| 97 | `Drive › Enable Reimburse on GOLD: ` | `0x0a6ae9c` |  |
| 98 | `Drive › Enable Reimburse on NEW TROPHY: ` | `0x0a6aed8` |  |
| 99 | `Drive › Pause during race: ` | `0x0a6af14` |  |

## Assets

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 100 | `Assets › UPDATE EVENTS` | `0x0a6e178` |  |
| 101 | `Assets › Check for Asset Updates` | `0x0a6e17c` |  |
| 102 | `Assets › Clear Existing Asset Updates` | `0x0a6e19c` |  |
| 103 | `Assets › Get Assets...` | `0x0a6e1bc` |  |
| 104 | `Assets › Clean Cached ALL` | `0x0a6fd5c` |  |
| 105 | `Assets › Clean Cached Cars` | `0x0a6fd70` |  |
| 106 | `Assets › Clean Cached Tracks` | `0x0a6fe6c` |  |

## HiddenValue

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 107 | `HiddenValue › Test Hack` | `0x0a6ff68` |  |
| 108 | `HiddenValue › Stress Test` | `0x0a6ff80` |  |

## Time

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 109 | `Time › Override Server Time: ` | `0x0a68848` |  |
| 110 | `Time › Force Unreliable:` | `0x0a68860` |  |
| rt | `Time › Now` | `0xe2b174` | info row (time, Is Reliable) |
| rt | `Time › UTC` | `0xe2b174` | info row |
| rt | `Time › Reset` | `0xe2b174` |  |
| rt | `Time › Add Days / Hours / Minutes / Seconds` | `0xe2b174` | 4 entries |
| rt | `Time › Remove Days / Hours / Minutes / Seconds` | `0xe2b174` | 4 entries |

## Cloudcell

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 111 | `Cloudcell › My CCMemberId:` | `0x0e32728` |  |
| 112 | `Cloudcell › Connection › type` | `0x0a68434` |  |
| 113 | `Cloudcell › IAP Purchase $100k` | `0x0a68470` |  |
| 114 | `Cloudcell › Advertising Forget Ads` | `0x0a6e2a8` |  |
| 115 | `Cloudcell › Server: ` | `0x0a68c14` |  |
| 116 | `Cloudcell › Connect Dev ` | `0x0a68d78` |  |
| 117 | `Cloudcell › Connect Stage ` | `0x0a68de4` |  |
| 118 | `Cloudcell › Connect Sandbox ` | `0x0a68d0c` |  |
| 119 | `Cloudcell › Change sandbox host name` | `0x0a7156c` |  |
| 120 | `Cloudcell › FB share AI as friends` | `0x0a6b488` |  |
| 121 | `Cloudcell › Advertising Resynch` | `0x0a6bc0c` |  |
| 122 | `Cloudcell › Show Rate App` | `0x0a6b49c` |  |
| 123 | `Cloudcell › Request Rate App` | `0x0a6b854` |  |
| 124 | `Cloudcell › Purchase Validation` | `0x0a6bc1c` |  |
| 125 | `Cloudcell › Download Live Save (x) progress` | `0x0a6c6a4` |  |
| 126 | `Cloudcell › Reload Downloaded Save` | `0x0a6c4cc` |  |
| 127 | `Cloudcell › Customer Support` | `0x0a6bc60` |  |
| 128 | `Cloudcell › Log Authentication Ids` | `0x0a6bcd8` |  |
| 129 | `Cloudcell › Force EU Region` | `0x0a6bc90` |  |
| 130 | `Cloudcell › My DeviceId:` | `0x0e32728` |  |
| 131 | `Cloudcell › Do Java Exception:` | `0x0a6bcbc` |  |
| rt | `Cloudcell › Country Code Info` | `0xe2caec` |  |
| rt | `Cloudcell › Modify Track Id On Upload` | `0xe2d3b8` |  |
| rt | `Cloudcell › Use Facebook Picture Breaking Change` | `0xe2d3b8` |  |

## Ads

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 132 | `Ads › Show Advertising Id` | `0x0e34ff8` |  |
| rt | `Ads › Rewarded Video › [placement] › Reload Ad / Show Ad / Show Ad Confirmation Popup` | `0xe2d26c (0xe351b4)` | placements: DefaultRewardedVideo, Crew_Hire, Drive_Point, HUD_RV_Placement, In_game_RV_Popup, Reduced_Wait_Time_BuyingXP / _Delivery / _Servicing / _Tuning / _TuningSetupS / _Upgrading |
| rt | `Ads › Google Native › Request New Banner Ad` | `0xe2d26c` |  |
| rt | `Ads › Google Native › Force Get New Banner Ad` | `0xe2d26c` |  |
| rt | `Ads › Google Native › Reset Daily Reward Count ([0])` | `0xe2d26c` |  |
| rt | `Ads › Google Native › Reset Banner Ad Cool down` | `0xe2d26c` |  |
| rt | `Ads › Google Native › Change AdUnitId › [id]` | `0xe2d26c` | one per ad unit id |
| rt | `Ads › Google Native › View Parameters (Banner Ad)` | `0xe2d26c` |  |
| rt | `Ads › Draper › Ad Zones › ...` | `0xe2d26c (0xe36054)` | one per ad zone; 'Failed to load AdZone [0]' |
| rt | `Ads › Draper › Server › Current Server / Force [0]` | `0xe2d26c (0xe36054)` |  |
| rt | `Ads › Draper › EA2 Rewards › Reset Daily Watched: [0]` | `0xe2d26c (0xe36054)` |  |
| rt | `Ads › Draper › Ad Quota › [0][1] [2] Ads` | `0xe2d26c (0xe36054)` | per currency: R$, MDollar, Gold |
| rt | `Ads › Draper › Forced Ads › Reset Forced Ads Watched: [0] / Autoplay Active: [YES/NO] / Set to Limit` | `0xe2d26c (0xe36054)` |  |
| rt | `Ads › Draper › Segmentation › ...` | `0xe2d26c (0xe373d4)` | entries not traced |

## RRTV

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 133 | `RRTV › Force sync` | `0x0a69f40` |  |
| 134 | `RRTV › Clear seen data` | `0x0a69f58` |  |

## TestRecorder

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 135 | `TestRecorder › All Features` | `0x0e3bfd0` |  |
| 136 | `TestRecorder › Time Trial` | `0x0e3c2e4` |  |

## OMP

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 137 | `OMP › End Tournament` | `0x0a71170` |  |
| 138 | `OMP › Dedicated Servers: ` | `0x0a6cae8` |  |
| 139 | `OMP › MP Server: ` | `0x0a68544` |  |
| 140 | `OMP › Matchmaking: ` | `0x0a7178c` |  |
| 141 | `OMP › Display connectivity` | `0x0a717b0` |  |
| 142 | `OMP › Display p2p timing` | `0x0a717c8` |  |
| 143 | `OMP › Disable Idle Disq: ` | `0x0a717e0` |  |
| rt | `OMP › Force Legacy Reward Claim Flow` | `0xe2e5cc` |  |
| rt | `OMP › Set Last Played Schedule` | `0xe2e5cc` |  |
| rt | `OMP › Force Last Played Schedule Expired` | `0xe2e5cc` |  |
| rt | `OMP › Clear Last Played Schedule` | `0xe2e5cc` |  |
| rt | `OMP › Force Schedule Sync` | `0xe2e5cc` |  |

## Main Menu

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 144 | `Main Menu › Reload` | `0x0e3d640` |  |
| 145 | `Main Menu › Enter Deep Link` | `0x0a75734` |  |
| rt | `Main Menu › Using New Motorsports UI` | `0xe2d3b8` |  |
| rt | `Main Menu › Vector Images › Toggle Canvas BG` | `0xe2d3b8` |  |
| rt | `Main Menu › Vector Images › Show Test Screen` | `0xe2d3b8` |  |
| rt | `Main Menu › Fonts › Show Test Screen` | `0xe2d3b8` |  |
| rt | `Main Menu › Toggle Danger Zone Render` | `0xe2d3b8` |  |
| rt | `Main Menu › Ordinals` | `0xe2d3b8` |  |

## Sales

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 146 | `Sales › Clear sales` | `0x0a6cb48` |  |
| 147 | `Sales › Sync Sales` | `0x0a687e8` |  |
| 148 | `Sales › Add debug sales` | `0x0a6b248` |  |
| 149 | `Sales › Create sale` | `0x0a6b258` |  |
| 150 | `Sales › Show Accelerator Packs` | `0x0a6b294` |  |
| 151 | `Sales › Show CRI  Packs` | `0x0a6b2a4` |  |
| 152 | `Sales › Sale Debugging (Enabled/disabled)` | `0x0a6b1b8` |  |
| 153 | `Sales › Reset Racers Choice Popup` | `0x0a6b214` |  |
| 154 | `Sales › TargetedSales › Show Info` | `0x0a6cbb8` |  |
| 155 | `Sales › TargetedSales › Debug Pending Sales Popup` | `0x0a6d100` |  |
| 156 | `Sales › TargetedSales › Check triggers` | `0x0a6cb78` |  |
| 157 | `Sales › TargetedSales › Add sale - Single Item` | `0x0a6d138` |  |
| 158 | `Sales › TargetedSales › Add sale - Compare Item` | `0x0a6d148` |  |
| 159 | `Sales › TargetedSales › Add sale - Pack` | `0x0a6d158` |  |
| 160 | `Sales › TargetedSales › Add sale - Car Pack` | `0x0a6d168` |  |
| 161 | `Sales › TargetedSales › Add sale - Car With Popup` | `0x0a6d188` |  |
| 162 | `Sales › TargetedSales › Add sale - Post Purchase Fame Bonus` | `0x0a6d178` |  |
| rt | `Sales › TargetedSales › Spender Level › Set Override / Clear Override` | `0xe2f2b4` | Set asks 'Enter Spender Level (-1 -> 7)' |
| rt | `Sales › TargetedSales › Max Spend › Set Override / Clear Override` | `0xe2f2b4` | 'Enter Max Spend (Dollars Only)' |
| rt | `Sales › TargetedSales › Join Date › Set Override / Clear Override` | `0xe2f2b4` | 'Enter Days Since Install' |
| rt | `Sales › TargetedSales › Last MTX Purchase Date › Set Override / Clear Override` | `0xe2f2b4` | 'Enter Days Since MTX Purchase' |
| rt | `Sales › Expire Sales On Purchase` | `0xe2f2b4` |  |
| rt | `Sales › Delete sales On Purchase` | `0xe2f2b4` |  |
| rt | `Sales › Display sale info` | `0xe2f2b4` |  |

## Store

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 163 | `Store › Validate Prices` | `0x0a6d1bc` |  |
| 164 | `Store › Toggle Pack Visibility` | `0x0a6d198` |  |
| 165 | `Store › Start daily Gold reward` | `0x0a758f4` |  |
| 166 | `Store › Clear all daily rewards` | `0x0a75a84` |  |
| 167 | `Store › Verify Packs` | `0x0a75a9c` |  |
| 168 | `Store › Clear Completed Transactions` | `0x0a6d1cc` |  |
| 169 | `Store › FORCE SAME TRANSACTION ID` | `0x0a6e108` |  |
| 170 | `Store › Toggle Log Window` | `0x0a6e120` |  |
| rt | `Store › MTX Impl › [0][1] › [2]_[3]` | `0xa76a68` | one per store product |

## Service

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 171 | `Service › + Min Car R$: ` | `0x0a7064c` |  |
| 172 | `Service › - Min Car R$: ` | `0x0a7068c` |  |
| 173 | `Service › + Scalar 1st Car: ` | `0x0a706cc` |  |
| 174 | `Service › - Scalar 1st Car: ` | `0x0a70720` |  |
| 175 | `Service › + Min Wait: ` | `0x0a70774` |  |
| 176 | `Service › - Min Wait: ` | `0x0a707b8` |  |

## Achievements

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 177 | `Achievements › Win events ` | `0x0a6a934` |  |
| 178 | `Achievements › Give overtakes ` | `0x0a6b468` |  |
| 179 | `Achievements › Give repairs ` | `0x0a6cb28` |  |
| 180 | `Achievements › Toggle achievement stats` | `0x0a6b450` |  |
| 181 | `Achievements › DEL ACHIEVE` | `0x0a681b4` |  |
| 182 | `Achievements › Time Played +50h` | `0x0a6a1ac` |  |
| 183 | `Achievements › Show Google Achievements` | `0x0a6a214` |  |
| 184 | `Achievements › Reset Google Achievements` | `0x0a6a248` |  |

## Rewards

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 185 | `Rewards › Hurry lapsed rewards` | `0x0a70618` |  |

## Crew

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 186 | `Crew › Disp Random Timer: ` | `0x0a71158` |  |

## System

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 187 | `System › Font › Show Glyph Cache Stats` | `0x0a754d8` |  |
| 188 | `System › Font › Show Best Fit Scale` | `0x0a754f0` |  |
| 189 | `System › ImGui toggle` | `0x0a76a50` |  |
| 190 | `System › File handle profiler toggle` | `0x0a74d70` |  |
| 191 | `System › File handle print all` | `0x0a74d88` |  |
| 192 | `System › Print atlas usage` | `0x0a6b194` |  |
| 193 | `System › Memory Profile` | `0x0a6b190` |  |
| 194 | `System › Memory Warning` | `0x0a6b1a8` |  |
| 195 | `System › Clear Cache & Exit` | `0x0a6a904` |  |
| 196 | `System › GameText Errors: ` | `0x0a6a91c` |  |
| 197 | `System › Reload GameText` | `0x0a6e2b8` |  |
| 198 | `System › Hide Gui` | `0x0a69f0c` |  |
| 199 | `System › Show FPS` | `0x0a6906c` |  |
| 200 | `System › Toggle Render Metrics` | `0x0a670f0` |  |
| 201 | `System › Toggle Optimization` | `0x0a670c4` |  |
| 202 | `System › Show Memory Usage` | `0x0a6908c` |  |
| 203 | `System › Show Load State:` | `0x0a690ac` |  |
| 204 | `System › Show Info Log ` | `0x0a690cc` |  |
| 205 | `System › Check Localisation` | `0x0a692a8` |  |
| 206 | `System › Debug Info` | `0x0a699dc` |  |
| 207 | `System › Reload Materials` | `0x0a718c8` |  |
| 208 | `System › Toggle touch area display` | `0x0a736c0` |  |
| 209 | `System › Toggle Hotswap` | `0x0a736d8` |  |
| 210 | `System › Toggle Hedge` | `0x0a736f0` |  |
| 211 | `System › Profiler Report` | `0x0a737bc` |  |
| 212 | `System › Profile M3G Compression` | `0x0a73bb4` |  |
| 213 | `System › Toggle Lazy Image Loading` | `0x0a73be4` |  |
| 214 | `System › Set clock modified timeout` | `0x0e3c6e8` |  |
| 215 | `System › Gotta Go Fast` | `0x0a67120` |  |
| 216 | `System › Simulate Track Load Fail: ` | `0x0a67140` |  |
| 217 | `System › Toggle Render System Safe Area: ` | `0x0a67158` |  |
| 218 | `System › Show Crashlytics Log` | `0x0a68e50` |  |
| 219 | `System › Test Crash - Native` | `0x0a69018` |  |
| 220 | `System › Test Crash - Platform Specific` | `0x0a69030` |  |
| 221 | `System › Region:` | `0x0e3d734` |  |
| 222 | `System › Toggle Framerate Cap - Capped: ` | `0x0a69048` |  |
| 223 | `System › Launch Settings` | `0x0a685fc` |  |
| rt | `System › Delayed Crash` | `0xe2d3b8` | crashes the game |

## Soaks

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 224 | `Soaks › START SOAK` | `0x0a6e1e8` |  |
| 225 | `Soaks › START SOAK LOOP` | `0x0a6e200` |  |
| 226 | `Soaks › CLEAR SOAKS` | `0x0a6e218` |  |
| 227 | `Soaks › QUEUE SOAK:RACE LOOP` | `0x0a6e22c` |  |
| 228 | `Soaks › QUEUE SOAK:RACE LOOP - fast forward` | `0x0a6e244` |  |

## AutoTest

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 229 | `AutoTest › Visual Parity` | `0x0a6e270` |  |

## Rendering

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 230 | `Rendering › Label Test` | `0x0a75204` |  |

## Camera

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 231 | `Camera › Toggle Free Orbit Cam` | `0x0a70840` |  |
| 232 | `Camera › Dump Orbit Cam Pos` | `0x0a70890` |  |
| 233 | `Camera › + Orbit FOV` | `0x0a708c4` |  |
| 234 | `Camera › - Orbit FOV` | `0x0a708f4` |  |
| 235 | `Camera › Elongated Orbit Type` | `0x0a70924` |  |

## Customisation

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 236 | `Customisation › Enable Interface` | `0x0a70950` |  |
| 237 | `Customisation › Use Garage Scene` | `0x0a70968` |  |
| 238 | `Customisation › Show Paint Test UI` | `0x0a70998` |  |
| 239 | `Customisation › Unlock All` | `0x0a672f4` |  |
| 240 | `Customisation › Lock All` | `0x0a709b0` |  |
| 241 | `Customisation › Force Upload` | `0x0a709d4` |  |
| 242 | `Customisation › Enable Tyres` | `0x0a709fc` |  |
| 243 | `Customisation › Enable Ride Height` | `0x0a70a14` |  |
| 245 | `Customisation › Enable Profiles` | `0x0a70a2c` |  |
| 246 | `Customisation › Toggle Disk Cache (ON)` | `0x0a70a44` |  |
| 247 | `Customisation › Decals Use Step Func (OFF)` | `0x0a70a5c` |  |
| 248 | `Customisation › Add Decals Current Car` | `0x0e3c7c0` |  |
| 249 | `Customisation › Add Decals All Cars` | `0x0e3cf44` |  |
| 250 | `Customisation › Clear Decals All Cars` | `0x0a70a74` |  |
| 251 | `Customisation › Opponents Max Decals (OFF)` | `0x0e3d370` |  |
| 252 | `Customisation › +Depth Offset Delta` | `0x0a70ae4` |  |
| 253 | `Customisation › +Depth Offset Pz` | `0x0a70b14` |  |
| 254 | `Customisation › -Depth Offset Delta` | `0x0a70b44` |  |
| 255 | `Customisation › -Depth Offset Pz` | `0x0a70b74` |  |

## Profile

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 244 | `Profile › Generate from CC` | `0x0a73034` |  |

## Party Play

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 256 | `Party Play › Force 1 Player` | `0x0a73c08` |  |
| 257 | `Party Play › Force 2 Players` | `0x0a73c14` |  |
| 258 | `Party Play › Force 3 Players` | `0x0a73c20` |  |
| 259 | `Party Play › Force 4 Players` | `0x0a73c2c` |  |
| 260 | `Party Play › Force Zero Players` | `0x0a73bfc` |  |
| 261 | `Party Play › Force Num Players` | `0x0e3c770` |  |
| 262 | `Party Play › Force Max Players` | `0x0a73c38` |  |
| 263 | `Party Play › Force AI Drivers` | `0x0a74608` |  |
| 264 | `Party Play › Enable AI Opponents: ` | `0x0a74628` |  |
| 265 | `Party Play › AI Opponent Count: ` | `0x0a7464c` |  |

## RemoteGarage

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 266 | `RemoteGarage › CCMemberId:` | `0x0a73cfc` |  |
| 267 | `RemoteGarage › CarId:` | `0x0a73e48` |  |
| 268 | `RemoteGarage › View Garage` | `0x0a73efc` |  |
| 269 | `RemoteGarage › Get Reported Liveries` | `0x0a7400c` |  |
| 270 | `RemoteGarage › Approve Livery` | `0x0a74374` |  |
| 271 | `RemoteGarage › Ban Livery` | `0x0a74498` |  |

## Replay

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 272 | `Replay › Hide UI` | `0x0a745b8` |  |
| 273 | `Replay › Allow Cams In Race` | `0x0a745d0` |  |
| 274 | `Replay › Purge replays from cache` | `0x0a745ec` |  |

## Notifications

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 275 | `Notifications › Add Dummy Notification` | `0x0a74e18` |  |
| 276 | `Notifications › Remove Dummy Notification` | `0x0a74e3c` |  |
| 277 | `Notifications › Get Nimble Info` | `0x0a74e60` |  |
| 278 | `Notifications › Show Notifications` | `0x0a751a0` |  |
| 279 | `Notifications › Schedule` | `0x0a74d8c` |  |
| 280 | `Notifications › Request Permission` | `0x0a74d90` |  |
| 281 | `Notifications › Print (?)` | `0x0a751d8` |  |
| 282 | `Notifications › Save` | `0x0a751d0` |  |
| 283 | `Notifications › Load` | `0x0a751d4` |  |
| 284 | `Notifications › Clear Cached Permission Request File` | `0x0a751f0` |  |

## Gamepads

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 285 | `Gamepads › Print inputs` | `0x0a71814` |  |
| 286 | `Gamepads › Find Controllers` | `0x0a717f8` |  |
| 287 | `Gamepads › Reload Joystick Config` | `0x0a71830` |  |

## RaceTeams

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 288 | `RaceTeams › Member Id` | `0x0a75508` |  |
| 289 | `RaceTeams › Reset Member Id` | `0x0a68cc8` |  |
| 290 | `RaceTeams › Reset Rewards` | `0x0a7550c` |  |
| 291 | `RaceTeams › Test Reward!` | `0x0a75534` |  |
| 292 | `RaceTeams › Test Notification` | `0x0a755f4` |  |

## Uncommon

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| 293 | `Uncommon › AttractMode › Force` | `0x0a75360` |  |
| 294 | `Uncommon › Collections › Reset Collection` | `0x0a75608` |  |
| 295 | `Uncommon › Collections › Complete Collection (-1)` | `0x0a75658` |  |
| 296 | `Uncommon › Collections › ToggleTutorialType` | `0x0a7569c` |  |
| 297 | `Uncommon › Deprecated › Community › Clear goals history` | `0x0a6e164` |  |
| 298 | `Uncommon › Deprecated › CRI › Is In China: ` | `0x0a7134c` |  |
| 299 | `Uncommon › Deprecated › CRI › Clear CRI Signup` | `0x0a71374` |  |
| 300 | `Uncommon › Deprecated › CRI › Clear CRI Intro Seen` | `0x0a7138c` |  |
| 301 | `Uncommon › Deprecated › JOB DONE` | `0x0a6e2c8` |  |
| 302 | `Uncommon › Experiments › Tango › Create` | `0x0a753a0` |  |
| 303 | `Uncommon › Experiments › Tango › Start` | `0x0a753a4` |  |
| 304 | `Uncommon › Experiments › Tango › Stop` | `0x0a753a8` |  |
| 305 | `Uncommon › Experiments › Tango › Destroy` | `0x0a753ac` |  |
| 306 | `Uncommon › Experiments › NFC › Open debug screen` | `0x0a7539c` |  |
| 307 | `Uncommon › Mail › Mail toaster test` | `0x0a7140c` |  |
| 308 | `Uncommon › Tier Unlock › + RDtoGOLD: ` | `0x0a6af50` |  |
| 309 | `Uncommon › Tier Unlock › - RDtoGOLD: ` | `0x0a6af90` |  |
| 310 | `Uncommon › Tier Unlock › + BASEWeight: ` | `0x0a6afec` |  |
| 311 | `Uncommon › Tier Unlock › - BASEWeight: ` | `0x0a6b034` |  |
| 312 | `Uncommon › Tier Unlock › + TotalGold: ` | `0x0a6b090` |  |
| 313 | `Uncommon › Tier Unlock › - TotalGold: ` | `0x0a6b0d8` |  |
| 314 | `Uncommon › Toggle Auto Play: ` | `0x0a6862c` |  |
| 315 | `Uncommon › Delete TTK File` | `0x0a70f10` |  |
| 316 | `Uncommon › Toggle Pre Race Freeze` | `0x0a71140` |  |
| rt | `Uncommon › PVP Ping Test › State: [0] / PingServerTestEnabled / Debug Logging: [0] / Conn State Telemetry⏎ Sent: [0] / Pinging [0]⏎ [1]` | `0xbbf494` | returned early in the emulator; from its strings |

## Car Market By Version

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| rt | `Car Market By Version › [1] › [2] [3] [4]` | `0xe28974` | one per car, by game version |

## Daily Rewards

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| rt | `Daily Rewards › Reset Month (Claimed = [0])` | `0xe2cc1c` |  |
| rt | `Daily Rewards › Go To Next Day` | `0xe2cc1c` |  |
| rt | `Daily Rewards › Elite Player › Reset (Status = [0])` | `0xe2cc1c` |  |

## Web Browser

| # | Entry | Handler / setup | Note |
|---|---|---|---|
| rt | `Web Browser › F1 Signup⏎ Internal Browser` | `0xe2d3b8` |  |
| rt | `Web Browser › F1 Signup⏎ External Browser` | `0xe2d3b8` |  |

## Per-series actions (WTT, TTC, LTS rows)

Added by `0xe38998` under each `Time Trials|WTT|`, `Time Trials|TTC|` and
`LTS|Community|` row: Set Before Start, Set Active, Set After End, Go To, Set
Progress, Show Intro Popup, Progression Skip Cost, Upgrades Skip Cost, Claim
Rewards, Set Participated, Set Claimed Rewards, Set Accepted Terms, View
progress, Add laps, Clear progression. Details and what was tested:
[weekly-time-trial.md](weekly-time-trial.md).

## Not placed

Strings used by menu helpers (`0xe345b0`..`0xe34ff0`) whose entry was not
traced: `Selected Car`, `Clear Selected Car`, `Select %d:%s` (car picker),
`Short Days...`, `Unlock Day...`, `Complete day...`. Achievements' refresh
shows counters (Overtakes, No assist events, No assist wins, PB defeats,
Win in a row, Events completed, Wins without colliding, Cars owned, Repairs,
Upgrades, Fully upgraded cars, Paint job count).

