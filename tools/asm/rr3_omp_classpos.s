// New code for tools/rr3_omp_classpos.py v1 (`omp-classpos@v1`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #831.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// OMP live position per class: the HUD shows the player's position among
// the cars of their own class (research: analysis/online-multiplayer.md,
// "Live race position per class", #795).
//
// - .text at 0xfed4cc, in the free end of the dead benchmark table filler
//   0xfec9c4..0xfede6c (tables/lib-code-caves.csv; requires nothing),
//   right after #783's update-link (0xfed480..0xfed4cc).
// - Reached from 0x1017b30 `bl 0xf6fef8` (StandardHud::SetPosition(hud,
//   car, rank+1, cars)) in the race ranking 0x10177e4, so x30 = 0x1017b34.
//   The ranking's registers there:
//     x0 HUD, x1 car object, w2 rank+1, w3 car count ([R+0x18]),
//     x19 R (rule set), x20 rank (0-based), x21 order array (int32,
//     order[k] = car index, k < rank are the cars ahead).
//   x19..x28 belong to the ranking: x22..x24 are saved and restored here,
//   x19..x21 only read.
// - Gate: the game mode [[GOT 0x1f6d5d8]]+0x10c78 is 0x18 (OMP; the value
//   the ranking itself tests at 0x10178e0) and mp = [[game+0x54c0]+0x188]
//   is not NULL. Otherwise: straight to SETPOS, nothing changed.
// - cls[43] on the stack, zeroed. For each roster slot s < 43
//   (slot = mp + 0x158 + s*0x308) that is used (byte [slot+0x1c4] != 0):
//   ci = LOOKUP(mp, slot) (0x12e7e4c, the slot -> car index map at
//   mp+0x83b0; -1 when not mapped); if ci < [R+0x18] and ci < 43
//   (unsigned, so -1 is out): cls[ci] = [slot + CLASS_FIELD].
// - pos = 1 + the number of k < rank with cls[order[k]] == cls[order[rank]]
//   (a car index >= 43 has class 0). With every class 0, pos = rank + 1:
//   the overall position, as develified.
// - x0, x1, w3, x30 restored, w2 = pos, then `b SETPOS`.
//
// CLASS_FIELD: the roster slot field carrying the class (#831 Q1):
//   0x2e4 = LOBBY_SETTINGS (msg 6) flag bit 11, no reader in the lib
//   (final, Tom 2026-11-23; bit 10 at 0x2e0 is not used). Keep it equal
//   to CLASS_FIELD in tools/rr3_omp_classpos.py.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj --defsym=CLASS_FIELD=0x2e4 \
//     rr3_omp_classpos.s -o c.o
//   ld.lld -Ttext=0xfed4cc --defsym=SETPOS=0xf6fef8 \
//     --defsym=LOOKUP=0x12e7e4c --defsym=GOT_PAGE=0x1f6d000 \
//     -e classpos -o c.elf c.o
//   llvm-objdump -d c.elf

    .text
    .globl classpos
classpos:
    adrp    x9, GOT_PAGE
    ldr     x9, [x9, #0x5d8]            // GOT 0x1f6d5d8 -> game pointer
    ldr     x9, [x9]                    // game
    mov     w10, #0xc78
    movk    w10, #0x1, lsl #16          // 0x10c78: game mode
    ldr     w10, [x9, x10]
    cmp     w10, #0x18                  // OMP
    b.ne    9f
    ldr     x10, [x9, #0x54c0]          // OnlineComm
    cbz     x10, 9f
    ldr     x10, [x10, #0x188]          // mp (NULL outside multiplayer)
    cbz     x10, 9f

    stp     x29, x30, [sp, #-0xf0]!
    mov     x29, sp
    stp     x0, x1, [sp, #0x10]         // HUD, car
    stp     x3, x22, [sp, #0x20]        // count, ranking's x22
    stp     x23, x24, [sp, #0x30]       // ranking's x23, x24
    mov     x22, x10                    // mp
    add     x9, sp, #0x40               // cls[43] (176 bytes)
    mov     w10, #22
1:  str     xzr, [x9], #8
    subs    w10, w10, #1
    b.ne    1b

    add     x23, x22, #0x158            // slot 0
    mov     w24, #43
2:  ldrb    w8, [x23, #0x1c4]           // slot used?
    cbz     w8, 3f
    mov     x0, x22
    mov     x1, x23
    bl      LOOKUP                      // car index or -1
    ldr     w8, [x19, #0x18]            // cars
    cmp     w0, w8
    b.hs    3f
    cmp     w0, #43
    b.hs    3f
    ldr     w9, [x23, #CLASS_FIELD]     // the slot's class
    add     x10, sp, #0x40
    str     w9, [x10, w0, uxtw #2]
3:  add     x23, x23, #0x308
    subs    w24, w24, #1
    b.ne    2b

    add     x10, sp, #0x40
    ldr     w8, [x21, x20, lsl #2]      // own car
    mov     w12, wzr
    cmp     w8, #43
    b.hs    4f
    ldr     w12, [x10, w8, uxtw #2]     // own class
4:  mov     w2, #1
    mov     x11, xzr                    // k
5:  cmp     x11, x20
    b.hs    7f
    ldr     w8, [x21, x11, lsl #2]      // car ahead
    add     x11, x11, #1
    mov     w9, wzr
    cmp     w8, #43
    b.hs    6f
    ldr     w9, [x10, w8, uxtw #2]
6:  cmp     w9, w12
    cinc    w2, w2, eq
    b       5b

7:  ldp     x0, x1, [sp, #0x10]
    ldp     x3, x22, [sp, #0x20]
    ldp     x23, x24, [sp, #0x30]
    ldp     x29, x30, [sp], #0xf0
9:  b       SETPOS
