# EA debug menu (summary)

The release game still contains EA's developer debug menu: 317 fixed
entries in categories such as Character, Career, Car, Store, System and
Cloudcell (Unlock Everything, Bypass Locked Series, Win tapped event, and
more), plus about a hundred more the game adds while it builds the menu
(Time, AI, Ads, Wallet, one row per WTT week, ...). Every entry:
[analysis/debug-menu-entries.md](../analysis/debug-menu-entries.md). A
library patch lets you open it by **tapping quickly, three times, in any
corner of the screen** (for example right of the messages/envelope icon on
the main menu). Confirmed in game. Detailed version:
[details/debug-menu-details.md](details/debug-menu-details.md) (every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**How it was found:** the menu labels, class names and the password
(`Ironmint`) are all plain text inside `libRealRacing3.so`. The password was
found by reading the code that checks the typed text, which compares it with
that one string. Steps and offsets:
[details/debug-menu-details.md#how-it-was-found](details/debug-menu-details.md#how-it-was-found).

**Back up `files/doc/character.2.dat` first.** Many entries change your save
for good, and some are meant only for EA's developers:

- Avoid: Character › Clear local save, System › Clear Cache & Exit, System ›
  Test Crash (both), Cloudcell › Connect Sandbox / Connect Stage (EA's
  internal servers).
- Changes your save: Character › Unlock Everything, Unlock + Own Everything,
  Unlock All Tracks, Clear money & gold; Career › Bypass Locked Series, Win
  tapped event.
- Party Play › Force N Players sets how many players Party Play counts,
  without real controllers (untested): [party-play.md](party-play.md).

## Steps

1. Patch a library (develified or already patched, for example the combined build
   from [patched-library.md](patched-library.md)):
   ```sh
   python3 tools/rr3_debug_menu.py patch IN libRealRacing3.so
   python3 tools/rr3_debug_menu.py check libRealRacing3.so
   ```
   This gives the full menu (every category but Sales) with AI Skill, the
   Debug Race Selector ON/OFF and **Time > Override Server Time** kept
   between game starts in `files/doc/debug_menu_settings.dat` (part
   `settings` v4, issue #195 closed; in every build since b43, b48 and b50
   confirmed; the keep-across-restarts check is #259). Override Server Time is
   **YES** unless the player sets it to NO. A saved AI Skill Dead loads as
   None; v3-v5 also turned a Dead set in the menu into None at the next
   profile save, fixed in **v6** (issue #911, not in a build yet; v4 since b43; v3 is b39..b42, issue #168; v2 is b35..b37; v1, AI Skill only, is
   build b23's; `--settings-version N` writes an older one). Settings **v5**
   (issue #309, in b57) adds two
   entries in the **PRR** category, **Offline (restart)** and **Pin date
   (restart)**, kept in the same file:
   [offline-mode.md](offline-mode.md) (Offline needs `rr3_offline.py`).
   Settings **v7** (issue #904, not in a build yet) adds a third, **PRR ›
   Log (restart)**: the game log switch for log-dex
   ([game-log.md](game-log.md)), **ON** unless the player turns it off;
   it takes effect at the next start and stops the live log only (crash
   reports are still written). It reuses static entry 204, `System › Show
   Info Log`, EA's own info-log switch, which is gone from the menu.
   Settings **v8** (issue #957, not in a build yet, not tested in game)
   adds a fourth, **PRR › Old soundtrack**: **ON** (RR3's 2013
   soundtrack) unless the player turns it off (EA's current one). The
   garage, loading, intro film and race music follow it; with the old
   soundtrack every race plays the 13 old race songs, shuffled, and the
   garage plays the menu song. The menu song and the intro logos song
   never change. It needs the old songs on the server
   ([music.md](music.md)) and reuses static entry 216, `System › Simulate
   Track Load Fail`. Settings **v9** (issue #957, not in a build yet, not
   tested in game) shuffles the new soundtrack too: with Old soundtrack
   OFF, every race plays all 12 of EA's race songs (Ryan Kurt and Formula
   E, on every track), shuffled, instead of the track's 3. Based on
   PhilouFox's race-music mod; re-made by Project Resurrection. The
   default stays the old soundtrack. The
   older menu without that file is `--parts menu,race`; on the
   combined build it has md5 `f787b4e4c5f59797a0a04675a14b7709`, the same
   file as
   build `b12` (game/README.md).
2. Put it in the APK and install: [installing.md](installing.md).
3. On the main menu, tap any corner of the screen (for example to the right
   of the messages/envelope icon) three times, each tap within about half a
   second of the last. The menu opens over the current screen; the X at the
   top left closes it.

Part `race` of the tool that lets the **Debug Race
Selector** button (white Σ) appear on the career screen once that menu entry
is ON, and keeps the selector screen from closing straight away. Confirmed
in game 2026-10-13: the selector opens and starts race modes. With part
`settings` v2 the ON/OFF is kept between game starts (not tested in game).
**Hot Laps and Online Multiplayer Tournament are hidden** (part `modes`,
issue #40, every build, not tested in game): EA removed both modes and Hot
Laps crashes on the loading screen (not caused by our patches), so the
selector lists 29 modes instead of 31. A mode saved as the last pick that is
no longer in the list starts as the first mode of the list. On a lib
without `modes`, don't pick Hot Laps. Details:
[details/debug-menu-details.md#part-modes-hot-laps-and-tournament-hidden-issue-40](details/debug-menu-details.md#part-modes-hot-laps-and-tournament-hidden-issue-40).

**Time Trial times are shared** (issue #41): every selector race reuses one
debug event (id 18130), so all cars and tracks share one stored best. With
the Time Trial `best` patch, a lap slower than that best restarts forever, so
on longer tracks the lap is never filed. Reset that event first:
`python3 tools/rr3_events.py reset character.2.dat character.2.new.dat --event 18130`. Details:
[details/debug-menu-details.md#race-selector-time-trial-times-shared-by-every-race-issue-41](details/debug-menu-details.md#race-selector-time-trial-times-shared-by-every-race-issue-41).

**A best per track and car** (issue #48): `tools/rr3_selector_times.py`
keeps event 18130 but swaps its result record (and ghost) with the one for
the picked track and car, kept in our own file
`files/doc/race_selector_times.dat`. Written, not tested in game:
[race-selector-times.md](race-selector-times.md). Options compared:
[details/debug-menu-details.md#race-selector-a-best-per-track-and-car-issue-48](details/debug-menu-details.md#race-selector-a-best-per-track-and-car-issue-48).

**No menu in online and leaderboard races** (part `menu` v2, issue #635,
anti-cheat, default from 2026-11-10 until v3, not tested in game): the corner
taps do nothing during an OMP match (Race Selector P2P too), any LTS race
(WTT, TTC, community, Seasons rounds) and any Time Trial, career TTs
included (every Time Trial uploads to a leaderboard). That covers the race,
its pause menu (the tweak panel with Win, Player AI, Lose, Restart, Fix Physics
Steps, ...) and its results. Normal career races, every Race Selector race
and all menus outside a race keep the menu. Part `nophysfix` (every build):
the pause panel's **Fix Physics Steps** does nothing, since it gave slow
motion (#613) and stayed on into later races. Part `nowin` (every build,
#606 A8): the pause panel's **Win** does nothing in any race (it finished the
race at once). Part `noplayerai` (every build, #635): the pause panel's
**Player AI** does nothing, since once turned on in a career race it stayed
on into later races, WTT and OMP included. `--menu-version 1` writes the
old menu with no block. Details:
[details/debug-menu-details.md#part-menu-v2-no-menu-in-online-and-leaderboard-races-issue-635](details/debug-menu-details.md#part-menu-v2-no-menu-in-online-and-leaderboard-races-issue-635).

**No ImGui in those races either** (part `menu` v3, issue #1498, anti-cheat,
not tested in game): in the same races
(OMP, online, LTS, Time Trials but the Race Selector's) the ImGui debug
overlay that the pause panel's **Toggle ImGui** turns on is hidden, even
when it was turned on in an earlier race or in the menus, and the game
gets the screen touches. Its Racers window could change a car's top speed,
acceleration, braking and grip during the race, and Time Trial uploads
never show that. ImGui comes back after the race and stays usable in career
and Race Selector races (an override there lasts one race). `--menu-version
2` writes v2 (menu blocked, ImGui not). Details:
[details/debug-menu-details.md#part-menu-v3-imgui-hidden-in-the-same-races-issue-1498](details/debug-menu-details.md#part-menu-v3-imgui-hidden-in-the-same-races-issue-1498).

**No Tweakables in those races either** (part `menu` v4, issue #1498, the
default since 2026-12-07, not tested in game): the Tweakables menu, which
also edits the car's stats, doesn't open in the same races, from the pause
panel or from a hardware keyboard's debug keys. Career and Race Selector
races keep it. `--menu-version 3` writes v3. Details:
[details/debug-menu-details.md#part-menu-v4-no-tweakables-menu-in-the-same-races-issue-1498](details/debug-menu-details.md#part-menu-v4-no-tweakables-menu-in-the-same-races-issue-1498).

**Debug menu limited (public builds):** `rr3_debug_menu.py --limited` shows
only Debug Race Selector, AI, six Character entries (Give driver levels, Clear money & gold, Unlock Everything, Unlock Next Series, Save game, Validate user data) and the Character › Wallet submenu, Web Browser › PRR Website, the Time submenu, Time Trials without Time Penalty (TTC, WTT, EnableLiveDON, Force Version Reset, Force Season Reset, Clear Formula E Signup, Spectating), the whole LTS menu, Quests › Reload jobs data, thirteen Car entries (ALL ONE CAR, RANDOM OPPONENT CARS, ALL HIGH LOD, Load all LODs, Damage, Degrade, Repair, Remove Upgrades From All Cars / From Car, Remove Car, Toggle VIP, Lend Car, Return All Cars), the whole Car Market, five Customisation entries (Unlock All, Lock All, Enable Tyres, Enable Ride Height, Enable Profiles) and the Party Play category. Players can't switch time penalties off. This is
`trim` v15 (issue #1473, 2026-12-06, not tested in game): as v14, but the two bench entries read **One Car: ON/OFF** and **Random Opp: ON/OFF**. In v14 (and the full menu) ALL ONE CAR's text was very large and neither showed ON or OFF: every button sizes its text to fit, and EA's menu has no value for these two ([ai-difficulty-details.md](details/ai-difficulty-details.md#trim-v10-to-v15)) (`--trim-version 14` writes v14). `trim` v14 (issue #1473, 2026-12-06, not tested in game): as v13, plus **Car › ALL ONE CAR** and **Car › RANDOM OPPONENT CARS**, for the AI lap-time bench ([ai-bench.md](ai-bench.md)): ALL ONE CAR gives every AI car your car and takes their stats from it; RANDOM OPPONENT CARS gives each AI car a random car from the whole car list, hidden and unreleased cars included (a car that isn't downloaded fails to load). Both stay on until you switch them off or restart the game; they change career races too. In public builds too (Tom) (`--trim-version 13` writes v13). `trim` v13 (issue #1139, 2026-11-26, not tested in game): as v12, plus **Career › Super Group › [group] › [series] › Reset Events**, and every Set Progress row (Super Group, Early Access, WTT / TTC / LTS) is **reset-only** and reads **Reset Events**: a tap resets that series' events to not raced, whatever the slider says, and never completes them (v8–v12 let the LTS / WTT / TTC rows complete events with the slider). Back up the save first; trophy rewards are probably paid again on the replay (Tom accepts that). [event-progress.md](event-progress.md#from-the-debug-menu-no-pc) (`--trim-version 12` writes v12). `trim` v12 (issue #648, 2026-11-20, not tested in game): as v11, plus the entry's label reads "Add VP: 1,000" (v11's label still showed the slider amount) (`--trim-version 11` writes v11). `trim` v11 (issue #648, 2026-11-20, not tested in game): as v10, but one tap on **Add VP** adds exactly **1,000 VP** (the slider is no longer used; `--trim-version 10` writes v10). `trim` v10 (issue #648, 2026-11-18, not tested in game): as v9, plus **Championships › Season › Round › Add VP** for every round (one tap adds the top slider's share of 10,000 VP to that round; Current VP stays hidden; needs `tools/mods/rr3_vp_listener.py`, or Add VP crashes the game; [add-vp.md](add-vp.md)) (`--trim-version 9` writes v9). `trim` v9 (issue #717, 2026-11-13, not tested in game): as v8, plus the whole **Character › Wallet** submenu (one entry per wallet with Earn Capped, Earn Bonus, Spend, Reset Daily Earn and Use M$ popup, and Clear All; Earn Capped / Earn Bonus give currency, Tom accepts that) (`--trim-version 8` writes v8). `trim` v8 (issue #690, 2026-11-12, not tested in game; the list is the checklist in #683): as v7, but **Time Trials › Time Penalty is hidden** (Allow Time Penalty, Force Time Penalty everywhere: players must not switch penalties off, Tom), and it adds **LTS** (51, 52 and every Community row with its Set Active / Set After End / Claim Rewards / ... actions), the **whole Car Market** (entry 47 and one submenu per car with View Stats, Unlock, Ownership, Set Upgrades, driver and principal XP / levels, tuning, Toggle VIP: any player can own and upgrade any car, Tom accepts that), Quests 48, Car 60, 61, 68, 72, 76, 77 and Customisation 239, 240, 242, 243, 245. Remove Car (72) and Remove Upgrades From All Cars (68) are one-tap losses; back up the save before trying them. v8's list no longer fits v2–v7's filter space, so its filter sits in its own slice (`0xfecc00..0xfed000`) (`--trim-version 7` writes v7). `trim` v7 (issue #590, 2026-11-09, not tested in game): as v6, plus **Clear money & gold** (Character 27: one tap sets R$ and gold to 0, Tom accepts that), **Toggle VIP** (Car 75, as in v2) and the **whole Time Trials menu** (prefix `Time Trials|` instead of `Time Trials|WTT|`; this also shows the Spectating and Time Penalty submenus, five entries added at run time by `0xe2d3b8`, found after v7 was merged, #683) (`--trim-version 6` writes v6). Every entry of the full menu, ticked where v7 shows it: issue #683 (list: `analysis/debug-menu-entries.md`). `trim` v6 (issue #215, 2026-11-07, not tested in game): as v5, but Character also keeps **Give driver levels** (entry 22, a plain entry: one driver level per tap, for a player who wiped their save) and Car no longer shows Remove Upgrades From All Cars, Remove Car and Remove All Cars (68, 72, 73); Remove Upgrades From Car (69) stays (`--trim-version 5` writes v5). `trim` v5 (issue #215, 2026-11-06, not tested in game): as v4, plus **Party Play** (its ten entries, [party-play.md](party-play.md)) and a **`PRR`** category kept for Project Resurrection's own entries (none yet; the offline switch, #309, will go there), so a new entry of ours needs no new `trim` version (`--trim-version 4` writes v4). `trim` v4 (issue #318): as v3 (issue #215), but Unlock Everything and Unlock Next Series sit in a blue **Character › Unlock** submenu, so one stray tap can't apply them (their labels become `Character|Unlock|Everything` / `|Next Series`; `--trim-version 3` writes v3 without the submenu). v2 (`--trim-version 2`, issue #225: the whole Character category, and Car › Toggle VIP) is **confirmed in game** on b47-beta (Tom, 2026-11-02:
every b47-beta tester had exactly the limited menu). b48-alpha has no
`trim` on purpose: alpha builds keep the full menu (#249). v1 (`--trim-version 1`: only
Debug Race Selector, AI and Character) is confirmed in game (b18). The
Character category stays whole in v1 and v2, so Clear local save is still there; v3 hides it.
[ai-difficulty.md](ai-difficulty.md).

**Which entries a lib keeps:** `python3 tools/rr3_debug_menu_entries.py LIB`
(issue #215, read-only, needs `python3 -m pip install unicorn`) lists the
317 static entries (index, handler, label) and whether that lib's menu
gives each a button. It runs the lib's own label setup and its own
AddCheat filter in an emulator, so it works for a full lib and for any
`trim` version. `--kept` lists only the kept entries, `--category Character`
one category, `--runtime` also the label templates the menu adds while it
is built (Wallet, Time submenu, WTT, ...). A runtime entry shows only if
its setup call still runs. On the develified lib with `--limited`, v1
keeps 28 static entries, v2 keeps 38, v3 and v4 keep 15, v5 keeps 25 (Party Play's ten), v6 keeps 23 (v5 minus Car 68, 72, 73, plus Character 22), v7 keeps 29 (v6 plus Character 27, Time Trials 53–56, Car 75), v8, v9 and v10 keep 44 (v7 plus 47, 48, 51, 52, 60, 61, 68, 72, 76, 77, 239, 240, 242, 243, 245; v9's Wallet entries and v10's Add VP entries are added at run time); with `settings@v5` each also shows its two PRR entries (Offline, Pin date). The full list of the 22 Car entries (58–79) is in issue #590. It cannot show how the menu
looks; only a test in game can.

To remove it: `python3 tools/rr3_debug_menu.py patch IN OUT --restore`. On a
lib with `rr3_username.py`, restore that first: the tool refuses to make
part `nosales` develified while its code area (SetupSaleCheats) holds new code.

---

Detailed version: [details/debug-menu-details.md](details/debug-menu-details.md). Every detailed doc is in
[`details/`](details/).
