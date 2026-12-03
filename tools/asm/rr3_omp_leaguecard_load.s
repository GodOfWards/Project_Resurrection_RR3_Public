// New code for tools/rr3_omp_leaguecard.py v2 (`omp-leaguecard@v2`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #961 stage 2.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// Two small routines in free gaps of the dead benchmark table filler
// 0xfec9c4..0xfede6c (tables/lib-code-caves.csv; requires nothing). The
// main cave (fill, tap) is tools/asm/rr3_omp_leaguecard.s.
//
// .prr_load at 0xfed7c4 (13 words): load_card replaces `bl 0x106966c` at
//   0xa9aec4 in the card setup 0xa9ae7c (x19 = the card, x20 = the load's
//   third argument; both callee-saved, unchanged by the loader). x0 = the
//   card's layout component card+0x270 (a new GuiComponent), x1 = our
//   layout name (v1's adrp/add at 0xa9aeb4/0xa9aeb8), x2 = x20.
//   The loader 0x106966c logs "Asset::LoadFile unable to load file" and
//   leaves the component empty when the file isn't on the phone; v1 then
//   crashed in the game's own fill 0xa9c290 (null element, fault 0x242;
//   b59-alpha, 2026-11-19). load_card loads ours and, if the component
//   still has no children (vector +0x138..+0x140, as 0x10696d4 reads it),
//   loads today's online_multiplayer/OnlineMultiplayerLandingCardActive.xml
//   (TODAY = 0x469912) with the same x0 / x2. The caller ignores w0.
//
// .prr_league at 0xfecaa8 (6 words): league, x0 = the OMP schedule
//   object -> w1 = its +0x1a8 (10536 field 32, the player's league in the
//   lib's numbering) when 1..3, else 1 (develified's constant). Uses w1 and
//   w9 only (x0, x8 kept). Called from 0xa9c2c8 (today's card's car list,
//   0xf746ec; 0xa9c2c0 loads x0 = omp first) and from fill_done (the
//   card's CURRENTLY RACING, 0xf74d0c), which read league 1 (A) in
//   develified. CC v6.36 sends card builds a different group per league, so
//   today's card (shown after a fallback) must show the player's own.
//
// .prr_stub at 0xfed7f8 (2 words, v3): tap_low. The card's tap handler
//   0xa9b4dc sorts the tapped id (+0x34) with a compare tree: ids above
//   0x5b304ff5 end at 0xa9b5c4 (v1's hook into `tap`), ids at or below it
//   end at 0xa9b574 `b.ne 0xa9b83c` after the compare with today's ONLINE
//   EVENT tab (0x5b304fec). EA's 2018 buttons (0x5293....) all take that
//   branch, so v1/v2 never saw them (first in-game test, b60-alpha,
//   2026-11-20). v3 turns 0xa9b574 into `b tap_low`: equal -> 0xa9b578 (the
//   tab, as develified), else -> tap_names (TAP_NAMES, `tap`'s name checks
//   in tools/asm/rr3_omp_leaguecard.s). Same state as at 0xa9b5c4: x0 = the
//   tapped component, x19 = the card.
//
// Build (prints the bytes the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_leaguecard_load.s -o l.o
//   ld.lld --section-start=.prr_load=0xfed7c4 --section-start=.prr_league=0xfecaa8
//          --section-start=.prr_stub=0xfed7f8 --defsym=LOADER=0x106966c --defsym=TODAY=0x469912
//          --defsym=TAP_NAMES=0xfedc44 --defsym=TAB_EVENT=0xa9b578 -e load_card -o l.elf l.o
//   llvm-objcopy -O binary --only-section=.prr_load l.elf load.bin   (and .prr_league)

    .section .prr_load, "ax"
    .globl load_card
load_card:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   LOADER                     // ours
    ldr  x0, [x19, #0x270]          // the card's layout component
    ldp  x8, x9, [x0, #0x138]       // its children
    ldp  x29, x30, [sp], #16
    cmp  x8, x9
    b.ne 1f                         // loaded
    adrp x1, TODAY
    add  x1, x1, :lo12:TODAY        // today's layout
    mov  x2, x20
    b    LOADER                     // returns to 0xa9aec8
1:  ret

    .section .prr_league, "ax"
    .globl league
league:
    ldr  w1, [x0, #0x1a8]
    sub  w9, w1, #1
    cmp  w9, #2
    b.ls 1f
    mov  w1, #1
1:  ret

    .section .prr_stub, "ax"
    .globl tap_low
tap_low:
    b.ne TAP_NAMES                  // not today's ONLINE EVENT tab: EA's buttons by name
    b    TAB_EVENT                  // equal: 0xa9b578, as develified
