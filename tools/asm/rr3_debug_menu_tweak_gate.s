// New code for tools/rr3_debug_menu.py part `menu` v4 (libRealRacing3.so
// v14.0.1 arm64, develified build), issue #1498. Part of Project
// Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
// supported by Electronic Arts.
//
// - .text at 0xfeea40, 4 words in the free part of cave 0xfedf4c..0xfeeb98
//   (tables/lib-code-caves.csv; no `requires`).
// - Called (bl) from 0x13bd298 in the Tweakables toggle 0x13bd268, in place
//   of `ldr w8, [x0, #0x1c0]` (x0 = game). The toggle creates the Tweakables
//   menu only when the next two instructions see w8 == 1 (game state 1: in
//   a race). Its callers: the pause panel's Toggle Tweakables (blocked in
//   gated races by menu v2) and the hardware-keyboard debug keys 0x109c72c
//   (0x109d3d8, 0x109d410; no cheats check). Opening the menu attaches a
//   DebugCarPerformance to the player's car (0x14e4574).
// - Returns w8 = the game state when it isn't 1, else menu_gate's answer
//   (tools/asm/rr3_debug_menu_gate_v3.s, 0xfecb10): 1 where the debug menu
//   is allowed, 0 in OMP, online, LTS and Time Trial races (Race Selector's
//   excepted). So the Tweakables menu is never created in a gated race.
//   Closing one (the toggle's first branch) is unchanged.
// - The toggle saved x30 in its prologue; after the call it uses w8, x19
//   (game+0x1800) and x20 only, so x9..x15 (menu_gate's) are free.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_debug_menu_tweak_gate.s -o t.o
//   ld.lld -Ttext=0xfeea40 --defsym=menu_gate=0xfecb10 -e tweak_gate -o t.elf t.o

    .text
    .globl tweak_gate
tweak_gate:
    ldr  w8, [x0, #0x1c0]           // the replaced instruction: game state
    cmp  w8, #1                     // in a race?
    b.eq menu_gate                  // yes: w8 = 1 allowed, 0 blocked
    ret                             // no: w8 unchanged (not 1, no menu)
