// New code for tools/rr3_rrtv_link.py v2 (`rrtv-link@v2`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issues #918, #888.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x987cd4, in the zero padding between .eh_frame and .text
//   (0x9876c4..0x988000, tables/lib-code-caves.csv; requires nothing),
//   right after debug-menu settings@v9 (0x9876c8..0x987cd4). v1's cave
//   (0xfed5d0) is not used by v2.
// - Entered from 0xa649fc in the RRTV web helper 0xa648a4 (called by
//   NewsRoomManager 0x118b380 from VIEW CONTENT on the "REAL RACING TV"
//   popup, on the game thread). There the game has just done
//   `cmp w8, #2` (w8 = item type) at 0xa649f8, and had `b.eq 0xa64a94`
//   (content: return 1, nothing opens). The site is a plain `b`; the flags
//   are tested here.
// - x21 = the helper's copy of the item's string 2 (helper+0x58, a libc++
//   std::string). For a content item with a non-empty string 2:
//   - "rr3://..." goes to the game itself, as the debug menu's "Main Menu >
//     Enter Deep Link" sends it (0xa7c82c..0xa7c85c): 0xcd8768 parses it
//     into cmd / params, 0x14c7a7c(MainMenuManager 0x10ab9c4(), cmd,
//     params, 0) stores the command for the main menu (lookup 0xa3b74c
//     upper-cases it: MultiplayerInvite = case 13 = the invite popup
//     0xf790ac). No Android round trip: v1 handed rr3:// to Android, which
//     paused and resumed the game within ~0.25 s, and the game crashed
//     after losing its GL context (#918, b61-stable, 2026-11-25).
//   - anything else is opened with OPEN_EXT (0x1cbc61c: Uri.parse +
//     ACTION_VIEW, the phone's browser), as v1.
//   Then on to 0xa64a94 (return 1) as before. The two strings live in the
//   cave's own 0x40 bytes below sp and are freed (long form only). x21 is
//   callee-saved; x30 was saved by the helper's prologue; only scratch
//   registers change.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_rrtv_link.s -o r.o
//   ld.lld -Ttext=0x987cd4 --defsym=OPEN_EXT=0x1cbc61c --defsym=VIDEO=0xa64a00 \
//          --defsym=DONE=0xa64a94 --defsym=PARSE_LINK=0xcd8768 \
//          --defsym=MAIN_MENU=0x10ab9c4 --defsym=DISPATCH=0x14c7a7c \
//          --defsym=OP_DELETE=0x1e17b50 -e rrtv_link -o r.elf r.o
//   llvm-objdump -d r.elf

    .text
    .globl rrtv_link
rrtv_link:
    b.eq    1f                      // type 2 (content)
    b       VIDEO                   // else: the video path, as before
1:  ldrb    w8, [x21]               // libc++ string: bit 0 = long form
    tbnz    w8, #0, 2f
    lsr     x9, x8, #1              // short: size
    add     x10, x21, #1            // short: data
    b       3f
2:  ldr     x9, [x21, #8]           // long: size
    ldr     x10, [x21, #16]         // long: data
3:  cbz     x9, done                // no URL: as before
    cmp     x9, #6                  // "rr3://" needs 6 bytes
    b.lo    ext
    ldr     w11, [x10]              // "rr3:" (unaligned loads are fine on arm64)
    mov     w12, #0x7272
    movk    w12, #0x3a33, lsl #16
    cmp     w11, w12
    b.ne    ext
    ldrh    w11, [x10, #4]          // "//"
    mov     w12, #0x2f2f
    cmp     w11, w12
    b.ne    ext

    sub     sp, sp, #0x40
    stp     xzr, xzr, [sp]          // cmd = "" at sp+0 (libc++ short, empty)
    str     xzr, [sp, #16]
    stp     xzr, xzr, [sp, #24]     // params = "" at sp+24
    str     xzr, [sp, #40]
    mov     x0, x21
    mov     x1, sp
    add     x2, sp, #24
    bl      PARSE_LINK              // 0xcd8768(url, &cmd, &params)
    bl      MAIN_MENU               // x0 = MainMenuManager
    mov     x1, sp
    add     x2, sp, #24
    mov     w3, wzr
    bl      DISPATCH                // 0x14c7a7c(mgr, &cmd, &params, false)
    ldrb    w8, [sp]
    tbz     w8, #0, 4f
    ldr     x0, [sp, #16]
    bl      OP_DELETE               // free cmd (long form only)
4:  ldrb    w8, [sp, #24]
    tbz     w8, #0, 5f
    ldr     x0, [sp, #40]
    bl      OP_DELETE               // free params (long form only)
5:  add     sp, sp, #0x40
    b       done

ext:
    mov     x0, x21
    bl      OPEN_EXT                // open it in the phone's browser (v1)
done:
    b       DONE                    // return 1, as before

// ---------------------------------------------------------------------------
// v1 (`rrtv-link@v1`, issue #888), .text at 0xfed5d0; written by
// `rr3_rrtv_link.py patch --version 1`. Every non-empty string 2 went to
// OPEN_EXT, rr3:// included (that crashed the game, #918). Build: ld.lld
// -Ttext=0xfed5d0 --defsym=OPEN_EXT=0x1cbc61c --defsym=VIDEO=0xa64a00
// --defsym=DONE=0xa64a94 -e rrtv_link.
//
//     .text
//     .globl rrtv_link
// rrtv_link:
//     b.eq 1f                 // type 2 (content)
//     b    VIDEO              // else: the video path, as before
// 1:  ldrb w8, [x21]          // string 2 size: short form = byte0 >> 1,
//     tbnz w8, #0, 2f         //                long form = [x21 + 8]
//     lsr  x8, x8, #1
//     b    3f
// 2:  ldr  x8, [x21, #8]
// 3:  cbz  x8, 4f             // no URL: as before
//     mov  x0, x21
//     bl   OPEN_EXT           // open it in the phone's browser
// 4:  b    DONE               // return 1, as before
