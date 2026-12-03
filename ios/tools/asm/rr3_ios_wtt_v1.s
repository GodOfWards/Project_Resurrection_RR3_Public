// wtt@v1 (rr3_ios_wtt.py v1.0; `--version 1` still writes it; v2:
// rr3_ios_wtt.s). New code for ios/tools/rr3_ios_wtt.py (iOS RealRacing3 v14.0.1, arm64
// Mach-O, md5 07616e0d167ff131019fb0cb305e37e5): the iOS port of Android
// tools/rr3_wtt.py v2 (cave2_words), issues #191, #306, #399.
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// Hook: in the LTS parser 0x1000df704 (= Android 0xc32f70; its strings
// "undefined sub type", "series index %d is out of range", "is not a
// limited time series" are used only there), 0x1000dfa58
// `sub x11, x19, x25` (the lead time; = Android 0xc33358 `sub x19, x24,
// x21`) -> `bl wtt_shift`. Every field has been read there and both window
// stores (0x1000dfa68 fast, 0x1000dfc08 grow) follow it.
//
// At the hook (Android -> iOS): sub type w28 -> w27; start x24 -> x19;
// end [sp+0x90] -> [sp+0x58]; lead x21 -> x25; WTT flag (record +0x70)
// [sp+0xa4] -> [sp+0x4c]; field 17, the championship round (record +0xc0),
// std::string [x29-0xd0] -> [sp+0x1a0]: iOS libc++ keeps its size byte at
// +0x17 (bit 7 = long form, size at +8), so "has a round" reads
// [sp+0x1b7] / [sp+0x1a8] (the parser does the same test at 0x1000df964
// and 0x1000dfd68). x8..x10 are free (x8/x9 reloaded at 0x1000dfa5c, x10
// written before read), x11 is the replaced instruction's output, x30 is
// saved in the prologue (0x1000df718).
//
// Same logic as Android v2: community LTS (sub type 1) and end = 0 kept;
// sub type 2 with the WTT flag: SHIFT_WTT up to CUTOFF_WTT; sub type 0 with
// a round: SHIFT_ROUND; other sub type 0 and 2: SHIFT_LTS, both up to
// CUTOFF_LTS. Later records (ours) are kept.
//
// The tool writes the five 32-bit constants (movz/movk pairs at words
// 8-9, 10-11, 17-18, 20-21, 22-23) from --start / --lts-start /
// --round-start. Build (defaults 2026-11-17 for all three):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_wtt_v1.s -o w.o
//   ld.lld -Ttext=0x102341da0 -e wtt_shift -o w.elf w.o

    .equ SHIFT_WTT,   0x0f804300        // 430 weeks: 2018-08-21 -> 2026-11-17
    .equ CUTOFF_WTT,  1765828800        // 2025-12-15 20:00 UTC, EA's last WTT end
    .equ SHIFT_ROUND, 0x0b069b80        // 2141 days: 2021-01-06 -> 2026-11-17
    .equ SHIFT_LTS,   0x141ae000        // 3904 days: 2016-03-10 -> 2026-11-17
    .equ CUTOFF_LTS,  1766275200        // 2025-12-21 00:00 UTC, EA's last other LTS end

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
    cbz  w8, lts                        // TTC without the flag: LTS shift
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
