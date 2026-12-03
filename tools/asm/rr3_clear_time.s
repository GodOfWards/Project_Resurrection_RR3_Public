// New code for tools/rr3_clear_time.py v1 (libRealRacing3.so v14.0.1
// arm64, develified build), issue #639. Part of Project Resurrection's
// work on Real Racing 3. Not affiliated with, endorsed or supported by
// Electronic Arts.
// - .text at 0xfed080, this tool's slice 0xfed080..0xfed480 of the dead
//   benchmark-table filler (cave 0xfec9c4..0xfede6c,
//   tables/lib-code-caves.csv; 0xfed000..0xfed080 is rr3_omp_contact.py's).
//
// A player clears their own best time from the debug menu:
// - "PRR|Clear my time (tap)" (EA's static entry 43, Career|Win tapped
//   event) arms EA's "tapped event" flag (byte at GOT 0x1f6e5c8);
// - "PRR|Clear ALL my times" (static entry 142, OMP|Display p2p timing)
//   arms it too, plus our "all" byte (its own byte, GOT 0x1f6e6f0, read by
//   nothing else in the game).
// Then the next event tapped in a career event list (tap handler 0xdca43c)
// opens EA's "Are you sure?" popup with our message (pick_msg); Yes runs
// EA's std::function, whose operator() 0xdcded0 now starts with
// `b clear_cb`:
//   1. the event's progress record (career progress = character + 0x9f0,
//      lookup 0x9bb760) gets m_bestRaceTime (+0x08) = -1, the game's own
//      "no time", so any next lap is a new best; with "all", every record
//      of the map (std::map<int, record>, begin node at progress+0x8,
//      end node at progress+0x10) gets it; completion is left alone;
//   2. the game is saved (Character|Save game: 0x13a14b8 on [[GOT 0x1f6d818]]);
//   3. one line "<event id or all> <16 hex nonce> <unix time>" is appended
//      to files/doc/prr_clear.dat;
//   4. both flags go back to 0 (one tap, one clear).
// rrclear_hdr (hook 0x1d04b28 in the Cloudcell request header writer)
// adds "rrclear:<event or all>:<nonce>" to every request header for each
// line less than 24 h old (at most 16), so tools/rr3_cc_server.py v5.90
// clears the time and ghost on the server once per nonce. When no line is
// fresh any more, the file is removed.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_clear_time.s -o c.o
//   ld.lld -Ttext=0xfed080 --defsym=DOC_DIR=0x12a57f0 --defsym=SNPRINTF=0x1e19830 \
//     --defsym=FOPEN=0x1e17ce0 --defsym=FCLOSE=0x1e17cf0 --defsym=FGETS=0x1e18ad0 \
//     --defsym=FPRINTF=0x1e18250 --defsym=SSCANF=0x1e181f0 --defsym=REMOVE=0x1e18a40 \
//     --defsym=TIME=0x1e17c70 --defsym=SYSCALL=0x1e19950 --defsym=BLOB_APPEND=0x1cbdd28 \
//     --defsym=FIND_PROGRESS=0x9bb760 --defsym=SAVE_GAME=0x13a14b8 \
//     --defsym=MENU_REFRESH=0xe32728 --defsym=HDR_BACK=0x1d04b2c \
//     --defsym=GOT_TAPPED=0x1f6e5c8 --defsym=GOT_ALL=0x1f6e6f0 --defsym=GOT_SAVE=0x1f6d818 \
//     -e clear_cb -o c.elf c.o
//   llvm-objcopy -O binary --only-section=.text c.elf c.bin
//   python3 tools/rr3_clear_time.py words c.bin   (prints the CODE tuple)

    .text
// --- debug menu handlers (static entries 43 and 142) -------------------
// x0 is the menu's argument; EA's entry 43 handler tail-called the menu
// refresh with it, so arm_one does too. Entry 142's handler returned.
    .globl arm_one
arm_one:
    adrp x8, GOT_TAPPED
    ldr  x8, [x8, :lo12:GOT_TAPPED]
    mov  w9, #1
    strb w9, [x8]
    adrp x8, GOT_ALL
    ldr  x8, [x8, :lo12:GOT_ALL]
    strb wzr, [x8]
    b    MENU_REFRESH

    .globl arm_all
arm_all:
    adrp x8, GOT_TAPPED
    ldr  x8, [x8, :lo12:GOT_TAPPED]
    mov  w9, #1
    strb w9, [x8]
    adrp x8, GOT_ALL
    ldr  x8, [x8, :lo12:GOT_ALL]
    strb w9, [x8]
    ret

// --- the popup's message (0xdca5c0: add x1, x1, #0xf69 -> bl pick_msg) ---
// x1 = our message: one event or all events. Only x1, x16, x17 change
// (x8 and x10 are still live in the tap handler).
    .globl pick_msg
pick_msg:
    adrp x16, GOT_ALL
    ldr  x16, [x16, :lo12:GOT_ALL]
    ldrb w17, [x16]
    adr  x1, msg_one
    cbz  w17, 1f
    adr  x1, msg_all
1:  ret

// --- Yes in the popup (0xdcded0, EA's operator(), -> b clear_cb) ---------
// x0 = the std::function's object: +0x8 screen, +0x10 event.
// Frame: +0x10 x19..x22, +0x30 nonce (8), +0x40 path (224).
    .globl clear_cb
clear_cb:
    stp  x29, x30, [sp, #-0x140]!
    mov  x29, sp
    stp  x19, x20, [sp, #0x10]
    stp  x21, x22, [sp, #0x20]
    ldr  x8, [x0, #0x8]             // screen
    ldr  x20, [x0, #0x10]           // event
    ldr  x8, [x8, #0x288]           // character
    add  x19, x8, #0x9f0            // career progress
    adrp x8, GOT_ALL
    ldr  x8, [x8, :lo12:GOT_ALL]
    ldrb w21, [x8]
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
    str  w22, [x9, #0x30]           // node +0x28 value, +0x08 m_bestRaceTime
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
5:  adrp x8, GOT_SAVE                // Character|Save game
    ldr  x8, [x8, :lo12:GOT_SAVE]
    ldr  x0, [x8]
    bl   SAVE_GAME
    // the order for the server
    mov  x0, #278                   // getrandom(nonce, 8, 0)
    add  x1, sp, #0x30
    mov  x2, #8
    mov  x3, #0
    bl   SYSCALL
    cmp  x0, #8
    b.ne 8f
    add  x0, sp, #0x40
    bl   make_path
    add  x0, sp, #0x40
    adr  x1, mode_a
    bl   FOPEN
    cbz  x0, 8f
    mov  x22, x0
    mov  x0, #0
    bl   TIME
    mov  x4, x0                     // "%u %016llx %ld\n" / "all %016llx %ld\n"
    ldr  x3, [sp, #0x30]
    mov  x0, x22
    cbnz w21, 6f
    adr  x1, fmt_one
    ldr  w2, [x20]                  // event id
    bl   FPRINTF
    b    7f
6:  adr  x1, fmt_all
    mov  x2, x3
    mov  x3, x4
    bl   FPRINTF
7:  mov  x0, x22
    bl   FCLOSE
8:  adrp x8, GOT_TAPPED             // one tap, one clear
    ldr  x8, [x8, :lo12:GOT_TAPPED]
    strb wzr, [x8]
    adrp x8, GOT_ALL
    ldr  x8, [x8, :lo12:GOT_ALL]
    strb wzr, [x8]
    ldp  x21, x22, [sp, #0x20]
    ldp  x19, x20, [sp, #0x10]
    ldp  x29, x30, [sp], #0x140
    ret

// --- request header (0x1d04b28: ldr x0, [x8, #0x10] -> b rrclear_hdr) ---
// x19 = the header blob, x8 live (restored before the replaced
// instruction). x20..x28 are kept by the calls.
// Frame: +0x10 x8, +0x18 FILE*, +0x20 now, +0x28 count, +0x30 line (80),
// +0x80 target (16), +0x90 nonce (40), +0xb8 time, +0xc0 u32 length +
// string (64), +0x100 path (224).
    .globl rrclear_hdr
rrclear_hdr:
    stp  x29, x30, [sp, #-0x1f0]!
    mov  x29, sp
    str  x8, [sp, #0x10]
    add  x0, sp, #0x100
    bl   make_path
    add  x0, sp, #0x100
    adr  x1, mode_r
    bl   FOPEN
    cbz  x0, 19f
    str  x0, [sp, #0x18]
    mov  x0, #0
    bl   TIME
    str  x0, [sp, #0x20]
    str  xzr, [sp, #0x28]
11: add  x0, sp, #0x30
    mov  w1, #80
    ldr  x2, [sp, #0x18]
    bl   FGETS
    cbz  x0, 18f
    add  x0, sp, #0x30
    adr  x1, fmt_scan
    add  x2, sp, #0x80
    add  x3, sp, #0x90
    add  x4, sp, #0xb8
    bl   SSCANF
    cmp  w0, #3
    b.ne 11b
    ldr  x8, [sp, #0x20]
    ldr  x9, [sp, #0xb8]
    sub  x8, x8, x9
    mov  x9, #0x5180                // 86400
    movk x9, #0x1, lsl #16
    cmp  x8, x9                     // older than 24 h (or from the future): skip
    b.hs 11b
    add  x0, sp, #0xc4
    mov  x1, #60
    adr  x2, fmt_hdr
    add  x3, sp, #0x80
    add  x4, sp, #0x90
    bl   SNPRINTF
    cmp  w0, #9
    b.lt 11b
    cmp  w0, #59
    b.gt 11b
    str  w0, [sp, #0xc0]
    add  w2, w0, #4
    mov  x0, x19
    add  x1, sp, #0xc0
    bl   BLOB_APPEND
    ldr  x8, [sp, #0x28]
    add  x8, x8, #1
    str  x8, [sp, #0x28]
    cmp  x8, #16
    b.lo 11b
18: ldr  x0, [sp, #0x18]
    bl   FCLOSE
    ldr  x8, [sp, #0x28]
    cbnz x8, 19f
    add  x0, sp, #0x100             // nothing fresh: the file is done
    bl   REMOVE
19: ldr  x8, [sp, #0x10]
    ldp  x29, x30, [sp], #0x1f0
    ldr  x0, [x8, #0x10]            // replaced instruction
    b    HDR_BACK

// x0 = 224-byte buffer -> "<doc dir>prr_clear.dat".
make_path:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x0, [sp, #0x10]
    bl   DOC_DIR
    mov  x3, x0
    ldr  x0, [sp, #0x10]
    mov  x1, #224
    adr  x2, path_fmt
    bl   SNPRINTF
    ldp  x29, x30, [sp], #0x20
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
    .asciz "%sprr_clear.dat"
    .balign 4
