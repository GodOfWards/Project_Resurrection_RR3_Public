// New code for ios/tools/rr3_ios_rrtv_link.py v1.1 (`rrtv-link@v2`; iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// the iOS port of tools/asm/rr3_rrtv_link.s (Android rr3_rrtv_link.py v2),
// issues #918, #888. Part of Project Resurrection's work on Real Racing 3.
// Not affiliated with, endorsed or supported by Electronic Arts.
//
// - .text at 0x102b52100, this tool's slot 0x102b52100..0x102b52200 of the
//   __TEXT gap (zeros in i00). v2: 184 bytes (v1: 40, below).
// - Entered from 0x1001b9574 in the RRTV web helper 0x1001b9424 (Android
//   0xa648a4; its one caller 0x1005d1e64 = Android 0x118b3d0 in
//   NewsRoomManager, VIEW CONTENT on the "REAL RACING TV" popup, a UI
//   click handled by the game loop). There the game has just done
//   `cmp w8, #2` (w8 = item type) at 0x1001b9570, and had
//   `b.eq 0x1001b960c` (content: return 1, nothing opens). b.cond can't
//   reach this cave, so the site is a plain `b` and the flags are tested
//   here.
// - x20 = the helper's copy of the item's string 2 (helper+0x58, an Apple
//   libc++ std::string: bit 7 of byte 23 = long form, data pointer +0,
//   size +8; short form: data at +0, size = byte 23; Android keeps it in
//   x21). For a content item with a non-empty string 2:
//   - "rr3://..." goes to the game itself, as the debug menu's "Main Menu >
//     Enter Deep Link" sends it (its std::function 0x1002cd410, and
//     rr3_ios_browser_links.py's cave): 0x100144888 parses it into cmd /
//     params (Android 0xcd8768), 0x1007c0e6c(MainMenuManager 0x100074d44(),
//     cmd, params, 0) stores the command for the main menu (Android
//     0x14c7a7c; lookup 0x10024da28 upper-cases it, MULTIPLAYERINVITE is
//     name 13). No dispatch when the manager getter returns 0 (no game
//     object), as browser-rr3. v1 opened rr3:// with iOS's openURL, which
//     hands it back to the app (Android's round trip crashed b61, #918).
//   - anything else is opened with EXT (cc::LaunchExternalBrowser
//     0x10170a87c, Android 0x1cbc61c), as v1.
//   Then on to 0x1001b960c (return 1) as before. The two strings live in
//   the cave's own 0x40 bytes below sp and are freed (long form only).
//   x20 is callee-saved; x30 was saved by the helper's prologue; only
//   scratch registers change (0x1001b960c..0x1001b9644 reloads x8/x9; v1
//   already called EXT on this path).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_rrtv_link.s -o r.o
//   ld.lld -Ttext=0x102b52100 --defsym=EXT=0x10170a87c \
//          --defsym=VIDEO=0x1001b9578 --defsym=DONE=0x1001b960c \
//          --defsym=PARSE_LINK=0x100144888 --defsym=MAIN_MENU=0x100074d44 \
//          --defsym=DISPATCH=0x1007c0e6c --defsym=OP_DELETE=0x102270f08 \
//          -e rrtv_link -o r.elf r.o
//   llvm-objdump -d r.elf

    .text
    .globl rrtv_link
rrtv_link:
    b.eq    1f                      // type 2 (content)
    b       VIDEO                   // else: the video path, as before
1:  ldrb    w11, [x20, #0x17]       // short: size; bit 7 = long form
    sxtb    w8, w11
    ldr     x9, [x20, #8]           // long: size
    ldr     x10, [x20]              // long: data
    cmp     w8, #0
    csel    x9, x9, x11, lt
    csel    x10, x10, x20, lt
    cbz     x9, done                // no URL: as before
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
    mov     x0, x20
    mov     x1, sp
    add     x2, sp, #24
    bl      PARSE_LINK              // 0x100144888(url, &cmd, &params)
    bl      MAIN_MENU               // x0 = MainMenuManager (0 without a game)
    cbz     x0, 4f
    mov     x1, sp
    add     x2, sp, #24
    mov     w3, wzr
    bl      DISPATCH                // 0x1007c0e6c(mgr, &cmd, &params, false)
4:  ldrb    w8, [sp, #0x17]
    tbz     w8, #7, 5f
    ldr     x0, [sp]
    bl      OP_DELETE               // free cmd (long form only)
5:  ldrb    w8, [sp, #0x2f]
    tbz     w8, #7, 6f
    ldr     x0, [sp, #24]
    bl      OP_DELETE               // free params (long form only)
6:  add     sp, sp, #0x40
    b       done

ext:
    mov     x0, x20
    bl      EXT                     // open it in the phone's browser (v1)
done:
    b       DONE                    // return 1, as before

// ---------------------------------------------------------------------------
// v1 (`rrtv-link@v1`, v1.0, issue #888), also at 0x102b52100; written by
// `rr3_ios_rrtv_link.py patch --version 1`. Every non-empty string 2 went
// to EXT, rr3:// included. Build: ld.lld -Ttext=0x102b52100
// --defsym=EXT=0x10170a87c --defsym=VIDEO=0x1001b9578
// --defsym=DONE=0x1001b960c -e rrtv_link.
//
//     .text
//     .globl rrtv_link
// rrtv_link:
//     b.eq 1f                 // type 2 (content)
//     b    VIDEO              // else: the video path, as before
// 1:  ldrsb w8, [x20, #0x17]  // string 2 size: long (byte 23 < 0) = [x20+8],
//     ldr  x9, [x20, #8]      //                short = byte 23
//     cmp  w8, #0
//     csel x8, x9, x8, lt
//     cbz  x8, 2f             // no URL: as before
//     mov  x0, x20
//     bl   EXT                // open it in the phone's browser
// 2:  b    DONE               // return 1, as before
