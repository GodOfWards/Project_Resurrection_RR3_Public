// New code for tools/rr3_omp_contact.py v3 (`omp-contact@v3`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #471.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0xfed000, the start of the free end of the dead benchmark
//   table filler 0xfec9c4..0xfede6c (tables/lib-code-caves.csv; requires
//   nothing). #471 uses 0xfed000..0xfed080; #639 uses 0xfed080.. (agreed
//   2026-11-13). v2 and v3 use 29 of the 32 words (0xfed000..0xfed074).
// - Two entries, each reached with `b` from the develified code.
// - "Contact on" (the switch, as in v1): the game mode
//   ([[GOT 0x1f6d5d8]]+0x10c78) is 0x18 (OMP), omp = [[GOT 0x1f6dac0]] is
//   not NULL and bit 0 of the StartMatch reply's field 6 (omp+0x41c) is set.
//   v3 (#1524): `tbz`/`tbnz w8, #0` at both reads; v2 had `cbz`/`cbnz w8`
//   (any bit = contact on). Bit 1 is slipstream (omp-slipstream@v1), bit 2
//   the session-room marker (omp-session@v1): neither turns contact on.
//
// cave_mode (from 0xb2c050, in the RuleSet_P2P_AntiGriefing tick
//   0xb2bdfc): x19 = the rule set, x21 = the remote player's car; w1 is
//   the collision mode passed to SetCollisionMode 0xc280e4 at 0xb2c058.
//   0xb2c050 is reached only on the "normal" path (the rule set's mode
//   `[x19+0x50]`, 6); lagging slots, cars in the ghost map and
//   enable_opp_penalty_ghost take 0xb2c048 (mode 4) and are not changed.
//   Contact on -> mode 0 (solid: SetCollisionMode sets +0x6da = 1, so the
//   pair loop and pair check treat the car like a local one; 0x159bea4
//   draws it at opacity 1.0). Else the develified mode.
//   Uses x8/x9: after 0xb2c054 the code calls SetCollisionMode (which
//   writes w8..w10 itself), then loops to 0xb2be78, which writes w8 at
//   0xb2bea0 before reading it; x9 is next read only after being written.
//
// cave_force (from 0x1597624, in the car-to-car impulse 0x15974ac, only
//   reached in OMP mode, 0x1597618..0x1597620): x19 / x20 = the two cars;
//   x8 is scratch (0x1597634 and 0x1597664.. reload x8). Develified scales
//   the impulse by car_collision_force_percentage (onlinemp.dat, 45) when
//   either car has +0x690 set; v2 also scales whenever contact is on
//   (Tom, 2026-11-16: 45% for now). v1's "or a network car" is dropped.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_contact.s -o c.o
//   ld.lld -Ttext=0xfed000 --defsym=MODE_BACK=0xb2c054 \
//     --defsym=SCALE=0x1597634 --defsym=NO_SCALE=0x1597664 \
//     --defsym=GOT_PAGE=0x1f6d000 -e cave_mode -o c.elf c.o
//   llvm-objdump -d c.elf

    .text
    .globl cave_mode
cave_mode:
    ldr     w1, [x19, #0x50]            // as develified (6)
    adrp    x8, GOT_PAGE
    ldr     x8, [x8, #0x5d8]            // GOT 0x1f6d5d8 -> game pointer
    ldr     x8, [x8]
    mov     w9, #0xc78
    movk    w9, #0x1, lsl #16           // 0x10c78: game mode
    ldr     w9, [x8, x9]
    cmp     w9, #0x18                   // OMP
    b.ne    1f
    adrp    x8, GOT_PAGE
    ldr     x8, [x8, #0xac0]            // GOT 0x1f6dac0 -> omp pointer
    ldr     x8, [x8]
    cbz     x8, 1f
    ldr     w8, [x8, #0x41c]            // StartMatch reply field 6
    tbz     w8, #0, 1f                  // bit 0: contact (v2: cbz w8)
    mov     w1, wzr                     // contact on: mode 0
1:  b       MODE_BACK                   // mov x0, x21; bl SetCollisionMode

    .globl cave_force
cave_force:
    ldrb    w8, [x19, #0x690]           // develified rule
    cbnz    w8, 2f
    ldrb    w8, [x20, #0x690]
    cbnz    w8, 2f
    adrp    x8, GOT_PAGE                // new: contact on -> scale
    ldr     x8, [x8, #0xac0]
    ldr     x8, [x8]
    cbz     x8, 3f
    ldr     w8, [x8, #0x41c]
    tbnz    w8, #0, 2f                  // bit 0: contact (v2: cbnz w8)
3:  b       NO_SCALE
2:  b       SCALE
