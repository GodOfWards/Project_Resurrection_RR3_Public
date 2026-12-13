// New code for ios/tools/rr3_ios_omp_leaguecard.py v1.2 (`omp-leaguecard@v8`),
// the iOS port of tools/asm/rr3_omp_leaguecard_rooms_login.s (Android v8,
// RealRacing3 14.0.1 iOS, i00), issues #1109 and #1584.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// The ROOMS tab opens the site logged in. v8 = v7 with rooms_tap's
// `bl open_rooms` (0x101ae2e84) -> `bl open_rooms_login`, the code below,
// at 0x101ae2fa0: right after v7's 128-byte URL slot, in the free end of
// this tool's space A1 (up to 0x101ae2ffc, whose word stays zero).
//
// open_rooms_login:
//   LOGIN_ROOMS()      prr-login@v5's login_rooms (0x102b50f54,
//                      rr3_ios_prr_login.py v1.3): the login URL with
//                      &next=rooms in the in-game browser; opens nothing
//                      without a member id yet or prr_secret.dat
//   wb = core->vfunc 0x30()   cc::WebBrowserManager, as
//                      cc::LaunchInternalBrowser 0x10170a980 reaches it
//                      (core = [0x103287ff0], 0x10170a9d0..0x10170a9dc)
//   if wb and wb[+0xa9]: done     the browser opened (Android +0x101):
//                      InitialiseBrowser 0x101708820 sets it (0x101708a20),
//                      Close 0x101708434 clears it (0x101708468)
//   else: OPEN_ROOMS() v7's open_rooms (0x101ae2e8c): the public Rooms
//                      page (the URL slot, --rooms-url), as v7
// Called from rooms_tap with x19 = the card (kept: every callee keeps
// x19..x28); returns to rooms_tap, which goes on to TAP_EXIT.
// Needs prr-login@v5 (the tool refuses v8 without it); without it
// 0x102b50f54 is not login_rooms.
//
// Build:
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_omp_leaguecard_rooms_login.s -o rl.o
//   ld.lld -Ttext=0x101ae2fa0 --defsym=LOGIN_ROOMS=0x102b50f54 \
//     --defsym=CC_INSTANCE=0x103287ff0 --defsym=OPEN_ROOMS=0x101ae2e8c \
//     -e open_rooms_login -o rl.elf rl.o
//   llvm-objcopy -O binary --only-section=.text rl.elf rl.bin

    .text
    .globl open_rooms_login
open_rooms_login:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   LOGIN_ROOMS
    adrp x0, CC_INSTANCE
    ldr  x0, [x0, :lo12:CC_INSTANCE]   // Cloudcell core
    cbz  x0, 1f
    ldr  x8, [x0]
    ldr  x8, [x8, #0x30]
    blr  x8                         // WebBrowserManager
    cbz  x0, 1f
    ldrb w8, [x0, #0xa9]            // open?
    cbnz w8, 2f
1:  ldp  x29, x30, [sp], #16
    b    OPEN_ROOMS                 // public page, as v7
2:  ldp  x29, x30, [sp], #16
    ret
