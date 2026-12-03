// New code for part `trim` v14 of ios/tools/rr3_ios_debug_menu.py (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// the iOS port of tools/asm/rr3_debug_menu_filter.s v10, Android
// rr3_debug_menu.py part `trim` v10 (issue #648, Tom 2026-11-18): the
// limited menu also shows Championships > Season N > Round M > Add VP.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// trim v12 (rr3_ios_debug_menu_filter_v10.s with the list at 0x102b4f400)
// plus Android v10's second list, pairs (a prefix and a suffix the label
// must both have), tried when no prefix of the first list matched. The
// Add VP labels hold the season and round numbers (template
// "Championships|Season [0]|Round [1]|Add VP", 0x10258646a, made by
// SetupChampionshipCheats 0x1002c82ac = Android 0xa7786c), so a prefix
// can't pick Add VP alone. Its Current VP rows and the static
// Championships|Placeholder stay hidden.
//
// The filter code stays at 0x102b51400 (96 bytes, `keep` +0x44 and `skip`
// +0x4c unchanged, where rr3_ios_graphics.py's check returns to); one word
// differs from v12: `cbz w11, skip` -> `cbz w11, pairs`. The pair check
// and its list sit right after it, 0x102b51460.., in trim's own slot
// 0x102b51400..0x102b51600 (v8's prefixes were there; zeros since v10).
// The prefix list is v12's, at 0x102b4f400. trim v15 = v14 with the keep
// path through rr3_ios_graphics.py's check (as v13 = v12 + it).
//
// Differences from Android: Apple libc++ strings (long form: bit 7 of byte
// 23, pointer at +0 and size at +8; short form: characters at +0, size in
// byte 23), so the length is read as the first loop reads the characters.
//
// Needs ios/tools/mods/rr3_ios_vp_listener.py: without it, a tap on Add VP
// crashes the game (an empty listener in the add-VP routine 0x100ab5658).
//
// Build:
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_debug_menu_filter_v14.s -o f.o
//   ld.lld --section-start=.text=0x102b51400 --section-start=.prrpairs=0x102b51460 \
//     --section-start=.prefixes=0x102b4f400 --defsym=RESUME=0x1002dfcac -e filter -o f.elf f.o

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
    cbz  w11, pairs                 // end of the list: no prefix matched (v14)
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

// v14: keep if the label starts with a pair's prefix and ends with its suffix.
    .section .prrpairs, "ax"
pairs:
    ldrb w14, [x1, #23]
    tbz  w14, #7, 4f                // short: size = byte 23 (bit 7 clear)
    ldr  x14, [x1, #8]              // long: size at +8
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
// Each pair: prefix, suffix (Android v10's list).
pair_list:
    .asciz "Championships|Season "
    .asciz "|Add VP"
    .byte 0
    .balign 4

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
