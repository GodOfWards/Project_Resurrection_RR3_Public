// New code for part `modes` of ios/tools/rr3_ios_debug_menu.py (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// the iOS port of the cfg clamp of Android rr3_debug_menu.py part `modes`
// (issue #40). Part of Project Resurrection's work on Real Racing 3.
// Not affiliated with, endorsed or supported by Electronic Arts.
//
// The DebugRaceSelect.2.cfg loader 0x100a5fa60 (= Android 0x9f4c..; the
// only reference to "/DebugRaceSelect.2.cfg") ends with `bl _fclose` at
// 0x100a5fc78; the tool makes it `bl cfg_clamp`. x19 = the cfg, x0 = the
// open file (kept for fclose); x8..x17 are free. A saved mode index >= 29
// (unsigned; the table now has 29 rows) becomes 0, then fclose as before.
//
// Build:
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_debug_menu_modes.s -o m.o
//   ld.lld -Ttext=0x102341e20 --defsym=FCLOSE=0x102271778 -e cfg_clamp -o m.elf m.o

    .text
    .globl cfg_clamp
cfg_clamp:
    ldr  w8, [x19, #0xc]                // the saved mode index
    cmp  w8, #29
    csel w8, wzr, w8, hs                // out of range (or negative): 0
    str  w8, [x19, #0xc]
    b    FCLOSE                         // the replaced call (returns to the loader)
