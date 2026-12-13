# Debug menu (MainMenuCheatScreen) in develified libRealRacing3.so

Based on the latest develified.apk from the Project Resurrection Discord. Part
of Project Resurrection's work on Real Racing 3. Not affiliated with, endorsed
or supported by Electronic Arts. Addresses apply to that build (one APK for every GPU).
Tool: `tools/rr3_debug_menu.py` (experimental).
Full list of entries (static and run-time): [debug-menu-entries.md](debug-menu-entries.md).

Develified lib, BuildID 2de55b89018a3c996c8ef863db591296. Addresses are
virtual (Ghidra shows them +0x100000, e.g. Ghidra 0x209d6d8 = 0x1f9d6d8).
Status 2026-10-12: CONFIRMED WORKING in game (menu opens on three quick taps in the bottom-right corner, right of the main menu's messages icon).

- Labels: `_INIT_48` (0xe19598) fills an array of 317 (0x13d) std::string labels
  at 0x1f9d6d8 ("Category|Item"; index 0 = "Debug Race Selector: ").
- Class `FrontEnd2::MainMenuCheatScreen` (vtable 0x1e78918, ctor 0xe1d374, size 0x5e0).
  Built unconditionally by `MainMenuManager` (0x14c0244), stored at manager+0x420.
- 0xe1d8bc registers all 317 items with handlers from a member-pointer table at
  0x1e78b70 (16 bytes per item). 294 handlers have real code; 23 are 4-byte `ret`
  stubs. E.g. "Character|Unlock + Own Everything" = item 15, handler 0xa67184.
- Opening: a `GuiCheatProtector` widget (vtable 0x1eb8f30) is created in code
  by the cheat screen itself (0xe27258) and by PauseMenuManager (0x14df0bc),
  and can also come from GUI layout XML (factory id 0x66, 0x14a6b30). Touch
  handler 0x10e8d30 flags a touch within width/10 of any screen corner.
  Release handler 0x10e8dbc: counter +0x260 starts at -1; first corner tap
  arms it (0), each further tap must come within ~500 ms (timer 0x10e8a40,
  0x1f5 ms) or it resets; the third tap calls
  `showCheatInput` (0x10e8aa0). `onCheatInputDone` (JNI 0x10e85e0) compares the
  text with "Ironmint" (0x3f7812); on match it opens the cheat screen
  (vtable +0x128 on manager+0x420) and sets global flag 0x1fa2b28 so later
  taps skip the password.
- Gate: every step first checks byte +0x561 of the object returned by
  `[[GOT 0x1f6d5d0]+0x28]` vfunc 0x80 -> vfunc 0x20. Only writer found in game
  code: ESportsDemoBase (0xd01010), when bit 60 of its settings bitset is set.
  So normal play never shows the prompt.
- Reads of +0x561 to force for a test: 0x10e8660, 0x10e8748, 0x10e87f8,
  0x10e8ae8, 0x10e8b9c, 0x10e8dfc (`ldrb w8,[x?,#0x561]` -> `mov w8,#1`).
- Test patch (`tools/rr3_debug_menu.py`): 0x10e8dfc -> `mov w8,#1` (taps
  count), and 0x10e8ab4 -> `mov x19,x0; adrp/ldr x20 = &unlocked flag;
  b 0x10e8ba4`, so the third tap opens the menu directly without Java or the
  password. On tt-best-store-free-drives (md5 08a93af7...) the result is
  md5 026aa5a6a091fc4482e9cc9f5f06d760. Confirmed in game 2026-10-12.
- Open question: which main-menu screens include a GuiCheatProtector from
  layout XML. The pause menu one exists in code.

## Debug Race Selector screen (2026-10-13)

- With the button patches (0xd9bfe8, 0xdb6e20) the Σ button shows, but tapping it did nothing in game.
- Button id 20300 (EventMapScreen handler 0xdb58a8) goes to screen `DebugRaceSelectScreen` (registered in MainMenuManager setup 0x14bfd00).
- DebugRaceSelectScreen: typeinfo 0x1e6aa18, vtable 0x1e6a6c0, methods around 0xd98000-0xd98e00.
- Vtable slot 21 = 0xd983a0: `bl 0x10e87c4` (cheats getter); if false, calls 0x14a4f3c (pop all screens back to root). This closes the selector at once.
- Fix: 0xd983b0 `bl 0x10e87c4` -> `mov w0,#1`. Added to tool part `race`. Test lib md5 f787b4e4c5f59797a0a04675a14b7709 (project files patched/...-debug-menu-race2.gz).

## Race Selector Time Trial lap times (issue #41, 2026-10-13)

- Start function 0x9f5634(this, mode, track). Looks up series 9995 (0x270b, lookup 0xc786b8 on game+0x10da8) = DEBUG_RACE_SELECTOR, event 18130 (Laguna Seca). Overwrites that event's mode (+4, at 0x9f5ab0), track (+8), laps (+0x20), start settings, starts it via 0x135a844 (0x9f5dc8). Id +0 unchanged.
- Fallback when 9995 is missing: loop over career events matching track (0x991c8c of +8) and mode (0xc735b8 of +4), skipping [tier+0x44]==2; none -> "Event not found" dialog. Not reached with current data.
- Mode check: 0xc735c8(mode)==0x11 -> modes 0x10/0x1e go to 0x9f60ac, others get "Non-career Race Type" dialog.
- Records table game+0x478+0x9f0, lookup 0x9bb760 keyed by [event] (id) -> +8 best. TT finish 0x1043b64 and our `best` cave both use it. So all selector races share record 18130. With `best`, laps slower than that record restart forever.
- Workaround: rr3_events.py reset --event 18130. Untested in game.

## Race Selector best per track and car (issue #48, 2026-10-14)

- EventProgress record = 0x38 bytes, map node +0x28 (key +0x20); fields from save writer 0x9ba608: +0 bestResult, +4 codriverResult, +8 bestRaceTime, +0xc bestScore, +0x10 completionTime, +0x14 qualifiedPosition, +0x1c gameVersion, +0x20 seasonId, +0x28 totalRaceTimeMS (u64), +0x30 jobComplete, +0x31 bCompleted, +0x32 bPreviouslyCompleted, +0x33 bDirty. No pointers.
- Ghost name tt_replay + "[0]_[1]" (0x9b8438) with [ghost+0xfc] and [car]. Selector ghosts = tt_replay18130_<car>. Folder not traced.
  - **Correction 2026-10-19 (issue #94):** [ghost+0xfc] is the ghost owner's Cloudcell member id, not the event id; the event id is [ghost+0xf8]. See analysis/leaderboard-ghosts.md section 2. Own ghosts are tt_replay<member>_<car>.
- 9995-branch start: 0x9f5db8 bl 0x1372f90 (car) -> w2; x1 = event; 0x9f5dc8 bl 0x135a844. Hook point for a record/ghost swap.
- rename@plt 0x1e18e00, remove 0x1e18a40, access 0x1e195f0.
- Recommended (not built): swap record 18130 + ghost per (track, car) at 0x9f5dc8, stash in files/doc/race_selector_times.dat. Options compared in docs/details/debug-menu-details.md.
- 2026-10-15: option built as tools/rr3_selector_times.py (code asm/rr3_selector_times.s at 0x1ac0c40, 876 B; hooks 0x9f5dc8, 0x1024c98, 0x137cb64). Ghost id b = car | track<<16 for event 18130. Emulator test tools/tests/rr3_selector_times_test.py passes. Not in a numbered lib, not tested in game.

## Race Selector car key (issue #106, 2026-10-21)

- `w2` at 0x9f5dc8 = `0x1372f90(0x152de3c(game+0x478))`, which returns the player's **skill** for the active career stream (CareerRanking.cpp:134, "The skill for the active stream couldn't be found. Falling back to the default skill." 0x3c5034; fallback `[[0x1f6d960]+0x224]`). It is not a car. Keys 50 and 82 in `race_selector_times.dat` were skill values, so every car on a track shared one entry.
- Current car: game = `[[0x1f6d5d8]]`; index = `ldrsw [game+0xcd8]` (-1 = none; "m_currentCareerCarIndex"); car instance = `[[game+0xae8] + index*24]` (null = none); car id = `[instance+0x40]` (getter 0xca3d64). Same pattern in develified at 0x153db98..0x153dbbc and 0x154cc60..0x154cc80.
- `[instance+0x40]` is the car description id: 0xca430c looks it up with 0xc5c558 (car DB `+0xf8` sorted list, matched on `[desc+0]`). The race history upload uses `[[car+0x4938]]` = `[desc+0]` (0x15787d0, TT finish 0x1045920), which sent 6 and 382 for Tom's cars. So the two give the same id.
- Fix for `rr3_selector_times.py` v2: in `sel_start`, use that car id instead of `w2`. About 8 instructions; no new hook. Untested assumption: the selector race uses the current career car (`+0xcd8`), not another index (`+0xcdc` is set next to it at 0x153df14, meaning not traced).

## Debug Race Selector toggle: keeping it between starts (issue #102, 2026-10-21)

- Flag = 1 byte at 0x1f9d460 in `.bss` (GOT 0x1f6e598, R_AARCH64_RELATIVE). `.bss` is zeroed at load and no initialiser writes it, so the toggle is OFF after every start. Not stored in any save.
- Only writer: entry-0 handler 0xa685c4: `ldrb w9,[x8]; eor w9,w9,#1; strb w9,[x8]` (0xa685dc..0xa685e4), then `bl 0xe32728` (cheat screen refresh, x0 = cheat screen, kept in x19), then tail `b 0xa679a0` (common tail, 4 handlers use it). Nothing else is set up when it flips.
- Readers (`ldrb` of the byte): 0xd9bfe0 (ESportsMainMenu 0xd9bf40), 0xdb6e18 (EventMapScreen 0xdb6afc, a vtable method at 0x1e6c600), 0xe32a70 (menu label for entry 0, ON/OFF). All read it when the screen or label is built, so setting the byte before the career hub is built is enough. The profile load hook of part `settings` (0x12f1c0c) runs at startup, before that. Not tested in game.
- Save hook: 0xa685e4 `strb w9,[x8]` -> `b cave` (cave: `strb w9,[x8]; bl settings_save; mov x0,x19; b 0xa685e8`). x30 is saved by the handler. `rr3_patch_sites.py find 0xa685c4 0xa685fc`: free.
- File v2 (16 bytes): "RRDM", version 2, AI Skill, Race Selector (u32 0/1). A v1 loader reads 12 bytes of a v2 file and still accepts it. A v2 loader: accept >= 12 bytes; set the flag only when 16 bytes were read (v1 files are always 12).
- Space: v1 code fills 0xe2f2b4..0xe2f40c (trim follows at 0xe2f40c, rr3_username.py at 0xe2f490..0xe2f6cc). Free in SetupSaleCheats: 0xe2f6cc..0xe2f70c, 64 bytes (`find`: free). Estimated extra: hook cave 4 words, load +6..10, save +4, plus branches = about 16-18 words, so a plain add-on doesn't fit for sure. Options: compact v1 code (shared fopen helper, smaller frames) to make room in its own 344 bytes, or put the hook cave in the 64-byte gap and compact the rest. To be decided when coding.
- 2026-10-21: written as `rr3_debug_menu.py` part `settings` v2 (`settings@v2`). Space solved by a shared `open_file` helper and one 64-bit store for magic+version: main code still 344 bytes at 0xe2f2b4..0xe2f40c; `race_toggle` + path string 44 bytes at 0xe2f6cc..0xe2f6f8. Hook 0xa685e4 `strb w9,[x8]` -> `b 0xe2f6cc`. Emulator test `tools/tests/rr3_debug_menu_settings_test.py` passes. Not tested in game.

## Unlock Everything vs Lock All Streams (issue #215, 2026-11-04)

Read from the develified lib (static disassembly, not tested in game).

- **17 Character|Unlock Everything (0xa67468):** sets byte +0xdd1 of the
  object from 0x10ab9a8 to 1 and calls 0x9f01c0; then for every series in
  the list at [GOT 0x1f6d5d8]+0x11da8 (count 0xc772e4, get 0xc772ec) whose
  type ([series+0x108]+0x30) is not 6 or 9: 0x9bc298(id +0x3c, 1) and
  0xc7a7a8(id +0x40, 0, 0); then every entry of the list at
  [GOT 0x1f6d720] with state +0x288 == 3 gets 0xf879ac(x, 0); ends in the
  refresh 0xa679a0. It gives no cars, money or gold.
- **18 Character|Lock All Streams (0xa67a5c):** for every series of type 0
  only that 0x9bc164 reports unlocked, calls 0xa67b08(id, 0), the "Lock
  Series" action whose own popup says "Are you sure you want to lock this
  series? All progress will be deleted".
- So 18 is **not an undo** of 17: it deletes the progress of every unlocked
  type-0 series (also the ones unlocked by playing), and leaves the +0xdd1
  flag, the other series types and the state-3 loop as 17 set them.
  What +0xdd1 and the state-3 loop mean is not known.

## Submenus by label and button colour (issue #318, 2026-11-04)

Static disassembly of the develified lib, not tested in game.

- AddCheat (0xe266d8) splits the label on `|` (0xe268a0 / 0xe269d8,
  `mov w1, #0x7c`) and walks the parts (x24 = part index, x21 = last index).
- Every part but the last (a category or submenu) gets a button cloned from
  the template at menu+0x448, made at 0xe26e18 with
  `common/btn_store_blue.png` (string 0x39f9a5): **submenu buttons are blue**.
- The last part (the entry itself, `cmp x21, x24` at 0xe26ca4) uses the
  template at menu+0x440, `common/btn_store.png` (0x45acb8).
- Colours (2026-11-04, measured on Tom's b47-beta screenshot, so a few
  units off is possible; the PNGs from the phone give exact values): submenu
  `btn_store_blue.png` fill #00A3FF (top about #00B1FF, bottom about
  #008DFF); entry `btn_store.png` fill #FFAC19 (top about #FFC63A, bottom
  about #FF9000). Both are light vertical gradients.
- So a label with one more `|` gives one more blue submenu level, with no new
  code. `Character|Unlock Everything` (0x4738f8) and `Character|Unlock Next
  Series` (0x4631a8) are each used only by the label initializer (0xe199a8,
  0xe19a14), which copies their bytes with q-register loads (fixed length).
  Changing one space to `|` (same length) is safe:
  0x4738f8+16 and 0x4631a8+16 (the space after "Unlock") `0x20` -> `0x7c`.

## Race Selector mode list: Hot Laps hidden (issue #40, 2026-11-05)

- Both selector UIs use one 31-int mode table, .data VA 0x1f80b20 (file 0x1f7eb20; .data VA = file + 0x2000). Develified: 16,0..15,17,18,22..29,20,21,19,30. Hot Laps (11) = index 12, Tournament (12) = index 13. No writer.
- Readers: indexOf 0x9f53a0 (scans 31), modeAt 0x9f5624, inline 0x9f6378, 0x9f64a0, 0x9f706c, 0x9f7504, 0x9f7518; screen fill loop 0xd98a74 (mode 0..30 -> entry indexOf(mode)).
- Names: 0x9f5194, mode m = entry m+5 of its list (11 GAMETEXT_HOT_LAPS, 12 GAMETEXT_TOURNAMENT, 16 SANDBOX, 18 Time Trial).
- ImGui combo `Select Mode:` (DebugRaceSelectorUI) 0x9f6fdc, `cmp x27, #0x1f` 0x9f6ff0; its mode index at +0x14.
- DebugRaceSelectScreen: row vector +0x328 (40-byte entries: name string +0, mode +0x18, button +0x20), sized to 31 at 0xd98a04..0xd98a28; rows 0xd984c4; Start Race (20034) 0xd980cc starts vector[+0x294].+0x18.
- DebugRaceSelect.2.cfg loader 0x9f4c08 (base x19 = screen+0x288 or ImGui object+8): mode index at cfg +0xc, not range-checked.
- 0x9f91d0 (calls 0xcff104 for modes 0, 3..30, 32..37, 45, 46, 79) is an unrelated mode bitmask (clears bits), not the selector.
- Patched as tools/rr3_debug_menu.py part `modes` v1: docs/details/debug-menu-details.md#part-modes-hot-laps-and-tournament-hidden-issue-40.

## Party Play labels and the menu refresh (issue #215, trim v5, 2026-11-06)

Question: does the limited menu (`trim` v5, which keeps `Party Play|`) show
the Party Play entries as the full menu does, or do some of them need a
setup call that `trim` turns into nop? Static check on the develified lib:

- The ten labels (`Party Play|Force 1 Player` ... `Party Play|AI Opponent
  Count: `, indexes 256–265) are referenced only by the static label
  initializer (`0xe1c600..0xe1c7c8`). Their handlers (`0xa73bfc..0xa7464c`)
  are wired by the static handler setup, which `trim` leaves running. None
  of the skipped setup calls (`SKIPPED_CALLS`) touches them: the three in
  that area of the lib are MTX (`0xa76a68`), Championships VP (`0xa7786c`)
  and Career Tutorial (`0xa77c18`).
- Handlers: Force N Players call `0x1460c48(713, n)`; Force AI Drivers
  sets a byte; Enable AI Opponents toggles byte `+0x16e82` and AI Opponent
  Count (`0xa7464c`) stores the result of `0xe3b40c(menu, 0, 39)` at
  `+0x16e84` of the same object (not followed further);
  both end in the menu refresh `0xe32728`, as Debug Race Selector does.
- The refresh `0xe32728` walks the buttons (`menu+0x450`; empty slots
  skipped) and keeps each label's last `|` part. Per index it uses, in order:
  1. a refresh function from the map at `menu+0x578`. Only `0xe2f9f8` adds to
     it (87 callers), and `0xe2f9f8` creates its own runtime entry through
     AddCheat, so no static entry has one; `0xe1d530` / `0xe1d690` only
     create and free the map;
  2. index 0 (Debug Race Selector) inline at `0xe32a6c`;
  3. a switch on indexes 21–314 (table `0x4d9566`, base `0xe32994`), then
     for static indexes below 317 a second switch on 186–296 (table
     `0x4d97b2`, base `0xe33084`). Indexes 256–265 take the default case in
     both; the default (`0xe334c8`) only special-cases 252–255.
- So "Enable AI Opponents: " and "AI Opponent Count: " get **no value**
  from the refresh in the full menu either (not followed to the end of the
  default path `0xe33610`). Whatever the full menu shows, the limited menu
  shows the same: `trim` changes nothing for Party Play but whether the
  buttons exist. To confirm in game: #259, "Debug menu limited (trim v5)".

## Time submenu (issue #439, 2026-11-09)

Static analysis of the develified lib; what `trim` v6 keeps was listed with
`tools/rr3_debug_menu_entries.py LIB --kept --runtime` on the develified lib
patched with `rr3_debug_menu.py --limited`. Not tested in game on trim v6
(#259, "Time and WTT work").

The category has two static entries (109, 110) and the runtime entries of
`SetupTimeCheats` (`0xe2b174`, called from the menu builder at `0xe27878`;
trim v2 and later let it run again). The runtime entries are added through
`0xe2f9f8` (label, action, refresh) with `std::function`s binding
`MainMenuCheatScreen` member functions:

| Entry (label) | Handler | What it does |
|---|---|---|
| `Time|Override Server Time: ` (109) | `0xa68848` | toggles the byte `0x1fb5520` (GOT `0x1f6dcf8`). YES = the game's time `0x14163f4` is `time(NULL)` + Server Time Offset (the phone's clock); NO = Cloudcell's cached server time. YES by default and kept by `settings` v4/v5 |
| `Time|Force Unreliable:` (110) | `0xa68860` | toggles the byte `0x1fb5521` (GOT `0x1f6e5b0`). **No effect in develified or our builds** (below). Not kept |
| `Time|Now` (shows a time) | action `0xa68878(0)`, refresh `0xa688fc` | info row: `"[0]\n[1] :: Is Reliable: [2]"` with the game's current time and YES/NO from `0x1416554`. Tapping adds 0 s, so it only refreshes |
| `Time|UTC` (shows a time) | same | info row: `"UTC Time\n[0]"` with the game's time in UTC |
| `Time|Reset` | `0xa688cc` | Server Time Offset = 0 |
| `Time|Add Days` / `Hours` / `Minutes` / `Seconds` | `0xa68878(n)`, n = 86400 / 3600 / 60 / 1 | Server Time Offset += n × step (below) |
| `Time|Remove Days` / `Hours` / `Minutes` / `Seconds` | `0xa68878(−n)` | Server Time Offset −= n × step |

- **Server Time Offset** is the int at `0x1fb5524` (GOT `0x1f6e5b8`). It is
  not an entry of its own: the Add / Remove / Reset buttons change it. The
  string "Server Time Offset (seconds)" belongs to a developer (ImGui)
  window, not this menu.
- **Step:** `0xa68878` adds `([screen+0x52c] + (int)([screen+0x534] ×
  (float)[screen+0x530])) × n`. What sets those three screen fields was not
  traced; most likely the step is 1 (one day per tap of Add Days). To check
  in game.
- After every Add / Remove / Reset the handler calls `0x9a93e8` on
  `ChampionshipData` (`StaticData+0x98`), so Seasons rounds and LTS follow
  the new time at once (inferred from the callee).
- **The offset only counts with Override Server Time YES:** `0x14163f4`
  adds it only in that branch. With NO, Add / Remove change nothing the
  game shows.
- **Not kept:** the offset is in `.bss`, so it is 0 after every start,
  except that `settings` v5's Pin date (`rr3_debug_menu.py`) sets it at
  start (offset = pinned time − now).
- Moving the clock moves everything timed by `0x14163f4`: WTT weeks, LTS,
  Seasons rounds, the OMP race rotation and the daily race
  ([daily-races.md](daily-races.md)).

**Why Force Unreliable does nothing.** Its byte has five readers:
`0xe32e10` / `0xe32e20` (the menu's YES/NO label), `0x1416b80` and
`0x1417328` (developer ImGui overlays: "Reliable Time", "Force Unreliable
Time"), and the original "is the time reliable" check at `0x1416554`. The
develified lib replaced the first two instructions of that check with
`mov w0, #1; ret` (the community offline M$ patch,
[offline-progress.md](../docs/offline-progress.md)); the original body
after it (`0x141655c`: `ldrb w8, [x8]` ; `cbz` … `mov w0, wzr`) is dead.
So the time is always "reliable", the Now row always shows "Is Reliable:
YES", and the toggle only changes its own label. In EA's original lib it
made the game treat its time as unreliable (not traced further).

## Blocking the menu in online and leaderboard races (anti-cheat, 2026-11-10)

Static disassembly of the develified lib, not tested in game. Design issue:
#635 (linked from #606). Written as `rr3_debug_menu.py` part `menu` v2 (gate
at 0xfecb10) and part `nophysfix` (Tom 2026-11-10: block in OMP, LTS and
every Time Trial; remove Fix Physics Steps; clock entries stay):
docs/details/debug-menu-details.md.

**One gate for both ways in.** The main menu and the pause menu use the
same `GuiCheatProtector` class, so the same release handler (0x10e8dbc):

- 0x10e8dfc `ldrb w8, [x0, #0x561]` (part `menu`: `mov w8, #1`) then
  `cbz w8` → nothing happens. Every corner tap passes here; the third tap
  calls 0x10e8aa0 (part `menu` jumps from 0x10e8ab4 to 0x10e8ba4).
- 0x10e8ba4 shows the protector's own hidden panel `[protector+0x250]`
  (0x10bd3d8), adds it, then opens `[[protector+0x158]+0x420]` vfunc +0x128
  (the cheat screen in the main menu). A fourth path (0x10e8e40: panel
  already shown, bit 7 of `+0x209`) hides it again (0x10e8e7c).
- **Pause menu (PauseMenuManager 0x14defxx):** creates the protector at
  0x14df0bc (stored at `+0x288`), then puts two panels into the protector's
  hidden panel with 0x10e8f20 (`ldr x0, [x0, #0x250]` ; add child): a
  0x410-byte panel (0x14df14c) and a 0x240-byte one (0x14df198). Then
  `CreatePauseTweaksCheatButtons(this, panel)` (0x14df1a4) fills the first.
  So on our builds (part `menu`) the third corner tap in the pause menu
  shows the tweak panel. Inferred from the code; Q2 of
  analysis/frame-rate.md (branch `claude/fps-physics-research`) is still
  open for an in-game check.
- The pause panel's buttons (strings 0x14df6b4..0x14e0e7c): Toggle
  Tweakables, Toggle ImGui, **Win** (0x14dfbc0, finishes the race at once; Tom 2026-11-10, #606 A8; action 0x14e889c via GOT 0x1f7aa00, removed by part `nowin`), **Lose**, **Restart**, Reset Quest, Reload
  Events + Jobs, Hot Reload Jobs, Dmg Car 1X/5X/10X, **Dmg Opp 5X**, Repair
  Car, Free cam, Orbit cam, **Player AI**, Debug pause, Force Rookie FTUE,
  CTRL'd eXplosion, Get Assets, Reload materials / HUD planes / GameText,
  Decrement / Increment Player Skill, Toggle Quest Debugging Mode, Native
  Crash, **Fix Physics Steps**. `trim` filters none of them (they are not
  `AddCheat` entries).
- So a gate at 0x10e8dfc (`bl` to a check instead of `mov w8, #1`) closes
  both the main cheat screen and the pause panel. x0 is not used after it
  (reloaded at 0x10e8e38), x19 holds the protector, x30 is saved by the
  handler's prologue; a leaf check using x8..x10 needs no stack.

**Flags that outlive the panel.** "Fix Physics Steps" is a `.bss` byte
(0x1f973d8, toggle 0x14e935c): set in a career race's pause panel, it
stays on for every later race until the game restarts, WTT included. The
gate alone doesn't stop that.

**Player AI and Debug pause (traced 2026-11-18, #635).** Player AI
(`operator()` 0x14e8df8, vtable 0x1edf280) toggles tweakable #46
(0x146007c(46)): a byte in the global tweakables table
(`[[GOT 0x1f6d670]+0x15d0]`, pointer at `+0x15d8`), set to its default
(`.bss` 0x1fb5858) by the tweakables setup 0x144c728 at startup and from
the "reset tweakables" entry #0x32b only. Every race start reads it
(0xc2d804(car, w1): `car+0x45b` = (#46 off) && w1; ~50 callers in many
modes, TT at 0x104555c; also 0xb1c858, 0xd6071c), so it carries over into
blocked races. Removed by part `noplayerai`. Debug pause (`operator()`
0x14e8f34) only posts `GuiEvent_ResumeGame` (0x10e939c → 0xb10604):
nothing carried over. Other toggles (Free cam, Orbit cam, Player Skill
+/-, Toggle Tweakables / ImGui) not traced.

**What race is running.** `game = [[GOT 0x1f6d5d8]]`:

- `[game+0x10d88]` = current game mode object, 0 outside a race (race end
  stores 0, 0x10af2e4). Set during the race, its pause menu and results.
- `[game+0x10c78]` = race mode number. `game_DoSetupGameMode` (0xb088fc,
  byte jump table 0x4b7e86, 31 cases) builds: 0 Elimination, 1 HeadToHead,
  2/13 StandardRace, 4/5 BellRing, 6 SpeedRecord, 7 ConeChallenge, 8
  Autocross, 9 SpeedSnap, 10 DragRace, 11/12 removed (Hot Laps / OMP
  Tournament), 14 Tutorial, 15 Demo, 16 Sandbox, 17 Hunter, **18
  TimeTrial** (0x1040bd4), 19 Fuel (0xffb0e8), 21 SpeedGate, 22
  PromotionalRace, 25 PromotionalSpeedSnap, 26 PromotionalAutocross, 27
  CarDebugViewer, 28 TrackPerformanceProfiling, 29 TrackPreview, **24
  (0x18) online multiplayer** (made by `[game+0x54c0]` vfunc +0x60, the
  online MP object). 3, 20, 23, 30 not named here.
- `[game+0x113a0]` = current event; **not cleared after the race** (stale
  in menus). Its stream: `[[event+0x130]+0x108]`; `+0x30` = stream type,
  **7 = LTS** (WTT, TTC, plain and community LTS, championship / Seasons
  rounds; the TT finish checks it at 0x1044b28), `+0x10` = stream id
  (0xc4080c on it = competition, sub type 2: WTT or TTC).
- OMP: `[[GOT 0x1f6dac0]]+0x4cc` = OMP state, 3..8 = match in progress
  (rr3_omp.py `stock`).
- **Every Time Trial uploads** its result and ghost (career TTs too:
  0xf4e708 for a normal TT, 0xf4e898 for a competition;
  leaderboard-ghosts.md §3), so "a TT that posts to a leaderboard" is any
  mode-18 race, not only LTS.

**Clock entries.** `Time|` Add / Remove / Reset, WTT Set Active / Before
Start / After End and `settings` v5's Pin date all move one offset (or
the phone clock with Override Server Time YES). They are used from the main
menu, before any race, so a race-time gate can't see them. With Override
Server Time YES (our default) the game's clock is the phone's clock: a
player can change the WTT week without the menu by changing the date in
Android settings. Only a server check (#606 T1) closes that.

**Cave space:** `rr3_patch_sites.py caves`: 0xfecb10..0xfede6c (4956
bytes, benchmark table function, no `requires`) is free; 0x1584628..0x15846a8
(128 bytes) too. `find 0x10e8dfc 0x10e8e00`: only `rr3_debug_menu.py menu`
(our own site). `find 0x14e935c 0x14e9364`: free.

## Penalty settings in the pause panel's ImGui and Tweakables (issue #690, 2026-11-12)

Question (Tom): can the pause tweak panel's developer windows switch race
penalties off? Develified lib, static disassembly only; **not checked in
game**. Method: an ADRP+ADD/LDR cross-reference index of every string, the
lib's FDE table for function bounds, then the code around each use of a
penalty, disqualification or off-track string.

> **Correction (2026-12-07, #1498):** "display only" holds for the penalty
> windows below, not for ImGui as a whole. The Racers window edits a car's
> performance (`Override*` top speed, acceleration, grip, …) through a
> `DebugCarPerformance`, and the ImGui switch isn't covered by `menu@v2`.
> See [imgui-stat-overrides.md](imgui-stat-overrides.md).

**ImGui windows (Toggle ImGui): display only.** Every ImGui label with
"penalty" in it is drawn with text widgets, never an input:
- OMP P2P race state window (0x1004b9c): `CollapsingHeader("Penalty
  State")` (0xb700d0) opens a table (0x1004380) with columns Type / Applied
  Time (ms) / Threshold (ms) and rows Off-Track, Corner Cutting, Collision,
  all `TextUnformatted` (0xb5791c) and `Text("%d")` (0xb57924) of the
  object's fields +0x38..+0x48;
- car servicing window (0xd1e60c): `Is Penalty` Yes/No via `LabelText`
  (0xb58020), a repair-item flag, not a race penalty.
The ImGui API names are inferred from the arguments (label + NULL, fmt +
value, label + flags -> bool). The Time Trial penalty times
(`TT_OffTrackPenaltyMs`, `TT_CollisionPenaltyMs`,
`TT_OffTrackContinuousPenaltyMs`, `TT_OffTrackPenaltyIntervalMs`, read at
0x1041a74) and the OMP ones (`OMP_*PenaltyTime`, 0x10041f8..0x10042f4) are
server config keys, not ImGui or tweakable values. Not traced: the ImGui
windows with no penalty label (Camera, car engine "Edit Gear Ratio", ...)
and `FrontEnd2::ImGuiMainMenu`; no ImGui tweakables editor was found
(`ShowDebugTweakables` has no code reference).

**Tweakables menu (Toggle Tweakables): two Time Trial damage limits.**
`FrontEnd2::TweakablesMenu` edits tweakables in game
(`GuiEvent_TweakableUpdate` / `Increment` / `Decrement`; built by
0x14e2b60, "Close / Hide Tweakables"). The pause panel's "Toggle
Tweakables" (0x14dfa14) runs two bound member calls (built 0x14df8c0..
0x14df990):
1. `GuiCheatProtector` 0x10e8cdc on the pause menu's protector
   (`[pause+0x288]`): removes the protector's hidden panel (`+0x250`), so
   **the debug panel closes** (Tom: "the button that hid the debug menu");
2. 0x13bd268 on the global at 0x1fa1d00 (GOT 0x1f6dc88): if a Tweakables
   menu is open (`+0x1800`) it closes it; otherwise it creates one
   (0x14e2b60) **only if `+0x1c0 == 1`**, else nothing. What sets
   `+0x1c0` was not found (the lib's only constant write of 1 to a `+0x1c0`
   field is in unrelated code, 0x1c15ccc). Tom only ever saw the panel
   close, so in normal play the flag is probably not 1 and the menu does
   not open.
"Toggle ImGui" is `$_0` of CreatePauseTweaksCheatButtons (vtable 0x1edef80,
`operator()` 0x14e885c): it flips one global byte (GOT 0x1f6e7a0), so ImGui
stays on across races once toggled. Tweakables are 0x78-byte entries of one table (object at GOT
0x1f6d670), registered in 0x142c318; each has an id and a bound pointer to
its value. Two Time Trial ones:

| Tweakable | id | value at obj+ | Read by |
|---|---|---|---|
| `TWEAKABLE_TIMETRIAL_MAXDAMAGE` | 639 (0x27f) | 0x12b50 (ptr +8) | 0x1042034 |
| `TWEAKABLE_TIMETRIAL_PENALTY_MAXDAMAGE` | 640 (0x280) | 0x12bc8 (ptr +8) | 0x10421a8 |

Both reads are in 0x1041f90, the Time Trial damage check (x19 = the
TimeTrialMode, s0 = the damage). The mode's penalty action at +0x5f8 picks
the limit:
- action 1: damage above `TIMETRIAL_MAXDAMAGE` **disqualifies** the run
  (+0x5fc = 2; logs "Progression" / "Disqualified" with Event Name and
  Damage);
- action 2: damage above `TIMETRIAL_PENALTY_MAXDAMAGE` calls 0x102d884 with
  +0x61c (the penalty, inferred) and updates every car's HUD.
So raising either limit in the Tweakables menu, if it opens (see the
`+0x1c0` condition above), lets a player crash in a Time Trial with no
disqualification or damage penalty. The values live in
memory, so a change made in a career race (where `menu` v2 allows the pause
panel) probably stays for later races, WTT included, until the game
restarts (as Fix Physics Steps did, #613). The menu lists its tweakables by
section; `tweakablesections.def` only orders the sections (0x145ed20: when
the file can't be opened, 0x145f318 still walks the section list built in
code), so if the menu opens the two limits are very likely in it. No other tweakable or
debug menu entry touches penalties (the only menu ones are Time Trials ›
Time Penalty, hidden in `trim` v8, and OMP › Disable Idle Disq, hidden in
every `trim` version).

Open (in game): whether Toggle Tweakables ever opens the Tweakables menu
on our builds (Tom: it only hides the panel), and if so whether it lists
the Time Trial section; whether an ImGui window or the Tweakables overlay,
left open in a career race, stays usable in a later WTT (a global toggle
would bypass `menu` v2's gate).

## Button text size and missing values (issue #1473, trim v15, 2026-12-06)

Tom's screenshot of the limited menu on trim@v14: Car › ALL ONE CAR in a
very large font, RANDOM OPPONENT CARS and Load all LODs ending at their
colon. Static analysis of the develified lib:

- **Text size is fitted, per text.** The refresh `0xe32728` sets each
  button's text with `0x14bafe4(button, text, -1)` (GUI label at
  `button+0x3d8`). The label's layout `0x10d67bc` searches for the
  largest size that fits the box. If the fitted text is under 0.3 of the
  box height (`0x3e99999a`) or holds a newline, the label switches to its
  two-line mode (`+0x304` = 2, `+0x2dc` = 0, latched by `+0x2d9`). There
  is no size per entry and no flag: a short text fills the button, a long
  one gets small.
- **No value for 58–61.** The first switch (`0x4d9566`) sends entries 58,
  59, 60, 61 to `0xe32a7c`; under 317 they go to `0xe33058`, then
  `0xe330ec` (entries up to 185: only 43, 85, 86 have a case), the default
  `0xe334c8` and `0xe32f10`, which sets the label's last part as it is.
  So `RANDOM OPPONENT CARS: ` and `Load all LODs: ` keep EA's bare `: `,
  in the full menu too; "Labels ending in `: ` get a value"
  (debug-menu-entries.md) is not true for these.
- **Handlers:** 58 `0xa67fe0` and 59 `0xa68004` flip `game+0x16ea1` /
  `+0x16ea2` and end in the refresh. 60 ALL HIGH LOD `0xa68028` flips
  `game+0x16ea0` and returns without a refresh. 61 Load all LODs
  `0xa6804c` is not a switch: it builds the LOD mapping text "All
  Lods\nA,9999999\n..." (`0x395834`) under `CAR_LOD_MAPPING_CUBEMAP`
  (`0x47a3aa`), applies it (`0x13c6448`, `0x11782e4`; not followed) and
  ends in the refresh. A one-shot action with no ON/OFF state: its `: `
  has nothing to show, and only a label change (no colon) would tidy it.
- **trim v15** sets 58's and 59's text itself (`0xe330ec` → `0xfeeb0c`,
  `tools/asm/rr3_debug_menu_values.s`): "One Car: ON/OFF", "Random Opp:
  ON/OFF". Details: docs/details/ai-difficulty-details.md, "trim v10 to
  v15". Not tested in game.
