// New code for tools/rr3_news_poll.py v1 (`news-poll@v1`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1109.
// Research: analysis/custom-rooms.md section 8 (8.1 to 8.3).
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x987e38, in the zero padding between .eh_frame and .text
//   (0x9876c4..0x988000, tables/lib-code-caves.csv; requires nothing),
//   right after cloud-sync's pause cave (0x987d94..0x987e38).
// - Entered by `bl` from 0x14c43c4 in MainMenuManager::Update (0x14c4370,
//   every front-end frame, game thread), which replaced
//   `ldr w8, [x20, #0x38]`; that ldr runs at the end. x0..x18 are dead
//   there (0x14c43c0 was a `bl`, and every path after 0x14c43c4 writes
//   them before reading them). x30 is saved here; x19..x29 are never
//   written. Live in Update: x20 = MainMenuManager, x21 = [mgr+0x7fd8],
//   the "owner" whose +0x1e8 helper Update passes to the popup check
//   0x9e2104 at 0x14c495c (x21 is not written in between).
// - What it does, each frame:
//     wb   = core->vfunc 0x30()        cc::WebBrowserManager (as 0x1cbcb14)
//     open = wb[+0x101]                1 while the in-game browser is open
//     if open:      FLAG = 1           seen open
//     else if FLAG: FLAG = 0           it just closed:
//         news[+0xd4] = 0              as EA's "RRTV|Force sync" (0xa69f50)
//         RequestNews(news, 1)         0x118c6ec: one 10748 at once
//         [owner+0x1e8][+0x20] = 0     the once-per-session popup latch
//                                      (as 0x9e38e0), so the next popup
//                                      item shows this session
//   FLAG is one byte at 0x1fc7b00, in the zero-filled tail of the last RW
//   page (.bss ends 0x1fc7a99), 0 at load. Every pointer is null-checked.

    .text
    .globl news_poll
news_poll:
    stp     x29, x30, [sp, #-16]!
    mov     x29, sp
    adrp    x0, CORE_SLOT
    ldr     x0, [x0, :lo12:CORE_SLOT]
    ldr     x0, [x0]                    // Cloudcell core
    cbz     x0, 9f
    ldr     x8, [x0]
    ldr     x8, [x8, #0x30]
    blr     x8                          // WebBrowserManager
    cbz     x0, 9f
    ldrb    w9, [x0, #0x101]            // browser open?
    adrp    x10, FLAG
    add     x10, x10, :lo12:FLAG
    ldrb    w11, [x10]
    cbz     w9, 1f
    mov     w11, #1
    strb    w11, [x10]                  // seen open
    b       9f
1:  cbz     w11, 9f                     // never seen open: nothing
    strb    wzr, [x10]
    adrp    x0, NEWS_SLOT
    ldr     x0, [x0, :lo12:NEWS_SLOT]
    ldr     x0, [x0]                    // news room manager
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
