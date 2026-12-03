// New code for ios/tools/rr3_ios_omp_contact.py v1.1 (`omp-contact@v2`;
// iOS RealRacing3 v14.0.1, arm64 Mach-O, md5
// 07616e0d167ff131019fb0cb305e37e5): the iOS port of
// tools/asm/rr3_omp_contact.s (Android rr3_omp_contact.py v2), issue #471:
// OMP car contact switched on by the server. Part of Project
// Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
// supported by Electronic Arts.
//
// - .text at 0x102b4fc00, this tool's slot 0x102b4fc00..0x102b4fc80 (0x102b50000 until 2026-11-26) of the
//   __TEXT gap after __eh_frame (zeros in i00). v2 uses 104 bytes; v1
//   (`--defsym V1=1`, below) 120.
// - Globals are reached by adrp + ldr (no GOT on iOS): game = [0x103251e60]
//   (Android [[GOT 0x1f6d5d8]]), omp = [0x103250cf0] (Android
//   [[GOT 0x1f6dac0]]). Game mode game+0xff58 (Android +0x10c78);
//   StartMatch reply field 6 omp+0x41c (as Android; copy 0x100454b88).
//   Car OMP-scale flag +0x698 (Android +0x690).
// - "Contact on" (the switch, as in v1): the game mode is 0x18 (OMP), omp
//   is not NULL and field 6 is not 0.
//
// v2: two entries, each reached with `b` from the i00 code.
//
// cave_mode (from 0x10049ef78, in the RuleSet_P2P_AntiGriefing tick
//   0x10049ed14 = Android 0xb2bdfc; vtable slot 7 of the class whose
//   typeinfo name is `24RuleSet_P2P_AntiGriefing`, 0x102382e7d): x19 = the
//   rule set, x21 = the remote player's car; w1 is the collision mode
//   passed to SetCollisionMode 0x10094a358 (Android 0xc280e4) at
//   0x10049ef80. 0x10049ef78 is reached only on the "normal" path (the
//   rule set's mode [x19+0x50], 6); lagging players, cars in the ghost map
//   and enable_opp_penalty_ghost take 0x10049ef68 (mode 4) and are not
//   changed. Contact on -> mode 0 (solid: SetCollisionMode sets +0x6e6 = 1,
//   so the pair loop and pair check treat the car like a local one). Else
//   i00's mode.
//   Uses x8/x9: after the call the tick goes to 0x10049ed94 (next car),
//   which writes w8 (0x10049ed84 or 0x10049edbc) and w9 (0x10049ede8 or
//   0x10049ef20) before reading them; SetCollisionMode writes w8/w9
//   itself.
//
// cave_force (from 0x10098bb3c, in the car-to-car impulse 0x10098b9c8 =
//   Android 0x15974ac, reached only in OMP mode: 0x10098bb28..0x10098bb38):
//   x19 / x20 = the two cars; w8 is scratch (SCALE 0x10098bb50 and
//   NO_SCALE's 0x10098bb7c reload x8; 0x10098bb74 sets the flags). i00
//   scales the impulse by car_collision_force_percentage (onlinemp.dat, 45;
//   getter 0x100459298) when car B's +0x698 bit 0 is set or car A's +0x698
//   is 1; v2 also scales whenever contact is on (as Android v2; v1's "or a
//   network car" is dropped).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_omp_contact.s -o c.o
//   ld.lld -Ttext=0x102b4fc00 --defsym=MODE_BACK=0x10049ef7c \
//     --defsym=SCALE=0x10098bb50 --defsym=NO_SCALE=0x10098bb74 \
//     --defsym=GAME_PTR=0x103251e60 --defsym=OMP_PTR=0x103250cf0 \
//     -e cave_mode -o c.elf c.o
//   llvm-objdump -d c.elf
// v1 (`omp-contact@v1`, `--version 1`): the same with
//   `llvm-mc --defsym V1=1 ...` and, for ld.lld, --defsym=PAIR_GO=0x10098a678
//   --defsym=PAIR_SKIP=0x10098ab5c instead of MODE_BACK, -e pair_check.
//
// v1 (i13; in game on Android: no contact, because RuleSet_P2P_AntiGriefing
// sets every connected player's car to mode 6 each frame and those cars are
// not network-controlled):
//
// pair_check (from 0x10098a668, in the car-pair check 0x10098a61c =
//   Android 0x1595e98): x20 = car A, x19 = car B; w8/w9 are scratch (GO
//   0x10098a678 reloads w8 and 0x10098a690 reloads x9 before any use;
//   SKIP 0x10098ab5c only restores the frame and returns). Replaces
//   `ldrb w8,[x20,#0x6d8]; tbnz w8,#0,skip; ldrb w8,[x19,#0x6d8];
//   tbnz w8,#0,skip` (skip any pair with a network-controlled car):
//   one network car goes on only when contact is on.
// force_scale (from 0x10098bb3c): i00's rule or either car network-
//   controlled (+0x6d8 bit 0) -> scale.

    .ifdef V1
    .text
    .globl pair_check
pair_check:
    ldrb    w8, [x20, #0x6d8]
    ldrb    w9, [x19, #0x6d8]
    tbnz    w8, #0, 1f
    tbz     w9, #0, go                  // two local cars: as i00
    b       2f
1:  tbnz    w9, #0, skip                // two network cars: as i00
2:  adrp    x8, GAME_PTR
    ldr     x8, [x8, :lo12:GAME_PTR]    // game
    mov     w9, #0xff58                 // game mode
    ldr     w9, [x8, x9]
    cmp     w9, #0x18                   // OMP
    b.ne    skip
    adrp    x8, OMP_PTR
    ldr     x8, [x8, :lo12:OMP_PTR]     // omp
    cbz     x8, skip
    ldr     w8, [x8, #0x41c]            // StartMatch reply field 6
    cbz     w8, skip
go: b       PAIR_GO
skip:
    b       PAIR_SKIP

    .globl force_scale
force_scale:
    ldrb    w8, [x19, #0x698]
    tbnz    w8, #0, 3f                  // as i00: car B's flag, bit 0
    ldrb    w8, [x20, #0x698]
    cmp     w8, #1                      // as i00: car A's flag == 1
    b.eq    3f
    ldrb    w8, [x19, #0x6d8]
    tbnz    w8, #0, 3f
    ldrb    w8, [x20, #0x6d8]
    tbnz    w8, #0, 3f
    b       NO_SCALE
3:  b       SCALE
    .else
    .text
    .globl cave_mode
cave_mode:
    ldr     w1, [x19, #0x50]            // as i00 (6)
    adrp    x8, GAME_PTR
    ldr     x8, [x8, :lo12:GAME_PTR]    // game
    mov     w9, #0xff58                 // game mode
    ldr     w9, [x8, x9]
    cmp     w9, #0x18                   // OMP
    b.ne    1f
    adrp    x8, OMP_PTR
    ldr     x8, [x8, :lo12:OMP_PTR]     // omp
    cbz     x8, 1f
    ldr     w8, [x8, #0x41c]            // StartMatch reply field 6
    cbz     w8, 1f
    mov     w1, wzr                     // contact on: mode 0
1:  b       MODE_BACK                   // mov x0, x21; bl SetCollisionMode

    .globl cave_force
cave_force:
    ldrb    w8, [x19, #0x698]
    tbnz    w8, #0, 2f                  // as i00: car B's flag, bit 0
    ldrb    w8, [x20, #0x698]
    cmp     w8, #1                      // as i00: car A's flag == 1
    b.eq    2f
    adrp    x8, OMP_PTR                 // new: contact on -> scale
    ldr     x8, [x8, :lo12:OMP_PTR]
    cbz     x8, 3f
    ldr     w8, [x8, #0x41c]
    cbnz    w8, 2f
3:  b       NO_SCALE
2:  b       SCALE
    .endif
