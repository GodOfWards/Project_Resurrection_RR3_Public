// New code for tools/rr3_prr_login.py v5 (libRealRacing3.so v14.0.1
// arm64, develified build), issue #220 part 2 (v1), #464 (v2), #1109 (v5).
// v1 = `login` alone, ending in `bl OPEN_URL`. v2 = the same `login` with
// that call going through `open_sel`, plus the code after `title` below
// (Settings and Community buttons). v3 writes v2's words. v4 = v2's words
// with the title "Project Resurrection" (this file): v1..v3 have
// `mov x9, #25` and `.asciz "Project Real Resurrection"` (26 bytes) there;
// v4 pads its title to the same 26 bytes, so no later address moves.
// v5 (#1109, analysis/custom-rooms.md 8.4) = v4 with login's `adr x2,
// url_fmt` (before the URL snprintf) -> `bl pick_fmt`, and login_rooms,
// pick_fmt and url_fmt_rooms after com_text (the slice's last 30 words).
// v1..v4 have `adr x2, url_fmt` there and nothing after com_text.
// - .text at 0x1583904, this tool's slice 0x1583904..0x1583d04 of the
//   dead physics-state compare (cave 0x1583704..0x15846a8,
//   tables/lib-code-caves.csv). rr3_prr_secret.py has 0x1583704..0x1583904,
//   rr3_prr_social.py the rest.
//
// The debug menu entry "Web Browser|F1 Signup / Internal Browser" (its
// std::function body 0xe548c0) jumps here. Opens the Project
// Resurrection website in the in-game browser, logged in:
//   https://rr3-upload.example.org/prr/login?v=1&m=<member>&c=<code>
// code = the first 16 bytes, as 32 lowercase hex, of
//   HMAC-SHA256(secret, "login" + u32 member + u64 floor(time() / 60))
// (little-endian), as tools/rr3_cc_server.py login_code. The secret is
// rr3_prr_secret.py's files/doc/prr_secret.dat (32 bytes). Opens nothing
// when the member id is 1 (no server reply yet) or the file is missing or
// not 32 bytes.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_prr_login.s -o l.o
//   ld.lld -Ttext=0x1583904 --defsym=DOC_DIR=0x12a57f0 \
//     --defsym=SNPRINTF=0x1e19830 --defsym=FOPEN=0x1e17ce0 \
//     --defsym=FREAD=0x1e17ea0 --defsym=FCLOSE=0x1e17cf0 \
//     --defsym=MODE_R=0x42e7fe --defsym=TIME=0x1e17c70 \
//     --defsym=HMAC=0x163651c --defsym=OPEN_URL=0x1cbcb14 \
//     --defsym=CC_GOT=0x1f6d5d0 --defsym=OPEN_EXT=0x1cbc61c \
//     --defsym=FIND_HIDE=0x10bd5f0 --defsym=DYNCAST=0x1e17c80 \
//     --defsym=TI_GOT=0x1f6d000 --defsym=ASSIGN=0x15da06c \
//     --defsym=SETTEXT=0x10d5f38 --defsym=DELETE=0x1e17b50 \
//     --defsym=HIDE_DOT=0x106aa4c -e login -o l.elf l.o

    .text
// Called as the menu entry's std::function body (x0 = the function
// object, unused); returns to the menu.
// Frame 0x270: +0x10 x19/x20, +0x20 FILE*, +0x28 count,
// +0x30 url std::string, +0x48 title std::string, +0x60 secret (read up
// to 33 bytes), +0x90 HMAC data (17 bytes), +0xa8 HMAC out (32),
// +0xc8 code hex (33), +0xf0 url text (128), +0x170 path (256).
    .globl login
login:
    sub  sp, sp, #0x270
    stp  x29, x30, [sp]
    mov  x29, sp
    stp  x19, x20, [sp, #0x10]
    // member id: [[[GOT]]+0x28] -> vfunc +0x80 -> vfunc +0x20 -> u32
    // (as the Settings screen's Cloudcell id at 0x10a3b34)
    adrp x8, CC_GOT
    ldr  x8, [x8, :lo12:CC_GOT]
    ldr  x8, [x8]
    ldr  x0, [x8, #0x28]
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
    add  x0, sp, #0x170
    bl   DOC_DIR
    mov  x3, x0
    add  x0, sp, #0x170
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    add  x0, sp, #0x170
    adrp x1, MODE_R
    add  x1, x1, :lo12:MODE_R
    bl   FOPEN
    cbz  x0, 9f
    str  x0, [sp, #0x20]
    mov  x3, x0
    add  x0, sp, #0x60
    mov  x1, #1
    mov  x2, #33                    // one more than wanted: longer = bad
    bl   FREAD
    str  x0, [sp, #0x28]
    ldr  x0, [sp, #0x20]
    bl   FCLOSE
    ldr  x0, [sp, #0x28]
    cmp  x0, #32
    b.ne 9f
    // HMAC data: "login" + u32 member + u64 time / 60
    mov  x0, #0
    bl   TIME
    mov  x9, #60
    udiv x20, x0, x9
    adr  x9, login_str
    ldr  w8, [x9]
    str  w8, [sp, #0x90]
    ldrb w8, [x9, #4]
    strb w8, [sp, #0x94]
    str  w19, [sp, #0x95]
    str  x20, [sp, #0x99]
    add  x0, sp, #0xa8              // hmac_sha256(out, data, 17, key, 32)
    add  x1, sp, #0x90
    mov  x2, #17
    add  x3, sp, #0x60
    mov  x4, #32
    bl   HMAC
    // first 16 bytes as hex
    adr  x12, digits
    add  x9, sp, #0xa8
    add  x10, sp, #0xc8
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
    // url text
    add  x0, sp, #0xf0
    mov  x1, #128
    bl   pick_fmt                   // v1..v4: adr x2, url_fmt
    mov  w3, w19
    add  x4, sp, #0xc8
    bl   SNPRINTF
    sub  w8, w0, #1                 // 1..127 characters, else nothing
    cmp  w8, #126
    b.hi 9f
    // libc++ long std::strings (cap | 1, size, data) over our buffers;
    // 0x1cbcb14 copies both (its caller 0xe548c0 frees them right after)
    mov  x8, #0x81
    sxtw x9, w0
    add  x10, sp, #0xf0
    stp  x8, x9, [sp, #0x30]
    str  x10, [sp, #0x40]
    mov  x8, #0x21
    mov  x9, #20                    // title length (v1..v3: #25)
    adr  x10, title
    stp  x8, x9, [sp, #0x48]
    str  x10, [sp, #0x58]
    add  x0, sp, #0x30
    add  x1, sp, #0x48
    bl   open_sel                   // v1: bl OPEN_URL
9:  ldp  x19, x20, [sp, #0x10]
    ldp  x29, x30, [sp]
    add  sp, sp, #0x270
    ret

login_str:
    .ascii "login"
digits:
    .ascii "0123456789abcdef"
path_fmt:
    .asciz "%sprr_secret.dat"
url_fmt:
    .asciz "https://rr3-upload.example.org/prr/login?v=1&m=%u&c=%s"
title:
    .asciz "Project Resurrection"   // v1..v3: "Project Real Resurrection"
    .space 5                        // 26 bytes, as v1..v3's title
    .balign 4

// ---- v2 (issue #464) ----------------------------------------------------
// MAGIC in x21 while login runs = open in the phone's browser. Only
// login_ext sets it (and puts the caller's x21 back); the other callers
// (debug menu entry, Settings button) leave x21 as their own, which is
// never this value in practice.
    .set MAGIC_LO, 0x5250                // "PR"
    .set MAGIC_HI, 0x4558                // "XE"

// login's `bl open_sel`: x0 = url std::string, x1 = title std::string.
open_sel:
    movz w9, #MAGIC_LO
    movk w9, #MAGIC_HI, lsl #16
    cmp  w21, w9
    b.eq 1f
    b    OPEN_URL                   // in-game browser (url, title)
1:  b    OPEN_EXT                   // phone's browser (url); copies it

// Community > Get Support: `bl login_ext` at 0xd6d710, after the screen's
// connection check (then `b` to the handler's exit).
    .globl login_ext
login_ext:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x21, [sp, #0x10]
    movz w21, #MAGIC_LO
    movk w21, #MAGIC_HI, lsl #16
    bl   login
    ldr  x21, [sp, #0x10]
    ldp  x29, x30, [sp], #0x20
    ret

// Settings setup (0x1514a64): `bl set_hook` replaces
// `str x0, [x19, #0x2e8]` at 0x1514be0 (x0 = the Facebook Logout button,
// x19 = the screen). Text on label 0x186ba, Facebook logo 0x186bb hidden.
// Returns with x8 = the screen's vtable, as 0x1514bec expects; x19/x20
// untouched.
    .globl set_hook
set_hook:
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    str  x0, [x19, #0x2e8]          // replaced instruction
    mov  x0, x19
    movz w1, #0x86ba
    movk w1, #0x1, lsl #16
    adr  x2, set_text
    bl   relabel
    mov  x0, x19
    movz w1, #0x86bb
    movk w1, #0x1, lsl #16
    bl   hide
    ldr  x8, [x19]
    ldp  x29, x30, [sp], #0x10
    ret

// Community setup (0xd6ddac): `bl com_hook` replaces `bl 0x106aa4c` at
// 0xd6de34 (hides the support ticket dot; x0, w1 its arguments; x19 = the
// screen). Then text on Get Support's label 0x4e34, EA Help logo 0x4e40
// hidden.
    .globl com_hook
com_hook:
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    bl   HIDE_DOT                   // replaced call
    mov  x0, x19
    mov  w1, #0x4e34
    adr  x2, com_text
    bl   relabel
    mov  x0, x19
    mov  w1, #0x4e40
    bl   hide
    ldp  x29, x30, [sp], #0x10
    ret

// relabel(screen x0, label id w1, C text x2): find the child (screen
// vtable +0x28), cast to GuiLabel, SetText (as rr3_username.py v4 `btn`).
relabel:
    stp  x29, x30, [sp, #-0x40]!
    mov  x29, sp
    str  x2, [sp, #0x10]
    ldr  x8, [x0]
    ldr  x8, [x8, #0x28]
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    cbz  x0, 9f
    adrp x2, TI_GOT
    ldr  x1, [x2, #0xc98]           // GuiComponent
    ldr  x2, [x2, #0xd48]           // GuiLabel
    mov  x3, xzr
    bl   DYNCAST
    cbz  x0, 9f
    str  x0, [sp, #0x18]
    stp  xzr, xzr, [sp, #0x20]      // empty std::string at sp+0x20
    str  xzr, [sp, #0x30]
    add  x0, sp, #0x20
    ldr  x1, [sp, #0x10]
    bl   ASSIGN
    ldr  x0, [sp, #0x18]
    ldrh w2, [x0, #0x240]           // the label's own format bytes
    ldrb w8, [x0, #0x242]
    bfi  w2, w8, #16, #8
    add  x1, sp, #0x20
    bl   SETTEXT                    // moves the string into the label,
    ldrb w8, [sp, #0x20]            // except when the text is unchanged
    tbz  w8, #0, 9f
    ldr  x0, [sp, #0x30]
    bl   DELETE
9:  ldp  x29, x30, [sp], #0x40
    ret

// hide(screen x0, id w1): find the child and hide it.
hide:
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    ldr  x8, [x0]
    ldr  x8, [x8, #0x28]
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    ldp  x29, x30, [sp], #0x10
    cbz  x0, 1f
    b    FIND_HIDE
1:  ret

set_text:
    .asciz "PRR Friends / Login"
com_text:
    .asciz "PRR Website (browser)"
    .balign 4

// ---- v5 (issue #1109) ---------------------------------------------------
// The OMP screen's ROOMS tab (rr3_omp_leaguecard.py v8) opens the site
// logged in, with CC sending the player on to the Rooms card:
//   https://rr3-upload.example.org/prr/login?v=1&m=<member>&c=<code>&next=rooms
// MAGIC_ROOMS in x21 while login runs picks that format. Only login_rooms
// sets it (and puts the caller's x21 back). It is not MAGIC, so open_sel
// opens the in-game browser.
    .set MAGIC_ROOMS_HI, 0x4d52          // "PR" "RM"

// bl login_rooms: as login, with the rooms format. x0..x18 clobbered,
// x19..x29 kept.
    .globl login_rooms
login_rooms:
    stp  x21, x30, [sp, #-0x10]!
    movz w21, #MAGIC_LO
    movk w21, #MAGIC_ROOMS_HI, lsl #16
    bl   login
    ldp  x21, x30, [sp], #0x10
    ret

// login's `bl pick_fmt`: x2 = the URL format (x9, x10 clobbered; the
// next snprintf call clobbers them anyway).
pick_fmt:
    adr  x2, url_fmt
    adr  x10, url_fmt_rooms
    movz w9, #MAGIC_LO
    movk w9, #MAGIC_ROOMS_HI, lsl #16
    cmp  w21, w9
    csel x2, x10, x2, eq
    ret

url_fmt_rooms:
    .asciz "https://rr3-upload.example.org/prr/login?v=1&m=%u&c=%s&next=rooms"
    .balign 4
