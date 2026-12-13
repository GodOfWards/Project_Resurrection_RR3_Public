// New code for tools/rr3_debug_menu.py part `trim` v15 (libRealRacing3.so
// v14.0.1 arm64, develified build), issue #1473. Part of Project
// Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
// supported by Electronic Arts.
//
// - .text at 0xfeeb0c..0xfeeb98, the end of the dead benchmark-table
//   function (cave 0xfedf4c..0xfeeb98, tables/lib-code-caves.csv);
//   rr3_ai_bench.py grows from 0xfee444 upwards, so this slice sits at the
//   other end.
// - Reached by `b` from 0xe330ec in the menu refresh 0xe32728, which
//   replaces `cmp w22, #0x2b` (the refresh's path for static entries up to
//   185 that its two switches don't handle). w22 = the button's index (=
//   static entry), x28 = the button.
// - EA's refresh has no value case for Car > ALL ONE CAR (58) and Car >
//   RANDOM OPPONENT CARS (59): it shows the label's last part only, so the
//   first reads "ALL ONE CAR" and, as the button sizes its text to fit,
//   comes out huge, and the second ends in a bare ": ". For these two this
//   code sets the button's text itself, "One Car: ON/OFF" and
//   "Random Opp: ON/OFF", from the bytes their handlers flip
//   (game+0x16ea1, game+0x16ea2; game = [[GOT 0x1f6dc88]]), then joins the
//   refresh where it sets a text (0xe32f20: x1 = C string, x0 = button,
//   w2 = -1). Every other index runs the replaced `cmp` and goes on at
//   0xe330f0. x8..x11 are scratch there (the refresh reloads them).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_debug_menu_values.s -o v.o
//   ld.lld -Ttext=0xfeeb0c --defsym=GOT_PAGE=0x1f6d000 \
//     --defsym=REFRESH_NEXT=0xe330f0 --defsym=REFRESH_SET=0xe32f20 \
//     -e menu_values -o v.elf v.o

    .text
    .globl menu_values
menu_values:
    cmp  w22, #58                   // Car|ALL ONE CAR
    b.eq 1f
    cmp  w22, #59                   // Car|RANDOM OPPONENT CARS:
    b.eq 2f
    cmp  w22, #0x2b                 // the replaced instruction
    b    REFRESH_NEXT
1:  mov  w9, #0x6ea1                // game+0x16ea1: ALL ONE CAR
    adr  x10, one_on
    adr  x11, one_off
    b    3f
2:  mov  w9, #0x6ea2                // game+0x16ea2: RANDOM OPPONENT CARS
    adr  x10, rnd_on
    adr  x11, rnd_off
3:  movk w9, #1, lsl #16
    adrp x8, GOT_PAGE
    ldr  x8, [x8, #0xc88]           // GOT: the game object pointer
    ldr  x8, [x8]
    ldrb w8, [x8, x9]
    cmp  w8, #0
    csel x1, x11, x10, eq
    b    REFRESH_SET

one_on:   .asciz "One Car: ON"
one_off:  .asciz "One Car: OFF"
rnd_on:   .asciz "Random Opp: ON"
rnd_off:  .asciz "Random Opp: OFF"
    .balign 4
