// New code for tools/rr3_omp_slipstream.py v1 (`omp-slipstream@v1`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1254.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0xfee430, the start of the free part of the dead benchmark
//   filler 0xfedf4c..0xfeeb98 (tables/lib-code-caves.csv; requires
//   nothing). 5 words.
// - Reached with `b` from 0x1005e90, inside P2PMultiplayerMode's
//   "is slipstream on?" (vtable slot +0x68, 0x1005e84), after
//   x8 = omp = [[GOT 0x1f6dac0]] (the develified code dereferences it
//   without a NULL check: the slot is only called in an OMP race).
// - Develified: w0 = omp+0x3df (onlinemp.dat enable_slipstreaming).
//   v1: w0 = that OR bit 1 of omp+0x41c (StartMatch 10626 reply field 6,
//   set per match by CC; bit 0 is contact, omp-contact@v2).
// - Uses w9 (scratch: the caller, GameModeHelper 0xf1c450, gets only w0).

    .text
cave:
    ldrb    w9, [x8, #0x3df]        // enable_slipstreaming (develified answer)
    ldr     w0, [x8, #0x41c]        // StartMatch field 6
    ubfx    w0, w0, #1, #1          // bit 1: slipstream this match
    orr     w0, w0, w9
    ret
