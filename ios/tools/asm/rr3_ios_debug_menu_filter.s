// New code for part `trim` of ios/tools/rr3_ios_debug_menu.py (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// the iOS port of tools/asm/rr3_debug_menu_filter.s, Android
// rr3_debug_menu.py part `trim` v7 (issues #590, #215, #225, #318). Part of
// Project Resurrection's work on Real Racing 3. Not affiliated with,
// endorsed or supported by Electronic Arts.
//
// The first instruction of the debug menu's add-entry function (AddCheat,
// 0x1002dfca8 = Android 0xe266d8: menu x0, const std::string *label x1,
// handler x2; returns the entry's index) branches here. Entries whose
// label starts with one of the prefixes below are added as usual. Any
// other entry gets its index (the counter at menu+0x4c8 still goes up, so
// every index stays the same as in the full menu) but no button: the same
// as AddCheat's own path for an empty label (0x1002e0554). Its slot in the
// button list (menu+0x430) stays empty, as on Android.
//
// Differences from Android: Apple's libc++ std::string keeps the long
// flag in bit 7 of byte 23 (short: characters at +0; long: pointer at
// +0); the counter is at menu+0x4c8 (Android +0x4e8); the replaced first
// instruction is `sub sp, sp, #0x1a0`. Same prefixes as Android v7.
// v7 (issue #590): v6 plus "Character|Clear money & gold" and
// "Car|Toggle VIP", and "Time Trials|" (the whole Time Trials menu: static
// EnableLiveDON, Force Version Reset, Force Season Reset, Clear Formula E
// Signup, and the TTC and WTT entries the Time Trials setup call adds)
// instead of "Time Trials|WTT|". Same code; v6's words are still in the
// tool (`--trim-version 6`).
//
// Build:
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_debug_menu_filter.s -o f.o
//   ld.lld -Ttext=0x102b51400 --defsym=RESUME=0x1002dfcac -e filter -o f.elf f.o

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

// Android v7's list. "Character|Unlock|" needs the tool's two label edits
// (" Eve" -> "|Eve" at 0x102586acb, " Nex" -> "|Nex" at 0x102586b02): the
// two Unlock entries sit in a blue Character > Unlock submenu.
prefixes:
    .asciz "AI|"
    .asciz "Character|Unlock|"
    .asciz "Character|Save game"
    .asciz "Character|Validate user data"
    .asciz "Character|Give driver levels"
    .asciz "Character|Clear money & gold"
    .asciz "Debug Race Selector"
    .asciz "Web Browser|PRR"
    .asciz "Time|"
    .asciz "Time Trials|"
    .asciz "Car|Damage Car"
    .asciz "Car|Degrade Car"
    .asciz "Car|Repair Car"
    .asciz "Car|Remove Upgrades From Car"
    .asciz "Car|Toggle VIP"
    .asciz "Party Play|"
    .asciz "PRR|"
    .byte 0
    .balign 4
