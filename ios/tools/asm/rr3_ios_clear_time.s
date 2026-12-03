// New code for ios/tools/rr3_ios_clear_time.py v1.0 (iOS RealRacing3
// v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5), issue
// #639. Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// iOS port of tools/asm/rr3_clear_time.s v1 (Android rr3_clear_time.py v1).
// Cave 0x102b4f800..0x102b4fc00 (the zero gap of __TEXT between __eh_frame,
// which ends 0x102b4eb54, and __oslogstring 0x102b50000; r-x).
//
// A player clears their own best time from the debug menu:
// - "PRR|Clear my time (tap)" (static entry 43, i00 "Career|Win tapped
//   event", handler 0x1002bbbd0) arms EA's "tapped event" byte 0x103250894;
// - "PRR|Clear ALL my times" (static entry 142, i00 "OMP|Display p2p
//   timing", handler 0x1002c27cc) arms it too, plus our "all" byte: entry
//   142's own byte 0x1032508c1.
// Then the next event tapped in a career event list (tap handler
// 0x10027c2e8) opens EA's "Are you sure?" popup with our message
// (pick_msg, hook 0x10027c43c); Yes runs EA's std::function, whose
// operator() 0x1002815d8 (vtable 0x102b86080 +0x30) now starts with
// `b clear_cb`:
//   1. the event's progress record (career progress = character + 0x9f0,
//      character = [screen + 0x268], lookup 0x100ab75e8) gets
//      m_bestRaceTime (+0x08) = -1; with "all", every record of the map
//      (std::map<int, record>, begin node at progress+0x8, end node at
//      progress+0x10, key node+0x20, record node+0x28) gets it;
//   2. the game is saved (Character|Save game, entry 28: 0x100645574 on
//      [0x103251ea0]);
//   3. one line "<event id or all> <16 hex nonce> <unix time>" is appended
//      to <Documents>/prr_clear.dat;
//   4. both bytes go back to 0.
// rrclear_hdr (hook 0x10170c8a0 in cc::sync::ManagerV34::PackBlobHeader,
// right after rr3_ios_prr_secret.py's hook 0x10170c89c, which returns
// there) adds "rrclear:<event or all>:<nonce>" to every request header for
// each line less than 24 h old (at most 16); with no fresh line the file is
// removed.
//
// Addresses (all read in the i00 file; ios/docs/details/ios-patch-details.md
// section 51 says how each twin was found):
//   TAPPED        0x103250894  entry 43's byte (__DATA)
//   ALL           0x1032508c1  entry 142's byte (__DATA)
//   MENU_REFRESH  0x1002ec014  cheat menu refresh
//   FIND_PROGRESS 0x100ab75e8  record lookup (= Android 0x9bb760)
//   SAVE_GAME     0x100645574  (= Android 0x13a14b8)
//   SAVE_PTR      0x103251ea0  its argument's global (= Android GOT 0x1f6d818)
//   DOC_DIR       0x1005e0884  Documents path, no trailing '/'
//   SNPRINTF 0x102272eac, FOPEN 0x1022717e4, FCLOSE 0x102271778,
//   FGETS 0x1022717b4, FPRINTF 0x1022717fc, SSCANF 0x1022730ec,
//   REMOVE 0x102272d74, TIME 0x1022737b8, RANDOM 0x1022711f0
//                 (__stubs; `llvm-objdump --macho --lazy-bind`)
//   BLOB_APPEND   0x101726078  cc::BinaryBlob::PackData(blob, ptr, len)
//   HDR_BACK      0x10170c8a4  the instruction after the hook
//
// Differences from Android:
// - the bytes are reached by adrp/add (no GOT); character at screen+0x268
//   (Android +0x288);
// - arc4random_buf(nonce, 8) instead of getrandom (never fails);
// - "%s/prr_clear.dat" (no trailing '/' in the iOS Documents path);
// - fprintf / snprintf / sscanf take their variadic arguments on the stack
//   (Apple arm64): every frame keeps its outgoing slots at [sp];
// - the hook's replaced instruction is `ldr x0, [x8, #0x30]`.
// Never writes x18 (Apple platform register).
//
// Build (prints the bytes the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_clear_time.s -o c.o
//   ld.lld --no-relax -Ttext=0x102b4f800 \
//     --defsym=TAPPED=0x103250894 --defsym=ALL=0x1032508c1 \
//     --defsym=MENU_REFRESH=0x1002ec014 --defsym=FIND_PROGRESS=0x100ab75e8 \
//     --defsym=SAVE_GAME=0x100645574 --defsym=SAVE_PTR=0x103251ea0 \
//     --defsym=DOC_DIR=0x1005e0884 --defsym=SNPRINTF=0x102272eac \
//     --defsym=FOPEN=0x1022717e4 --defsym=FCLOSE=0x102271778 \
//     --defsym=FGETS=0x1022717b4 --defsym=FPRINTF=0x1022717fc \
//     --defsym=SSCANF=0x1022730ec --defsym=REMOVE=0x102272d74 \
//     --defsym=TIME=0x1022737b8 --defsym=RANDOM=0x1022711f0 \
//     --defsym=BLOB_APPEND=0x101726078 --defsym=HDR_BACK=0x10170c8a4 \
//     -e clear_cb -o c.elf c.o
//   llvm-objcopy -O binary --only-section=.text c.elf c.bin
//   python3 ios/tools/rr3_ios_clear_time.py words c.bin

    .text
// --- debug menu handlers (static entries 43 and 142) -------------------
// x0 is the cheat screen; EA's entry 43 handler tail-called the menu
// refresh with it, so arm_one does too. Entry 142's handler returned.
    .globl arm_one
arm_one:
    adrp x8, TAPPED
    add  x8, x8, :lo12:TAPPED
    mov  w9, #1
    strb w9, [x8]
    adrp x8, ALL
    add  x8, x8, :lo12:ALL
    strb wzr, [x8]
    b    MENU_REFRESH

    .globl arm_all
arm_all:
    adrp x8, TAPPED
    add  x8, x8, :lo12:TAPPED
    mov  w9, #1
    strb w9, [x8]
    adrp x8, ALL
    add  x8, x8, :lo12:ALL
    strb w9, [x8]
    ret

// --- the popup's message (0x10027c43c: add x1, x1, #0x991 -> bl pick_msg)
// x1 = our message: one event or all events. Only x1, x16, x17 change
// (x8 and x19 are still live in the tap handler).
    .globl pick_msg
pick_msg:
    adrp x16, ALL
    ldrb w17, [x16, :lo12:ALL]
    adr  x1, msg_one
    cbz  w17, 1f
    adr  x1, msg_all
1:  ret

// --- Yes in the popup (0x1002815d8, EA's operator(), -> b clear_cb) ------
// x0 = the std::function's object: +0x8 screen, +0x10 event.
// Frame: [sp] outgoing variadic slots (0x18), +0x20 nonce (8),
// +0x30 path (256), +0x130 x19..x22, +0x150 x29/x30.
    .globl clear_cb
clear_cb:
    sub  sp, sp, #0x160
    stp  x19, x20, [sp, #0x130]
    stp  x21, x22, [sp, #0x140]
    stp  x29, x30, [sp, #0x150]
    add  x29, sp, #0x150
    ldr  x8, [x0, #0x8]             // screen
    ldr  x20, [x0, #0x10]           // event
    ldr  x8, [x8, #0x268]           // character
    add  x19, x8, #0x9f0            // career progress
    adrp x8, ALL
    ldrb w21, [x8, :lo12:ALL]
    mov  w22, #-1
    cbnz w21, 2f
    // one event
    mov  x0, x19
    mov  x1, x20
    bl   FIND_PROGRESS
    cbz  x0, 5f
    str  w22, [x0, #0x8]
    b    5f
    // every record: in-order walk of the libc++ tree
2:  ldr  x9, [x19, #0x8]            // begin node
    add  x10, x19, #0x10            // end node
3:  cmp  x9, x10
    b.eq 5f
    str  w22, [x9, #0x30]           // node +0x28 record, +0x08 m_bestRaceTime
    ldr  x11, [x9, #0x8]            // right
    cbz  x11, 4f
    mov  x9, x11
31: ldr  x11, [x9]                  // leftmost of the right subtree
    cbz  x11, 3b
    mov  x9, x11
    b    31b
4:  ldr  x11, [x9, #0x10]           // parent
    ldr  x12, [x11]
    cmp  x12, x9                    // a left child: the parent is next
    mov  x9, x11
    b.eq 3b
    b    4b
5:  adrp x8, SAVE_PTR               // Character|Save game
    add  x8, x8, :lo12:SAVE_PTR
    ldr  x0, [x8]
    bl   SAVE_GAME
    // the order for the server
    add  x0, sp, #0x20              // arc4random_buf(nonce, 8)
    mov  x1, #8
    bl   RANDOM
    add  x0, sp, #0x30
    bl   make_path
    add  x0, sp, #0x30
    adr  x1, mode_a
    bl   FOPEN
    cbz  x0, 8f
    mov  x22, x0
    mov  x0, #0
    bl   TIME
    ldr  x8, [sp, #0x20]            // nonce
    cbnz w21, 6f
    ldr  w9, [x20]                  // "%u %016llx %ld\n": id, nonce, time
    str  x9, [sp]
    str  x8, [sp, #0x8]
    str  x0, [sp, #0x10]
    adr  x1, fmt_one
    b    7f
6:  str  x8, [sp]                   // "all %016llx %ld\n": nonce, time
    str  x0, [sp, #0x8]
    adr  x1, fmt_all
7:  mov  x0, x22
    bl   FPRINTF
    mov  x0, x22
    bl   FCLOSE
8:  adrp x8, TAPPED                 // one tap, one clear
    add  x8, x8, :lo12:TAPPED
    strb wzr, [x8]
    adrp x8, ALL
    add  x8, x8, :lo12:ALL
    strb wzr, [x8]
    ldp  x29, x30, [sp, #0x150]
    ldp  x21, x22, [sp, #0x140]
    ldp  x19, x20, [sp, #0x130]
    add  sp, sp, #0x160
    ret

// --- request header (0x10170c8a0: ldr x0, [x8, #0x30] -> b rrclear_hdr) --
// x19 = the header blob, x8 = the Cloudcell instance (restored before the
// replaced instruction). x19..x28 are kept by the calls; x0..x17 are free.
// Frame: [sp] outgoing variadic slots (0x18), +0x20 x8, +0x28 FILE*,
// +0x30 now, +0x38 count, +0x40 x29/x30, +0x50 line (80), +0xa0 target
// (16), +0xb0 nonce (40), +0xd8 time, +0xe0 u32 length + string (64),
// +0x120 path (256).
    .globl rrclear_hdr
rrclear_hdr:
    sub  sp, sp, #0x220
    stp  x29, x30, [sp, #0x40]
    add  x29, sp, #0x40
    str  x8, [sp, #0x20]
    add  x0, sp, #0x120
    bl   make_path
    add  x0, sp, #0x120
    adr  x1, mode_r
    bl   FOPEN
    cbz  x0, 19f
    str  x0, [sp, #0x28]
    mov  x0, #0
    bl   TIME
    str  x0, [sp, #0x30]
    str  xzr, [sp, #0x38]
11: add  x0, sp, #0x50
    mov  w1, #80
    ldr  x2, [sp, #0x28]
    bl   FGETS
    cbz  x0, 18f
    add  x8, sp, #0xa0              // sscanf(line, "%15s %39s %ld", ...)
    str  x8, [sp]
    add  x8, sp, #0xb0
    str  x8, [sp, #0x8]
    add  x8, sp, #0xd8
    str  x8, [sp, #0x10]
    add  x0, sp, #0x50
    adr  x1, fmt_scan
    bl   SSCANF
    cmp  w0, #3
    b.ne 11b
    ldr  x8, [sp, #0x30]
    ldr  x9, [sp, #0xd8]
    sub  x8, x8, x9
    mov  x9, #0x5180                // 86400
    movk x9, #0x1, lsl #16
    cmp  x8, x9                     // older than 24 h (or from the future): skip
    b.hs 11b
    add  x8, sp, #0xa0              // snprintf(s, 60, "rrclear:%s:%s", target, nonce)
    str  x8, [sp]
    add  x8, sp, #0xb0
    str  x8, [sp, #0x8]
    add  x0, sp, #0xe4
    mov  x1, #60
    adr  x2, fmt_hdr
    bl   SNPRINTF
    cmp  w0, #9
    b.lt 11b
    cmp  w0, #59
    b.gt 11b
    str  w0, [sp, #0xe0]
    add  w2, w0, #4
    mov  x0, x19
    add  x1, sp, #0xe0
    bl   BLOB_APPEND
    ldr  x8, [sp, #0x38]
    add  x8, x8, #1
    str  x8, [sp, #0x38]
    cmp  x8, #16
    b.lo 11b
18: ldr  x0, [sp, #0x28]
    bl   FCLOSE
    ldr  x8, [sp, #0x38]
    cbnz x8, 19f
    add  x0, sp, #0x120             // nothing fresh: the file is done
    bl   REMOVE
19: ldr  x8, [sp, #0x20]
    ldp  x29, x30, [sp, #0x40]
    add  sp, sp, #0x220
    ldr  x0, [x8, #0x30]            // replaced instruction
    b    HDR_BACK

// x0 = 256-byte buffer -> "<Documents>/prr_clear.dat".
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

msg_one:
    .asciz "Clear your best time on this event, here and online?"
msg_all:
    .asciz "Clear ALL your best times, here and online?"
fmt_one:
    .asciz "%u %016llx %ld\n"
fmt_all:
    .asciz "all %016llx %ld\n"
fmt_scan:
    .asciz "%15s %39s %ld"
fmt_hdr:
    .asciz "rrclear:%s:%s"
mode_a:
    .asciz "a"
mode_r:
    .asciz "r"
path_fmt:
    .asciz "%s/prr_clear.dat"
    .balign 4
