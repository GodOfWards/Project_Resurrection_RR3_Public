// New code for ios/tools/rr3_ios_news_poll.py v1.0 (`news-poll@v1`) (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// the iOS port of tools/asm/rr3_news_poll.s (Android rr3_news_poll.py v1),
// issues #1585, #1109. Research: analysis/custom-rooms.md section 8.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x102341f00, in this tool's slot 0x102341f00..0x102342000 of
//   the zero gap after __objc_stubs (ios/tools/README.md). 128 bytes (32 words).
// - Entered by `bl` from 0x1007bdb88 in MainMenuManager::Update
//   (0x1007bdadc, Android 0x14c4370; every front-end frame), which
//   replaced `ldr w8, [x20, #0x38]`; that ldr runs at the end. x0..x18 are
//   dead there (both paths after it, 0x1007bdb8c.. and 0x1007bde14.., write
//   them before reading them). x30 is saved here; x19..x29 are never
//   written (x24 was set at 0x1007bdb84). Live in Update: x20 =
//   MainMenuManager, x21 = [mgr+0x7a58] (Android +0x7fd8), the "owner"
//   whose +0x1e8 helper Update passes to the popup check 0x1009e9cc0 at
//   0x1007bdf98 (x21 is not written in between).
// - What it does, each frame (Android's cave with the iOS addresses):
//     wb   = core->vfunc 0x30()        cc::WebBrowserManager (as
//                                      LaunchInternalBrowser 0x10170a9d0)
//     open = wb[+0xa9]                 1 while the in-game browser is open
//                                      (set 0x101708a20, cleared by Close
//                                      0x101708434; Android +0x101)
//     if open:      FLAG = 1           seen open
//     else if FLAG: FLAG = 0           it just closed:
//         news[+0xd4] = 0              as EA's "RRTV|Force sync" 0x1002bbc20
//         RequestNews(news, 1)         0x1005d2d18: one 10748 at once
//         [owner+0x1e8][+0x20] = 0     the once-per-session popup latch
//                                      (as 0x1009eb26c)
//   The core ([0x103287ff0], cc::Cloudcell::Instance) and the news manager
//   ([0x1031d1020]) are plain globals on iOS (Android: a GOT slot, then the
//   pointer). FLAG is one byte at 0x10332fb00, in the zero-filled tail of
//   __DATA (__bss ends 0x10332f6d0, the segment 0x103330000), 0 at load.
//   Every pointer is null-checked.
//
// Build (the test does this):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_news_poll.s -o n.o
//   ld.lld -Ttext=0x102341f00 --defsym=CORE=0x103287ff0 --defsym=NEWS=0x1031d1020 \
//     --defsym=REQUEST_NEWS=0x1005d2d18 --defsym=FLAG=0x10332fb00 -e news_poll -o n.elf n.o
//   llvm-objcopy -O binary --only-section=.text n.elf n.bin

    .text
    .globl news_poll
news_poll:
    stp     x29, x30, [sp, #-16]!
    mov     x29, sp
    adrp    x0, CORE
    ldr     x0, [x0, :lo12:CORE]        // Cloudcell core
    cbz     x0, 9f
    ldr     x8, [x0]
    ldr     x8, [x8, #0x30]
    blr     x8                          // WebBrowserManager
    cbz     x0, 9f
    ldrb    w9, [x0, #0xa9]             // browser open?
    adrp    x10, FLAG
    add     x10, x10, :lo12:FLAG
    ldrb    w11, [x10]
    cbz     w9, 1f
    mov     w11, #1
    strb    w11, [x10]                  // seen open
    b       9f
1:  cbz     w11, 9f                     // never seen open: nothing
    strb    wzr, [x10]
    adrp    x0, NEWS
    ldr     x0, [x0, :lo12:NEWS]        // news room manager
    cbz     x0, 2f
    str     wzr, [x0, #0xd4]            // last request time: never
    mov     w1, #1
    bl      REQUEST_NEWS                // RequestNews(news, force)
2:  cbz     x21, 9f
    ldr     x0, [x21, #0x1e8]           // popup helper
    cbz     x0, 9f
    strb    wzr, [x0, #0x20]            // popup latch off
9:  ldp     x29, x30, [sp], #16
    ldr     w8, [x20, #0x38]            // the replaced word
    ret
