// New code for ios/tools/rr3_ios_omp_leaguecard.py v1.1 (`omp-leaguecard@v7`),
// the iOS port of tools/asm/rr3_omp_leaguecard_rooms.s (Android v7,
// RealRacing3 14.0.1 iOS, i00), issue #1109 C-tab. Every site and how each
// twin was found: ios/docs/details/ios-patch-details.md section 73.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// A ROOMS tab next to ONLINE EVENT and LEADERBOARD on the OMP screen. A tap
// opens the PRR site's Rooms page in the game's own (internal) browser; the
// OMP screen stays on its tab. The layout is our
// online_multiplayer/PRR_OMPTopBar (tools/rr3_omp_leaguecard_data.py v10).
//
// At 0x101ae2e30: the free tail of this tool's own space A1 (padding in
// __text, zeros in i00; v6's code ends there; 0x101ae2ffc stays zero).
//
// load_tab replaces `bl LOADER` at 0x1001bca20 in the OMP details card's
//   constructor 0x1001bc9c0 (Android 0xa9a5c4 in 0xa9a560). There x0 = x19
//   = the card (a GuiComponent; the layout loads into it), x1 = EA's name
//   (EA_TOPBAR 0x102578e6d, online_multiplayer/OnlineMultiplayerTopBarButton.xml),
//   x2 = the load's third argument (csel at 0x1001bca14). load_tab loads
//   our PRR_OMPTopBar into the card; when the card still has no children
//   (vector +0x118..+0x120, Android +0x138; as load_card reads a
//   component), the file isn't on the phone and it loads EA's file with the
//   same x0 / x2. w0 is the last load's result: the caller (0x1001bca24,
//   cbz w0) finds CONTENT_FRAME only when it is true. LOADER keeps x19-x22.
//
// rooms_tap replaces `b tap` at 0x1001bd600 (v6; i00: `b.ne 0x1001bd910`
//   after the tap handler 0x1001bd4f0's last id compare with the invite
//   button 0x5c527279 at 0x1001bd5fc). State as v6's `tap`: flags of that
//   compare, w8 = the tapped id, x0 = the tapped component, x19 = the card,
//   x30 the handler's (saved on entry), sp and x29 the handler's:
//     equal (invite)         -> INVITE (0x1001bd604), as i00;
//     ROOMS_ID (1700000030)  -> open_rooms, then TAP_EXIT (0x1001bd910, the
//                               handler's exit: stack guard at x29-0x18,
//                               epilogue);
//     anything else          -> TAP_NAMES (0x101ae2c34, v6's name checks:
//                               EA's 2018 buttons), x0 unchanged.
//
// open_rooms: the one routine that opens the page (so a logged-in opener
//   can replace it later). Two iOS libc++ long std::strings
//   {data, size, cap | 1 << 63} on its stack: the URL slot (size counted
//   here) at sp, the title "ROOMS" at sp+0x18; then
//   BROWSER(&url, &title), cc::LaunchInternalBrowser 0x10170a980 (the call
//   prr-login's PRR Website entry makes; it copies both). Saves and
//   restores x29 / x30 only; x8-x11 scratch.
//
// s_url is a 128-byte slot, zero here; the tool writes the URL into it
// (default https://site.example.org/rooms, --rooms-url at patch time; at
// most 127 characters, the rest stays zero).
//
// Build (the test compares these bytes with the tool's, URL slot zero):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_omp_leaguecard_rooms.s -o r.o
//   ld.lld -Ttext=0x101ae2e30 --defsym=LOADER=0x100536ff0 \
//     --defsym=EA_TOPBAR=0x102578e6d --defsym=INVITE=0x1001bd604 \
//     --defsym=TAP_EXIT=0x1001bd910 --defsym=TAP_NAMES=0x101ae2c34 \
//     --defsym=BROWSER=0x10170a980 -e load_tab -o r.elf r.o
//   llvm-objcopy -O binary --only-section=.text r.elf rooms.bin

    .equ ROOMS_ID, 1700000030       // 0x6553f11e, PRR_ROOMS_BTN in PRR_OMPTopBar

    .text
    .globl load_tab
load_tab:
    stp  x29, x30, [sp, #-32]!
    mov  x29, sp
    str  x2, [sp, #16]
    adr  x1, s_topbar
    bl   LOADER                     // ours, into x0 = x19 = the card
    ldp  x8, x9, [x19, #0x118]      // its children
    cmp  x8, x9
    b.ne 1f                         // loaded
    mov  x0, x19
    adrp x1, EA_TOPBAR
    add  x1, x1, :lo12:EA_TOPBAR    // EA's tab bar, as i00
    ldr  x2, [sp, #16]
    bl   LOADER
1:  ldp  x29, x30, [sp], #32
    ret

    .globl rooms_tap
rooms_tap:
    b.ne 1f                         // flags of 0x1001bd5fc
    b    INVITE                     // today's invite button (b.eq can't reach)
1:  mov  w9, #(ROOMS_ID & 0xffff)
    movk w9, #(ROOMS_ID >> 16), lsl #16
    cmp  w8, w9
    b.ne TAP_NAMES                  // EA's buttons by name, as v6
    bl   open_rooms
    b    TAP_EXIT

    .globl open_rooms
open_rooms:
    sub  sp, sp, #0x40
    stp  x29, x30, [sp, #0x30]
    add  x29, sp, #0x30
    adr  x8, s_url
    mov  x9, x8
1:  ldrb w10, [x9], #1
    cbnz w10, 1b
    sub  x9, x9, x8
    sub  x9, x9, #1                 // strlen(url)
    mov  x10, #0x80
    orr  x10, x10, #0x8000000000000000   // long: cap | 1 << 63 (the 128-byte slot)
    stp  x8, x9, [sp]
    str  x10, [sp, #0x10]
    adr  x8, s_title
    mov  x9, #(s_title_end - s_title)
    mov  x10, #0x10
    orr  x10, x10, #0x8000000000000000
    stp  x8, x9, [sp, #0x18]
    str  x10, [sp, #0x28]
    mov  x0, sp                     // &url
    add  x1, sp, #0x18              // &title
    bl   BROWSER
    ldp  x29, x30, [sp, #0x30]
    add  sp, sp, #0x40
    ret

s_topbar:
    .asciz "online_multiplayer/PRR_OMPTopBar.xml"
s_title:
    .ascii "ROOMS"
s_title_end:
    .byte 0
    .balign 8
    .globl s_url
s_url:
    .space 128
