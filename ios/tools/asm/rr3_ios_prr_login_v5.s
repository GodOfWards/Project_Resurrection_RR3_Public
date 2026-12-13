// New code for ios/tools/rr3_ios_prr_login.py prr-login v5 (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5).
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// iOS port of login_rooms / pick_fmt in tools/asm/rr3_prr_login.s v5
// (Android rr3_prr_login.py v5, issue #1109, analysis/custom-rooms.md 8.4;
// iOS issue #1584). A second entry, login_rooms, for the OMP screen's
// ROOMS tab (rr3_ios_omp_leaguecard.py v8): the same login URL with
// "&next=rooms" added, so CC sends the player on to the site's Rooms card.
//
// v5 = v4 (rr3_ios_prr_login.s + rr3_ios_prr_login_v3.s, unchanged) with
// one word of v4's `login` changed, and this code in the slot's free tail:
//   0x102b50d28  (login +0x128) `adr x2, url_fmt` -> `bl pick_fmt`
//
// Tail layout under v5 (0x102b50f04..0x102b51000, 252 bytes):
//   0x102b50f04  80 bytes: --url-base's url_fmt (zero by default; v4's
//                format inside login's code is used then)
//   0x102b50f54  login_rooms (24 bytes)
//   0x102b50f6c  pick_fmt (28 bytes)
//   0x102b50f88  url_fmt_rooms, a 120-byte slot (BASE + the path + "&next=rooms")
//
// MAGIC_ROOMS ("PRRM") in x21 while login runs picks the rooms format.
// Only login_rooms sets it (and puts the caller's x21 back). login saves
// only x19/x20/x29/x30 and every function it calls keeps x21, so pick_fmt
// sees the caller's x21: the debug menu entry and the Settings button
// get url_fmt, as in v4 (a caller whose x21 happens to equal the marker
// gets the rooms page, still logged in; as on Android).
//
// pick_fmt is called where `adr x2, url_fmt` was, right before snprintf:
// it sets x2 and clobbers x9, x10 (snprintf's arguments are already on
// the stack, x0/x1 set; x9/x10 are rewritten after the call). URL_FMT is
// v4's format in the code (0x102b50db2) or, with --url-base, the 80-byte
// slot 0x102b50f04 (the tool writes that adr; the rooms slot holds the
// same base).
//
// Build (prints the bytes the tool embeds; URL_FMT default):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_prr_login_v5.s -o l5.o
//   ld.lld -Ttext=0x102b50f54 --defsym=LOGIN=0x102b50c00 \
//     --defsym=URL_FMT=0x102b50db2 -e login_rooms -o l5.elf l5.o
//   llvm-objcopy -O binary --only-section=.text l5.elf l5.bin

    .set MAGIC_LO, 0x5250           // "PR"
    .set MAGIC_ROOMS_HI, 0x4d52     // "RM"

    .text
// bl login_rooms: login with the rooms format. x0..x18 clobbered,
// x19..x29 kept.
    .globl login_rooms
login_rooms:
    stp  x21, x30, [sp, #-0x10]!
    movz w21, #MAGIC_LO
    movk w21, #MAGIC_ROOMS_HI, lsl #16
    bl   LOGIN
    ldp  x21, x30, [sp], #0x10
    ret

// login's `bl pick_fmt`: x2 = the URL format.
    .globl pick_fmt
pick_fmt:
    adr  x2, URL_FMT
    adr  x10, url_fmt_rooms
    movz w9, #MAGIC_LO
    movk w9, #MAGIC_ROOMS_HI, lsl #16
    cmp  w21, w9
    csel x2, x10, x2, eq
    ret

url_fmt_rooms:
    .asciz "https://rr3-upload.example.org/prr/login?v=1&m=%u&c=%s&next=rooms"
    .space 120 - 66                 // the 120-byte slot (the tool writes it)
