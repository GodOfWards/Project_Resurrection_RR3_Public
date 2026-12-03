// New code for tools/rr3_omp.py part stock v2 (libRealRacing3.so v14.0.1
// arm64, develified build), issue #325 (v1: rr3_omp_stock.s, #227).
// - .text at 0x15844d4, the free end of the dead physics-state compare
//   (cave 0x1583704..0x15846a8, tables/lib-code-caves.csv). v2 owns
//   0x15844d4.. (see STOCK in rr3_omp.py); v1's slice 0x1584304..0x1584350
//   stays develified when v2 is written.
//
// The same hook as v1 (0x1311b84 bl -> here, 0x1311b88/0x1311b8c nop): races
// are stock (upgrade levels 0, default tuning) when
//   - an OMP match is in progress (OMP state [[GOT 0x1f6dac0]]+0x4cc in 3..8,
//     as v1), or
//   - a game mode is running (game = [[GOT 0x1f6d5d8]], [game+0x10d88] != 0;
//     the race-end code deletes the mode and stores 0 there, 0x10af2e4) and
//     the current event's stream is a competition LTS, sub type 2: WTT or
//     TTC (0xc4080c on [[[game+0x113a0]+0x130]+0x108]+0x10, the test the
//     penalty-mode code 0x1040cb8 uses).
// Menus and the garage build records with no game mode, so they keep the
// real upgrades. The car itself, the garage and the save are never written.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_stock_v2.s -o s.o
//   ld.lld -Ttext=0x15844d4 --defsym=UPGRADE_COPY=0x1551688 \
//     --defsym=UPGRADE_RESET=0x155354c --defsym=IS_COMPETITION=0xc4080c \
//     --defsym=GOT_PAGE=0x1f6d000 -e omp_stock -o s.elf s.o

    .text
// Called (bl) from 0x1311b84 in 0x1311b30. x0 = record+0x348 (dst),
// x1 = the car's upgrade set (src), x19 = record, x20 = pointer to the
// car state pointer; x19 and x20 are callee-saved (kept by 0x1551688 and
// 0xc4080c). x21 is set here in both paths (0x1311b8c set it in the original).
    .globl omp_stock
omp_stock:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   UPGRADE_COPY               // the replaced call
    adrp x8, GOT_PAGE
    ldr  x8, [x8, #0xac0]           // GOT: the OMP object pointer
    ldr  x8, [x8]
    cbz  x8, competition
    ldr  w9, [x8, #0x4cc]           // OMP state
    sub  w9, w9, #3
    cmp  w9, #5                     // 3..8: a match in progress
    b.ls stock
competition:
    adrp x8, GOT_PAGE
    ldr  x8, [x8, #0x5d8]           // GOT: the game object pointer
    ldr  x8, [x8]
    cbz  x8, real
    mov  w9, #0x0d88
    movk w9, #0x1, lsl #16
    ldr  x10, [x8, x9]              // game+0x10d88: current game mode
    cbz  x10, real
    mov  w9, #0x13a0
    movk w9, #0x1, lsl #16
    ldr  x10, [x8, x9]              // game+0x113a0: current event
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
    ldr  x8, [x20]                  // moved from 0x1311b88
    ldr  x21, [x8, #0x10]           // moved from 0x1311b8c
out:
    ldp  x29, x30, [sp], #16
    ret
