// New code for tools/rr3_username.py v3/v4/v5 (libRealRacing3.so v14.0.1
// arm64, develified build). v3 uses the first two places, v4 four, v5 all five:
// - .text at 0xe2f490, inside SetupSaleCheats after the code of
//   rr3_debug_menu.py parts `settings` (0xe2f2b4) and `trim` (0xe2f40c);
//   part `nosales` makes SetupSaleCheats unreachable. Ends before
//   0xe2f6cc (settings@v2 uses 0xe2f6cc..0xe2f6f8).
// - .cave2 at 0x109b634, a dead file loader (no callers, analysis/gametext.md;
//   144 bytes to 0x109b6c4): `chk` and the popup title.
// - .cave3 at 0x1ac0be8 (88 bytes) and .cave4 at 0x1ac0fac (to 0x1ac1000),
//   free parts of the zero padding at the end of a .text page
//   (tables/lib-code-caves.csv): `btn`, v4, the Settings button text.
// - .cave5 at 0x1584350 (v5, to 0x1584450): `name_get`, the in-game name.
//
// Keeps the leaderboard username in files/doc/leaderboard_username.dat.
// File format, little-endian, 28 bytes:
//   +0  magic "RRUN"
//   +4  version (1)
//   +8  name length (0 = no name)
//   +12 name, 16 bytes, zero padded
//
// Name rules (name_ok, used by name_set and by the popup check chk):
// spaces at both ends dropped, then 3..16 characters of
// A-Z a-z 0-9 _ - . ! ? ~ + * #
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_username.s -o u.o
//   ld.lld -Ttext=0xe2f490 --section-start=.cave2=0x109b634 \
//     --defsym=DOC_DIR=0x12a57f0 \
//     --defsym=SNPRINTF=0x1e19830 --defsym=FOPEN=0x1e17ce0 \
//     --defsym=FWRITE=0x1e17d80 --defsym=FREAD=0x1e17ea0 \
//     --defsym=FCLOSE=0x1e17cf0 --defsym=MODE_W=0x404cda \
//     --defsym=MODE_R=0x42e7fe --defsym=BLOB_APPEND=0x1cbdd28 \
//     --defsym=HDR_BACK=0x1d04b84 --defsym=FUNC_VT_GOT=0x1f7ae30 \
//     --defsym=CHK_VALID=0xee96d4 --defsym=CHK_DEVELIFIED=0xee9630 \
//     --section-start=.cave3=0x1ac0be8 --section-start=.cave4=0x1ac0fac \
//     --defsym=TI_GOT=0x1f6d000 --defsym=DYNCAST=0x1e17c80 \
//     --defsym=ASSIGN=0x15da06c --defsym=SETTEXT=0x10d5f38 \
//     --defsym=DELETE=0x1e17b50 \
//     --section-start=.cave5=0x1584350 --defsym=GETTER_BACK=0x1caf454 \
//     -e name_set -o u.elf u.o

    .text
// 0xe2f490: called by the ENTER RACING CODE popup instead of the promo
// handler (the popup's std::function target, set at 0x1516438):
// x0 = screen (unused), x1 = typed text. Saves the name if name_ok accepts
// it; anything else (NULL from the popup's back button, empty text, a name
// our rules refuse) is ignored and the old file kept. v1/v2 saved "no name"
// for empty text, which Android Back could reach (#104).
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
    adrp x1, MODE_W
    add  x1, x1, :lo12:MODE_W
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

// Branched to from 0x1d04b80 in the Cloudcell request header writer
// (0x1d04438), after the device strings and before the auth block.
// x19 = header blob. If the file holds a name, appends one more string
// (u32 length + bytes) "rrname:<name>". Then runs the replaced
// `ldr x0, [x25]` and goes back to 0x1d04b84. The writer saved x30 and
// x19..x28 are callee-saved, so the calls here are safe.
    .globl name_hdr
name_hdr:
    stp  x29, x30, [sp, #-0x140]!
    mov  x29, sp
    add  x0, sp, #0x40
    bl   make_path
    add  x0, sp, #0x40
    adrp x1, MODE_R
    add  x1, x1, :lo12:MODE_R
    bl   FOPEN
    cbz  x0, 9f
    str  x0, [sp, #0x10]
    mov  x3, x0
    add  x0, sp, #0x18
    mov  x1, #1
    mov  x2, #28
    bl   FREAD
    str  x0, [sp, #0x38]
    ldr  x0, [sp, #0x10]
    bl   FCLOSE
    ldr  x0, [sp, #0x38]
    cmp  x0, #28
    b.ne 9f
    ldr  w8, [sp, #0x18]
    movz w9, #0x5252
    movk w9, #0x4e55, lsl #16
    cmp  w8, w9
    b.ne 9f
    ldr  w8, [sp, #0x1c]
    cmp  w8, #1
    b.lt 9f
    ldr  w8, [sp, #0x20]            // length 3..16, else no name
    cmp  w8, #3
    b.lo 9f
    cmp  w8, #16
    b.hi 9f
    add  w8, w8, #7                 // string length with "rrname:"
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
    ldr  x0, [x25]                  // replaced instruction
    b    HDR_BACK

// x0 = 256-byte buffer -> "<doc dir>leaderboard_username.dat".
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

// x0 = C string. Leaf, uses only x0, x9..x16. Returns w0 = 1 if, after
// dropping spaces at both ends, it is 3..16 characters of
// A-Z a-z 0-9 _ - . ! ? ~ + * #  (x9 = first kept character,
// x12 = length); else w0 = 0. One pass: x11 is the end of the last
// non-space character, so a non-space after a space (a space inside)
// is refused.
    .globl name_ok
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

prefix:
    .ascii "rrname:"
path_fmt:
    .asciz "%sleaderboard_username.dat"
    .balign 8
// Allowed characters, bit n = character (n mod 64):
// 0x00..0x3f: ! # * + - . 0-9 ?    0x40..0x7f: A-Z _ a-z ~
masks:
    .quad 0x83ff6c0a00000000
    .quad 0x47fffffe87fffffe

    .section .cave2, "ax"
// Branched to from 0xee962c in the text-entry popup's check (0xee94f4,
// run on every text change), at the start of its empty/all-space test.
// x19 = popup, x20 = std::string *text, w21 = valid so far. x8..x17 are
// free there; the function saved x30, so `bl` is safe. For our popup
// (its callback at popup+0x3e0 is the std::function __func type with
// name_set as target) the test is name_ok, so the red "Invalid username"
// line and the refused confirm follow our rules. Other popups run the
// replaced `ldrb w8, [x20]` and the develified test.
    .globl chk
chk:
    ldr  x9, [x19, #0x3e0]
    cbz  x9, 1f
    ldr  x10, [x9, #8]
    adrp x11, name_set
    add  x11, x11, :lo12:name_set
    cmp  x10, x11
    b.ne 1f
    ldr  x10, [x9]
    adrp x11, FUNC_VT_GOT
    ldr  x11, [x11, :lo12:FUNC_VT_GOT]
    add  x11, x11, #0x10
    cmp  x10, x11
    b.ne 1f
    ldrb w8, [x20]                  // libc++: bit 0 set = long string
    add  x0, x20, #1
    tbz  w8, #0, 2f
    ldr  x0, [x20, #0x10]
2:  bl   name_ok
    and  w21, w21, w0
    b    CHK_VALID
1:  ldrb w8, [x20]                  // replaced instruction
    b    CHK_DEVELIFIED

// The popup title (0x1516440 / 0x151644c point the heading key here; the
// text lookup returns a string that is not a key as it is). English for
// every language.
    .globl title
title:
    .asciz "Change username (restart required)"

    .section .cave3, "ax"
// v4: called (`bl`) from 0x1514b54 in the Settings screen's widget setup
// (0x1514a64, x19 = screen; it saved x30), in place of
// `str x0, [x19, #0x2a8]`, which keeps the ENTER RACING CODE button
// (id 0x51f1bc4c) it has just found. Runs that store, then finds the
// button's label (id 0x51f1bc4d) the same way (screen vtable +0x28),
// checks it is a GuiLabel and sets its text to the popup title string;
// the label has forceUppercase, so SetText shows it upper case. Returns
// with x8 = [x19] as the next instruction expects.
    .globl btn
btn:
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    str  x0, [x19, #0x2a8]          // replaced instruction
    ldr  x8, [x19]
    ldr  x8, [x8, #0x28]            // find widget by id
    mov  x0, x19
    movz w1, #0xbc4d
    movk w1, #0x51f1, lsl #16
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    cbz  x0, btn_end
    adrp x2, TI_GOT                 // GOT page of the typeinfo pointers
    ldr  x1, [x2, #0xc98]           // GuiComponent
    ldr  x2, [x2, #0xd48]           // GuiLabel
    mov  x3, xzr
    bl   DYNCAST
    cbz  x0, btn_end
    str  x0, [sp, #0x10]            // label
    stp  xzr, xzr, [sp, #0x18]      // empty std::string at sp+0x18
    str  xzr, [sp, #0x28]
    b    btn2

    .section .cave4, "ax"
btn2:
    add  x0, sp, #0x18
    adrp x1, title
    add  x1, x1, :lo12:title
    bl   ASSIGN                     // std::string = title (heap, 34 chars)
    ldr  x0, [sp, #0x10]
    ldrh w2, [x0, #0x240]           // the label's own format bytes
    ldrb w8, [x0, #0x242]
    bfi  w2, w8, #16, #8
    add  x1, sp, #0x18
    bl   SETTEXT                    // moves the string into the label,
    ldrb w8, [sp, #0x18]            // except when the text is unchanged:
    tbz  w8, #0, btn_end            // then it is still ours to free
    ldr  x0, [sp, #0x28]
    bl   DELETE
btn_end:
    ldr  x8, [x19]
    ldp  x29, x30, [sp], #0x30
    ret

// v5 (issue #156): the player's own name in game.
// .cave5 at 0x1584350, this tool's slice 0x1584350..0x1584450 of the dead
// physics-state compare (cave 0x1583704..0x15846a8, tables/lib-code-caves.csv).
// Reached by `b name_get` at 0x1caf450, the first instruction
// (`sub sp, sp, #0x70`) of cc::social::MemberManager vfunc 0x30, the
// getter every screen asks for the player's display name
// (analysis/leaderboard-username.md section 10). In: x0 = the manager,
// x8 = where to build the returned std::string. If the file holds a name
// (same checks as name_hdr), the result is that name (a libc++ short
// string: size << 1, then the text, zero padded) and we return to the
// caller. Otherwise x0, x8 and x30 are put back, the replaced `sub` runs
// and the game's getter goes on at 0x1caf454 ("Guest" or a network id).
// x19..x28 are not used. The file is read on every call (no writable
// cave to cache it in).
    .section .cave5, "ax"
    .globl name_get
name_get:
    stp  x29, x30, [sp, #-0x150]!
    mov  x29, sp
    stp  x0, x8, [sp, #0x10]
    add  x0, sp, #0x50
    bl   make_path
    add  x0, sp, #0x50
    adrp x1, MODE_R
    add  x1, x1, :lo12:MODE_R
    bl   FOPEN
    cbz  x0, 9f
    str  x0, [sp, #0x20]
    mov  x3, x0
    add  x0, sp, #0x30
    mov  x1, #1
    mov  x2, #28
    bl   FREAD
    str  x0, [sp, #0x28]
    ldr  x0, [sp, #0x20]
    bl   FCLOSE
    ldr  x0, [sp, #0x28]
    cmp  x0, #28
    b.ne 9f
    ldr  w8, [sp, #0x30]
    movz w9, #0x5252                // "RR"
    movk w9, #0x4e55, lsl #16       // "UN"
    cmp  w8, w9
    b.ne 9f
    ldr  w8, [sp, #0x34]
    cmp  w8, #1
    b.lt 9f
    ldr  w8, [sp, #0x38]            // length 3..16, else no name
    sub  w9, w8, #3
    cmp  w9, #13
    b.hi 9f
    ldr  x10, [sp, #0x18]           // the result std::string
    stp  xzr, xzr, [x10]
    str  xzr, [x10, #0x10]
    lsl  w9, w8, #1
    strb w9, [x10]
    add  x11, sp, #0x3c
    mov  x12, #0
3:  ldrb w9, [x11, x12]
    add  x13, x10, x12
    strb w9, [x13, #1]
    add  x12, x12, #1
    cmp  x12, x8
    b.lo 3b
    ldp  x29, x30, [sp], #0x150
    ret
9:  ldp  x0, x8, [sp, #0x10]
    ldp  x29, x30, [sp], #0x150
    sub  sp, sp, #0x70              // replaced instruction
    b    GETTER_BACK
