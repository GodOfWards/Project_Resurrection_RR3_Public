// New code for tools/rr3_omp_leaguecard.py v7 (`omp-leaguecard@v7`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1109 C-tab.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// A ROOMS tab next to ONLINE EVENT and LEADERBOARD on the OMP screen. A tap
// opens the PRR site's Rooms page in the game's in-game browser; the OMP
// screen stays on its tab (no third panel). The layout is our
// online_multiplayer/PRR_OMPTopBar (tools/rr3_omp_leaguecard_data.py v10).
//
// .prr_rooms at 0x1151a50: the free end of this tool's own v4 cave
// 0x11517a4..0x1152138 (an unreferenced SIMD float -> byte routine,
// tables/lib-code-caves.csv; requires nothing), right after rowtext.
//
// load_tab replaces `bl LOADER` at 0xa9a5c4 in the OMP details card's
//   constructor 0xa9a560. There x0 = x19 = the card (a GuiComponent; the
//   layout loads into it), x1 = EA's name (EA_TOPBAR, set at
//   0xa9a5a4/0xa9a5b4), x2 = the load's third argument (csel at
//   0xa9a5b0). load_tab loads our PRR_OMPTopBar into the card; when the
//   card still has no children (vector +0x138..+0x140, as load_card in
//   rr3_omp_leaguecard_load.s reads it: the file isn't on the phone), it
//   loads EA's OnlineMultiplayerTopBarButton.xml with the same x0 / x2.
//   w0 is the last load's result: the caller (0xa9a5c8) finds
//   CONTENT_FRAME only when it is true.
//
// rooms_tap replaces `b tap` at 0xa9b5c4 (v1-v6: the card's tap handler
//   0xa9b4dc, after its last id compare `cmp w8, w9` with
//   INVITE_FRIEND_BUTTON's id at 0xa9b5c0). State as `tap`'s: flags of that
//   compare, w8 = the tapped id, x0 = the tapped component, x19 = the card,
//   x30 the handler's (saved on entry). `tap`'s `b.ne` can't reach this
//   cave, so rooms_tap does `tap`'s work first:
//     equal (invite)         -> INVITE (0xa9b5c8), as develified;
//     ROOMS_ID (1700000030)  -> open_rooms, then TAP_EXIT (0xa9b83c, the
//                               handler's epilogue; x21 and the stack guard
//                               are untouched);
//     anything else          -> TAP_NAMES (0xfedc44, `tap`'s name checks:
//                               EA's 2018 buttons), with x0 unchanged.
//
// open_rooms: the one routine that opens the page, so it can be swapped for
//   another opener (prr-login's logged-in one) later. Two libc++ long
//   std::strings (cap | 1, size, data) on its stack over the URL slot and
//   the title, then BROWSER(&url, &title) (0x1cbcb14, the in-game browser
//   the debug menu's PRR Website uses; it copies both, as in
//   rr3_prr_login.s). Size = STRLEN(url). Saves and restores x29 / x30 only;
//   the callee keeps x19-x28.
//
// s_url is a 128-byte slot, zero here; the tool writes the URL into it
// (default https://site.example.org/rooms, --rooms-url at patch time; at
// most 127 characters, the rest stays zero).
//
// Build (the test compares these bytes with the tool's, URL slot zero):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_leaguecard_rooms.s -o r.o
//   ld.lld -Ttext=0x1151a50 --defsym=LOADER=0x106966c --defsym=EA_TOPBAR=0x40d5f1
//          --defsym=INVITE=0xa9b5c8 --defsym=TAP_EXIT=0xa9b83c --defsym=TAP_NAMES=0xfedc44
//          --defsym=STRLEN=0x1e17bf0 --defsym=BROWSER=0x1cbcb14 -e load_tab -o r.elf r.o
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
    ldp  x8, x9, [x19, #0x138]      // its children
    cmp  x8, x9
    b.ne 1f                         // loaded
    mov  x0, x19
    adrp x1, EA_TOPBAR
    add  x1, x1, :lo12:EA_TOPBAR    // EA's tab bar, as develified
    ldr  x2, [sp, #16]
    bl   LOADER
1:  ldp  x29, x30, [sp], #32
    ret

    .globl rooms_tap
rooms_tap:
    b.ne 1f                         // flags of 0xa9b5c0
    b    INVITE                     // today's invite button
1:  mov  w9, #(ROOMS_ID & 0xffff)
    movk w9, #(ROOMS_ID >> 16), lsl #16
    cmp  w8, w9
    b.ne 2f
    bl   open_rooms
    b    TAP_EXIT
2:  b    TAP_NAMES                  // EA's buttons by name, as v3-v6

    .globl open_rooms
open_rooms:
    sub  sp, sp, #0x40
    stp  x29, x30, [sp, #0x30]
    add  x29, sp, #0x30
    adr  x0, s_url
    bl   STRLEN
    mov  x8, #0x81                  // cap | 1 (the 128-byte slot)
    adr  x10, s_url
    stp  x8, x0, [sp]
    str  x10, [sp, #0x10]
    mov  x8, #0x11
    mov  x9, #(s_title_end - s_title)
    adr  x10, s_title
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
