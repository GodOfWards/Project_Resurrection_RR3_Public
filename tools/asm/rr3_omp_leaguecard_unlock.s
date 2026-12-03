// New code for tools/rr3_omp_leaguecard.py v4 (`omp-leaguecard@v4`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #961.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// "FINISH X MORE RACES IN C LEAGUE" on a locked row, as EA's 2018 card had.
//
// .text at 0x11517a4, a new cave: an unreferenced SIMD float -> byte
// conversion routine 0x11517a4..0x1152138 (2452 bytes; no b/bl/b.cond/cbz/
// tbz/adr/ldr-literal or adrp+add into it, no adrp of its pages, no
// relocation, symbol or 8-byte value pointing into it; the function before
// it ends in bl __stack_chk_fail; tables/lib-code-caves.csv).
//
// unlock replaces `bl SHOW` at 0xfeda08 in `fill` (tools/asm/rr3_omp_leaguecard.s),
// the call that shows or hides LEAGUE_UNLOCK_FRAME_n for rows n = 2, 3.
// Entry as SHOW's: x0 = the frame (or null), w1 = locked. In fill's state:
// w22 = n, x20 = the OMP schedule object, x21 = the layout root, x29 =
// fill's frame (the helpers FIND, MKNAME, SETTEXT_H and PUTU use it; this
// code never moves x29). Only x0-x15 and the stack are used; x19-x28 stay
// fill's.
//   1. SHOW(frame, locked), as before.
//   2. Locked: count = byte n-1 of 10536 field 41 (omp+0x80; CC v6.46 sends
//      the races left to open league n there: byte 1 = B, byte 2 = A; bits
//      0-2 stay the lock bits).
//      key = GAMETEXT_OMP_LEAGUE_LOCKED for 0 (an older CC, or a forced
//      member), ..._UNLOCK_REQUIREMENT_MESSAGE_SINGLE for 1, else
//      ..._UNLOCK_REQUIREMENT_MESSAGE; text = GETTEXT(key) (0x10aa8c8, the
//      game's text in the player's language; the key itself if missing).
//   3. The text is copied to a 256-byte buffer on this stack (at most 240
//      bytes), each "[n...]" placeholder becoming the count and any other
//      "[...]" ([sLeague]) the previous league's letter ('E' - n: row 2 B
//      -> C, row 3 A -> B), as EA's text said.
//   4. LEAGUE_UNLOCK_TEXT_n = the text (SETTEXT_H, null-safe).
//
// .prr_carname at 0x1151914 (v5, right after unlock): carname_text replaces
//   `bl CARNAME` at 0xfed924 in fill. CARNAME (0xc66c10, mode 5) returns a
//   pointer to the car's libc++ std::string (car+0x2c0 / +0x2a8), not to
//   its characters: today's card copies it with the std::string copy
//   constructor (0xa9c554). v1-v4 passed that pointer on as the text, so a
//   short name showed its size byte first (size x 2: 22 characters -> ',',
//   17 -> '"') and a long name showed its capacity byte ('1') (b61-stable,
//   2026-11-24). carname_text returns the characters: +1 for a short string
//   (flag bit 0 of byte 0 clear), the pointer at +0x10 for a long one. Uses
//   x8-x10 and the stack only.
//
// .prr_rowtext at 0x1151938 (v6, right after carname_text): rowtext replaces
//   the five words of the car-name call in fill (0xfed914..0xfed924), and
//   v6's fill shows labels 1-4 of each row (title + three tracks).
//   Entry: x0 = the OMP object, w1 = row n (1, 2, 3 = C, B, A), w2 = label
//   m, x3 = fill's text buffer (x29+0xc0, 56 bytes). Returns x0 = the
//   text (NUL-terminated; "" in the buffer when there is none).
//   m = 1, the title: part n-1 of 10536 field 18 (omp+0x128, a libc++
//     std::string; CC v6.48 sends "C|B|A" to omp-leaguecard@v6 builds), up
//     to the next "|" or the end, at most 47 characters, copied to the
//     buffer. Fewer parts: "".
//   m = 2..4, track k = m - 2: id = the byte at omp + offs[(n-1)*3 + k]
//     (CC v6.48: A = field 42 bytes 0-2 = omp+0x84..0x86, B = field 43
//     bytes 0-2 = omp+0x88..0x8a, C = byte 3 of fields 41 / 42 / 43 =
//     omp+0x83 / 0x87 / 0x8b). 0: "". Else the strip's own chain (0xa9bd0c):
//     track = TRACK 0x1422da4([[GOT 0x1f6d648]], id), NULL -> ""; its name
//     key is the libc++ std::string at track+0x378; text = GETTEXT(key)
//     (0x10aa8c8, the player's language).
//   Uses x0-x15 and 16 bytes of stack; never touches x29 or x19-x28.
//
// Build:
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_leaguecard_unlock.s -o u.o
//   ld.lld --section-start=.prr_carname=0x1151914 --section-start=.prr_rowtext=0x1151938
//          --defsym=TRACK=0x1422da4 --defsym=TRACKS_GOT=0x1f6d648 -Ttext=0x11517a4 --defsym=SHOW=0x106d1fc --defsym=GETTEXT=0x10aa8c8
//          --defsym=FIND=0xfedb58 --defsym=MKNAME=0xfedb90 --defsym=SETTEXT_H=0xfedbbc
//          --defsym=PUTU=0xfedbf8 --defsym=CARNAME=0xc66c10 -e unlock -o u.elf u.o

    .text
    .globl unlock
unlock:
    sub  sp, sp, #0x120
    stp  x0, x30, [sp]
    str  w1, [sp, #0x10]
    bl   SHOW                       // as before (null-safe)
    ldr  w1, [sp, #0x10]
    cbz  w1, 9f                     // open: the frame is hidden, nothing to write
    ldr  w8, [x20, #0x80]           // 10536 field 41
    sub  w9, w22, #1
    lsl  w9, w9, #3
    lsr  w8, w8, w9
    and  w8, w8, #0xff              // races left (0 = unknown)
    str  w8, [sp, #0x14]
    adr  x0, k_locked
    cbz  w8, 1f
    adr  x0, k_single
    cmp  w8, #1
    b.eq 1f
    adr  x0, k_many
1:  bl   GETTEXT
    mov  x13, x0                    // source (x13-x15: PUTU uses x8-x12 and w1)
    add  x0, sp, #0x20              // buffer
    add  x14, sp, #0x110            // stop here: room for a number and the NUL
2:  cmp  x0, x14
    b.hs 5f
    ldrb w9, [x13], #1
    cbz  w9, 5f
    cmp  w9, #'['
    b.eq 3f
    strb w9, [x0], #1
    b    2b
3:  ldrb w15, [x13]                 // 'n': the count, else the league letter
4:  ldrb w9, [x13], #1
    cbz  w9, 5f
    cmp  w9, #']'
    b.ne 4b
    cmp  w15, #'n'
    b.ne 6f
    ldr  w1, [sp, #0x14]
    bl   PUTU                       // x0 advances
    b    2b
6:  mov  w9, #'E'
    sub  w9, w9, w22                // row 2 (B) -> 'C', row 3 (A) -> 'B'
    strb w9, [x0], #1
    b    2b
5:  strb wzr, [x0]
    adr  x1, t_text
    mov  w2, w22
    bl   MKNAME                     // x1 = "LEAGUE_UNLOCK_TEXT_<n>"
    bl   FIND                       // x0 = the label or null
    add  x1, sp, #0x20
    bl   SETTEXT_H                  // null-safe
9:  ldp  x0, x30, [sp]
    add  sp, sp, #0x120
    ret

k_locked:   .asciz "GAMETEXT_OMP_LEAGUE_LOCKED"
k_single:   .asciz "GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE_SINGLE"
k_many:     .asciz "GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE"
t_text:     .asciz "LEAGUE_UNLOCK_TEXT_#"

    .section .prr_carname, "ax"
    .globl carname_text
carname_text:
    str  x30, [sp, #-16]!
    bl   CARNAME                    // x0 = the car's std::string
    ldrb w8, [x0]
    add  x9, x0, #1                 // short: the characters follow the size byte
    ldr  x10, [x0, #0x10]           // long: data pointer (inside the 24-byte object either way)
    tst  w8, #1
    csel x0, x10, x9, ne
    ldr  x30, [sp], #16
    ret

// ---------------------------------------------------------------- rowtext (v6)
    .section .prr_rowtext, "ax"
    .globl rowtext
rowtext:
    str  x30, [sp, #-0x10]!
    strb wzr, [x3]                  // "" unless found
    cmp  w2, #1
    b.ne rt_track
    add  x8, x0, #0x128             // field 18 (std::string)
    ldrb w9, [x8]
    add  x10, x8, #1                // short: data at +1,
    lsr  x11, x9, #1                //   size = byte 0 / 2
    ldr  x12, [x8, #0x10]           // long: data,
    ldr  x13, [x8, #8]              //   size
    tst  w9, #1
    csel x10, x12, x10, ne
    csel x11, x13, x11, ne
    add  x11, x10, x11              // end
    sub  w1, w1, #1                 // "|" to skip
1:  cbz  w1, 3f
2:  cmp  x10, x11
    b.hs rt_out                     // fewer parts
    ldrb w9, [x10], #1
    cmp  w9, #'|'
    b.ne 2b
    sub  w1, w1, #1
    b    1b
3:  mov  x14, x3
    add  x15, x3, #47
4:  cmp  x10, x11
    b.hs 5f
    cmp  x14, x15
    b.hs 5f
    ldrb w9, [x10], #1
    cmp  w9, #'|'
    b.eq 5f
    strb w9, [x14], #1
    b    4b
5:  strb wzr, [x14]
    b    rt_out
rt_track:
    sub  w9, w2, #2                 // k
    cmp  w9, #2
    b.hi rt_out
    sub  w8, w1, #1
    cmp  w8, #2
    b.hi rt_out
    add  w8, w8, w8, lsl #1
    add  w8, w8, w9
    adr  x9, rt_offs
    ldrb w8, [x9, w8, uxtw]
    ldrb w1, [x0, x8]               // track id
    cbz  w1, rt_out
    str  x3, [sp, #8]
    adrp x0, TRACKS_GOT
    ldr  x0, [x0, :lo12:TRACKS_GOT]
    ldr  x0, [x0]                   // the track list
    bl   TRACK
    ldr  x3, [sp, #8]
    cbz  x0, rt_out
    add  x8, x0, #0x378             // name key (std::string)
    ldrb w9, [x8]
    add  x10, x8, #1
    ldr  x11, [x8, #0x10]
    tst  w9, #1
    csel x0, x11, x10, ne
    bl   GETTEXT
    ldr  x30, [sp], #0x10
    ret
rt_out:
    mov  x0, x3
    ldr  x30, [sp], #0x10
    ret
rt_offs:
    .byte 0x83, 0x87, 0x8b          // row 1, C: byte 3 of fields 41, 42, 43
    .byte 0x88, 0x89, 0x8a          // row 2, B: field 43 bytes 0-2
    .byte 0x84, 0x85, 0x86          // row 3, A: field 42 bytes 0-2
    .balign 4
