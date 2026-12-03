// Code of ios/tools/rr3_ios_lts_filter.py v2 (`lts-filter@v2`, v1.1 of the
// tool, 2026-11-26; iOS RealRacing3 v14.0.1, arm64 Mach-O, md5
// 07616e0d167ff131019fb0cb305e37e5), issues #544, #400.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// v1 (Simon's, asm/rr3_ios_lts_filter_v1.s) kept only the folders in a
// 188-name table. v2 turns the table round: every LTS record goes on, as on
// Android, except the few whose folder is in a short SKIP table (the series
// whose art no iOS asset list names). Same hook, same cave address, same
// hash; an empty folder now goes on (v1 skipped it).
//
// At 0x102b53300 (lts-filter's slot 0x102b53300..0x102b539a0). Entered from
// 0x1002e8794 (`ldr w8, [x0]` -> `b filter`), in the loop over LTS records
// whose next-record label is 0x1002e8754; x0 = the record. Followed in the
// cave by the FNV-1a-64 basis and prime (two u64) and the table of 7 u64
// hashes (0x38 bytes): 240 bytes.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_lts_filter.s -o o.o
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
    cbz     x10, keep               // empty folder: kept (v1: skipped)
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
    b.hs    keep                    // nothing after the separator: kept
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
    add     x10, x9, #0x38          // 7 entries
5:  cmp     x9, x10
    b.hs    keep                    // not in the SKIP table: kept
    ldr     x11, [x9], #8
    cmp     x11, x14
    b.ne    5b
skip:
    b       LOOP_NEXT               // 0x1002e8754: the loop's next record
keep:
    b       LOOP_GO_ON              // 0x1002e8798: back after the replaced ldr (cmp w8, #1)
basis:  .quad   0xcbf29ce484222325
prime:  .quad   0x100000001b3
table:                              // 7 u64 hashes: rr3_ios_lts_filter.py SKIP
