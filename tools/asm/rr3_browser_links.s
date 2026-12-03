// New code for tools/rr3_browser_links.py part browser-rr3 v1
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #492 (#427).
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x158456c, the free end of the dead physics-state compare
//   (cave 0x1583704..0x15846a8, tables/lib-code-caves.csv; requires nothing).
// - Entered with `b` from 0x1cbbae8 in CloudCell's LoadShouldStartCallback
//   (0x1cbbaa0), right after its hook check. Registers there: x19 = const
//   std::string& url, x20 = the browser, x22 = TPIDR_EL0, frame 0xa0 set up
//   (stack guard at [x29-0x38] = [sp+0x58]; sp+0x00..0x2f not live yet).
//   x8..x12 are scratch: the original code sets x8 at 0x1cbbae8 and the
//   others before reading them.
// - A URL starting with "rr3://" goes to the game as the debug menu's
//   "Main Menu > Enter Deep Link" sends it (0xa7c82c..0xa7c85c):
//   0xcd8768 parses it into cmd / params, 0x14c7a7c(MainMenuManager, cmd,
//   params, 0) stores the command (lookup 0xa3b74c upper-cases it, so
//   MultiplayerInvite = case 13 = the invite popup 0xf790ac). The two
//   strings are freed, the browser closes as for close:// (0x1cbbc74:
//   vtable +0x50) and the callback returns false (0x1cbbe60: not loaded).
// - Anything else: the replaced adrp, back to 0x1cbbaec.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_browser_links.s -o b.o
//   ld.lld -Ttext=0x158456c --defsym=PARSE_LINK=0xcd8768 \
//     --defsym=MAIN_MENU=0x10ab9c4 --defsym=DISPATCH=0x14c7a7c \
//     --defsym=OP_DELETE=0x1e17b50 --defsym=RETURN_FALSE=0x1cbbe60 \
//     --defsym=BACK=0x1cbbaec --defsym=PAGE=0x1fc6000 -e browser_rr3 -o b.elf b.o

    .text
    .globl browser_rr3
browser_rr3:
    ldrb    w8, [x19]               // libc++ string: bit 0 = long form
    ldr     x9, [x19, #8]           // long: size
    ldr     x10, [x19, #16]         // long: data
    lsr     x11, x8, #1             // short: size
    add     x12, x19, #1            // short: data
    tst     w8, #1
    csel    x9, x11, x9, eq
    csel    x10, x12, x10, eq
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
    bl      PARSE_LINK              // 0xcd8768(url, &cmd, &params)
    bl      MAIN_MENU               // x0 = MainMenuManager
    mov     x1, sp
    add     x2, sp, #24
    mov     w3, wzr
    bl      DISPATCH                // 0x14c7a7c(mgr, &cmd, &params, false)
    ldrb    w8, [sp]
    tbz     w8, #0, 1f
    ldr     x0, [sp, #16]
    bl      OP_DELETE               // free cmd (long form only)
1:  ldrb    w8, [sp, #24]
    tbz     w8, #0, 2f
    ldr     x0, [sp, #40]
    bl      OP_DELETE               // free params (long form only)
2:  ldr     x8, [x20]               // close the browser, as close:// does
    mov     x0, x20
    ldr     x8, [x8, #0x50]
    blr     x8
    b       RETURN_FALSE            // w0 = 0: the WebView does not load it

other:
    adrp    x8, PAGE                // the replaced instruction (0x1cbbae8)
    b       BACK
