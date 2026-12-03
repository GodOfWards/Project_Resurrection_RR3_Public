// New code for ios/tools/rr3_ios_username.py (was rr3_ios_patch.py part `name`) (iOS RealRacing3
// v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5).
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// iOS port of tools/asm/rr3_username.s (Android rr3_username.py v5) without
// v3's popup check (chk) and v4's Settings label (not mapped on iOS yet).
// One place: the zero gap of the r-x __TEXT segment after __objc_stubs,
// at 0x102341800 (after part laps' best cave 0x102341700..0x1023417a8),
// up to 0x102342000.
//
// Keeps the leaderboard username in <Documents>/leaderboard_username.dat
// (the app's Documents folder; the game's getter 0x1005e0884 returns it
// without a trailing slash). Same file format as Android, little-endian,
// 28 bytes: +0 "RRUN", +4 version 1, +8 name length (0 = none),
// +12 name, 16 bytes zero padded. Same name rules (name_ok).
//
// Differences from Android:
// - path format "%s/leaderboard_username.dat" (Android "%s..." because its
//   doc folder ends in '/');
// - libc++ on iOS keeps a short std::string as 23 data bytes at +0 and its
//   size at +0x17 (Android: size << 1 at +0, data at +1), so name_get
//   builds the result that way;
// - mode strings "wb"/"rb" are in the cave (no shared literal needed).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_username.s -o u.o
//   ld.lld -Ttext=0x102341800 \
//     --defsym=DOC_DIR=0x1005e0884 --defsym=SNPRINTF=0x102272eac \
//     --defsym=FOPEN=0x1022717e4 --defsym=FWRITE=0x1022718b0 \
//     --defsym=FREAD=0x102271820 --defsym=FCLOSE=0x102271778 \
//     --defsym=BLOB_APPEND=0x101726078 --defsym=HDR_BACK=0x10170c8c0 \
//     --defsym=GETTER_BACK=0x1016e6b8c -e name_set -o u.elf u.o
// _snprintf is variadic: on Apple arm64 the variadic arguments go on the
// stack, not in registers (unlike Android), so make_path stores the doc
// folder at [sp] before the call.

    .text
// Called by the ENTER RACING CODE popup instead of the promo handler
// 0x100809068 (the popup's std::function target, set by adrp/add at
// 0x100808ed4): x0 = screen (unused), x1 = typed C string. Saves the name
// if name_ok accepts it; anything else is ignored and the old file kept.
    .globl name_set
name_set:
    stp  x29, x30, [sp, #-0x140]!
    mov  x29, sp
    stp  xzr, xzr, [sp, #0x18]      // 28-byte record at sp+0x18
    stp  xzr, xzr, [sp, #0x28]
    cbz  x1, 9f
    mov  x0, x1
    bl   name_ok                    // x9 = start, x12 = length
    cbz  w0, 9f
    add  x14, sp, #0x24
    mov  x13, #0
6:  ldrb w10, [x9, x13]
    strb w10, [x14, x13]
    add  x13, x13, #1
    cmp  x13, x12
    b.lo 6b
    movz w8, #0x5252                // "RR"
    movk w8, #0x4e55, lsl #16       // "UN"
    str  w8, [sp, #0x18]
    mov  w8, #1
    str  w8, [sp, #0x1c]
    str  w12, [sp, #0x20]
    add  x0, sp, #0x40              // path buffer, 256 bytes
    bl   make_path
    add  x0, sp, #0x40
    adr  x1, mode_w
    bl   FOPEN
    cbz  x0, 9f
    str  x0, [sp, #0x10]
    mov  x3, x0
    add  x0, sp, #0x18
    mov  x1, #1
    mov  x2, #28
    bl   FWRITE
    ldr  x0, [sp, #0x10]
    bl   FCLOSE
9:  ldp  x29, x30, [sp], #0x140
    ret

// Branched to from 0x10170c8bc in the Cloudcell request header writer,
// after the device strings and before the auth block. x19 = header blob.
// If the file holds a name, appends one more string (u32 length + bytes)
// "rrname:<name>". Then runs the replaced `ldr x0, [x21]` and goes back
// to 0x10170c8c0. x19..x28 are callee-saved; the writer saved x30.
    .globl name_hdr
name_hdr:
    stp  x29, x30, [sp, #-0x140]!
    mov  x29, sp
    add  x0, sp, #0x40
    bl   read_name                  // w0 = length (0 = none), name at sp+0x24
    cbz  w0, 9f
    add  w8, w0, #7                 // string length with "rrname:"
    str  w8, [sp, #0x34]
    mov  x0, x19
    add  x1, sp, #0x34
    mov  w2, #4
    bl   BLOB_APPEND
    mov  x0, x19
    adr  x1, prefix
    mov  w2, #7
    bl   BLOB_APPEND
    mov  x0, x19
    add  x1, sp, #0x24
    ldr  w2, [sp, #0x20]
    bl   BLOB_APPEND
9:  ldp  x29, x30, [sp], #0x140
    ldr  x0, [x21]                  // replaced instruction
    b    HDR_BACK

// Reached by `b name_get` at 0x1016e6b88, the first instruction
// (`sub sp, sp, #0x50`) of cc::social::MemberManager vfunc 0x30 (vtable
// 0x102c5f0b0), the player's display-name getter. In: x0 = manager,
// x8 = where to build the returned std::string. With a name in the file
// the result is that name (iOS libc++ short string) and we return;
// otherwise x0, x8 and x30 are put back, the replaced `sub` runs and the
// game's getter goes on at 0x1016e6b8c.
    .globl name_get
name_get:
    stp  x29, x30, [sp, #-0x150]!
    mov  x29, sp
    stp  x0, x8, [sp, #0x150 - 0x10]
    add  x0, sp, #0x40
    bl   read_name
    cbz  w0, 9f
    ldr  x10, [sp, #0x150 - 0x08]   // the result std::string
    stp  xzr, xzr, [x10]
    str  xzr, [x10, #0x10]
    strb w0, [x10, #0x17]           // short size
    add  x11, sp, #0x24
    mov  x12, #0
3:  ldrb w9, [x11, x12]
    strb w9, [x10, x12]
    add  x12, x12, #1
    cmp  x12, x0
    b.lo 3b
    ldp  x29, x30, [sp], #0x150
    ret
9:  ldp  x0, x8, [sp, #0x150 - 0x10]
    ldp  x29, x30, [sp], #0x150
    sub  sp, sp, #0x50              // replaced instruction
    b    GETTER_BACK

// x0 = path buffer (256 bytes) in the caller's frame, whose record is at
// [x29+0x18] (28 bytes, name at [x29+0x24]). Reads the file into it.
// Returns w0 = name length 3..16, or 0 (no file, short read, bad magic,
// version < 1, bad length).
read_name:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x19, [sp, #0x10]
    ldr  x19, [x29]                 // the caller's frame pointer
    str  x0, [sp, #0x18]
    bl   make_path
    ldr  x0, [sp, #0x18]
    adr  x1, mode_r
    bl   FOPEN
    cbz  x0, 8f
    str  x0, [x19, #0x10]
    mov  x3, x0
    add  x0, x19, #0x18
    mov  x1, #1
    mov  x2, #28
    bl   FREAD
    str  x0, [x19, #0x38]
    ldr  x0, [x19, #0x10]
    bl   FCLOSE
    ldr  x0, [x19, #0x38]
    cmp  x0, #28
    b.ne 8f
    ldr  w8, [x19, #0x18]
    movz w9, #0x5252
    movk w9, #0x4e55, lsl #16
    cmp  w8, w9
    b.ne 8f
    ldr  w8, [x19, #0x1c]
    cmp  w8, #1
    b.lt 8f
    ldr  w0, [x19, #0x20]           // length 3..16, else no name
    sub  w9, w0, #3
    cmp  w9, #13
    b.hi 8f
    b    9f
8:  mov  w0, #0
9:  ldr  x19, [sp, #0x10]
    ldp  x29, x30, [sp], #0x20
    ret

// x0 = 256-byte buffer -> "<Documents>/leaderboard_username.dat".
make_path:
    sub  sp, sp, #0x30
    stp  x29, x30, [sp, #0x20]
    add  x29, sp, #0x20
    str  x0, [sp, #0x18]
    bl   DOC_DIR                    // C string, no trailing '/'
    str  x0, [sp]                   // variadic argument, at [sp] at the call
    ldr  x0, [sp, #0x18]
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    ldp  x29, x30, [sp, #0x20]
    add  sp, sp, #0x30
    ret

// x0 = C string. Leaf, uses only x0, x9..x16. Returns w0 = 1 if, after
// dropping spaces at both ends, it is 3..16 characters of
// A-Z a-z 0-9 _ - . ! ? ~ + * #  (x9 = first kept character,
// x12 = length); else w0 = 0. Same as Android.
name_ok:
    adr  x14, masks
    ldp  x15, x16, [x14]
1:  mov  x9, x0                     // skip leading spaces
    ldrb w10, [x0], #1
    cmp  w10, #0x20
    b.eq 1b
    mov  x11, x9
2:  cbz  w10, 5f
    cmp  w10, #0x20
    b.eq 4f
    sub  x13, x0, #1
    cmp  x13, x11                   // a space before it, after the start
    b.ne 9f
    cmp  w10, #0x7f
    b.hi 9f
    tst  w10, #0x40
    csel x14, x15, x16, eq          // mask for 0x00..0x3f or 0x40..0x7f
    lsr  x14, x14, x10              // shift uses the low 6 bits
    tbz  w14, #0, 9f
    mov  x11, x0
4:  ldrb w10, [x0], #1
    b    2b
5:  sub  x12, x11, x9
    sub  x13, x12, #3
    cmp  x13, #13                   // 3..16
    cset w0, ls
    ret
9:  mov  w0, #0
    ret

    .balign 8
// Allowed characters, bit n = character (n mod 64):
// 0x00..0x3f: ! # * + - . 0-9 ?    0x40..0x7f: A-Z _ a-z ~
masks:
    .quad 0x83ff6c0a00000000
    .quad 0x47fffffe87fffffe
path_fmt:
    .asciz "%s/leaderboard_username.dat"
prefix:
    .ascii "rrname:"
mode_w:
    .asciz "wb"
mode_r:
    .asciz "rb"
// The popup title (0x100808730 / 0x100808734 point the heading key here;
// the text lookup 0x1000662cc returns a string that is not a key as it is,
// assumed from Android, not checked on iOS).
    .globl title
title:
    .asciz "Change username (restart required)"
