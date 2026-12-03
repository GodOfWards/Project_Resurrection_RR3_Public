// New code for ios/tools/rr3_ios_community.py (iOS RealRacing3 v14.0.1,
// arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5), community v1 and v2.
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// iOS port of tools/asm/rr3_community.s (Android rr3_community.py v2,
// issue #145; v2 Party Play #126). Android writes it in place in EA Help
// code it no longer reaches; on iOS everything new is in the cave
// 0x102b52200..0x102b52540 (r-x __TEXT tail; until 2026-11-26 the slot ran to
// 0x102b52a00, its unused tail now the league ports), and each game site is one
// word.
//
// Community click handler 0x100223ad4 (CommunityScreen vtable 0x102b7e528
// slot +0x2b8; typeinfo 0x102b7e810 "N9FrontEnd215CommunityScreenE", base
// GuiScreen). x19 = the screen (0x100223b00), x29 = its frame. The same
// seven widget ids as Android, each case first runs the connection check
// `mov w0,#1; bl 0x1001452bc; cbz w0, EXIT` (= Android 0xcd906c). The link
// cases then build key + EA's default on the stack, call 0x1000ed010
// (ServerVariableService GetString, out = x29-0x80) and join at
// 0x100223f2c: `sub x0, x29, #0x80; bl 0x10170a87c` =
// cc::LaunchExternalBrowser(const std::string&) (the phone's browser,
// UIApplication openURL:; = Android 0x1cbc61c), then free x29-0x80, EXIT.
//
// Our stubs replace the first instruction after each check with `b stub`;
// a stub builds a libc++ long std::string {data, size, cap | 1<<63} over
// our URL at x29-0x80 (the handler's own out string, zeroed by the case),
// calls LaunchExternalBrowser itself (it only reads the data pointer and
// converts it to an NSString) and goes to EXIT, so the game's join (which
// would free the string) is never reached.
//
//   site         old (i00)                       case / button (id)
//   0x100223d60  bf7f38a9 stp xzr,xzr,[x29,#-0x80]  Like us on Facebook (0x4e3a)
//   0x100223cc0  bf7f38a9                         Visit the R3 Website (0x5fd172f0)
//   0x100223c00  bf7f38a9                         Follow us on Twitter (0x4e43)
//   0x100223e00  bf7f38a9                         Subscribe to our YouTube (0x4e45)
//   0x100223b78  888101d0 adrp x8, 0x103255000    Get Support (0x5254d3ea)
//   0x100223ea0  bf7f38a9                         Follow us on Instagram (0x5fd172e8)
//   0x100223f48  20008052 mov w0, #1  (v2 only)   Invite Facebook Friends (0x4e3d)
//   0x100224408  d34d0c94 bl 0x100537b54           Community setup 0x100224388
//
// EXIT 0x100224208: the handler's exit (stack guard [x29-0x28], epilogue,
// ret); 21 branches in the handler go there. No branch targets any
// replaced word (every b/b.cond/cbz/tbz/adr in __text was scanned).
//
// Setup: 0x100224388 (vtable slot +0x210) loads CommunityScreen.xml
// (0x10029e568), then `mov x0, sp` (= &this) ; `mov w1, #0x656a7c99` ;
// `bl 0x100537b54` (FindChild + Hide: the support ticket dot) = Android
// 0xd6de34 `bl 0x106aa4c`, same id. com_hook makes that call, then sets
// four labels and hides the EA Help logo; v1 hides Invite Facebook
// Friends, v2 relabels it "Party Play". x19 = the screen (0x100224398),
// x30 saved by the setup (0x100224390).
//
// v2 Party Play (Invite's case, from its first instruction, no connection
// check, as Android v2): ScreenManager::OpenScreen(this->+0x138,
// "PartyPlayLocalScreen"), OpenScreen 0x1007a5cb8, name 0x10257707b.
// Proof: 0x100207794 is the twin of Android 0xd51d7c (Party Play from the
// main menu): `ldr x0,[x0,#0x138]; adrp/add x1,"PartyPlayLocalScreen";
// bl 0x1007a5cb8; ... add x0,x8,#0x478; mov w1,#0x3c; mov w2,#1; b ...`
// (Android `ldr x0,[x0,#0x158]; ...; bl 0x14a7f90; ...; #0x478, #0x3c, #1`);
// 0x1007a5cb8 has the body of Android 0x14a7f90 (find screen, then
// strb wzr [x0,#0x244] / [x19,#0x470], [x19,#0x3b8] * 0x30). 10 of its 31
// callers pass a screen's +0x138.
//
// iOS addresses used (every one read in the i00 file):
//   EXT 0x10170a87c (cc::LaunchExternalBrowser), EXIT 0x100224208,
//   HIDE_DOT 0x100537b54, OPEN_SCREEN 0x1007a5cb8, PP_NAME 0x10257707b,
//   HIDE 0x100500c50, TI_COMP 0x102bbf3b0, TI_LABEL 0x102bc33a8,
//   DYNCAST 0x102271004, ASSIGN 0x102270998, SETTEXT 0x100522cc0,
//   DELETE 0x102270f08 (as rr3_ios_username_v3.s `btn`); FindChild =
//   screen vtable +0x28 (CommunityScreen: 0x1004ff888, as SettingsMenu).
//
// Build (v1 without, v2 with --defsym=V2=1 on the llvm-mc line):
//   llvm-mc -triple=aarch64 -filetype=obj [--defsym=V2=1] rr3_ios_community.s -o c.o
//   ld.lld --no-relax -Ttext=0x102b52200 --defsym=EXT=0x10170a87c \
//     --defsym=EXIT=0x100224208 --defsym=HIDE_DOT=0x100537b54 \
//     --defsym=OPEN_SCREEN=0x1007a5cb8 --defsym=PP_NAME=0x10257707b \
//     --defsym=HIDE=0x100500c50 --defsym=TI_COMP=0x102bbf3b0 \
//     --defsym=TI_LABEL=0x102bc33a8 --defsym=DYNCAST=0x102271004 \
//     --defsym=ASSIGN=0x102270998 --defsym=SETTEXT=0x100522cc0 \
//     --defsym=DELETE=0x102270f08 -e com_hook -o c.elf c.o
//   llvm-objcopy -O binary --only-section=.text c.elf c.bin
// The stub offsets are the same in v1 and v2 (v2's extra code is after
// v1's). x18 is never written.

    .macro LINK url, end
    adr  x9, \url
    mov  x10, #(\end - \url - 1)
    b    open
    .endm

    .text
// 0x102b52200: stubs, 12 bytes each, in this order (the tool's offsets)
    .globl fb
fb:  LINK fb_url, fb_end            // +0x00
web: LINK web_url, web_end          // +0x0c
tw:  LINK tw_url, tw_end            // +0x18
yt:  LINK yt_url, yt_end            // +0x24
sup: LINK rd_url, rd_end            // +0x30
dc:  LINK dc_url, dc_end            // +0x3c
pp:                                 // +0x48 (v2: Invite -> Party Play)
    .ifdef V2
    ldr  x0, [x19, #0x138]          // the screen manager
    adrp x1, PP_NAME
    add  x1, x1, :lo12:PP_NAME      // "PartyPlayLocalScreen"
    bl   OPEN_SCREEN
    b    EXIT
    .else
    b    EXIT                       // never reached in v1 (site not written)
    .endif

// x9 = URL, x10 = its length: long std::string at x29-0x80, open it in
// the phone's browser, leave through the handler's exit.
open:
    mov  x8, #0x80
    orr  x8, x8, #0x8000000000000000 // cap 0x80 | long flag (all URLs < 128)
    stp  x9, x10, [x29, #-0x80]
    stur x8, [x29, #-0x70]
    sub  x0, x29, #0x80
    bl   EXT
    b    EXIT

// bl from 0x100224408 (x0 = &this on the setup's stack, w1 = the ticket
// dot id; x19 = the screen).
    .globl com_hook
com_hook:
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    bl   HIDE_DOT                   // replaced call
    mov  x0, x19
    mov  w1, #0x4e32                // Like us on Facebook's label
    adr  x2, t_fb
    bl   relabel
    mov  x0, x19
    mov  w1, #0x4e34                // Get Support's label
    adr  x2, t_rd
    bl   relabel
    mov  x0, x19
    movz w1, #0x7249
    movk w1, #0x5fd1, lsl #16       // Follow us on Instagram's label 0x5fd17249
    adr  x2, t_dc
    bl   relabel
    mov  x0, x19
    movz w1, #0x724c
    movk w1, #0x5fd1, lsl #16       // Visit the R3 Website's label 0x5fd1724c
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

// relabel(screen x0, label id w1, C text x2): as rr3_ios_username_v3.s btn.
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

// URLs (Tom, 2026-11-09; the same as Android's)
fb_url:  .asciz "https://www.facebook.com/share/g/1KJpECnfwj/"
fb_end:
web_url: .asciz "https://site.example.org/"
web_end:
tw_url:  .asciz "https://x.com/RR3PR3official"
tw_end:
yt_url:  .asciz "https://www.youtube.com/@ProjectRessurection-3"
yt_end:
rd_url:  .asciz "https://www.reddit.com/r/RealRacing3/"
rd_end:
dc_url:  .asciz "https://discord.gg/project-resurrection-official-server-1482888689854971997"
dc_end:
// Labels (English in every language; the Android layout upper-cases them)
t_fb:  .asciz "Join the Facebook community"
t_rd:  .asciz "Real Racing 3 on Reddit"
t_dc:  .asciz "Join our Discord"
t_web: .asciz "Visit the PRR website"
    .ifdef V2
t_pp:  .asciz "Party Play"
    .endif
    .balign 4
