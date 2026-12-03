// Code of ios/tools/rr3_ios_lts_filter.py v1 (v1.0 of the tool; written
// since v1.1 with `--version 1`; iOS RealRacing3 v14.0.1, arm64 Mach-O,
// md5 07616e0d167ff131019fb0cb305e37e5), issues #544, #400.
// Written by hand by Simon (the iOS dev team) for i09-alpha (2026-11-12);
// this is its disassembly with comments, reassembled to the same 168 bytes.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// At 0x102b53300 (slot 0x102b53300..0x102b54000 of the __TEXT gap after
// __oslogstring). Entered from 0x1002e8794 (`ldr w8, [x0]` -> `b filter`),
// in the loop over LTS records whose next-record label is 0x1002e8754;
// x0 = the record. Followed in the cave by the FNV-1a-64 basis and prime
// (two u64) and the table of 188 u64 hashes (0x5e0 bytes): 1,688 bytes.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_lts_filter_v1.s -o o.o
//   ld.lld -Ttext=0x102b53300 --defsym=LOOP_GO_ON=0x1002e8798 --defsym=LOOP_NEXT=0x1002e8754 -e filter -o o.elf o.o
//   llvm-objcopy -O binary --only-section=.text o.elf o.bin

    .text
    .globl filter
filter:
    ldr     w8, [x0]                // the replaced instruction: record type
    cmp     w8, #2
    b.eq    keep                    // type 2: always kept
    ldrsb   x11, [x0, #0x37]        // folder: libc++ std::string at +0x20
    add     x9, x0, #0x20           //   short: chars at +0x20, size in byte +0x37
    ldp     x12, x13, [x0, #0x20]   //   long (byte +0x37 < 0): ptr, size
    cmp     x11, #0
    csel    x9, x12, x9, lt         // x9 = chars
    csel    x10, x13, x11, lt       // x10 = size
    cbz     x10, skip               // empty folder: skipped
    add     x11, x9, x10            // x11 = end
    mov     x12, x11
1:  cmp     x12, x9                 // basename: back to the last '/' or '\'
    b.eq    3f
    ldrb    w13, [x12, #-1]!
    cmp     w13, #0x2f
    b.eq    2f
    cmp     w13, #0x5c
    b.ne    1b
2:  add     x9, x12, #1
3:  cmp     x9, x11
    b.hs    skip                    // nothing after the separator: skipped
    ldr     x14, basis
    ldr     x15, prime
4:  ldrb    w13, [x9], #1           // FNV-1a-64 over the basename, A-Z lowercased
    sub     w16, w13, #0x41
    cmp     w16, #0x1a
    orr     w17, w13, #0x20
    csel    w13, w17, w13, lo
    eor     x14, x14, x13
    mul     x14, x14, x15
    cmp     x9, x11
    b.lo    4b
    adr     x9, table
    add     x10, x9, #0x5e0         // 188 entries
5:  cmp     x9, x10
    b.hs    skip
    ldr     x11, [x9], #8
    cmp     x11, x14
    b.ne    5b
keep:
    b       LOOP_GO_ON              // 0x1002e8798: back after the replaced ldr (cmp w8, #1)
skip:
    b       LOOP_NEXT               // 0x1002e8754: the loop's next record
basis:  .quad   0xcbf29ce484222325
prime:  .quad   0x100000001b3
table:                              // 188 u64 hashes: rr3_ios_lts_filter.py TABLE
