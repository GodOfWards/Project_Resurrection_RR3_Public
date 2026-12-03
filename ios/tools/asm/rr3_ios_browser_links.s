// New code for ios/tools/rr3_ios_browser_links.py part browser-rr3 v1, the
// iOS port of tools/asm/rr3_browser_links.s (Android v1), issue #492 (#427).
// iOS RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x102b52e00, in the zero tail of the r-x __TEXT segment
//   (cave 0x102b52e00..0x102b52ec0, allocated by the coordinator; up to
//   0x102b53200 until 2026-11-26, when the tail went to rr3_ios_gearbox.py).
// - Entered with `b` from 0x101709dc4 in
//   cc::WebBrowserManager::LoadShouldStartCallback(int, const std::string&)
//   (0x101709d8c; = Android 0x1cbbaa0), right after its hook check
//   (this+0x40). Registers there: x19 = const std::string& url, x20 = the
//   WebBrowserManager (this), frame 0x90 made by the function (x29/x30 at
//   sp+0x80, x19..x22 at sp+0x60..0x7f); sp+0x00..0x2f is not live yet
//   (the function first writes it at 0x101709f64/0x101709f88). No stack
//   guard in this function. x8..x12 are scratch: the original code sets x8
//   at 0x101709dc4 and x9..x11 before reading them; x12 is not used.
// - A URL starting with "rr3://" goes to the game as the debug menu's
//   "Main Menu > Enter Deep Link" sends it (its std::function 0x1002cd410,
//   0x1002cd4b0..0x1002cd4e0): 0x100144888 parses it into cmd / params
//   (strncpy + strtok "://", "rr3", "/"), 0x1007c0e6c(MainMenuManager, cmd,
//   params, 0) stores the command (lookup 0x10024da28 upper-cases it;
//   MULTIPLAYERINVITE is name 13 of its 32). The manager comes from
//   0x100074d44 ([[0x103251e60]+0x17f8], 0 without a game: then nothing is
//   dispatched, a guard Android's v1 does not have). The two strings are
//   freed, the browser closes as for close:// (0x10170a050: this vtable
//   +0x50) and the callback returns false (0x10170a0bc: not loaded).
// - Anything else: the replaced adrp, back to 0x101709dc8.
// - libc++ std::string on iOS: bit 7 of byte +0x17 = long form (data
//   pointer +0, size +8); short form: data at +0, size = byte +0x17.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_browser_links.s -o b.o
//   ld.lld -Ttext=0x102b52e00 --defsym=PARSE_LINK=0x100144888 \
//     --defsym=MAIN_MENU=0x100074d44 --defsym=DISPATCH=0x1007c0e6c \
//     --defsym=OP_DELETE=0x102270f08 --defsym=RETURN_FALSE=0x10170a0bc \
//     --defsym=BACK=0x101709dc8 --defsym=PAGE=0x1032eb000 \
//     -e browser_rr3 -o b.elf b.o

    .text
    .globl browser_rr3
browser_rr3:
    ldrb    w11, [x19, #0x17]       // short: size; bit 7 = long form
    sxtb    w8, w11
    ldr     x9, [x19, #8]           // long: size
    ldr     x10, [x19]              // long: data
    cmp     w8, #0
    csel    x9, x9, x11, lt
    csel    x10, x10, x19, lt
    cmp     x9, #6                  // "rr3://" needs 6 bytes
    b.lo    other
    ldr     w11, [x10]              // "rr3:" (unaligned loads are fine on arm64)
    mov     w12, #0x7272
    movk    w12, #0x3a33, lsl #16
    cmp     w11, w12
    b.ne    other
    ldrh    w11, [x10, #4]          // "//"
    mov     w12, #0x2f2f
    cmp     w11, w12
    b.ne    other

    stp     xzr, xzr, [sp]          // cmd = "" at sp+0 (libc++ short, empty)
    str     xzr, [sp, #16]
    stp     xzr, xzr, [sp, #24]     // params = "" at sp+24
    str     xzr, [sp, #40]
    mov     x0, x19
    mov     x1, sp
    add     x2, sp, #24
    bl      PARSE_LINK              // 0x100144888(url, &cmd, &params)
    bl      MAIN_MENU               // x0 = MainMenuManager (0 without a game)
    cbz     x0, 1f
    mov     x1, sp
    add     x2, sp, #24
    mov     w3, wzr
    bl      DISPATCH                // 0x1007c0e6c(mgr, &cmd, &params, false)
1:  ldrb    w8, [sp, #0x17]
    tbz     w8, #7, 2f
    ldr     x0, [sp]
    bl      OP_DELETE               // free cmd (long form only)
2:  ldrb    w8, [sp, #0x2f]
    tbz     w8, #7, 3f
    ldr     x0, [sp, #24]
    bl      OP_DELETE               // free params (long form only)
3:  ldr     x8, [x20]               // close the browser, as close:// does
    ldr     x8, [x8, #0x50]
    mov     x0, x20
    blr     x8
    b       RETURN_FALSE            // w0 = 0: the WebView does not load it

other:
    adrp    x8, PAGE                // the replaced instruction (0x101709dc4)
    b       BACK
