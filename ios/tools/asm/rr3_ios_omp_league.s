// New code for ios/tools/rr3_ios_omp_league.py v1..v3 (`omp-league@v1`..`@v3`),
// the iOS port of tools/rr3_omp_league.py (RealRacing3 14.0.1 iOS, i00),
// issues #961, #1109. Every site: ios/docs/details/ios-patch-details.md
// ("OMP league from the server").
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// The OMP schedule object (Android's [[GOT 0x1f6dac0]]) is [0x103250cf0]
// on iOS (the debug menu's Force Schedule Sync 0x10030a200 loads it there,
// as Android's 0xe4e5b0). Its fields are at Android's offsets: +0x1a8 =
// 10536 field 32 (the reply handler 0x10044f760 copies 20 bytes there, as
// Android's 0xf75764), +0x1cc = status.
//
// .text, v1: league_from_server replaces `mov w8, #1` at 0x1007c3284
//   (Race Now, Android 0x14ca1d0, just before `str w8, [x24, #0x120]` sets
//   the phone's league mp+0x120). The caller holds in x23 the address of
//   the schedule pointer (0x1007c3250: adrp/add 0x103250cf0). Returns w8 =
//   the schedule's +0x1a8 when 1..3, else 1 (as i00). Uses x8, x9; x9 is
//   dead there (the next call, operator new at 0x1007c3290, clobbers it).
//   The caller saved x30 on entry.
//
// .prr_entry, v2: league_for_entry replaces `ldr w20, [x8, #0x120]` at
//   0x100450d1c (Android 0xf76e18) in 0x100450b3c (Android 0xf76bf8), the
//   function every OMP entry calls before car select. Here x8 = mp (iOS
//   loads mp into x8 at 0x100450d18; Android had the GOT slot in x8, so the
//   iOS cave loads the schedule itself). w20 = the schedule's +0x1a8 when
//   1..3, also stored in mp+0x120; else w20 = mp+0x120 (as i00). Uses x10,
//   x11 (written before any read on every path after the call; the caller
//   reloads x8 at 0x100450d20). 0x100450b3c saved x30 on entry.
//
// .prr_sync, v3: sync_on_invite replaces `adrp x8, 0x103287000` at
//   0x100452ef8 (Android 0xf790e8) in the OMP invite handler 0x100452eb8
//   (Android 0xf790ac, the CONFIRM popup for an rr3://MultiplayerInvite
//   link). It calls OnlineMultiplayerSchedule::SyncData(sched, 1)
//   (0x10044f3d4, Android 0xf753d4), as the debug menu's Force Schedule
//   Sync (0x10030a200) does, then redoes the moved adrp. At 0x100452ef8 the
//   handler has saved x19..x30 (0x100452eb8..0x100452ecc), moved its
//   arguments to x19..x21, set x26 (0x100452ee4) and stored the stack guard
//   (0x100452ef4); up to its next call (0x100452f0c) it reads only x8,
//   which the cave sets as the moved adrp did. SyncData keeps x19..x28.
//   sp is 16-aligned there (0x60 + 0x230).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_omp_league.s -o l.o
//   ld.lld -Ttext=0x102b52540 --section-start=.prr_entry=0x102b52560 \
//     --section-start=.prr_sync=0x102b52590 --defsym=SCHED=0x103250cf0 \
//     --defsym=SYNC_DATA=0x10044f3d4 --defsym=INVITE_PAGE=0x103287000 \
//     -e league_from_server -o l.elf l.o
//   llvm-objdump -d l.elf

    .text
    .globl league_from_server
league_from_server:
    ldr  x8, [x23]              // the OMP schedule object (null before it exists)
    cbz  x8, 1f
    ldr  w8, [x8, #0x1a8]       // 10536 field 32: the league from the server
    sub  w9, w8, #1
    cmp  w9, #2
    b.ls 2f                     // 1..3: keep it
1:  mov  w8, #1                 // else league 1, as i00
2:  ret

// ---------------------------------------------------------------- v2
    .section .prr_entry, "ax"
    .globl league_for_entry
league_for_entry:
    adrp x10, SCHED
    ldr  x10, [x10, :lo12:SCHED] // the OMP schedule object (null before it exists)
    cbz  x10, 1f
    ldr  w11, [x10, #0x1a8]     // 10536 field 32 (or the league card's last tap)
    sub  w10, w11, #1
    cmp  w10, #2
    b.hi 1f
    mov  w20, w11
    str  w20, [x8, #0x120]      // the phone's league follows the schedule
    ret
1:  ldr  w20, [x8, #0x120]      // as i00
    ret

// ---------------------------------------------------------------- v3
    .section .prr_sync, "ax"
    .globl sync_on_invite
sync_on_invite:
    stp  x29, x30, [sp, #-16]!
    adrp x8, SCHED
    ldr  x0, [x8, :lo12:SCHED]  // sched
    mov  w1, #1                 // force
    bl   SYNC_DATA              // 0x10044f3d4, OnlineMultiplayerSchedule::SyncData
    ldp  x29, x30, [sp], #16
    adrp x8, INVITE_PAGE        // the moved instruction
    ret
