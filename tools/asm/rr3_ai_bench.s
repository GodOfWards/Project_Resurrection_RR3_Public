// New code for tools/rr3_ai_bench.py v1 (`ai-bench@v1`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1435.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// EA's AiPerformanceMeasuringMode (analysis/ai-lap-bench.md) turned on for
// Race Selector races: every car AI at skill 100, lap times to
// files/doc/ai_bench_laptimes.csv, no car-to-car contact.
//
// .text at 0xfee444, right after omp-slipstream@v1 (0xfee430..0xfee444),
// in the free part of the dead benchmark filler 0xfedf4c..0xfeeb98
// (tables/lib-code-caves.csv; requires nothing).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ai_bench.s -o b.o
//   ld.lld -Ttext=0xfee444 --defsym=GETTER=0xfeb2b8 \
//     --defsym=DOC_DIR=0x12a57f0 --defsym=SNPRINTF=0x1e19830 \
//     --defsym=FOPEN=0x1e17ce0 --defsym=FLAG=0x1fa0530 \
//     --defsym=PAIRS_GO=0xb157e4 --defsym=PAIRS_SKIP=0xb158b0 \
//     -e bench_setup -o b.elf b.o

    .text

// 1. Reached with `bl` from 0xb0896c in game_DoSetupGameMode (0xb088fc),
//    in place of `bl 0xfeb2b8` (the mode's static) + `bl 0xfeb314` (read
//    its flag); 0xb08970 becomes nop and the develified `tbz w0, #0`
//    follows. x19 = the game. Answer (and store in the flag, which the
//    pair loop reads): the race mode [game+0x10c78] is not OMP (0x18) and
//    the current event [game+0x113a0] is 18130 (every Debug Race Selector
//    race, analysis/race-selector-tt.md). Uses x8..x10 (scratch at a bl).
    .globl bench_setup
bench_setup:
    stp     x29, x30, [sp, #-0x10]!
    mov     x29, sp
    bl      GETTER                  // x0 = 0x1fa0530 (static set up)
    mov     w9, #0
    mov     w8, #0xc78
    movk    w8, #1, lsl #16
    ldr     w8, [x19, x8]           // race mode number
    cmp     w8, #0x18               // online multiplayer: never
    b.eq    1f
    mov     w8, #0x13a0
    movk    w8, #1, lsl #16
    ldr     x8, [x19, x8]           // current event
    cbz     x8, 1f
    ldr     w8, [x8]                // its id
    mov     w10, #18130
    cmp     w8, w10
    cset    w9, eq
1:  strb    w9, [x0]
    mov     w0, w9
    ldp     x29, x30, [sp], #0x10
    ret

// 2. Reached with `bl` from the mode's four fopen calls (0xfec214,
//    0xfec398, 0xfec458, 0xfec894), x0 = "laptimes.csv" (or another
//    relative name), x1 = "a". Opens "<doc dir>ai_bench_<name>" instead
//    (doc dir getter 0x12a57f0 = ".../files/doc/", as settings@v5+ uses);
//    if that fails, "/dev/null", so the mode's fwrite never gets NULL.
    .globl bench_fopen
bench_fopen:
    stp     x29, x30, [sp, #-0x130]!
    mov     x29, sp
    stp     x0, x1, [sp, #0x10]
    bl      DOC_DIR
    mov     x3, x0
    ldr     x4, [sp, #0x10]
    add     x0, sp, #0x20           // path buffer, 256 bytes
    mov     x1, #0x100
    adr     x2, path_fmt
    bl      SNPRINTF
    add     x0, sp, #0x20
    ldr     x1, [sp, #0x18]
    bl      FOPEN
    cbnz    x0, 2f
    adr     x0, dev_null
    ldr     x1, [sp, #0x18]
    bl      FOPEN
2:  ldp     x29, x30, [sp], #0x130
    ret

// 3. Reached with `b` from 0xb157e0, the start of the car pair collision
//    loop in the physics step 0xb15684 (develified: mov x23, xzr). While
//    the flag is set (a bench race), the whole pair loop is skipped: no
//    car-to-car contact; walls are not in this loop. x8 is scratch there
//    (the loop reloads it).
    .globl bench_pairs
bench_pairs:
    adrp    x8, FLAG
    ldrb    w8, [x8, :lo12:FLAG]
    cbnz    w8, 3f
    mov     x23, xzr
    b       PAIRS_GO
3:  b       PAIRS_SKIP

path_fmt:
    .asciz  "%sai_bench_%s"
dev_null:
    .asciz  "/dev/null"
    .balign 4
