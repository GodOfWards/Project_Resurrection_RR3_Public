// New code for tools/rr3_debug_menu.py part `menu` v3 (libRealRacing3.so
// v14.0.1 arm64, develified build), issues #635 and #1498. Part of Project
// Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
// supported by Electronic Arts.
//
// v3 = v2's menu_gate (tools/asm/rr3_debug_menu_gate.s) plus two entries
// for the ImGui debug overlay, in the same 41 words (this tool's slice
// 0xfecb10..0xfecbb4 of the dead benchmark-table function, cave
// 0xfec9c4..0xfede6c; selector-p2p@v3 starts at 0xfecbb4). The gate itself
// reads the same fields as v2; it is 5 words shorter because it adds
// 0x10000 to the game pointer once instead of building each offset with
// mov/movk.
//
// - menu_gate (0xfecb10): unchanged contract. Called (bl) from 0x10e8dfc in
//   the GuiCheatProtector release handler: w8 = 1 lets a corner tap count,
//   0 skips it. Clobbers x9..x15 and w8 only; leaf, no stack.
// - imgui_orr (0xfecba0): called (bl) in place of `orr w8, w8, w9` at
//   0x10fa0bc (ImGui main menu bar, 0x10fa070) and 0x10fa584 (per-window
//   begin, 0x10fa53c). On entry w8 = the second draw flag (byte 0x1fa2ba8,
//   bit 0) and w9 = the ImGui switch (byte 0x1fa2ba9). Returns w8 = their
//   OR when menu_gate allows, else 0, so neither the menu bar nor any window
//   draws in a gated race.
// - imgui_ldrb (0xfecba8): called (bl) in place of `ldrb w8, [x8]` at
//   0xcd5ee8 (touch input handler 0xcd5e6c, x8 = &switch byte). Returns
//   w8 = the switch byte when menu_gate allows, else 0, so in a gated race
//   the game takes the touches (the handler drops them while ImGui is on).
// The three callers saved x30 in their prologues and keep nothing in
// x9..x15 across these sites; x0, x1, s0, s1 (window id, flags, size of the
// window begin) are not touched.
//
// Blocked (menu_gate w8 = 0): as v2
//   - an OMP match: OMP state [[GOT 0x1f6dac0]]+0x4cc in 3..8;
//   - a race running (game = [[GOT 0x1f6d5d8]], game mode [game+0x10d88]
//     != 0) and
//       - race mode [game+0x10c78] == 24 (online multiplayer; Race Selector
//         P2P too), or
//       - race mode == 18 (Time Trial) and the event [game+0x113a0] is not
//         the Race Selector's (event id [event+0] != 18130), or
//       - the event's stream [[event+0x130]+0x108] has type +0x30 == 7
//         (LTS: WTT, TTC, community LTS, championship / Seasons rounds).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_debug_menu_gate_v3.s -o g.o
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
    add  x10, x10, #0x10, lsl #12   // game + 0x10000
    ldr  x12, [x10, #0xd88]         // game+0x10d88: current game mode
    cbz  x12, allowed               // no race running
    ldr  w12, [x10, #0xc78]         // game+0x10c78: race mode number
    cmp  w12, #24                   // online multiplayer
    b.eq blocked
    ldr  x13, [x10, #0x13a0]        // game+0x113a0: current event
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

    .globl imgui_orr
imgui_orr:
    orr  w8, w8, w9                 // the replaced instruction
    b    imgui_test
    .globl imgui_ldrb
imgui_ldrb:
    ldrb w8, [x8]                   // the replaced instruction
imgui_test:
    cbnz w8, menu_gate              // ImGui on: on only where the menu is allowed
    ret                             // off: w8 = 0 as before
