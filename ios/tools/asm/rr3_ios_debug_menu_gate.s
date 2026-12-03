// New code for part `menu` v2 of ios/tools/rr3_ios_debug_menu.py (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// the iOS port of tools/asm/rr3_debug_menu_gate.s (Android rr3_debug_menu.py
// menu v2, issue #635). Part of Project Resurrection's work on Real
// Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.
//
// - 156 bytes at 0x102b51c00 (cave 0x102b51c00..0x102b51d00, zero in i00).
// - Called (bl) from 0x10054146c in the corner-tap release handler
//   0x100541430 (= Android 0x10e8dbc), the one every corner tap of the main
//   menu and of the pause menu goes through. It replaces
//   `ldrb w8, [x0, #0x561]` (menu v1: `mov w8, #1`): w8 = 1 lets the tap
//   count (0x100541470 `cmp w8, #1 ; b.ne`), 0 skips it, so neither the
//   cheat screen nor the pause tweak panel opens. The handler saved x30 in
//   its prologue and keeps only x19 and w8 after this call. Leaf: no stack.
//
// Blocked (w8 = 0), as Android:
//   - an OMP match: OMP state [OMP]+0x4cc in 3..8 (OMP object pointer at
//     0x103250cf0, as rr3_ios_omp.py `stock`);
//   - a race running ([GAME]+0x10070 != 0; Android +0x10d88) and
//       - race mode [GAME]+0xff58 (Android +0x10c78) == 24 (online
//         multiplayer; Race Selector P2P too), or
//       - race mode == 18 (Time Trial) and the event [GAME]+0x10680
//         (Android +0x113a0) is not the Race Selector's (id 18130), or
//       - the event's stream [[event+0x130]+0x108] has type +0x30 == 7 (LTS:
//         WTT, TTC, community, Seasons rounds).
// Differences from Android: globals by adrp + ldr (no GOT); game offsets
// 0x10070 / 0xff58 / 0x10680 (race mode: 189 `mov wN, #0xff58` on iOS, 48
// followed by `cmp #0x18`; Android 0xc78: 207 / 54).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_debug_menu_gate.s -o g.o
//   ld.lld -Ttext=0x102b51c00 --defsym=OMP_PTR=0x103250cf0 \
//     --defsym=GAME_PTR=0x103251e60 -e menu_gate -o g.elf g.o

    .text
    .globl menu_gate
menu_gate:
    adrp x9, OMP_PTR
    ldr  x10, [x9, :lo12:OMP_PTR]   // the OMP object
    cbz  x10, race
    ldr  w11, [x10, #0x4cc]         // OMP state
    sub  w11, w11, #3
    cmp  w11, #5                    // 3..8: a match in progress
    b.ls blocked
race:
    adrp x9, GAME_PTR
    ldr  x10, [x9, :lo12:GAME_PTR]  // the game object
    cbz  x10, allowed
    mov  w11, #0x0070
    movk w11, #0x1, lsl #16
    ldr  x12, [x10, x11]            // game+0x10070: current game mode
    cbz  x12, allowed               // no race running
    mov  w11, #0xff58
    ldr  w12, [x10, x11]            // game+0xff58: race mode number
    cmp  w12, #24                   // online multiplayer
    b.eq blocked
    mov  w11, #0x0680
    movk w11, #0x1, lsl #16
    ldr  x13, [x10, x11]            // game+0x10680: current event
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
