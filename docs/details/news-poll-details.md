# News poll: every step, every byte

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../news-poll.md](../news-poll.md). Tool:
`tools/rr3_news_poll.py` v1 (`news-poll@v1`); cave source
`tools/asm/rr3_news_poll.s`; test `tools/tests/rr3_news_poll_test.py`.
Issue #1109. Research:
[analysis/custom-rooms.md](../../analysis/custom-rooms.md) sections 8.1
to 8.3. Lib: develified `libRealRacing3.so` (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`); every address below was checked
against it on 2026-11-26.

## Changed bytes

Words are little-endian in the file.

| Address | Develified | Patched |
|---|---|---|
| 0x14c43c4 | `883a40b9` `ldr w8, [x20, #0x38]` | `9d0ed397` `bl 0x987e38` |
| 0x987e38..0x987ec0 | 136 zero bytes (padding before `.text`) | the cave below (34 words) |

The cave is in `tables/lib-code-caves.csv`'s zero padding
0x9876c4..0x988000 (requires nothing, so `REQUIRES = []`), right after
cloud-sync's pause cave (0x987d94..0x987e38). 320 bytes stay free after
it (0x987ec0..0x988000). `tools/rr3_patch_sites.py` lists the hook and the
cave as `news-poll-v1`.

**Runtime byte (not written by the tool):** 0x1fc7b00, "browser seen
open". It is in the zero-filled tail of the last RW page: `.bss` ends at
0x1fc7a99, the page at 0x1fc8000, and the loader zero-fills the rest of
the page, so it is 0 at load. `tables/` doesn't track data bytes. Other
users of that tail: PhilouFox's gearbox 0x1fc7e00..0x1fc7f90
([gearbox-details.md](gearbox-details.md),
[analysis/philoufox-lib.md](../../analysis/philoufox-lib.md)). Don't
reuse 0x1fc7b00.

## The hook site

`MainMenuManager::Update` (0x14c4370, vtable slot 0x1edd090) runs every
front-end frame on the game thread, the OMP screen included:

```
0x14c4374  stp  x29, x30, [sp, #0x100]   ; x30 saved
0x14c4398  mov  x20, x0                  ; mgr
0x14c439c  mov  w19, w1                  ; dt
0x14c43ac  ldr  x21, [x20, #0x7fd8]      ; owner
0x14c43c0  bl   0x10bd9ec                ; (when [mgr+0x8068])
0x14c43c4  ldr  w8, [x20, #0x38]         ; <- bl 0x987e38
0x14c43c8  cmp  w8, #0x3
```

- x0..x18 are dead at 0x14c43c4: both paths after it (0x14c43d0 and
  0x14c47cc) write them before reading them.
- x21 is not written again before 0x14c492c `ldr x22, [x21, #0x1e8]`,
  which is the popup helper passed to the popup check 0x9e2104 at
  0x14c495c. So `[x21+0x1e8]` is the very helper whose latch matters.
  The spec sketch used 0x10ab9a8 (`game+0x478`), only inferred to be the
  same object; the cave uses x21 instead.

## The cave (0x987e38)

```
news_poll:  stp  x29, x30, [sp, #-16]!
            mov  x29, sp
            adrp x0, 0x1f6d000 ; ldr x0, [x0, #0x5d0] ; ldr x0, [x0]   ; Cloudcell core
            cbz  x0, out
            ldr  x8, [x0] ; ldr x8, [x8, #0x30] ; blr x8               ; WebBrowserManager
            cbz  x0, out
            ldrb w9, [x0, #0x101]                                     ; open?
            adrp x10, 0x1fc7000 ; add x10, x10, #0xb00 ; ldrb w11, [x10]
            cbz  w9, closed
            mov  w11, #1 ; strb w11, [x10] ; b out                    ; seen open
closed:     cbz  w11, out
            strb wzr, [x10]
            adrp x0, 0x1f6d000 ; ldr x0, [x0, #0xab8] ; ldr x0, [x0]   ; news manager
            cbz  x0, latch
            str  wzr, [x0, #0xd4]
            mov  w1, #1 ; bl 0x118c6ec                                ; RequestNews(news, 1)
latch:      cbz  x21, out
            ldr  x0, [x21, #0x1e8] ; cbz x0, out
            strb wzr, [x0, #0x20]                                     ; popup latch off
out:        ldp  x29, x30, [sp], #16
            ldr  w8, [x20, #0x38]                                     ; the replaced word
            ret
```

- **Browser:** core `[[GOT 0x1f6d5d0]]` vfunc +0x30 is how 0x1cbcb14 (open
  a URL in the game's browser) reaches `cc::WebBrowserManager` (0x1cbcb84).
  `+0x101` is set while opening (0x1cbabf8) and read by close 0x1cba39c.
- **RequestNews(news, 1) with `+0xd4` = 0** (0x118c78c..0x118c7d4): `d` =
  now − 0 is above both 61 and 900, so with force set it sends whether or
  not a request is in flight or the last reply had a body. EA's own
  "RRTV|Force sync" (0xa69f40) does `str wzr, [news, #0xd4]` then
  `RequestNews(news, 0)`, which would skip while a request is in flight.
  `RRTV_Enabled` < 1 and the Android TV check (0x12acf1c) still gate it.
- **Latch:** helper `+0x20`, cleared as EA's 0x9e38e0 (`strb wzr, [x0,
  #0x20]`, reached from debug item 134 at 0xa69f58). EA's item also calls
  0x118eb88 on the news manager first (probably clears the seen ids); the
  cave doesn't, so seen popups stay seen.
- A null core, browser, news manager, owner or helper skips that step;
  the replaced `ldr` always runs.

## Order of events

1. Browser opens (game thread): `+0x101` = 1; the next Update frame sets
   the byte at 0x1fc7b00.
2. Browser closes (`close://` or the close button, Android UI thread):
   `+0x101` = 0.
3. Next Update frame: byte cleared, 10748 sent, latch cleared.
4. Until the reply arrives, 0x9e2104 finds no unseen popup item; 0xaba788
   returns 0 and the latch stays 0.
5. The reply's reader (0x118c94c) stores the items; the next frame queues
   the first unseen popup item (0xaba788) and sets the latch again.

## Test

`tools/tests/rr3_news_poll_test.py` (unicorn) rebuilds the cave from the
asm (llvm-mc, ld.lld), checks the changed bytes, `check` / `patch` /
`--restore` and refuses foreign bytes. It runs frames from 0x14c43c4 to
0x14c43c8 with stubs for the core, the browser, RequestNews and the
helper: open; open then closed (one `RequestNews(news, 1)` with `+0xd4` =
0, latch cleared, once only); closed without open; null core, browser,
news, owner or helper; w8, sp and x19..x29 after every frame; develified
does nothing.
