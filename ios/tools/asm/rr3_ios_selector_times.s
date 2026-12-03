// New code for the iOS port of tools/rr3_selector_times.py v3 (Race
// Selector: a Time Trial best per track and car, issues #48, #106, #725).
// v3 (= Android v3, `selector-times@v3`): sel_gate (no leaderboard sync
// for event 18130), "never raced" = -1, and v2's 0 bests read as -1.
// iOS RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5.
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// Every Debug Race Selector race reuses debug event 18130, and the game
// keeps one result record (best time, 56 bytes) per event. sel_start keeps
// event 18130's current record in our own file
// <Documents>/race_selector_times.dat under the track and car it belongs
// to, puts the record stored for the picked track and car into event 18130
// (or the game's own "never raced" state, -1, of its reset 0x100ab5ff4),
// then starts the race as before. Same behaviour and same file as Android v3
// (tools/asm/rr3_selector_times.s), so `rr3_selector_times.py list` reads
// this file too:
//   +0   magic "RRST"
//   +4   version (2; a version 1 file is not read and starts empty)
//   +8   entry count (at most MAX)
//   +12  track of the record now in event 18130 (-1: none)
//   +16  car id of that record
//   +20  12 bytes reserved (0)
//   +32  entries, 64 bytes each: track (4), car id (4), record (56)
//
// Placed at 0x102b50010, in the zero tail of the r-x __TEXT segment
// (0x102b5000e..0x102b54000, after __oslogstring's two strings; the only
// adrp of page 0x102b50000 are `add #0` / `add #3` to those strings):
// sel_start .. path_fmt at 0x102b50010..0x102b50304 (756 bytes, as v2),
// and v3's fix and sel_gate at 0x102b50410..0x102b50460 (80 bytes), after
// rr3_ios_username.py v3's code (0x102b50310..0x102b50404).
//
// Hook (the tool writes it):
//   0x100a60b24  selector start, `bl 0x100628228` (START, file c11def97)
//                -> `bl sel_start`. Twin of Android 0x9f5dc8: the second
//                of the selector's two START calls, after
//                `add x0,game,#0x478 ; bl 0x10075c89c ; bl 0x100641960 ;
//                mov x2,x0 ; add x0,game,#0x12030 ; mov x1,x19`.
//                x0 = game+0x12030 (only passed on), x1 = event, x2 = the
//                player skill, which START copies as a 64-bit register
//                (0x100628238 `mov x19,x2`), so it is kept whole here.
//   0x100254f0c  leaderboard row setup 0x100254e04 (= Android 0xda2954),
//                `bl 0x1003e8860` (file 554e0694) -> `bl sel_gate` (v3).
//                Twin of Android 0xda2a64 `bl 0xf4b960`: same code shape
//                (event lookup 0x100023fbc = 0xc73828, records
//                0x10075c75c/0x100ab75e8, upload queue 0x1003e7edc =
//                0xf4ae94, then `ldr w1,[x21] ; bl ; tbz w0,#0`; rank
//                [this+0x3d8] (Android +0x410) >= 0 -> forced store
//                0x100ab6074 = 0x9b9e04, else 0x1001447d0 = 0xcd8578 ->
//                reset 0x100ab5ff4 = 0x9b9d84). 0x1003e8860 = 0xf4b960
//                (same guard byte as 0x1003e7edc, 0x44-byte entries, the
//                event id at +4 compared with w1).
//
// iOS addresses used (every one read in the i00 file):
//   GAME        0x103251e60  global holding the game pointer (adrp+ldr; the
//                            selector itself: 0x100a600d0 `adrp x26 ;
//                            add #0xe60`, then 0x100a60b04 `ldr x21,[x26]`)
//   START       0x100628228  = Android 0x135a844 (same body; event id
//                            `ldr w1,[x21]`, tail call 0x100626f4c)
//   TRACK_ID    0x100029548  = Android 0x991c8c, the encrypted-int getter
//                            (same body: 0x100a9883c / 0x10002a00c / lock
//                            +0xc0 / re-key); arg = event+8. The selector's
//                            event loop reads the track at event+8 the same
//                            way (0x100a60388, event array 0x1000dcb24 =
//                            Android 0xc6f1bc, 0x140-byte events)
//   RECMGR      0x10075c75c  `add x0,x0,#0x9f0 ; ret` = Android 0x152dc60;
//                            arg game+0x478 (as at the hook site 0x100a60b08)
//   REC_LOOKUP  0x100ab75e8  = Android 0x9bb760 (map lookup by [x1], node key
//                            +0x20, returns node+0x28 or 0)
//   DOC_DIR     0x1005e0884  Documents path, C string, no trailing '/'
//   SNPRINTF 0x102272eac, FOPEN 0x1022717e4, FREAD 0x102271820,
//   FWRITE 0x1022718b0, FCLOSE 0x102271778, MALLOC 0x102272588,
//   FREE 0x10227182c: __stubs entries, named through LC_DYSYMTAB's
//   indirect symbol table.
//   LB_PENDING  0x1003e8860  = Android 0xf4b960 ("result still unsent"),
//                            the call sel_gate stands in for (v3)
// Game offsets (same as Android, proven by the twin at 0x10076b074 =
// Android 0x153db9c: `ldrsw [game+0xcd8] ; cmn #1 ; ldr [game+0xae8] ;
// smull #0x18 ; ldr x0,[list,idx] ; bl 0x1001092dc`): current car index
// game+0xcd8 (-1: none), garage list game+0xae8 / +0xaf0 (24-byte entries,
// car instance first), car id instance+0x40 (getter 0x1001092dc
// `ldr w0,[x0,#0x40]`). Record layout (+0 bestResult, +8 bestRaceTime,
// +0xc bestScore, +0x10 completionTime, +0x31 bCompleted,
// +0x32 bPreviouslyCompleted) as Android, from the iOS save writer
// 0x100ab66cc.
//
// Differences from Android: the game pointer is reached by adrp + ldr (no
// GOT); x2 is kept as 64 bits; the Documents path has no trailing '/', so
// the format is "%s/race_selector_times.dat"; _snprintf's variadic argument
// goes on the stack at [sp] (Apple arm64), so the frame keeps x29/x30 at
// its top and the path is built inline (no make_path). Never uses x18.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_selector_times.s -o t.o
//   ld.lld -Ttext=0x102b50010 --defsym=GAME=0x103251e60 \
//     --defsym=START=0x100628228 --defsym=TRACK_ID=0x100029548 \
//     --defsym=RECMGR=0x10075c75c --defsym=REC_LOOKUP=0x100ab75e8 \
//     --defsym=DOC_DIR=0x1005e0884 --defsym=SNPRINTF=0x102272eac \
//     --defsym=FOPEN=0x1022717e4 --defsym=FWRITE=0x1022718b0 \
//     --defsym=FREAD=0x102271820 --defsym=FCLOSE=0x102271778 \
//     --defsym=MALLOC=0x102272588 --defsym=FREE=0x10227182c \
//     --defsym=LB_PENDING=0x1003e8860 --section-start=.selext=0x102b50410 \
//     -e sel_start -o t.elf t.o
//   llvm-objcopy -O binary --only-section=.text t.elf main.bin       (756 bytes)
//   llvm-objcopy -O binary --only-section=.selext t.elf ext.bin    (80 bytes)

    .equ EVENT, 18130           // the selector's debug event
    .equ VERSION, 2             // file version
    .equ HDR, 32
    .equ ENTRY, 64
    .equ MAX, 1024
    .equ CAP, HDR + MAX * ENTRY
    .equ MAGIC, 0x54535252      // "RRST"
    .equ FRAME, 0x170
    .equ PATH, 0x10             // path buffer, 256 bytes; [sp] = snprintf's argument

    .text
    .globl sel_start
// x0 = game+0x12030, x1 = event (id at +0, track at +8), x2 = player
// skill. Ends with a tail call to START with the same args.
sel_start:
    sub  sp, sp, #FRAME
    stp  x29, x30, [sp, #0x160]
    add  x29, sp, #0x160
    stp  x19, x20, [sp, #0x110]
    stp  x21, x22, [sp, #0x120]
    stp  x23, x24, [sp, #0x130]
    stp  x25, x26, [sp, #0x140]
    stp  x27, x28, [sp, #0x150]
    mov  x19, x0
    mov  x20, x1
    mov  x21, x2                // passed on to START (64-bit)
    ldr  w8, [x20]
    mov  w9, #EVENT
    cmp  w8, w9
    b.ne 90f
    // current car id -> w27; no current car: start without a swap
    adrp x8, GAME
    ldr  x8, [x8, :lo12:GAME]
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
    adrp x8, GAME
    ldr  x8, [x8, :lo12:GAME]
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
    // path = "<Documents>/race_selector_times.dat"
    bl   DOC_DIR
    str  x0, [sp]               // variadic argument, at [sp] at the call
    add  x0, sp, #PATH
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    // read the file if it exists
    add  x0, sp, #PATH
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
    bl   copy56                 // x0 = the record, kept
    bl   fix                    // v3: v2's 0 bests -> -1
    b    30f
21: // never raced (v3): record +0..+0x17 = -1, as the game's reset 0x100ab5ff4
    mov  x8, #-1
    stp  x8, x8, [x23]          // bestResult, +4, bestRaceTime, bestScore
    str  x8, [x23, #0x10]       // completionTime, +0x14
    strb wzr, [x23, #0x31]      // m_bCompleted
    mov  w8, #1
    strb w8, [x23, #0x32]       // m_bPreviouslyCompleted
30: str  w22, [x24, #12]
    str  w27, [x24, #16]
    // write the file
    add  x0, sp, #PATH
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
    mov  x2, x21
    ldp  x19, x20, [sp, #0x110]
    ldp  x21, x22, [sp, #0x120]
    ldp  x23, x24, [sp, #0x130]
    ldp  x25, x26, [sp, #0x140]
    ldp  x27, x28, [sp, #0x150]
    ldp  x29, x30, [sp, #0x160]
    add  sp, sp, #FRAME
    b    START

// x0 = file buffer, w1 = track, w2 = car id -> x0 = entry or 0. Leaf.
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

// Copies the 56-byte record at x1 to x0. Leaf.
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

mode_r:
    .asciz "rb"
mode_w:
    .asciz "wb"
path_fmt:
    .asciz "%s/race_selector_times.dat"
    .balign 4

// v3's new pieces, in a second block at 0x102b50410: the 756 bytes above
// end at 0x102b50304 and rr3_ios_username.py v3 has 0x102b50310..0x102b50404.
    .section .selext, "ax"

// x0 = record (v3). v2 wrote 0 for "never raced"; the game's value is -1.
// Each of m_bestResult (+0), m_bestRaceTime (+8), m_bestScore (+0xc),
// m_completionTime (+0x10) that is 0 becomes -1 (a real lap or race time
// is never 0). Leaf; w8, w9.
fix:
    mov  w9, #-1
    ldr  w8, [x0]               // m_bestResult
    cbnz w8, 1f
    str  w9, [x0]
1:  ldr  w8, [x0, #8]           // m_bestRaceTime
    cbnz w8, 2f
    str  w9, [x0, #8]
2:  ldr  w8, [x0, #0xc]         // m_bestScore
    cbnz w8, 3f
    str  w9, [x0, #0xc]
3:  ldr  w8, [x0, #0x10]        // m_completionTime
    cbnz w8, 4f
    str  w9, [x0, #0x10]
4:  ret

    .globl sel_gate
// v3. At 0x100254f0c: x0 = upload queue (0x1003e7edc), w1 = event id
// (loaded from [x21] at 0x100254f08), lr = 0x100254f10. Returns w0 = 1 for
// event 18130 (the row setup then returns at 0x100254f10 without touching
// the record); other events: tail call to 0x1003e8860 with x0, x1 as they
// came. Changes only w0, w9 and the flags.
sel_gate:
    mov  w9, #EVENT
    cmp  w1, w9
    b.eq 1f
    b    LB_PENDING
1:  mov  w0, #1
    ret
