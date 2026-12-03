// New code for tools/rr3_omp_leaguecard.py v8 (`omp-leaguecard@v8`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1109,
// analysis/custom-rooms.md 8.4. Part of Project Resurrection's work on
// Real Racing 3. Not affiliated with, endorsed or supported by Electronic
// Arts.
//
// The ROOMS tab opens the site logged in. v8 = v7 with rooms_tap's
// `bl open_rooms` (0x1151aa4) -> `bl open_rooms_login`, the code below, at
// 0x1151bb0: right after v7's 128-byte URL slot, in this tool's v4 cave
// 0x11517a4..0x1152138 (tables/lib-code-caves.csv; requires nothing; free
// up to gearbox's 0x1151cf0).
//
// open_rooms_login:
//   LOGIN_ROOMS()      prr-login@v5's login_rooms (0x1583c88): the login
//                      URL with &next=rooms in the in-game browser; opens
//                      nothing without a member id yet or prr_secret.dat
//   wb = core->vfunc 0x30()   cc::WebBrowserManager (as 0x1cbcb14 reaches it)
//   if wb and wb[+0x101]: done     the browser opened
//   else: OPEN_ROOMS()  v7's open_rooms (0x1151ab0): the public Rooms page
//                       (the URL slot, --rooms-url), as v7
// Called from rooms_tap with x19 = the card (kept: every callee keeps
// x19..x28); returns to rooms_tap, which goes on to TAP_EXIT.
// Needs rr3_prr_login.py v5 (REQUIRES); without it 0x1583c88 is other code.
//
// Build:
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_leaguecard_rooms_login.s -o rl.o
//   ld.lld -Ttext=0x1151bb0 --defsym=LOGIN_ROOMS=0x1583c88 --defsym=CC_GOT=0x1f6d5d0
//          --defsym=OPEN_ROOMS=0x1151ab0 -e open_rooms_login -o rl.elf rl.o

    .text
    .globl open_rooms_login
open_rooms_login:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   LOGIN_ROOMS
    adrp x0, CC_GOT
    ldr  x0, [x0, :lo12:CC_GOT]
    ldr  x0, [x0]                   // Cloudcell core
    cbz  x0, 1f
    ldr  x8, [x0]
    ldr  x8, [x8, #0x30]
    blr  x8                         // WebBrowserManager
    cbz  x0, 1f
    ldrb w8, [x0, #0x101]           // open?
    cbnz w8, 2f
1:  ldp  x29, x30, [sp], #16
    b    OPEN_ROOMS                 // public page, as v7
2:  ldp  x29, x30, [sp], #16
    ret
