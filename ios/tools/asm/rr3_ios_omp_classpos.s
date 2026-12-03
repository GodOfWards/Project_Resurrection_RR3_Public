// New code for ios/tools/rr3_ios_omp_classpos.py v1.0 (`omp-classpos@v1`;
// iOS RealRacing3 v14.0.1, arm64 Mach-O, md5
// 07616e0d167ff131019fb0cb305e37e5): the iOS port of
// tools/asm/rr3_omp_classpos.s (Android rr3_omp_classpos.py v1), issue
// #831: OMP live position per class. Part of Project Resurrection's work
// on Real Racing 3. Not affiliated with, endorsed or supported by
// Electronic Arts.
//
// The HUD shows the player's position among the cars of their own class
// (research: analysis/online-multiplayer.md, "Live race position per
// class", #795; Android doc docs/details/omp-class-position-details.md).
//
// - .text at 0x102b51d00, this tool's slot 0x102b51d00..0x102b52000 of the
//   __TEXT gap (zeros in i00). 252 bytes (63 words; Android 65: the iOS
//   gate needs no GOT load).
// - Reached from 0x100492700 `bl 0x10040baa0` (StandardHud::SetPosition(hud,
//   car, rank+1, cars); Android 0x1017b30 -> 0xf6fef8) in the race ranking
//   (Android 0x10177e4), so x30 = 0x100492704. The ranking's registers
//   there, as on Android:
//     x0 HUD, x1 car object, w2 rank+1, w3 car count ([R+0x18]),
//     x19 R (rule set), x20 rank (0-based), x21 order array (int32 at
//     sp+0x224, order[k] = car index, k < rank are the cars ahead).
//   x19..x28 belong to the ranking: x22..x24 are saved and restored here,
//   x19..x21 only read.
// - Globals by adrp + ldr (no GOT on iOS): game = [0x103251e60] (Android
//   [[GOT 0x1f6d5d8]]); game mode game+0xff58 (Android +0x10c78);
//   OnlineComm game+0x47a0 (Android +0x54c0); mp = [OnlineComm+0x188].
// - Gate: the game mode is 0x18 (OMP) and mp is not NULL. Otherwise:
//   straight to SETPOS, nothing changed.
// - cls[43] on the stack, zeroed. For each roster slot s < 43
//   (slot = mp + 0x158 + s*0x308, as Android) that is used (byte
//   [slot+0x1c4] != 0): ci = LOOKUP(mp, slot) (0x100610398 = Android
//   0x12e7e4c, the slot -> car index map at mp+0x83b0; -1 when not mapped);
//   if ci < [R+0x18] and ci < 43 (unsigned, so -1 is out):
//   cls[ci] = [slot + CLASS_FIELD].
// - pos = 1 + the number of k < rank with cls[order[k]] == cls[order[rank]]
//   (a car index >= 43 has class 0). With every class 0, pos = rank + 1:
//   the overall position, as i00.
// - x0, x1, w3, x30 restored, w2 = pos, then `b SETPOS`.
//
// CLASS_FIELD: the roster slot field carrying the class (#831 Q1), as
//   Android: 0x2e4 = LOBBY_SETTINGS (msg 6) flag bit 11 (iOS reader
//   0x100607860; final, Tom 2026-11-23); bit 10 (0x2e0, 0x100607844) is
//   not used. Keep it equal to CLASS_FIELD in
//   ios/tools/rr3_ios_omp_classpos.py and Android's tool.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj --defsym=CLASS_FIELD=0x2e4 \
//     rr3_ios_omp_classpos.s -o c.o
//   ld.lld -Ttext=0x102b51d00 --defsym=SETPOS=0x10040baa0 \
//     --defsym=LOOKUP=0x100610398 --defsym=GAME_PTR=0x103251e60 \
//     -e classpos -o c.elf c.o
//   llvm-objdump -d c.elf

    .text
    .globl classpos
classpos:
    adrp    x9, GAME_PTR
    ldr     x9, [x9, :lo12:GAME_PTR]    // game
    mov     w10, #0xff58                // game mode
    ldr     w10, [x9, x10]
    cmp     w10, #0x18                  // OMP
    b.ne    9f
    ldr     x10, [x9, #0x47a0]          // OnlineComm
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
