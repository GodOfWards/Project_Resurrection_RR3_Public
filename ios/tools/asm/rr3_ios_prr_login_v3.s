// New code for ios/tools/rr3_ios_prr_login.py prr-login v3 (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5).
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// iOS port of the Settings half of tools/asm/rr3_prr_login.s v2/v3
// (Android rr3_prr_login.py v3, issue #464): Settings > Facebook Logout
// (widget 0x186d4) opens the PRR website, logged in, in the in-game
// browser (v1's `login` at 0x102b50c00, ios/tools/asm/rr3_ios_prr_login.s,
// unchanged). Its label 0x186ba reads "PRR Friends / Login" and the
// Facebook logo on it (0x186bb) is hidden. Android v3 leaves Community >
// Get Support to rr3_community.py; so does this port (iOS never had v2).
// Android's open_sel / login_ext / com_hook are not ported: with no
// Community site they only ever take the in-game browser path.
//
// Placed right after v1's 516 bytes, at 0x102b50e04, inside prr-login's
// own slot 0x102b50c00..0x102b51000.
//
// Hooks (the tool writes them; old words read from the i00 file):
//   0x1008088a8  `ldr x0, [x19, #0x2d0]` (606a41f9), first instruction of
//                the Settings click case 0x186d4 (Facebook Logout; dispatch
//                0x1008084a8..0x1008084b4 `mov w8,#0x86d4; movk #1; cmp
//                w21,w8; b.eq 0x1008088a8`) -> `bl LOGIN` (bl 0x102b50c00)
//   0x1008088ac  `cbz x0, 0x1008088b4` (400000b4) -> `b 0x100808bac`, the
//                handler's exit (stack-guard check on [x29-0x28], epilogue,
//                ret; 17 branches go there, e.g. 0x1008085e0; the only branch into
//                0x1008088a8 is that dispatch, none into 0x1008088ac).
//                = Android 0x1515e98/0x1515e9c -> bl login; b 0x1516394.
//   0x10080725c  `str x0, [x19, #0x2c8]` (606601f9) in the Settings setup
//                0x1008070e4 (the Logout button, id w20+0x2c = 0x186d4,
//                found by FindChild just before) -> `bl set_hook`.
//                = Android 0x1514be0 `str x0, [x19, #0x2e8]`.
//
// iOS addresses used (every one read in the i00 file):
//   LOGIN     0x102b50c00  v1's code (takes nothing, keeps x19/x20/x29)
//   HIDE      0x100500c50  widget Hide(x0) (= Android 0x10bd5f0)
//   TI_COMP   0x102bbf3b0  typeinfo 12GuiComponent
//   TI_LABEL  0x102bc33a8  typeinfo 8GuiLabel
//   DYNCAST   0x102271004  stub ___dynamic_cast
//   ASSIGN    0x102270998  stub std::string::assign(char const*)
//   SETTEXT   0x100522cc0  GuiLabel SetText(label, std::string *, format
//                          bytes label+0x220..0x222)
//   DELETE    0x102270f08  stub operator delete
//   FindChild = screen vtable +0x28 (SettingsMenu: 0x1004ff888), called
//   (screen, id, 0, 0) as the setup does. relabel/hide are the code of
//   rr3_ios_username_v3.s `btn` (same calls, same checks).
// At 0x10080725c: x19 = the screen, x20 = 0x186a8 (read again at
// 0x100807268, kept: callee-saved), x30 saved by the setup's prologue
// (0x1008070e8), x0..x17 already clobbered by the FindChild `blr` just
// before; 0x100807260 reloads x8 itself.
//
// Build (prints the words the tool embeds after v1's 516 bytes):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_prr_login_v3.s -o v3.o
//   ld.lld --no-relax -Ttext=0x102b50e04 --defsym=HIDE=0x100500c50 \
//     --defsym=TI_COMP=0x102bbf3b0 --defsym=TI_LABEL=0x102bc33a8 \
//     --defsym=DYNCAST=0x102271004 --defsym=ASSIGN=0x102270998 \
//     --defsym=SETTEXT=0x100522cc0 --defsym=DELETE=0x102270f08 \
//     -e set_hook -o v3.elf v3.o
//   llvm-objcopy -O binary --only-section=.text v3.elf v3.bin
// x18 is never written.

    .text
// bl from 0x10080725c (x0 = Facebook Logout button or NULL, x19 = screen).
    .globl set_hook
set_hook:
    str  x0, [x19, #0x2c8]          // replaced instruction
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    mov  x0, x19
    movz w1, #0x86ba
    movk w1, #0x1, lsl #16          // label 0x186ba
    adr  x2, set_text
    bl   relabel
    mov  x0, x19
    movz w1, #0x86bb
    movk w1, #0x1, lsl #16          // Facebook logo 0x186bb
    bl   hide
    ldp  x29, x30, [sp], #0x10
    ret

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

// hide(screen x0, id w1): FindChild, then Hide it if found.
hide:
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    ldr  x8, [x0]
    ldr  x8, [x8, #0x28]
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    ldp  x29, x30, [sp], #0x10
    cbz  x0, 1f
    b    HIDE
1:  ret

set_text:
    .asciz "PRR Friends / Login"
    .balign 4
