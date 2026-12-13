// New code for tools/rr3_omp_session.py v1 (`omp-session@v1`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1524.
// Research: analysis/race-sessions.md §7 (check 5, forfeit walk, marker),
// §8 (cut mark, best skip, mark reset), §9 (payout).
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x987ec0: the zero padding between .eh_frame and .text
//   (cave 0x9876c4..0x988000, tables/lib-code-caves.csv; requires nothing).
// - "Session run": bit 2 of the StartMatch 10626 reply's field 6
//   (omp = [[GOT 0x1f6dac0]], omp+0x41c), sent by CC in Practice and Qualy
//   runs only (#1524 S6). Bit 0 is contact (omp-contact@v3 reads bit 0
//   only), bit 1 slipstream. OMP (game mode [[GOT 0x1f6d5d8]]+0x10c78 =
//   0x18): checked here where the code also runs outside OMP (forfeit
//   walk, best skip); the StartMatch callback, the OMP penalty update and
//   the OMP payout branch only run in OMP (see each entry).
// - Each entry is reached with `b` from the develified code and, when it is
//   not a session run, runs the replaced instruction and goes back.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_session.s -o s.o
//   ld.lld -Ttext=0x987ec0 --defsym=GOT_PAGE=0x1f6d000 \
//     --defsym=CHECK5_OK=0xf7add4 --defsym=CHECK5_FAIL=0xf7ae10 \
//     --defsym=FORFEIT_NONE=0x100472c --defsym=FORFEIT_TIMER=0x10046f4 \
//     --defsym=FORFEIT_END=0x10046e4 \
//     --defsym=MARK_BACK=0x1002e20 \
//     --defsym=BEST_CMP=0x102dc74 --defsym=BEST_SKIP=0x102dc84 \
//     --defsym=PAY_BACK=0xf2b5f4 --defsym=PAY_ZERO=0xf2b678 \
//     -e cave_check5 -o s.elf s.o
//   llvm-objdump -d s.elf

    .text

// cave_check5 (from 0xf7add0 `b.lt 0xf7ae10`, StartMatch callback
//   0xf7acd4, §7.1): the flags of 0xf7adcc (players other than this
//   phone, minus 1) are still set. x19 = omp; field 6 was copied to
//   omp+0x41c at 0xf7ad80. w9 is dead (0xf7add4 reloads x0, x9 is next
//   written before use). The callback is OMP's StartMatch reply handler,
//   so it only runs for OMP matches.
    .globl cave_check5
cave_check5:
    b.ge    1f                          // another player: as develified
    ldr     w9, [x19, #0x41c]           // StartMatch field 6
    tbnz    w9, #2, 1f                  // session run: one phone is enough
    b       CHECK5_FAIL                 // state 7, "match creation failed"
1:  b       CHECK5_OK

// cave_forfeit (from 0x10046dc `cmp w25, w8`, OMP race frame 0x10045b8,
//   §7.2): w25 = other slots counted as gone or finished, w8 = other
//   slots. Session run in OMP -> 0x100472c (w23 = 0x0fffffff: no forfeit
//   end, no 30 s finish timer; the 15 s idle timer w22 is kept). Else the
//   develified compare. x9, x10 are dead (0x1004718 writes w9 before use).
    .globl cave_forfeit
cave_forfeit:
    adrp    x9, GOT_PAGE
    ldr     x9, [x9, #0x5d8]            // GOT 0x1f6d5d8 -> game pointer
    ldr     x9, [x9]
    mov     w10, #0xc78
    movk    w10, #0x1, lsl #16          // 0x10c78: game mode
    ldr     w10, [x9, x10]
    cmp     w10, #0x18                  // OMP
    b.ne    1f
    adrp    x9, GOT_PAGE
    ldr     x9, [x9, #0xac0]            // GOT 0x1f6dac0 -> omp pointer
    ldr     x9, [x9]
    cbz     x9, 1f
    ldr     w9, [x9, #0x41c]
    tbz     w9, #2, 1f
    b       FORFEIT_NONE                // session run: never the forfeit end
1:  cmp     w25, w8                     // the replaced instruction
    b.eq    2f                          // every other slot gone: forfeit end
    b       FORFEIT_TIMER
2:  b       FORFEIT_END

// cave_mark (from 0x1002e1c `ldrb w9, [x20, #0x1]`, OMP penalty update
//   0x1002710 in mode 2, §8.3): x20 = penalty object (OMP only, new each
//   race), w8 = 1 for a corner cut, [x20+1] = collision (damage). Session
//   run: a cut, or an off-track (neither flag), marks the lap
//   (penalty object +0x2 = 1); a collision alone doesn't (#1524 decision
//   15). x10, x11 are dead (0x1002e2c writes them; other paths don't read).
    .globl cave_mark
cave_mark:
    adrp    x10, GOT_PAGE
    ldr     x10, [x10, #0xac0]          // omp pointer
    ldr     x10, [x10]
    cbz     x10, 1f
    ldr     w11, [x10, #0x41c]
    tbz     w11, #2, 1f                 // not a session run: as develified
    ldrb    w9, [x20, #0x1]             // collision
    cbnz    w8, 2f                      // corner cut -> mark
    cbnz    w9, 1f                      // collision only -> no mark
2:  mov     w11, #1
    strb    w11, [x20, #0x2]            // this lap is void
1:  ldrb    w9, [x20, #0x1]             // the replaced instruction
    b       MARK_BACK

// cave_void (from 0x102dc70 `ldr w8, [x19, #0x64]`, lap end 0x102dc10 of
//   RuleSet_StandardRaceTiming, every game mode, §8.1/8.5): x19 = this
//   car's timer, w25 = the lap. Session run in OMP, the local car's timer
//   (mode+0x200 = car 0's) and a marked lap: the lap is kept (vector, last
//   lap) but never becomes the best; mark 1 -> 2 (the next lap is void
//   too), 2 -> 0. Else the develified best compare. x8..x11 are free
//   (x8 is the replaced load; x9..x11 are written before use later).
    .globl cave_void
cave_void:
    adrp    x8, GOT_PAGE
    ldr     x8, [x8, #0x5d8]            // game pointer
    ldr     x8, [x8]
    mov     w9, #0xc78
    movk    w9, #0x1, lsl #16
    ldr     w9, [x8, x9]                // game mode
    cmp     w9, #0x18
    b.ne    3f                          // OMP only
    adrp    x10, GOT_PAGE
    ldr     x10, [x10, #0xac0]          // omp pointer
    ldr     x10, [x10]
    cbz     x10, 3f
    ldr     w10, [x10, #0x41c]
    tbz     w10, #2, 3f                 // session run only
    mov     w9, #0xd88
    movk    w9, #0x1, lsl #16
    ldr     x8, [x8, x9]                // game+0x10d88: the OMP mode
    cbz     x8, 3f
    ldr     x9, [x8, #0x360]            // penalty object
    cbz     x9, 3f
    ldrb    w10, [x9, #0x2]             // the mark
    cbz     w10, 3f                     // clean lap
    ldr     x11, [x8, #0x200]           // car 0's (local) timer
    cmp     x11, x19
    b.ne    3f
    cmp     w10, #1
    cset    w10, eq
    lsl     w10, w10, #1                // 1 -> 2 (carry), 2 -> 0
    strb    w10, [x9, #0x2]
    b       BEST_SKIP                   // keep the lap, not as best
3:  ldr     w8, [x19, #0x64]            // the replaced instruction
    b       BEST_CMP

// cave_pay (from 0xf2b5f0 `adrp x22, GOT_PAGE`, race-end payout, the
//   branch for game mode 0x18 with position >= 0, §9): session run ->
//   R$ w23 = 0, fame w25 = 0 and on to 0xf2b678, past both reward calls
//   (0xf7f71c, 0xf7f840); every later bonus is a percentage of these two,
//   so nothing is paid. w10 = [x19+0x3c] as 0xf2b660 loads it. Else the
//   develified code (x22 = GOT page as the replaced adrp; x8 is reloaded
//   at 0xf2b604 before use).
    .globl cave_pay
cave_pay:
    adrp    x22, GOT_PAGE               // the replaced instruction
    ldr     x8, [x22, #0xac0]           // omp pointer
    ldr     x8, [x8]
    cbz     x8, 1f
    ldr     w8, [x8, #0x41c]
    tbz     w8, #2, 1f                  // not a session run: pay as develified
    mov     w23, wzr                    // R$
    mov     w25, wzr                    // fame
    ldr     w10, [x19, #0x3c]
    b       PAY_ZERO
1:  b       PAY_BACK
