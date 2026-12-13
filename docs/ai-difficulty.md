# AI difficulty (summary)

EA's debug menu has an **AI** category with the settings that control how
good the opponents are. The **debug menu limited** variant (`tools/rr3_debug_menu.py --limited`) opens that menu
with the usual triple-tap but shows only the AI category, Debug Race Selector,
six Character entries (Give driver levels, Clear money & gold, Unlock
Everything, Unlock Next Series, Save game, Validate user data), Character ›
Wallet and a few others (PRR Website, Time, Time Trials without Time Penalty, LTS, thirteen Car
entries, the whole Car Market, five Customisation entries, Party Play), so
players can change AI difficulty without seeing the rest of the debug menu
(trim v9, issues #215, #318, #590, #690 and #717: the two Unlock entries sit in a blue Character › Unlock submenu; a
`PRR` category is kept for our own entries). Detailed
version: [details/ai-difficulty-details.md](details/ai-difficulty-details.md)
(every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** test library `b18` **confirmed working in game** (Tom,
2026-10-13). The limited menu of the open beta (`trim` v2, b45–b47)
**confirmed on b47-beta** (2026-11-02: every tester had exactly the limited
menu). `trim` v3–v9 (#215, #318, #590, #690, #717): not tested in game (#259).

## The AI settings

| Button | What it changes | Saved? |
|---|---|---|
| **AI Skill** | A global override every AI car reads: None (normal skill), Dead (AI cars don't drive), Easy (`0`), Hard (`100`). Dead also stops **other players' cars in Online Multiplayer** (issue #168). | Develified: no, back to None at every start. With part `settings`: yes, except Dead (v3 loads it as None; v3-v5 also reset Dead at the next profile save, fixed in v6, #911) |
| **Current Skill** | The skill the game keeps **for the current series**, which the opponents are built from. Each tap adds 10 (0, 10, ... 100, then back to 0). | Yes, it is part of the career save (inferred) |
| **Set skill (N)** | Sets that series skill to N, 0–100. **Set skill (100)** is the "100" setting. | Same as above |
| **Show Skill in Name** | Shows each opponent's skill next to its name. | - |

With `rr3_ai_tune.py` part `menu` (AI overhaul phase A, test builds only),
Hard sets skill **85** instead of 100 and still reads "Hard" ([ai-tune.md](ai-tune.md)).

Skill is a percentage: each AI parameter is `min + (max - min) * skill / 100`.
Hard and Set skill (100) are not the same thing: Hard replaces the skill of
every AI car with exactly 100, while Set skill (100) raises the series skill
that the game then turns into each opponent's skill with its own offsets.
In game Hard was reported as not as hard as the 100 setting; why exactly is
not traced yet.

## Keeping the settings (parts `settings` and `noskillcalc`, not tested)

- **AI Skill** is only kept in memory. Part `settings` saves it in our own
  file, `files/doc/debug_menu_settings.dat`, next to the game's saves but
  separate from them (Tom's decision, 2026-10-13: never write our settings
  into the game's own save files). It is written when AI Skill changes and
  read when the game starts. Since v2 it also keeps **Debug Race Selector**
  ON/OFF (issue #102, not tested in game). Since v3 (issue #168) a saved
  **Dead** comes back as **None** at the next start: Dead stops the other
  players' cars in Online Multiplayer as well as the AI cars, and v2 kept
  it across starts (player 910001, b37). **v3-v5 bug (#911):** the load also
  runs after every profile save, so a Dead set in the menu went back to
  None at the next save, before the race (b39..b57: Dead never held into a
  career race). v6 keeps Dead until the game is closed. Not tested in game.
- **Set skill / Current Skill** is saved with the career, but the game
  recalculates it after every race ("Skill Calculation", on by default).
  Starting with it off is one instruction (part `noskillcalc`); then the set skill stays, and
  the game's adaptive difficulty is off for that build.
  **Decision (Tom, 2026-10-13): AI builds start with it always off.**

Addresses, file format and steps: [details](details/ai-difficulty-details.md#keeping-the-settings-between-game-starts-parts-settings-and-noskillcalc).

## Ways to offer it to players

| # | Option | Player changes it in game | Effort | Notes |
|---|---|---|---|---|
| 1 | **Debug menu limited** (`rr3_debug_menu.py --limited`) | Yes: triple-tap the corner, AI | In b45–b47 (beta), `trim` v2 confirmed on b47-beta 2026-11-02 | Same menu; only AI, Debug Race Selector, six Character entries, Character › Wallet, PRR Website, Time, Time Trials (no Time Penalty), LTS, Quests › Reload jobs data, thirteen Car entries (trim v14: ALL ONE CAR, RANDOM OPPONENT CARS), Car Market, five Customisation entries and Party Play get a button (trim v9; Unlock Everything / Unlock Next Series in a Character › Unlock submenu). **Recommended.** |
| 2 | Fixed AI Skill per build | No, one APK per difficulty | 4 bytes | Change the override's start value from `-1` to `0`, `100` or any 0–100. |
| 3 | 1 + 2 together | Yes, with a chosen start value | Small | Fixes "AI Skill resets to None at every start". |
| 4 | New option in the game's Settings screen | Yes | Large | Needs new UI code in the library; not worth it before 1 is tested. |

## Steps (option 1)

```sh
python3 tools/rr3_debug_menu.py patch IN libRealRacing3.so --limited
python3 tools/rr3_debug_menu.py check libRealRacing3.so
```

Part `menu` lets the triple-tap open the menu, `trim` (added by
`--limited`) hides everything but Debug Race Selector, AI, six Character entries (Give driver levels, Clear money & gold, Unlock Everything, Unlock Next Series, Save game, Validate user data), the Character › Wallet submenu (trim v9, issue #717: Earn Capped, Earn Bonus, Spend, Reset Daily Earn, Use M$ popup per wallet, and Clear All; `--trim-version 8` writes v8 without it), Web Browser › PRR Website, the Time submenu, Time Trials without Time Penalty, the whole LTS menu, Quests › Reload jobs data, thirteen Car entries (trim v14, issue #1473: ALL ONE CAR and RANDOM OPPONENT CARS for the AI bench, [ai-bench.md](ai-bench.md); ALL HIGH LOD, Load all LODs, Damage, Degrade, Repair, Remove Upgrades From All Cars / From Car, Remove Car, Toggle VIP, Lend Car, Return All Cars), the whole Car Market, five Customisation entries (Unlock All, Lock All, Enable Tyres, Enable Ride Height, Enable Profiles), the ten Party Play entries (Force N Players, AI opponents; issues #126/#145) and our own `PRR|` category (Offline and Pin date, #309) (trim v8, issue #690, the list ticked in #683, not tested in game; v7, `--trim-version 7`, issue #590: Time Trials with Time Penalty, without LTS, Car Market, Quests, Customisation and Car 60, 61, 68, 72, 76, 77; v6, `--trim-version 6`, issue #215: without Clear money & gold and Toggle VIP, and only WTT of Time Trials; v5, `--trim-version 5`: without Give driver levels, with three more Car entries: Remove Upgrades From All Cars, Remove Car, Remove All Cars; v4, `--trim-version 4`, issue #318: the same without Party Play and `PRR|`, with Unlock Everything and Unlock Next Series in a blue Character › Unlock submenu as in v5; v3, `--trim-version 3`, issue #215: the same without the submenu; v2, `--trim-version 2`, issue #225, confirmed in game: the whole Character category and Car › Toggle VIP too; v1, `--trim-version 1`: only Debug Race Selector, AI and Character). `python3 tools/rr3_debug_menu_entries.py LIB --kept` lists what a lib keeps,
`race` lets the race selector's Σ button show, `settings` keeps AI Skill
and Debug Race Selector between starts, `noskillcalc` keeps Set skill values and `modes`
takes Hot Laps and Online Multiplayer Tournament (removed by EA, Hot Laps crashes) out of the
race selector (issue #40, not tested in game). Without
`--limited` the same tool gives the full menu, with the same AI Skill file. For a public
build start from the library without the debug menu (the `+nodebug` build).
Put the library in the APK and install: [installing.md](installing.md).

In game: tap any corner of the screen three times quickly, open
**AI**, change the setting, close the menu. It applies from the next race and
should survive a restart (to be tested). **Debug Race Selector** (top of the
menu) and the four **Character** entries work as in the full debug menu: see
[debug-menu.md](debug-menu.md).

To remove it: `python3 tools/rr3_debug_menu.py patch IN OUT --limited
--restore`. To turn it into the full menu with AI Skill still kept in the
file, restore only `trim` (`--parts trim --restore`): every category but
Sales shows (build b23).

Test library: `b18` = the confirmed library without the debug menu (`b06`,
0.3.0) + all five parts, md5 `8fb79795311ad590cddfaa0261cbe35b`
(`tables/builds.csv`), confirmed working in game
2026-10-13. Earlier builds `b15`-`b17`
(AI category only) are superseded and were never tested.

---

Detailed version: [details/ai-difficulty-details.md](details/ai-difficulty-details.md). Every detailed doc is in
[`details/`](details/).
