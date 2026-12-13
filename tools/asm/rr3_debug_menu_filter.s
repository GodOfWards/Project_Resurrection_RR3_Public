// New code for part "trim" of tools/rr3_debug_menu.py v14 (libRealRacing3.so
// v14.0.1 arm64, develified build), issues #225 (v2), #215 (v3, v5, v6), #318 (v4),
// #590 (v7), #690 (v8), #717 (v9), #648 (v10-v12), #1139 (v13) and #1473 (v14). v8-v10 are placed at 0xfecc00, the
// tool's slice 0xfecc00..0xfed000 of the dead benchmark-table function (cave
// 0xfec9c4..0xfede6c, tables/lib-code-caves.csv). v2-v7 sat at 0x1584104,
// the slice 0x1584104..0x1584304 of the dead physics-state compare (cave
// 0x1583704..0x15846a8), too small for v8's list. v1 sat at 0xe2f40c in
// SetupSaleCheats with the first three prefixes only (git history); there
// was no room there for more. v3 differs from v2 in the prefix list only
// (v2's words stay in the tool as FILTER2, v3's as FILTER3, v4's as
// FILTER4, v5's as FILTER5, v6's as FILTER6, v7's as FILTER7); so do v4-v8.
// v10 adds the second list, pairs (a prefix and a suffix the label must
// both have), checked when no prefix of the first list matched.
//
// The first instruction of the debug menu's add-entry function (0xe266d8,
// AddCheat(menu x0, const std::string *label x1, handler x2), returns the
// entry's index) branches here. Entries whose label starts with one of the
// prefixes below are added as usual. Any other entry gets its index (the
// counter at menu+0x4e8 still goes up, so every index stays the same as in
// the full menu) but no button; its slot in the button list (menu+0x450)
// stays empty, which every reader of that list already checks for.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_debug_menu_filter.s -o f.o
//   ld.lld -Ttext=0xfecc00 --section-start=.prrpairs=0xfed600 \
//          --defsym=RESUME=0xe266dc -e filter -o f.elf f.o
// (v2-v7: -Ttext=0x1584104)

    .text
    .globl filter
filter:
    ldrb w9, [x1]                   // libc++ std::string: bit 0 = long form
    tbnz w9, #0, 1f
    add  x9, x1, #1                 // short: characters start at +1
    b    2f
1:  ldr  x9, [x1, #0x10]            // long: pointer at +0x10
2:  adr  x10, prefixes
next:
    ldrb w11, [x10]
    cbz  w11, pairs                 // end of the list: no prefix matched
    mov  x12, x9
cmp_c:
    ldrb w11, [x10], #1
    cbz  w11, keep                  // whole prefix matched
    ldrb w13, [x12], #1
    cmp  w11, w13
    b.eq cmp_c
to_end:                             // mismatch: go to the next prefix
    ldrb w11, [x10], #1
    cbnz w11, to_end
    b    next
keep:
    str  d12, [sp, #-0x90]!         // the instruction this hook replaced
    b    RESUME                     // 0xe266dc
// v10: the pair check doesn't fit the 256-word slice, so it sits in its
// own slice 0xfed600.. of the same cave (section .prrpairs).
    .section .prrpairs, "ax"
pairs:                              // v10: keep if the label starts with
    ldrb w14, [x1]                  // the pair's prefix and ends with its
    tbnz w14, #0, 3f                // suffix
    lsr  x14, x14, #1               // short: length = byte 0 >> 1
    b    4f
3:  ldr  x14, [x1, #8]              // long: length at +8
4:  adr  x10, pair_list
pnext:
    ldrb w11, [x10]
    cbz  w11, skip                  // end of the pairs: hide the entry
    mov  x12, x9
pcmp:
    ldrb w11, [x10], #1
    cbz  w11, psuf                  // whole prefix matched
    ldrb w13, [x12], #1
    cmp  w11, w13
    b.eq pcmp
5:  ldrb w11, [x10], #1             // mismatch: skip the rest of the prefix
    cbnz w11, 5b
6:  ldrb w11, [x10], #1             // and the suffix
    cbnz w11, 6b
    b    pnext
psuf:
    mov  x15, x10                   // x15 = past the suffix's NUL
7:  ldrb w11, [x15], #1
    cbnz w11, 7b
    sub  x13, x15, x10
    sub  x13, x13, #1               // suffix length
    cmp  x14, x13
    b.lo 9f                         // label shorter than the suffix
    add  x12, x9, x14
    sub  x12, x12, x13              // the label's last x13 characters
8:  ldrb w11, [x10], #1
    cbz  w11, keep                  // whole suffix matched
    ldrb w13, [x12], #1
    cmp  w11, w13
    b.eq 8b
9:  mov  x10, x15
    b    pnext
// v10 (Tom, 2026-11-18, issue #648): Championships > Season N > Round M >
// Add VP only (added at run time by SetupChampionshipCheats 0xa7786c, from
// the template "Championships|Season [0]|Round [1]|Add VP"; its Current VP
// rows and the static Placeholder stay hidden). Each pair: prefix, suffix.
// v13 (Tom, 2026-11-26, issue #1139): Career > Super Group > ... > Reset
// Events (EA's "Set Progress", relabelled by the tool; added at run time by
// 0xe2795c from "Career|Super Group: [0]|[1]|[2] (id [3]) [4]|"). Its
// Unlock, Make Visible, View, Set Active and Unlock Tier stay hidden.
pair_list:
    .asciz "Championships|Season "
    .asciz "|Add VP"
    .asciz "Career|Super Group: "      // v13
    .asciz "|Reset Events"
    .byte 0
    .balign 4

    .text
skip:
    ldr  w9, [x0, #0x4e8]
    add  w10, w9, #1
    str  w10, [x0, #0x4e8]
    mov  w0, w9
    ret

// v2 adds the rest (Tom, 2026-10-28, issue #225): the PRR website entry
// (rr3_prr_login.py); the whole Time submenu (Override Server Time, Force
// Unreliable, Add/Remove ..., Reset); the Time Trials WTT entries only
// (TTC, Force Season / Version Reset, Clear Formula E Signup and
// EnableLiveDON stay hidden); and eight Car entries, each as its full
// label, so the other fourteen Car entries stay hidden.
// v3 (Tom, 2026-11-04, issue #215 checklist): for a "legit" run, Character
// keeps four full labels only (the other Character entries, Wallet, Early
// Access and Clear purchased packs included, stay hidden) and Car|Toggle
// VIP is dropped.
// v4 (Tom, 2026-11-04, issue #318): the tool also turns the space after
// "Unlock" in those two labels into "|", so they sit in a blue Character ›
// Unlock submenu (one stray tap can't apply them); one prefix keeps both.
// v5 (Tom, 2026-11-06, issue #215): two more prefixes at the end:
// "Party Play|" (the ten static Party Play entries, #126/#145, #288
// decision 9) and "PRR|", a category reserved for Project
// Resurrection's own future entries (offline switch #309, ...), so a new
// entry of ours needs no new trim version. No label starts with "PRR|" yet.
// v6 (Tom, 2026-11-07, issue #215): Character keeps Give driver levels
// (entry 22, one driver level per tap) as a plain entry, its full label;
// Car drops Remove Upgrades From All Cars (68), Remove Car (72) and Remove
// All Cars (73), so Car keeps four entries (64, 65, 66, 69).
// v7 (Tom, 2026-11-09, issue #590): Character keeps Clear money & gold
// (entry 27, its full label); the whole Time Trials menu comes back
// ("Time Trials|" instead of "Time Trials|WTT|": entries 53-56 EnableLiveDON,
// Force Version / Season Reset, Clear Formula E Signup, and TTC); Car keeps
// Toggle VIP (75) again, as in v2. It also kept the run-time Spectating
// and Time Penalty submenus that 0xe2d3b8 adds (#683).
// v8 (Tom, 2026-11-12, issue #690; the list ticked in #683):
// players can't switch time penalties off, so Time Trials > Time Penalty
// (Allow Time Penalty, Force Time Penalty everywhere) is hidden: "Time
// Trials|" becomes the full labels of the other Time Trials entries
// (53-56, WTT, TTC, Spectating; "Time Trials|" + "Time Penalty|..." is
// built by 0xe2d3b8 and matches none). Added: the whole LTS and Car Market
// menus (the tool runs the Car Market call 0xe27838 again; "Car Market By
// Version|" stays hidden: a space follows "Car Market" there), Quests 48,
// Car 60, 61, 68, 72, 76, 77 and Customisation 239, 240, 242, 243, 245.
// The list no longer fits v2-v7's slice, so v8 is linked for its own
// slice 0xfecc00..0xfed000 of the dead benchmark-table function (cave
// 0xfec9c4..0xfede6c); 0x1584104.. stays develified in v8.
// v9 (Tom, 2026-11-13, issue #717): v8 plus the whole Character > Wallet
// ("Character|Wallet|": one submenu per wallet with Earn Capped, Earn
// Bonus, Spend, Reset Daily Earn, Use M$ popup, and Clear All; added by the
// menu builder's call 0xe27848, which every trim version runs). Same slice.
// v10 (Tom, 2026-11-18, issue #648): v9 plus Championships > Season >
// Round > Add VP (pair_list below), so players can add the VP a re-used
// event credits to the wrong season (PhilouFox's report). The menu builder
// runs SetupChampionshipCheats (call 0xe27850) again. Needs
// tools/mods/rr3_vp_listener.py: without it, Add VP crashes the game.
// v14 (Tom, 2026-12-06, issue #1473): v13 plus Car > ALL ONE CAR (entry
// 58, byte game+0x16ea1) and Car > RANDOM OPPONENT CARS (59, byte
// game+0x16ea2), so players can run the AI lap-time bench
// (docs/ai-bench.md) and see these switches. Same code, same slice.
prefixes:
    .asciz "AI|"
    .asciz "Character|Unlock|"           // v4: Unlock Everything, Unlock Next Series
    .asciz "Character|Save game"
    .asciz "Character|Validate user data"
    .asciz "Character|Give driver levels"  // v6: entry 22
    .asciz "Character|Clear money & gold"  // v7: entry 27
    .asciz "Character|Wallet|"           // v9: the whole Wallet submenu
    .asciz "Debug Race Selector"
    .asciz "Web Browser|PRR"
    .asciz "Time|"
    .asciz "Time Trials|EnableLiveDON"   // v8: Time Trials without Time Penalty (v7: "Time Trials|")
    .asciz "Time Trials|Force Version Reset"
    .asciz "Time Trials|Force Season Reset"
    .asciz "Time Trials|Clear Formula E Signup"
    .asciz "Time Trials|WTT|"
    .asciz "Time Trials|TTC|"
    .asciz "Time Trials|Spectating|"
    .asciz "LTS|"                        // v8: the whole LTS menu
    .asciz "Quests|Reload jobs data"     // v8: entry 48
    .asciz "Car|ALL HIGH LOD"            // v8: entry 60
    .asciz "Car|Load all LODs"           // v8: entry 61
    .asciz "Car|ALL ONE CAR"             // v14: entry 58 (AI bench, #1473)
    .asciz "Car|RANDOM OPPONENT CARS"    // v14: entry 59 (label ends ": YES" / ": NO")
    .asciz "Car|Damage Car"
    .asciz "Car|Degrade Car"
    .asciz "Car|Repair Car"
    .asciz "Car|Remove Upgrades From All Cars"  // v8: entry 68 (v2-v5 had it)
    .asciz "Car|Remove Upgrades From Car"
    .asciz "Car|Remove Car"              // v8: entry 72 (v2-v5 had it)
    .asciz "Car|Toggle VIP"              // v7: entry 75 (v2 had it)
    .asciz "Car|Lend Car"                // v8: entry 76
    .asciz "Car|Return All Cars"         // v8: entry 77
    .asciz "Car Market|"                 // v8: the whole Car Market
    .asciz "Customisation|Unlock All"    // v8: entries 239, 240, 242, 243, 245
    .asciz "Customisation|Lock All"
    .asciz "Customisation|Enable Tyres"
    .asciz "Customisation|Enable Ride Height"
    .asciz "Customisation|Enable Profiles"
    .asciz "Party Play|"                 // v5
    .asciz "PRR|"                        // v5: our own category
    .byte 0
    .balign 4
