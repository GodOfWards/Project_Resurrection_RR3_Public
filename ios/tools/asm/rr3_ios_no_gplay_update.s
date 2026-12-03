// New code for ios/tools/rr3_ios_no_gplay.py v1.2, part `update` (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5).
// The iOS twin of tools/asm/rr3_no_gplay_update.s (Android rr3_no_gplay.py
// v5 part `update`, issue #743, "Check for updates").
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// The green Google Play Sign in button on Settings (widget 0x186dc
// BTN_GOOGLE_PLUS_LOG_IN, screen member +0x2d8; hidden on iOS because the
// "Google Play enabled" test 0x1001106dc is `mov w0,#0; ret`) reads
// "CHECK FOR UPDATES" (label 0x186dd) and its tap opens update-link's URL
// (rr3_ios_update_link.py v1.0's routine 0x102b52000: a std::string over
// the URL, then cc::LaunchExternalBrowser 0x10170a87c).
//
// Placed at 0x102b50630 (slot 0x102b50630..0x102b50800, after gearbox's
// 0x102b50480..0x102b50624; 0x102b50624..0x102b50630 stays zero).
//
// Hooks (the tool writes them; old words read from the i00 file):
//   0x10080727c  `str x0, [x19, #0x2d8]` (Settings setup 0x1008070e4, the
//                Sign in button found by FindChild just before)
//                -> `bl set_hook`. x19 = the screen; x0..x17 already
//                clobbered by the FindChild `blr`; 0x100807280 reloads x8.
//   0x1008086e0  `mov w8, #0x86dc` (first word of the click case reached
//                from 0x100808494 `b.gt` for ids 0x186dc..0x529416d6: Sign
//                in 0x186dc / Sign out 0x51d22ef7 -> exit 0x100808bac,
//                else on to 0x1008086fc) -> `b tap`, which does the same
//                compares and calls update-link's routine for Sign in.
//
// iOS addresses used (every one read in the i00 file):
//   UPDATE    0x102b52000  rr3_ios_update_link.py's routine (plain
//                          function: keeps x19..x29 and sp)
//   EXIT      0x100808bac  the click handler's exit (stack guard, epilogue)
//   NEXT      0x1008086fc  the click case after Sign in / Sign out
//   TI_COMP   0x102bbf3b0  typeinfo 12GuiComponent
//   TI_LABEL  0x102bc33a8  typeinfo 8GuiLabel
//   DYNCAST   0x102271004  stub ___dynamic_cast
//   ASSIGN    0x102270998  stub std::string::assign(char const*)
//   SETTEXT   0x100522cc0  GuiLabel SetText(label, std::string *, format
//                          bytes label+0x220..0x222)
//   DELETE    0x102270f08  stub operator delete
// relabel is the code of rr3_ios_prr_login_v3.s (copied, so neither tool
// needs the other).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_no_gplay_update.s -o u.o
//   ld.lld --no-relax -Ttext=0x102b50630 --defsym=UPDATE=0x102b52000 \
//     --defsym=EXIT=0x100808bac --defsym=NEXT=0x1008086fc \
//     --defsym=TI_COMP=0x102bbf3b0 --defsym=TI_LABEL=0x102bc33a8 \
//     --defsym=DYNCAST=0x102271004 --defsym=ASSIGN=0x102270998 \
//     --defsym=SETTEXT=0x100522cc0 --defsym=DELETE=0x102270f08 \
//     -e set_hook -o u.elf u.o
//   llvm-objcopy -O binary --only-section=.text u.elf u.bin
// x18 is never written.

    .text
// bl from 0x10080727c (x0 = Sign in button or NULL, x19 = screen).
    .globl set_hook
set_hook:
    str  x0, [x19, #0x2d8]          // replaced instruction
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    mov  x0, x19
    movz w1, #0x86dd
    movk w1, #0x1, lsl #16          // label 0x186dd
    adr  x2, label_text
    bl   relabel
    ldp  x29, x30, [sp], #0x10
    ret

// b from 0x1008086e0 (w21 = the clicked widget's id, in the handler's frame).
tap:
    movz w8, #0x86dc
    movk w8, #0x1, lsl #16          // Sign in 0x186dc
    cmp  w21, w8
    b.eq 1f
    movz w8, #0x2ef7
    movk w8, #0x51d2, lsl #16       // Sign out 0x51d22ef7: nothing, as before
    cmp  w21, w8
    b.eq 2f
    b    NEXT
1:  bl   UPDATE
2:  b    EXIT

// relabel(screen x0, label id w1, C text x2): FindChild, cast to
// GuiLabel, SetText; frees the string if SetText left it to us.
relabel:
    stp  x29, x30, [sp, #-0x40]!
    mov  x29, sp
    str  x2, [sp, #0x10]
    ldr  x8, [x0]
    ldr  x8, [x8, #0x28]            // FindChild(screen, id, 0, 0)
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    cbz  x0, 9f
    adrp x1, TI_COMP
    add  x1, x1, :lo12:TI_COMP
    adrp x2, TI_LABEL
    add  x2, x2, :lo12:TI_LABEL
    mov  x3, xzr
    bl   DYNCAST
    cbz  x0, 9f                     // not a GuiLabel
    str  x0, [sp, #0x18]
    stp  xzr, xzr, [sp, #0x20]      // empty std::string at sp+0x20
    str  xzr, [sp, #0x30]
    add  x0, sp, #0x20
    ldr  x1, [sp, #0x10]
    bl   ASSIGN
    ldr  x0, [sp, #0x18]
    ldrh w9, [x0, #0x220]           // the label's own format bytes
    ldrb w8, [x0, #0x222]
    orr  x2, x9, x8, lsl #16
    add  x1, sp, #0x20
    bl   SETTEXT
    ldrb w8, [sp, #0x37]            // string +0x17: bit 7 = long, still ours
    tbz  w8, #7, 9f
    ldr  x0, [sp, #0x20]
    bl   DELETE
9:  ldp  x29, x30, [sp], #0x40
    ret

label_text:
    .asciz "CHECK FOR UPDATES"
    .balign 4
