// New code for tools/rr3_prr_secret.py v1 (libRealRacing3.so v14.0.1
// arm64, develified build), issue #220 part 1.
// - .text at 0x1583704, the first slice of the dead physics-state compare
//   (cave 0x1583704..0x15846a8, tables/lib-code-caves.csv). This tool owns
//   0x1583704..0x1583904; rr3_prr_login.py and rr3_prr_social.py use the
//   rest.
//
// Keeps the player secret in files/doc/prr_secret.dat: 32 random bytes,
// nothing else. Made with getrandom the first time a request header is
// written; a missing file, or one that is not exactly 32 bytes, is made
// again. Every request header gets one more string "rrsecret:<64 hex>"
// (lowercase), which tools/rr3_cc_server.py v5.16 keeps per player.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_prr_secret.s -o s.o
//   ld.lld -Ttext=0x1583704 --defsym=DOC_DIR=0x12a57f0 \
//     --defsym=SNPRINTF=0x1e19830 --defsym=FOPEN=0x1e17ce0 \
//     --defsym=FWRITE=0x1e17d80 --defsym=FREAD=0x1e17ea0 \
//     --defsym=FCLOSE=0x1e17cf0 --defsym=SYSCALL=0x1e19950 \
//     --defsym=MODE_W=0x404cda --defsym=MODE_R=0x42e7fe \
//     --defsym=BLOB_APPEND=0x1cbdd28 --defsym=HDR_BACK=0x1d04b28 \
//     -e secret_hdr -o s.elf s.o

    .text
// Branched to from 0x1d04b24 in the Cloudcell request header writer
// (0x1d04438), after the device strings and before rr3_username.py's
// hook at 0x1d04b80. x19 = header blob. x0..x18 are free here (the next
// instructions load x8 and x0 again); the writer saved x30 and x19..x28
// are callee-saved, so the calls here are safe. Runs the replaced
// `ldr x8, [x25]` and goes back to 0x1d04b28.
// Frame: +0x10 FILE*, +0x18 count, +0x20 secret (read up to 33 bytes),
// +0x50 the header string (u32 73 + "rrsecret:" + 64 hex = 77 bytes),
// +0xa0 path (256 bytes).
    .globl secret_hdr
secret_hdr:
    stp  x29, x30, [sp, #-0x1a0]!
    mov  x29, sp
    add  x0, sp, #0xa0
    bl   make_path
    add  x0, sp, #0xa0
    adrp x1, MODE_R
    add  x1, x1, :lo12:MODE_R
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

1:  mov  x0, #278                   // getrandom(buf, 32, 0)
    add  x1, sp, #0x20
    mov  x2, #32
    mov  x3, #0
    bl   SYSCALL
    cmp  x0, #32
    b.ne 9f
    add  x0, sp, #0xa0
    adrp x1, MODE_W
    add  x1, x1, :lo12:MODE_W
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
    str  w8, [sp, #0x50]
    adr  x9, prefix
    ldr  x8, [x9]
    str  x8, [sp, #0x54]
    ldrb w8, [x9, #8]
    strb w8, [sp, #0x5c]
    adr  x12, digits
    add  x9, sp, #0x20
    add  x10, sp, #0x5d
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
    add  x1, sp, #0x50
    mov  w2, #77
    bl   BLOB_APPEND
9:  ldp  x29, x30, [sp], #0x1a0
    ldr  x8, [x25]                  // replaced instruction
    b    HDR_BACK

// x0 = 256-byte buffer -> "<doc dir>prr_secret.dat".
// The doc dir getter (0x12a57f0) returns ".../files/doc/".
make_path:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x0, [sp, #0x10]
    bl   DOC_DIR
    mov  x3, x0
    ldr  x0, [sp, #0x10]
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    ldp  x29, x30, [sp], #0x20
    ret

prefix:
    .ascii "rrsecret:"
digits:
    .ascii "0123456789abcdef"
path_fmt:
    .asciz "%sprr_secret.dat"
    .balign 4
