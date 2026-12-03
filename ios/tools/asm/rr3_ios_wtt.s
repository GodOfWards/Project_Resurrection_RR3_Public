// wtt@v2: new code for ios/tools/rr3_ios_wtt.py v1.1 (iOS RealRacing3
// v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5). Simon's
// WTT-only revision (i14-beta, 2026-11-22), written out as source; v1 (all
// four kinds of series moved) is rr3_ios_wtt_v1.s.
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// Hook as v1: in the LTS parser 0x1000df704 (= Android 0xc32f70),
// 0x1000dfa58 `sub x11, x19, x25` (the lead time) -> `bl wtt_shift`.
// Registers and stack slots as v1 (rr3_ios_wtt_v1.s): sub type w27, start
// x19, end [sp+0x58], lead x25, WTT flag [sp+0x4c], round string
// [sp+0x1a0] (size byte +0x17, long size +8); x8..x10 free, x11 the
// replaced instruction's output.
//
// v1's code plus one block: a TTC (sub type 2 without the WTT flag) gets
// its own shift (SHIFT_TTC, words 31-32) instead of SHIFT_LTS. The tool
// writes SHIFT_WTT from --start and 0 for SHIFT_ROUND, SHIFT_LTS and
// SHIFT_TTC: only the WTTs move; plain LTS, Seasons LTS and TTC keep EA's
// dates (`add` of 0). Community LTS, end = 0 and records ending after EA's
// last are kept as in v1.
//
// The 64-bit cave of v1 (0x102341da0, 124 bytes) has only 128 zero bytes
// before the debug menu's `modes` (0x102341e20), too few for 144 bytes, so
// v2 sits after `modes`: 0x102341e34..0x102341ec4.
//
// The tool writes the seven 32-bit constants (movz/movk pairs at words
// 8-9, 10-11, 17-18, 20-21, 22-23, 31-32, 33-34). Build (as below, the
// SHIFT_* of the v1 defaults, 2026-11-17 for all; the tool's TEMPLATE):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_wtt.s -o w.o
//   ld.lld -Ttext=0x102341e34 -e wtt_shift -o w.elf w.o
//   llvm-objcopy -O binary --only-section=.text w.elf w.bin

    .equ SHIFT_WTT,   0x0f804300        // 430 weeks: 2018-08-21 -> 2026-11-17
    .equ CUTOFF_WTT,  1765828800        // 2025-12-15 20:00 UTC, EA's last WTT end
    .equ SHIFT_ROUND, 0x0b069b80        // the tool writes 0
    .equ SHIFT_LTS,   0x141ae000        // the tool writes 0
    .equ CUTOFF_LTS,  1766275200        // 2025-12-21 00:00 UTC, EA's last other LTS end
    .equ SHIFT_TTC,   0x141ae000        // the tool writes 0

    .text
    .globl wtt_shift
wtt_shift:
    cmp  w27, #1
    b.eq out                            // community LTS: keep
    ldr  x9, [sp, #0x58]                // end
    cbz  x9, out                        // end 0 (always live): keep
    cmp  w27, #2
    b.ne sub0
    ldr  w8, [sp, #0x4c]                // WTT flag
    cbz  w8, ttc                        // TTC (no flag): its own shift
    movz x10, #(SHIFT_WTT & 0xffff)
    movk x10, #(SHIFT_WTT >> 16), lsl #16
    movz x8, #(CUTOFF_WTT & 0xffff)
    movk x8, #(CUTOFF_WTT >> 16), lsl #16
    b    apply
sub0:
    ldrsb w8, [sp, #0x1b7]              // round string: size byte (bit 7 = long)
    tbz  w8, #31, chk                   // short: the byte is the size
    ldr  x8, [sp, #0x1a8]               // long: size at +8
chk:
    cbz  x8, lts                        // no round: plain LTS
    movz x10, #(SHIFT_ROUND & 0xffff)
    movk x10, #(SHIFT_ROUND >> 16), lsl #16
    b    cut
lts:
    movz x10, #(SHIFT_LTS & 0xffff)
    movk x10, #(SHIFT_LTS >> 16), lsl #16
cut:
    movz x8, #(CUTOFF_LTS & 0xffff)
    movk x8, #(CUTOFF_LTS >> 16), lsl #16
apply:
    cmp  x9, x8
    b.gt out                            // ends after EA's last: ours, keep
    add  x19, x19, x10                  // start
    add  x9, x9, x10
    str  x9, [sp, #0x58]                // end
out:
    sub  x11, x19, x25                  // the replaced instruction
    ret
ttc:
    movz x10, #(SHIFT_TTC & 0xffff)
    movk x10, #(SHIFT_TTC >> 16), lsl #16
    movz x8, #(CUTOFF_LTS & 0xffff)
    movk x8, #(CUTOFF_LTS >> 16), lsl #16
    b    apply
