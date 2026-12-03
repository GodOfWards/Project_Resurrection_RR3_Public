// New code for the iOS port of tools/rr3_selector_p2p.py v3 (Race
// Selector P2P mode: phones meet only with the same track and laps,
// issue #469, and never land in an OMP room, issue #689). iOS RealRacing3 v14.0.1, arm64 Mach-O,
// md5 07616e0d167ff131019fb0cb305e37e5.
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// The Debug Race Selector's P2P mode (mode 24) joins an MP room keyed by
//   event = ([omp+0x4c8] % 10) * 1000 + env * 100 + [mp+0x120]
// built by the two OMP event builders (0x10045015c, 0x100450658), with
// mp = [[game+0x47a0]+0x188]. The selector has slot -1 and nothing sets
// [mp+0x120] for it: the event is -1000 + a leftover. Same as Android
// (docs/details/selector-p2p-details.md); this code does what Android's
// v3 does:
//   F     the selector's matchmaking call (its tail call 0x100a6019c) runs
//         with [mp+0x120] = 0x5e1e0000 | laps (the marker) and strips it
//         back to the laps afterwards, whatever happened.
//   A, B  with the marker: the builders use -(track * 4096 + laps * 16)
//         instead of [mp+0x120] (track from the selector's track holder),
//         strip the marker and use slot -1 whatever slot is left, so the
//         event is -1000 + env * 100 - 4096 * track - 16 * laps. Without
//         it: as the original (OMP races, whatever the slot).
//   C, D  the lap slider is on in P2P mode (both selector UIs).
//   E     P2P start copies the slider's laps into [mp+0x120].
// Assembled with --defsym V2=1 it gives v2 (`selector-p2p@v2`: A/B test
// slot < 0, no F); with --defsym V1=1, v1 (`selector-p2p`): A and B only,
// -(track * 1024).
//
// GAMEPTR 0x103251e60 (the game global, as E's x8 = [x26] at
// 0x100a600d8); MATCH 0x100450074 (OMP matchmaking, Android 0xf76084).
//
// Placed at 0x102b52a00, in the zero tail of the r-x __TEXT segment
// (slot 0x102b52a00..0x102b52e00, allocated by the coordinator).
//
// Hooks (the tool writes them; every original word read in the i00 file):
//   0x100a6019c  selector start 0x100a6009c, end of the mode 24 branch: the
//                tail call `b 0x100450074` (b6 bf e7 17) -> b p2p_f
//                (v3 only; Android 0x9f5700 `bl 0xf76084`). Reached only
//                from 0x100a600e4 (E) straight down: the car checks
//                0x100a600ec / 0x100a60100 leave to 0x100a60258, no branch
//                lands in 0x100a60154..0x100a601a0. x0 = omp
//                ([0x103250cf0]); the frame is already popped.
//   v3 A/B differ from v2: iOS loads the slot just after the hooked load,
//   so with the marker they skip that load (lr + 4) and set it themselves
//   (x8 = -1 in builder 1, x27 = -1 in builder 2).
//   0x1004501b4  builder 1, `ldr w20, [x8, #0x120]` (14 21 41 b9) -> bl p2p_a
//                (Android 0xf76210). Here the slot is not loaded yet (iOS
//                loads it just after, 0x1004501b8 `ldrsw x8, [x19, #0x4c8]`),
//                so the cave reads it from x19 (= omp, 0x10045017c).
//                Live after the hook: callee-saved only (x8 is rewritten
//                at 0x1004501b8, x9/x10 at 0x1004501bc.., x0 is not read
//                before the env getter 0x100454188, which takes none).
//   0x100450694  builder 2, `ldr w26, [x22, #0x120]` (da 22 41 b9) -> bl p2p_b
//                (Android 0xf766f8). 0x100450698 reads `[x0, #0x4c8]`: x0
//                (= x19 = omp, 0x10045067c) is put back.
//   0x100a60f78  screen mode properties 0x100a60f10 (a leaf), the default
//                path's `strh wzr, [x0, #0x20]` (1f 40 00 79) -> b p2p_c
//                (Android 0x9f63c0); w8 = the mode, w9 is written
//                (0x100a60f80 `mov w9, #1`) before any read.
//   0x100a610bc  ImGui selector setup 0x100a60fb4, the default path's
//                `strh wzr, [x19, #0x28]` (7f 52 00 79) -> b p2p_d
//                (Android 0x9f64f4); w9 written (0x100a610c8) or never read
//                again (0x100a610a0..0x100a61190).
//   0x100a600e4  selector start 0x100a6009c, mode 24 branch, `add x0, x8,
//                #0xa50` (00 41 29 91) -> bl p2p_e (Android 0x9f5678);
//                x0 = this (selector config: laps at +0x10, as the race
//                start reads it at 0x100a60948 `ldr w8, [x25, #0x10]`),
//                x8 = game; x9, x10 dead (0x100a600e8 is a call); the
//                function saved x30 in its prologue.
//
// iOS addresses (read in the i00 file):
//   HOLDER   0x103250cf8  the selector's track holder (an encrypted int,
//                         8 bytes): written at 0x100a60150 `str x20, [x21]`
//                         after 0x1000295cc(…, track) (= Android GOT
//                         0x1f6dc20 cell); read at 0x1004549f0 by the
//                         StartMatch answer (= Android 0xf7add4: getter,
//                         `cmn w0, #1`, track setter 0x1006115fc, reset).
//   TRACK_ID 0x100029548  encrypted-int getter (= Android 0x991c8c, called
//                         on the holder's address as at 0x1004549f8).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_selector_p2p.s -o p.o
//     (v2: add --defsym V2=1; v1: add --defsym V1=1)
//   ld.lld --no-relax -Ttext=0x102b52a00 \
//     --defsym=HOLDER=0x103250cf8 --defsym=TRACK_ID=0x100029548 \
//     --defsym=C_BACK=0x100a60f7c --defsym=D_BACK=0x100a610c0 \
//     --defsym=GAMEPTR=0x103251e60 --defsym=MATCH=0x100450074 \
//     -e p2p_a -o p.elf p.o
//   llvm-objcopy -O binary --only-section=.text p.elf p.bin

    .equ P2P_MODE, 0x18         // GAMETEXT_P2P in the selector's mode table
    .equ SLOT, 0x4c8            // omp: the OMP race slot (-1 in the selector)
    .equ MP_EVENT, 0x120        // mp: the event's last part
    .equ MARK, 0x5e1e0000       // v3: [mp+0x120] = MARK | laps during F's call

    .text
    .globl p2p_a, p2p_b

.ifdef V1
// ---- v1: the track only --------------------------------------------------
p2p_a:
    ldr   w20, [x8, #MP_EVENT]  // the replaced load
    ldrsw x9, [x19, #SLOT]
    tbnz  x9, #63, 1f           // slot < 0: the selector
    ret
1:  stp   x29, x30, [sp, #-16]!
    mov   x29, sp
    adrp  x0, HOLDER
    add   x0, x0, :lo12:HOLDER
    bl    TRACK_ID
    neg   w20, w0, lsl #10      // -(track * 1024)
    ldp   x29, x30, [sp], #16
    ret

p2p_b:
    ldr   w26, [x22, #MP_EVENT]
    ldrsw x9, [x19, #SLOT]
    tbnz  x9, #63, 1f
    ret
1:  stp   x29, x30, [sp, #-16]!
    mov   x29, sp
    adrp  x0, HOLDER
    add   x0, x0, :lo12:HOLDER
    bl    TRACK_ID
    neg   w26, w0, lsl #10
    mov   x0, x19               // read at 0x100450698
    ldp   x29, x30, [sp], #16
    ret

.else
.ifdef V2
// ---- v2: track and laps, while the slot is < 0 ---------------------------
p2p_a:
    ldr   w20, [x8, #MP_EVENT]  // the replaced load (the laps E wrote)
    ldrsw x9, [x19, #SLOT]      // omp's slot
    tbnz  x9, #63, 1f           // slot < 0: the selector
    ret
1:  stp   x29, x30, [sp, #-16]!
    mov   x29, sp
    adrp  x0, HOLDER
    add   x0, x0, :lo12:HOLDER
    bl    TRACK_ID              // x20 is callee-saved: the laps survive
    and   w20, w20, #0xff
    lsl   w20, w20, #4          // laps * 16
    add   w20, w20, w0, lsl #12 // + track * 4096
    neg   w20, w20
    ldp   x29, x30, [sp], #16
    ret

p2p_b:
    ldr   w26, [x22, #MP_EVENT]
    ldrsw x9, [x19, #SLOT]
    tbnz  x9, #63, 1f
    ret
1:  stp   x29, x30, [sp, #-16]!
    mov   x29, sp
    adrp  x0, HOLDER
    add   x0, x0, :lo12:HOLDER
    bl    TRACK_ID
    and   w26, w26, #0xff
    lsl   w26, w26, #4
    add   w26, w26, w0, lsl #12
    neg   w26, w26
    mov   x0, x19               // read at 0x100450698
    ldp   x29, x30, [sp], #16
    ret

.else
// ---- v3: the builders follow F's marker, not the slot --------------------
// [mp+0x120] = 0x5e1e0000 | laps only while F's call runs. With the
// marker, A/B take the selector event, strip the marker (laps back) and
// give the builder slot -1 by skipping its slot load (return to lr + 4).
p2p_a:
    ldr   w20, [x8, #MP_EVENT]  // the replaced load
    lsr   w9, w20, #8
    mov   w10, #(MARK >> 8) & 0xffff
    movk  w10, #MARK >> 24, lsl #16
    cmp   w9, w10               // the marker?
    b.eq  1f
    ret                         // no: as the original
1:  and   w20, w20, #0xff       // laps
    str   w20, [x8, #MP_EVENT]  // marker off
    stp   x29, x30, [sp, #-16]!
    mov   x29, sp
    adrp  x0, HOLDER
    add   x0, x0, :lo12:HOLDER
    bl    TRACK_ID              // x20 is callee-saved: the laps survive
    lsl   w20, w20, #4          // laps * 16
    add   w20, w20, w0, lsl #12 // + track * 4096
    neg   w20, w20
    mov   x8, #-1               // slot -1 for 0x1004501bc..0x1004501d8 (% 10)
    ldp   x29, x30, [sp], #16
    add   x30, x30, #4          // skip 0x1004501b8 `ldrsw x8, [x19, #0x4c8]`
    ret

p2p_b:
    ldr   w26, [x22, #MP_EVENT]
    lsr   w9, w26, #8
    mov   w10, #(MARK >> 8) & 0xffff
    movk  w10, #MARK >> 24, lsl #16
    cmp   w9, w10
    b.eq  1f
    ret
1:  and   w26, w26, #0xff
    str   w26, [x22, #MP_EVENT]
    stp   x29, x30, [sp, #-16]!
    mov   x29, sp
    adrp  x0, HOLDER
    add   x0, x0, :lo12:HOLDER
    bl    TRACK_ID
    lsl   w26, w26, #4
    add   w26, w26, w0, lsl #12
    neg   w26, w26
    mov   x27, #-1              // slot -1 (read at 0x1004509ec, 0x100450a00)
    mov   x0, x19               // x0 = omp as the builder had it
    ldp   x29, x30, [sp], #16
    add   x30, x30, #4          // skip 0x100450698 `ldrsw x27, [x0, #0x4c8]`
    ret
.endif

// ---- v2 and v3: lap slider and P2P start ---------------------------------
    .globl p2p_c, p2p_d, p2p_e
// screen UI (0x100a60f10 is a leaf: entered with b)
p2p_c:
    cmp   w8, #P2P_MODE
    cset  w9, eq
    strh  w9, [x0, #0x20]       // laps slider on for P2P only; 2nd byte 0
    b     C_BACK

// ImGui UI
p2p_d:
    cmp   w8, #P2P_MODE
    cset  w9, eq
    strh  w9, [x19, #0x28]
    b     D_BACK

// P2P start: x0 = this (selector config), x8 = game
p2p_e:
    ldr   w9, [x0, #0x10]       // the slider's laps
    ldr   x10, [x8, #0x47a0]
    ldr   x10, [x10, #0x188]    // mp
    cbz   x10, 1f               // (iOS only: no mp, nothing written)
    str   w9, [x10, #MP_EVENT]  // read by A/B inside 0x100450074
1:  add   x0, x8, #0xa50        // the replaced instruction
    ret

.ifndef V2
// ---- v3: F, the selector's matchmaking call -----------------------------
// Entered with b from the selector start's tail call 0x100a6019c (its
// frame is already gone: x30 = its caller, x0 = omp). Marker on, the
// call, marker off whatever happened; x0/x1 (its result) kept.
    .globl p2p_f
p2p_f:
    stp   x29, x30, [sp, #-16]!
    mov   x29, sp
    adrp  x9, GAMEPTR
    ldr   x9, [x9, :lo12:GAMEPTR] // game
    ldr   x9, [x9, #0x47a0]
    ldr   x9, [x9, #0x188]      // mp
    cbz   x9, 1f
    ldr   w10, [x9, #MP_EVENT]  // the laps E put there
    and   w10, w10, #0xff
    movk  w10, #MARK >> 16, lsl #16 // marker on: 0x5e1e00LL
    str   w10, [x9, #MP_EVENT]
1:  bl    MATCH                 // matchmaking (the replaced tail call)
    adrp  x9, GAMEPTR
    ldr   x9, [x9, :lo12:GAMEPTR]
    ldr   x9, [x9, #0x47a0]
    ldr   x9, [x9, #0x188]
    cbz   x9, 2f
    ldr   w10, [x9, #MP_EVENT]
    and   w10, w10, #0xff       // marker off, whatever happened
    str   w10, [x9, #MP_EVENT]
2:  ldp   x29, x30, [sp], #16
    ret
.endif
.endif
