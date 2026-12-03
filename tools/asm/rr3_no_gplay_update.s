// New code for tools/rr3_no_gplay.py v5, part `update` (libRealRacing3.so
// v14.0.1 arm64, develified build), issue #743 ("Check for updates").
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// The green ex-Google Play Sign in button on Settings (widget 0x186dc,
// member +0x2f8) reads "CHECK FOR UPDATES". Its tap goes to update-link's
// routine 0xfed480 (opens https://site.example.org/update); this file only
// holds the relabel at setup. Research: analysis/check-updates-button.md.
//
// - .text at 0xfed700, the free end of the dead benchmark-table filler
//   (cave 0xfec9c4..0xfede6c, tables/lib-code-caves.csv, requires nothing),
//   after clear-time, update-link, omp-classpos, rrtv-link and debug-menu trim v10.
//
// Settings setup (0x1514a64): `bl set_hook` replaces `str x0, [x19, #0x2f8]`
// at 0x1514c00 (x0 = the Sign in button, x19 = the screen, x8 = [x19],
// which the next instructions still use). Then text on the button's label
// 0x186dd. relabel is rr3_prr_login.py's (as rr3_username.py v4 `btn`),
// copied so neither tool needs the other.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_no_gplay_update.s -o u.o
//   ld.lld -Ttext=0xfed700 --defsym=DYNCAST=0x1e17c80 \
//     --defsym=TI_GOT=0x1f6d000 --defsym=ASSIGN=0x15da06c \
//     --defsym=SETTEXT=0x10d5f38 --defsym=DELETE=0x1e17b50 \
//     -e set_hook -o u.elf u.o

    .text
    .globl set_hook
set_hook:
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    str  x0, [x19, #0x2f8]          // replaced instruction
    mov  x0, x19
    movz w1, #0x86dd
    movk w1, #0x1, lsl #16
    adr  x2, label_text
    bl   relabel
    ldr  x8, [x19]                  // as before the call
    ldp  x29, x30, [sp], #0x10
    ret

// relabel(screen x0, label id w1, C text x2): find the child (screen
// vtable +0x28), cast to GuiLabel, SetText with the label's own format.
relabel:
    stp  x29, x30, [sp, #-0x40]!
    mov  x29, sp
    str  x2, [sp, #0x10]
    ldr  x8, [x0]
    ldr  x8, [x8, #0x28]
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    cbz  x0, 9f
    adrp x2, TI_GOT
    ldr  x1, [x2, #0xc98]           // GuiComponent
    ldr  x2, [x2, #0xd48]           // GuiLabel
    mov  x3, xzr
    bl   DYNCAST
    cbz  x0, 9f
    str  x0, [sp, #0x18]
    stp  xzr, xzr, [sp, #0x20]      // empty std::string at sp+0x20
    str  xzr, [sp, #0x30]
    add  x0, sp, #0x20
    ldr  x1, [sp, #0x10]
    bl   ASSIGN
    ldr  x0, [sp, #0x18]
    ldrh w2, [x0, #0x240]           // the label's own format bytes
    ldrb w8, [x0, #0x242]
    bfi  w2, w8, #16, #8
    add  x1, sp, #0x20
    bl   SETTEXT                    // moves the string into the label,
    ldrb w8, [sp, #0x20]            // except when the text is unchanged
    tbz  w8, #0, 9f
    ldr  x0, [sp, #0x30]
    bl   DELETE
9:  ldp  x29, x30, [sp], #0x40
    ret

label_text:
    .asciz "CHECK FOR UPDATES"
    .balign 4
