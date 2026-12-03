// New code for tools/rr3_selector_times.py v3 (libRealRacing3.so v14.0.1
// arm64, develified build). Placed at 0x1ac0c40, in the zero padding before the
// page-aligned 0x1ac1000, after the Time Trial `best` code of
// rr3_tt_laps.py (0x1ac0b40).
//
// Gives every Debug Race Selector race a result record (best time) of its
// own track and car, although the selector always reuses event 18130:
//
// sel_start  replaces `bl 0x135a844` (start the event) at 0x9f5dc8. Before
//            starting, swaps event 18130's result record (56 bytes) with
//            the one kept for the picked track and car in our own file
//            files/doc/race_selector_times.dat, then starts the race as
//            before.
// sel_gate   replaces `bl 0xf4b960` at 0xda2a64, in the leaderboard row
//            setup 0xda2954 (issue #725). For event 18130 it returns 1
//            ("result still unsent"), so the row doesn't sync the local
//            record with the server: CC sends no rows for 18130, and the
//            sync would reset the record to -1 (0x9b9d84) every time the
//            TT loading or results screen loads the board. Other events:
//            tail call to 0xf4b960.
//
// v3 also writes the game's own "no time" value -1 (0x9b9d84) for a new
// track and car, not 0: the best update (0x9b9ecc) stores a lap only if
// the old best is -1 or slower, so with v2's 0 no lap was ever stored.
// An entry with 0 (written by v2) is turned into -1 when it is loaded.
//
// The car is the player's current car, read as the game does at
// 0x153db98: index [game+0xcd8] (-1: none) into the garage list
// [game+0xae8] (24-byte entries, car instance first), car description id
// at instance+0x40 (0xca3d64). v1 used the start call's third argument,
// which is the player's skill (0x1372f90), not a car (issue #106).
//
// File format, little-endian:
//   +0   magic "RRST"
//   +4   version (2; a version 1 file is not read and starts empty)
//   +8   entry count (at most MAX)
//   +12  track of the record now in event 18130 (-1: none)
//   +16  car id of that record
//   +20  12 bytes reserved (0)
//   +32  entries, 64 bytes each: track (4), car id (4), record (56)
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_selector_times.s -o t.o
//   ld.lld -Ttext=0x1ac0c40 --defsym=GAME_GOT=0x1f6d5d8 \
//     --defsym=START=0x135a844 --defsym=TRACK_ID=0x991c8c \
//     --defsym=RECMGR=0x152dc60 --defsym=REC_LOOKUP=0x9bb760 \
//     --defsym=DOC_DIR=0x12a57f0 \
//     --defsym=SNPRINTF=0x1e19830 --defsym=FOPEN=0x1e17ce0 \
//     --defsym=FWRITE=0x1e17d80 --defsym=FREAD=0x1e17ea0 \
//     --defsym=FCLOSE=0x1e17cf0 --defsym=MALLOC=0x1e18ba0 \
//     --defsym=FREE=0x1e18220 --defsym=LB_PENDING=0xf4b960 \
//     -e sel_start -o t.elf t.o

    .equ EVENT, 18130           // the selector's debug event
    .equ VERSION, 2             // file version
    .equ HDR, 32
    .equ ENTRY, 64
    .equ MAX, 1024
    .equ CAP, HDR + MAX * ENTRY
    .equ MAGIC, 0x54535252      // "RRST"

    .text
    .globl sel_start
// x0 = race manager, x1 = event (id at +0, track at +8), w2 = player
// skill. Ends with a tail call to the develified start function with the same
// args.
sel_start:
    stp  x29, x30, [sp, #-0x160]!
    mov  x29, sp
    stp  x19, x20, [sp, #0x10]
    stp  x21, x22, [sp, #0x20]
    stp  x23, x24, [sp, #0x30]
    stp  x25, x26, [sp, #0x40]
    stp  x27, x28, [sp, #0x50]  // path buffer at sp+0x60, 256 bytes
    mov  x19, x0
    mov  x20, x1
    mov  w21, w2                // passed on to the start function
    ldr  w8, [x20]
    mov  w9, #EVENT
    cmp  w8, w9
    b.ne 90f
    // current car id -> w27; no current car: start without a swap
    adrp x8, GAME_GOT
    ldr  x8, [x8, :lo12:GAME_GOT]
    ldr  x8, [x8]
    ldrsw x9, [x8, #0xcd8]      // current car index
    tbnz w9, #31, 90f
    ldr  x10, [x8, #0xae8]      // garage list begin
    ldr  x11, [x8, #0xaf0]      // garage list end
    mov  x12, #24
    madd x10, x9, x12, x10
    cmp  x10, x11
    b.hs 90f
    ldr  x10, [x10]             // car instance
    cbz  x10, 90f
    ldr  w27, [x10, #0x40]      // car description id
    add  x0, x20, #8
    bl   TRACK_ID
    mov  w22, w0                // track id
    adrp x8, GAME_GOT
    ldr  x8, [x8, :lo12:GAME_GOT]
    ldr  x8, [x8]
    add  x0, x8, #0x478
    bl   RECMGR
    mov  x1, x20                // key = event id at event+0
    bl   REC_LOOKUP
    mov  x23, x0                // record of event 18130, or null
    movz x0, #(CAP & 0xffff)
    movk x0, #(CAP >> 16), lsl #16
    bl   MALLOC
    cbz  x0, 90f
    mov  x24, x0
    add  x0, sp, #0x60
    bl   make_path
    // read the file if it exists
    add  x0, sp, #0x60
    adr  x1, mode_r
    bl   FOPEN
    mov  x26, #0                // bytes read
    cbz  x0, 10f
    mov  x25, x0
    mov  x0, x24
    mov  x1, #1
    movz x2, #(CAP & 0xffff)
    movk x2, #(CAP >> 16), lsl #16
    mov  x3, x25
    bl   FREAD
    mov  x26, x0
    mov  x0, x25
    bl   FCLOSE
10: cmp  x26, #HDR
    b.lt 11f
    ldr  w8, [x24]
    movz w9, #(MAGIC & 0xffff)
    movk w9, #(MAGIC >> 16), lsl #16
    cmp  w8, w9
    b.ne 11f
    ldr  w8, [x24, #4]
    cmp  w8, #VERSION
    b.ne 11f
    ldr  w8, [x24, #8]
    cmp  w8, #MAX
    b.hi 11f
    mov  x9, #HDR
    add  x9, x9, x8, lsl #6
    cmp  x26, x9
    b.ge 12f
11: // missing or not valid: start empty
    movz w9, #(MAGIC & 0xffff)
    movk w9, #(MAGIC >> 16), lsl #16
    str  w9, [x24]
    mov  w9, #VERSION
    str  w9, [x24, #4]
    str  wzr, [x24, #8]
    mov  w9, #-1
    str  w9, [x24, #12]
    str  w9, [x24, #16]
    str  wzr, [x24, #20]
    str  xzr, [x24, #24]
12: cbz  x23, 30f               // no record yet: this race creates it
    // 1. keep the record now in event 18130 under its key
    ldr  w1, [x24, #12]
    tbnz w1, #31, 20f
    ldr  w2, [x24, #16]
    mov  x0, x24
    bl   find
    cbnz x0, 13f
    ldr  w8, [x24, #8]
    cmp  w8, #MAX
    b.hs 20f                    // full: that record is not kept
    add  w9, w8, #1
    str  w9, [x24, #8]
    add  x0, x24, #HDR
    add  x0, x0, x8, lsl #6
    ldr  w1, [x24, #12]
    ldr  w2, [x24, #16]
    stp  w1, w2, [x0]
13: add  x0, x0, #8
    mov  x1, x23
    bl   copy56
20: // 2. put the record of the new key into event 18130
    mov  x0, x24
    mov  w1, w22
    mov  w2, w27
    bl   find
    cbz  x0, 21f
    add  x1, x0, #8
    mov  x0, x23
    bl   copy56
    // repair: v2 wrote 0 for "never raced"; the game's value is -1
    mov  w9, #-1
    ldr  w8, [x23]              // m_bestResult
    cbnz w8, 22f
    str  w9, [x23]
22: ldr  w8, [x23, #8]          // m_bestRaceTime
    cbnz w8, 23f
    str  w9, [x23, #8]
23: ldr  w8, [x23, #0xc]        // m_bestScore
    cbnz w8, 24f
    str  w9, [x23, #0xc]
24: ldr  w8, [x23, #0x10]       // m_completionTime
    cbnz w8, 30f
    str  w9, [x23, #0x10]
    b    30f
21: // never raced: record +0..+0x17 = -1, as the game's reset 0x9b9d84
    mov  x8, #-1
    stp  x8, x8, [x23]          // bestResult, +4, bestRaceTime, bestScore
    str  x8, [x23, #0x10]       // completionTime, +0x14
    strb wzr, [x23, #0x31]      // m_bCompleted
    mov  w8, #1
    strb w8, [x23, #0x32]       // m_bPreviouslyCompleted
30: str  w22, [x24, #12]
    str  w27, [x24, #16]
    // write the file
    add  x0, sp, #0x60
    adr  x1, mode_w
    bl   FOPEN
    cbz  x0, 40f
    mov  x25, x0
    ldr  w8, [x24, #8]
    mov  x2, #HDR
    add  x2, x2, x8, lsl #6
    mov  x0, x24
    mov  x1, #1
    mov  x3, x25
    bl   FWRITE
    mov  x0, x25
    bl   FCLOSE
40: mov  x0, x24
    bl   FREE
90: mov  x0, x19
    mov  x1, x20
    mov  w2, w21
    ldp  x19, x20, [sp, #0x10]
    ldp  x21, x22, [sp, #0x20]
    ldp  x23, x24, [sp, #0x30]
    ldp  x25, x26, [sp, #0x40]
    ldp  x27, x28, [sp, #0x50]
    ldp  x29, x30, [sp], #0x160
    b    START

// x0 = file buffer, w1 = track, w2 = car id -> x0 = entry or 0.
find:
    ldr  w8, [x0, #8]
    add  x9, x0, #HDR
    mov  x0, #0
1:  cbz  w8, 3f
    ldp  w10, w11, [x9]
    cmp  w10, w1
    ccmp w11, w2, #0, eq
    b.ne 2f
    mov  x0, x9
    ret
2:  add  x9, x9, #ENTRY
    sub  w8, w8, #1
    b    1b
3:  ret

// Copies the 56-byte record at x1 to x0.
copy56:
    ldp  x8, x9, [x1]
    stp  x8, x9, [x0]
    ldp  x8, x9, [x1, #16]
    stp  x8, x9, [x0, #16]
    ldp  x8, x9, [x1, #32]
    stp  x8, x9, [x0, #32]
    ldr  x8, [x1, #48]
    str  x8, [x0, #48]
    ret

// x0 = 256-byte buffer -> "<doc dir>race_selector_times.dat".
// The doc dir getter (0x12a57f0) returns ".../files/doc/".
make_path:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x0, [sp, #0x10]
    bl   DOC_DIR
    mov  x3, x0
    ldr  x0, [sp, #0x10]
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    ldp  x29, x30, [sp], #0x20
    ret

mode_r:
    .asciz "rb"
mode_w:
    .asciz "wb"
path_fmt:
    .asciz "%srace_selector_times.dat"
    .balign 4

    .globl sel_gate
// At 0xda2a64: x0 = upload queue, w1 = event id (loaded from [x21] at
// 0xda2a60), lr = 0xda2a68. Returns w0 = 1 for event 18130 (the row then
// returns at 0xda2a68 without touching the record); otherwise the
// develified call.
sel_gate:
    mov  w9, #EVENT
    cmp  w1, w9
    b.eq 1f
    b    LB_PENDING
1:  mov  w0, #1
    ret
