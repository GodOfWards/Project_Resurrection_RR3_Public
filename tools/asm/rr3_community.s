// New code for tools/rr3_community.py v1 and v2 (libRealRacing3.so v14.0.1 arm64,
// develified build), issue #145. Part of Project Resurrection's work on
// Real Racing 3. Not affiliated with, endorsed or supported by Electronic
// Arts.
//
// Everything is written in place, in code of the Community click handler
// (0xd6d2a4) that the new cases no longer reach. No code cave.
//
// Link cases: each keeps its own connection check (`mov w0, #1;
// bl 0xcd906c; tbz w0, #0, exit`) and then, instead of the server variable
// with EA's default, opens our fixed URL in the phone's browser:
//   x29-0x90 = libc++ long std::string {cap | 1, size, data} over the URL
//   bl OPEN_EXT (0x1cbc61c, url only; it copies the string), b EXIT.
// The handler's exit (0xd6d934) reads nothing from x29-0x90.
//
// Setup (0xd6ddac): `bl com_hook` replaces `bl HIDE_DOT` at 0xd6de34 (the
// call that hides the support ticket dot; x0, w1 its arguments, x19 the
// screen). com_hook makes that call, sets four labels and hides the EA Help
// logo and the Invite Facebook Friends button (its label is its child).
//
// v2 (#145/#126, Tom 2026-11-09): Invite Facebook Friends comes back as
// "Party Play": its case opens PartyPlayLocalScreen (section .pp) and
// com_hook relabels it instead of hiding it. Build v2 with --defsym=V2=1
// on the llvm-mc line; without it, the build gives v1.
//
// Build (prints nothing; rr3_community.py embeds the words):
//   llvm-mc -triple=aarch64 -filetype=obj [--defsym=V2=1] rr3_community.s -o c.o
//   ld.lld -T rr3_community.ld --defsym=OPEN_EXT=0x1cbc61c \
//     --defsym=EXIT=0xd6d934 --defsym=HIDE_DOT=0x106aa4c \
//     --defsym=FIND_HIDE=0x10bd5f0 --defsym=DYNCAST=0x1e17c80 \
//     --defsym=TI_GOT=0x1f6d000 --defsym=ASSIGN=0x15da06c \
//     --defsym=SETTEXT=0x10d5f38 --defsym=DELETE=0x1e17b50 \
//     --defsym=OPEN_SCREEN=0x14a7f90 --defsym=PP_NAME=0x404c10 -o c.elf c.o
// with rr3_community.ld:
//   SECTIONS { .fb 0xd6d350 : { *(.fb) } .web 0xd6d44c : { *(.web) }
//     .pp 0xd6d510 : { *(.pp) }
//     .tw 0xd6d578 : { *(.tw) } .yt 0xd6d644 : { *(.yt) }
//     .sup 0xd6d710 : { *(.sup) } .dc 0xd6d748 : { *(.dc) }
//     .supdata 0xd6d960 : { *(.supdata) } .hook 0xd6db3c : { *(.hook) } }
// (sections in address order, or ld.lld refuses the layout)
// The tool's `asm` test rebuilds it and compares.

// open(url, len): the eight words every link case runs after its check.
    .macro OPEN url, end
    adr  x9, \url
    mov  x8, #((\end - \url + 16) & ~15) | 1
    mov  x10, #(\end - \url - 1)
    stp  x8, x10, [x29, #-0x90]
    stur x9, [x29, #-0x80]
    sub  x0, x29, #0x90
    bl   OPEN_EXT
    b    EXIT
    .endm

// Like us on Facebook (0x4e3a), case 0xd6d344 -> Facebook group
    .section .fb, "ax"
    OPEN fb_url, fb_end
fb_url: .asciz "https://www.facebook.com/share/g/1KJpECnfwj/"
fb_end:
    .balign 4

// Visit the R3 Website (0x5fd172f0), case 0xd6d440 -> PRR website
    .section .web, "ax"
    OPEN web_url, web_end
web_url: .asciz "https://site.example.org/"
web_end:
    .balign 4

// Follow us on Twitter (0x4e43), case 0xd6d56c -> X account
    .section .tw, "ax"
    OPEN tw_url, tw_end
tw_url: .asciz "https://x.com/RR3PR3official"
tw_end:
    .balign 4

// Subscribe to our YouTube channel (0x4e45), case 0xd6d638 -> our channel
    .section .yt, "ax"
    OPEN yt_url, yt_end
yt_url: .asciz "https://www.youtube.com/@ProjectRessurection-3"
yt_end:
    .balign 4

// Get Support (0x5254d3ea), case 0xd6d704 -> Real Racing 3 subreddit.
// The case's own words end at 0xd6d738 (`b EXIT`, kept), so its URL sits in
// the EA Help code it used to branch to (0xd6d960, now unreached).
    .section .sup, "ax"
    OPEN rd_url, rd_end

    .section .supdata, "a"
rd_url: .asciz "https://www.reddit.com/r/RealRacing3/"
rd_end:
    .balign 4

// Follow us on Instagram (0x5fd172e8), case 0xd6d73c -> Discord server
    .section .dc, "ax"
    OPEN dc_url, dc_end
dc_url: .asciz "https://discord.gg/project-resurrection-official-server-1482888689854971997"
dc_end:
    .balign 4

// Setup hook and its helpers, in Get Support's old EA Help code
// (0xd6db3c..0xd6dcec, reached only from 0xd6d960..0xd6da98).
    .section .hook, "ax"
    .globl com_hook
com_hook:
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    bl   HIDE_DOT                   // replaced call
    mov  x0, x19
    mov  w1, #0x4e32                // Like us on Facebook
    adr  x2, t_fb
    bl   relabel
    mov  x0, x19
    mov  w1, #0x4e34                // Get Support
    adr  x2, t_rd
    bl   relabel
    mov  x0, x19
    movz w1, #0x7249                // Follow us on Instagram 0x5fd17249
    movk w1, #0x5fd1, lsl #16
    adr  x2, t_dc
    bl   relabel
    mov  x0, x19
    movz w1, #0x724c                // Visit the R3 Website 0x5fd1724c
    movk w1, #0x5fd1, lsl #16
    adr  x2, t_web
    bl   relabel
    mov  x0, x19
    mov  w1, #0x4e40                // EA Help logo (above Get Support)
    bl   hide
    .ifdef V2
    mov  x0, x19
    mov  w1, #0x4e3e                // Invite Facebook Friends' label
    adr  x2, t_pp
    bl   relabel
    .else
    mov  x0, x19
    mov  w1, #0x4e3d                // Invite Facebook Friends button
    bl   hide
    .endif
    ldp  x29, x30, [sp], #0x10
    ret

// relabel(screen x0, label id w1, C text x2): find the child (screen
// vtable +0x28), cast to GuiLabel, SetText. Same code as
// rr3_prr_login.py v2 `relabel` (from rr3_username.py v4).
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

// hide(screen x0, id w1): find the child and hide it.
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
    b    FIND_HIDE
1:  ret

// Labels are forceUppercase in the layout (CommunityScreen.gui).
t_fb:  .asciz "Join the Facebook community"
t_rd:  .asciz "Real Racing 3 on Reddit"
t_dc:  .asciz "Join our Discord"
t_web: .asciz "Visit the PRR website"
    .ifdef V2
t_pp:  .asciz "Party Play"
    .endif
    .balign 4

    .ifdef V2
// v2: Invite Facebook Friends (0x4e3d), case 0xd6d510 -> Party Play.
// The call the community Party_Play.apk makes from the main menu
// (0xf1d698): ScreenManager::OpenScreen(this->+0x158, "PartyPlayLocalScreen")
// (x19 = the Community screen in every case). No connection check: Party
// Play is local. The rest of the old case is no longer reached.
    .section .pp, "ax"
    ldr  x0, [x19, #0x158]
    adrp x1, PP_NAME
    add  x1, x1, :lo12:PP_NAME
    bl   OPEN_SCREEN
    b    EXIT
    .endif
