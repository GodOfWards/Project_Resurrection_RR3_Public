// New code for tools/rr3_debug_menu.py part `menu` v2 (libRealRacing3.so
// v14.0.1 arm64, develified build), issue #635. Part of Project
// Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
// supported by Electronic Arts.
//
// - .text at 0xfecb10, this tool's slice 0xfecb10..0xfecb90 of the dead
//   benchmark-table function (cave 0xfec9c4..0xfede6c,
//   tables/lib-code-caves.csv); `settings` v5's pin_saved ends at 0xfecb10.
// - Called (bl) from 0x10e8dfc in the GuiCheatProtector release handler
//   (0x10e8dbc), the one every corner tap of the main menu and of the pause
//   menu goes through. It replaces `ldrb w8, [x0, #0x561]` (menu v1:
//   `mov w8, #1`): w8 = 1 lets the tap count, 0 makes the handler skip it
//   (0x10e8e00 `cbz w8`), so neither the cheat screen nor the pause tweak
//   panel opens. The handler saved x30 in its prologue; it keeps only x19
//   and w8 after this call, so x9..x15 are free. Leaf: no stack.
//
// Blocked (w8 = 0):
//   - an OMP match: OMP state [[GOT 0x1f6dac0]]+0x4cc in 3..8 (as
//     rr3_omp.py `stock`);
//   - a race running (game = [[GOT 0x1f6d5d8]], game mode [game+0x10d88]
//     != 0; the race end stores 0 there) and
//       - race mode [game+0x10c78] == 24 (online multiplayer; Race Selector
//         P2P too), or
//       - race mode == 18 (Time Trial; every TT uploads its result and
//         ghost) and the event [game+0x113a0] is not the Race Selector's
//         (event id [event+0] != 18130), or
//       - the event's stream [[event+0x130]+0x108] has type +0x30 == 7
//         (LTS: WTT, TTC, plain and community LTS, championship / Seasons
//         rounds; the TT finish tests the same at 0x1044b28).
// Everything else (menus, career races, Race Selector races) is allowed.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_debug_menu_gate.s -o g.o
//   ld.lld -Ttext=0xfecb10 --defsym=GOT_PAGE=0x1f6d000 -e menu_gate -o g.elf g.o

    .text
    .globl menu_gate
menu_gate:
    adrp x9, GOT_PAGE
    ldr  x10, [x9, #0xac0]          // GOT: the OMP object pointer
    ldr  x10, [x10]
    cbz  x10, race
    ldr  w11, [x10, #0x4cc]         // OMP state
    sub  w11, w11, #3
    cmp  w11, #5                    // 3..8: a match in progress
    b.ls blocked
race:
    ldr  x10, [x9, #0x5d8]          // GOT: the game object pointer
    ldr  x10, [x10]
    cbz  x10, allowed
    mov  w11, #0x0d88
    movk w11, #0x1, lsl #16
    ldr  x12, [x10, x11]            // game+0x10d88: current game mode
    cbz  x12, allowed               // no race running
    mov  w11, #0x0c78
    movk w11, #0x1, lsl #16
    ldr  w12, [x10, x11]            // game+0x10c78: race mode number
    cmp  w12, #24                   // online multiplayer
    b.eq blocked
    mov  w11, #0x13a0
    movk w11, #0x1, lsl #16
    ldr  x13, [x10, x11]            // game+0x113a0: current event
    cbz  x13, allowed
    cmp  w12, #18                   // Time Trial
    b.ne stream
    ldr  w14, [x13]                 // event id
    mov  w15, #18130                // the Race Selector's event
    cmp  w14, w15
    b.ne blocked
stream:
    ldr  x13, [x13, #0x130]
    cbz  x13, allowed
    ldr  x13, [x13, #0x108]         // the event's stream
    cbz  x13, allowed
    ldr  w14, [x13, #0x30]          // stream type
    cmp  w14, #7                    // LTS
    b.eq blocked
allowed:
    mov  w8, #1
    ret
blocked:
    mov  w8, wzr
    ret
