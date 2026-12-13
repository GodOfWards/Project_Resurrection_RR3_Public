#!/usr/bin/env python3
"""Open EA's debug menu on iOS (RealRacing3 14.0.1) and keep the Debug Race
Selector working, keep its settings between game starts, no Sales
entries, no skill recalculation, no removed race modes, and (part `trim`,
for beta and public builds) a limited menu. The iOS twin of
tools/rr3_debug_menu.py parts `menu`, `race`, `settings`, `nosales`,
`noskillcalc`, `modes` and `trim`. Every byte:
ios/docs/details/ios-patch-details.md sections 4, 5, 17, 20, 30, 31
(settings v5), 32 (trim v7), 38 (trim v8), 39 (settings v6, trim v9),
41 (menu v2, nophysfix, nowin, trim v10/v11), 54 (noplayerai), 55
(settings v7/v8), 56 (trim v14/v15), 66 (settings v9..v12, PRR|Old
soundtrack), 70 (trim v16/v17, Reset Events), 79 (trim v18/v19, AI
bench entries) and 80 (trim v20/v21, their values).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.15 (2026-12-09, = Android trim v15, issues #1473, #1591): part
`trim` v20 / v21 = v18 / v19 with both bench entries readable. EA's menu
refresh 0x1002ec014 (= Android 0xe32728) has no value case for entries 58
and 59, so "ALL ONE CAR" came out huge (the button sizes its text to fit)
and "RANDOM OPPONENT CARS: " ended in a bare colon. Its path for the
entries up to 185 it doesn't handle (0x1002ec9a8 `cmp w25, #0x2b`) -> `b
0x102b51a10`: new code (ios/tools/asm/rr3_ios_debug_menu_values.s, 136
bytes in the settings slot after the soundtrack code) sets entry 58's text
to "One Car: ON/OFF" (game+0x16181) and 59's to "Random Opp: ON/OFF"
(game+0x16182; game = [0x103250e48]), then joins the refresh where it sets
a text (0x1002ec840); every other entry goes on as before. Labels and
filter as v18. The default is v20. Section 80. Untested in game.

Version 1.14 (2026-12-09, = Android trim v14, issues #1473, #1591;
docs/ai-bench.md): part `trim` v18 / v19 = v16 / v17 plus two Car entries
for the AI lap-time bench, Car > ALL ONE CAR and Car > RANDOM OPPONENT
CARS (i00 labels 0x102586f30 "Car|ALL ONE CAR", 0x102586f40 "Car|RANDOM
OPPONENT CARS: "). Two prefixes, "Car|ALL ONE CAR" and "Car|RANDOM
OPPONENT CARS", after "Car|Load all LODs" in the prefix list at
0x102b4f400, which grows from 775 to 816 bytes (to 0x102b4f730; the tail
0x102b4f707..0x102b4f730 was zero). Same filter code (its `adr x10` still
points at 0x102b4f400). Was the default in v1.14 (Android v15 came in
v1.15). Section 79. Untested in game.

Version 1.13 (2026-11-26, = Android trim v13, issue #1139;
analysis/event-replay.md): part `trim` v16 / v17 = v14 / v15 plus Career >
Super Group > [group] > [series] > Reset Events. EA's Set Progress
(0x1002bfa48(menu, round(top slider x 100), stream), = Android 0xa6e548)
resets a stream's events below its current % and auto-completes them
above it; in v16 / v17 its three callbacks (Super Group 0x1002f9890, Early
Access 0x1002fa340, WTT / TTC / LTS rows 0x10030c570) pass 0 (`fcvtzs w1,
s0` -> `mov w1, #0`), so a tap only resets. The label "Set Progress"
(0x102588e2d, one string for the three rows) reads "Reset Events": iOS
copies its first 8 bytes from the string and writes the last 4 ("ress")
as an immediate at each row (0x1002e1cd0/d4, 0x1002e2144/48,
0x1002f2e6c/70), so those two words per row change too ("ents"). The
pair list gets "Career|Super Group: " + "|Reset Events" (filter code
unchanged; the list grows to 0x102b51528,
ios/tools/asm/rr3_ios_debug_menu_filter_v16.s). Early Access stays
hidden. Android v13 is v12 + this; iOS has Android v10's Add VP (trim v14)
but not v11/v12's fixed 1,000 VP, so iOS v16 = Android v10 + v13's Reset
Events. The default is v16 (needs vp-listener, as v14). Section 70. Not
tested on an iPhone.
Version 1.12 (2026-11-26, = Android settings v8 and v9, issue #957):
part `settings` v9..v12, PRR|Old soundtrack (ON = RR3's 2013 soundtrack,
the default; OFF = EA's 14.0.1 one), in static entry 216 (i00 "System|
Simulate Track Load Fail: ", whose simulated failure is then off). Byte
0x103251ee8: 0 = old, 1 = new; kept in the settings file's flags bit 4
(Android: bit 3, which is Simon's graphics bit on iOS). With the old
soundtrack the garage plays the menu song, the loading and intro film songs
are the 2013 ones (served), and a race queues the 13 old race songs,
shuffled. v9 = v7 + the switch, the new soundtrack playing the track's 3
songs (= Android settings v8); v11 = v7 + the switch, the new soundtrack
queueing EA's 12 race songs, shuffled (= Android settings v9, based on
PhilouFox's race-music mod); v10 / v12 = the same on v8 (with
rr3_ios_graphics.py). The default is v11. iOS has no PRR|Log (Android
settings v7), so iOS v9..v12 carry everything of Android v8/v9 but the log.
Code: ios/tools/asm/rr3_ios_debug_menu_music.s, 344 bytes at 0x102b518b0
(this part's slot), paths at 0x102b4fc80 (740 bytes) and, v11/v12,
0x102b50980 (480 bytes); two words of the settings code change (0x102b51740
load, 0x102b51794 save). Needs the 2013 songs and LoadingScreen_EA.mp3
served to iPhones (asset update, with rr3_ios_asset_path.py). Section 66.
Not tested on an iPhone.
Version 1.11 (2026-11-19, = Android trim v10, issue #648, the Add VP
stopgap): part `trim` v14 / v15 = v12 / v13 plus Championships > Season N >
Round M > Add VP: the menu builder's call 0x1002e0c80
(SetupChampionshipCheats 0x1002c82ac = Android 0xa7786c) runs again, and
where no prefix matched the filter tries a second list of (prefix, suffix)
pairs, "Championships|Season " + "|Add VP" (one word of the filter code
differs, +0x1c `cbz w11, pairs`; the pair check, 164 bytes, follows it at
0x102b51460 in trim's own slot; ios/tools/asm/rr3_ios_debug_menu_filter_v14.s).
Needs ios/tools/mods/rr3_ios_vp_listener.py: without it a tap on Add VP
crashes the game; problems() says so (rr3_ios_build.py prints it). The
default is v14 (the command line's default was still 10 in v1.8, below
the part's own 12: both are 14 now). v15 = v14 + rr3_ios_graphics.py's
check. Section 56. Not tested on an iPhone.
Version 1.10 (2026-11-19, = Android settings v6, issue #911): part
`settings` v7 = v5 with one word changed (0x102b516c0, +0xc0 of the code:
`csinv w9,w9,wzr,ne` -> `b.eq 0x102b516d0`): a saved AI Skill Dead leaves
AI Skill as it is instead of writing None. The load hook (last `ret` of
0x1006f80f8) also runs after every profile save (SaveManager's update/save
path 0x100646248 calls it, as well as its load 0x100649090), so v5 turned
a Dead set in the menu back into None before the race. A saved Dead still
starts as None (AI Skill's start value). v8 = v7 + v6's two
rr3_ios_graphics.py hooks. The default is v7 (`settings@v7`); v4..v6 are
still read and written with `--settings-version`. iOS revision numbers
differ from Android's (iOS v6 is Simon's graphics revision): iOS v7/v8 =
Android v6. Android settings v7's PRR|Log (#904, log-dex) is not ported:
it switches the Android-only dex logger. Section 55. Not tested on an
iPhone.
Version 1.9 (2026-11-19, = Android rr3_debug_menu.py part `noplayerai`,
#635): part `noplayerai`, in the defaults as on Android: the pause tweak
panel's "Player AI" (std::function vtable 0x102bdfaf0, call operator
0x1007dfacc = Android 0x14e8df8) toggled tweakable #46, which every race
start reads and only a restart resets; its call operator now returns at
once. Section 54 of ios-patch-details.md. Not tested on an iPhone.
Version 1.8 (2026-11-15): part `trim` v12 / v13 = v10 / v11 with the
prefix list moved to 0x102b4f400 (Simon's startup toast, rr3_ios_graphics.py
graphics@v2, now holds 0x102b4ec00..0x102b4f30d); the default is v12. v10 /
v11 (i12-beta) are still read, and their old list address is not refused or
overwritten when it holds the toast. Section 48 of ios-patch-details.md.
Version 1.7 (2026-11-13, the b56 ports): part `menu` v2 (= Android menu
v2, #635): the tap gate 0x10054146c calls a check (156 bytes at
0x102b51c00, ios/tools/asm/rr3_ios_debug_menu_gate.s) that keeps the menu
and the pause tweak panel closed in OMP matches, online races, LTS races
and Time Trials (the Race Selector's event 18130 excepted);
`--menu-version 1` writes v1, which `check` reads as plain `menu`. Parts
`nophysfix` (0x1007e01e8, Fix Physics Steps' toggle -> ret; = Android
0x14e935c) and `nowin` (0x1007df44c, Win's action -> ret; = Android
0x14e889c), in the defaults as on Android. Part `trim` v10 (the default; =
Android trim v9, #690, #717): Android v9's prefix list (no Time Penalty;
#683's list; Character > Wallet), 775 bytes at 0x102b4ec00 after
__eh_frame, read by the same filter code at 0x102b51400 (only its `adr`
changed); Car Market as v8. v11 = v10 + rr3_ios_graphics.py's check (as
v9 = v8 + it). Section 41 of ios-patch-details.md. Not tested on an iPhone.
Version 1.6 (2026-11-13): Simon's i11 edits (the iOS dev team) that sit in
this tool's own code, both jumping into rr3_ios_graphics.py's code:
part `settings` v6 = v5 with two hooks (0x102b51704 load: also read the
Framerate Target and Max Graphics bits 2 and 3 of the file's flag word;
0x102b51798 save: also write them), and part `trim` v9 = v8 with the
filter's keep path (0x102b51444) going through a check that hides
"PRR|Framerate Target" on screens below 120 Hz. `settings@v6`,
`trim@v9`. **Not the defaults** (settings stays v5, trim v8): written
only with `--settings-version 6` / `--trim-version 9`, and then
rr3_ios_graphics.py must be patched too (it refuses without them).
Version 1.5 (2026-11-12, issue #544): part `trim` v8, Simon's hand edits
in i09-alpha (the iOS dev team): v7 plus the `LTS|` and `Car Market|`
menus (two more kept prefixes), the Car Market setup call kept (v7's nop at
0x1002e0c68 undone), and in that setup (0x1002e2270) the end of its first
entry loop jumps past the third entry group (`b.eq` at 0x1002e23a0 ->
0x1002e288c instead of 0x1002e2690): only the "[0]|[1]|[2] [3]" entries
are built. `trim@v8`; `--trim-version 7` / `6` write the older ones. Not
iOS-only in intent, but Android has no trim v8.
Version 1.4 (2026-11-10, issues #309, #590): part `settings` v5 (= Android
settings v5: PRR|Offline and PRR|Pin date, 28-byte file) and part `trim`
v7 (= Android trim v7: + Clear money & gold, Car Toggle VIP, the whole Time
Trials menu). `check` and `contents()` report them as `settings@v5` and
`trim@v7`; the older revisions read as before (`settings` = v4, `trim` =
v6), so i04..i06's entries don't change. `--settings-version 4` and
`--trim-version 6` write the older ones. OFFLINE_FLAG / PIN_FLAG and
settings_version() are for rr3_ios_offline.py.
Version 1.3 (2026-11-08, issue #215): part `trim` (= Android trim v6), not
in the default parts (`--parts ...,trim` adds it, as Android `--limited`).
Version 1.2 (2026-11-06, issue #399): parts `nosales`, `noskillcalc`,
`modes`. Version 1.1 (2026-11-05, issue #299): part `settings`. Version 1.0
(2026-11-04): split out of ios/tools/rr3_ios_patch.py v1.8 (parts menu,
race, same bytes). Both confirmed on an iPhone (2026-11-03).

  menu  three quick taps in a screen corner open the menu, no password:
        gate byte +0x561 -> 1 at 0x10054146c (taps count), 0x100541258 and
        0x1005412a0 (open function); 0x100541278 `tbz` (password prompt) -> nop.
  race  Debug Race Selector ON: the Sigma button shows and its screen stays
        open: 0x10019eb84, 0x1002691f8, 0x10024a97c `bl 0x100540ec8`
        (cheats allowed?) -> `mov w0,#1`.
  settings  v11 (v1.12, the default, = Android settings v9, #957;
        `settings@v11`): v7 + PRR|Old soundtrack (entry 216, byte
        0x103251ee8, flags bit 4), both soundtracks shuffle; v9 = v7 + the
        switch with the new soundtrack's per-track songs (= Android v8);
        v10 / v12 = v9 / v11 on v8 (graphics hooks).
        v7 (v1.9, = Android settings v6, #911; `settings@v7`):
        v5 with a saved Dead leaving AI Skill as it is (0x102b516c0
        `csinv` -> `b.eq`), so a Dead set in the menu holds past the profile
        saves; v8 (`settings@v8`) = v7 + v6's graphics hooks.
        v5 (= Android settings v5, issue #309; `settings@v5`): as v4
        below, plus two Project Resurrection entries in a "PRR"
        category, kept in a 28-byte file (version 4; +20 flags: bit 0
        Offline, bit 1 Pin date; +24 pinned time):
          PRR|Offline (restart):  static entry 196 (i00 "System|GameText
            Errors: ", 0x102587d8b, same 24 characters); its __common byte
            0x103251cb0 (OFFLINE_FLAG) is the offline flag. Handler
            0x1002bc3e4 tail 0x1002bc3f8 `b refresh` -> `b toggle_saved`;
            its one game reader 0x100538d34 `ldrb w8,[x8,#0xcb0]` ->
            `mov w8,#0`.
          PRR|Pin date (restart): static entry 186 (i00 "Crew|Disp Random
            Timer: ", 0x102587c7c); byte 0x10324f9f0 (PIN_FLAG). Handler
            0x1002c2120 `ret` 0x1002c2134 -> `b pin_saved` (turning it on
            saves the game's time, time(NULL) + Server Time Offset
            0x103252c64 when Override Server Time is on, then the menu
            refresh); game reader 0x1007f2978 `ldrb w8,[x8]` -> `mov w8,#0`.
        At start, Offline and Pin date both on: Override Server Time YES
        and Server Time Offset = pinned time - time(NULL), so the game's
        clock (0x100745b04) starts at the pinned time every start. All the
        code (684 bytes, ios/tools/asm/rr3_ios_debug_menu_settings.s) is at
        0x102b51600 (slot 0x102b51600..0x102b51c00); v4's 420 bytes at
        0x102341b40 go back to zero. Hooks as v4 plus the two handlers,
        pointing there. Not tested on an iPhone.
        v4 (`--settings-version 4`; reported as plain `settings`): AI
        Skill, the Debug Race Selector toggle and Time > Override Server Time are kept between game starts
        in our own file <app>/Documents/debug_menu_settings.dat (Android's
        20-byte format: "RRDM", version 3, AI Skill, Race Selector,
        Override Server Time). **Override Server Time is YES unless the file
        holds NO**, so the game's time is "reliable" (the phone's clock)
        from the first start; without it OMP doesn't work until the debug
        menu sets it (i03 test). A saved Dead loads as None. Code:
        v1.3's ios/tools/asm/rr3_ios_debug_menu_settings.s (git history), 420 bytes at
        0x102341b40 (the __TEXT gap, after rr3_ios_username.py's code).
    0x1000b7c20  AI Skill setter 0x1000b7c18 (value 0x1031d1180) `ret`
                 -> `b settings_save`
    0x1002ba330  Race Selector handler (byte 0x103250884), `bl 0x1002ec014`
                 (menu refresh) -> `bl toggle_saved`
    0x1002ba57c  Override Server Time handler (byte 0x103252c60), tail
                 `b 0x1002ec014` -> `b toggle_saved`
    0x1006f8b68  last `ret` of the profile load/save function 0x1006f80f8
                 -> `b settings_load` (reads the file, returns 1)
        Not tested on an iPhone.
  nosales  the menu builder no longer calls SetupSaleCheats (0x1002e8af4):
        0x1002e0cf0 `bl 0x1002e8af4` -> nop. Only the 3 Sales entries go;
        the function (796 bytes, no other reference) becomes unreachable.
  noskillcalc  the game's skill recalculation after each race starts off:
        the skill manager constructor 0x100a27c80 stores 0x101 at +4
        (calc byte +5 = 1); 0x100a27cc4 `mov w8,#0x101` -> `mov w8,#1`. The
        debug menu's Skill Calculation toggle can still turn it on.
  modes  the Debug Race Selector no longer offers Hot Laps (11, crashes)
        or Online Multiplayer Tournament (12). The mode table (31 ints,
        __TEXT,__const 0x1023bf440) loses 11 and 12 (slots 12..30 moved up,
        16 twice at the end); unlike Android, iOS also has the inverse
        table (mode -> index, 0x1023bf5f8, read by indexOf 0x100a6006c):
        11, 12 -> -1, the others re-indexed. 29 rows instead of 31 in the
        ImGui combo (0x100a61a78) and the selector screen (0x10024afbc,
        0x10024afc4, 0x10024afd8, 0x10024afe0); its fill loop
        0x10024b024..0x10024b060 reordered (indexOf first, a removed mode
        skipped); the cfg loader's `bl _fclose` (0x100a5fc78) -> a 20-byte
        clamp at 0x102341e20 (ios/tools/asm/rr3_ios_debug_menu_modes.s):
        a saved index >= 29 becomes 0.
  trim  v7 (= Android trim v7, issue #590; `trim@v7`; only with --parts):
        as v6 below, plus Character|Clear money & gold, Car|Toggle VIP and
        the whole Time Trials menu (prefix "Time Trials|" instead of
        "Time Trials|WTT|": static EnableLiveDON, Force Version Reset, Force
        Season Reset, Clear Formula E Signup, and the TTC / WTT entries of
        the Time Trials setup call, which trim still runs). Same code and
        cave (0x102b51400, 388 bytes now; v6's 348). Not tested on an
        iPhone.
        v6 (`--trim-version 6`; reported as plain `trim`): the menu shows only Debug
        Race Selector, AI, Character > Unlock (Unlock Everything, Unlock
        Next Series in a blue submenu), Character Save game / Validate user
        data / Give driver levels, Web Browser|PRR (rr3_ios_prr_login.py),
        the Time submenu, Time Trials|WTT, Car Damage / Degrade / Repair /
        Remove Upgrades From Car, Party Play and a "PRR|" category for our
        own entries. Every other entry keeps its index but gets no button.
    0x1002dfca8  AddCheat (menu, label, handler; = Android 0xe266d8) first
                 instruction `sub sp,sp,#0x1a0` -> `b 0x102b51400` (filter,
                 ios/tools/asm/rr3_ios_debug_menu_filter.s, 348 bytes):
                 a label with a kept prefix goes on as usual; any other
                 entry only takes its index (menu+0x4c8 += 1).
    0x1002e0c68..0x1002e0ce8  in the menu builder, the 12 Setup*Cheats calls
                 Android trim also turns into nop (k = 1, 2, 4, 5, 7, 8, 10,
                 11, 12, 13, 15, 17 of the 19 calls at 0x1002e0c60 + 8k =
                 Android 0xe27830 + 8k): Car Market, Rec Packs,
                 Championship VP, Tutorial, Metagame, Balance Pass,
                 Championships, Cloudcell, Daily Rewards, 0x1002e6c40, OMP,
                 MTX products. Still called: Streams, Wallet, AI, Time, the
                 0x1002e6d54 group (Web Browser, Spectating, ...) and Time
                 Trials; the filter keeps what it should of them.
    0x102586acb, 0x102586b02  " Eve" -> "|Eve", " Nex" -> "|Nex" in the
                 labels "Character|Unlock Everything" / "...Unlock Next
                 Series" (one reference each, 0x100312df8 / 0x100312e64).

  noplayerai  (v1.9, = Android, #635) the pause tweak panel's Player AI
        does nothing: 0x1007dfacc `sub sp,sp,#0x50` -> `ret`.

Usage:
  rr3_ios_debug_menu.py check EXE
  rr3_ios_debug_menu.py patch IN OUT [--parts menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,
                        noplayerai]
                        [--menu-version 1|2] [--settings-version 4..12] [--trim-version 6..21] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "debug-menu"
VERSION = "1.15"
LDRB_561 = bytes.fromhex("08845539")
PARTS = {
    "race": c.Part([
        (0x10019EB84, bytes.fromhex("d1880e94"), c.MOV_W0_1),
        (0x1002691F8, bytes.fromhex("345f0b94"), c.MOV_W0_1),
        (0x10024A97C, bytes.fromhex("53d90b94"), c.MOV_W0_1),
    ]),
}
SETTINGS_V4 = [                         # settings v4 (v1.1): code at 0x102341b40
        (0x1000B7C20, bytes.fromhex("c0035fd6"), bytes.fromhex("c8278a14")),   # ret -> b settings_save
        (0x1002BA330, bytes.fromhex("39c70094"), bytes.fromhex("5d1e8294")),   # bl refresh -> bl toggle_saved
        (0x1002BA57C, bytes.fromhex("a6c60014"), bytes.fromhex("ca1d8214")),   # b refresh -> b toggle_saved
        (0x1006F8B68, bytes.fromhex("c0035fd6"), bytes.fromhex("07247114")),   # ret -> b settings_load
        (0x102341B40, bytes(420), bytes.fromhex(
            "fd7bbca9fd030091e063009138000094410c007044000094200100b4e00b00f9"
            "e30300aae0630091210080d2820280d250bffc97e00b40f900bffc97fd7bc4a8"
            "c0035fd6fd7bbca9fd030091e06300912700009428008052e82b00b9010a0050"
            "31000094200100b4e00b00f9e30300aae0630091210080d2820280d219bffc97"
            "e00b40f9edbefc97e81b40b96b070018e92b40b93f010071e9079f1a1f010b6b"
            "29059f1a887800b0088131910901003981010054e92f44293f09003129119f5a"
            "8874009008010691090100b97f010071eb079f1a687800f0081122910b010039"
            "20008052fd7bc4a8c0035fd668040058080000f98974009029010691280140b9"
            "6a7800f04a1122914a014039082801298a7800b04a8131914a0140390a1000b9"
            "c0035fd6ff0305d1fd7b13a9fdc30491e10f00f9047b8a97e00300f9e0c30091"
            "012080d2e201001089c4fc97e0c30091e10f40f9d4befc97fd7b53a9ff030591"
            "c0035fd6e07bbfa9a6ffff97e07bc1a8d9a87e171f2003d55252444d03000000"
            "25732f64656275675f6d656e755f73657474696e67732e646174007762007262"
            "00000000")),
]
MENU_V1 = [
        (0x10054146C, LDRB_561, c.MOV_W8_1),                 # tap gate: taps count
        (0x100541258, LDRB_561, c.MOV_W8_1),
        (0x100541278, bytes.fromhex("a8040036"), c.NOP),
        (0x1005412A0, LDRB_561, c.MOV_W8_1),
]
# Part "menu" v2 (v1.7, = Android menu v2, issue #635): the tap gate calls
# menu_gate (ios/tools/asm/rr3_ios_debug_menu_gate.s, 156 bytes at
# 0x102b51c00): no menu and no pause tweak panel in OMP, online, LTS and
# Time Trial races (the Race Selector's event 18130 excepted).
MENU_GATE_CAVE = 0x102B51C00            # slot 0x102b51c00..0x102b51d00
MENU_GATE = bytes.fromhex(
    "e93700f02a7946f9aa0000b44bcd44b96b0d00517f150071e9030054093800902a3147f9"
    "4a0300b40b0e80522b00a0724c696bf8cc0200b40beb9f524c696bb89f610071800200540b"
    "d080522b00a0724d696bf8cd0100b49f490071a1000054ae0140b94fda8852df010f6b4101"
    "0054ad9940f9cd0000b4ad8540f98d0000b4ae3140b9df1d00716000005428008052c0035f"
    "d6e8031f2ac0035fd6")
assert len(MENU_GATE) == 156 and MENU_GATE_CAVE + 156 <= 0x102B51D00
MENU_V2 = [(0x10054146C, LDRB_561, bytes.fromhex("e5419894"))] + MENU_V1[1:] + [   # bl menu_gate
    (MENU_GATE_CAVE, bytes(156), MENU_GATE)]
MENU = {1: MENU_V1, 2: MENU_V2}


class Versioned:
    """A part with revisions: {v: sites}. `check` knows every one; patch
    writes `arg`'s (default the latest) and puts back the original bytes of
    every address the others write. `labels[v]` is the detail contents()
    reports (None = the plain part name, as before the revision existed)."""

    def __init__(self, versions, labels, arg, default=None, shared=()):
        self.versions, self.labels, self.arg = versions, labels, arg
        # v1.8: `shared` addresses are written only by old revisions and may since
        # hold another tool's bytes (trim v10/v11's list at 0x102b4ec00, now
        # Simon's toast code): a file is not refused, and its bytes not
        # overwritten, unless they are one of this part's own revisions.
        self.shared = set(shared)
        self.latest = default or max(versions)    # v1.6: the revision written when none is named
        self.sites = versions[self.latest]
        self.union = {}
        for ss in versions.values():
            for a, o, _ in ss:
                assert self.union.get(a, o) == o, hex(a)
                self.union[a] = o

    def _ours(self, d, a):
        """True when address a holds the original or one of our revisions' bytes."""
        cur = c.get(d, a, len(self.union[a]))
        return cur == self.union[a] or any(x == a and n == cur for ss in self.versions.values() for x, _, n in ss)

    def _clear(self, d, a, o):
        """a holds its original bytes, or (shared) bytes that are not ours."""
        return c.get(d, a, len(o)) == o or (a in self.shared and not self._ours(d, a))

    def version(self, d):
        if all(self._clear(d, a, o) for a, o in self.union.items()):
            return 0
        for v in sorted(self.versions, reverse=True):
            ss = self.versions[v]
            mine = {a for a, _, _ in ss}
            if all(c.get(d, a, len(n)) == n for a, _, n in ss) and \
                    all(self._clear(d, a, o) for a, o in self.union.items() if a not in mine):
                return v
        return None

    def state(self, d):
        v = self.version(d)
        if v is None:
            return "unknown", None
        if v == 0:
            return "original", None
        return "patched", self.labels.get(v)

    def apply(self, d, args, restore):
        v = getattr(args, self.arg, None) or self.latest
        if v not in self.versions:
            raise SystemExit(f"--{self.arg.replace('_', '-')}: one of {sorted(self.versions)}")
        mine = {a for a, _, _ in self.versions[v]} if not restore else set()
        for a, o in self.union.items():
            if a in self.shared and a not in mine and not self._ours(d, a):
                continue                                  # another tool's bytes now: leave them
            c.put(d, a, o)
        if not restore:
            for a, _, n in self.versions[v]:
                c.put(d, a, n)

    def plant(self, d):
        for a, o in self.union.items():
            if a in self.shared and not self._ours(d, a):
                continue
            c.put(d, a, o)

    def end(self):
        return max(a + len(o) for a, o in self.union.items())


# Part "settings" v5 (issue #309): ios/tools/asm/rr3_ios_debug_menu_settings.s
# linked for 0x102b51600 (684 bytes; build line in that file).
SETTINGS_V5_CAVE = 0x102B51600          # slot 0x102b51600..0x102b51c00
SETTINGS_V5_CODE = bytes.fromhex(
    "01008052fd7bbca9fd030091e11700b9ffff01a9ffff02a9e063009161000094"
    "e06300914a000094e11740b941000034e13300b9611300706a000094200100b4"
    "e00b00f9e30300aae0630091210080d2820380d29780dc97e00b40f94780dc97"
    "fd7bc4a8c0035fd6fd7bbca9fd030091e06300913600009428008052e82b00b9"
    "ffff0529e063009146000094e81b40b98b0f0018e92b40b93f010071e9079f1a"
    "1f010b6b29059f1a083800b0088131910901003961040054e92f44293f090031"
    "29119f5a0834009008010691090100b97f010071eb079f1ae83700f008112291"
    "0b010039e9af45292c0100122d0501530838009008c132910c010039e83700d0"
    "08c127910d0100399f010d6aa0010054eb1300b9000080d22888dc97eb1340b9"
    "6b01004b083800b0089131910b0100b9083800b0088131912900805209010039"
    "20008052fd7bc4a8c0035fd6a8090058080000f90934009029010691280140b9"
    "ea3700f04a1122914a014039082801290a3800b04a8131914a0140390838009"
    "008c1329108014039eb3700d06bc127916b01403908050b2a0a200229c0035fd6"
    "fd7bbea9fd030091e00b00f9c10700500c000094200100b4e00f00f9e30300aa"
    "e00b40f9210080d2820380d21580dc97e00f40f9e97fdc97fd7bc2a8c0035fd6"
    "ff0305d1fd7b13a9fdc30491e10f00f9253c6a97e00300f9e0c30091012080d2"
    "42040010aa85dc97e0c30091e10f40f9f57fdc97fd7b53a9ff030591c0035fd6"
    "e07bbfa977ffff97e07bc1a8fa695e17e07bbfa9e93700d029c1279128014039"
    "0100805288010034000080d2db87dc97093800b02981319128014039a8000034"
    "093800b029913191280140b90000080be103002a64ffff97e07bc1a8e6695e17"
    "5252444d0400000025732f64656275675f6d656e755f73657474696e67732e64"
    "617400776200726200000000")
assert len(SETTINGS_V5_CODE) == 684 and SETTINGS_V5_CAVE + 684 <= 0x102B51C00
# settings_save +0, settings_load +0x68, toggle_saved +0x220, pin_saved +0x230
OFFLINE_FLAG = 0x103251CB0              # entry 196's byte (__common): PRR|Offline
PIN_FLAG = 0x10324F9F0                  # entry 186's byte (__common): PRR|Pin date
MOV_W8_0 = bytes.fromhex("08008052")
SETTINGS_V5 = [
    (0x1000B7C20, bytes.fromhex("c0035fd6"), bytes.fromhex("7866aa14")),   # setter ret -> b settings_save
    (0x1002BA330, bytes.fromhex("39c70094"), bytes.fromhex("3c5da294")),   # bl refresh -> bl toggle_saved
    (0x1002BA57C, bytes.fromhex("a6c60014"), bytes.fromhex("a95ca214")),   # b refresh -> b toggle_saved
    (0x1006F8B68, bytes.fromhex("c0035fd6"), bytes.fromhex("c0629114")),   # ret -> b settings_load
    (0x1002BC3F8, bytes.fromhex("07bf0014"), bytes.fromhex("0a55a214")),   # entry 196: b refresh -> b toggle_saved
    (0x1002C2134, bytes.fromhex("c0035fd6"), bytes.fromhex("bf3da214")),   # entry 186: ret -> b pin_saved
    (0x100538D34, bytes.fromhex("08c17239"), MOV_W8_0),                    # GameText errors reader -> 0
    (0x1007F2978, bytes.fromhex("08014039"), MOV_W8_0),                    # Crew random timer reader -> 0
    (0x102587D8B, b"System|GameText Errors: ", b"PRR|Offline (restart):  "),
    (0x102587C7C, b"Crew|Disp Random Timer: ", b"PRR|Pin date (restart): "),
    (SETTINGS_V5_CAVE, bytes(684), SETTINGS_V5_CODE),
]
# settings v6 (v1.6, Simon's i11): v5 with two words that jump into rr3_ios_graphics.py's code
SETTINGS_V6_CODE = bytearray(SETTINGS_V5_CODE)
SETTINGS_V6_CODE[0x104:0x108] = bytes.fromhex("ac090014")   # load: strb w13,[x8] -> b 0x102b53db4 (also bits 2, 3)
SETTINGS_V6_CODE[0x198:0x19C] = bytes.fromhex("91090014")   # save: stp w10,w8,[x0,#0x10] -> b 0x102b53ddc
SETTINGS_V6_CODE = bytes(SETTINGS_V6_CODE)
assert SETTINGS_V5_CODE[0x104:0x108] == bytes.fromhex("0d010039") and SETTINGS_V5_CODE[0x198:0x19C] == bytes.fromhex("0a200229")
SETTINGS_V6 = [s if s[0] != SETTINGS_V5_CAVE else (SETTINGS_V5_CAVE, bytes(684), SETTINGS_V6_CODE) for s in SETTINGS_V5]
# settings v7 (v1.9, = Android settings v6, issue #911): a saved Dead leaves AI Skill as it is
# (the load hook also runs after every profile save); v8 = v7 + v6's graphics hooks
DEAD_AT = 0xC0                          # 0x102b516c0: csinv w9,w9,wzr,ne -> b.eq 0x102b516d0
assert SETTINGS_V5_CODE[DEAD_AT:DEAD_AT + 4] == bytes.fromhex("29119f5a")
SETTINGS_V7_CODE = SETTINGS_V5_CODE[:DEAD_AT] + bytes.fromhex("80000054") + SETTINGS_V5_CODE[DEAD_AT + 4:]
SETTINGS_V8_CODE = SETTINGS_V6_CODE[:DEAD_AT] + bytes.fromhex("80000054") + SETTINGS_V6_CODE[DEAD_AT + 4:]
SETTINGS_V7 = [s if s[0] != SETTINGS_V5_CAVE else (SETTINGS_V5_CAVE, bytes(684), SETTINGS_V7_CODE) for s in SETTINGS_V5]
SETTINGS_V8 = [s if s[0] != SETTINGS_V5_CAVE else (SETTINGS_V5_CAVE, bytes(684), SETTINGS_V8_CODE) for s in SETTINGS_V5]
# settings v9..v12 (v1.12, issue #957): PRR|Old soundtrack (static entry 216), the
# Android settings v8 / v9 soundtrack code: ios/tools/asm/rr3_ios_debug_menu_music.s
# (build line there; SHUFFLE=0 for v9/v10, 1 for v11/v12). v9 = v7 + the switch,
# the new soundtrack playing the track's 3 songs (= Android v8); v11 = v7 + the
# switch, both soundtracks shuffling a whole list (= Android v9); v10 / v12 = the
# same on v8 (rr3_ios_graphics.py's hooks). Code at 0x102b518b0 in this part's slot
# (after the 684 settings bytes, up to 0x102b51c00); the paths in two ranges the
# iOS coordinator gave (2026-11-26): the old songs at 0x102b4fc80 (slot up to
# 0x102b50000, the tail of rr3_ios_omp_contact.py's former slot; its last word
# stays zero), the new songs (v11/v12) at 0x102b50980 (slot up to 0x102b50c00,
# after rr3_ios_prr_secret.py's code).
SOUNDTRACK_FLAG = 0x103251EE8           # entry 216's byte (__common): 0 = old soundtrack, 1 = new
MUSIC_CAVE, MUSIC_END = 0x102B518B0, 0x102B51C00
SONGS_CAVE, SONGS_END = 0x102B4FC80, 0x102B50000
NEW_SONGS_CAVE, NEW_SONGS_END = 0x102B50980, 0x102B50C00
MUSIC_CODE = {                          # SHUFFLE=0 (v9/v10), SHUFFLE=1 (v11/v12); 344 bytes each
    False: bytes.fromhex(
        "08050b2a0938009029a17b39290100120811092ab5ffff17e81b40b94b4a8a528ba8a972"
        "e92f40b9291104531f010b6b29019f1a0838009009a13b392000805295ffff1709380090"
        "29a17b3929010012c0035fd6ea031eaa21d43d91faffff976900003581d0ffd021483e91"
        "40015fd6ea031eaa21b43e91f3ffff9769000034e1ffffd021003d9140015fd6ea031eaa"
        "21383f91ecffff9769000035e1ffffd021703c9140015fd6e7ffff971f2003d50a19ff10"
        "ab0180d269000034b4735497cb985417ff4302d1f96b07a9fb4300f9f9030aaafb030baa"
        "1a0080d2297bbab82903098be97b3af85a0700915f031beb63ffff547a0700d1a5735497"
        "490700110a08c91a4a81091beb7b7af8ec5b6af8ec7b3af8eb5b2af85a0700f1e1feff54"
        "68a640f9e17b7af800102e1e60220591081940f900013fd65a0700915f031beb03ffff54"
        "f96b47a9fb4340f9ff430291c8985417") + bytes(4),
    True: bytes.fromhex(
        "08050b2a0938009029a17b39290100120811092ab5ffff17e81b40b94b4a8a528ba8a972"
        "e92f40b9291104531f010b6b29019f1a0838009009a13b392000805295ffff1709380090"
        "29a17b3929010012c0035fd6ea031eaa21d43d91faffff976900003581d0ffd021483e91"
        "40015fd6ea031eaa21b43e91f3ffff9769000034e1ffffd021003d9140015fd6ea031eaa"
        "21383f91ecffff9769000035e1ffffd021703c9140015fd6e7ffff971f2003d50a19ff10"
        "ab0180d2890000341f2003d58a80ff108b0180d2ff4302d1f96b07a9fb4300f9f9030aaa"
        "fb030baa1a0080d2297bbab82903098be97b3af85a0700915f031beb63ffff547a0700d1"
        "a4735497490700110a08c91a4a81091beb7b7af8ec5b6af8ec7b3af8eb5b2af85a0700f1"
        "e1feff5468a640f9e17b7af800102e1e60220591081940f900013fd65a0700915f031beb"
        "03ffff54f96b47a9fb4340f9ff430291c7985417"),
}
SONGS = bytes.fromhex(                  # .songs: the 13 old race songs' table, their 12 paths,
    "340000005d00000093000000c1000000f30000002d0100006d0100009f010000d0010000"   # the 2013 intro film,
    "02020000330200005f0200001243a1ff617564696f2f6d757369632f323031332f436572"   # EA's loading song
    "6e5f496e7369676e69666963616e63652e6d703300617564696f2f6d757369632f323031"
    "332f4375745f436f70795f54616b655f4d655f4f7665725f4d796c6f5f52656d69782e6d"
    "703300617564696f2f6d757369632f323031332f487864425f3372646579655f5472616e"
    "73706163696669632e6d703300617564696f2f6d757369632f323031332f4a6f656c6973"
    "746963735f4d6f6465726e5f576f726c645f496e73742e6d703300617564696f2f6d7573"
    "69632f323031332f4a6f686e617468616e5f426f756c65745f596f7572655f415f416e69"
    "6d616c5f496e73742e6d703300617564696f2f6d757369632f323031332f4d69646e6967"
    "68745f4a75676765726e617574735f526f61645f546f5f5265636f766572795f496e7374"
    "2e6d703300617564696f2f6d757369632f323031332f4f706c796d7069635f4179657273"
    "5f4c6f73655f596f755f496e73742e6d703300617564696f2f6d757369632f323031332f"
    "5275736b6f5f45766572796461795f4e6574736b795f52656d69782e6d70330061756469"
    "6f2f6d757369632f323031332f537472616e67655f54616c6b5f45736b696d6f5f426f79"
    "5f496e73742e6d703300617564696f2f6d757369632f323031332f5472696167655f616e"
    "645f4368657769655f5465737365726163742e6d703300617564696f2f6d757369632f32"
    "3031332f56616e5f5368655f537472616e676572735f496e73742e6d703300617564696f"
    "2f6d757369632f323031332f576f726c64735f456e645f50726573735f5365636f6e645f"
    "4461795f5570746f776e5f496e73742e6d703300617564696f2f6d757369632f32303133"
    "2f496e74726f43696e656d617469632e6d703300617564696f2f6d757369632f4c6f6164"
    "696e6753637265656e5f45412e6d703300000000")
NEW_SONGS = bytes.fromhex(              # .songs_new (v11/v12): EA's 12 race songs' table, 11 paths
    "6d36a1ff300000005200000082000000a6000000c7000000e90000001701000036010000"   # (the 12th, Ryan_Kurt_
    "610100008b010000b7010000617564696f2f6d757369632f5279616e5f4b7572745f4675"   # Connected.mp3, is the
    "72746865722e6d703300617564696f2f6d757369632f5279616e5f4b7572745f46757274"   # game's 0x102563fed)
    "6865725f436f72727570745f52656d69782e6d703300617564696f2f6d757369632f5279"
    "616e5f4b7572745f5265645f477265656e2e6d703300617564696f2f6d757369632f5279"
    "616e5f4b7572745f537472696b652e6d703300617564696f2f6d757369632f5279616e5f"
    "4b7572745f5461706c65696e2e6d703300617564696f2f6d757369632f5279616e5f4b75"
    "72745f5461706c65696e5f53495050595f52656d69782e6d703300617564696f2f6d7573"
    "69632f5279616e5f4b7572745f54696d652e6d703300617564696f2f6d757369632f5279"
    "616e5f4b7572745f54696d655f52494343495f52656d69782e6d703300617564696f2f6d"
    "757369632f466f726d756c615f455f454a5f4275656e6f735f41697265732e6d70330061"
    "7564696f2f6d757369632f466f726d756c615f455f454a5f436c6561725f426c75655f53"
    "6b792e6d703300617564696f2f6d757369632f466f726d756c615f455f454a5f49676e69"
    "74696f6e2e6d703300000000")
assert len(MUSIC_CODE[False]) == len(MUSIC_CODE[True]) == 344 and MUSIC_CAVE + 344 <= MUSIC_END
assert MUSIC_CAVE >= SETTINGS_V5_CAVE + 684 and len(SONGS) == 740 and len(NEW_SONGS) == 480
assert SONGS_CAVE + len(SONGS) <= SONGS_END - 4      # the word before __oslogstring stays zero
assert NEW_SONGS_CAVE + len(NEW_SONGS) <= NEW_SONGS_END


def _branch(src, dst, link=False):
    """The `b` / `bl` word at src to dst."""
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (((dst - src) >> 2) & 0x3FFFFFF))


# music_fill +0, music_load +0x18, pick_garage +0x54, pick_loading +0x70, pick_intro +0x8c,
# race_music +0xa8 (the same in both builds)
MUSIC_LOAD_AT, MUSIC_FILL_AT = 0x140, 0x194      # settings code words: label 9 `mov w0,#1`, fill's `orr`
assert SETTINGS_V5_CODE[MUSIC_LOAD_AT:MUSIC_LOAD_AT + 4] == bytes.fromhex("20008052")     # mov w0, #1
assert SETTINGS_V5_CODE[MUSIC_FILL_AT:MUSIC_FILL_AT + 4] == bytes.fromhex("08050b2a")     # orr w8,w8,w11,lsl #1
TOGGLE_SAVED = SETTINGS_V5_CAVE + 0x220
SOUNDTRACK_LABEL = b"PRR|Old soundtrack:".ljust(32)   # + the space the menu builder adds = 33
MUSIC_SITES = [
    (0x102587F77, b"System|Simulate Track Load Fail:", SOUNDTRACK_LABEL),            # entry 216's label
    (0x1002B90A4, _branch(0x1002B90A4, 0x1002EC014), _branch(0x1002B90A4, TOGGLE_SAVED)),  # its handler's b refresh
    (0x1002ED0AC, bytes.fromhex("3f010071"), bytes.fromhex("3f050071")),                  # refresh: cmp w9,#0 -> #1
    (0x1006649F4, bytes.fromhex("08a17b39"), MOV_W8_0),                                   # track-load readers -> 0
    (0x100664CC8, bytes.fromhex("08a17b39"), MOV_W8_0),
    (0x10007C104, bytes.fromhex("21d43d91"), _branch(0x10007C104, MUSIC_CAVE + 0x54, True)),   # garage song
    (0x10007C19C, bytes.fromhex("21b43e91"), _branch(0x10007C19C, MUSIC_CAVE + 0x70, True)),   # loading song
    (0x10007C260, bytes.fromhex("21383f91"), _branch(0x10007C260, MUSIC_CAVE + 0x8C, True)),   # intro film song
    (0x100077C98, _branch(0x100077C98, 0x10006E83C, True), _branch(0x100077C98, MUSIC_CAVE + 0xA8)),  # race music
    (SONGS_CAVE, bytes(len(SONGS)), SONGS),
]


def music_sites(base, shuffle):
    """settings v9..v12: base (v7 or v8) with the soundtrack switch."""
    code = bytearray(dict((a, n) for a, _, n in base)[SETTINGS_V5_CAVE])
    code[MUSIC_LOAD_AT:MUSIC_LOAD_AT + 4] = _branch(SETTINGS_V5_CAVE + MUSIC_LOAD_AT, MUSIC_CAVE + 0x18)
    code[MUSIC_FILL_AT:MUSIC_FILL_AT + 4] = _branch(SETTINGS_V5_CAVE + MUSIC_FILL_AT, MUSIC_CAVE)
    sites = [s if s[0] != SETTINGS_V5_CAVE else (SETTINGS_V5_CAVE, bytes(684), bytes(code)) for s in base]
    sites += MUSIC_SITES + [(MUSIC_CAVE, bytes(344), MUSIC_CODE[shuffle])]
    if shuffle:
        sites.append((NEW_SONGS_CAVE, bytes(len(NEW_SONGS)), NEW_SONGS))
    return sites


SETTINGS = {4: SETTINGS_V4, 5: SETTINGS_V5, 6: SETTINGS_V6, 7: SETTINGS_V7, 8: SETTINGS_V8,
            9: music_sites(SETTINGS_V7, False), 10: music_sites(SETTINGS_V8, False),
            11: music_sites(SETTINGS_V7, True), 12: music_sites(SETTINGS_V8, True)}
SETTINGS_GRAPHICS = (6, 8, 10, 12)      # the revisions with rr3_ios_graphics.py's hooks
SETTINGS_SOUNDTRACK = (9, 10, 11, 12)   # PRR|Old soundtrack (11, 12: both soundtracks shuffle)
PARTS["settings"] = Versioned(SETTINGS, {v: f"@v{v}" for v in range(5, 13)}, "settings_version", default=11)
PARTS["nosales"] = c.Part([(0x1002E0CF0, bytes.fromhex("811f0094"), c.NOP)])
PARTS["noskillcalc"] = c.Part([(0x100A27CC4, bytes.fromhex("28208052"), bytes.fromhex("28008052"))])
MODES_CAVE = 0x102341E20
PARTS["modes"] = c.Part([
    (0x1023BF470,                       # mode table slots 12..30
     bytes.fromhex("0b0000000c0000000d0000000e0000000f0000001100000012000000160000001700000018000000"
                   "190000001a0000001b0000001c0000001d0000001400000015000000130000001e000000"),
     bytes.fromhex("0d0000000e0000000f0000001100000012000000160000001700000018000000190000001a000000"
                   "1b0000001c0000001d0000001400000015000000130000001e0000001000000010000000")),
    (0x1023BF5F8,                       # inverse table, mode -> index
     bytes.fromhex("0100000002000000030000000400000005000000060000000700000008000000090000000a000000"
                   "0b0000000c0000000d0000000e0000000f000000100000000000000011000000120000001d000000"
                   "1b0000001c000000130000001400000015000000160000001700000018000000190000001a000000"
                   "1e000000"),
     bytes.fromhex("0100000002000000030000000400000005000000060000000700000008000000090000000a000000"
                   "0b000000ffffffffffffffff0c0000000d0000000e000000000000000f000000100000001b000000"
                   "190000001a0000001100000012000000130000001400000015000000160000001700000018000000"
                   "1c000000")),
    (0x100A61A78, bytes.fromhex("5f7f00f1"), bytes.fromhex("5f7700f1")),    # ImGui combo: cmp x26,#0x1d
    (0x10024AFBC, bytes.fromhex("5f7900f1"), bytes.fromhex("5f7100f1")),    # rows: cmp x10,#0x1c
    (0x10024AFC4, bytes.fromhex("e8038052"), bytes.fromhex("a8038052")),    # mov w8,#0x1d
    (0x10024AFD8, bytes.fromhex("3f6113f1"), bytes.fromhex("3f2112f1")),    # cmp x9,#0x488
    (0x10024AFE0, bytes.fromhex("16611391"), bytes.fromhex("16211291")),    # add x22,x8,#0x488
    (0x10024B024,                       # fill loop: indexOf first, skip a removed mode
     bytes.fromhex("ffff00a9ff0f00f9f52300b9e00315aafa532094e10300aae023009156968094"
                   "ff1700f9e00315aa08542094880240f91620389be1230091e00316aa7b968094"),
     bytes.fromhex("e00315aa1154209460ffff37880240f91620389bffff00a9ff0f00f9f57f02a9"
                   "e00315aaf5532094e10300aae023009151968094e1230091e00316aa7b968094")),
    (0x100A5FC78, bytes.fromhex("c0466094"), bytes.fromhex("6a886394")),    # bl _fclose -> bl cfg_clamp
    (MODES_CAVE, bytes(20), bytes.fromhex("680e40b91f750071e823881a680e00b952befc17")),
])
assert len(PARTS["modes"].sites[0][1]) == 76 and len(PARTS["modes"].sites[1][1]) == 124
TRIM_CAVE = 0x102B51400                 # after prr-social's slot (0x102b51000..0x102b51400)
TRIM_FILTER_V6 = bytes.fromhex(         # trim v6 (v1.3): rr3_ios_debug_menu_filter.s in git history
    "295c403969003837e90301aa02000014290040f96a0200104b0140398b010034"
    "ec0309aa4b154038eb0000348d1540387f010d6b80ffff544b154038ebffff35"
    "f6ffff17ff8306d1193a5e1709c844b92a0500110ac804b9e003092ac0035fd6"
    "41497c004368617261637465727c556e6c6f636b7c004368617261637465727c"
    "536176652067616d65004368617261637465727c56616c696461746520757365"
    "722064617461004368617261637465727c4769766520647269766572206c6576"
    "656c7300446562756720526163652053656c6563746f72005765622042726f77"
    "7365727c5052520054696d657c0054696d6520547269616c737c5754547c0043"
    "61727c44616d61676520436172004361727c4465677261646520436172004361"
    "727c52657061697220436172004361727c52656d6f7665205570677261646573"
    "2046726f6d2043617200506172747920506c61797c005052527c0000")
TRIM_FILTER = bytes.fromhex(            # trim v7: ios/tools/asm/rr3_ios_debug_menu_filter.s at TRIM_CAVE
    "295c403969003837e90301aa02000014290040f96a0200104b0140398b010034"
    "ec0309aa4b154038eb0000348d1540387f010d6b80ffff544b154038ebffff35"
    "f6ffff17ff8306d1193a5e1709c844b92a0500110ac804b9e003092ac0035fd6"
    "41497c004368617261637465727c556e6c6f636b7c004368617261637465727c"
    "536176652067616d65004368617261637465727c56616c696461746520757365"
    "722064617461004368617261637465727c4769766520647269766572206c6576"
    "656c73004368617261637465727c436c656172206d6f6e6579202620676f6c64"
    "00446562756720526163652053656c6563746f72005765622042726f77736572"
    "7c5052520054696d657c0054696d6520547269616c737c004361727c44616d61"
    "676520436172004361727c4465677261646520436172004361727c5265706169"
    "7220436172004361727c52656d6f76652055706772616465732046726f6d2043"
    "6172004361727c546f67676c652056495000506172747920506c61797c005052"
    "527c0000")
TRIM_FILTER_V8 = bytes.fromhex(         # trim v8 (v1.5, Simon's i09): v7 + "LTS|" and "Car Market|"
    "295c403969003837e90301aa02000014290040f96a0200104b0140398b010034"
    "ec0309aa4b154038eb0000348d1540387f010d6b80ffff544b154038ebffff35"
    "f6ffff17ff8306d1193a5e1709c844b92a0500110ac804b9e003092ac0035fd6"
    "41497c004368617261637465727c556e6c6f636b7c004368617261637465727c"
    "536176652067616d65004368617261637465727c56616c696461746520757365"
    "722064617461004368617261637465727c4769766520647269766572206c6576"
    "656c73004368617261637465727c436c656172206d6f6e6579202620676f6c64"
    "00446562756720526163652053656c6563746f72005765622042726f77736572"
    "7c5052520054696d657c0054696d6520547269616c737c004361727c44616d61"
    "676520436172004361727c4465677261646520436172004361727c5265706169"
    "7220436172004361727c52656d6f76652055706772616465732046726f6d2043"
    "6172004361727c546f67676c652056495000506172747920506c61797c005052"
    "527c004c54537c00436172204d61726b65747c0000")
TRIM_LEN = len(TRIM_FILTER_V8)            # every revision is checked over v8's length (v6/v7 end in zeros)
assert len(TRIM_FILTER_V6) == 348 and len(TRIM_FILTER) == 388 and TRIM_LEN == 405
assert TRIM_FILTER_V8[:386] == TRIM_FILTER[:386] and TRIM_CAVE + TRIM_LEN <= SETTINGS_V5_CAVE
assert TRIM_FILTER[:0x60] == TRIM_FILTER_V6[:0x60]      # same code, other prefixes
# menu builder calls trim turns into nop (k = 1, 2, 4, 5, 7, 8, 10, 11, 12, 13, 15, 17)
TRIM_CALLS = [(0x1002E0C68, "82050094"), (0x1002E0C70, "13070094"), (0x1002E0C80, "8b9dff97"),
              (0x1002E0C88, "119fff97"), (0x1002E0C98, "d20a0094"), (0x1002E0CA0, "b20e0094"),
              (0x1002E0CB0, "6f110094"), (0x1002E0CB8, "2d160094"), (0x1002E0CC0, "78160094"),
              (0x1002E0CC8, "de170094"), (0x1002E0CD8, "2c1c0094"), (0x1002E0CE8, "749aff97")]


CAR_MARKET_CALL = 0x1002E0C68           # k = 1: Setup Car Market cheats (bl 0x1002e2270), kept by v8
CAR_MARKET_LOOP = 0x1002E23A0           # v8: b.eq 0x1002e2690 -> b.eq 0x1002e288c (first group only)


def trim_sites(filt, keep_car_market=False, keep=()):
    calls = [(a, w) for a, w in TRIM_CALLS if not (keep_car_market and a == CAR_MARKET_CALL) and a not in keep]
    extra = [(CAR_MARKET_LOOP, bytes.fromhex("80170054"), bytes.fromhex("60270054"))] if keep_car_market else []
    return ([(0x1002DFCA8, bytes.fromhex("ff8306d1"), bytes.fromhex("d6c5a114")),    # sub sp,sp,#0x1a0 -> b filter
             (TRIM_CAVE, bytes(TRIM_LEN), filt.ljust(TRIM_LEN, b"\0")),
             (0x102586ACB, b" Eve", b"|Eve"),                                       # Character|Unlock|Everything
             (0x102586B02, b" Nex", b"|Nex")]                                       # Character|Unlock|Next Series
            + [(a, bytes.fromhex(w), c.NOP) for a, w in calls] + extra)


# trim v9 (v1.6, Simon's i11): v8 with the keep path (sub sp,sp,#0x1a0; b 0x1002dfcac at +0x44)
# going through rr3_ios_graphics.py's check at 0x102b53d50 (hides PRR|Framerate Target below 120 Hz)
TRIM_FILTER_V9 = TRIM_FILTER_V8[:0x44] + bytes.fromhex("430a00141f2003d5") + TRIM_FILTER_V8[0x4C:]
assert TRIM_FILTER_V8[0x44:0x4C] == bytes.fromhex("ff8306d1193a5e17")

# trim v10 (v1.7, = Android trim v9, issues #690, #717): the same 96 bytes of
# filter code at TRIM_CAVE (its `adr` now points to the list below), Android
# v9's prefix list (775 bytes) at 0x102b4ec00, in the zero area after
# __eh_frame (0x102b4eb54..0x102b50000): ios/tools/asm/rr3_ios_debug_menu_filter_v10.s.
# Car Market kept as v8 (call and first entry group). trim v11 = v10 with
# v9's keep path through rr3_ios_graphics.py's check (its `cbz` back to
# `skip`, 0x102b5144c, still lands right: the code did not move).
TRIM_LIST_CAVE = 0x102B4EC00
TRIM_LIST_V10 = bytes.fromhex(
    "41497c004368617261637465727c556e6c6f636b7c004368617261637465727c536176652067616d65"
    "004368617261637465727c56616c696461746520757365722064617461004368617261637465727c47"
    "69766520647269766572206c6576656c73004368617261637465727c436c656172206d6f6e65792026"
    "20676f6c64004368617261637465727c57616c6c65747c00446562756720526163652053656c656374"
    "6f72005765622042726f777365727c5052520054696d657c0054696d6520547269616c737c456e6162"
    "6c654c697665444f4e0054696d6520547269616c737c466f7263652056657273696f6e205265736574"
    "0054696d6520547269616c737c466f72636520536561736f6e2052657365740054696d652054726961"
    "6c737c436c65617220466f726d756c612045205369676e75700054696d6520547269616c737c575454"
    "7c0054696d6520547269616c737c5454437c0054696d6520547269616c737c53706563746174696e67"
    "7c004c54537c005175657374737c52656c6f6164206a6f62732064617461004361727c414c4c204849"
    "4748204c4f44004361727c4c6f616420616c6c204c4f4473004361727c44616d616765204361720043"
    "61727c4465677261646520436172004361727c52657061697220436172004361727c52656d6f766520"
    "55706772616465732046726f6d20416c6c2043617273004361727c52656d6f76652055706772616465"
    "732046726f6d20436172004361727c52656d6f766520436172004361727c546f67676c652056495000"
    "4361727c4c656e6420436172004361727c52657475726e20416c6c204361727300436172204d61726b"
    "65747c00437573746f6d69736174696f6e7c556e6c6f636b20416c6c00437573746f6d69736174696f"
    "6e7c4c6f636b20416c6c00437573746f6d69736174696f6e7c456e61626c6520547972657300437573"
    "746f6d69736174696f6e7c456e61626c6520526964652048656967687400437573746f6d6973617469"
    "6f6e7c456e61626c652050726f66696c657300506172747920506c61797c005052527c0000")
assert len(TRIM_LIST_V10) == 775 and TRIM_LIST_CAVE + 775 <= 0x102B50000
TRIM_FILTER_V10 = TRIM_FILTER_V8[:0x14] + bytes.fromhex("6abffe10") + TRIM_FILTER_V8[0x18:0x60]   # adr x10, 0x102b4ec00
TRIM_FILTER_V11 = TRIM_FILTER_V10[:0x44] + TRIM_FILTER_V9[0x44:0x4C] + TRIM_FILTER_V10[0x4C:]
TRIM_LIST_SITE = (TRIM_LIST_CAVE, bytes(len(TRIM_LIST_V10)), TRIM_LIST_V10)
# trim v12 / v13 (v1.8, 2026-11-15): v10 / v11 with the list moved to
# 0x102b4f400..0x102b4f707, because Simon's startup toast (rr3_ios_graphics.py
# graphics@v2, i11 of 2026-11-15) took 0x102b4ec00..0x102b4f30d. Same list,
# same code; only the `adr` at +0x14 changes (`6afffe10` adr x10, 0x102b4f400).
# v10 / v11 stay readable (i12-beta); their list address is `shared`.
TRIM_LIST_CAVE_V12 = 0x102B4F400
assert TRIM_LIST_CAVE_V12 >= 0x102B4F30D and TRIM_LIST_CAVE_V12 + 775 <= 0x102B4F800
TRIM_FILTER_V12 = TRIM_FILTER_V10[:0x14] + bytes.fromhex("6afffe10") + TRIM_FILTER_V10[0x18:]
TRIM_FILTER_V13 = TRIM_FILTER_V12[:0x44] + TRIM_FILTER_V9[0x44:0x4C] + TRIM_FILTER_V12[0x4C:]
TRIM_LIST_SITE_V12 = (TRIM_LIST_CAVE_V12, bytes(len(TRIM_LIST_V10)), TRIM_LIST_V10)
# trim v14 / v15 (v1.11, = Android trim v10, issue #648): v12 / v13 plus
# Championships > Season N > Round M > Add VP. The filter's `cbz w11, skip`
# (+0x1c) goes to a pair check (prefix + suffix) right after the code, at
# 0x102b51460 (164 bytes, in this part's own slot; v8's prefixes were there,
# zeros since v10): ios/tools/asm/rr3_ios_debug_menu_filter_v14.s. The menu
# builder's call k = 4 (0x1002e0c80, bl SetupChampionshipCheats 0x1002c82ac,
# = Android 0xe27850) runs again. Needs rr3_ios_vp_listener.py (problems()).
CHAMPIONSHIP_CALL = 0x1002E0C80
PAIRS_CAVE = TRIM_CAVE + 0x60           # 0x102b51460
TRIM_PAIRS_V14 = bytes.fromhex(
    "2e5c40394e0038362e0440f9ca0300104b014039cbfeff34ec0309aa4b1540382b010034"
    "8d1540387f010d6b80ffff544b154038ebffff354b154038ebffff35f4ffff17ef030aaa"
    "eb154038ebffff35ed010acbad0500d1df010deb030100542c010e8b8c010dcb4b154038"
    "cbfbff348d1540387f010d6b80ffff54ea030faae4ffff174368616d70696f6e73686970"
    "737c536561736f6e20007c416464205650000000")
assert len(TRIM_PAIRS_V14) == 164 and TRIM_CAVE + 0x60 + 164 <= TRIM_CAVE + TRIM_LEN
assert TRIM_FILTER_V12[0x1C:0x20] == bytes.fromhex("8b010034")                   # cbz w11, skip
TRIM_FILTER_V14 = TRIM_FILTER_V12[:0x1C] + bytes.fromhex("2b020034") + TRIM_FILTER_V12[0x20:0x60] + TRIM_PAIRS_V14
TRIM_FILTER_V15 = TRIM_FILTER_V14[:0x44] + TRIM_FILTER_V9[0x44:0x4C] + TRIM_FILTER_V14[0x4C:]
TRIM = {6: trim_sites(TRIM_FILTER_V6), 7: trim_sites(TRIM_FILTER), 8: trim_sites(TRIM_FILTER_V8, True),
        9: trim_sites(TRIM_FILTER_V9, True),
        10: trim_sites(TRIM_FILTER_V10, True) + [TRIM_LIST_SITE],
        11: trim_sites(TRIM_FILTER_V11, True) + [TRIM_LIST_SITE],
        12: trim_sites(TRIM_FILTER_V12, True) + [TRIM_LIST_SITE_V12],
        13: trim_sites(TRIM_FILTER_V13, True) + [TRIM_LIST_SITE_V12],
        14: trim_sites(TRIM_FILTER_V14, True, (CHAMPIONSHIP_CALL,)) + [TRIM_LIST_SITE_V12],
        15: trim_sites(TRIM_FILTER_V15, True, (CHAMPIONSHIP_CALL,)) + [TRIM_LIST_SITE_V12]}
# trim v16 / v17 (v1.13, = Android trim v13, issue #1139, analysis/event-replay.md):
# v14 / v15 plus Career > Super Group > [group] > [series] > Reset Events. EA's
# Set Progress 0x1002bfa48(menu, round(top slider x 100), stream) (= Android
# 0xa6e548) resets a stream's events below its current % and auto-completes
# them above it. In trimmed builds it is reset-only and reads "Reset Events":
# - its three std::function callbacks (vtable slot 6 of 0x102b92af8 Career >
#   Super Group, 0x102b92cf8 Character > Early Access, 0x102b95d70 WTT / TTC /
#   LTS rows) pass 0 instead of the slider: `fcvtzs w1, s0` -> `mov w1, #0`;
# - the label: the rows copy "Set Prog" (8 bytes) from 0x102588e2d and write
#   "ress" as `mov w9, #0x6572; movk w9, #0x7373, lsl #16`, so the string's
#   12 bytes and those two words per row change ("Reset Ev" + "ents");
# - the pairs get "Career|Super Group: " + "|Reset Events" (the Super Group
#   label is "Career|Super Group: [0]|[1]|[2] (id [3]) [4]|" + that label).
#   Same filter and pair code, list up to 0x102b51528 (200 of the 405 bytes
#   this part checks at 0x102b51460-0x60..): asm/rr3_ios_debug_menu_filter_v16.s.
TRIM_PAIRS_V16 = TRIM_PAIRS_V14[:132] + (
    b"Championships|Season \0|Add VP\0Career|Super Group: \0|Reset Events\0\0").ljust(68, b"\0")
assert len(TRIM_PAIRS_V16) == 200 and PAIRS_CAVE + 200 <= TRIM_CAVE + TRIM_LEN
assert TRIM_PAIRS_V14[132:163] == b"Championships|Season \0|Add VP\0\0"
TRIM_FILTER_V16 = TRIM_FILTER_V14[:0x60] + TRIM_PAIRS_V16
TRIM_FILTER_V17 = TRIM_FILTER_V15[:0x60] + TRIM_PAIRS_V16
FCVTZS_W1 = bytes.fromhex("0100381e")   # fcvtzs w1, s0
MOV_W1_0 = bytes.fromhex("01008052")    # mov w1, #0
RESS = bytes.fromhex("49ae8c52696eae72")            # mov w9, #0x6572 ; movk w9, #0x7373, lsl #16 ("ress")
ENTS = bytes.fromhex("a9cc8d52896eae72")            # mov w9, #0x6e65 ; movk w9, #0x7374, lsl #16 ("ents")
SET_PROGRESS = 0x102588E2D
for _w, _text in ((RESS, b"ress"), (ENTS, b"ents")):    # movz / movk w9 of the label's last 4 bytes
    _lo, _hi = int.from_bytes(_w[:4], "little"), int.from_bytes(_w[4:], "little")
    assert _lo & 0xFFE0001F == 0x52800009 and _hi & 0xFFE0001F == 0x72A00009
    assert (_lo >> 5 & 0xFFFF | (_hi >> 5 & 0xFFFF) << 16).to_bytes(4, "little") == _text
RESET_ONLY = [
    (0x1002F9890, FCVTZS_W1, MOV_W1_0),             # Career > Super Group (= Android 0xe3ff50)
    (0x1002FA340, FCVTZS_W1, MOV_W1_0),             # Character > Early Access (= Android 0xe40560)
    (0x10030C570, FCVTZS_W1, MOV_W1_0),             # WTT / TTC / LTS rows (= Android 0xe503c0)
    (SET_PROGRESS, b"Set Progress", b"Reset Events"),   # = Android 0x3cbaf4
    (0x1002E1CD0, RESS, ENTS),                      # Super Group row label
    (0x1002E2144, RESS, ENTS),                      # Early Access row label
    (0x1002F2E6C, RESS, ENTS),                      # WTT / TTC / LTS row label
]
TRIM[16] = trim_sites(TRIM_FILTER_V16, True, (CHAMPIONSHIP_CALL,)) + [TRIM_LIST_SITE_V12] + RESET_ONLY
TRIM[17] = trim_sites(TRIM_FILTER_V17, True, (CHAMPIONSHIP_CALL,)) + [TRIM_LIST_SITE_V12] + RESET_ONLY
# trim v18 / v19 (v1.14, = Android trim v14, issues #1473, #1591; docs/ai-bench.md):
# v16 / v17 plus Car > ALL ONE CAR (Android entry 58) and Car > RANDOM OPPONENT
# CARS (59), for the AI lap-time bench: two prefixes after "Car|Load all LODs"
# in the list at 0x102b4f400 (Android's v14 list, byte for byte). The list
# grows to 816 bytes; its first 775 are TRIM_LIST_SITE_V12's address range and
# the 41 after them (0x102b4f707..0x102b4f730, zero in i00) a second site, so
# every revision's sites keep one original per address. Same filter code.
BENCH = b"Car|ALL ONE CAR\0Car|RANDOM OPPONENT CARS\0"
_LODS = b"Car|Load all LODs\0"
TRIM_LIST_V18 = TRIM_LIST_V10.replace(_LODS, _LODS + BENCH)
assert TRIM_LIST_V10.count(_LODS) == 1 and len(TRIM_LIST_V18) == 816
assert TRIM_LIST_CAVE_V12 + len(TRIM_LIST_V18) == 0x102B4F730 <= 0x102B4F800   # clear-time's cave from 0x102b4f800
TRIM_LIST_SITES_V18 = [(TRIM_LIST_CAVE_V12, bytes(775), TRIM_LIST_V18[:775]),
                       (TRIM_LIST_CAVE_V12 + 775, bytes(41), TRIM_LIST_V18[775:])]
TRIM[18] = [x for x in TRIM[16] if x is not TRIM_LIST_SITE_V12] + TRIM_LIST_SITES_V18
TRIM[19] = [x for x in TRIM[17] if x is not TRIM_LIST_SITE_V12] + TRIM_LIST_SITES_V18
assert len(TRIM[18]) == len(TRIM[16]) + 1 and len(TRIM[19]) == len(TRIM[17]) + 1
# trim v20 / v21 (v1.15, = Android trim v15, issues #1473, #1591): v18 / v19 with
# the two bench entries readable. The menu refresh 0x1002ec014's path for the
# entries up to 185 its switches don't handle, 0x1002ec9a8 `cmp w25, #0x2b`
# (= Android 0xe330ec), -> `b VALUES_CAVE`: for entries 58 / 59 the code sets
# "One Car: ON/OFF" / "Random Opp: ON/OFF" from game+0x16181 / +0x16182 (game =
# [0x103250e48], the bytes their handlers 0x1002b9f24 / 0x1002b9f48 flip) and
# joins the refresh's set-text 0x1002ec840; other entries run the `cmp` and go
# on at 0x1002ec9ac. ios/tools/asm/rr3_ios_debug_menu_values.s, 136 bytes in
# the settings slot's free tail (after MUSIC_CODE, up to 0x102b51c00).
VALUES_HOOK = 0x1002EC9A8
VALUES_CAVE = 0x102B51A10
VALUES_CODE = bytes.fromhex(
    "3feb0071a00000543fef0071e00000543faf0071e26b5e1729308c52aa010010eb0100100400001449308c52"
    "ea0100304b0200102900a072e83700f0082547f9086969381f01007161018a9a796b5e174f6e65204361723a"
    "204f4e004f6e65204361723a204f46460052616e646f6d204f70703a204f4e0052616e646f6d204f70703a20"
    "4f464600")
assert len(VALUES_CODE) == 136 and MUSIC_CAVE + 344 <= VALUES_CAVE and VALUES_CAVE + 136 <= MUSIC_END
VALUES_SITES = [(VALUES_HOOK, bytes.fromhex("3faf0071"), _branch(VALUES_HOOK, VALUES_CAVE)),   # cmp w25, #0x2b -> b
                (VALUES_CAVE, bytes(len(VALUES_CODE)), VALUES_CODE)]
assert VALUES_CODE[0x14:0x18] == _branch(VALUES_CAVE + 0x14, VALUES_HOOK + 4)      # b REFRESH_NEXT
assert VALUES_CODE[0x4C:0x50] == _branch(VALUES_CAVE + 0x4C, 0x1002EC840)          # b REFRESH_SET
TRIM[20] = TRIM[18] + VALUES_SITES
TRIM[21] = TRIM[19] + VALUES_SITES
TRIM_ADD_VP = (14, 15, 16, 17, 18, 19, 20, 21)  # the revisions that show Add VP (need vp-listener)
TRIM_GRAPHICS = (9, 11, 13, 15, 17, 19, 21)      # the revisions with rr3_ios_graphics.py's check
PARTS["trim"] = Versioned(TRIM, {7: "@v7", 8: "@v8", 9: "@v9", 10: "@v10", 11: "@v11",
                                  12: "@v12", 13: "@v13", 14: "@v14", 15: "@v15", 16: "@v16", 17: "@v17",
                                  18: "@v18", 19: "@v19", 20: "@v20", 21: "@v21"},
                          "trim_version", default=20, shared=[TRIM_LIST_CAVE])
PARTS = {"menu": Versioned(MENU, {2: "@v2"}, "menu_version", default=2), **PARTS}
# Parts "nophysfix" and "nowin" (v1.7, = Android's, issues #635/#613 and #606 A8), every build:
PARTS["nophysfix"] = c.Part([             # pause tweak panel "Fix Physics Steps": the toggle returns
    (0x1007E01E8, bytes.fromhex("685301f0"), bytes.fromhex("c0035fd6"))])     # adrp x8 -> ret (= Android 0x14e935c)
PARTS["nowin"] = c.Part([                 # pause tweak panel "Win": its action returns
    (0x1007DF44C, bytes.fromhex("f44fbea9"), bytes.fromhex("c0035fd6"))])     # stp x20,x19,[sp,#-0x20]! -> ret (= Android 0x14e889c)
# Part "noplayerai" (v1.9, = Android's, issue #635): the pause tweak panel's
# "Player AI" (label 0x1025d2040, button 0x1007d8194, std::function vtable
# 0x102bdfaf0 slot 6) toggles tweakable #46 (0x100041f74(46)), a byte of the
# global tweakables table that every race start reads and only a restart
# resets, so it carried over into WTT, TTC and OMP races. It returns at once.
PARTS["noplayerai"] = c.Part([
    (0x1007DFACC, bytes.fromhex("ff4301d1"), bytes.fromhex("c0035fd6"))])     # sub sp,sp,#0x50 -> ret (= Android 0x14e8df8)
DEFAULT_PARTS = [p for p in PARTS if p != "trim"]
SETTINGS_V4_CAVE = SETTINGS_CAVE = 0x102341B40   # SETTINGS_CAVE: v1.1's name (rr3_ios_omp_test.py)
assert SETTINGS_V4_CAVE + 420 <= 0x102342000 and SETTINGS_V4[-1][0] == SETTINGS_V4_CAVE


def settings_version(d):
    """4..12 when part settings is that revision, 0 original, None unknown
    (rr3_ios_offline.py needs 5 or later: the PRR|Offline entry and OFFLINE_FLAG;
    rr3_ios_graphics.py needs 6, 8, 10 or 12, SETTINGS_GRAPHICS)."""
    return PARTS["settings"].version(d)


def trim_version(d):
    """6..21, 0 original, None unknown (rr3_ios_graphics.py needs TRIM_GRAPHICS: 9, 11, ..., 19 or 21)."""
    return PARTS["trim"].version(d)


VP_LISTENER = (0x100AB5774, bytes.fromhex("800000b4"))   # rr3_ios_vp_listener.py's patched word


def problems(d):
    """Combinations rr3_ios_build.py reports: trim v14..v21 show Add VP, which
    crashes the game unless the add-VP routine skips empty listeners."""
    if trim_version(d) in TRIM_ADD_VP and c.get(d, VP_LISTENER[0], 4) != VP_LISTENER[1]:
        return [f"debug-menu trim v{trim_version(d)} shows Championships > Add VP, but "
                "ios/tools/mods/rr3_ios_vp_listener.py is not applied: a tap on Add VP crashes the game"]
    return []


def add_args(p):
    p.add_argument("--settings-version", type=int, choices=sorted(SETTINGS), default=11,
                   help="settings: which revision to write (default 11: v7 + PRR|Old soundtrack, both "
                        "soundtracks shuffle (= Android v9); 12 = v11 + rr3_ios_graphics.py's hooks, only "
                        "together with that tool; 9 / 10 = the same with the new soundtrack's per-track songs "
                        "(= Android v8); 7: AI Skill Dead survives profile saves; 8 = v7 + the graphics hooks; "
                        "5 = v1.4's; 6 = v5 + those hooks; 4 = v1.3's, no PRR entries)")
    p.add_argument("--trim-version", type=int, choices=sorted(TRIM), default=20,
                   help="trim: which revision to write (default 20 = v18 with those two entries readable, "
                        "\"One Car: ON/OFF\" and \"Random Opp: ON/OFF\" (Android v15's); 21 = v20 + "
                        "rr3_ios_graphics.py's check, only together with that tool; 18 = v16 + Car > ALL ONE CAR and Car > "
                        "RANDOM OPPONENT CARS for the AI bench (Android v14's); 19 = v18 + rr3_ios_graphics.py's "
                        "check, only together with that tool; 16 = v14 + Career > Super Group > ... > Reset "
                        "Events, every Set Progress row reset-only (Android v13's); 17 = v16 + "
                        "rr3_ios_graphics.py's check, only together with that tool; 14 = Android v10, with "
                        "Add VP (v14..v17 need mods/rr3_ios_vp_listener.py); 15 = v14 + that check; "
                        "12 / 13 = the same without Add VP (= Android v9); 10 / 11 their list "
                        "at the old address; 9 = v8 + that check; 8 = v1.5's, 7 = v1.4's, 6 = v1.3's)")
    p.add_argument("--menu-version", type=int, choices=sorted(MENU), default=2,
                   help="menu: which revision to write (default 2: no menu in OMP, online, LTS and Time "
                        "Trial races; 1 = v1.6's, taps count everywhere)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
