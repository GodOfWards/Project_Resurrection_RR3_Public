#!/usr/bin/env python3
"""Open EA's built-in debug menu (MainMenuCheatScreen) in libRealRacing3.so
(v14.0.1, arm64, develified build), with AI Skill, the Debug Race Selector
toggle and Time > Override Server Time kept between game starts.
Guides: docs/debug-menu.md (full menu), docs/ai-difficulty.md (--limited).

Two menus:
  full       (default) every category but Sales. For testers and the team.
  --limited  for public builds: only Debug Race Selector, AI, six
             Character entries and the Character > Wallet submenu, Web
             Browser|PRR Website, the Time submenu,
             Time Trials without Time Penalty, LTS, Quests > Reload jobs
             data, thirteen Car entries, the whole Car Market, five
             Customisation entries and Party Play (trim v9: Unlock Everything and
             Unlock Next Series in a blue Character > Unlock submenu, Give
             driver levels and Clear money & gold plain entries, Car keeps
             Toggle VIP; a "PRR|" category kept for our own entries; trim
             v10: Championships > Season > Round > Add VP, v11/v12: 1,000
             VP per tap, v12 also in its label; trim v13: Career > Super
             Group > ... > Reset Events, every Set Progress row reset-only
             and relabelled Reset Events; trim v14: Car > ALL ONE CAR
             and RANDOM OPPONENT CARS for the AI bench; v15: they read
             "One Car: ON/OFF" and "Random Opp: ON/OFF"), so
             players can't reach the other entries (Cloudcell, Test Crash,
             Own All Cars, Give money, Remove Car, ...) nor switch time
             penalties off. v1 confirmed in game (b18, 2026-10-13), v2
             confirmed in game (b47-beta, 2026-11-02); v3 to v15 not tested
             in game.
Both keep AI Skill, Debug Race Selector ON/OFF and Override Server Time in
files/doc/debug_menu_settings.dat (part `settings`),
turn the game's skill recalculation off (part `noskillcalc`), take Hot
Laps and Online Multiplayer Tournament out of the Debug Race Selector (part
`modes`), keep the menu closed, the ImGui debug overlay hidden and Tweakables shut in
OMP, LTS (WTT, TTC) and Time Trial races (part `menu` v4) and remove the pause menu's Fix Physics Steps (part
`nophysfix`), Win (part `nowin`) and Player AI (part `noplayerai`).

How the menu opens: the release lib still contains the developer menu (317
entries, labels built by the static initializer at 0xe19598, handlers
registered by 0xe1d8bc). MainMenuManager creates it at startup (0x14c0244)
and keeps it at manager+0x420. A GuiCheatProtector widget (main menu, pause
menu) opens it: three quick taps near a screen corner, then the Java text
box asks for the password "Ironmint". Every step first checks a "cheats
allowed" byte (+0x561 of the game settings object) that only the eSports demo
mode sets, so normally nothing happens.

The AI category (SetupAiCheats, 0xe29260) has four buttons:
  AI Skill        cycles a global override (0x1f815f0, -1 at every launch)
                  that every AI car reads: None (-1, normal skill) > Dead
                  (-2, AI cars don't drive) > Easy (0) > Hard (100) > None.
  Current Skill   the skill stored for the current series (a map at game
                  state +0x478, keyed by series); a tap adds 10 (0 ... 100,
                  then back to 0; handler 0xa6c790).
  Set skill (N)   sets that stored skill to N = the menu's top slider
                  (widget id 999, menu+0x534) * 100, 0-100 (handler
                  0xa6c8b8). The slider is created by the menu builder
                  itself (0xe274f8), so `trim` keeps it.
  Show Skill in Name  shows each opponent's skill next to its name.

Parts (default: all but `trim`; --limited adds `trim`; --parts picks some):

  menu  (called `open` in the old rr3_ai_menu.py; `open` still works) three
        quick taps in any screen corner open the menu (Tom, 2026-10-28):
    0x10e8dfc  `ldrb w8, [x0, #0x561]` -> `mov w8, #1`: corner taps count.
    0x10e8ab4  skip the Java text box and the password, jump to the
               "already unlocked" path (0x10e8ba4) that opens the menu.
    Versions (`check` knows all four, `patch` writes the latest):
      v4  (issue #1498, Tom 2026-12-07) as v3, and in the same races the
          Tweakables menu doesn't open. Its toggle 0x13bd268 creates it only
          in a race (game state +0x1c0 == 1); 0x13bd298 `ldr w8, [x0,
          #0x1c0]` -> `bl 0xfeea40` (tweak_gate, tools/asm/
          rr3_debug_menu_tweak_gate.s, 4 words, cave 0xfedf4c..0xfeeb98),
          which answers 1 only where menu_gate allows. This closes the
          hardware-keyboard debug keys' route (0x109d3d8, 0x109d410, no
          cheats check); opening Tweakables attaches a DebugCarPerformance
          (stat overrides) to the player's car. The pause panel's Toggle
          Tweakables was already blocked by v2. Closing an open Tweakables
          menu is unchanged. Not tested in game. `--menu-version 3` writes
          v3.
      v3  (issue #1498 A1(b), anti-cheat, Tom 2026-12-07) as v2, and in the
          same races the ImGui debug overlay (Toggle ImGui: Racers window
          with its stat overrides, Attach Debug Performance, ...) is hidden
          and takes no input, even when it was switched on before the race.
          The check runs every frame where ImGui reads its switch:
          0x10fa0bc (main menu bar 0x10fa070) and 0x10fa584 (per-window
          begin 0x10fa53c, which every ImGui window goes through) `orr w8,
          w8, w9` -> `bl 0xfecba0` (imgui_orr), and 0xcd5ee8 (touch handler
          0xcd5e6c, which drops game touches while ImGui is on) `ldrb w8,
          [x8]` -> `bl 0xfecba8` (imgui_ldrb). Both entries return the
          flag unchanged where menu_gate allows and 0 where it blocks. Code:
          tools/asm/rr3_debug_menu_gate_v3.s, v2's menu_gate in 36 words +
          the two entries, the same 41-word slice 0xfecb10..0xfecbb4. The
          switch byte (0x1fa2ba9) is left alone: ImGui comes back after the
          race. Not tested in game. `--menu-version 2` writes v2.
      v2  (issue #635, anti-cheat, Tom 2026-11-10) 0x10e8dfc is `bl
          0xfecb10` (menu_gate, tools/asm/rr3_debug_menu_gate.s, 41 words,
          this tool's slice 0xfecb10..0xfecbb4 of the dead benchmark-table
          function, cave 0xfec9c4..0xfede6c): the taps do nothing during an
          OMP match (OMP state 3..8), an online multiplayer race (mode 24,
          Race Selector P2P too), any LTS race (event stream type 7: WTT,
          TTC, community, Seasons rounds) and any Time Trial (mode 18)
          except the Race Selector's (event 18130). The same handler serves
          the pause menu, whose tweak panel (Win, Player AI, Lose, Restart, Fix
          Physics Steps, ...) the third tap shows, so it is blocked too.
          Menus (no game mode), career races and Race Selector races keep
          the menu. Not tested in game. `--menu-version 1` writes v1.
      v1  0x10e8dfc `mov w8, #1`: the taps count everywhere.

  nowin  (#606 A8, Tom 2026-11-11, every build) the pause tweak panel's
        "Win" button finished the race at once (any race the panel opens in;
        menu v2 already kept it closed in online, LTS and Time Trial races).
        Its action, the member function 0x14e889c (only reference: GOT
        0x1f7aa00, bound by CreatePauseTweaksCheatButtons at 0x14dfb60), now
        returns at once, so the button does nothing:
    0x14e889c  `stp x29, x30, [sp, #-0x20]!` -> `ret`. Not tested in game.

  noplayerai  (issue #635, Tom 2026-11-18, every build) the pause tweak
        panel's "Player AI" toggled tweakable #46 (a byte in the global
        tweakables table [[GOT 0x1f6d670]+0x15d0], reset only at startup);
        every race start reads it (0xc2d804 -> car+0x45b), so turned on in a
        career race it stayed on in a later WTT, TTC or OMP race that menu v2
        keeps the panel closed in. Its std::function body (vtable 0x1edf280)
        now returns at once, so the button does nothing and #46 stays at its
        default:
    0x14e8df8  `sub sp, sp, #0x60` -> `ret`. Not tested in game.

  nophysfix  (issue #635, #613, every build) the pause tweak panel's "Fix
        Physics Steps" (one 16 ms physics step per frame: slow motion below
        62.5 FPS; its flag 0x1f973d8 stayed on until the game restarted)
        does nothing:
    0x14e935c  toggle body `adrp x8, 0x1f6f000` -> `ret`. Not tested in game.

  trim  the menu shows only the entries below, as in the full debug menu;
        every other entry gets no button.
    Versions (`check` knows all fifteen, `patch` writes the latest):
      v15 (issue #1473, Tom 2026-12-06) as v14, with both bench entries
          readable. Every debug button sizes its text to fit its box, so
          EA's short "ALL ONE CAR" came out huge; and EA's menu refresh
          (0xe32728) has no value case for entries 58 and 59, so neither
          showed ON/OFF ("RANDOM OPPONENT CARS: " ended in a bare colon),
          in the full menu either. The refresh's path for the entries up
          to 185 it doesn't handle (0xe330ec `cmp w22, #0x2b`) -> `b
          0xfeeb0c`: new code (tools/asm/rr3_debug_menu_values.s, 21
          words + 4 strings, the last 140 bytes of cave 0xfedf4c..0xfeeb98)
          sets entry 58's text to "One Car: ON/OFF" (byte game+0x16ea1)
          and 59's to "Random Opp: ON/OFF" (game+0x16ea2), then joins the
          refresh where it sets a text (0xe32f20); every other entry goes
          on as before. Labels and filter as v14. Not tested in game.
          `--trim-version 14` writes v14.
      v14 (issue #1473, Tom 2026-12-06; docs/ai-bench.md) as v13, plus
          two Car entries for the AI lap-time bench: ALL ONE CAR (entry
          58, byte game+0x16ea1: every AI car takes the player's car, and
          its stats come from car 0 in OPPONENTS 0xb0b048) and RANDOM
          OPPONENT CARS (59, byte game+0x16ea2: each AI car gets a random
          car from every desc, hidden and unreleased ones too;
          analysis/race-selector-car-pool.md 2.2). Two prefixes, "Car|ALL
          ONE CAR" and "Car|RANDOM OPPONENT CARS", after "Car|Load all
          LODs" in the same list and slice (228 of 256 words). Both
          switches live in the game object, not in a save. Public builds
          get it too (Tom). Not tested in game. `--trim-version 13`
          writes v13.
      v13 (issue #1139, Tom 2026-11-26; analysis/event-replay.md) as v12,
          plus a way to replay completed events. EA's Set Progress rows
          call 0xa6e548(menu, round(top slider x 100), stream): below the
          stream's current % it resets the stream's events, last to first,
          with the game's record reset 0x9b9d84 (best result, time, score,
          completion time -1; completed off, "previously completed" on);
          above it, it auto-completes them. In v13 every Set Progress row
          passes 0 (`fcvtzs w1, s0` -> `mov w1, #0` in the callbacks
          0xe3ff50 Career > Super Group, 0xe40560 Character > Early
          Access, 0xe503c0 WTT / TTC / LTS rows), so a tap resets the
          stream to 0 % and never completes events; their shared label
          (0x3cbaf4, same length) reads "Reset Events". The pairs get
          "Career|Super Group: " + "|Reset Events", so Career > Super
          Group > [group] > [stream] > Reset Events gets a button (its
          Unlock, Make Visible, View, Set Active, Unlock Tier stay
          hidden; Early Access stays hidden). Same pair code; 52 of the
          pair slice's 64 words. Trophy rewards are likely paid again on
          a replay (Tom accepts it); the "new" badge stays off; the full
          menu (no `trim`) keeps the slider and EA's label. Not tested in
          game. `--trim-version 12` writes v12.
      v12 (issue #648, Tom 2026-11-20) as v11, plus the entry's label: it
          read the same slider amount (`bl 0xe3b40c` at 0xa81ba0, label
          "Add VP: [0:n]" built from 0xa81b70), so v11 showed the slider
          amount while a tap added 1,000. The same `mov w0, #1000` there,
          so the entry reads "Add VP: 1,000". Not tested in game.
          `--trim-version 11` writes v11.
      v11 (issue #648, Tom 2026-11-20) as v10, but one tap on Add VP adds
          1,000 VP Other to that round, whatever the slider says: in the
          handler 0xa81a5c, `bl 0xe3b40c` (round(slider x 10,000)) at
          0xa81a98 becomes `mov w0, #1000`. The full menu (no `trim`)
          keeps the slider. Not tested in game. `--trim-version 10` writes
          v10.
      v10 (issue #648, Tom 2026-11-18) as v9, plus Championships >
          Season N > Round M > Add VP for every round: one tap adds
          round(top slider x 10,000) VP Other to that round (handler
          0xa81a5c, add-VP routine 0x9b4848), so players can add the VP a
          re-used event credits to the wrong season (PhilouFox's report).
          Its Current VP rows and Championships > Placeholder stay hidden.
          The menu builder's call 0xe27850 (SetupChampionshipCheats,
          0xa7786c) runs again. The labels hold the season and round
          numbers, so a prefix can't pick Add VP alone: the filter gets a
          second list of (prefix, suffix) pairs, "Championships|Season " +
          "|Add VP", tried when no prefix matched. Same slice as v8/v9 (one
          word differs: the branch to the pairs); the pair check has its
          own slice 0xfed600..0xfed700 (43 of 64 words) of the same cave.
          Needs tools/mods/rr3_vp_listener.py (`problems` says so): without
          it, a tap on Add VP crashes the game (an empty listener). Not
          tested in game. `--trim-version 9` writes v9.
      v9  (issue #717, Tom 2026-11-13) as v8, plus the whole Character >
          Wallet ("Character|Wallet|"): one submenu per wallet (currency)
          with Earn Capped, Earn Bonus, Spend, Reset Daily Earn and Use M$
          popup, and Wallet > Clear All. They are added at run time by the
          menu builder's call 0xe27848 (0xa76e38), which every trim version
          runs. Tom accepts that Earn Capped / Earn Bonus give currency.
          Same code and slice as v8 (0xfecc00..0xfed000); 218 of its 256
          words. Not tested in game. `--trim-version 8` writes v8.
      v8  (issue #690, Tom 2026-11-12; the list ticked in #683) as
          v7, with these changes:
          - Hidden: Time Trials > Time Penalty (Allow Time Penalty, Force
            Time Penalty everywhere, added at run time by 0xe2d3b8), so
            players can't switch penalties off. "Time Trials|" becomes
            the full labels of the other Time Trials entries: 53
            EnableLiveDON, 54 Force Version Reset, 55 Force Season Reset,
            56 Clear Formula E Signup, and the prefixes "Time
            Trials|WTT|", "|TTC|" and "|Spectating|".
          - Added: the whole LTS menu ("LTS|": 51 Default Schedule, 52
            Reload Ui Descriptions, and the Community rows of 0xe2ea74,
            each with its Set Before Start / Set Active / Set After End /
            Claim Rewards / ... actions); Quests 48 Reload jobs data; Car
            60 ALL HIGH LOD, 61 Load all LODs, 68 Remove Upgrades From All
            Cars, 72 Remove Car, 76 Lend Car, 77 Return All Cars;
            Customisation 239 Unlock All, 240 Lock All, 242 Enable Tyres,
            243 Enable Ride Height, 245 Enable Profiles.
          - Added: the whole Car Market ("Car Market|"): entry 47 New This
            Update > View All, and the per-car submenus that 0xe28974 adds
            (one per car, per Car Market group and under New This Update;
            each with View Stats, Unlock, Ownership, View In Market, Set
            Upgrades, Set Driver, Add Driver XP, Set Driver Level, Add
            Principal XP, Set Principal Level, Tuning Event, Set Tuning,
            Toggle VIP). Its menu builder call 0xe27838 runs again
            (develified `bl`). "Car Market By Version|", which the same
            call adds, stays hidden.
          Tom accepts the progress skips and one-tap losses these allow
          (own and upgrade any car, LTS clock and rewards, Remove Car).
          The list no longer fits v2-v7's slice: v8's filter (same code,
          214 words) is at 0xfecc00, its own slice 0xfecc00..0xfed000 of
          the dead benchmark-table function (cave 0xfec9c4..0xfede6c);
          the hook at 0xe266d8 branches there and 0x1584104.. stays
          develified. Not tested in game. `--trim-version 7` writes v7.
      v7  (issue #590, Tom 2026-11-09) as v6, plus three changes:
          Character keeps Clear money & gold (entry 27, full label
          "Character|Clear money & gold"; one tap sets R$ and gold to 0),
          the whole Time Trials menu ("Time Trials|" instead of "Time
          Trials|WTT|": static 53-56 EnableLiveDON, Force Version Reset,
          Force Season Reset, Clear Formula E Signup, plus TTC added by
          0xe2ea74) and Car keeps Toggle VIP again (75, as in v2). Six
          static entries more than v6: 29, or 31 with settings v5's two
          PRR entries (Offline, Pin date). Same code and slice; 97 of the
          slice's 128 words. Not tested in game. `--trim-version 6` writes v6.
      v6  (issue #215, Tom 2026-11-07) as v5, but Character also keeps
          Give driver levels (entry 22, full label "Character|Give driver
          levels", a plain entry: one driver level per tap) and Car drops
          Remove Upgrades From All Cars (68), Remove Car (72) and Remove All
          Cars (73): Car keeps Damage, Degrade, Repair Car and Remove
          Upgrades From Car (64, 65, 66, 69). 23 static entries kept (v5:
          25). Same code and slice; 87 of the slice's 128 words. Not tested
          in game. `--trim-version 5` writes v5.
      v5  (issue #215, Tom 2026-11-06) as v4, plus two prefixes: "Party
          Play|" (the ten static Party Play entries 256-265: Force 1/2/3/4/
          Zero/Num/Max Players, Force AI Drivers, Enable AI Opponents, AI
          Opponent Count; #126/#145) and "PRR|", a category kept for
          Project Resurrection's own entries (offline switch #309, ...),
          so a new entry of ours needs no new trim version. No label starts
          with "PRR|" yet. Same code and slice; 97 of the slice's 128 words.
          Not tested in game. `--trim-version 4` writes v4.
      v4  (issue #318) as v3, plus Unlock Everything and Unlock Next Series
          move into a blue Character > Unlock submenu, so one stray tap
          can't apply them: in each label the space after "Unlock" becomes
          "|" (.rodata 0x473908, 0x4631b8; same length). Filter prefix
          "Character|Unlock|". Not tested in game. `--trim-version 3` writes v3.
      v3  (issue #215) as v2, same code and slice, but for a "legit" run
          Character keeps four full labels only: Unlock Everything, Unlock
          Next Series, Save game, Validate user data (Unlock + Own
          Everything, Own All Cars, Give XP / levels / money / gold, Clear
          local save, Wallet, Early Access, ... stay hidden), and
          Car|Toggle VIP is dropped (seven Car entries). Not tested in game.
          `--trim-version 2` writes v2.
      v2  (issue #225) keeps labels starting with "AI|", "Character|",
          "Debug Race Selector", "Web Browser|PRR" (rr3_prr_login.py),
          "Time|" (the whole Time submenu: Override Server Time, Force
          Unreliable, Add/Remove Days/Hours/Minutes/Seconds, Reset),
          "Time Trials|WTT|" (WTT only) and eight full Car labels: Damage
          Car, Degrade Car, Repair Car, Remove Upgrades From All Cars,
          Remove Upgrades From Car, Remove Car, Remove All Cars, Toggle VIP.
          The filter is at 0x1584104, this tool's slice 0x1584104..0x1584304
          of the dead physics-state compare (cave 0x1583704..0x15846a8), so
          v2 doesn't need `nosales`; 0xe2f40c stays develified. The menu
          builder's calls 0xe27878 (Time, 0xe2b174) and 0xe278b0 (Time Trials
          TTC/WTT, 0xe2ea74) run again; the filter hides what they add but
          Time| and Time Trials|WTT|. The Car and Override Server Time /
          Force Unreliable entries are static entries. Not tested in game.
      v1  AI|, Character| and Debug Race Selector only, filter at 0xe2f40c
          in SetupSaleCheats (b18 and later limited builds).
          `--trim-version 1` writes it. The text below is v1.
    0xe266d8   first instruction of the add-entry function (AddCheat: menu,
               label, handler; returns the entry's index) -> `b 0xe2f40c`
               (filter, tools/asm/rr3_debug_menu_filter.s). Labels starting with
               "AI|", "Character|" or "Debug Race Selector" are added as
               usual; others only take their index (menu+0x4e8 still goes
               up, so all indexes match the full menu) and get no button.
               Their slot in the button list (menu+0x450) stays empty, which
               every reader of it checks. The 317 static entries (0xe1d8bc)
               and the handler wiring (0xe1db64) run unchanged.
    0xe27838.. in the menu builder (0xe27700), the Setup*Cheats calls with no
               AI or Character entry (Car Market, Rec Packs, Championship,
               Tutorial, Metagame, Balance Pass, Time, Championships,
               Cloudcell, Daily Rewards, Time Trials, OMP, LTS, MTX)
               become nop, and so does the macro buttons call (0xe278cc):
               RUN MACRO replays entries by index from cheat_macro.bin.
               Still called: 0xe27830 (Character|Early Access|Streams, also
               Career groups, hidden), 0xe27848 (Character|Wallet),
               SetupAiCheats (0xe27860) and 0xe278a0 (Character|Clear
               purchased packs, plus other hidden entries). Needs `nosales`
               (the filter code sits in SetupSaleCheats).

  nosales  the menu builder no longer calls SetupSaleCheats (0xe2f2b4), so
        its code is free for the new code of `settings` and `trim`. Only the
        Sales category (store sale cheats, no use offline) disappears.
    0xe278c0   `bl 0xe2f2b4` -> nop. It is the only branch into that code and
               no pointer or relocation points into it (checked on b10).
    `--restore` of `nosales` is refused while any byte of SetupSaleCheats
    (0xe2f2b4..0xe2f70c) is not back to develified: the menu builder would run our code
    (`settings`, `trim`, rr3_username.py) as SetupSaleCheats. Restore those
    first.

  race  turning Debug Race Selector ON shows the white Sigma button on
        the career hub and the selector screen stays open:
    0xd9bfe8, 0xdb6e20, 0xd983b0  `bl 0x10e87c4` (cheats allowed?) -> `mov w0, #1`.

  settings  AI Skill, the Debug Race Selector toggle and Time > Override
        Server Time are kept between game starts in our own file,
        files/doc/debug_menu_settings.dat (next to character.2.dat), so the
        game's saves are never touched. 20 bytes, little-endian: magic
        "RRDM", version 3, AI Skill override, Race Selector (0/1), Override
        Server Time (0/1). Override Server Time is YES unless the file
        holds NO (issue #195: no file or a v1/v2 file gives YES). A saved
        Dead loads as None (v3, issue #168): Dead also stops other players'
        cars in Online Multiplayer, so it lasts one game start only (v6,
        #911: v3-v5 also reset it at the next profile save). New
        code from tools/asm/rr3_debug_menu_settings.s, placed in
        SetupSaleCheats (0xe2f2b4 and 0xe2f6cc), which `nosales` leaves
        unreachable; needs `nosales` (works with or without `trim`). The
        `trim` filter code follows it at 0xe2f40c.
    0xbd3b74   AI Skill setter (0xbd3b68), `ret` -> `b 0xe2f2b4`
               (settings_save): after the setter's own store, write the file
               (fopen "w" / fwrite / fclose; path = doc folder getter
               0x12a57f0 + name, via snprintf).
    0xa685e8   Debug Race Selector handler (0xa685c4, flag 0x1f9d460), menu
               refresh `bl 0xe32728` -> `bl 0xe2f6cc` (toggle_saved): write
               the file, then the refresh.
    0xa6885c   Override Server Time handler (0xa68848, flag 0x1fb5520), tail
               call `b 0xe32728` -> `b 0xe2f6cc` (toggle_saved).
    0x12f1c0c  last `ret` of the profile load/save function 0x12f1130 ->
               `b 0xe2f2fc` (settings_load): read the file if it exists and
               has the magic, set AI Skill, the toggle (if the file has it)
               and Override Server Time (YES if the file lacks it), return 1
               as before. Only used as a "storage is ready" moment; the
               profile itself is not read or changed.
    Versions (`check` knows all nine, `patch` writes the latest):
      v9  (issue #957, Tom 2026-11-23) as v8, but the new soundtrack
          shuffles too: with PRR|Old soundtrack OFF every race queues all
          12 of EA's race songs (9 Ryan Kurt, 3 Formula E, on every track),
          shuffled, instead of the track's 3. Based on PhilouFox's
          race-music mod (same call, 0x10af030); re-made by Project
          Resurrection. Only .cave_music changes (race_music, the tables;
          0x9876c8..0x987cd4). Default still the old soundtrack. Not tested
          in game. `--settings-version 8` writes v8.
      v8  (issue #957) as v7, plus a fourth PRR entry, the soundtrack:
            PRR|Old soundtrack:   static entry 216 (was "System|Simulate
              Track Load Fail: ", 33 characters, label 0x473990); its .bss
              byte (0x1fb56a0, GOT 0x1f6e560) is 0 = old (2013) soundtrack,
              1 = new, so a start plays the old songs before the settings
              load; its refresh compare 0xe33974 `cmp w10, #0` -> `#1`
              shows ON at 0. The file keeps flags bit 3 = old soundtrack
              OFF. Handler end 0xa67154 -> b 0xe2f6cc (toggle_saved); its
              two game readers in track load (0x14297c8, 0x1429a94) -> mov
              w8, #0 (no simulated load failure).
          Song choice, code in .cave_music (0x9876c8..0x987ae4, the zero
          padding between .eh_frame and .text): garage 0x10b3a64 (menu
          song when old), loading 0x10b3b04 (LoadingScreen_EA.mp3 when
          new), intro film 0x10b3c74 (2013/IntroCinematic.mp3 when old):
          `add x1, x1, #lo` -> bl pick_*; race music 0x10af030 `bl
          0x10a2738` -> b race_music (old: the 13 old race songs shuffled
          and queued; the same word as PhilouFox's race-music mod). The
          menu and intro logos songs never change. Two words of v7's
          log_fill/log_load (0xfed810, 0xfed844) branch to the new code.
          Same file version (4). Not tested in game. `--settings-version
          7` writes v7.
      v7  (issue #904) as v6, plus a third PRR entry, the game log switch
          for log-dex (tools/rr3_log_dex.py v2+):
            PRR|Log (restart):    static entry 204 (was "System|Show Info
              Log ", 21 characters); its .bss byte (GOT 0x1f6e5c0) is 1 =
              log ON. The file keeps flags bit 2 = log OFF (+20), so no
              file or an older one means ON; PrrLog reads that bit at the
              next start. Handler end 0xa690e0 -> b 0xe2f6cc
              (toggle_saved); the byte's game reader, EA's info logger
              (0x109fa60 in 0x109fa18, 911 callers), -> mov w8, #0, so EA's
              info lines stay off. v6's code changes in two words (0xe2f3e4
              -> bl log_load, 0xe2f42c -> b log_fill); log_fill and
              log_load go to 0xfed800 (19 words). Same file version (4).
              Not tested in game. `--settings-version 6` writes v6.
      v6  (issue #911) as v5, but a saved Dead leaves AI Skill as it is
          instead of writing None: settings_load also runs after every
          profile save (0x12f1130 is called from SaveManager's save path
          0x13a2038), so v3-v5 turned a Dead set in the menu into None at
          the next save, before the race (b39..b57: Dead never held into a
          career race). At start AI Skill is None, so a saved Dead still
          starts as None (#168). One word, 0xe2f378: `csinv w9, w9, wzr,
          ne` -> `b.eq 0xe2f384`. Not tested in game. `--settings-version
          5` writes v5.
      v5  (issue #309) as v4, plus two Project Resurrection entries in
          the PRR category, kept in a 28-byte file (version 4; +20 flags,
          +24 pinned time):
            PRR|Offline (restart):  static entry 196 (was "System|GameText
              Errors: "); its .bss byte (GOT 0x1f6e5e0) is the offline flag
              tools/rr3_offline.py reads. Handler end 0xa6a930 -> b 0xe2f6cc
              (toggle_saved); its game reader 0x106ca1c -> mov w8, #0.
            PRR|Pin date (restart): static entry 186 (was "Crew|Disp Random
              Timer: "); byte GOT 0x1f6e6b8. Handler `ret` 0xa7116c -> b
              0xfecac4 (pin_saved: turning it on saves the game's time,
              time(NULL) + Server Time Offset when Override Server Time is
              on, then the menu refresh); game reader 0x14ff74c -> mov w8, #0.
          At start, Offline and Pin date both on: Override Server Time YES
          and Server Time Offset = pinned time - time(NULL), so the game's
          clock (0x14163f4) starts at the pinned time every start. The
          pinned time lives in the file only; a save keeps it unless Pin
          date was just turned on. Code: 0xe2f2b4..0xe2f478 (also trim v1's
          slice: refused with trim v1), 0xe2f6cc, pin_saved 0xfecac4 and
          open_file 0x1bac904. Load hook 0x12f1c0c -> b 0xe2f320. Not
          tested in game.
      v4  as v3, plus Override Server Time (YES unless saved NO); 20-byte
          file (version 3). Hooks 0xbd3b74 and 0xa685e8 instead of v1-v3's
          0xbd3b68 (cave_set) and 0xa685e4 (race_toggle). Not tested in game.
      v3  as v2, but a saved AI Skill Dead (-2) loads as None (-1). Same
          file (version 2). b39..b42. `--settings-version 3` writes it.
      v2  AI Skill + Race Selector, 16-byte file; also reads a v1 file
          (toggle OFF). b35..b37. `--settings-version 2` writes it.
      v1  AI Skill only, 12-byte file (b23). `--settings-version 1` writes
          it, for testing. v1 reads the first 12 bytes of a v2 file.

  noskillcalc  the game's skill recalculation after each race starts off, so
        a skill set with Set skill stays (Tom's decision 2026-10-13: always
        off in AI builds). Skill manager constructor 0x133869c:
    0x13386cc  `mov w11, #0x101` -> `mov w11, #0x1` (strh at 0x13386f0 then
               leaves byte +0x5, "Skill Calculation", at 0; 0xf4c338 skips the
               update when it is 0).

  modes  (issue #40, v1, every build) the Debug Race Selector no longer
        offers Hot Laps (mode 11, crashes on the loading screen) or Online
        Multiplayer Tournament (mode 12): EA removed both modes
        (game_DoSetupGameMode only logs "... Mode No Longer Supported").
        Not tested in game. Both selector UIs read one 31-entry mode table
        (.data VA 0x1f80b20, file 0x1f7eb20) by index:
    file 0x1f7eb50  table slots 12..30: 11 and 12 taken out, the rest moved up,
               16 (Sandbox, the list's first mode) in the two freed slots at the end.
    0x9f6ff0   ImGui "Select Mode:" combo (DebugRaceSelectorUI): loops 29
               entries, not 31.
    0xd98a04, 0xd98a0c, 0xd98a20, 0xd98a28  DebugRaceSelectScreen (the
               screen the Sigma button opens): row vector 29 entries, not 31.
    0xd98a80..0xd98ac0  its fill loop (mode 0..30, entry indexOf(mode)): the
               same 16 instructions reordered, indexOf first, and a mode not
               in the table (indexOf -1) is skipped before any string is
               made. Without this it would write in front of the vector.
    0x9f4e30   the DebugRaceSelect.2.cfg loader's `bl fclose` -> `bl
               0x1bac8f0` (cave, zero padding): a saved mode index >= 29
               (unsigned) becomes 0, then fclose. Start Race launches the
               mode of the saved index, which nothing else checks.

Usage:
  rr3_debug_menu.py check LIB
  rr3_debug_menu.py patch IN OUT [--limited] [--parts menu,nosales,trim,settings,race,noskillcalc,modes,nophysfix,nowin,
                    noplayerai]
                    [--menu-version {1,2}] [--settings-version {1,...,7}] [--trim-version {1,...,15}] [--restore]
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
The default full menu is build b23's menu; `--limited` is b18's. The older
full menu without persistence (b10, b12; the old rr3_debug_menu.py) is
`--parts menu,race`. To turn a full-menu lib into a limited one: `--parts trim`.
"""
import argparse
import gzip
import hashlib
import struct
import sys

NOP = 0xD503201F
# SetupSaleCheats, where `settings`, `trim` and rr3_username.py put new code,
# and the sha256 of its develified bytes.
SALES_FN = (0xE2F2B4, 0xE2F70C)
SALES_FN_SHA256 = "a05a3e3843493ec57a2aaaa92c63e77dcfe7a8d11a39b385caafcf71514271cd"
# Code caves this tool writes in need these (tables/lib-code-caves.csv,
# checked by rr3_patch_sites.py check); main() refuses the parts without it.
REQUIRES = ["rr3_debug_menu.py nosales"]
# Calls in the menu builder that part "trim" turns into nop: every
# Setup*Cheats with no AI or Character entry, and the macro buttons; develified
# `bl` words. Kept: 0xe27830 (0xe2795c, Character|Early Access|Streams),
# 0xe27848 (0xa76e38, Character|Wallet), 0xe27860 (SetupAiCheats), 0xe278a0
# (0xe2d3b8, Character|Clear purchased packs). The SetupSaleCheats call
# (0xe278c0) is part "nosales".
SKIPPED_CALLS = [
    (0xE27838, 0x9400044F), (0xE27840, 0x940005A3),
    (0xE27850, 0x97F14007), (0xE27858, 0x97F140F0),
    (0xE27868, 0x940009E4), (0xE27870, 0x94000D8B), (0xE27878, 0x94000E3F),
    (0xE27880, 0x940010C5), (0xE27888, 0x94001499), (0xE27890, 0x940014E3),
    (0xE27898, 0x94001675), (0xE278A8, 0x94001B49),
    (0xE278B0, 0x94001C71), (0xE278B8, 0x97F13C6C),
    (0xE278CC, 0x94001F90),  # macro buttons
]

# New code for part "settings": tools/asm/rr3_debug_menu_settings.s (v4), linked
# for 0xe2f2b4 and 0xe2f6cc (build line in that file); v1, v2 and v3 are in git
# history.
# CAVE_DEVELIFIED / GAP_DEVELIFIED = the SetupSaleCheats words they replace.
CAVE_DEVELIFIED = (
    0xD103C3FF, 0xA90A7BFD, 0xF9005BF9, 0xA90C5FF8, 0xA90D57F6, 0xA90E4FF4,
    0x910283FD, 0xD53BD058, 0xF940170A, 0x528C2A6B, 0x52800188, 0x910063E9,
    0x72ACAD8B, 0x528F8E6C, 0x910063E1, 0xAA0003F3, 0xB2400139, 0xF81F83AA,
    0x390063E8, 0xB80193EB, 0x7801D3EC, 0x39007FFF, 0x94002190, 0x394063E8,
    0xA9422BE9, 0xA9007FFF, 0xF9000BFF, 0xD341FD0B, 0x7200011F, 0x9A890174,
    0x91006288, 0x9A8A0335, 0xB100411F, 0x54001E62, 0xF100591F, 0x540000C8,
    0x531F7A88, 0x910003E9, 0x390003E8, 0xB2400136, 0x1400000A, 0x9100A288,
    0x927CED17, 0xAA1703E0, 0x943FA1F7, 0xAA0003F6, 0xB24002E8, 0xA90083F4,
    0xF90003E8, 0xB40000B4, 0xAA1603E0, 0xAA1503E1, 0xAA1403E2, 0x943FA21E,
    0xB0FFB2A1, 0x9123D821, 0x910003E0, 0x52800302, 0x38346ADF, 0x941E87AF,
    0xD0008268, 0xD000826A, 0x9105E108, 0xD10103A9, 0x9107E14A, 0x9100C3F4,
    0x910003E1, 0xD10103A2, 0x9100C3E3, 0xAA1303E0, 0xA93C4FA8, 0xF81E03A9,
    0xF9001BEA, 0xF9002BF4, 0x94000187, 0xF9402BE0, 0xEB00029F, 0x540000A0,
    0xB40000E0, 0xF9400008, 0xF9401508, 0x14000003, 0xF9400008, 0xF9401108,
    0xD63F0100, 0xF85E03A0,
)
CAVE_V1 = (
    0x90008A08, 0xF9465508, 0xB9000100, 0x14000025, 0xA9AD7BFD, 0x910003FD,
    0x9100C3E0, 0x9400003D, 0x9100C3E0, 0xF0FFAFE1, 0x911FF821, 0x943FA280,
    0xB4000320, 0xF9000BE0, 0xAA0003E3, 0x910063E0, 0xD2800021, 0xD2800182,
    0x943FA2E9, 0xF90017E0, 0xF9400BE0, 0x943FA27A, 0xF94017E0, 0xF100301F,
    0x540001A1, 0xB9401BE8, 0x528A4A49, 0x72A9A889, 0x6B09011F, 0x54000101,
    0xB9401FE8, 0x7100051F, 0x540000AB, 0xB94023E9, 0x90008A08, 0xF9465508,
    0xB9000109, 0x52800020, 0xA8D37BFD, 0xD65F03C0, 0xA9AD7BFD, 0x910003FD,
    0x9100C3E0, 0x94000019, 0x9100C3E0, 0xB0FFAEA1, 0x91336821, 0x943FA25C,
    0xB4000240, 0xF9000BE0, 0x528A4A48, 0x72A9A888, 0xB9001BE8, 0x52800028,
    0xB9001FE8, 0x90008A08, 0xF9465508, 0xB9400108, 0xB90023E8, 0xAA0003E3,
    0x910063E0, 0xD2800021, 0xD2800182, 0x943FA274, 0xF9400BE0, 0x943FA24E,
    0xA8D37BFD, 0xD65F03C0, 0xA9BE7BFD, 0x910003FD, 0xF9000BE0, 0x9411D908,
    0xAA0003E3, 0xF9400BE0, 0xD2802001, 0x10000082, 0x943FA913, 0xA8C27BFD,
    0xD65F03C0, 0x65647325, 0x5F677562, 0x756E656D, 0x7465735F, 0x676E6974,
    0x61642E73, 0x00000074,
)
CAVE_V4 = (
    0xA9BC7BFD, 0x910003FD, 0x910063E0, 0x94000038, 0xB0FFAEA1, 0x91336821,
    0x94000041, 0xB4000120, 0xF9000BE0, 0xAA0003E3, 0x910063E0, 0xD2800021,
    0xD2800282, 0x943FA2A6, 0xF9400BE0, 0x943FA280, 0xA8C47BFD, 0xD65F03C0,
    0xA9BC7BFD, 0x910003FD, 0x910063E0, 0x94000026, 0x52800028, 0xB9002BE8,
    0xF0FFAFE1, 0x911FF821, 0x9400002D, 0xB4000120, 0xF9000BE0, 0xAA0003E3,
    0x910063E0, 0xD2800021, 0xD2800282, 0x943FA2DA, 0xF9400BE0, 0x943FA26C,
    0xB9401BE8, 0x18001D8B, 0xB9402BE9, 0x7100013F, 0x1A9F07E9, 0x6B0B011F,
    0x1A9F0529, 0xD00089EA, 0xF9467D48, 0x39000109, 0x54000141, 0x29442FE9,
    0x3100093F, 0x5A9F1129, 0xF9565548, 0xB9000109, 0x7100017F, 0x1A9F07EB,
    0xF94ACD48, 0x3900010B, 0x52800020, 0xA8C47BFD, 0xD65F03C0, 0x58001AC8,
    0xF9000008, 0xD00089E9, 0xF9565528, 0xB9400108, 0xF94ACD2A, 0x3940014A,
    0x29012808, 0xF9467D2A, 0x3940014A, 0xB900100A, 0xD65F03C0, 0xA9AE7BFD,
    0x910003FD, 0xF9000BE1, 0x9411D905, 0xAA0003E3, 0x910083E0, 0xD2802001,
    0x10001782, 0x943FA910, 0x910083E0, 0xF9400BE1, 0x943FA239, 0xA8D27BFD,
    0xD65F03C0,
) + CAVE_DEVELIFIED[85:]                                    # 0xe2f408 stays develified
# v3: AI Skill + Race Selector, a saved Dead loads as None.
CAVE_V3 = (
    0x90008A08, 0xF9465508, 0xB9000100, 0x1400002B, 0xA9BC7BFD, 0x910003FD,
    0xF0FFAFE1, 0x911FF821, 0x94000040, 0xB4000440, 0xF9000BE0, 0xAA0003E3,
    0x910063E0, 0xD2800021, 0xD2800202, 0x943FA2EC, 0xF9001BE0, 0xF9400BE0,
    0x943FA27D, 0xF9401BE0, 0xF100301F, 0x540002C3, 0xB9401BE8, 0x528A4A49,
    0x72A9A889, 0x6B09011F, 0x54000221, 0xB9401FE8, 0x7100051F, 0x540001CB,
    0xB94023E9, 0x3100093F, 0x5A9F1129, 0xF00089EA, 0xF94E5548, 0xB9000109,
    0xF100401F, 0x540000C3, 0xB94027E9, 0x7100013F, 0x1A9F07E9, 0xF942CD48,
    0x39000109, 0x52800020, 0xA8C47BFD, 0xD65F03C0, 0xA9BC7BFD, 0x910003FD,
    0xB0FFAEA1, 0x91336821, 0x94000016, 0xB4000260, 0xF9000BE0, 0xD28A4A48,
    0xF2A9A888, 0xF2C00048, 0xF9000FE8, 0xF00089E9, 0xF94E5528, 0xB9400108,
    0xF942CD29, 0x39400129, 0x290427E8, 0xAA0003E3, 0x910063E0, 0xD2800021,
    0xD2800202, 0x943FA270, 0xF9400BE0, 0x943FA24A, 0xA8C47BFD, 0xD65F03C0,
    0xA9AE7BFD, 0x910003FD, 0xF9000BE1, 0x9411D904, 0xAA0003E3, 0x910083E0,
    0xD2802001, 0x10001762, 0x943FA90F, 0x910083E0, 0xF9400BE1, 0x943FA238,
    0xA8D27BFD, 0xD65F03C0,
)
# v2: as v3, but a saved Dead (-2) loads as Dead.
CAVE_V2 = (
    0x90008A08, 0xF9465508, 0xB9000100, 0x1400002A, 0xA9BC7BFD, 0x910003FD,
    0xF0FFAFE1, 0x911FF821, 0x94000040, 0xB4000420, 0xF9000BE0, 0xAA0003E3,
    0x910063E0, 0xD2800021, 0xD2800202, 0x943FA2EC, 0xF9001BE0, 0xF9400BE0,
    0x943FA27D, 0xF9401BE0, 0xF100301F, 0x540002A3, 0xB9401BE8, 0x528A4A49,
    0x72A9A889, 0x6B09011F, 0x54000201, 0xB9401FE8, 0x7100051F, 0x540001AB,
    0xB94023E9, 0x90008A08, 0xF9465508, 0xB9000109, 0xF100401F, 0x540000E3,
    0xB94027E9, 0x7100013F, 0x1A9F07E9, 0xF00089E8, 0xF942CD08, 0x39000109,
    0x52800020, 0xA8C47BFD, 0xD65F03C0, 0xA9BC7BFD, 0x910003FD, 0xB0FFAEA1,
    0x91336821, 0x94000017, 0xB4000280, 0xF9000BE0, 0xD28A4A48, 0xF2A9A888,
    0xF2C00048, 0xF9000FE8, 0x90008A08, 0xF9465508, 0xB9400108, 0xF00089E9,
    0xF942CD29, 0x39400129, 0x290427E8, 0xAA0003E3, 0x910063E0, 0xD2800021,
    0xD2800202, 0x943FA270, 0xF9400BE0, 0x943FA24A, 0xA8C47BFD, 0xD65F03C0,
    0xA9AE7BFD, 0x910003FD, 0xF9000BE1, 0x9411D904, 0xAA0003E3, 0x910083E0,
    0xD2802001, 0x10001762, 0x943FA90F, 0x910083E0, 0xF9400BE1, 0x943FA238,
    0xA8D27BFD, 0xD65F03C0,
)
# 0xe2f6cc..0xe2f6f8: race_toggle and the path string (v2 and v3);
# 0xe2f6cc..0xe2f700: toggle_saved, the path string and record_head (v4).
GAP_DEVELIFIED = (
    0xA94A7BFD, 0x9103C3FF, 0xD65F03C0, 0xF9400BE0, 0x943FA11D, 0x394063E8,
    0x3607FE48, 0xF94017E0, 0x943FA119, 0xF9401708, 0xF85F83A9, 0xEB09011F,
    0x54FFFE00,
)
GAP_V4 = (
    0xA9BF7BE0, 0x97FFFEF9, 0xA8C17BE0, 0x14000C14, 0x65647325, 0x5F677562,
    0x756E656D, 0x7465735F, 0x676E6974, 0x61642E73, 0x00000074, 0x4D445252,
    0x00000003,
)
GAP_V3 = (
    0x39000109, 0x97FFFF27, 0xAA1303E0, 0x17F0E3C4, 0x65647325, 0x5F677562,
    0x756E656D, 0x7465735F, 0x676E6974, 0x61642E73, 0x00000074,
)
GAP_V2 = (
    0x39000109, 0x97FFFF26, 0xAA1303E0, 0x17F0E3C4, 0x65647325, 0x5F677562,
    0x756E656D, 0x7465735F, 0x676E6974, 0x61642E73, 0x00000074,
)
SETTINGS_HOOKS = [
    (0xBD3B68, (0x90009CE8,), (0x14096DD3,)),               # adrp x8 -> b 0xe2f2b4 (cave_set)
    (0x12F1C0C, (0xD65F03C0,), (0x17ECF5AE,)),              # ret -> b 0xe2f2c4 (settings_load)
]
SETTINGS_HOOKS_V4 = [
    (0xBD3B74, (0xD65F03C0,), (0x14096DD0,)),               # AI Skill setter: ret -> b 0xe2f2b4 (settings_save)
    (0x12F1C0C, (0xD65F03C0,), (0x17ECF5BC,)),              # ret -> b 0xe2f2fc (settings_load)
    (0xA685E8, (0x940F2850,), (0x940F1C39,)),               # race toggle: bl 0xe32728 -> bl 0xe2f6cc (toggle_saved)
    (0xA6885C, (0x140F27B3,), (0x140F1B9C,)),               # server time toggle: b 0xe32728 -> b 0xe2f6cc
]

# Part "settings" v5 (issue #309): tools/asm/rr3_debug_menu_settings.s linked
# for 0xe2f2b4 (113 words, up to 0xe2f478: v5 also uses trim v1's slice, so
# the two can't go together), 0xe2f6cc (13 words), 0xfecac4 (pin_saved, 19
# words, this tool's slice 0xfecac4..0xfecb44 of the dead benchmark-table
# function, cave 0xfec9c4..0xfede6c) and 0x1bac904 (open_file, 15 words, the zero padding
# after the `modes` clamp, cave 0x1bac8f0). File: 28 bytes, version 4 (+20
# flags: bit 0 Offline, bit 1 Pin date; +24 pinned time).
CAVE_V5_DEVELIFIED = CAVE_DEVELIFIED + (                   # = FILTER_DEVELIFIED[:27] (checked below)
    0xD10103A8, 0xEB00011F, 0x540000A0, 0xB40000E0, 0xF9400008, 0xF9401508,
    0x14000003, 0xF9400008, 0xF9401108, 0xD63F0100, 0x394003E8, 0x36000068,
    0xF9400BE0, 0x943FA1C4, 0x394063E8, 0xA9422BE9, 0xA9007FFF, 0xF9000BFF,
    0xD341FD0B, 0x7200011F, 0x9A890174, 0x91006288, 0x9A8A0335, 0xB100411F,
    0x540014C2, 0xF100591F, 0x540000C8,
)
CAVE_V5 = (
    0x52800001, 0xA9BC7BFD, 0x910003FD, 0xB90017E1, 0xA901FFFF, 0xA902FFFF,
    0x910063E0, 0x94000059, 0x910063E0, 0x94000046, 0xB94017E1, 0x34000041,
    0xB90033E1, 0xB0FFAEA1, 0x91336821, 0x9435F585, 0xB4000120, 0xF9000BE0,
    0xAA0003E3, 0x910063E0, 0xD2800021, 0xD2800382, 0x943FA29D, 0xF9400BE0,
    0x943FA277, 0xA8C47BFD, 0xD65F03C0, 0xA9BC7BFD, 0x910003FD, 0x910063E0,
    0x94000031, 0x52800028, 0xB9002BE8, 0x2905FFFF, 0x910063E0, 0x9400003D,
    0xB9401BE8, 0x18001D8B, 0xB9402BE9, 0x7100013F, 0x1A9F07E9, 0x6B0B011F,
    0x1A9F0529, 0xD00089EA, 0xF9467D48, 0x39000109, 0x540003C1, 0x29442FE9,
    0x3100093F, 0x5A9F1129, 0xF9565548, 0xB9000109, 0x7100017F, 0x1A9F07EB,
    0xF94ACD48, 0x3900010B, 0x2945AFE9, 0x1200012C, 0x5301052D, 0xF94AF148,
    0x3900010C, 0xF94B5D48, 0x3900010D, 0x6A0D019F, 0x54000180, 0xB90013EB,
    0xD2800000, 0x943FA22C, 0xB94013EB, 0x4B00016B, 0xD00089EA, 0xF94ADD48,
    0xB900010B, 0xF9467D48, 0x52800029, 0x39000109, 0x52800020, 0xA8C47BFD,
    0xD65F03C0, 0x58001848, 0xF9000008, 0xD00089E9, 0xF9565528, 0xB9400108,
    0xF94ACD2A, 0x3940014A, 0x29012808, 0xF9467D2A, 0x3940014A, 0xF94AF128,
    0x39400108, 0xF94B5D2B, 0x3940016B, 0x2A0B0508, 0x2902200A, 0xD65F03C0,
    0xA9BE7BFD, 0x910003FD, 0xF9000BE0, 0xF0FFAFE1, 0x911FF821, 0x9435F52F,
    0xB4000120, 0xF9000FE0, 0xAA0003E3, 0xF9400BE0, 0xD2800021, 0xD2800382,
    0x943FA28F, 0xF9400FE0, 0x943FA221, 0xA8C27BFD, 0xD65F03C0,
)
GAP_V5 = (
    0xA9BF7BE0, 0x97FFFEF9, 0xA8C17BE0, 0x14000C14, 0x65647325, 0x5F677562,
    0x756E656D, 0x7465735F, 0x676E6974, 0x61642E73, 0x00000074, 0x4D445252,
    0x00000004,
)
PIN_AT = 0xFECAC4                                          # pin_saved
PIN_DEVELIFIED = (
    0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B565,
    0xB0FF9CE8, 0x3DC21D00, 0xB90043FF, 0x3D800FE0, 0xF94002E8, 0xF94002A9,
    0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109, 0xF9400A89,
    0x3DC00280,
)
PIN_V5 = (
    0xA9BF7BE0, 0xB0007C09, 0xF94B5D28, 0x39400108, 0x52800001, 0x34000168,
    0xD2800000, 0x9438AC64, 0xB0007C09, 0xF9467D28, 0x39400108, 0x34000088,
    0xF94ADD28, 0xB9400108, 0x0B080000, 0x2A0003E1, 0x97F909ED, 0xA8C17BE0,
    0x17F91707,
)
OPEN_AT = 0x1BAC904                                         # open_file
OPEN_V5 = (
    0xA9AE7BFD, 0x910003FD, 0xF9000BE1, 0x97DBE3B8, 0xAA0003E3, 0x910083E0,
    0xD2802001, 0xF0FF9402, 0x911B7042, 0x9409B3C2, 0x910083E0, 0xF9400BE1,
    0x9409ACEB, 0xA8D27BFD, 0xD65F03C0,
)
# The two PRR entries (static entries 196 and 186): new labels in .rodata
# (each read only by the label initializer, 0xe1bb24 and 0xe1b8f4; the same
# length, 24 characters: the initializer copies the old length, so a shorter
# label would keep a 0 inside it and hide the ON/OFF the refresh adds), the handlers' end -> our code, and the one game reader of
# each byte -> `mov w8, #0`, so the bytes mean nothing else to the game.
PRR_ENTRIES = [
    (0x3CBA94,                                              # "System|GameText Errors: " -> "PRR|Offline (restart):  "
     (0x74737953, 0x477C6D65, 0x54656D61, 0x20747865, 0x6F727245, 0x203A7372, 0x73694400),
     (0x7C525250, 0x6C66664F, 0x20656E69, 0x73657228, 0x74726174, 0x20203A29, 0x73694400)),
    (0x40F2E8,                                              # "Crew|Disp Random Timer: " -> "PRR|Pin date (restart): "
     (0x65724300, 0x69447C77, 0x52207073, 0x6F646E61, 0x6954206D, 0x3A72656D, 0x75430020),
     (0x52525000, 0x6E69507C, 0x74616420, 0x72282065, 0x61747365, 0x3A297472, 0x75430020)),
    (0xA6A930, (0x140F1F7E,), (0x140F1367,)),               # entry 196 handler: b 0xe32728 -> b 0xe2f6cc (toggle_saved)
    (0xA7116C, (0xD65F03C0,), (0x1415EE56,)),               # entry 186 handler: ret -> b 0xfecac4 (pin_saved)
    (0x106CA1C, (0x39400108,), (0x52800008,)),              # GameText errors check: ldrb w8, [x8] -> mov w8, #0
    (0x14FF74C, (0x39400108,), (0x52800008,)),              # Crew random timer: ldrb w8, [x8] -> mov w8, #0
]
# Part "settings" v6 (issue #911): as v5, but a saved Dead (-2) leaves AI
# Skill as it is instead of writing None (-1). The load hook also runs after
# every profile save (0x12f1130 is called from SaveManager's save path,
# 0x13a2038), so v3-v5 turned a Dead set in the menu back into None at the
# next save, before the race. At start AI Skill is None anyway, so a saved
# Dead still starts as None (#168). One word: 0xe2f378 `csinv w9, w9, wzr,
# ne` -> `b.eq 0xe2f384` (skip the store).
CAVE_V6 = CAVE_V5[:49] + (0x54000060,) + CAVE_V5[50:]
SETTINGS_HOOKS_V5 = [
    (0xBD3B74, (0xD65F03C0,), (0x14096DD0,)),               # AI Skill setter: ret -> b 0xe2f2b4 (settings_save)
    (0x12F1C0C, (0xD65F03C0,), (0x17ECF5C5,)),              # ret -> b 0xe2f320 (settings_load)
    (0xA685E8, (0x940F2850,), (0x940F1C39,)),               # race toggle: bl 0xe32728 -> bl 0xe2f6cc (toggle_saved)
    (0xA6885C, (0x140F27B3,), (0x140F1B9C,)),               # server time toggle: b 0xe32728 -> b 0xe2f6cc
] + PRR_ENTRIES
# Part "settings" v7 (issue #904): as v6, plus a third PRR entry, the game
# log switch: static entry 204 ("System|Show Info Log ", 21 characters) ->
# "PRR|Log (restart):   ". Its .bss byte (0x1f83b80, GOT 0x1f6e5c0) is 1 =
# log ON; the file keeps the opposite, flags (+20) bit 2 = log OFF, so a
# missing or older file means ON. log-dex (tools/rr3_log_dex.py v2+, PrrLog)
# reads that bit at start. The handler (0xa690cc) flips the byte and now
# ends in toggle_saved; the byte's one game reader, EA's info logger
# 0x109fa18 (911 callers, tag "libRealRacing3"), reads 0, so EA's info lines
# stay off as in develified. Two words of v6's code change (0xe2f3e4: `mov
# w0, #1` -> `bl log_load`; 0xe2f42c: fill_record's store -> `b log_fill`)
# and 19 words go to 0xfed800 (cave 0xfec9c4..0xfede6c, free from 0xfed7c4).
LOG_AT = 0xFED800
LOG_DEVELIFIED = (
    0x9125CC21, 0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0,
    0xB90013E8, 0x9417B214, 0xF0FF9CE8, 0x3DC04D00, 0x52A80008, 0xB90043E8,
    0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9,
    0x9100830A,
)
LOG_V7 = (                                                 # log_fill, log_load
    0xF94AE12C, 0x3940018C, 0x5200018C, 0x2A0C0908, 0x2902200A, 0xD65F03C0,
    0xB9401BE8, 0x528A4A4B, 0x72A9A88B, 0xB9402FE9, 0x53020929, 0x6B0B011F,
    0x1A9F0129, 0x52000129, 0x90007C0A, 0xF94AE148, 0x39000109, 0x52800020,
    0xD65F03C0,
)
CAVE_V7 = list(CAVE_V6)
CAVE_V7[(0xE2F3E4 - 0xE2F2B4) // 4] = 0x9406F90D             # 9: mov w0, #1 -> bl log_load
CAVE_V7[(0xE2F42C - 0xE2F2B4) // 4] = 0x1406F8F5             # fill_record: stp w10, w8 -> b log_fill
CAVE_V7 = tuple(CAVE_V7)
LOG_ENTRY = [
    (0x3BA008,                                              # "System|Show Info Log " -> "PRR|Log (restart):   "
     (0x73795300, 0x7C6D6574, 0x776F6853, 0x666E4920, 0x6F4C206F, 0x53002067),
     (0x52525000, 0x676F4C7C, 0x65722820, 0x72617473, 0x203A2974, 0x53002020)),
    (0xA690E0, (0x140F2592,), (0x140F197B,)),               # entry 204 handler: b 0xe32728 -> b 0xe2f6cc (toggle_saved)
    (0x109FA60, (0x39400108,), (0x52800008,)),              # EA's info logger: ldrb w8, [x8] -> mov w8, #0
]
# Part "settings" v8 (issue #957): a fourth PRR entry, PRR|Old soundtrack:
# static entry 216 ("System|Simulate Track Load Fail: ", 33 characters,
# label at 0x473990). Its .bss byte (0x1fb56a0, GOT 0x1f6e560) is 0 = old
# (2013) soundtrack, 1 = new (EA's 14.0.1): 0 is the old soundtrack before
# the settings load too, so the first songs of a start are old. The file
# keeps it as flags (+20) bit 3 = old soundtrack OFF. The entry's refresh
# compare (0xe33974, `cmp w10, #0` -> `#1`) shows ON at 0. Its two game
# readers in track load (the simulated failure) read 0. Song choice:
# garage (menu song when old), loading (LoadingScreen_EA.mp3 when new) and
# intro film (2013/IntroCinematic.mp3 when old) at their `add x1` before
# the queue call; race music at the first shuffle call 0x10af030 (old: the
# 13 old race songs, shuffled, all queued). The menu song and the intro
# logos song are never switched (Tom, 2026-11-23). New code in
# .cave_music, 0x9876c8 (the zero padding between .eh_frame and .text,
# tables/lib-code-caves.csv); two words of v7's .cave_log change.
MUSIC_AT = 0x9876C8
MUSIC_V8 = (                                   # music_fill .. song_loading_ea
    0xF94AB12C, 0x3940018C, 0x1200018C, 0x2A0C0D08, 0x2902200A, 0xD65F03C0,
    0xB9401BE8, 0x528A4A4B, 0x72A9A88B, 0xB9402FE9, 0x53030D29, 0x6B0B011F,
    0x1A9F0129, 0xF94AB148, 0x39000109, 0x52800020, 0xD65F03C0, 0xD000AF29,
    0xF94AB129, 0x39400129, 0x12000129, 0xD65F03C0, 0xAA1E03EA, 0x913CE421,
    0x97FFFFF9, 0x35000069, 0xD0FFD821, 0x91365021, 0xD65F0140, 0xAA1E03EA,
    0x911C8C21, 0x97FFFFF2, 0x34000049, 0x10001BA1, 0xD65F0140, 0xAA1E03EA,
    0x911E3421, 0x97FFFFEC, 0x35000049, 0x100019C1, 0xD65F0140, 0x97FFFFE8,
    0x34000069, 0x941C6BF1, 0x141C9E2F, 0xD10203FF, 0xA9076BF9, 0x100003F9,
    0xD280001A, 0xB8BA7B29, 0x8B090329, 0xF83A7BE9, 0x9100075A, 0xF100375F,
    0x54FFFF63, 0xD280019A, 0x941C6BE4, 0x11000749, 0x1AC9080A, 0x1B09814A,
    0xF87A7BEB, 0xF86A5BEC, 0xF83A7BEC, 0xF82A5BEB, 0xF100075A, 0x54FFFEE1,
    0xF9400268, 0xF87A7BE1, 0x1E2E1000, 0xAA1303E0, 0xF9401908, 0xD63F0100,
    0x9100075A, 0xF100375F, 0x54FFFF03, 0xA9476BF9, 0x910203FF, 0x141C9E32,
    0x00000034, 0x0000005D, 0x00000093, 0x000000C1, 0x000000F3, 0x0000012D,
    0x0000016D, 0x0000019F, 0x000001D0, 0x00000202, 0x00000233, 0x0000025F,
    0xFFB06594, 0x69647561, 0x756D2F6F, 0x2F636973, 0x33313032, 0x7265432F,
    0x6E495F6E, 0x6E676973, 0x63696669, 0x65636E61, 0x33706D2E, 0x64756100,
    0x6D2F6F69, 0x63697375, 0x3130322F, 0x75432F33, 0x6F435F74, 0x545F7970,
    0x5F656B61, 0x4F5F654D, 0x5F726576, 0x6F6C794D, 0x6D65525F, 0x6D2E7869,
    0x61003370, 0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130, 0x42647848,
    0x6472335F, 0x5F657965, 0x6E617254, 0x63617073, 0x63696669, 0x33706D2E,
    0x64756100, 0x6D2F6F69, 0x63697375, 0x3130322F, 0x6F4A2F33, 0x73696C65,
    0x73636974, 0x646F4D5F, 0x5F6E7265, 0x6C726F57, 0x6E495F64, 0x6D2E7473,
    0x61003370, 0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130, 0x6E686F4A,
    0x61687461, 0x6F425F6E, 0x74656C75, 0x756F595F, 0x415F6572, 0x696E415F,
    0x5F6C616D, 0x74736E49, 0x33706D2E, 0x64756100, 0x6D2F6F69, 0x63697375,
    0x3130322F, 0x694D2F33, 0x67696E64, 0x4A5F7468, 0x65676775, 0x75616E72,
    0x525F7374, 0x5F64616F, 0x525F6F54, 0x766F6365, 0x5F797265, 0x74736E49,
    0x33706D2E, 0x64756100, 0x6D2F6F69, 0x63697375, 0x3130322F, 0x704F2F33,
    0x706D796C, 0x415F6369, 0x73726579, 0x736F4C5F, 0x6F595F65, 0x6E495F75,
    0x6D2E7473, 0x61003370, 0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130,
    0x6B737552, 0x76455F6F, 0x64797265, 0x4E5F7961, 0x6B737465, 0x65525F79,
    0x2E78696D, 0x0033706D, 0x69647561, 0x756D2F6F, 0x2F636973, 0x33313032,
    0x7274532F, 0x65676E61, 0x6C61545F, 0x73455F6B, 0x6F6D696B, 0x796F425F,
    0x736E495F, 0x706D2E74, 0x75610033, 0x2F6F6964, 0x6973756D, 0x30322F63,
    0x542F3331, 0x67616972, 0x6E615F65, 0x68435F64, 0x65697765, 0x7365545F,
    0x61726573, 0x6D2E7463, 0x61003370, 0x6F696475, 0x73756D2F, 0x322F6369,
    0x2F333130, 0x5F6E6156, 0x5F656853, 0x61727453, 0x7265676E, 0x6E495F73,
    0x6D2E7473, 0x61003370, 0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130,
    0x6C726F57, 0x455F7364, 0x505F646E, 0x73736572, 0x6365535F, 0x5F646E6F,
    0x5F796144, 0x6F747055, 0x495F6E77, 0x2E74736E, 0x0033706D, 0x69647561,
    0x756D2F6F, 0x2F636973, 0x33313032, 0x746E492F, 0x69436F72, 0x616D656E,
    0x2E636974, 0x0033706D, 0x69647561, 0x756D2F6F, 0x2F636973, 0x64616F4C,
    0x53676E69, 0x65657263, 0x41455F6E, 0x33706D2E, 0x00000000,
)

LOG_V8 = (                                     # v7's log_fill, log_load: two words branch to .cave_music
    0xF94AE12C, 0x3940018C, 0x5200018C, 0x2A0C0908, 0x17E667AE, 0xD65F03C0,
    0xB9401BE8, 0x528A4A4B, 0x72A9A88B, 0xB9402FE9, 0x53020929, 0x6B0B011F,
    0x1A9F0129, 0x52000129, 0x90007C0A, 0xF94AE148, 0x39000109, 0x17E667A7,
    0xD65F03C0,
)

# Part "settings" v9 (issue #957, Tom 2026-11-23): the new soundtrack
# shuffles too. With PRR|Old soundtrack OFF, every race queues all 12 of
# EA's 14.0.1 race songs (9 Ryan Kurt, 3 Formula E, on every track),
# shuffled, instead of the track's 3. Based on PhilouFox's race-music mod
# (his lib queues the 9 Ryan Kurt songs, shuffled, at the same call);
# re-made by Project Resurrection. race_music queues a whole list in both
# sets; the song tables follow it, so pick_loading/pick_intro's two `adr`
# words change; every other site is v8's.
MUSIC_V9 = (                                   # music_fill .. song_loading_ea (v9)
    0xF94AB12C, 0x3940018C, 0x1200018C, 0x2A0C0D08, 0x2902200A, 0xD65F03C0,
    0xB9401BE8, 0x528A4A4B, 0x72A9A88B, 0xB9402FE9, 0x53030D29, 0x6B0B011F,
    0x1A9F0129, 0xF94AB148, 0x39000109, 0x52800020, 0xD65F03C0, 0xD000AF29,
    0xF94AB129, 0x39400129, 0x12000129, 0xD65F03C0, 0xAA1E03EA, 0x913CE421,
    0x97FFFFF9, 0x35000069, 0xD0FFD821, 0x91365021, 0xD65F0140, 0xAA1E03EA,
    0x911C8C21, 0x97FFFFF2, 0x34000049, 0x30002B21, 0xD65F0140, 0xAA1E03EA,
    0x911E3421, 0x97FFFFEC, 0x35000049, 0x30002941, 0xD65F0140, 0x97FFFFE8,
    0x1000052A, 0xD28001AB, 0x34000069, 0x100019AA, 0xD280018B, 0xD10243FF,
    0xA9076BF9, 0xF90043FB, 0xAA0A03F9, 0xAA0B03FB, 0xD280001A, 0xB8BA7B29,
    0x8B090329, 0xF83A7BE9, 0x9100075A, 0xEB1B035F, 0x54FFFF63, 0xD100077A,
    0x941C6BE0, 0x11000749, 0x1AC9080A, 0x1B09814A, 0xF87A7BEB, 0xF86A5BEC,
    0xF83A7BEC, 0xF82A5BEB, 0xF100075A, 0x54FFFEE1, 0xF9400268, 0xF87A7BE1,
    0x1E2E1000, 0xAA1303E0, 0xF9401908, 0xD63F0100, 0x9100075A, 0xEB1B035F,
    0x54FFFF03, 0xA9476BF9, 0xF94043FB, 0x910243FF, 0x141C9E2D, 0x00000034,
    0x0000005D, 0x00000093, 0x000000C1, 0x000000F3, 0x0000012D, 0x0000016D,
    0x0000019F, 0x000001D0, 0x00000202, 0x00000233, 0x0000025F, 0xFFB06580,
    0x69647561, 0x756D2F6F, 0x2F636973, 0x33313032, 0x7265432F, 0x6E495F6E,
    0x6E676973, 0x63696669, 0x65636E61, 0x33706D2E, 0x64756100, 0x6D2F6F69,
    0x63697375, 0x3130322F, 0x75432F33, 0x6F435F74, 0x545F7970, 0x5F656B61,
    0x4F5F654D, 0x5F726576, 0x6F6C794D, 0x6D65525F, 0x6D2E7869, 0x61003370,
    0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130, 0x42647848, 0x6472335F,
    0x5F657965, 0x6E617254, 0x63617073, 0x63696669, 0x33706D2E, 0x64756100,
    0x6D2F6F69, 0x63697375, 0x3130322F, 0x6F4A2F33, 0x73696C65, 0x73636974,
    0x646F4D5F, 0x5F6E7265, 0x6C726F57, 0x6E495F64, 0x6D2E7473, 0x61003370,
    0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130, 0x6E686F4A, 0x61687461,
    0x6F425F6E, 0x74656C75, 0x756F595F, 0x415F6572, 0x696E415F, 0x5F6C616D,
    0x74736E49, 0x33706D2E, 0x64756100, 0x6D2F6F69, 0x63697375, 0x3130322F,
    0x694D2F33, 0x67696E64, 0x4A5F7468, 0x65676775, 0x75616E72, 0x525F7374,
    0x5F64616F, 0x525F6F54, 0x766F6365, 0x5F797265, 0x74736E49, 0x33706D2E,
    0x64756100, 0x6D2F6F69, 0x63697375, 0x3130322F, 0x704F2F33, 0x706D796C,
    0x415F6369, 0x73726579, 0x736F4C5F, 0x6F595F65, 0x6E495F75, 0x6D2E7473,
    0x61003370, 0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130, 0x6B737552,
    0x76455F6F, 0x64797265, 0x4E5F7961, 0x6B737465, 0x65525F79, 0x2E78696D,
    0x0033706D, 0x69647561, 0x756D2F6F, 0x2F636973, 0x33313032, 0x7274532F,
    0x65676E61, 0x6C61545F, 0x73455F6B, 0x6F6D696B, 0x796F425F, 0x736E495F,
    0x706D2E74, 0x75610033, 0x2F6F6964, 0x6973756D, 0x30322F63, 0x542F3331,
    0x67616972, 0x6E615F65, 0x68435F64, 0x65697765, 0x7365545F, 0x61726573,
    0x6D2E7463, 0x61003370, 0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130,
    0x5F6E6156, 0x5F656853, 0x61727453, 0x7265676E, 0x6E495F73, 0x6D2E7473,
    0x61003370, 0x6F696475, 0x73756D2F, 0x322F6369, 0x2F333130, 0x6C726F57,
    0x455F7364, 0x505F646E, 0x73736572, 0x6365535F, 0x5F646E6F, 0x5F796144,
    0x6F747055, 0x495F6E77, 0x2E74736E, 0x0033706D, 0xFFB062FF, 0x00000030,
    0x00000052, 0x00000082, 0x000000A6, 0x000000C7, 0x000000E9, 0x00000117,
    0x00000136, 0x00000161, 0x0000018B, 0x000001B7, 0x69647561, 0x756D2F6F,
    0x2F636973, 0x6E617952, 0x72754B5F, 0x75465F74, 0x65687472, 0x706D2E72,
    0x75610033, 0x2F6F6964, 0x6973756D, 0x79522F63, 0x4B5F6E61, 0x5F747275,
    0x74727546, 0x5F726568, 0x72726F43, 0x5F747075, 0x696D6552, 0x706D2E78,
    0x75610033, 0x2F6F6964, 0x6973756D, 0x79522F63, 0x4B5F6E61, 0x5F747275,
    0x5F646552, 0x65657247, 0x706D2E6E, 0x75610033, 0x2F6F6964, 0x6973756D,
    0x79522F63, 0x4B5F6E61, 0x5F747275, 0x69727453, 0x6D2E656B, 0x61003370,
    0x6F696475, 0x73756D2F, 0x522F6369, 0x5F6E6179, 0x7472754B, 0x7061545F,
    0x6E69656C, 0x33706D2E, 0x64756100, 0x6D2F6F69, 0x63697375, 0x6179522F,
    0x754B5F6E, 0x545F7472, 0x656C7061, 0x535F6E69, 0x59505049, 0x6D65525F,
    0x6D2E7869, 0x61003370, 0x6F696475, 0x73756D2F, 0x522F6369, 0x5F6E6179,
    0x7472754B, 0x6D69545F, 0x706D2E65, 0x75610033, 0x2F6F6964, 0x6973756D,
    0x79522F63, 0x4B5F6E61, 0x5F747275, 0x656D6954, 0x4349525F, 0x525F4943,
    0x78696D65, 0x33706D2E, 0x64756100, 0x6D2F6F69, 0x63697375, 0x726F462F,
    0x616C756D, 0x455F455F, 0x75425F4A, 0x736F6E65, 0x7269415F, 0x6D2E7365,
    0x61003370, 0x6F696475, 0x73756D2F, 0x462F6369, 0x756D726F, 0x455F616C,
    0x5F4A455F, 0x61656C43, 0x6C425F72, 0x535F6575, 0x6D2E796B, 0x61003370,
    0x6F696475, 0x73756D2F, 0x462F6369, 0x756D726F, 0x455F616C, 0x5F4A455F,
    0x696E6749, 0x6E6F6974, 0x33706D2E, 0x64756100, 0x6D2F6F69, 0x63697375,
    0x3130322F, 0x6E492F33, 0x436F7274, 0x6D656E69, 0x63697461, 0x33706D2E,
    0x64756100, 0x6D2F6F69, 0x63697375, 0x616F4C2F, 0x676E6964, 0x65726353,
    0x455F6E65, 0x706D2E41, 0x00000033,
)
MUSIC_GOT = 0x1F6E560
MUSIC_ENTRY = [
    (0x473990,                                              # "System|Simulate Track Load Fail: " -> "PRR|Old soundtrack:              "
     (0x74737953, 0x537C6D65, 0x6C756D69, 0x20657461, 0x63617254, 0x6F4C206B, 0x46206461, 0x3A6C6961, 0x75430020),
     (0x7C525250, 0x20646C4F, 0x6E756F73, 0x61727464, 0x203A6B63, 0x20202020, 0x20202020, 0x20202020, 0x75430020)),
    (0xA67154, (0x140F2D75,), (0x140F215E,)),               # entry 216 handler: b 0xe32728 -> b 0xe2f6cc (toggle_saved)
    (0xE33974, (0x7100015F,), (0x7100055F,)),               # entry 216 refresh: cmp w10, #0 -> cmp w10, #1 (ON at 0)
    (0x14297C8, (0x39400108,), (0x52800008,)),              # track load fail: ldrb w8, [x8] -> mov w8, #0
    (0x1429A94, (0x39400108,), (0x52800008,)),              # track load fail: ldrb w8, [x8] -> mov w8, #0
    (0x10B3A64, (0x913CE421,), (0x97E34F2F,)),              # garage song: add x1, x1, #0xf39 -> bl pick_garage
    (0x10B3B04, (0x911C8C21,), (0x97E34F0E,)),              # loading song: add x1, x1, #0x723 -> bl pick_loading
    (0x10B3C74, (0x911E3421,), (0x97E34EB8,)),              # intro film song: add x1, x1, #0x78d -> bl pick_intro
    (0x10AF030, (0x97FFCDC2,), (0x17E361CF,)),              # race music: bl 0x10a2738 -> b race_music
]
# GOT entries of the PRR bytes (tools/rr3_offline.py reads the first; the
# game log byte, v7, is 1 = ON).
OFFLINE_GOT, PIN_GOT, LOG_GOT = 0x1F6E5E0, 0x1F6E6B8, 0x1F6E5C0
# part "settings": {version: sites}; patch writes the latest.
SETTINGS = {
    1: [(0xE2F2B4, CAVE_DEVELIFIED, CAVE_V1)] + SETTINGS_HOOKS,
    2: [(0xE2F2B4, CAVE_DEVELIFIED, CAVE_V2), (0xE2F6CC, GAP_DEVELIFIED[:11], GAP_V2),
        (0xA685E4, (0x39000109,), (0x140F1C3A,))]           # race toggle: strb w9, [x8] -> b 0xe2f6cc
       + SETTINGS_HOOKS,
    3: [(0xE2F2B4, CAVE_DEVELIFIED, CAVE_V3), (0xE2F6CC, GAP_DEVELIFIED[:11], GAP_V3),
        (0xA685E4, (0x39000109,), (0x140F1C3A,))]           # race toggle: strb w9, [x8] -> b 0xe2f6cc
       + SETTINGS_HOOKS,
    4: [(0xE2F2B4, CAVE_DEVELIFIED, CAVE_V4), (0xE2F6CC, GAP_DEVELIFIED, GAP_V4)] + SETTINGS_HOOKS_V4,
    5: [(0xE2F2B4, CAVE_V5_DEVELIFIED, CAVE_V5), (0xE2F6CC, GAP_DEVELIFIED, GAP_V5),
        (PIN_AT, PIN_DEVELIFIED, PIN_V5), (OPEN_AT, (0,) * len(OPEN_V5), OPEN_V5)] + SETTINGS_HOOKS_V5,
    6: [(0xE2F2B4, CAVE_V5_DEVELIFIED, CAVE_V6), (0xE2F6CC, GAP_DEVELIFIED, GAP_V5),
        (PIN_AT, PIN_DEVELIFIED, PIN_V5), (OPEN_AT, (0,) * len(OPEN_V5), OPEN_V5)] + SETTINGS_HOOKS_V5,
    7: [(0xE2F2B4, CAVE_V5_DEVELIFIED, CAVE_V7), (0xE2F6CC, GAP_DEVELIFIED, GAP_V5),
        (PIN_AT, PIN_DEVELIFIED, PIN_V5), (OPEN_AT, (0,) * len(OPEN_V5), OPEN_V5),
        (LOG_AT, LOG_DEVELIFIED, LOG_V7)] + SETTINGS_HOOKS_V5 + LOG_ENTRY,
    8: [(0xE2F2B4, CAVE_V5_DEVELIFIED, CAVE_V7), (0xE2F6CC, GAP_DEVELIFIED, GAP_V5),
        (PIN_AT, PIN_DEVELIFIED, PIN_V5), (OPEN_AT, (0,) * len(OPEN_V5), OPEN_V5),
        (LOG_AT, LOG_DEVELIFIED, LOG_V8), (MUSIC_AT, (0,) * len(MUSIC_V8), MUSIC_V8)]
       + SETTINGS_HOOKS_V5 + LOG_ENTRY + MUSIC_ENTRY,
    9: [(0xE2F2B4, CAVE_V5_DEVELIFIED, CAVE_V7), (0xE2F6CC, GAP_DEVELIFIED, GAP_V5),
        (PIN_AT, PIN_DEVELIFIED, PIN_V5), (OPEN_AT, (0,) * len(OPEN_V5), OPEN_V5),
        (LOG_AT, LOG_DEVELIFIED, LOG_V8), (MUSIC_AT, (0,) * len(MUSIC_V9), MUSIC_V9)]
       + SETTINGS_HOOKS_V5 + LOG_ENTRY + MUSIC_ENTRY,
}
SETTINGS_LATEST = max(SETTINGS)

# Part "trim" v1: the filter (git history of tools/asm/rr3_debug_menu_filter.s)
# at 0xe2f40c, right after the settings code, with the prefixes "AI|",
# "Character|" and "Debug Race Selector". FILTER_DEVELIFIED = the
# SetupSaleCheats words it replaces.
FILTER_DEVELIFIED = (
    0xD10103A8, 0xEB00011F, 0x540000A0, 0xB40000E0, 0xF9400008, 0xF9401508,
    0x14000003, 0xF9400008, 0xF9401108, 0xD63F0100, 0x394003E8, 0x36000068,
    0xF9400BE0, 0x943FA1C4, 0x394063E8, 0xA9422BE9, 0xA9007FFF, 0xF9000BFF,
    0xD341FD0B, 0x7200011F, 0x9A890174, 0x91006288, 0x9A8A0335, 0xB100411F,
    0x540014C2, 0xF100591F, 0x540000C8, 0x531F7A88, 0x910003E9, 0x390003E8,
    0xB2400136, 0x1400000A, 0x9100A288,
)
assert CAVE_V5_DEVELIFIED[len(CAVE_DEVELIFIED):] == FILTER_DEVELIFIED[:27]
FILTER = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17FFDCA2, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x44007C72, 0x67756265, 0x63615220,
    0x65532065, 0x7463656C, 0x0000726F,
)
# Part "trim" v2 (issue #225): tools/asm/rr3_debug_menu_filter.s linked for
# 0x1584104, this tool's slice 0x1584104..0x1584304 of the dead physics-state
# compare (cave 0x1583704..0x15846a8, tables/lib-code-caves.csv; the rest of
# the slice is zeroed). Adds "Web Browser|PRR", "Time|", "Time Trials|WTT|"
# and eight full "Car|..." labels.
FILTER2_AT, FILTER2_END = 0x1584104, 0x1584304
FILTER2 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17E28964, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x44007C72, 0x67756265, 0x63615220,
    0x65532065, 0x7463656C, 0x5700726F, 0x42206265, 0x73776F72, 0x507C7265,
    0x54005252, 0x7C656D69, 0x6D695400, 0x72542065, 0x736C6169, 0x5454577C,
    0x6143007C, 0x61447C72, 0x6567616D, 0x72614320, 0x72614300, 0x6765447C,
    0x65646172, 0x72614320, 0x72614300, 0x7065527C, 0x20726961, 0x00726143,
    0x7C726143, 0x6F6D6552, 0x55206576, 0x61726770, 0x20736564, 0x6D6F7246,
    0x6C6C4120, 0x72614320, 0x61430073, 0x65527C72, 0x65766F6D, 0x67705520,
    0x65646172, 0x72462073, 0x43206D6F, 0x43007261, 0x527C7261, 0x766F6D65,
    0x61432065, 0x61430072, 0x65527C72, 0x65766F6D, 0x6C6C4120, 0x72614320,
    0x61430073, 0x6F547C72, 0x656C6767, 0x50495620, 0x00000000,
)
# Part "trim" v3 (issue #215): same code and slice as v2, other prefixes:
# Character keeps four full labels (Unlock Everything, Unlock Next Series,
# Save game, Validate user data) instead of "Character|", and Car|Toggle VIP
# is gone. tools/asm/rr3_debug_menu_filter.s linked for 0x1584104.
FILTER3 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17E28964, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C, 0x65764520,
    0x68747972, 0x00676E69, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C,
    0x78654E20, 0x65532074, 0x73656972, 0x61684300, 0x74636172, 0x537C7265,
    0x20657661, 0x656D6167, 0x61684300, 0x74636172, 0x567C7265, 0x64696C61,
    0x20657461, 0x72657375, 0x74616420, 0x65440061, 0x20677562, 0x65636152,
    0x6C655320, 0x6F746365, 0x65570072, 0x72422062, 0x6573776F, 0x52507C72,
    0x69540052, 0x007C656D, 0x656D6954, 0x69725420, 0x7C736C61, 0x7C545457,
    0x72614300, 0x6D61447C, 0x20656761, 0x00726143, 0x7C726143, 0x72676544,
    0x20656461, 0x00726143, 0x7C726143, 0x61706552, 0x43207269, 0x43007261,
    0x527C7261, 0x766F6D65, 0x70552065, 0x64617267, 0x46207365, 0x206D6F72,
    0x206C6C41, 0x73726143, 0x72614300, 0x6D65527C, 0x2065766F, 0x72677055,
    0x73656461, 0x6F724620, 0x6143206D, 0x61430072, 0x65527C72, 0x65766F6D,
    0x72614320, 0x72614300, 0x6D65527C, 0x2065766F, 0x206C6C41, 0x73726143,
    0x00000000,
)
# Part "trim" v4 (issue #318): v3 plus a blue Character > Unlock submenu.
# Two .rodata label words: the space after "Unlock" becomes "|", so
# "Character|Unlock Everything" (0x4738f8) and "Character|Unlock Next Series"
# (0x4631a8) become "Character|Unlock|Everything" / "|Next Series" (same
# length; each string is read only by the label initializer, 0xe199a8 and
# 0xe19a14). AddCheat gives every label part but the last the
# btn_store_blue.png button. The filter keeps both with one prefix,
# "Character|Unlock|", instead of v3's two full labels.
UNLOCK_LABELS = [
    (0x473908, (0x65764520,), (0x6576457C,)),                # " Eve" -> "|Eve"
    (0x4631B8, (0x78654E20,), (0x78654E7C,)),                # " Nex" -> "|Nex"
]
FILTER4 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17E28964, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C, 0x6843007C,
    0x63617261, 0x7C726574, 0x65766153, 0x6D616720, 0x68430065, 0x63617261,
    0x7C726574, 0x696C6156, 0x65746164, 0x65737520, 0x61642072, 0x44006174,
    0x67756265, 0x63615220, 0x65532065, 0x7463656C, 0x5700726F, 0x42206265,
    0x73776F72, 0x507C7265, 0x54005252, 0x7C656D69, 0x6D695400, 0x72542065,
    0x736C6169, 0x5454577C, 0x6143007C, 0x61447C72, 0x6567616D, 0x72614320,
    0x72614300, 0x6765447C, 0x65646172, 0x72614320, 0x72614300, 0x7065527C,
    0x20726961, 0x00726143, 0x7C726143, 0x6F6D6552, 0x55206576, 0x61726770,
    0x20736564, 0x6D6F7246, 0x6C6C4120, 0x72614320, 0x61430073, 0x65527C72,
    0x65766F6D, 0x67705520, 0x65646172, 0x72462073, 0x43206D6F, 0x43007261,
    0x527C7261, 0x766F6D65, 0x61432065, 0x61430072, 0x65527C72, 0x65766F6D,
    0x6C6C4120, 0x72614320, 0x00000073,
)
# Part "trim" v5 (issue #215): v4 plus the prefixes "Party Play|" and "PRR|"
# at the end of the list (tools/asm/rr3_debug_menu_filter.s linked for
# 0x1584104; code words as v2-v4). 97 words, 31 free in the slice.
FILTER5 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17E28964, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C, 0x6843007C,
    0x63617261, 0x7C726574, 0x65766153, 0x6D616720, 0x68430065, 0x63617261,
    0x7C726574, 0x696C6156, 0x65746164, 0x65737520, 0x61642072, 0x44006174,
    0x67756265, 0x63615220, 0x65532065, 0x7463656C, 0x5700726F, 0x42206265,
    0x73776F72, 0x507C7265, 0x54005252, 0x7C656D69, 0x6D695400, 0x72542065,
    0x736C6169, 0x5454577C, 0x6143007C, 0x61447C72, 0x6567616D, 0x72614320,
    0x72614300, 0x6765447C, 0x65646172, 0x72614320, 0x72614300, 0x7065527C,
    0x20726961, 0x00726143, 0x7C726143, 0x6F6D6552, 0x55206576, 0x61726770,
    0x20736564, 0x6D6F7246, 0x6C6C4120, 0x72614320, 0x61430073, 0x65527C72,
    0x65766F6D, 0x67705520, 0x65646172, 0x72462073, 0x43206D6F, 0x43007261,
    0x527C7261, 0x766F6D65, 0x61432065, 0x61430072, 0x65527C72, 0x65766F6D,
    0x6C6C4120, 0x72614320, 0x61500073, 0x20797472, 0x79616C50, 0x5250007C,
    0x00007C52,
)
# Part "trim" v6 (issue #215, Tom 2026-11-07): v5 with the full label
# "Character|Give driver levels" (entry 22, one level per tap) added after
# Validate user data, and the Car labels Remove Upgrades From All Cars (68),
# Remove Car (72) and Remove All Cars (73) dropped. Code words as v2-v5;
# 87 words, 41 free in the slice.
FILTER6 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17E28964, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C, 0x6843007C,
    0x63617261, 0x7C726574, 0x65766153, 0x6D616720, 0x68430065, 0x63617261,
    0x7C726574, 0x696C6156, 0x65746164, 0x65737520, 0x61642072, 0x43006174,
    0x61726168, 0x72657463, 0x7669477C, 0x72642065, 0x72657669, 0x76656C20,
    0x00736C65, 0x75626544, 0x61522067, 0x53206563, 0x63656C65, 0x00726F74,
    0x20626557, 0x776F7242, 0x7C726573, 0x00525250, 0x656D6954, 0x6954007C,
    0x5420656D, 0x6C616972, 0x54577C73, 0x43007C54, 0x447C7261, 0x67616D61,
    0x61432065, 0x61430072, 0x65447C72, 0x64617267, 0x61432065, 0x61430072,
    0x65527C72, 0x72696170, 0x72614320, 0x72614300, 0x6D65527C, 0x2065766F,
    0x72677055, 0x73656461, 0x6F724620, 0x6143206D, 0x61500072, 0x20797472,
    0x79616C50, 0x5250007C, 0x00007C52,
)
# Part "trim" v7 (issue #590, Tom 2026-11-09): v6 plus the full labels
# "Character|Clear money & gold" (entry 27, after Give driver levels) and
# "Car|Toggle VIP" (75, after Remove Upgrades From Car), and "Time Trials|"
# instead of "Time Trials|WTT|" (the whole Time Trials menu: static 53-56
# and the TTC / WTT entries added by 0xe2ea74). Code words as v2-v6;
# 97 words, 31 free in the slice.
FILTER7 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17E28964, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C, 0x6843007C,
    0x63617261, 0x7C726574, 0x65766153, 0x6D616720, 0x68430065, 0x63617261,
    0x7C726574, 0x696C6156, 0x65746164, 0x65737520, 0x61642072, 0x43006174,
    0x61726168, 0x72657463, 0x7669477C, 0x72642065, 0x72657669, 0x76656C20,
    0x00736C65, 0x72616843, 0x65746361, 0x6C437C72, 0x20726165, 0x656E6F6D,
    0x20262079, 0x646C6F67, 0x62654400, 0x52206775, 0x20656361, 0x656C6553,
    0x726F7463, 0x62655700, 0x6F724220, 0x72657377, 0x5252507C, 0x6D695400,
    0x54007C65, 0x20656D69, 0x61697254, 0x007C736C, 0x7C726143, 0x616D6144,
    0x43206567, 0x43007261, 0x447C7261, 0x61726765, 0x43206564, 0x43007261,
    0x527C7261, 0x69617065, 0x61432072, 0x61430072, 0x65527C72, 0x65766F6D,
    0x67705520, 0x65646172, 0x72462073, 0x43206D6F, 0x43007261, 0x547C7261,
    0x6C67676F, 0x49562065, 0x61500050, 0x20797472, 0x79616C50, 0x5250007C,
    0x00007C52,
)
# The words of the dead function in the slice (128 words).
FILTER2_DEVELIFIED = (
    0xB941F688, 0xB941F669, 0x6B09011F, 0x54FFCB80, 0x90FF75C0, 0x9109CC00,
    0x97EC6E3F, 0x2A1F03F5, 0xB941FA88, 0xB941FA69, 0x6B09011F, 0x54FFCB00,
    0x90FF75C0, 0x9109CC00, 0x97EC6E37, 0x2A1F03F5, 0xB941FE88, 0xB941FE69,
    0x6B09011F, 0x54FFCA80, 0x90FF75C0, 0x9109CC00, 0x97EC6E2F, 0x2A1F03F5,
    0xB9420288, 0xB9420269, 0x6B09011F, 0x54FFCA00, 0x90FF75C0, 0x9109CC00,
    0x97EC6E27, 0x2A1F03F5, 0xB9420688, 0xB9420669, 0x6B09011F, 0x54FFC980,
    0x90FF75C0, 0x9109CC00, 0x97EC6E1F, 0x2A1F03F5, 0xB9420A88, 0xB9420A69,
    0x6B09011F, 0x54FFC900, 0x90FF75C0, 0x9109CC00, 0x97EC6E17, 0x2A1F03F5,
    0xB9420E88, 0xB9420E69, 0x6B09011F, 0x54FFC880, 0x90FF75C0, 0x9109CC00,
    0x97EC6E0F, 0x2A1F03F5, 0xB9421288, 0xB9421269, 0x6B09011F, 0x54FFC800,
    0x90FF75C0, 0x9109CC00, 0x97EC6E07, 0x2A1F03F5, 0xB9421688, 0xB9421669,
    0x6B09011F, 0x54FFC780, 0x90FF75C0, 0x9109CC00, 0x97EC6DFF, 0x2A1F03F5,
    0xB9421A88, 0xB9421A69, 0x6B09011F, 0x54FFC700, 0x90FF75C0, 0x9109CC00,
    0x97EC6DF7, 0x2A1F03F5, 0xB9422288, 0xB9422269, 0x6B09011F, 0x54FFC680,
    0xF0FF7560, 0x91303C00, 0x97EC6DEF, 0x2A1F03F5, 0xB9422688, 0xB9422669,
    0x6B09011F, 0x54FFC600, 0xF0FF7560, 0x91303C00, 0x97EC6DE7, 0x2A1F03F5,
    0xB9422A88, 0xB9422A69, 0x6B09011F, 0x54FFC580, 0xF0FF7560, 0x91303C00,
    0x97EC6DDF, 0x2A1F03F5, 0xB9422E88, 0xB9422E69, 0x6B09011F, 0x54FFC500,
    0xF0FF7560, 0x91303C00, 0x97EC6DD7, 0x2A1F03F5, 0x79446288, 0x79446269,
    0x6B09011F, 0x54FFC480, 0xB0FF7680, 0x91346400, 0x97EC6DCF, 0x2A1F03F5,
    0x79446688, 0x79446669, 0x6B09011F, 0x54FFC400, 0xB0FF7680, 0x91346400,
    0x97EC6DC7, 0x2A1F03F5,
)
# Part "trim" v8 (issue #690, Tom 2026-11-12; the list ticked in #683):
# tools/asm/rr3_debug_menu_filter.s linked for 0xfecc00, this tool's slice
# 0xfecc00..0xfed000 of the dead benchmark-table function (cave
# 0xfec9c4..0xfede6c; the rest of the slice is zeroed): v7's list no longer
# fit 0x1584104..0x1584304, which stays develified in v8. Code words as
# v2-v7 (only the branch back to AddCheat differs); 214 of 256 words.
FILTER8_AT, FILTER8_END = 0xFECC00, 0xFED000
FILTER8 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17F8E6A5, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C, 0x6843007C,
    0x63617261, 0x7C726574, 0x65766153, 0x6D616720, 0x68430065, 0x63617261,
    0x7C726574, 0x696C6156, 0x65746164, 0x65737520, 0x61642072, 0x43006174,
    0x61726168, 0x72657463, 0x7669477C, 0x72642065, 0x72657669, 0x76656C20,
    0x00736C65, 0x72616843, 0x65746361, 0x6C437C72, 0x20726165, 0x656E6F6D,
    0x20262079, 0x646C6F67, 0x62654400, 0x52206775, 0x20656361, 0x656C6553,
    0x726F7463, 0x62655700, 0x6F724220, 0x72657377, 0x5252507C, 0x6D695400,
    0x54007C65, 0x20656D69, 0x61697254, 0x457C736C, 0x6C62616E, 0x76694C65,
    0x4E4F4465, 0x6D695400, 0x72542065, 0x736C6169, 0x726F467C, 0x56206563,
    0x69737265, 0x52206E6F, 0x74657365, 0x6D695400, 0x72542065, 0x736C6169,
    0x726F467C, 0x53206563, 0x6F736165, 0x6552206E, 0x00746573, 0x656D6954,
    0x69725420, 0x7C736C61, 0x61656C43, 0x6F462072, 0x6C756D72, 0x20452061,
    0x6E676953, 0x54007075, 0x20656D69, 0x61697254, 0x577C736C, 0x007C5454,
    0x656D6954, 0x69725420, 0x7C736C61, 0x7C435454, 0x6D695400, 0x72542065,
    0x736C6169, 0x6570537C, 0x74617463, 0x7C676E69, 0x53544C00, 0x7551007C,
    0x73747365, 0x6C65527C, 0x2064616F, 0x73626F6A, 0x74616420, 0x61430061,
    0x4C417C72, 0x4948204C, 0x4C204847, 0x4300444F, 0x4C7C7261, 0x2064616F,
    0x206C6C61, 0x73444F4C, 0x72614300, 0x6D61447C, 0x20656761, 0x00726143,
    0x7C726143, 0x72676544, 0x20656461, 0x00726143, 0x7C726143, 0x61706552,
    0x43207269, 0x43007261, 0x527C7261, 0x766F6D65, 0x70552065, 0x64617267,
    0x46207365, 0x206D6F72, 0x206C6C41, 0x73726143, 0x72614300, 0x6D65527C,
    0x2065766F, 0x72677055, 0x73656461, 0x6F724620, 0x6143206D, 0x61430072,
    0x65527C72, 0x65766F6D, 0x72614320, 0x72614300, 0x676F547C, 0x20656C67,
    0x00504956, 0x7C726143, 0x646E654C, 0x72614320, 0x72614300, 0x7465527C,
    0x206E7275, 0x206C6C41, 0x73726143, 0x72614300, 0x72614D20, 0x7C74656B,
    0x73754300, 0x696D6F74, 0x69746173, 0x557C6E6F, 0x636F6C6E, 0x6C41206B,
    0x7543006C, 0x6D6F7473, 0x74617369, 0x7C6E6F69, 0x6B636F4C, 0x6C6C4120,
    0x73754300, 0x696D6F74, 0x69746173, 0x457C6E6F, 0x6C62616E, 0x79542065,
    0x00736572, 0x74737543, 0x73696D6F, 0x6F697461, 0x6E457C6E, 0x656C6261,
    0x64695220, 0x65482065, 0x74686769, 0x73754300, 0x696D6F74, 0x69746173,
    0x457C6E6F, 0x6C62616E, 0x72502065, 0x6C69666F, 0x50007365, 0x79747261,
    0x616C5020, 0x50007C79, 0x007C5252, 0x00000000,
)
# Part "trim" v9 (issue #717, Tom 2026-11-13): v8 plus the prefix
# "Character|Wallet|" after "Character|Clear money & gold" (the whole Wallet
# submenu). Same code and slice as v8; 218 of 256 words.
FILTER9 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x3400018B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17F8E6A5, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C, 0x6843007C,
    0x63617261, 0x7C726574, 0x65766153, 0x6D616720, 0x68430065, 0x63617261,
    0x7C726574, 0x696C6156, 0x65746164, 0x65737520, 0x61642072, 0x43006174,
    0x61726168, 0x72657463, 0x7669477C, 0x72642065, 0x72657669, 0x76656C20,
    0x00736C65, 0x72616843, 0x65746361, 0x6C437C72, 0x20726165, 0x656E6F6D,
    0x20262079, 0x646C6F67, 0x61684300, 0x74636172, 0x577C7265, 0x656C6C61,
    0x44007C74, 0x67756265, 0x63615220, 0x65532065, 0x7463656C, 0x5700726F,
    0x42206265, 0x73776F72, 0x507C7265, 0x54005252, 0x7C656D69, 0x6D695400,
    0x72542065, 0x736C6169, 0x616E457C, 0x4C656C62, 0x44657669, 0x54004E4F,
    0x20656D69, 0x61697254, 0x467C736C, 0x6563726F, 0x72655620, 0x6E6F6973,
    0x73655220, 0x54007465, 0x20656D69, 0x61697254, 0x467C736C, 0x6563726F,
    0x61655320, 0x206E6F73, 0x65736552, 0x69540074, 0x5420656D, 0x6C616972,
    0x6C437C73, 0x20726165, 0x6D726F46, 0x20616C75, 0x69532045, 0x70756E67,
    0x6D695400, 0x72542065, 0x736C6169, 0x5454577C, 0x6954007C, 0x5420656D,
    0x6C616972, 0x54547C73, 0x54007C43, 0x20656D69, 0x61697254, 0x537C736C,
    0x74636570, 0x6E697461, 0x4C007C67, 0x007C5354, 0x73657551, 0x527C7374,
    0x616F6C65, 0x6F6A2064, 0x64207362, 0x00617461, 0x7C726143, 0x204C4C41,
    0x48474948, 0x444F4C20, 0x72614300, 0x616F4C7C, 0x6C612064, 0x4F4C206C,
    0x43007344, 0x447C7261, 0x67616D61, 0x61432065, 0x61430072, 0x65447C72,
    0x64617267, 0x61432065, 0x61430072, 0x65527C72, 0x72696170, 0x72614320,
    0x72614300, 0x6D65527C, 0x2065766F, 0x72677055, 0x73656461, 0x6F724620,
    0x6C41206D, 0x6143206C, 0x43007372, 0x527C7261, 0x766F6D65, 0x70552065,
    0x64617267, 0x46207365, 0x206D6F72, 0x00726143, 0x7C726143, 0x6F6D6552,
    0x43206576, 0x43007261, 0x547C7261, 0x6C67676F, 0x49562065, 0x61430050,
    0x654C7C72, 0x4320646E, 0x43007261, 0x527C7261, 0x72757465, 0x6C41206E,
    0x6143206C, 0x43007372, 0x4D207261, 0x656B7261, 0x43007C74, 0x6F747375,
    0x6173696D, 0x6E6F6974, 0x6C6E557C, 0x206B636F, 0x006C6C41, 0x74737543,
    0x73696D6F, 0x6F697461, 0x6F4C7C6E, 0x41206B63, 0x43006C6C, 0x6F747375,
    0x6173696D, 0x6E6F6974, 0x616E457C, 0x20656C62, 0x65727954, 0x75430073,
    0x6D6F7473, 0x74617369, 0x7C6E6F69, 0x62616E45, 0x5220656C, 0x20656469,
    0x67696548, 0x43007468, 0x6F747375, 0x6173696D, 0x6E6F6974, 0x616E457C,
    0x20656C62, 0x666F7250, 0x73656C69, 0x72615000, 0x50207974, 0x7C79616C,
    0x52525000, 0x0000007C,
)
# Part "trim" v10 (issue #648, Tom 2026-11-18): v9's code and list in the
# same slice, but where v9 hid an entry (no prefix matched) v10 first tries
# the pairs (prefix + suffix) at PAIRS_AT: "Championships|Season " ...
# "|Add VP", so Championships > Season N > Round M > Add VP gets a button.
# One word differs from v9 (cbz w11 -> pairs). The pair check didn't fit the
# 256-word slice: it has its own slice 0xfed600..0xfed700 of the same cave
# (43 of 64 words). tools/asm/rr3_debug_menu_filter.s, sections .text and
# .prrpairs.
FILTER10 = FILTER9[:7] + (0x34004F2B,) + FILTER9[8:]   # cbz w11, 0xfed600 (pairs)
PAIRS_AT, PAIRS_END = 0xFED600, 0xFED700
PAIRS10 = (
    0x3940002E, 0x3700006E, 0xD341FDCE, 0x14000002, 0xF940042E, 0x100003CA,
    0x3940014B, 0x34FFB18B, 0xAA0903EC, 0x3840154B, 0x3400012B, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x3840154B, 0x35FFFFEB,
    0x17FFFFF4, 0xAA0A03EF, 0x384015EB, 0x35FFFFEB, 0xCB0A01ED, 0xD10005AD,
    0xEB0D01DF, 0x54000103, 0x8B0E012C, 0xCB0D018C, 0x3840154B, 0x34FFAE8B,
    0x3840158D, 0x6B0D017F, 0x54FFFF80, 0xAA0F03EA, 0x17FFFFE4, 0x6D616843,
    0x6E6F6970, 0x70696873, 0x65537C73, 0x6E6F7361, 0x417C0020, 0x56206464,
    0x00000050,
)
PAIRS_DEVELIFIED = (
    0x9417B29B, 0xD0FF9CE8, 0x3DC06900, 0x52A80008, 0xB90043E8, 0x3D800FE0,
    0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A,
    0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100, 0xA900FE9F,
    0xF900029F, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900,
    0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0, 0x940005FB, 0x394063E8,
    0x36000068, 0xF94017E0, 0x9438A934, 0x910043F8, 0x91002314, 0xD0FF9D41,
    0x0F030480, 0x52800028, 0x91340021, 0xAA1403E0, 0xA901FFFF, 0xF90017FF,
    0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B26E, 0x90FF9CE8, 0x3DC0C500,
    0x52A80008, 0xB90043E8, 0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F,
    0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109, 0xF9400A89, 0x3DC00280,
    0xF9000D09, 0x3C808100, 0xA900FE9F, 0xF900029F,
)
# The words of the dead function in v8's slice (256 words).
FILTER8_DEVELIFIED = (
    0x9438ABD4, 0x910043F8, 0x91002314, 0x90FFA441, 0x0F030480, 0x52800028,
    0x9113CC21, 0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0,
    0xB90013E8, 0x9417B50E, 0xB0FF9CE8, 0x3DC0C100, 0xB90043FF, 0x3D800FE0,
    0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A,
    0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100, 0xA900FE9F,
    0xF900029F, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900,
    0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0, 0x9400086F, 0x394063E8,
    0x36000068, 0xF94017E0, 0x9438ABA8, 0x910043F8, 0x91002314, 0xF0FFA3A1,
    0x0F030480, 0x52800028, 0x91380821, 0xAA1403E0, 0xA901FFFF, 0xF90017FF,
    0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B4E2, 0x3DC003E0, 0xB90043FF,
    0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9,
    0x9100830A, 0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100,
    0xA900FE9F, 0xF900029F, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909,
    0x3D800900, 0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0, 0x94000844,
    0x394063E8, 0x36000068, 0xF94017E0, 0x9438AB7D, 0x910043F8, 0x91002314,
    0xF0FFA3E1, 0x0F030480, 0x52800028, 0x9133FC21, 0xAA1403E0, 0xA901FFFF,
    0xF90017FF, 0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B4B7, 0x90FF9CE8,
    0x3DC30D00, 0x52A80008, 0xB90043E8, 0x3D800FE0, 0xF94002E8, 0xF94002A9,
    0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109, 0xF9400A89,
    0x3DC00280, 0xF9000D09, 0x3C808100, 0xA900FE9F, 0xF900029F, 0xF9400949,
    0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF90002EA, 0x14000008,
    0x910043E1, 0xAA1303E0, 0x94000817, 0x394063E8, 0x36000068, 0xF94017E0,
    0x9438AB50, 0x910043F8, 0x91002314, 0xB0FFA501, 0x0F030480, 0x52800028,
    0x91257421, 0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0,
    0xB90013E8, 0x9417B48A, 0xF0FF9CE8, 0x3DC33100, 0x52A80008, 0xB90043E8,
    0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9,
    0x9100830A, 0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100,
    0xA900FE9F, 0xF900029F, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909,
    0x3D800900, 0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0, 0x940007EA,
    0x394063E8, 0x36000068, 0xF94017E0, 0x9438AB23, 0x910043F8, 0x91002314,
    0xB0FFA261, 0x0F030480, 0x52800028, 0x91225021, 0xAA1403E0, 0xA901FFFF,
    0xF90017FF, 0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B45D, 0xD0FF9CE8,
    0x3DC10100, 0x52A80008, 0xB90043E8, 0x3D800FE0, 0xF94002E8, 0xF94002A9,
    0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109, 0xF9400A89,
    0x3DC00280, 0xF9000D09, 0x3C808100, 0xA900FE9F, 0xF900029F, 0xF9400949,
    0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF90002EA, 0x14000008,
    0x910043E1, 0xAA1303E0, 0x940007BD, 0x394063E8, 0x36000068, 0xF94017E0,
    0x9438AAF6, 0x910043F8, 0x91002314, 0x90FFA441, 0x0F030480, 0x52800028,
    0x91140C21, 0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0,
    0xB90013E8, 0x9417B430, 0x90FF9CE8, 0x3DC14D00, 0x52A80008, 0xB90043E8,
    0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9,
    0x9100830A, 0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100,
    0xA900FE9F, 0xF900029F, 0xF9400949, 0x3DC00140,
)

# Calls v2 runs again: 0xe27878 (0xe2b174, the Time submenu) and 0xe278b0
# (0xe2ea74, Time Trials TTC and WTT); the filter then keeps only Time| and
# Time Trials|WTT| (v7: all of Time Trials|). Their other helper (0xe2f9f8) goes through AddCheat and
# only records a refresh function by index, as in the calls v1 keeps.
TRIM2_RUN = (0xE27878, 0xE278B0)
# v8 also runs 0xe27838 (0xe28974, Car Market: one submenu per car, per Car
# Market group and under New This Update, and Car Market By Version, which
# the filter hides). LTS (0xe2ea74, via 0xe278b0) already runs since v2.
TRIM8_RUN = TRIM2_RUN + (0xE27838,)
# v10 also runs 0xe27850 (0xa7786c, SetupChampionshipCheats: Current VP and
# Add VP per season and round; the filter keeps Add VP only).
TRIM10_RUN = TRIM8_RUN + (0xE27850,)
# part "trim": {version: sites}; patch writes the latest.
TRIM = {
    1: [(0xE266D8, (0xFC170FEC,), (0x1400234D,)),           # add-entry fn: str d12 -> b 0xe2f40c (filter)
        (0xE2F40C, FILTER_DEVELIFIED, FILTER)]
       + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS],
    2: [(0xE266D8, (0xFC170FEC,), (0x141D768B,)),           # add-entry fn: str d12 -> b 0x1584104 (filter v2)
        (FILTER2_AT, FILTER2_DEVELIFIED, FILTER2 + (0,) * ((FILTER2_END - FILTER2_AT) // 4 - len(FILTER2)))]
       + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM2_RUN],
    3: [(0xE266D8, (0xFC170FEC,), (0x141D768B,)),           # add-entry fn: str d12 -> b 0x1584104 (filter v3)
        (FILTER2_AT, FILTER2_DEVELIFIED, FILTER3 + (0,) * ((FILTER2_END - FILTER2_AT) // 4 - len(FILTER3)))]
       + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM2_RUN],
    4: [(0xE266D8, (0xFC170FEC,), (0x141D768B,)),           # add-entry fn: str d12 -> b 0x1584104 (filter v4)
        (FILTER2_AT, FILTER2_DEVELIFIED, FILTER4 + (0,) * ((FILTER2_END - FILTER2_AT) // 4 - len(FILTER4)))]
       + UNLOCK_LABELS
       + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM2_RUN],
    5: [(0xE266D8, (0xFC170FEC,), (0x141D768B,)),           # add-entry fn: str d12 -> b 0x1584104 (filter v5)
        (FILTER2_AT, FILTER2_DEVELIFIED, FILTER5 + (0,) * ((FILTER2_END - FILTER2_AT) // 4 - len(FILTER5)))]
       + UNLOCK_LABELS
       + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM2_RUN],
    6: [(0xE266D8, (0xFC170FEC,), (0x141D768B,)),           # add-entry fn: str d12 -> b 0x1584104 (filter v6)
        (FILTER2_AT, FILTER2_DEVELIFIED, FILTER6 + (0,) * ((FILTER2_END - FILTER2_AT) // 4 - len(FILTER6)))]
       + UNLOCK_LABELS
       + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM2_RUN],
    7: [(0xE266D8, (0xFC170FEC,), (0x141D768B,)),           # add-entry fn: str d12 -> b 0x1584104 (filter v7)
        (FILTER2_AT, FILTER2_DEVELIFIED, FILTER7 + (0,) * ((FILTER2_END - FILTER2_AT) // 4 - len(FILTER7)))]
       + UNLOCK_LABELS
       + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM2_RUN],
    8: [(0xE266D8, (0xFC170FEC,), (0x1407194A,)),           # add-entry fn: str d12 -> b 0xfecc00 (filter v8)
        (FILTER8_AT, FILTER8_DEVELIFIED, FILTER8 + (0,) * ((FILTER8_END - FILTER8_AT) // 4 - len(FILTER8)))]
       + UNLOCK_LABELS
       + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM8_RUN],
}
TRIM[9] = [(0xE266D8, (0xFC170FEC,), (0x1407194A,)),       # add-entry fn: str d12 -> b 0xfecc00 (filter v9)
           (FILTER8_AT, FILTER8_DEVELIFIED, FILTER9 + (0,) * ((FILTER8_END - FILTER8_AT) // 4 - len(FILTER9)))] \
    + UNLOCK_LABELS + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM8_RUN]
TRIM[10] = [(0xE266D8, (0xFC170FEC,), (0x1407194A,)),      # add-entry fn: str d12 -> b 0xfecc00 (filter v10)
            (FILTER8_AT, FILTER8_DEVELIFIED, FILTER10 + (0,) * ((FILTER8_END - FILTER8_AT) // 4 - len(FILTER10))),
            (PAIRS_AT, PAIRS_DEVELIFIED, PAIRS10 + (0,) * ((PAIRS_END - PAIRS_AT) // 4 - len(PAIRS10)))]     + UNLOCK_LABELS + [(site, (bl,), (NOP,)) for site, bl in SKIPPED_CALLS if site not in TRIM10_RUN]
# v11 (Tom, 2026-11-20, issue #648): as v10, but one tap on Add VP adds 1,000 VP
# Other: its handler (0xa81a5c) took round(top slider x 10,000) from
# 0xe3b40c(menu, 0, 10000); the call becomes `mov w0, #1000` (the next
# instruction, `mov w1, w0`, passes it on to 0x9b4848 as before).
ADD_VP_AMOUNT = (0xA81A98, (0x940EE65D,), (0x52807D00,))  # tap:   bl 0xe3b40c -> mov w0, #1000
TRIM[11] = TRIM[10] + [ADD_VP_AMOUNT]
# v12 (Tom, 2026-11-20, issue #648): as v11, plus the entry's label ("Add VP:
# [0:n]", built at 0xa81b70..), which read the same slider amount at 0xa81ba0:
# the same word there, so the entry reads "Add VP: 1,000".
ADD_VP_LABEL = (0xA81BA0, (0x940EE61B,), (0x52807D00,))   # label: bl 0xe3b40c -> mov w0, #1000
TRIM[12] = TRIM[11] + [ADD_VP_LABEL]
# v13 (Tom, 2026-11-26, issue #1139, analysis/event-replay.md): EA's "Set
# Progress" (0xa6e548(menu, round(slider x 100), stream)) resets a stream's
# events below the current % and auto-completes them above it. In trimmed
# builds it is reset-only and reads "Reset Events":
# - its three callbacks (Career > Super Group 0xe3ff38, Character > Early
#   Access 0xe40548, WTT / TTC / LTS rows 0xe503a8) pass 0 instead of the
#   slider: `fcvtzs w1, s0` -> `mov w1, #0`;
# - the one label string they share (0x3cbaf4, same length);
# - the pairs get "Career|Super Group: " + "|Reset Events", so that row gets
#   a button (Early Access stays hidden). Same pair code, 52 of 64 words.
PAIRS13 = PAIRS10[:42] + (
    0x61430050, 0x72656572, 0x7075537C, 0x47207265, 0x70756F72, 0x7C00203A,
    0x65736552, 0x76452074, 0x73746E65, 0x00000000,
)
assert PAIRS13[:35] == PAIRS10[:35] and len(PAIRS13) == 52
RESET_ONLY = [
    (0xE3FF50, (0x1E380001,), (0x52800001,)),               # Super Group:  fcvtzs w1, s0 -> mov w1, #0
    (0xE40560, (0x1E380001,), (0x52800001,)),               # Early Access: fcvtzs w1, s0 -> mov w1, #0
    (0xE503C0, (0x1E380001,), (0x52800001,)),               # WTT/TTC/LTS:  fcvtzs w1, s0 -> mov w1, #0
    (0x3CBAF4, (0x20746553, 0x676F7250, 0x73736572),        # "Set Progress"
               (0x65736552, 0x76452074, 0x73746E65)),       # -> "Reset Events"
]
TRIM[13] = [site if site[0] != PAIRS_AT else
            (PAIRS_AT, PAIRS_DEVELIFIED, PAIRS13 + (0,) * ((PAIRS_END - PAIRS_AT) // 4 - len(PAIRS13)))
            for site in TRIM[12]] + RESET_ONLY
# v14 (Tom, 2026-12-06, issue #1473, docs/ai-bench.md): v13 plus two Car
# entries for the AI lap-time bench: ALL ONE CAR (entry 58, byte
# game+0x16ea1: every AI car takes the player's car and its stats) and
# RANDOM OPPONENT CARS (59, byte game+0x16ea2: each AI car gets a random car
# from every desc in the data, hidden ones too). Two prefixes after
# "Car|Load all LODs" in the same list and slice (v10's code, 228 of 256
# words); the pairs and the rest stay as v13. Public builds get it too
# (Tom, 2026-12-06).
FILTER14 = (
    0x39400029, 0x37000069, 0x91000429, 0x14000002, 0xF9400829, 0x1000026A,
    0x3940014B, 0x34004F2B, 0xAA0903EC, 0x3840154B, 0x340000EB, 0x3840158D,
    0x6B0D017F, 0x54FFFF80, 0x3840154B, 0x35FFFFEB, 0x17FFFFF6, 0xFC170FEC,
    0x17F8E6A5, 0xB944E809, 0x1100052A, 0xB904E80A, 0x2A0903E0, 0xD65F03C0,
    0x007C4941, 0x72616843, 0x65746361, 0x6E557C72, 0x6B636F6C, 0x6843007C,
    0x63617261, 0x7C726574, 0x65766153, 0x6D616720, 0x68430065, 0x63617261,
    0x7C726574, 0x696C6156, 0x65746164, 0x65737520, 0x61642072, 0x43006174,
    0x61726168, 0x72657463, 0x7669477C, 0x72642065, 0x72657669, 0x76656C20,
    0x00736C65, 0x72616843, 0x65746361, 0x6C437C72, 0x20726165, 0x656E6F6D,
    0x20262079, 0x646C6F67, 0x61684300, 0x74636172, 0x577C7265, 0x656C6C61,
    0x44007C74, 0x67756265, 0x63615220, 0x65532065, 0x7463656C, 0x5700726F,
    0x42206265, 0x73776F72, 0x507C7265, 0x54005252, 0x7C656D69, 0x6D695400,
    0x72542065, 0x736C6169, 0x616E457C, 0x4C656C62, 0x44657669, 0x54004E4F,
    0x20656D69, 0x61697254, 0x467C736C, 0x6563726F, 0x72655620, 0x6E6F6973,
    0x73655220, 0x54007465, 0x20656D69, 0x61697254, 0x467C736C, 0x6563726F,
    0x61655320, 0x206E6F73, 0x65736552, 0x69540074, 0x5420656D, 0x6C616972,
    0x6C437C73, 0x20726165, 0x6D726F46, 0x20616C75, 0x69532045, 0x70756E67,
    0x6D695400, 0x72542065, 0x736C6169, 0x5454577C, 0x6954007C, 0x5420656D,
    0x6C616972, 0x54547C73, 0x54007C43, 0x20656D69, 0x61697254, 0x537C736C,
    0x74636570, 0x6E697461, 0x4C007C67, 0x007C5354, 0x73657551, 0x527C7374,
    0x616F6C65, 0x6F6A2064, 0x64207362, 0x00617461, 0x7C726143, 0x204C4C41,
    0x48474948, 0x444F4C20, 0x72614300, 0x616F4C7C, 0x6C612064, 0x4F4C206C,
    0x43007344, 0x417C7261, 0x4F204C4C, 0x4320454E, 0x43005241, 0x527C7261,
    0x4F444E41, 0x504F204D, 0x454E4F50, 0x4320544E, 0x00535241, 0x7C726143,
    0x616D6144, 0x43206567, 0x43007261, 0x447C7261, 0x61726765, 0x43206564,
    0x43007261, 0x527C7261, 0x69617065, 0x61432072, 0x61430072, 0x65527C72,
    0x65766F6D, 0x67705520, 0x65646172, 0x72462073, 0x41206D6F, 0x43206C6C,
    0x00737261, 0x7C726143, 0x6F6D6552, 0x55206576, 0x61726770, 0x20736564,
    0x6D6F7246, 0x72614320, 0x72614300, 0x6D65527C, 0x2065766F, 0x00726143,
    0x7C726143, 0x67676F54, 0x5620656C, 0x43005049, 0x4C7C7261, 0x20646E65,
    0x00726143, 0x7C726143, 0x75746552, 0x41206E72, 0x43206C6C, 0x00737261,
    0x20726143, 0x6B72614D, 0x007C7465, 0x74737543, 0x73696D6F, 0x6F697461,
    0x6E557C6E, 0x6B636F6C, 0x6C6C4120, 0x73754300, 0x696D6F74, 0x69746173,
    0x4C7C6E6F, 0x206B636F, 0x006C6C41, 0x74737543, 0x73696D6F, 0x6F697461,
    0x6E457C6E, 0x656C6261, 0x72795420, 0x43007365, 0x6F747375, 0x6173696D,
    0x6E6F6974, 0x616E457C, 0x20656C62, 0x65646952, 0x69654820, 0x00746867,
    0x74737543, 0x73696D6F, 0x6F697461, 0x6E457C6E, 0x656C6261, 0x6F725020,
    0x656C6966, 0x61500073, 0x20797472, 0x79616C50, 0x5250007C, 0x00007C52,
)
assert FILTER14[:133] == FILTER10[:133] and len(FILTER14) == 228
TRIM[14] = [site if site[0] != FILTER8_AT else
            (FILTER8_AT, FILTER8_DEVELIFIED, FILTER14 + (0,) * ((FILTER8_END - FILTER8_AT) // 4 - len(FILTER14)))
            for site in TRIM[13]]
# v15 (Tom, 2026-12-06, issue #1473): v14 with both bench entries readable.
# Every debug button sizes its text to fit (GUI label 0x14bafe4 / layout
# 0x10d67bc), so EA's short "ALL ONE CAR" came out huge, and EA's refresh
# 0xe32728 has no value case for entries 58 and 59 (in the full menu either):
# "RANDOM OPPONENT CARS: " ended in a bare colon. The refresh's path for
# unhandled entries up to 185 (0xe330ec, `cmp w22, #0x2b`) -> `b 0xfeeb0c`
# (tools/asm/rr3_debug_menu_values.s): for 58 and 59 it sets the text
# "One Car: ON/OFF" / "Random Opp: ON/OFF" from the bytes the handlers flip,
# every other entry goes on as before. Labels and the filter stay as v14.
VALUES_AT = 0xFEEB0C                                        # cave 0xfedf4c..0xfeeb98, its last 140 bytes
VALUES_DEVELIFIED = (
    0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9, 0x3DC002A0, 0xF9000D09,
    0x3C808100, 0xA900FEBF, 0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A,
    0xF9001909, 0x3D800900, 0xF900E66A, 0x14000008, 0x910003E1, 0xAA1403E0,
    0x940000C2, 0x394023E8, 0x36000068, 0xF9400FE0, 0x9438A3FB, 0xF94016C8,
    0xF85F03A9, 0xEB09011F, 0x54000101, 0xA9474FF4, 0xA94657F6, 0xF9402FF7,
    0xA944FBFD, 0xFD4023E8, 0x910203FF, 0xD65F03C0, 0x9438A3F7,
)
VALUES_V15 = (
    0x7100EADF, 0x540000A0, 0x7100EEDF, 0x540000E0, 0x7100AEDF, 0x17F91174,
    0x528DD429, 0x100001CA, 0x1000020B, 0x14000004, 0x528DD449, 0x3000020A,
    0x1000026B, 0x72A00029, 0xF0007BE8, 0xF9464508, 0xF9400108, 0x38696908,
    0x7100011F, 0x9A8A0161, 0x17F910F1, 0x20656E4F, 0x3A726143, 0x004E4F20,
    0x20656E4F, 0x3A726143, 0x46464F20, 0x6E615200, 0x206D6F64, 0x3A70704F,
    0x004E4F20, 0x646E6152, 0x4F206D6F, 0x203A7070, 0x0046464F,
)
assert VALUES_AT + 4 * len(VALUES_V15) == 0xFEEB98 and len(VALUES_DEVELIFIED) == len(VALUES_V15)
BENCH_VALUES = [
    (0xE330EC, (0x7100AEDF,), (0x1406EE88,)),               # refresh: cmp w22, #0x2b -> b 0xfeeb0c (menu_values)
    (VALUES_AT, VALUES_DEVELIFIED, VALUES_V15),             # menu_values + its four strings
]
TRIM[15] = TRIM[14] + BENCH_VALUES
TRIM_LATEST = max(TRIM)

# part "modes" (issue #40): the Debug Race Selector no longer offers Hot Laps
# (mode 11) and Online Multiplayer Tournament (mode 12), which EA removed
# (game_DoSetupGameMode only logs "... Mode No Longer Supported"; Hot Laps
# crashes on the loading screen).
# The selector's mode table: 31 ints at VA 0x1f80b20 in .data, file offset
# 0x1f7eb20 (.data VA = file offset + 0x2000; sites here are file offsets).
# Indexes 12..30 develified, and the same slots with 11 and 12 taken out and
# 16 (Sandbox, the first mode of the list, index 0) twice at the end, so an
# index of 29 or 30 gives the same mode as index 0, never a removed one.
MODES_TABLE = 0x1F7EB50
MODES_DEVELIFIED = (11, 12, 13, 14, 15, 17, 18, 22, 23, 24, 25, 26, 27, 28, 29, 20, 21, 19, 30)
MODES_PATCHED = (13, 14, 15, 17, 18, 22, 23, 24, 25, 26, 27, 28, 29, 20, 21, 19, 30, 16, 16)
MODES_COUNT = 29
# DebugRaceSelectScreen fill loop (0xd98a80..0xd98ac0): for mode 0..30 it got
# the name (0x9f5194), made the string, then wrote entry indexOf(mode)
# (0x9f53a0). Same 16 instructions reordered: indexOf first, and a mode not in
# the table (-1) goes on to the next mode before any string is made.
FILL_LOOP = 0xD98A80
FILL_DEVELIFIED = (
    0x2A1503E0, 0xA9007FFF, 0xF9000BFF, 0xB9001BF5,  # mov w0, w21 ; stp xzr, xzr, [sp] ; str xzr, [sp, #0x10] ; str w21, [sp, #0x18]
    0x97F171C1, 0xAA0003E1, 0x910003E0, 0x94210574,  # bl name ; mov x1, x0 ; mov x0, sp ; bl string
    0x2A1503E0, 0xF90013FF, 0x97F1723E, 0xF9400288,  # mov w0, w21 ; str xzr, [sp, #0x20] ; bl indexOf ; ldr x8, [x20]
    0x910003E1, 0x9B392016, 0xAA1603E0, 0x943B3ADF,  # mov x1, sp ; smaddl x22, w0, w25, x8 ; mov x0, x22 ; bl assign
)
FILL_PATCHED = (
    0x2A1503E0, 0x97F17247, 0x37FFFF60, 0xF9400288,  # mov w0, w21 ; bl 0x9f53a0 (indexOf) ; tbnz w0, #31, 0xd98a74 ; ldr x8, [x20]
    0x9B392016, 0xA9007FFF, 0xF9000BFF, 0xA901FFF5,  # smaddl x22, w0, w25, x8 ; stp xzr, xzr, [sp] ; str xzr, [sp, #0x10] ;
                                                     # stp x21, xzr, [sp, #0x18] (mode, and the old str xzr, [sp, #0x20])
    0x2A1503E0, 0x97F171BC, 0xAA0003E1, 0x910003E0,  # mov w0, w21 ; bl 0x9f5194 (name) ; mov x1, x0 ; mov x0, sp
    0x9421056F, 0x910003E1, 0xAA1603E0, 0x943B3ADF,  # bl 0x15da06c (string) ; mov x1, sp ; mov x0, x22 ; bl 0x1c67638 (assign)
)
# Saved mode index clamp: DebugRaceSelect.2.cfg holds the selected mode index
# (cfg +0xc; loader 0x9f4c08, base in x19) and nothing checks it. The loader's
# `bl fclose` goes to MODES_CAVE first: an index >= 29 (unsigned) becomes 0.
MODES_CAVE = 0x1BAC8F0                               # zero padding (tables/lib-code-caves.csv)
MODES_CAVE_CODE = (
    0xB9400E68,                                      # ldr  w8, [x19, #0xc]
    0x7100751F,                                      # cmp  w8, #29
    0x1A8823E8,                                      # csel w8, wzr, w8, hs
    0xB9000E68,                                      # str  w8, [x19, #0xc]
    0x1409ACFC,                                      # b    0x1e17cf0 (fclose@plt)
)
MODES = [
    (MODES_TABLE, MODES_DEVELIFIED, MODES_PATCHED),
    (0x9F6FF0, (0xF1007F7F,), (0xF100777F,)),        # ImGui combo: cmp x27, #0x1f -> #0x1d
    (0xD98A04, (0xF100797F,), (0xF100717F,)),        # screen rows: cmp x11, #0x1e -> #0x1c
    (0xD98A0C, (0x528003E8,), (0x528003A8,)),        # mov w8, #0x1f -> #0x1d
    (0xD98A20, (0xF113615F,), (0xF112215F,)),        # cmp x10, #0x4d8 -> #0x488 (31 / 29 entries of 40 bytes)
    (0xD98A28, (0x91136135,), (0x91122135,)),        # add x21, x9, #0x4d8 -> #0x488
    (FILL_LOOP, FILL_DEVELIFIED, FILL_PATCHED),
    (0x9F4E30, (0x94508BB0,), (0x9446DEB0,)),        # cfg loader: bl 0x1e17cf0 (fclose) -> bl 0x1bac8f0
    (MODES_CAVE, (0,) * len(MODES_CAVE_CODE), MODES_CAVE_CODE),
]

# part "menu": {version: sites}; patch writes the latest.
# v2 (issue #635): the corner-tap gate 0x10e8dfc calls menu_gate
# (tools/asm/rr3_debug_menu_gate.s, 41 words at 0xfecb10, this tool's slice
# 0xfecb10..0xfecbb4 of the dead benchmark-table function, cave
# 0xfec9c4..0xfede6c): no menu or pause tweak panel in OMP, online, LTS
# (WTT, TTC, community, Seasons) and Time Trial races (the Race Selector's
# event 18130 excepted).
MENU_OPEN = (0x10E8AB4,
             (0xB0007437, 0xF942EAF7, 0xAA0003F3, 0xF94002E8),  # adrp x23 ; ldr x23 ; mov x19, x0 ; ldr x8, [x23]
             (0xAA0003F3, 0xB0007474, 0xF9469294, 0x14000039))  # mov x19, x0 ; adrp x20, 0x1f75000 ;
                                                                 # ldr x20, [x20, #0xd20] ; b 0x10e8ba4
MENU_GATE_AT = 0xFECB10
MENU_GATE_DEVELIFIED = (
    0xF9000D09, 0x3C808100, 0xA900FE9F, 0xF900029F, 0xF9400949, 0x3DC00140,
    0x9100E10A, 0xF9001909, 0x3D800900, 0xF90002EA, 0x14000008, 0x910043E1,
    0xAA1303E0, 0x940008C6, 0x394063E8, 0x36000068, 0xF94017E0, 0x9438ABFF,
    0x910043F8, 0x91002314, 0xD0FFA2E1, 0x0F030480, 0x52800028, 0x9118B821,
    0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0, 0xB90013E8,
    0x9417B539, 0x3DC003E0, 0xB90043FF, 0x3D800FE0, 0xF94002E8, 0xF94002A9,
    0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109,
)
MENU_GATE = (
    0xB0007C09, 0xF945612A, 0xF940014A, 0xB40000AA, 0xB944CD4B, 0x51000D6B,
    0x7100157F, 0x54000409, 0xF942ED2A, 0xF940014A, 0xB400036A, 0x5281B10B,
    0x72A0002B, 0xF86B694C, 0xB40002EC, 0x52818F0B, 0x72A0002B, 0xB86B694C,
    0x7100619F, 0x54000280, 0x5282740B, 0x72A0002B, 0xF86B694D, 0xB40001CD,
    0x7100499F, 0x540000A1, 0xB94001AE, 0x5288DA4F, 0x6B0F01DF, 0x54000141,
    0xF94099AD, 0xB40000CD, 0xF94085AD, 0xB400008D, 0xB94031AE, 0x71001DDF,
    0x54000060, 0x52800028, 0xD65F03C0, 0x2A1F03E8, 0xD65F03C0,
)
# v3 (issue #1498 A1(b)): the same gate also hides the ImGui debug overlay.
# tools/asm/rr3_debug_menu_gate_v3.s: v2's menu_gate in 36 words (same
# checks; one `add x10, x10, #0x10, lsl #12` replaces three mov/movk pairs)
# plus imgui_orr (0xfecba0) and imgui_ldrb (0xfecba8), same 41-word slice.
# The ImGui main menu bar (0x10fa070) and the per-window begin every ImGui
# window goes through (0x10fa53c) read the switch byte 0x1fa2ba9 OR'd with
# a second flag 0x1fa2ba8 (no writer in the lib); the touch handler 0xcd5e6c
# drops touches while the switch is on. In a race menu_gate blocks, all
# three read 0: no ImGui drawn, the game takes the touches. Checked every
# frame, so ImGui turned on before the race is hidden too.
MENU_GATE_V3 = (
    0xB0007C09, 0xF945612A, 0xF940014A, 0xB40000AA, 0xB944CD4B, 0x51000D6B,
    0x7100157F, 0x54000369, 0xF942ED2A, 0xF940014A, 0xB40002CA, 0x9140414A,
    0xF946C54C, 0xB400026C, 0xB94C794C, 0x7100619F, 0x54000240, 0xF949D14D,
    0xB40001CD, 0x7100499F, 0x540000A1, 0xB94001AE, 0x5288DA4F, 0x6B0F01DF,
    0x54000141, 0xF94099AD, 0xB40000CD, 0xF94085AD, 0xB400008D, 0xB94031AE,
    0x71001DDF, 0x54000060, 0x52800028, 0xD65F03C0, 0x2A1F03E8, 0xD65F03C0,
    0x2A090108, 0x14000002, 0x39400108, 0x35FFFB28, 0xD65F03C0,
)
IMGUI_ORR, IMGUI_LDRB = 0xFECBA0, 0xFECBA8
IMGUI_SITES = [
    (0x10FA0BC, (0x2A090108,), (0x97FBCAB9,)),              # menu bar: orr w8, w8, w9 -> bl 0xfecba0 (imgui_orr)
    (0x10FA584, (0x2A090108,), (0x97FBC987,)),              # window begin: orr w8, w8, w9 -> bl 0xfecba0 (imgui_orr)
    (0xCD5EE8, (0x39400108,), (0x940C5B30,)),               # touch handler: ldrb w8, [x8] -> bl 0xfecba8 (imgui_ldrb)
]
# v4 (issue #1498, Tom 2026-12-07): the Tweakables toggle 0x13bd268 creates
# the Tweakables menu (which attaches a DebugCarPerformance to the player's
# car, 0x14e4574) only while menu_gate allows. Its callers are the pause
# panel's Toggle Tweakables (already blocked by v2) and the hardware-keyboard
# debug keys (0x109d3d8, 0x109d410), which have no cheats check.
# tools/asm/rr3_debug_menu_tweak_gate.s, 4 words at 0xfeea40 (cave
# 0xfedf4c..0xfeeb98, its free part).
TWEAK_GATE_AT = 0xFEEA40
TWEAK_SITES = [
    (0x13BD298, (0xB941C008,), (0x97F0C5EA,)),              # ldr w8, [x0, #0x1c0] -> bl 0xfeea40 (tweak_gate)
    (TWEAK_GATE_AT, (0xF0FF9CC8, 0x3DC37100, 0xB90033FF, 0x3D800BE0),
     (0xB941C008, 0x7100051F, 0x54FF0640, 0xD65F03C0)),     # ldr w8, [x0, #0x1c0]; cmp w8, #1; b.eq menu_gate; ret
]
MENU = {
    1: [(0x10E8DFC, (0x39558408,), (0x52800028,)),          # ldrb w8, [x0, #0x561] -> mov w8, #1
        MENU_OPEN],
    2: [(0x10E8DFC, (0x39558408,), (0x97FC0F45,)),          # ldrb w8, [x0, #0x561] -> bl 0xfecb10 (menu_gate)
        MENU_OPEN,
        (MENU_GATE_AT, MENU_GATE_DEVELIFIED, MENU_GATE)],
    3: [(0x10E8DFC, (0x39558408,), (0x97FC0F45,)),          # as v2
        MENU_OPEN,
        (MENU_GATE_AT, MENU_GATE_DEVELIFIED, MENU_GATE_V3),
        *IMGUI_SITES],
    4: [(0x10E8DFC, (0x39558408,), (0x97FC0F45,)),          # as v3
        MENU_OPEN,
        (MENU_GATE_AT, MENU_GATE_DEVELIFIED, MENU_GATE_V3),
        *IMGUI_SITES,
        *TWEAK_SITES],
}
MENU_LATEST = max(MENU)

# .text VMA == file offset in this build (not .data: see MODES_TABLE)
PARTS = {
    "menu": MENU[MENU_LATEST],
    "nosales": [
        (0xE278C0, (0x94001E7D,), (NOP,)),                  # bl 0xe2f2b4 (SetupSaleCheats) -> nop
    ],
    "trim": [
        *TRIM[TRIM_LATEST],
    ],
    "settings": SETTINGS[SETTINGS_LATEST],
    "race": [
        (0xD9BFE8, (0x940D31F7,), (0x52800020,)),           # bl 0x10e87c4 -> mov w0, #1
        (0xDB6E20, (0x940CC669,), (0x52800020,)),           # bl 0x10e87c4 -> mov w0, #1
        (0xD983B0, (0x940D4105,), (0x52800020,)),           # selector screen: bl 0x10e87c4 -> mov w0, #1
    ],
    "noskillcalc": [
        (0x13386CC, (0x5280202B,), (0x5280002B,)),          # mov w11, #0x101 -> mov w11, #0x1
    ],
    "modes": MODES,
    # issue #635 / #613: the pause tweak panel's "Fix Physics Steps" toggle
    # (std::function body 0x14e935c, flag 0x1f973d8) returns at once, so the
    # flag stays 0 and physics never follows the frame rate (slow motion).
    "nophysfix": [
        (0x14E935C, (0xD0005428,), (0xD65F03C0,)),          # adrp x8, 0x1f6f000 -> ret
    ],
    # #606 A8 (Tom 2026-11-11): the pause tweak panel's "Win" button (label
    # 0x430ea4, made at 0x14dfbf4) finished the race at once. Its action is
    # the member function 0x14e889c (bound through GOT 0x1f7aa00, its only
    # reference), which now returns at once, in every race.
    "nowin": [
        (0x14E889C, (0xA9BE7BFD,), (0xD65F03C0,)),          # stp x29, x30, [sp, #-0x20]! -> ret
    ],
    # issue #635 (Tom 2026-11-18): the pause tweak panel's "Player AI" toggled
    # tweakable #46 (0x146007c(46)); the value, a byte of the global tweakables
    # table (+0x15d0), is reset only at startup and read at every race start
    # (0xc2d804 sets car+0x45b from it), so it outlived the race into WTT,
    # TTC and OMP. Its std::function body (vtable 0x1edf280, slot 6) returns
    # at once.
    "noplayerai": [
        (0x14E8DF8, (0xD10183FF,), (0xD65F03C0,)),          # sub sp, sp, #0x60 -> ret
    ],
}
DESC = {
    "menu": "three quick taps in any screen corner open the menu",
    "nosales": "Sales category off, its code holds our new code",
    "trim": "limited menu for public builds: only the entries the filter keeps",
    "race": "Debug Race Selector button can show",
    "settings": "AI Skill and Race Selector are kept in files/doc/debug_menu_settings.dat",
    "noskillcalc": "skill recalculation after races starts off",
    "modes": "Debug Race Selector doesn't offer Hot Laps or Online Multiplayer Tournament",
    "nophysfix": "pause menu's Fix Physics Steps does nothing (no slow motion)",
    "nowin": "pause menu's Win button does nothing (no instant race finish)",
    "noplayerai": "pause menu's Player AI does nothing (no AI driving carried into a later race)",
}
MENU_DESC = {
    1: DESC["menu"],
    2: DESC["menu"] + ", except in OMP, online, LTS (WTT, TTC, Seasons) and Time Trial races",
    3: DESC["menu"] + ", except in OMP, online, LTS (WTT, TTC, Seasons) and Time Trial races, where the ImGui "
       "debug overlay is hidden too",
    4: DESC["menu"] + ", except in OMP, online, LTS (WTT, TTC, Seasons) and Time Trial races, where the ImGui "
       "debug overlay is hidden and the Tweakables menu doesn't open (debug keys included)",
}
TRIM_DESC = {
    1: "menu shows only Debug Race Selector, AI and Character",
    2: "menu shows only Debug Race Selector, AI, Character, PRR Website, Time, WTT and eight Car entries",
    3: "menu shows only Debug Race Selector, AI, four Character entries, PRR Website, Time, WTT and seven Car entries",
    4: "menu shows only Debug Race Selector, AI, four Character entries (two in a Character > Unlock submenu), "
       "PRR Website, Time, WTT and seven Car entries",
    5: "menu shows only Debug Race Selector, AI, four Character entries (two in a Character > Unlock submenu), "
       "PRR Website, Time, WTT, seven Car entries, Party Play and our own PRR category",
    6: "menu shows only Debug Race Selector, AI, five Character entries (Give driver levels; two in a "
       "Character > Unlock submenu), PRR Website, Time, WTT, four Car entries, Party Play and our own PRR category",
    7: "menu shows only Debug Race Selector, AI, six Character entries (Give driver levels, Clear money & gold; "
       "two in a Character > Unlock submenu), PRR Website, Time, the whole Time Trials menu, five Car entries "
       "(Toggle VIP), Party Play and our own PRR category",
    8: "menu shows only Debug Race Selector, AI, six Character entries (Give driver levels, Clear money & gold; "
       "two in a Character > Unlock submenu), PRR Website, Time, Time Trials without Time Penalty, LTS, "
       "Quests > Reload jobs data, eleven Car entries, the whole Car Market, five Customisation entries, "
       "Party Play and our own PRR category",
    9: "menu shows only Debug Race Selector, AI, six Character entries (Give driver levels, Clear money & gold; "
       "two in a Character > Unlock submenu) and Character > Wallet, PRR Website, Time, Time Trials without Time "
       "Penalty, LTS, Quests > Reload jobs data, eleven Car entries, the whole Car Market, five Customisation "
       "entries, Party Play and our own PRR category",
    10: "menu shows only Debug Race Selector, AI, six Character entries (Give driver levels, Clear money & gold; "
        "two in a Character > Unlock submenu) and Character > Wallet, PRR Website, Time, Time Trials without Time "
        "Penalty, LTS, Quests > Reload jobs data, Championships > Season > Round > Add VP, eleven Car entries, "
        "the whole Car Market, five Customisation entries, Party Play and our own PRR category",
    11: "menu shows only Debug Race Selector, AI, six Character entries (Give driver levels, Clear money & gold; "
        "two in a Character > Unlock submenu) and Character > Wallet, PRR Website, Time, Time Trials without Time "
        "Penalty, LTS, Quests > Reload jobs data, Championships > Season > Round > Add VP (1,000 VP per tap), "
        "eleven Car entries, the whole Car Market, five Customisation entries, Party Play and our own PRR category",
    12: "menu shows only Debug Race Selector, AI, six Character entries (Give driver levels, Clear money & gold; "
        "two in a Character > Unlock submenu) and Character > Wallet, PRR Website, Time, Time Trials without Time "
        "Penalty, LTS, Quests > Reload jobs data, Championships > Season > Round > Add VP (1,000 VP per tap, "
        "shown in its label), eleven Car entries, the whole Car Market, five Customisation entries, Party Play "
        "and our own PRR category",
    13: "as v12, plus Career > Super Group > ... > Reset Events; every Set Progress row is reset-only "
        "(slider ignored) and reads Reset Events",
    14: "as v13, plus Car > ALL ONE CAR and Car > RANDOM OPPONENT CARS (thirteen Car entries)",
    15: "as v13, plus Car > ALL ONE CAR and Car > RANDOM OPPONENT CARS (thirteen Car entries), shown as "
        "\"One Car: ON/OFF\" and \"Random Opp: ON/OFF\"",
}
SETTINGS_DESC = {
    1: "AI Skill is kept in files/doc/debug_menu_settings.dat",
    2: DESC["settings"],
    3: DESC["settings"] + " (a saved Dead loads as None)",
    4: "AI Skill, Race Selector and Override Server Time (YES unless saved NO) are kept in "
       "files/doc/debug_menu_settings.dat (a saved Dead loads as None)",
    5: "AI Skill, Race Selector, Override Server Time and the PRR entries Offline and Pin date are kept in "
       "files/doc/debug_menu_settings.dat (a saved Dead loads as None; Offline + Pin date start the clock "
       "at the pinned time)",
    6: "AI Skill, Race Selector, Override Server Time and the PRR entries Offline and Pin date are kept in "
       "files/doc/debug_menu_settings.dat (a saved Dead starts as None and no longer resets a Dead set in "
       "the menu at the next profile save; Offline + Pin date start the clock at the pinned time)",
    7: "AI Skill, Race Selector, Override Server Time and the PRR entries Offline, Pin date and Log (the game "
       "log, ON unless saved OFF; read by log-dex) are kept in files/doc/debug_menu_settings.dat (as v6)",
    8: "as v7, plus PRR|Old soundtrack (the 2013 soundtrack, ON unless saved OFF): garage, loading, intro film "
       "and race music follow it; the menu and intro logos songs never change",
    9: "as v8, but races shuffle in both sets: all 13 old race songs, or all 12 new ones (after PhilouFox's mod)",
}

ALIASES = {"open": "menu"}                                  # part name in the old rr3_ai_menu.py


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def sites_state(d, sites):
    got = set()
    for site, develified, patch in sites:
        w = struct.unpack_from(f"<{len(develified)}I", d, site)
        got.add("develified" if w == develified else "patched" if w == patch else None)
    if None in got:
        return None
    return got.pop() if len(got) == 1 else "partly patched"


def versions_sites(versions):
    """Every site any version writes, as (site, develified, develified);
    the longest range where versions differ."""
    out = {}
    for v in versions.values():
        for site, develified, _ in v:
            if len(develified) > len(out.get(site, ((),))[0]):
                out[site] = (develified,)
    return [(site, w[0], w[0]) for site, w in out.items()]


def versioned(d, versions):
    """0 develified, N for version N, None otherwise."""
    every = versions_sites(versions)
    if sites_state(d, every) == "develified":
        return 0
    for ver, sites in versions.items():
        own = {s for s, _, _ in sites}
        rest = [x for x in every if x[0] not in own]
        if sites_state(d, sites) == "patched" and (not rest or sites_state(d, rest) == "develified"):
            return ver
    return None


def settings_sites():
    return versions_sites(SETTINGS)


def settings_version(d):
    return versioned(d, SETTINGS)


def trim_version(d):
    if (settings_version(d) or 0) >= 5:                # v5+ holds trim v1's slice (0xe2f40c..): no v1 there
        return versioned(d, {v: s for v, s in TRIM.items() if v != 1})
    return versioned(d, TRIM)


def menu_version(d):
    return versioned(d, MENU)


VERSIONED = {"menu": (MENU, menu_version), "settings": (SETTINGS, settings_version),
             "trim": (TRIM, trim_version)}
VERSION_DESC = {"menu": MENU_DESC, "settings": SETTINGS_DESC, "trim": TRIM_DESC}


def part_state(d, part):
    if part in VERSIONED:
        v = VERSIONED[part][1](d)
        return None if v is None else "develified" if v == 0 else "patched"
    return sites_state(d, PARTS[part])


def state(d):
    out = []
    for part in PARTS:
        s = part_state(d, part)
        if s is None:
            return None
        desc = DESC[part]
        if part in VERSIONED and s == "patched":
            ver = VERSIONED[part][1](d)
            s = f"patched v{ver}"
            desc = VERSION_DESC[part][ver]
        out.append(f"{part}: {s}" + (f" ({desc})" if s.startswith("patched") else ""))
    return ", ".join(out)


# tools/mods/rr3_vp_listener.py's site: trim v10's Add VP crashes without it.
VP_LISTENER = (0x9B494C, 0xB4000080)


def problems(d):
    """Combinations rr3_build.py `patches` reports: trim v10+ show Add VP,
    which crashes the game unless the add-VP routine skips empty listeners."""
    if (trim_version(d) or 0) >= 10 and struct.unpack_from("<I", d, VP_LISTENER[0])[0] != VP_LISTENER[1]:
        return [f"trim v{trim_version(d)} shows Championships > Add VP, but tools/mods/rr3_vp_listener.py is not applied: "
                "a tap on Add VP crashes the game"]
    return []


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    s = {p: part_state(d, p) for p in PARTS}
    if any(v not in ("develified", "patched") for v in s.values()):
        return None
    on = [p for p, v in s.items() if v == "patched"]
    ver = {p: VERSIONED[p][1](d) for p in VERSIONED}
    on = [p if p not in ver or ver[p] == 1 else f"{p}@v{ver[p]}" for p in on]  # only revisions carry @vN
    return "debug-menu=" + "+".join(on) if on else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--limited", action="store_true", help="also part trim (public builds): see trim above")
    p.add_argument("--parts", help="comma list of: " + ", ".join(PARTS) + " (default: all but trim)")
    p.add_argument("--settings-version", type=int, choices=sorted(SETTINGS), default=SETTINGS_LATEST,
                   help=f"settings version to write (default: latest, {SETTINGS_LATEST}); 4: no PRR entries")
    p.add_argument("--trim-version", type=int, choices=sorted(TRIM), default=TRIM_LATEST,
                   help=f"trim version to write (default: latest, {TRIM_LATEST}); 1: AI, Character and "
                        "Debug Race Selector only, filter in SetupSaleCheats")
    p.add_argument("--menu-version", type=int, choices=sorted(MENU), default=MENU_LATEST,
                   help=f"menu version to write (default: latest, {MENU_LATEST}); 3: Tweakables still open from "
                        "the keyboard debug keys in gated races; 2: ImGui not hidden in "
                        "gated races; 1: no block in online races")
    p.add_argument("--restore", action="store_true", help="put the develified instructions back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    s = state(d)
    if s is None:
        sys.exit("unexpected bytes at a patch site: not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(s)
        return
    if a.parts:
        parts = [ALIASES.get(x, x) for x in a.parts.split(",") if x]
    else:
        parts = [x for x in PARTS if x != "trim" or a.limited]
    if a.limited and "trim" not in parts:
        parts.append("trim")
    bad = [x for x in parts if x not in PARTS]
    if bad:
        sys.exit(f"unknown part(s): {', '.join(bad)}")
    after = {x: ("develified" if a.restore else "patched") if x in parts else part_state(d, x) for x in PARTS}
    trim_v = (a.trim_version if "trim" in parts else trim_version(d)) if after["trim"] != "develified" else 0
    settings_v = (a.settings_version if "settings" in parts else settings_version(d)) \
        if after["settings"] != "develified" else 0
    for x in ("trim", "settings"):
        if x == "trim" and trim_v != 1:
            continue                                         # trim v2 is in its own cave slice
        if after[x] != "develified" and after["nosales"] != "patched":
            sys.exit(f"part {x} needs nosales (its code goes in SetupSaleCheats, which nosales makes unused)")
    if trim_v == 1 and (settings_v or 0) >= 5:
        sys.exit("settings v5+ and trim v1 both use 0xe2f40c..0xe2f478: use --trim-version 2 or later, "
                 "or --settings-version 4")
    for part in parts:
        sites = PARTS[part]
        if part in VERSIONED:
            versions = VERSIONED[part][0]
            clear = versions
            if part == "settings" and trim_v == 1:           # keep trim v1's filter (0xe2f40c..)
                clear = {v: s for v, s in versions.items() if v < 5}
            if part == "trim" and (settings_v or 0) >= 5:    # keep settings v5's code (0xe2f40c..0xe2f478)
                clear = {v: s for v, s in versions.items() if v != 1}
            for site, develified, _ in versions_sites(clear):        # clear any version first
                struct.pack_into(f"<{len(develified)}I", d, site, *develified)
            sites = versions[{"menu": a.menu_version, "settings": a.settings_version,
                              "trim": a.trim_version}[part]]
        for site, develified, patch in sites:
            w = develified if a.restore else patch
            struct.pack_into(f"<{len(w)}I", d, site, *w)
    if (part_state(d, "nosales") == "develified"
            and hashlib.sha256(d[SALES_FN[0]:SALES_FN[1]]).hexdigest() != SALES_FN_SHA256):
        sys.exit("nosales can't be restored while SetupSaleCheats (0xe2f2b4..0xe2f70c) holds new code "
                 "(rr3_username.py? restore that first): the menu would run it")
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")
    for msg in problems(d):
        print(f"WARNING: {msg}")


if __name__ == "__main__":
    main()
