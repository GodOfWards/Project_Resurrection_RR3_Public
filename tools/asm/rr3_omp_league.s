// New code for tools/rr3_omp_league.py v1..v3 (`omp-league@v1`..`@v3`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #961 stage 1.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0xfed84c, in the free end of the dead benchmark table filler
//   0xfec9c4..0xfede6c (tables/lib-code-caves.csv; requires nothing),
//   right after rr3_debug_menu.py settings-v7 (0xfed800..0xfed84c).
// - league_from_server replaces `mov w8, #1` at 0x14ca1d0 (Race Now, just
//   before `str w8, [x22, #0x120]` sets the phone's OMP league mp+0x120
//   and MemberStatus 10548 reports it). The caller holds in x24 the address
//   of the OMP schedule object's pointer (GOT 0x1f6dac0, loaded at
//   0x14ca1a0; the constructor stores the object there at 0x10ac99c).
//   Returns w8 = the schedule's +0x1a8 (10536 field 32, which CC sets to
//   the player's league in the lib's numbering: 1 = A, 2 = B, 3 = C) when
//   it is 1..3, else 1 (as develified). Uses only x8 and x9; x9 is dead at
//   the call site (the next call, operator new at 0x14ca1dc, clobbers it).
//   x30 is the caller's to restore (the function saved it on entry).
//
// v2 (`omp-league@v2`): league_for_entry, section .prr_entry at 0x1584674
//   (the free end of the unreferenced physics-state compare routine
//   0x1583704..0x15846a8, tables/lib-code-caves.csv; requires nothing).
//   It replaces `ldr w20, [x9, #0x120]` at 0xf76e18 in 0xf76bf8, the
//   function every OMP entry calls before car select (matchmaking from
//   0xf766ac, the host's invite room from 0xf76198, the invited friend's
//   CONFIRM from 0xf79e38; analysis/mp-invites.md section 6). It reads the
//   phone's league mp+0x120 (x9 = mp) to pick car list 1 / 2 / other, and
//   only Race Now sets mp+0x120 first, so an invite used whatever the last
//   race left. With v2: w20 = the schedule's +0x1a8 (10536 field 32, or the
//   league card's last tap) when it is 1..3, also stored in mp+0x120;
//   else w20 = mp+0x120 (as develified). The caller holds in x8 the GOT
//   slot of the OMP schedule object (0xf76e14, [GOT 0x1f6dac0]) and still
//   needs it (0xf76e20), so x8 is kept. Uses x10 and x11 (written before
//   any read on every path after the call). 0xf76bf8 saved x30 on entry
//   (0xf76bfc).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_league.s -o l.o
//   ld.lld -Ttext=0xfed84c --section-start=.prr_entry=0x1584674 \
//     --section-start=.prr_sync=0x1b4ff48 --defsym=GOT_PAGE=0x1f6d000 \
//     --defsym=SYNC_DATA=0xf753d4 -e league_from_server -o l.elf l.o
//   llvm-objdump -d l.elf

    .text
    .globl league_from_server
league_from_server:
    ldr  x8, [x24]              // the OMP schedule object (null before it exists)
    cbz  x8, 1f
    ldr  w8, [x8, #0x1a8]       // 10536 field 32: the league from the server
    sub  w9, w8, #1
    cmp  w9, #2
    b.ls 2f                     // 1..3: keep it
1:  mov  w8, #1                 // else league 1, as develified
2:  ret

// ---------------------------------------------------------------- v2
    .section .prr_entry, "ax"
    .globl league_for_entry
league_for_entry:
    ldr  x10, [x8]              // the OMP schedule object (null before it exists)
    cbz  x10, 1f
    ldr  w11, [x10, #0x1a8]     // 10536 field 32 (or the card's last tap)
    sub  w10, w11, #1
    cmp  w10, #2
    b.hi 1f
    mov  w20, w11
    str  w20, [x9, #0x120]      // the phone's league follows the schedule
    ret
1:  ldr  w20, [x9, #0x120]      // as develified
    ret

// ---------------------------------------------------------------- v3
// v3 (`omp-league@v3`, #1109, Tom 2026-11-25, for b62): sync_on_invite,
//   section .prr_sync at 0x1b4ff48 (the free end of the zero padding
//   0x1b4ff08..0x1b4ff80 after rr3_wtt.py wtt-v1, tables/lib-code-caves.csv;
//   requires nothing). It replaces `adrp x8, 0x1f6d000` at 0xf790e8 in the
//   OMP invite handler 0xf790ac (the CONFIRM popup for an
//   rr3://MultiplayerInvite link, reached from the deep link 0x14c2e20 and
//   from 0xf78f60; analysis/custom-rooms.md section 7). It forces a 10536
//   schedule sync, OnlineMultiplayerSchedule::SyncData(sched, 1) at
//   0xf753d4, as the debug menu's OMP > Force Schedule Sync does (0xe4e5b0),
//   so the reply (the room's car group, field 32's league) can land before
//   CONFIRM. Then it redoes the moved adrp.
//   At 0xf790e8 the handler has saved x19..x30 and d8 (0xf790ac..0xf790c4),
//   moved its arguments x0..x2 to x21/x19/x20 (0xf790d8..0xf790e0) and
//   stored the stack guard (0xf790e4). Up to its first call (0xf79100,
//   blr to a getter that takes only x0) it reads only x8, which the cave
//   sets. sp is 16-aligned there (0x70 + 0x230). The schedule object exists
//   from game init (0x10ac99c), so there is no null check, as in 0xe4e5b0.

    .section .prr_sync, "ax"
    .globl sync_on_invite
sync_on_invite:
    stp  x29, x30, [sp, #-16]!
    adrp x8, GOT_PAGE           // 0x1f6d000
    ldr  x8, [x8, #0xac0]       // GOT: &sched
    ldr  x0, [x8]               // sched
    mov  w1, #1                 // force
    bl   SYNC_DATA              // 0xf753d4, OnlineMultiplayerSchedule::SyncData
    ldp  x29, x30, [sp], #16
    adrp x8, GOT_PAGE           // the moved instruction
    ret
