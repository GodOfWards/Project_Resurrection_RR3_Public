// New code for ios/tools/rr3_ios_debug_menu.py part `trim` v20 / v21 (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, i00), the iOS port of
// tools/asm/rr3_debug_menu_values.s (Android rr3_debug_menu.py trim v15,
// issue #1473; iOS issue #1591). Part of Project Resurrection's work on
// Real Racing 3. Not affiliated with, endorsed or supported by Electronic
// Arts.
//
// - At 0x102b51a10, in this tool's settings slot after the soundtrack code
//   (0x102b518b0..0x102b51a08; slot up to 0x102b51c00).
// - Reached by `b` from 0x1002ec9a8 in the menu refresh 0x1002ec014 (=
//   Android 0xe32728), which replaces `cmp w25, #0x2b` (3faf0071): the
//   refresh's path for static entries up to 185 that its switches don't
//   handle (0x1002ec920 `cmp w25, #0xb9; b.le 0x1002ec9a8`), = Android
//   0xe330ec `cmp w22, #0x2b`. w25 = the button's index (= static entry,
//   [sp+0x7c]), x22 = the button.
// - EA's refresh has no value case for Car > ALL ONE CAR (entry 58, label
//   at x20+0x570 in the builder 0x1003135d4) and Car > RANDOM OPPONENT
//   CARS (59, x20+0x588, 0x100313600): the first comes out huge, the second
//   ends in a bare ": ". For these two this code sets the button's text,
//   "One Car: ON/OFF" and "Random Opp: ON/OFF", from the bytes their
//   handlers flip (0x1002b9f24: game+0x16181; 0x1002b9f48: game+0x16182;
//   game = [0x103250e48]; Android game+0x16ea1 / +0x16ea2), then joins the
//   refresh where it sets a text from a C string (0x1002ec840: x0 = x22,
//   w2 = -1, bl 0x1007b33dc, then the label string at sp+0x60 is freed when
//   long), as 0x1002ec894 does. Every other index runs the replaced `cmp`
//   and goes on at 0x1002ec9ac. x8..x11 are scratch there (the refresh
//   reloads them).
//
// Build (prints the bytes the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_debug_menu_values.s -o v.o
//   ld.lld -Ttext=0x102b51a10 --defsym=GAME_PTR=0x103250e48 \
//     --defsym=REFRESH_NEXT=0x1002ec9ac --defsym=REFRESH_SET=0x1002ec840 \
//     -e menu_values -o v.elf v.o
//   llvm-objcopy -O binary --only-section=.text v.elf v.bin

    .text
    .globl menu_values
menu_values:
    cmp  w25, #58                   // Car|ALL ONE CAR
    b.eq 1f
    cmp  w25, #59                   // Car|RANDOM OPPONENT CARS:
    b.eq 2f
    cmp  w25, #0x2b                 // the replaced instruction
    b    REFRESH_NEXT
1:  mov  w9, #0x6181                // game+0x16181: ALL ONE CAR
    adr  x10, one_on
    adr  x11, one_off
    b    3f
2:  mov  w9, #0x6182                // game+0x16182: RANDOM OPPONENT CARS
    adr  x10, rnd_on
    adr  x11, rnd_off
3:  movk w9, #1, lsl #16
    adrp x8, GAME_PTR
    ldr  x8, [x8, :lo12:GAME_PTR]   // the game object
    ldrb w8, [x8, x9]
    cmp  w8, #0
    csel x1, x11, x10, eq
    b    REFRESH_SET

one_on:   .asciz "One Car: ON"
one_off:  .asciz "One Car: OFF"
rnd_on:   .asciz "Random Opp: ON"
rnd_off:  .asciz "Random Opp: OFF"
    .balign 4
