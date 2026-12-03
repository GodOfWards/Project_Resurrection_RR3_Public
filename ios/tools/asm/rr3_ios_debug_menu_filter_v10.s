// New code for part `trim` v10 of ios/tools/rr3_ios_debug_menu.py v1.7 (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// the iOS port of tools/asm/rr3_debug_menu_filter.s, Android
// rr3_debug_menu.py part `trim` v9 (issues #690, #717; v8's #683 list plus
// Character > Wallet). Part of Project Resurrection's work on Real
// Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.
//
// Same code as rr3_ios_debug_menu_filter.s (v7/v8), still at 0x102b51400
// (96 bytes; `skip` stays at 0x102b5144c, where rr3_ios_graphics.py's check
// returns to). Only the prefix list moved: Android v9's list is 775 bytes,
// too long for the slot 0x102b51400..0x102b51600, so it sits at 0x102b4ec00
// in the zero area after `__eh_frame` (0x102b4eb54..0x102b50000, inside the
// r-x __TEXT segment; a zero gap is left after __eh_frame). `adr` reaches
// it (-10 KB). trim v11 = v10 with the keep path through
// rr3_ios_graphics.py's check (as v9 = v8 + that check).
//
// Prefixes: Android v9's, byte for byte (each label checked in i00: the
// same counts as in Android's lib). Time Trials > Time Penalty is hidden
// (Time Trials labels listed in full), LTS and Car Market menus kept (the
// tool keeps the Car Market call and its first entry group, as v8),
// Quests 48, Car 60, 61, 68, 72, 76, 77, Customisation 239, 240, 242, 243,
// 245 and Character > Wallet added.
//
// Build:
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_debug_menu_filter_v10.s -o f.o
//   ld.lld --section-start=.text=0x102b51400 --section-start=.prefixes=0x102b4ec00 \
//     --defsym=RESUME=0x1002dfcac -e filter -o f.elf f.o

    .text
    .globl filter
filter:
    ldrb w9, [x1, #23]              // Apple libc++: bit 7 of byte 23 = long form
    tbnz w9, #7, 1f
    mov  x9, x1                     // short: characters start at +0
    b    2f
1:  ldr  x9, [x1]                   // long: pointer at +0
2:  adr  x10, prefixes
next:
    ldrb w11, [x10]
    cbz  w11, skip                  // end of the list: no prefix matched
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
    sub  sp, sp, #0x1a0             // the instruction this hook replaced
    b    RESUME                     // 0x1002dfcac
skip:
    ldr  w9, [x0, #0x4c8]
    add  w10, w9, #1
    str  w10, [x0, #0x4c8]
    mov  w0, w9
    ret

    .section .prefixes, "a"
prefixes:
    .asciz "AI|"
    .asciz "Character|Unlock|"
    .asciz "Character|Save game"
    .asciz "Character|Validate user data"
    .asciz "Character|Give driver levels"
    .asciz "Character|Clear money & gold"
    .asciz "Character|Wallet|"
    .asciz "Debug Race Selector"
    .asciz "Web Browser|PRR"
    .asciz "Time|"
    .asciz "Time Trials|EnableLiveDON"
    .asciz "Time Trials|Force Version Reset"
    .asciz "Time Trials|Force Season Reset"
    .asciz "Time Trials|Clear Formula E Signup"
    .asciz "Time Trials|WTT|"
    .asciz "Time Trials|TTC|"
    .asciz "Time Trials|Spectating|"
    .asciz "LTS|"
    .asciz "Quests|Reload jobs data"
    .asciz "Car|ALL HIGH LOD"
    .asciz "Car|Load all LODs"
    .asciz "Car|Damage Car"
    .asciz "Car|Degrade Car"
    .asciz "Car|Repair Car"
    .asciz "Car|Remove Upgrades From All Cars"
    .asciz "Car|Remove Upgrades From Car"
    .asciz "Car|Remove Car"
    .asciz "Car|Toggle VIP"
    .asciz "Car|Lend Car"
    .asciz "Car|Return All Cars"
    .asciz "Car Market|"
    .asciz "Customisation|Unlock All"
    .asciz "Customisation|Lock All"
    .asciz "Customisation|Enable Tyres"
    .asciz "Customisation|Enable Ride Height"
    .asciz "Customisation|Enable Profiles"
    .asciz "Party Play|"
    .asciz "PRR|"
    .byte 0
