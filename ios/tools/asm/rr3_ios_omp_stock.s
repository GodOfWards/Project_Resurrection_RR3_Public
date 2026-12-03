// New code for part `stock` of ios/tools/rr3_ios_omp.py (iOS RealRacing3
// v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5): the iOS port
// of tools/asm/rr3_omp_stock_v2.s (Android rr3_omp.py stock v2, issues
// #227, #325). Part of Project Resurrection's work on Real Racing 3.
// Not affiliated with, endorsed or supported by Electronic Arts.
//
// Races are stock (upgrade levels 0, default tuning) when
//   - an OMP match is in progress: OMP state [OMP]+0x4cc in 3..8 (OMP
//     object pointer at 0x103250cf0; same object layout as Android:
//     +0x1cc, +0x4c8, +0x6c0 match 0x10044e834 / 0x10045b064), or
//   - a game mode is running ([GAME]+0x10070 != 0; Android +0x10d88) and the
//     current event ([GAME]+0x10680; Android +0x113a0) has a stream
//     ([[event+0x130]+0x108]+0x10) that is a competition LTS, sub type 2
//     (0x1000eb7cc, = Android 0xc4080c): WTT or TTC.
// Menus and the garage build records with no game mode, so they keep the
// real upgrades. The car, the garage and the save are never written.
//
// Hook (the tool writes it): in the record fill 0x100ad01e8.. (= Android
// 0x1311b30), 0x100ad0230 `bl 0x1007830d0` (upgrade copy) -> `bl omp_stock`,
// 0x100ad0234 `ldr x8,[x20]` and 0x100ad0238 `ldr x21,[x8,#0x10]` -> nop.
// x0 = record+0x348 (dst), x1 = the car's upgrade set (src), x19 = record,
// x20 = pointer to the car state pointer; x19/x20 are callee-saved (kept by
// 0x1007830d0 and 0x1000eb7cc; 0x10078462c is a leaf using x8..x13).
//
// Differences from Android: globals reached by adrp + ldr (no GOT); game
// offsets 0x10070 / 0x10680 (the "Result Achieved" / "Event Name" twin,
// 0x1004a4340 vs Android 0x102790c, shows mode +0x10070 holds the same
// object as Android's +0x10d88).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_omp_stock.s -o s.o
//   ld.lld -Ttext=0x102341d00 --defsym=UPGRADE_COPY=0x1007830d0 \
//     --defsym=UPGRADE_RESET=0x10078462c --defsym=IS_COMPETITION=0x1000eb7cc \
//     --defsym=OMP_PTR=0x103250cf0 --defsym=GAME_PTR=0x103251e60 \
//     -e omp_stock -o s.elf s.o

    .text
    .globl omp_stock
omp_stock:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   UPGRADE_COPY               // the replaced call
    adrp x8, OMP_PTR
    ldr  x8, [x8, :lo12:OMP_PTR]    // the OMP object
    cbz  x8, competition
    ldr  w9, [x8, #0x4cc]           // OMP state
    sub  w9, w9, #3
    cmp  w9, #5                     // 3..8: a match in progress
    b.ls stock
competition:
    adrp x8, GAME_PTR
    ldr  x8, [x8, :lo12:GAME_PTR]   // the game object
    cbz  x8, real
    mov  w9, #0x0070
    movk w9, #0x1, lsl #16
    ldr  x10, [x8, x9]              // game+0x10070: current game mode
    cbz  x10, real
    mov  w9, #0x0680
    movk w9, #0x1, lsl #16
    ldr  x10, [x8, x9]              // game+0x10680: current event
    cbz  x10, real
    ldr  x10, [x10, #0x130]
    cbz  x10, real
    ldr  x10, [x10, #0x108]
    cbz  x10, real
    ldr  w0, [x10, #0x10]           // its stream id
    bl   IS_COMPETITION             // sub type 2 LTS: WTT or TTC
    tbz  w0, #0, real
stock:
    add  x0, x19, #0x348
    bl   UPGRADE_RESET              // the record's upgrade levels to 0
    mov  x21, xzr                   // no tuning: default tuning
    b    out
real:
    ldr  x8, [x20]                  // moved from 0x100ad0234
    ldr  x21, [x8, #0x10]           // moved from 0x100ad0238
out:
    ldp  x29, x30, [sp], #16
    ret
