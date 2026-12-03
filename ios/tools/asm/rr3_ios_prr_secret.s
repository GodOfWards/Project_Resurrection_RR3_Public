// New code for ios/tools/rr3_ios_prr_secret.py (iOS RealRacing3 v14.0.1,
// arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5).
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// iOS port of tools/asm/rr3_prr_secret.s v1 (Android rr3_prr_secret.py
// v1, issue #220 part 1). Keeps the player secret in
// <Documents>/prr_secret.dat: 32 random bytes, nothing else (the same file
// as Android's files/doc/prr_secret.dat, so rr3_prr_secret.py show/write
// and rr3_prr_login.py work on it unchanged). Made the first time a request
// header is written; a missing file, or one that is not exactly 32 bytes,
// is made again. Every request header gets one more string
// "rrsecret:<64 lowercase hex>" (u32 73 + 73 bytes, as the game's own
// strings), which tools/rr3_cc_server.py keeps per player
// (rr3_cc_blob.py SECRET_PREFIX / SECRET_RE). If the secret can't be kept
// (fopen "wb" fails, short write, fclose fails) the header is unchanged.
//
// Placed in the zero tail of the r-x __TEXT segment at 0x102b50800
// (cave 0x102b50800..0x102b50980, 0x102b50c00 until 2026-11-26, when its
// unused tail went to rr3_ios_debug_menu.py's new song paths; after __oslogstring 0x102b50000..
// 0x102b5000e; the segment's file part runs to 0x102b54000).
//
// Hook (the tool writes it):
//   0x10170c89c  cc::sync::ManagerV34::PackBlobHeader (0x10170c4d8, symbol
//                from the export trie), start of the third plain header
//                string (DeviceInfo vfunc +0x80): `ldr x8, [x21]`
//                (a80240f9, read from the file) -> `b secret_hdr`;
//                secret_hdr runs it and goes back to 0x10170c8a0.
//                Same place as Android 0x1d04b24 (`ldr x8, [x25]`, start
//                of the +0x80 string), so the header order is Android's:
//                ..., string +0x78, rrsecret, string +0x80, rrname
//                (rr3_ios_username.py's name_hdr at 0x10170c8bc), auth.
//                The two hooks share no word and no state.
//
// Addresses (all read in the i00 file):
//   DOC_DIR       0x1005e0884  Documents getter: [NSSearchPathForDirectories
//                 InDomains(9, 1, 1) objectAtIndex:0] UTF8String, no
//                 trailing '/' (stubs 0x10227038c, 0x1022e3220, 0x10227d160
//                 resolved through the lazy binds / selector refs)
//   SNPRINTF      0x102272eac  __stubs -> la_symbol_ptr 0x103101690 _snprintf
//   FOPEN         0x1022717e4  __stubs -> 0x103100760 _fopen
//   FREAD         0x102271820  __stubs -> 0x103100788 _fread
//   FWRITE        0x1022718b0  __stubs -> 0x1031007e8 _fwrite
//   FCLOSE        0x102271778  __stubs -> 0x103100718 _fclose
//   RANDOM        0x1022711f0  __stubs -> 0x103100368 _arc4random_buf
//                 (void, never fails: Android's getrandom check goes)
//   BLOB_APPEND   0x101726078  cc::BinaryBlob::PackData(const void*,
//                 unsigned) (symbol; the writer's own string helper
//                 0x1016c117c calls it with u32 size, then the bytes)
//   HDR_BACK      0x10170c8a0  the instruction after the hook
//   (stub -> lazy pointer: `llvm-objdump --macho --lazy-bind`.)
//
// Differences from Android:
// - arc4random_buf(buf, 32) instead of syscall(278 getrandom), no failure;
// - path format "%s/prr_secret.dat" (the iOS Documents path has no '/');
// - _snprintf's variadic argument goes on the stack at [sp] (Apple arm64),
//   so make_path keeps its x29/x30 at [sp+0x20];
// - fopen modes "rb"/"wb" in the cave (Android used .rodata "r"/"w");
// - the header string is built 8-aligned (u32 size at sp+0x4c, text from
//   sp+0x50); the bytes appended are the same 77.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64-apple-ios -filetype=obj rr3_ios_prr_secret.s -o s.o
//   (or -triple=aarch64 for an ELF object, then:)
//   ld.lld --no-relax -Ttext=0x102b50800 \
//     --defsym=DOC_DIR=0x1005e0884 --defsym=SNPRINTF=0x102272eac \
//     --defsym=FOPEN=0x1022717e4 --defsym=FWRITE=0x1022718b0 \
//     --defsym=FREAD=0x102271820 --defsym=FCLOSE=0x102271778 \
//     --defsym=RANDOM=0x1022711f0 --defsym=BLOB_APPEND=0x101726078 \
//     --defsym=HDR_BACK=0x10170c8a0 -e secret_hdr -o s.elf s.o
// Never writes x18 (Apple platform register).

    .text
// Branched to from 0x10170c89c. x19 = header blob (`mov x19, x1` at
// 0x10170c4f4, not written again before the hook), x21 = &Cloudcell
// instance pointer (0x103287ff0). x0..x17 are free here (the bl 0x1016c117c
// just before clobbers them; the next instructions load x8 and x0 again);
// the writer saved x30 and x19..x28 are callee-saved, so calls are safe.
// Frame: +0x10 FILE*, +0x18 count, +0x20 secret (read up to 33 bytes),
// +0x4c the header string (u32 73 + "rrsecret:" + 64 hex = 77 bytes),
// +0xa0 path (256 bytes).
    .globl secret_hdr
secret_hdr:
    stp  x29, x30, [sp, #-0x1a0]!
    mov  x29, sp
    add  x0, sp, #0xa0
    bl   make_path
    add  x0, sp, #0xa0
    adr  x1, mode_r
    bl   FOPEN
    cbz  x0, 1f                     // no file: make one
    str  x0, [sp, #0x10]
    mov  x3, x0
    add  x0, sp, #0x20
    mov  x1, #1
    mov  x2, #33                    // one more than wanted: longer = bad
    bl   FREAD
    str  x0, [sp, #0x18]
    ldr  x0, [sp, #0x10]
    bl   FCLOSE
    ldr  x0, [sp, #0x18]
    cmp  x0, #32
    b.eq 2f

1:  add  x0, sp, #0x20              // arc4random_buf(buf, 32)
    mov  x1, #32
    bl   RANDOM
    add  x0, sp, #0xa0
    adr  x1, mode_w
    bl   FOPEN
    cbz  x0, 9f                     // can't keep it: send nothing
    str  x0, [sp, #0x10]
    mov  x3, x0
    add  x0, sp, #0x20
    mov  x1, #1
    mov  x2, #32
    bl   FWRITE
    str  x0, [sp, #0x18]
    ldr  x0, [sp, #0x10]
    bl   FCLOSE
    cbnz w0, 9f                     // not flushed: not kept
    ldr  x0, [sp, #0x18]
    cmp  x0, #32
    b.ne 9f

2:  mov  w8, #73                    // "rrsecret:" + 64
    str  w8, [sp, #0x4c]
    adr  x9, prefix
    ldr  x8, [x9]
    str  x8, [sp, #0x50]
    ldrb w8, [x9, #8]
    strb w8, [sp, #0x58]
    add  x12, x9, #9                // digits
    add  x9, sp, #0x20
    add  x10, sp, #0x59
    mov  x11, #32
3:  ldrb w13, [x9], #1
    lsr  w14, w13, #4
    ldrb w14, [x12, x14]
    strb w14, [x10], #1
    and  w13, w13, #0xf
    ldrb w13, [x12, x13]
    strb w13, [x10], #1
    subs x11, x11, #1
    b.ne 3b
    mov  x0, x19
    add  x1, sp, #0x4c
    mov  w2, #77
    bl   BLOB_APPEND
9:  ldp  x29, x30, [sp], #0x1a0
    ldr  x8, [x21]                  // replaced instruction
    b    HDR_BACK

// x0 = 256-byte buffer -> "<Documents>/prr_secret.dat".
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

    .balign 8
prefix:
    .ascii "rrsecret:"
digits:                             // prefix + 9
    .ascii "0123456789abcdef"
path_fmt:
    .asciz "%s/prr_secret.dat"
mode_r:
    .asciz "rb"
mode_w:
    .asciz "wb"
    .balign 4
