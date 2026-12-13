// New code for tools/rr3_ai_bench.py (`ai-bench@v1`..`v6`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1435.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// One source for the six versions, chosen with the symbol V:
//   v1: parts 1-3 (EA's AiPerformanceMeasuringMode on for Race Selector
//       races, files/doc/ for its CSV files, no car-to-car contact);
//   v2: v1 + part 4 (bench_start, EA's mode's race start);
//   v3: EA's mode is no longer built (bench_setup answers 0, the race is
//       the game's own StandardRaceMode); parts 1-3 + part 5 (stub_stock,
//       stock stats for every car) + part 6 (bench_lap, one CSV line per
//       lap). analysis/ai-lap-bench.md sections 6 and 7;
//   v4: v3 + part 7 (stub_a .. stub_d: the AI ignores other cars and no
//       car gets a drafting boost while the flag is set). Sections 9, 11;
//   v5: v4 + part 8 (pool_desc: AI cars from files/doc/ai_bench_pool.txt)
//       and part 6 logs each car's own id (#1473,
//       analysis/race-selector-car-pool.md);
//   v6: v5 + part 9 (bop_entry: per-car BoP from files/doc/ai_bench_bop.txt
//       at the entry of Car::setPerformance; #1491 step 1,
//       analysis/omp-bop.md).
//
// .text at 0xfee444, right after omp-slipstream@v1 (0xfee430..0xfee444);
// v1 is 0xfee444..0xfee514; v2 adds bench_start up to 0xfee550; v3 puts
// its parts 5-6 at 0xfee514 instead (up to 0xfee638); v4 adds part 7
// at 0xfee638..0xfee694; v5 changes 15 words in part 6 (same length) and
// adds part 8 at 0xfee694..0xfee81c; v6 adds part 9 at
// 0xfee81c..0xfeea40. All in the free part of the dead
// benchmark filler 0xfedf4c..0xfeeb98 (tables/lib-code-caves.csv;
// requires nothing).
//
// Build (prints the words the tool embeds), N = 1, 2, 3, 4, 5 or 6:
//   llvm-mc -triple=aarch64 -filetype=obj --defsym=V=N rr3_ai_bench.s -o b.o
//   ld.lld -Ttext=0xfee444 --defsym=GETTER=0xfeb2b8 \
//     --defsym=DOC_DIR=0x12a57f0 --defsym=SNPRINTF=0x1e19830 \
//     --defsym=FOPEN=0x1e17ce0 --defsym=FLAG=0x1fa0530 \
//     --defsym=PAIRS_GO=0xb157e4 --defsym=PAIRS_SKIP=0xb158b0 \
//     --defsym=RACE_PHASE=0xf166dc --defsym=NOTIFY=0x12ed244 \
//     --defsym=RACE_START=0xf1ac0c \
//     --defsym=STOCK_GO=0xb09b18 --defsym=STOCK_UPG=0xb09bb8 \
//     --defsym=GAME_GOT=0x1f6d5d8 --defsym=FWRITE=0x1e17d80 \
//     --defsym=FCLOSE=0x1e17cf0 \
//     --defsym=FOLLOW_1PT5=0xbcecd0 --defsym=AFTER_SCANS_1PT5=0xbcdb34 \
//     --defsym=FOLLOW_CLASSIC=0x155c5a0 --defsym=AFTER_SCANS_CLASSIC=0x155c540 \
//     --defsym=SLIP_GO=0x102c824 --defsym=SLIP_LINE=0x102cde8 \
//     --defsym=SLIP_ON_GO=0xf1c454 \
//     --defsym=FREAD=0x1e17ea0 --defsym=FIND_CAR=0xc5c558 \
//     --defsym=CARS_GOT=0x1f6d678 --defsym=SETPERF_GO=0xc28170 \
//     -e bench_setup -o b.elf b.o
// (symbols a version does not use are simply unused)

    .text

// 1. Reached with `bl` from 0xb0896c in game_DoSetupGameMode (0xb088fc),
//    in place of `bl 0xfeb2b8` (the mode's static) + `bl 0xfeb314` (read
//    its flag); 0xb08970 becomes nop and the develified `tbz w0, #0`
//    follows. x19 = the game. Answer (and store in the flag, which the
//    pair loop reads): the race mode [game+0x10c78] is not OMP (0x18) and
//    the current event [game+0x113a0] is 18130 (every Debug Race Selector
//    race, analysis/race-selector-tt.md). Uses x8..x10 (scratch at a bl).
//    v3: the flag is still set the same way, but the answer is always 0,
//    so the factory goes on to 0xb08994 and builds the race's own mode
//    (Cup = StandardRaceMode). The flag's only other reader is the front
//    end at 0x14c10bc (EA's career stepper, kept off at 0x14c10c8).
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
.if V >= 3
    mov     w0, wzr                 // v3: never build EA's mode
.else
    mov     w0, w9
.endif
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

.if V == 2
// 4. (v2) Reached with `bl` from 0xfec160 in the mode's per-frame slot 45
//    (0xfebe60), where develified sets the mode's own state to racing
//    (`mov w8, #1` at 0xfec160, `str w8, [x19, #0x1b8]` at 0xfec164,
//    which v2 makes nop). x19 = the mode. The mode derives from GameMode,
//    not StandardRaceMode_Base, so nothing ran the race-start sequence
//    every race mode runs after its countdown (StandardRaceMode
//    0x103ca50..0x103ca84): race phase 4 (racing), the "race started"
//    notify, GameMode race start (race clock on). Same calls, same order.
//    Execution goes on at 0xfec168 (stack-guard epilogue: reloads x8).
//    x19 and x23 are callee-saved, so the three calls keep them.
    .globl bench_start
bench_start:
    stp     x29, x30, [sp, #-0x10]!
    mov     x29, sp
    mov     w8, #1
    str     w8, [x19, #0x1b8]       // the mode's state = racing (as develified)
    mov     x0, x19
    mov     w1, #4
    bl      RACE_PHASE              // race phase = 4 (racing)
    mov     x0, x19
    mov     w1, #1
    mov     x2, xzr
    bl      NOTIFY                  // Observable: "race started"
    mov     x0, x19
    bl      RACE_START              // GameMode race start (sets mode+0x104)
    ldp     x29, x30, [sp], #0x10
    ret
.endif

.if V >= 3
// 5. (v3) Reached with `b` from 0xb09b14 in race set-up 0xb091d4, in
//    place of `b.eq 0xb09bb8` (5 MB away, out of b.cond range). The flags
//    are still those of `cmn w8, #1` at 0xb09b10 ([game+0x113b0] == -1).
//    Develified: equal -> 0xb09bb8, the garage car's upgraded stats
//    (0x12f5170) unless [game+0x98]; not equal -> 0xb09b18, base stats
//    (0x12f443c). v3: while the flag is set, always 0xb09b18, so every
//    car (AI copies and the parked player's car) is stock. w8 is dead on
//    both paths (0xb09b24 and 0xb09bb8 set it again).
    .globl stub_stock
stub_stock:
    b.ne    5f
    adrp    x8, FLAG
    ldrb    w8, [x8, :lo12:FLAG]
    cbz     w8, 6f
5:  b       STOCK_GO                // base (stock) stats
6:  b       STOCK_UPG               // develified: the player's upgrades

// 6. (v3) Reached with `bl` from 0x1016d50 in the lap-crossing code
//    0x1016b98, in place of `ldr x0, [x19]`, after a lap was accepted
//    (>= 10 s) and closed (0x102dc10), right before the "lap completed"
//    event. x19 = timing, w20 = car index, w22 = lap index (0 = first),
//    x8 = this car's timer (vfunc +0x20 = [timer+0x60], the lap just
//    closed). Returns with x0 = [x19], as the replaced load; nothing
//    caller-saved is live after it (x8, x9 reloaded at 0x1016d64, 0x1016d6c).
//    While the flag is set, appends one line to
//    "<doc dir>ai_bench_laptimes.csv" (bench_fopen, "a"):
//      car id, car index, lap (1 = first), lap ms
//    car id = the current career car, as selector-times reads it:
//    [[game+0xae8] + 24 * [game+0xcd8]] + 0x40; -1 if there is none.
//    v5: each car's own id instead (car pool, section 8 below):
//    [[[[car+0x278]]+0x4938]], car = [game+0x5508] + 0xaa0 * index;
//    -1 if a pointer on the way is null.
//    No header (the file is appended to, race after race).
//    Libc: fwrite 0x1e17d80 and the snprintf result as the length (the
//    brief's 0x1e181b0 and 0x1e185c0 are __fwrite_chk and __strlen_chk).
    .globl bench_lap
bench_lap:
    adrp    x0, FLAG
    ldrb    w0, [x0, :lo12:FLAG]
    cbnz    w0, 1f
    ldr     x0, [x19]
    ret
1:  stp     x29, x30, [sp, #-0xa0]!
    mov     x29, sp
    stp     x21, x23, [sp, #0x10]
    str     x24, [sp, #0x20]
    // lap ms: the timer's vfunc +0x20
    mov     x0, x8
    ldr     x9, [x8]
    ldr     x9, [x9, #0x20]
    blr     x9
    mov     w23, w0
    // car id -> w24 (-1: none)
    mov     w24, #-1
    adrp    x8, GAME_GOT
    ldr     x8, [x8, :lo12:GAME_GOT]
    ldr     x8, [x8]
.if V >= 5
    // v5: this car's own id: car = [game+0x5508] + 0xaa0 * index,
    // id = [[[[car+0x278]]+0x4938]] (car -> CarAppearance -> desc -> id);
    // the same 15 words as v3's chain, so nothing after it moves
    ldr     x8, [x8, #0x5508]       // car array
    cbz     x8, 2f
    mov     w9, #0xaa0
    umaddl  x8, w20, w9, x8         // this car
    ldr     x8, [x8, #0x278]
    cbz     x8, 2f
    ldr     x8, [x8]                // CarAppearance
    cbz     x8, 2f
    ldr     x8, [x8, #0x4938]       // its car desc
    cbz     x8, 2f
    ldr     w24, [x8]               // car id
.else
    ldrsw   x9, [x8, #0xcd8]        // current car index
    tbnz    w9, #31, 2f
    ldr     x10, [x8, #0xae8]       // garage list begin
    ldr     x11, [x8, #0xaf0]       // garage list end
    mov     x12, #24
    madd    x10, x9, x12, x10
    cmp     x10, x11
    b.hs    2f
    ldr     x10, [x10]              // car instance
    cbz     x10, 2f
    ldr     w24, [x10, #0x40]       // car description id
.endif
2:  add     x0, sp, #0x30           // line buffer, 0x70 bytes
    mov     x1, #0x70
    adr     x2, lap_fmt
    mov     w3, w24
    mov     w4, w20
    add     w5, w22, #1
    mov     w6, w23
    bl      SNPRINTF
    subs    w21, w0, #0
    b.le    4f                      // nothing to write
    cmp     w21, #0x6f
    mov     w9, #0x6f
    csel    w21, w21, w9, lt        // cut to the buffer
    adr     x0, lap_name
    adr     x1, lap_mode
    bl      bench_fopen
    cbz     x0, 4f
    mov     x24, x0
    mov     x3, x0
    add     x0, sp, #0x30
    mov     x1, #1
    mov     w2, w21
    bl      FWRITE
    mov     x0, x24
    bl      FCLOSE
4:  ldp     x21, x23, [sp, #0x10]
    ldr     x24, [sp, #0x20]
    ldp     x29, x30, [sp], #0xa0
    ldr     x0, [x19]               // the replaced load
    ret

lap_fmt:
    .asciz  "%d, %d, %d, %d\n"
lap_name:
    .asciz  "laptimes.csv"
lap_mode:
    .asciz  "a"
    .balign 4
.endif

.if V >= 4
// 7. (v4) While the flag is set (a bench race), the AI ignores other cars
//    and no car gets a drafting boost (analysis/ai-lap-bench.md sections 9
//    and 11). x16 is free at all four sites (scratch at a call and at a
//    function entry).
//
//    stub_a: reached with `bl` from 0xbcdb24 in the CarAi1pt5 update, in
//    place of `bl 0xbcecd0` (follow scan). Flag clear: tail call to the
//    scan, which returns to 0xbcdb28. Flag set: go on at 0xbcdb34, past
//    the side scan (`bl 0xbcef38` at 0xbcdb30); x30 is reloaded from the
//    frame at 0xbcdcfc, so the clobbered x30 does no harm.
    .globl stub_a
stub_a:
    adrp    x16, FLAG
    ldrb    w16, [x16, :lo12:FLAG]
    cbnz    w16, 1f
    b       FOLLOW_1PT5             // develified: follow scan
1:  b       AFTER_SCANS_1PT5        // both scans skipped

//    stub_b: reached with `bl` from 0x155c46c in the CarAiClassic update,
//    in place of `bl 0x155c5a0` (follow scan). Flag set: go on at
//    0x155c540, past the inline side scan 0x155c470..0x155c53c; x30 is
//    restored at 0x155c580.
    .globl stub_b
stub_b:
    adrp    x16, FLAG
    ldrb    w16, [x16, :lo12:FLAG]
    cbnz    w16, 1f
    b       FOLLOW_CLASSIC          // develified: follow scan
1:  b       AFTER_SCANS_CLASSIC     // both scans skipped

//    stub_c: reached with `b` from 0x102c820 in the slipstream/overtake
//    suggestion 0x102c7a4 (both AI types), in place of
//    `tbz w0, #0, 0x102cde8`; w0 = 0xc4e980 (slipstream active for this
//    car). Develified: w0 bit 0 clear -> 0x102cde8 (mode 0, racing line),
//    else 0x102c824. v4: the flag set also goes to 0x102cde8.
    .globl stub_c
stub_c:
    tbz     w0, #0, 1f
    adrp    x16, FLAG
    ldrb    w16, [x16, :lo12:FLAG]
    cbnz    w16, 1f
    b       SLIP_GO                 // develified: follow the slipstream
1:  b       SLIP_LINE               // racing line

//    stub_d: reached with `b` from 0xf1c450, the first instruction of
//    GameModeHelper "is slipstream on?" (develified `sub sp, sp, #0x40`;
//    10 callers: the per-car slipstream update 0xc4e788, the physics
//    multiplier 0xc4ea08, 0xc4e980 (stub_c's w0), camera, sound, HUD and
//    debug render). Flag set: answer 0 (off). Flag clear: the replaced
//    instruction, then on at 0xf1c454.
    .globl stub_d
stub_d:
    adrp    x16, FLAG
    ldrb    w16, [x16, :lo12:FLAG]
    cbnz    w16, 1f
    sub     sp, sp, #0x40           // the replaced instruction
    b       SLIP_ON_GO
1:  mov     w0, wzr                 // slipstream off
    ret
.endif

.if V >= 5
// 8. (v5) Car pool (#1473, analysis/race-selector-car-pool.md sections 3.1,
//    4 and 9). Reached with `bl` from 0xb0aed0 in the loading state
//    OPPONENTS 0xb0a584, in place of `mov x1, x22`, the last point before
//    the AI car's livery (0x1348f08), car init (0xc2f2b4) and stats
//    (0xb0b0e4..0xb0b118), which all read x22. State there: x0 =
//    game+0x1f390, x8 = [game+0x5508], x9 = 0xaa0 (all three used right
//    after), x19 = car index (1..42 for AI), x20 = game, x22 = the desc
//    chosen so far (in a selector Cup: the player's car). x30 is dead (the
//    caller saved it in its prologue). Returns with x1 = x22 and x0, x8, x9
//    as they were.
//    Flag clear, or car index < 1 (the player's car): only `mov x1, x22`.
//    Flag set: reads "<doc dir>ai_bench_pool.txt" (bench_fopen, "r"; a
//    missing file reads as /dev/null, empty). Car ids: runs of digits;
//    every other byte separates them (spaces, commas, new lines, ...);
//    `#` starts a comment to the end of the line. The first 64 ids count,
//    the rest are ignored. Each id is looked up with
//    0xc5c558([0x1f9b680], id, 0) (GOT 0x1f6d678); ids with no desc are
//    dropped. With n valid descs left, AI car i gets desc (i - 1) % n, and
//    s8 = 0 (upgrade %), s12 = -1 (no stat targets): the caller then takes
//    0x12f443c(x22), the stock stats of the pool car's own desc. With
//    n = 0 nothing changes (today's desc and stats). The file is read
//    again for every AI car; nothing is stored.
//    Frame: buffer for one fread at sp+0x70 (0x100 bytes), valid descs at
//    sp+0x170 (64 x 8). Registers: x21 FILE, x23 desc manager, w24 ids
//    read, w25 number being read, w26 state (bit 0 in a number, bit 1 in
//    a comment), w27 valid descs, x28 position in the buffer, [sp+0x68]
//    bytes in the buffer.
    .globl pool_desc
pool_desc:
    adrp    x16, FLAG
    ldrb    w16, [x16, :lo12:FLAG]
    cbz     w16, 9f
    cmp     w19, #1
    b.lt    9f                      // the player's car: never
    sub     sp, sp, #0x370
    stp     x29, x30, [sp]
    mov     x29, sp
    stp     x0, x8, [sp, #0x10]
    stp     x9, x21, [sp, #0x20]
    stp     x23, x24, [sp, #0x30]
    stp     x25, x26, [sp, #0x40]
    stp     x27, x28, [sp, #0x50]
    adr     x0, pool_name
    adr     x1, pool_mode
    bl      bench_fopen
    cbz     x0, 8f
    mov     x21, x0
    adrp    x23, CARS_GOT
    ldr     x23, [x23, :lo12:CARS_GOT]
    ldr     x23, [x23]              // car desc manager [0x1f9b680]
    mov     w24, wzr
    mov     w25, wzr
    mov     w26, wzr
    mov     w27, wzr
1:  add     x0, sp, #0x70           // next part of the file
    mov     x1, #1
    mov     x2, #0x100
    mov     x3, x21
    bl      FREAD
    cbz     x0, 5f                  // end of file
    str     x0, [sp, #0x68]
    mov     x28, xzr
2:  ldr     x9, [sp, #0x68]
    cmp     x28, x9
    b.hs    1b
    add     x9, sp, #0x70
    ldrb    w9, [x9, x28]
    add     x28, x28, #1
    tbz     w26, #1, 3f
    cmp     w9, #0x0a               // in a comment: up to the new line
    b.ne    2b
    mov     w26, wzr
    b       2b
3:  sub     w10, w9, #0x30
    cmp     w10, #9
    b.hi    4f
    mov     w11, #10
    madd    w25, w25, w11, w10      // a digit
    orr     w26, w26, #1
    b       2b
4:  and     w10, w26, #1            // a separator or '#'
    cmp     w9, #0x23
    cset    w26, eq
    lsl     w26, w26, #1
    cbz     w10, 2b
    bl      pool_id                 // the end of a number
    b       2b
5:  tbz     w26, #0, 6f
    bl      pool_id                 // a number at the end of the file
6:  mov     x0, x21
    bl      FCLOSE
    cbz     w27, 8f                 // no valid id: nothing changes
    sub     w9, w19, #1
    udiv    w10, w9, w27
    msub    w9, w10, w27, w9        // (index - 1) % n
    add     x10, sp, #0x170
    ldr     x22, [x10, w9, uxtw #3]
    fmov    s8, wzr                 // no upgrade %
    fmov    s12, #-1.0              // no stat targets: stock stats
8:  ldp     x0, x8, [sp, #0x10]
    ldp     x9, x21, [sp, #0x20]
    ldp     x23, x24, [sp, #0x30]
    ldp     x25, x26, [sp, #0x40]
    ldp     x27, x28, [sp, #0x50]
    ldp     x29, x30, [sp]
    add     sp, sp, #0x370
9:  mov     x1, x22                 // the replaced instruction
    ret

// One id read (w25): counted if fewer than 64 were read before, kept in
// the desc list if 0xc5c558 knows it. w25 = 0 after. Called from
// pool_desc's frame (the list is at sp+0x170 there).
pool_id:
    cmp     w24, #64
    b.hs    1f
    add     w24, w24, #1
    stp     x29, x30, [sp, #-0x10]!
    mov     x29, sp
    mov     x0, x23
    mov     w1, w25
    mov     w2, wzr
    bl      FIND_CAR
    ldp     x29, x30, [sp], #0x10
    cbz     x0, 1f                  // unknown id: dropped
    add     x9, sp, #0x170
    str     x0, [x9, w27, uxtw #3]
    add     w27, w27, #1
1:  mov     w25, wzr
    ret

pool_name:
    .asciz  "pool.txt"
pool_mode:
    .asciz  "r"
    .balign 4
.endif

.if V >= 6
// 9. (v6) Bench BoP (#1491 step 1, analysis/omp-bop.md sections 1 and 5 B).
//    Reached with `b` from 0xc2816c, the first instruction of
//    Car::setPerformance(car x0, stats holder x1) (develified
//    `stp x29, x30, [sp, #-0x20]!`). Every race car's new stats object
//    goes through it (race set-up 0xb09b40, OPPONENTS 0xb0b1d0, ...).
//    Flag clear: the replaced instruction, then on at 0xc28170. Flag set:
//    stats = [x1], car id = [[stats+0x4a8]] (the desc's id). Reads
//    "<doc dir>ai_bench_bop.txt" (bench_fopen, "r"; no file reads as
//    /dev/null, empty). One line per car:
//      car id, top speed %, 0-60 %, braking %, grip %
//    numbers separated by anything that is not part of a number (spaces,
//    commas, tabs, ';', '%', ...); a number is an optional '-' or '+',
//    digits, an optional '.' and more digits; `#` starts a comment to the
//    end of the line. Missing values are 0, values after the fifth are
//    ignored, each value is clamped to -50..+50. The last line for the
//    car's id counts. If one is found, a PerformanceModifier
//    {type 4, top speed, 0-60, braking, grip} (each stat x (1 + v/100))
//    is added with the stats object's vslot +0x70 (Legacy 0x12fc708,
//    Power2 0x130ab88: push, then recompute; the AI fixed-percent kind
//    0x12f462c has `ret` there, so it is left as it was). The file is
//    read again for every car; nothing is stored. Then the replaced
//    instruction and on at 0xc28170 with x0, x1, x30 and sp as they came.
//    x2..x17 are free at a function entry.
//    Frame (0x1a0): x29/x30, x0/x1, x19..x28 at sp..0x70; the line's four
//    values at sp+0x70; the buffer at sp+0x80 (0x100 bytes); the modifier
//    at sp+0x180 (20 bytes); [sp+0x198] bytes in the buffer.
//    Registers: x19 stats, w20 car id, x21 FILE, w22 field in the line,
//    w23 digits so far, w24 state (bit 0 in a number, bit 1 in a comment,
//    bit 2 negative, bit 3 after '.'), w25 digits after '.', w26 the
//    line's car id, w27 found, x28 position in the buffer.
    .globl bop_entry
bop_entry:
    adrp    x16, FLAG
    ldrb    w16, [x16, :lo12:FLAG]
    cbz     w16, 9f
    sub     sp, sp, #0x1a0
    stp     x29, x30, [sp]
    mov     x29, sp
    stp     x0, x1, [sp, #0x10]
    stp     x19, x20, [sp, #0x20]
    stp     x21, x22, [sp, #0x30]
    stp     x23, x24, [sp, #0x40]
    stp     x25, x26, [sp, #0x50]
    stp     x27, x28, [sp, #0x60]
    ldr     x19, [x1]               // the new stats object
    cbz     x19, 8f
    ldr     x9, [x19, #0x4a8]       // its desc
    cbz     x9, 8f
    ldr     w20, [x9]               // car id
    adr     x0, bop_name
    adr     x1, pool_mode
    bl      bench_fopen
    cbz     x0, 8f
    mov     x21, x0
    mov     w22, wzr
    mov     w23, wzr
    mov     w24, wzr
    mov     w25, wzr
    mov     w27, wzr
    stp     xzr, xzr, [sp, #0x70]   // the line's values
1:  add     x0, sp, #0x80           // next part of the file
    mov     x1, #1
    mov     x2, #0x100
    mov     x3, x21
    bl      FREAD
    cbz     x0, 6f                  // end of file
    str     x0, [sp, #0x198]
    mov     x28, xzr
2:  ldr     x9, [sp, #0x198]
    cmp     x28, x9
    b.hs    1b
    add     x9, sp, #0x80
    ldrb    w9, [x9, x28]
    add     x28, x28, #1
    tbz     w24, #1, 3f
    cmp     w9, #0x0a               // in a comment: up to the new line
    b.ne    2b
    bl      bop_line
    mov     w24, wzr
    b       2b
3:  sub     w10, w9, #0x30
    cmp     w10, #9
    b.hi    4f
    mov     w11, #10
    madd    w23, w23, w11, w10      // a digit
    tst     w24, #8
    cinc    w25, w25, ne            // after '.': one more decimal
    orr     w24, w24, #1
    b       2b
4:  cmp     w9, #0x2e               // '.'
    b.ne    5f
    orr     w24, w24, #8        // after '.' (".5" starts a number too)
    orr     w24, w24, #1
    b       2b
5:  tbz     w24, #0, 7f             // anything else ends a number
    bl      bop_num
7:  mov     w24, wzr
    cmp     w9, #0x2d               // '-': the next number is negative
    b.ne    10f
    mov     w24, #4
10: cmp     w9, #0x23               // '#': a comment
    b.ne    11f
    mov     w24, #2
11: cmp     w9, #0x0a               // a new line ends the line
    b.ne    2b
    bl      bop_line
    b       2b
6:  tbz     w24, #0, 12f
    bl      bop_num                 // a number at the end of the file
12: bl      bop_line                // a line at the end of the file
    mov     x0, x21
    bl      FCLOSE
    cbz     w27, 8f                 // the car is not in the file
    mov     w9, #4
    str     w9, [sp, #0x180]        // type 4: stat x (1 + v/100)
    mov     x0, x19
    add     x1, sp, #0x180
    ldr     x8, [x19]
    ldr     x8, [x8, #0x70]
    blr     x8                      // add the modifier (and recompute)
8:  ldp     x0, x1, [sp, #0x10]
    ldp     x19, x20, [sp, #0x20]
    ldp     x21, x22, [sp, #0x30]
    ldp     x23, x24, [sp, #0x40]
    ldp     x25, x26, [sp, #0x50]
    ldp     x27, x28, [sp, #0x60]
    ldp     x29, x30, [sp]
    add     sp, sp, #0x1a0
9:  stp     x29, x30, [sp, #-0x20]! // the replaced instruction
    b       SETPERF_GO

// The end of a number (w23 digits, w25 of them after '.', w24 bit 2
// negative): field 0 is the line's car id, fields 1..4 the values
// (float, clamped to -50..+50, at sp+0x6c + 4 * field). w22 + 1, w23 =
// w25 = 0 after. A leaf, called from bop_entry's frame. Keeps w9.
bop_num:
    cbnz    w22, 1f
    mov     w26, w23                // the car id
    b       3f
1:  cmp     w22, #4
    b.hi    3f
    scvtf   s0, w23
    fmov    s1, #1.0
    fmov    s2, #10.0
    mov     w10, w25
2:  cbz     w10, 4f
    fmul    s1, s1, s2
    sub     w10, w10, #1
    b       2b
4:  fdiv    s0, s0, s1
    tbz     w24, #2, 5f
    fneg    s0, s0
5:  mov     w10, #0x42480000        // 50.0
    fmov    s1, w10
    fmin    s0, s0, s1
    fneg    s1, s1
    fmax    s0, s0, s1
    add     x10, sp, #0x6c
    str     s0, [x10, w22, uxtw #2]
3:  add     w22, w22, #1
    mov     w23, wzr
    mov     w25, wzr
    ret

// The end of a line: if it had a car id equal to w20, its four values
// become the modifier's (sp+0x184) and w27 = 1. The line's values are
// cleared and w22 = 0. A leaf, called from bop_entry's frame. Keeps w9.
bop_line:
    cbz     w22, 1f
    cmp     w26, w20
    b.ne    1f
    ldr     q0, [sp, #0x70]
    add     x10, sp, #0x184
    str     q0, [x10]
    mov     w27, #1
1:  stp     xzr, xzr, [sp, #0x70]
    mov     w22, wzr
    ret

bop_name:
    .asciz  "bop.txt"
    .balign 4
.endif
