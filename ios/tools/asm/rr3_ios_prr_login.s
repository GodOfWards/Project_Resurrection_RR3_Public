// New code for ios/tools/rr3_ios_prr_login.py (iOS RealRacing3 v14.0.1,
// arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5).
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// prr-login v4 (v1 and v3 have the same 516 bytes with `mov x9, #25` and
// the title "Project Real Resurrection"; v3 adds
// ios/tools/asm/rr3_ios_prr_login_v3.s after them, as v4 does).
// iOS port of tools/asm/rr3_prr_login.s v1 (Android rr3_prr_login.py v1),
// issues #220 part 2 and #163. Placed in the zero gap of the r-x __TEXT
// segment at 0x102b50c00 (allocated slice 0x102b50c00..0x102b51000, after
// __oslogstring 0x102b50000..0x102b5000e).
//
// The debug menu entry "Web Browser|F1 Signup / Internal Browser" (its
// std::function body 0x100311070, reached only through the __func vtable
// slot 0x102b977e8) jumps here. Opens the Project Resurrection website
// in the in-game browser, logged in (same URL as Android, the server is
// shared):
//   https://rr3-upload.example.org/prr/login?v=1&m=<member>&c=<code>
// code = the first 16 bytes, as 32 lowercase hex, of
//   HMAC-SHA256(secret, "login" + u32 member + u64 floor(time() / 60))
// (little-endian), as tools/rr3_cc_server.py login_code. The secret is
// <Documents>/prr_secret.dat (32 bytes, written by the iOS prr-secret port,
// same format as Android's files/doc/prr_secret.dat). Opens nothing when
// the member id is 1 (no server reply yet) or the file is missing or not
// 32 bytes.
//
// Hooks (the tool writes them):
//   0x100311070  `sub sp, sp, #0x40` (ff0301d1) -> `b login`
//   0x102589947  label, 38 bytes, one user (0x1002e7bc4, copied as a fixed
//                38 bytes): "Web Browser|F1 Signup\nInternal Browser" ->
//                "Web Browser|PRR Website\nFriends, Login"
//
// Differences from Android:
// - Cloudcell instance reached by adrp/ldr of cc::Cloudcell::Instance
//   0x103287ff0 (no GOT); the social object is at +0x48 (Android +0x28);
//   the vfunc chain +0x80 -> +0x20 -> u32 is the same
//   (cc::auth::LegacyManager::UnpackAuthenticationData 0x10172cec4);
// - the Documents path has no trailing '/': "%s/prr_secret.dat"; mode "rb"
//   is in the cave (Android uses a .rodata "r");
// - _snprintf's variadic arguments go on the stack (Apple arm64): [sp] and
//   [sp+8] are kept free, x29/x30 are saved at the top of the frame;
// - libc++ long std::string on iOS = {data, size, cap | 1 << 63} (the
//   game's own constant 0x102342b10 = {0x26, 0x8000000000000028});
//   Android = {cap | 1, size, data}.
// - hmac_sha256 0x1012b6c80 = glucentralservices::hmac_sha256(out, data,
//   len, key, keylen), same order as Android's 0x163651c.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_prr_login.s -o l.o
//   ld.lld --no-relax -Ttext=0x102b50c00 \
//     --defsym=DOC_DIR=0x1005e0884 --defsym=SNPRINTF=0x102272eac \
//     --defsym=FOPEN=0x1022717e4 --defsym=FREAD=0x102271820 \
//     --defsym=FCLOSE=0x102271778 --defsym=TIME=0x1022737b8 \
//     --defsym=HMAC=0x1012b6c80 --defsym=OPEN_URL=0x10170a980 \
//     --defsym=CC_INSTANCE=0x103287ff0 -e login -o l.elf l.o

    .text
// Called as the menu entry's std::function body (x0 = the function
// object, unused); returns to the menu.
// Frame: x29/x30 and x19/x20 above 0x270 bytes of locals (so [sp] and
// [sp+8] stay free for the variadic arguments): +0x10 FILE*, +0x18 count,
// +0x20 url std::string, +0x38 title std::string, +0x50 secret (read up
// to 33 bytes), +0x80 HMAC data (17 bytes), +0x98 HMAC out (32), +0xc0
// code hex (33), +0xe8 url text (128), +0x170 path (256); +0x270 x29/x30,
// +0x280 x19/x20.
    .globl login
login:
    stp  x29, x30, [sp, #-0x20]!
    stp  x19, x20, [sp, #0x10]
    mov  x29, sp
    sub  sp, sp, #0x270
    // member id: [[Instance]+0x48] -> vfunc +0x80 -> vfunc +0x20 -> u32
    // (as LegacyManager::UnpackAuthenticationData 0x10172cec4)
    adrp x8, CC_INSTANCE
    ldr  x8, [x8, :lo12:CC_INSTANCE]
    ldr  x0, [x8, #0x48]
    ldr  x8, [x0]
    ldr  x8, [x8, #0x80]
    blr  x8
    ldr  x8, [x0]
    ldr  x8, [x8, #0x20]
    blr  x8
    ldr  w19, [x0]
    cmp  w19, #1                    // 1 = no member (no reply yet)
    b.eq 9f
    // secret
    bl   DOC_DIR                    // C string, no trailing '/'
    str  x0, [sp]                   // variadic argument
    add  x0, sp, #0x170
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    add  x0, sp, #0x170
    adr  x1, mode_r
    bl   FOPEN
    cbz  x0, 9f
    str  x0, [sp, #0x10]
    mov  x3, x0
    add  x0, sp, #0x50
    mov  x1, #1
    mov  x2, #33                    // one more than wanted: longer = bad
    bl   FREAD
    str  x0, [sp, #0x18]
    ldr  x0, [sp, #0x10]
    bl   FCLOSE
    ldr  x0, [sp, #0x18]
    cmp  x0, #32
    b.ne 9f
    // HMAC data: "login" + u32 member + u64 time / 60
    mov  x0, #0
    bl   TIME
    mov  x9, #60
    udiv x20, x0, x9
    adr  x9, login_str
    ldr  w8, [x9]
    str  w8, [sp, #0x80]
    ldrb w8, [x9, #4]
    strb w8, [sp, #0x84]
    str  w19, [sp, #0x85]
    str  x20, [sp, #0x89]
    add  x0, sp, #0x98              // hmac_sha256(out, data, 17, key, 32)
    add  x1, sp, #0x80
    mov  x2, #17
    add  x3, sp, #0x50
    mov  x4, #32
    bl   HMAC
    // first 16 bytes as hex
    adr  x12, digits
    add  x9, sp, #0x98
    add  x10, sp, #0xc0
    mov  x11, #16
1:  ldrb w13, [x9], #1
    lsr  w14, w13, #4
    ldrb w14, [x12, x14]
    strb w14, [x10], #1
    and  w13, w13, #0xf
    ldrb w13, [x12, x13]
    strb w13, [x10], #1
    subs x11, x11, #1
    b.ne 1b
    strb wzr, [x10]
    // url text: member and code as variadic arguments on the stack
    mov  w8, w19                    // zero-extended 64-bit slot for %u
    add  x9, sp, #0xc0
    stp  x8, x9, [sp]
    add  x0, sp, #0xe8
    mov  x1, #128
    adr  x2, url_fmt
    bl   SNPRINTF
    sub  w8, w0, #1                 // 1..127 characters, else nothing
    cmp  w8, #126
    b.hi 9f
    // libc++ long std::strings {data, size, cap | 1 << 63} over our
    // buffers; 0x10170a980 copies both (the original body frees its
    // strings right after the call)
    add  x8, sp, #0xe8
    sxtw x9, w0
    mov  x10, #0x80
    orr  x10, x10, #0x8000000000000000
    stp  x8, x9, [sp, #0x20]
    str  x10, [sp, #0x30]
    adr  x8, title
    mov  x9, #20                    // title length (v1..v3: #25)
    mov  x10, #0x20
    orr  x10, x10, #0x8000000000000000
    stp  x8, x9, [sp, #0x38]
    str  x10, [sp, #0x48]
    add  x0, sp, #0x20
    add  x1, sp, #0x38
    bl   OPEN_URL
9:  add  sp, sp, #0x270
    ldp  x19, x20, [sp, #0x10]
    ldp  x29, x30, [sp], #0x20
    ret

login_str:
    .ascii "login"
digits:
    .ascii "0123456789abcdef"
path_fmt:
    .asciz "%s/prr_secret.dat"
mode_r:
    .asciz "rb"
url_fmt:
    .asciz "https://rr3-upload.example.org/prr/login?v=1&m=%u&c=%s"
title:
    .asciz "Project Resurrection"   // v1..v3: "Project Real Resurrection"
    .space 5                        // 26 bytes, as v1..v3's title
    .balign 4
